"""What a work is shown without asking, chosen by the voices of its own inputs (ADR-0410).

Over the canonical fakes, the assembly and the reads it serves, with the voices handed as
the work's state fixes them (:func:`~ai_assistant.orchestration.cut.shown_chosen_by`):

- **The owner's own chat, nothing weak or outside** (§2's note, §5's first row): every item
  is shown, exactly as built, and nothing is counted left out. The guard.
- **Each kind of item** (§2:1, §2:2): a pinned or style-marked memory, a profile field
  (§3:1) and a suggestion, a pin suggestion's memory with it, each left out where it is
  below the voices on either limb, before the slot's budget is spent (§2:3); one holding
  anyone's voice shown to a work whose own input holds it, a forward.
- **The profile field by field** (§3): the field alone left out, the rest shown, the view
  counting at the fields it shows (§3:2).
- **A work that is no person's** (§2:1): the name of the person whose place it is, chosen
  by its field.
- **Chosen once** (§2:3): neither a later join nor a story link changes the voices.
- **The residual case** (§2's note): own inputs giving no strength choose an item a link's
  strength later sheds, as any block.
- **The count** (§2:8, §6:1): where the voices' ground counts, every item is handed as
  built, and the ``person_block`` event says what would have been left out.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import count
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from structlog.testing import capture_logs
from test_activation_state import _admitted
from test_authorizer import _round
from test_authorizer_say_check import _FORWARD, _NO_ONE
from test_authorizer_say_check_decides import _Hub
from test_authorizer_send_check import _sends
from test_cut_grounds import _joined
from test_phase_path_news_reads import _Blocks, _Memory, _path
from test_planning_briefing import (
    MAREN,
    _block,
    _call,
    _inputs,
    _next_round,
    _stage,
)
from understanding_support import OWNERS_SIGHT

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ChannelInput,
    CheckedFor,
    CheckOutcomeKind,
    InputPart,
    NewConversation,
    PeopleSet,
    PersonActHow,
    PersonModelAct,
    Profile,
    ProfileField,
    ProposedCall,
    ProposedSuggestion,
    RoundResponse,
    Say,
    SuggestionKind,
    SupportOrigin,
    Sureness,
    TextChannelPayload,
    WholeTextReply,
)
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    admit_channel,
)
from ai_assistant.orchestration.authorizer import Verdict
from ai_assistant.orchestration.cut import (
    Block,
    BlockKind,
    ChosenBy,
    CutMode,
    Keeping,
    TakenCut,
    shown_chosen_by,
)
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply
from ai_assistant.orchestration.person_block import PersonBlocks, chosen_profile
from ai_assistant.orchestration.phase_path import place_named
from ai_assistant.orchestration.planning import (
    NOTHING_NEW,
    CallOutcome,
    CallOutcomeKind,
    PersonNow,
    PlanningInputs,
)
from ai_assistant.orchestration.reliance import MEMORIES_ARGUMENT, NOTE_RELIANCE, SHAPED_ARGUMENT
from ai_assistant.orchestration.said import Said
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeMemoryStore,
    FakePersonModelStore,
    FakeToolRegistry,
)
from ai_assistant.testing.memories import memory
from ai_assistant.testing.parties import OWNER_SENDER, OWNERS_FACTS

if TYPE_CHECKING:
    from collections.abc import MutableMapping

    from ai_assistant.core.types import LevelField, Memory, SayField
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.person_block import PersonBlock

pytestmark = pytest.mark.anyio

NOW: Final = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
OWNER: Final = PeopleSet.owner()
OWNERS: Final = Say.owner()
STRANGER: Final = Say.a_stranger()
BOTH: Final = Say.owner_with_a_stranger()
BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
PANEL: Final = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)
WORK_ID: Final = "5f0e2c4a-9d1b-4e7f-8a3c-6b2d1e0f9a7c"

#: A plain request in the owner's own chat: the owner at normal (`_MOST_SURENESS`).
PLAIN: Final = ChosenBy(said=Said(say=OWNERS, level=Sureness.NORMAL), decides=True)
#: A forward of the owner's in their own chat: the owner at normal and anyone's voice.
FORWARDED: Final = ChosenBy(said=Said(say=BOTH, level=Sureness.NORMAL), decides=True)
#: An unknown sender in a chat set to anyone: a stranger at none.
UNKNOWN: Final = ChosenBy(said=Said(say=STRANGER, level=Sureness.NONE), decides=True)
#: The plain request where the voices' ground counts.
COUNTING: Final = ChosenBy(said=PLAIN.said, decides=False)


class _World:
    """The two fakes, a clock that ticks, and the assembly over them."""

    def __init__(self, *, budget: int = 1600) -> None:
        seconds = count()
        self.people = FakePersonModelStore(now=lambda: NOW + timedelta(seconds=next(seconds)))
        self.memory = FakeMemoryStore(now=lambda: NOW)
        self.blocks = PersonBlocks(store=self.people, memory=self.memory, budget_chars=budget)

    async def field(
        self,
        field: ProfileField,
        value: str,
        say: SayField = OWNERS,
        level: LevelField = LOWERS_NOTHING,
    ) -> _World:
        await self.people.set_field(
            OWNER_PERSON_ID,
            field,
            value,
            act=PANEL,
            placement=OWNERS_SCORE,
            say=say,
            level=level,
        )
        return self

    async def pinned(self, *held: Memory) -> _World:
        for one in held:
            await self.memory.add(one)
            await self.people.add_pin(OWNER_PERSON_ID, one.id, act=PANEL, placement=OWNERS_SCORE)
        return self

    async def marked(self, *held: Memory) -> _World:
        for one in held:
            await self.memory.add(one)
            await self.people.add_style_mark(OWNER_PERSON_ID, one.id, placement=OWNERS_SCORE)
        return self

    async def suggested(
        self,
        proposed: ProposedSuggestion,
        say: SayField = OWNERS,
        level: LevelField = Sureness.NORMAL,
    ) -> _World:
        await self.people.record_suggestion(
            OWNER_PERSON_ID, proposed, placement=OWNERS_SCORE, say=say, level=level
        )
        return self

    async def block(self, by: ChosenBy | None) -> PersonBlock:
        block = await self.blocks.assemble(
            OWNER_PERSON_ID, supply=BOUNDED, sight=OWNERS_SIGHT, chosen_by=by
        )
        assert block is not None
        return block

    async def logged(self, by: ChosenBy) -> tuple[PersonBlock, MutableMapping[str, Any]]:
        with capture_logs() as logs:
            block = await self.block(by)
        (event,) = [one for one in logs if one["event"] == "person_block"]
        return block, event


def _fact(
    record_id: str, content: str, say: SayField = OWNERS, level: LevelField = Sureness.NORMAL
) -> Memory:
    return memory(record_id, content, placement=OWNERS_SCORE, say=say, level=level)


def _field(field: ProfileField, value: str) -> ProposedSuggestion:
    return ProposedSuggestion(
        kind=SuggestionKind.FIELD,
        field=field,
        value=value,
        episode_id="activation:a1",
        part=InputPart(episode="activation:a1"),
        origin=SupportOrigin.USER_MESSAGE,
    )


def _pin(memory_id: str) -> ProposedSuggestion:
    return ProposedSuggestion(
        kind=SuggestionKind.PIN, memory_id=memory_id, episode_id="activation:a1"
    )


def _counts(event: MutableMapping[str, Any]) -> tuple[str, int, int, int]:
    return (
        event["voices"],
        event["voices_left_out_fields"],
        event["voices_left_out_memories"],
        event["voices_left_out_suggestions"],
    )


# --- the owner's own chat, nothing weak or outside: the guard (§2's note) ----------------------


async def _owners_world() -> _World:
    """Everything the owner's own chat holds with nothing weak or outside ever arrived."""
    world = await _World().field(ProfileField.NAME, "Robin")
    await world.field(ProfileField.TIME_ZONE, "Europe/Paris", level=Sureness.NORMAL)
    await world.field(ProfileField.LANGUAGE, "English", say=OWNERS, level=Sureness.NORMAL)
    await world.pinned(
        _fact("m:diet", "Eats no meat."), _fact("m:owners", "Robin's own.", level=LOWERS_NOTHING)
    )
    await world.marked(_fact("m:style", "Prefers short answers."))
    await world.suggested(_field(ProfileField.ADDRESS, "Rob"))
    await world.memory.add(_fact("m:tea", "Drinks green tea."))
    await world.suggested(_pin("m:tea"))
    return world


async def test_the_owners_own_chat_shows_every_item_as_built_and_counts_none_out() -> None:
    """§2's note, §5's first row: every input the owner at normal, every item the owner at
    normal or lowering nothing, so every item is shown, the block exactly as built, and
    nothing is counted left out. If this fails, the lane stops."""
    world = await _owners_world()
    built = await world.block(None)

    chosen, event = await world.logged(PLAIN)

    assert chosen == built
    assert chosen.withheld == frozenset()
    assert not chosen.slot_withheld
    assert [one.memory.id for one in chosen.kept] == ["m:diet", "m:owners", "m:style"]
    assert len(chosen.suggestions) == 2
    assert chosen.profile.name == "Robin"
    assert chosen.profile.time_zone == "Europe/Paris"
    assert _counts(event) == ("decide", 0, 0, 0)


# --- each kind of item (§2:1, §2:2) ------------------------------------------------------------


async def test_a_pinned_memory_at_weak_is_not_shown_to_a_request_at_normal() -> None:
    """§5's second row: the weak pin is left out of the slot; the one at normal is shown."""
    world = await _World().pinned(
        _fact("m:weak", "Call me Robbie.", level=Sureness.WEAK), _fact("m:diet", "Eats no meat.")
    )

    block, event = await world.logged(PLAIN)

    assert [one.memory.id for one in block.kept] == ["m:diet"]
    assert block.pinned == (block.kept[0].memory,)
    assert block.slot_withheld
    assert block.left_out == 0
    assert _counts(event) == ("decide", 0, 1, 0)


async def test_a_style_marked_memory_at_weak_is_not_shown_either() -> None:
    """§5's third row: a style-marked memory is an item of §2:1 as a pinned one is."""
    world = await _World().marked(
        _fact("m:weak", "Prefers jokes.", level=Sureness.WEAK),
        _fact("m:style", "Prefers short answers."),
    )

    block, event = await world.logged(PLAIN)

    assert [one.memory.id for one in block.kept] == ["m:style"]
    assert _counts(event) == ("decide", 0, 1, 0)


async def test_an_item_left_out_takes_no_room_in_the_slot_s_budget() -> None:
    """§2:3: chosen before the budget is spent, so a weak pin first in the slot leaves room
    for the one after it, which the budget would have left out as built."""
    long = "x" * 120
    world = await _World(budget=150).pinned(
        _fact("m:weak", long, level=Sureness.WEAK), _fact("m:diet", "Eats no meat." * 3)
    )

    built = await world.block(None)
    chosen = await world.block(PLAIN)

    assert ([one.memory.id for one in built.kept], built.left_out) == (["m:weak"], 1)
    assert ([one.memory.id for one in chosen.kept], chosen.left_out) == (["m:diet"], 0)


async def test_an_item_holding_anyone_s_voice_is_shown_only_to_a_work_holding_it() -> None:
    """§5's fifth and seventh rows: a pin written from a forward holds anyone's voice, below
    a plain request on the people limb, and is shown to a forward's work, whose own input
    holds anyone's voice too."""
    world = await _World().pinned(_fact("m:forwarded", "Bring the tent.", say=BOTH))

    plain = await world.block(PLAIN)
    forwarded = await world.block(FORWARDED)

    assert plain.kept == ()
    assert plain.slot_withheld
    assert [one.memory.id for one in forwarded.kept] == ["m:forwarded"]


async def test_a_suggestion_at_weak_and_one_whose_memory_is_weak_are_not_shown() -> None:
    """§2:1: each pending suggestion, a pin suggestion's memory with it, chosen as any item."""
    world = await _World().suggested(_field(ProfileField.ADDRESS, "Rob"), level=Sureness.WEAK)
    await world.memory.add(_fact("m:weak", "Drinks coffee.", level=Sureness.WEAK))
    await world.suggested(_pin("m:weak"))
    await world.suggested(_field(ProfileField.LANGUAGE, "French"))

    block, event = await world.logged(PLAIN)

    assert [one.value for one in block.suggestions] == ["French"]
    assert _counts(event) == ("decide", 0, 0, 2)


# --- the profile, field by field (§3) ----------------------------------------------------------


async def test_a_field_at_weak_is_left_out_alone_and_the_view_counts_at_the_rest() -> None:
    """§5's fourth row, §3: the time zone set at weak is left out, cleared and named as
    withheld; the name shown; the view counting at the name's say and level (§3:2), so it
    is below no cut the request's own voices make. The stored profile is untouched."""
    world = await _World().field(ProfileField.NAME, "Robin", level=Sureness.NORMAL)
    await world.field(ProfileField.TIME_ZONE, "Europe/Paris", level=Sureness.WEAK)
    stored = await world.people.read(OWNER_PERSON_ID)
    assert stored is not None
    assert (stored.profile.say, stored.profile.level) == (OWNERS, Sureness.WEAK)

    block, event = await world.logged(PLAIN)

    assert block.withheld == frozenset({ProfileField.TIME_ZONE})
    assert (block.profile.name, block.profile.time_zone) == ("Robin", None)
    assert (block.profile.say, block.profile.level) == (OWNERS, Sureness.NORMAL)
    assert block.profile.placement == stored.profile.placement
    assert _counts(event) == ("decide", 1, 0, 0)


async def test_a_field_set_with_no_logged_change_reads_at_the_profile_s_own() -> None:
    """§3:1: a field holding a value no logged change set reads at the profile's own say
    and level."""
    world = await _World().field(ProfileField.NAME, "Robin", level=Sureness.NORMAL)
    model = await world.people.read(OWNER_PERSON_ID)
    assert model is not None
    unlogged = model.model_copy(
        update={
            "changes": (),
            "profile": model.profile.model_copy(update={"say": OWNERS, "level": Sureness.WEAK}),
        }
    )

    chosen = chosen_profile(unlogged, PLAIN)

    assert chosen.withheld == frozenset({ProfileField.NAME})


# --- a work that is no person's: the name of the person whose place it is (§2:1) ---------------


async def test_an_unknown_sender_s_voices_leave_the_place_s_person_s_name_out_on_no_ground() -> (
    None
):
    """§5's eighth row as ADR-0406 §2:4 reads §2:2: a stranger's voices hold anyone's, the
    lowest, so the name is left out on no ground of the voices; the work's starting privacy
    still decides whether it is shown (ADR-0412 §3:5), and in a chat set to anyone it is
    not (``test_shed_only_what_lowers``). Built, the voices left it out."""
    world = await _World().field(ProfileField.NAME, "Robin", level=Sureness.NORMAL)

    built = await place_named(world.blocks, OWNERS_FACTS, sight=OWNERS_SIGHT, stage="test")
    chosen = await place_named(
        world.blocks, OWNERS_FACTS, sight=OWNERS_SIGHT, stage="test", chosen_by=UNKNOWN
    )

    assert built is not None
    assert built[0] == "Robin"
    assert chosen == built


async def test_a_chosen_name_comes_with_a_view_of_the_name_alone() -> None:
    """§3:2: a name chosen in a work whose own voices hold the owner at normal comes with a
    view of the name alone, at the name's say and level, so a weak field it does not show
    puts nothing it is rendered from below the cut; where the ground counts, as built."""
    world = await _World().field(ProfileField.NAME, "Robin", level=Sureness.NORMAL)
    await world.field(ProfileField.TIME_ZONE, "Europe/Paris", level=Sureness.WEAK)

    chosen = await place_named(
        world.blocks, OWNERS_FACTS, sight=OWNERS_SIGHT, stage="test", chosen_by=FORWARDED
    )
    counted = await place_named(
        world.blocks, OWNERS_FACTS, sight=OWNERS_SIGHT, stage="test", chosen_by=COUNTING
    )

    assert chosen is not None
    name, view = chosen
    assert name == "Robin"
    assert view.time_zone is None
    assert (view.say, view.level) == (OWNERS, Sureness.NORMAL)
    assert counted is not None
    assert counted[1].time_zone == "Europe/Paris"
    assert counted[1].level is Sureness.WEAK


# --- chosen once (§2:3) ------------------------------------------------------------------------


def _deciding_work() -> ActivationState:
    """The owner's message in their own chat, admitted where the check decides."""
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello")),
        WholeTextReply(),
        clock=lambda: NOW,
        id_factory=lambda: WORK_ID,
        senders=(OWNER_SENDER,),
        labels=(OWNER,),
        check_decides=True,
    )


def test_the_voices_are_the_own_inputs_with_the_sureness_fixed_at_the_first_read() -> None:
    """§2:2, §2:3: the own inputs' voices and the sureness, and no link's; read once, so
    neither a later join holding anyone's voice nor a link at weak changes what the work's
    items are chosen by, while the cut's voices take both in."""
    state = _deciding_work()

    first = shown_chosen_by(state, CutMode.DECIDE)
    assert first == PLAIN

    state.take_inputs((_joined(STRANGER, Sureness.NONE),), merged=())
    state.take_cut(
        TakenCut(
            people=OWNER,
            links=1,
            unread=0,
            first_pass=(),
            linked=(Said(say=OWNERS, level=Sureness.WEAK),),
            grounds_decide=True,
        )
    )

    assert state.own_said == Said(say=BOTH, level=Sureness.NORMAL)
    assert state.cut_said == Said(say=BOTH, level=Sureness.WEAK)
    assert shown_chosen_by(state, CutMode.DECIDE) is first


@pytest.mark.parametrize(
    ("mode", "decides", "deciding"),
    [
        pytest.param(CutMode.COUNT, False, False, id="both-count"),
        pytest.param(CutMode.COUNT, True, False, id="the-cut-counts"),
        pytest.param(CutMode.DECIDE, False, False, id="the-check-counts"),
        pytest.param(CutMode.DECIDE, True, True, id="both-decide"),
    ],
)
def test_the_choice_decides_only_where_the_voices_ground_does(
    mode: CutMode, *, decides: bool, deciding: bool
) -> None:
    """§2:2, ADR-0409 §7:2: where this mode and the check's both decide; it counts in every
    other build."""
    state = _deciding_work()
    state.check_decides = decides

    assert shown_chosen_by(state, mode).decides is deciding


# --- the residual case (§2's note) -------------------------------------------------------------


def test_own_inputs_giving_no_strength_choose_an_item_a_link_s_strength_then_sheds() -> None:
    """§2's note, §2:5: where the own inputs and the sureness give the work's people no
    strength, nothing is below them on strength, so a weak item is chosen; a link giving
    normal puts the cut's strength above it, and every run after the cut keeps it back."""
    weak = Said(say=OWNERS, level=Sureness.WEAK)
    no_strength = ChosenBy(said=Said(say=OWNERS, level=LOWERS_NOTHING), decides=True)

    assert no_strength.puts_in_front(weak)
    cut = Keeping(bound=OWNER, against="cut", said=Said(say=OWNERS, level=Sureness.NORMAL))
    assert not cut.keeps(Block(kind=BlockKind.MEMORY, people=OWNER, said=weak))


# --- the count (§2:8, §6:1) --------------------------------------------------------------------


async def test_where_the_ground_counts_every_item_is_handed_and_the_event_counts_them() -> None:
    """§2:8, §6:1: every item handed as built, and how many the voices would leave out, by
    kind."""
    world = await _World().field(ProfileField.NAME, "Robin", level=Sureness.NORMAL)
    await world.field(ProfileField.TIME_ZONE, "Europe/Paris", level=Sureness.WEAK)
    await world.pinned(_fact("m:weak", "Call me Robbie.", level=Sureness.WEAK))
    await world.suggested(_field(ProfileField.ADDRESS, "Rob"), say=BOTH)
    built = await world.block(None)

    counted, event = await world.logged(COUNTING)

    assert counted == built
    assert counted.profile.time_zone == "Europe/Paris"
    assert not counted.slot_withheld
    assert _counts(event) == ("count", 1, 1, 1)


# --- the news re-read (§2:4) -------------------------------------------------------------------


def _now(
    *pinned: Memory, withheld: frozenset[ProfileField] = frozenset(), **fields: str | None
) -> PersonNow:
    held: dict[str, str | None] = {"name": "Leo", "time_zone": "Europe/Lisbon", **fields}
    return PersonNow(
        profile=Profile(placement=OWNERS_SCORE, say=OWNERS, level=LOWERS_NOTHING, **held),
        pinned=(MAREN, *pinned),
        reached=frozenset({MAREN.id, "m:weak"}),
        withheld=withheld,
    )


async def test_the_news_names_no_change_of_a_field_the_voices_leave_out() -> None:
    """§2:4, §2:6: a zone rewritten at weak while the work runs is left out of the re-read,
    so the news neither names it changed nor says it is no longer set; a field the voices
    put in front is named as before."""
    zone = await _next_round(
        _inputs(),
        RoundResponse(calls=(_call("c1", "list_tasks"),)),
        person_now=_now(time_zone=None, withheld=frozenset({ProfileField.TIME_ZONE})),
    )
    address = await _next_round(
        _inputs(),
        RoundResponse(calls=(_call("c1", "list_tasks"),)),
        person_now=_now(address="Lee"),
    )

    assert zone.endswith(NOTHING_NEW)
    assert "time zone" not in zone
    assert "- Leo's address is now Lee." in address


async def test_the_news_re_read_chooses_its_pins_by_the_same_voices() -> None:
    """§2:4: the re-read before a later round shows a pin's memory only where the voices
    the block was chosen by put it in front, and a pin reaching one they leave out still
    reaches it, so it is not told as no longer pinned."""
    weak = _fact("m:weak", "Call me Robbie.", level=Sureness.WEAK)
    diet = _fact("m:diet", "Eats no meat.")
    pins = [
        SimpleNamespace(memory_id=one.id, pinned_at=NOW + timedelta(seconds=n))
        for n, one in enumerate((weak, diet))
    ]
    path = _path(_Memory())
    path._person_blocks = cast("Any", _Blocks(pins, {weak.id: weak, diet.id: diet}))
    state = SimpleNamespace(
        person_block=object(),
        work_facts=OWNERS_FACTS,
        held_senders=(OWNER_SENDER,),
        shown_chosen_by=PLAIN,
    )

    token = CURRENT_ACTIVATION.set(ActivationScope(_admitted()))
    try:
        person = await path._person_now(
            cast("Any", state), cast("Any", SimpleNamespace(supply=BOUNDED))
        )
    finally:
        CURRENT_ACTIVATION.reset(token)

    assert person is not None
    assert person.pinned == (diet,)
    assert person.reached == frozenset({weak.id, diet.id})


async def test_a_field_left_out_and_then_put_in_front_is_news_once() -> None:
    """§2:4, ADR-0360 §4:1: a language set at weak is left out of the block; the owner then
    sets it on the panel, so the re-read puts it in front: the next report names it, and
    the one after names it no more."""
    left_out = replace(_block(), withheld=frozenset({ProfileField.LANGUAGE}))
    given = _inputs(person=left_out)
    stage, completer = _stage(
        RoundResponse(calls=(_call("c1", "list_tasks"),)),
        RoundResponse(calls=(_call("c2", "list_tasks"),)),
    )
    planned = await stage.plan(given)
    second = replace(
        given,
        work=planned.work,
        rounds=(planned.round,),
        labels=planned.labels,
        outcomes=(CallOutcome(round_id=planned.round.id, call_id="c1", kind=CallOutcomeKind.DONE),),
        person_now=_now(language="French"),
    )
    planned_two = await stage.plan(second)
    await stage.plan(
        replace(
            second,
            work=planned_two.work,
            rounds=(planned.round, planned_two.round),
            labels=(*planned.labels, *planned_two.labels),
            outcomes=(
                *second.outcomes,
                CallOutcome(round_id=planned_two.round.id, call_id="c2", kind=CallOutcomeKind.DONE),
            ),
        )
    )
    first_news, later = (one.report.news for one in completer.last_call.exchange.steps)

    assert "- Leo's language is now French." in first_news
    assert later.endswith(NOTHING_NEW)


async def _three_reports(
    given: PlanningInputs, first: RoundResponse, second_now: PersonNow, third_now: PersonNow
) -> tuple[str, str]:
    """The news of the reports after a first round and a second, with the re-read each sees."""
    stage, completer = _stage(first, RoundResponse(calls=(_call("c9", "list_tasks"),)))
    planned = await stage.plan(given)
    second = replace(
        given,
        work=planned.work,
        rounds=(planned.round,),
        labels=planned.labels,
        outcomes=tuple(
            CallOutcome(round_id=planned.round.id, call_id=one.call_id, kind=CallOutcomeKind.DONE)
            for one in first.calls
        ),
        person_now=second_now,
    )
    planned_two = await stage.plan(second)
    await stage.plan(
        replace(
            second,
            work=planned_two.work,
            rounds=(planned.round, planned_two.round),
            labels=(*planned.labels, *planned_two.labels),
            outcomes=(
                *second.outcomes,
                CallOutcome(round_id=planned_two.round.id, call_id="c9", kind=CallOutcomeKind.DONE),
            ),
            person_now=third_now,
        )
    )
    first_news, later = (one.report.news for one in completer.last_call.exchange.steps)
    return first_news, later


async def test_a_field_left_out_and_then_cleared_is_news_as_not_set() -> None:
    """§2:4, ADR-0360 §4:1: a language left out of the block, then cleared on the panel, is
    named once as no longer set, and then no more."""
    left_out = replace(_block(), withheld=frozenset({ProfileField.LANGUAGE}))

    first_news, later = await _three_reports(
        _inputs(person=left_out),
        RoundResponse(calls=(_call("c1", "list_tasks"),)),
        _now(),
        _now(),
    )

    assert "- Leo's language is no longer set." in first_news
    assert later.endswith(NOTHING_NEW)


async def test_an_own_write_the_re_read_leaves_out_is_the_baseline_a_reversal_is_news_to() -> None:
    """§2:4, ADR-0360 §4:5: the round sets the language, its result saying so; the re-read
    leaves the new value out, so nothing is news; the owner then sets the old value back on
    the panel, which is news against what the result conveyed."""
    first_news, later = await _three_reports(
        _inputs(person=_block(language="English")),
        RoundResponse(calls=(_call("c1", "set_profile_field", field="language", value="French"),)),
        _now(withheld=frozenset({ProfileField.LANGUAGE})),
        _now(language="English"),
    )

    assert first_news.endswith(NOTHING_NEW)
    assert "- Leo's language is now English." in later


async def test_a_field_left_out_and_still_left_out_is_never_news() -> None:
    """§2:4, §2:6: a field left out of the block and of the re-read is never named."""
    left_out = replace(_block(), withheld=frozenset({ProfileField.LANGUAGE}))

    news = await _next_round(
        _inputs(person=left_out),
        RoundResponse(calls=(_call("c1", "list_tasks"),)),
        person_now=_now(withheld=frozenset({ProfileField.LANGUAGE})),
    )

    assert news.endswith(NOTHING_NEW)


# --- note_reliance (§4) ------------------------------------------------------------------------


async def test_note_reliance_in_a_work_holding_anyone_s_voice_runs_and_asks_no_one() -> None:
    """§4, §5's ninth row: a bar of none, so in a forward's work, the owner at normal and
    anyone's voice, noting reliance is allowed for both, and no card asks anyone."""
    hub = _Hub()
    hub.stage._registry = FakeToolRegistry((NOTE_RELIANCE,))
    noted = _sends(
        _round(
            ProposedCall(
                call_id="c1",
                name=NOTE_RELIANCE.capability,
                arguments={MEMORIES_ARGUMENT: ["m:diet"], SHAPED_ARGUMENT: "the answer"},
            )
        ),
        check_for=_NO_ONE,
        say_check=_FORWARD,
    )

    decided = await hub.authorize(noted)

    assert [(one.call_id, one.verdict) for one in decided.verdicts] == [("c1", Verdict.ALLOWED)]
    (verdict,) = decided.verdicts
    assert verdict.check is not None
    assert [(one.checked_for, one.outcome.kind) for one in verdict.check.runs] == [
        (
            CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),
            CheckOutcomeKind.ALLOWED_ON_NO_LINE,
        ),
        (CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE),
    ]
