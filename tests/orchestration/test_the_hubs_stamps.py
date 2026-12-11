"""The hub's stamps: kept steps of every activation's score from admission (lane PT-a).

ADR-0445 §2:2, §6:2, §6:3 (with ADR-0420 §10:3's first limb, §10:6, ADR-0424 §2:1, §2:3 and
ADR-0438 §7:3): ``HUB_STAMP`` for every declaration the running hub makes, every connection
that is no chat, the system prompt, the time, every block hub code writes from nothing
private and ``run_approved`` is in every activation's score from admission, as kept steps a
re-run keeps; no chat's own stamp is among them.

What that changes is ADR-0445 §2's note "What PT-a changes" and §13's rows 17 and 18, each
evaluated here over the starts production makes, and an expiry's work built directly, every
work built twice, once as ``main`` builds it (no kept step of the hub's) and once as this
build does: no derived value moves, every check holds one more voice, the hub's, ``skipped``,
and no verdict moves, and each write scored from the activation's score gains ``entity:hub``
among its holders. What moves beyond them is ADR-0450's (§5's rows): a stored story narrowed
later (§2:1), pinned here through the real story store, and ``_unknown_alone``'s reading of a
skipped voice, which no production work reaches (§3:1), pinned here as a test of the function.
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING, Final

import pytest
from test_q1_outcomes import (
    AT,
    EVENT,
    KIND,
    SOMEONE_ELSE,
    TABLES,
    WORK_ID,
    _approved,
    _hub_chat,
    _line,
    _line_message,
    _spawned,
    _spawner,
    _tap,
    _task_work,
    _World,
)
from test_said import _joined, _version

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    HUB_STAMP,
    OWNER_PERSON_ID,
    UNKNOWN,
    AuthorityCheck,
    ChannelInput,
    FixedGround,
    IdentityKind,
    InputSender,
    PeopleSet,
    Placement,
    PlacementSetter,
    Say,
    Score,
    Sureness,
    TextChannelPayload,
    VoiceCheck,
    VoiceOutcome,
    derived_home,
    derived_level,
    derived_placement,
    derived_reach,
    derived_say,
    holders_of,
    identity_kind,
    privacy_of,
    with_hubs_stamp,
)
from ai_assistant.orchestration import activation_state
from ai_assistant.orchestration.activation_state import (
    HUBS_SHOWN,
    ActivationState,
    ShownSource,
    admit_channel,
)
from ai_assistant.orchestration.approvals import THE_APPROVALS, tap_said
from ai_assistant.orchestration.authority_check import check_authority
from ai_assistant.orchestration.cut import (
    Block,
    BlockKind,
    RunBlocks,
    TakenCut,
    handed_understanding,
)
from ai_assistant.orchestration.said import NOTHING, UNRULED
from ai_assistant.orchestration.task_scheduler import SPAWN
from ai_assistant.orchestration.work_facts import NO_LINK, ReadSender
from ai_assistant.testing.parties import OWNER_READ

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterator

#: Where a write is made in the probe: the owner's, anyone's, and the owner beside another.
_PLACEMENTS: Final = (
    Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED),
    Placement(),
    Placement(
        reach=PeopleSet.named(people=(OWNER_PERSON_ID, SOMEONE_ELSE)),
        set_by=PlacementSetter.DERIVED,
    ),
)

#: The hub's voice as a check holds it from this build (ADR-0445 §13's row 17).
_HUBS_VOICE: Final = VoiceCheck(
    speaker=HUB_ENTITY_ID, sureness=Sureness.NORMAL, outcome=VoiceOutcome.SKIPPED
)


@contextlib.contextmanager
def _as_on_main() -> Iterator[None]:
    """Build works as ``main`` builds them: no kept step of the hub's in any score."""
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(activation_state, "HUBS_SHOWN", ())
        yield


# --- the starts production makes -------------------------------------------------------------


def _owners() -> ActivationState:
    """The owner's message in their hub chat, from their linked device."""
    return _hub_chat(OWNER_READ)


def _another_persons() -> ActivationState:
    """A person the hub does not admit, read as unidentified (ADR-0439 §5:2)."""
    return _hub_chat(ReadSender.of(SOMEONE_ELSE, Sureness.NORMAL))


def _unidentified() -> ActivationState:
    """A sender whose link reads at none: Unknown its one requester."""
    return _hub_chat(ReadSender.of(None, Sureness.NONE))


def _strangers() -> ActivationState:
    """An unlinked device's message in the owner's hub chat: no link at all."""
    return _hub_chat(NO_LINK)


def _an_entitys() -> ActivationState:
    """An entity linked to an account, which the hub reads as unidentified."""
    return _hub_chat(ReadSender(InputSender(speaker="entity:doorbell"), Sureness.NORMAL))


def _a_forward_on_the_line() -> ActivationState:
    """The owner's own words and a forward on the line: the owner beside a stranger."""
    return _line(
        _line_message("fwd", 1, Sureness.NORMAL, forward=True),
        _line_message("see", 2, Sureness.NORMAL, forward=False),
    )


def _an_events() -> ActivationState:
    """An informational event's work, as the engine admits one: a stranger's at none."""
    return admit_channel(
        ChannelInput(target=EVENT, payload=TextChannelPayload(text="the dentist at three")),
        None,
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        said=(Say.a_stranger(), Sureness.NONE),
        check_decides=True,
    )


def _owners_shown_the_hubs_text() -> ActivationState:
    """The owner's work shown a value code sets: the hub's stamp already in ``main``'s."""
    state = _owners()
    state.ran(
        RunBlocks(
            stage="planning",
            run="round:1",
            blocks=(Block(kind=BlockKind.TASK, people=PeopleSet.owner(), said=NOTHING),),
        )
    )
    return state


def _owners_shown_a_page() -> ActivationState:
    """The owner's work shown a page anyone wrote: Unknown beside the owner."""
    state = _owners()
    state.ran(
        RunBlocks(
            stage="planning",
            run="round:1",
            blocks=(Block(kind=BlockKind.RESULT, people=PeopleSet.anyone(), said=UNRULED),),
        )
    )
    return state


def _taking_anothers_inputs() -> ActivationState:
    """The owner's work that takes another's inputs in, its lowering with them."""
    state = _owners()
    state.take_inputs((_joined(Say.a_stranger(), Sureness.NONE),), merged=())
    return state


_STARTS: Final[dict[str, Callable[[], ActivationState]]] = {
    "the-owners": _owners,
    "another-persons": _another_persons,
    "an-unidentified-senders": _unidentified,
    "a-strangers": _strangers,
    "an-entitys": _an_entitys,
    "a-forward-on-the-line": _a_forward_on_the_line,
    "an-informational-events": _an_events,
    "the-owners-shown-the-hubs-text": _owners_shown_the_hubs_text,
    "the-owners-shown-a-page": _owners_shown_a_page,
    "taking-anothers-inputs": _taking_anothers_inputs,
}


async def _spawned_works() -> ActivationState:
    """A list work: a task's occurrence, its task spawned by the owner's work."""
    world = _World()
    setting = _owners()
    task = await _spawned(world, setting, _spawner(setting, authority=OWNER_PERSON_ID))
    return _task_work(task)


async def _a_taps_outcome() -> ActivationState:
    """An approved tap's work, its tapper the owner at normal, holding its request's ticket."""
    world = _World()
    tap = _tap(Sureness.NORMAL)
    request = await _approved(world, SPAWN, {"instruction": "check back"}, tap)
    state = admit_channel(
        ChannelInput(target=THE_APPROVALS, payload=TextChannelPayload(text="approved")),
        None,
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        said=tap_said(request, tap),
        tap=tap,
        labels=(request.mark,),
        check_decides=True,
    )
    state.asked_places = ("c-1",)
    return state


async def _an_expirys() -> ActivationState:
    """An expiry's work, built directly: its request's say and level, no tap, Unknown its
    requester. No production start: an expiry starts no work (ADR-0403 §2:1, ADR-0450 §3)."""
    world = _World()
    request = await _approved(world, SPAWN, {"instruction": "check back"}, _tap(Sureness.NORMAL))
    return admit_channel(
        ChannelInput(target=THE_APPROVALS, payload=TextChannelPayload(text="expired")),
        None,
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        said=(request.say, request.level),
        labels=(request.mark,),
        check_decides=True,
    )


_LATER_STARTS: Final[dict[str, Callable[[], Awaitable[ActivationState]]]] = {
    "a-spawned-tasks-occurrence": _spawned_works,
    "a-taps-outcome": _a_taps_outcome,
    "an-expirys": _an_expirys,
}


# --- what is compared ----------------------------------------------------------------------


def _home(score: Score) -> object:
    """The derived home, or the error a score two persons speak in gives (ADR-0417 §9)."""
    try:
        return derived_home(score)
    except ValueError as error:
        return type(error)


def _derived(score: Score) -> tuple[object, ...]:
    """The six values ADR-0445 §2's note names, as a score gives them."""
    return (
        privacy_of(score),
        derived_say(score),
        derived_level(score),
        derived_reach(score),
        derived_placement(score),
        _home(score),
    )


#: A trusted entity the probe's person requesters mark, as ``IdentityStore.trusted_by`` reads one.
_TRUSTED: Final = "entity:doorbell"

#: The check's arguments as the probe passes them: none trusted and no fixed ground, then
#: production's, each person requester trusting an entity and a fixed ground found, under
#: which every voice the check does not skip must be ``confirmed`` (ADR-0418 §6:5).
_ARGUMENTS: Final = {
    "bare": ((), ()),
    "as_production": ((_TRUSTED,), (FixedGround.DELIBERATE_REPEAT,)),
}


def _checks(state: ActivationState) -> dict[str, AuthorityCheck | type[Exception]]:
    """ADR-0418 §6's check of a call of the kind under each table, as the authorizer runs it
    over the work's requesters and its checked score (ADR-0441 §4:1), with each set of
    :data:`_ARGUMENTS`."""
    requesters = state.requesters
    assert requesters is not None
    made: dict[str, AuthorityCheck | type[Exception]] = {}
    for arguments, (entities, grounds) in _ARGUMENTS.items():
        trusted = {
            one: entities
            for one in requesters
            if isinstance(one, str) and identity_kind(one) is IdentityKind.PERSON
        }
        for name, table in TABLES.items():
            try:
                made[f"{arguments}/{name}"] = check_authority(
                    KIND,
                    table,
                    score=state.checked_score(),
                    requesters=requesters,
                    trusted=trusted,
                    fixed_grounds=grounds,
                )
            except ValueError as error:
                made[f"{arguments}/{name}"] = type(error)
    return made


def _compared(main: ActivationState, built: ActivationState) -> None:
    """Every effect ADR-0445 §2's note lists, ``main``'s work against this build's."""
    before, after = main.activation_score, built.activation_score
    assert (main.shown_stamps, built.shown_stamps) == ((), HUBS_SHOWN), "the premise"
    # §6:2: the kept steps are in the score, every stamp once, and nothing else is added.
    assert after == with_hubs_stamp(before)
    # The case to test hardest: the hub is never the score's only speaker, so no "the hub
    # alone" reading of a derivation is reached through the kept step.
    assert holders_of(before) - {HUB_ENTITY_ID}, "the premise: a stamp of another speaker"
    assert _derived(after) == _derived(before)
    assert _derived(built.checked_score()) == _derived(main.checked_score())
    assert _derived(built.carried_score()) == _derived(main.carried_score())
    # The fold, the mark and the work's facts take no stamp of the hub's.
    assert built.said_now() == main.said_now()
    assert built.mark == main.mark
    assert built.work_facts == main.work_facts
    # §13's row 18: each write the activation's score scores gains the hub among its holders
    # and moves no derived value.
    for placement in _PLACEMENTS:
        was, now = main.written_now().at(placement), built.written_now().at(placement)
        assert _derived(now) == _derived(was), placement
        assert holders_of(now) == holders_of(was) | {HUB_ENTITY_ID}, placement
        assert with_hubs_stamp(now) == with_hubs_stamp(was), "an effect record's, unchanged"
    # §13's row 17: one more voice, the hub's, skipped; no verdict, row, addressee or ground.
    checked_before, checked_after = _checks(main), _checks(built)
    assert checked_before.keys() == checked_after.keys()
    for name, was_checked in checked_before.items():
        now_checked = checked_after[name]
        if not isinstance(was_checked, AuthorityCheck):
            assert now_checked == was_checked, name
            continue
        assert isinstance(now_checked, AuthorityCheck), name
        held = [one for one in was_checked.voices if one.speaker == HUB_ENTITY_ID]
        assert held in ([], [_HUBS_VOICE]), "the hub's voice, where held, is skipped"
        extra = [one for one in now_checked.voices if one not in was_checked.voices]
        assert extra == ([] if held else [_HUBS_VOICE]), name
        assert now_checked.model_copy(update={"voices": was_checked.voices}) == was_checked


# --- the kept steps -------------------------------------------------------------------------


def test_one_kept_step_for_each_source_each_the_hubs_stamp() -> None:
    """§2:2, §6:3: a step for each source, each ``HUB_STAMP``; no chat's own stamp is one."""
    assert [one.source for one in HUBS_SHOWN] == list(ShownSource)
    assert {one.stamp for one in HUBS_SHOWN} == {HUB_STAMP}
    assert set(ShownSource) == {
        ShownSource.DECLARATIONS,
        ShownSource.CONNECTIONS,
        ShownSource.SYSTEM_PROMPT,
        ShownSource.TIME,
        ShownSource.HUB_TEXT,
        ShownSource.RUN_APPROVED,
    }


@pytest.mark.parametrize("start", list(_STARTS), ids=list(_STARTS))
def test_every_start_holds_the_kept_steps_from_admission(start: str) -> None:
    """§6:2, ADR-0420 §10:6: from admission, whether or not what they stamp is used."""
    state = _STARTS[start]()
    assert state.shown_stamps == HUBS_SHOWN
    assert HUB_STAMP in state.activation_score.stamps
    assert HUB_STAMP in state.checked_score().stamps
    assert HUB_STAMP in state.carried_score().stamps


def test_a_re_run_keeps_the_kept_steps() -> None:
    """§6:2: no run's block is one, so the re-run's discount (ADR-0438 §2:6) reaches none."""
    state = _owners()
    page = Block(kind=BlockKind.MEMORY, people=PeopleSet.anyone(), said=UNRULED)
    handed_understanding(state, 1, (page,))
    state.understood(_version(1), limit=4)
    state.take_cut(TakenCut(people=PeopleSet.owner(), links=0, unread=0, first_pass=(page,)))
    state.rerun_begins()
    assert state.shown_stamps == HUBS_SHOWN
    assert HUB_STAMP in state.activation_score.stamps
    assert UNKNOWN not in holders_of(state.activation_score), "the first pass's page went"


def test_the_kept_steps_are_told_apart_from_the_trigger_a_join_and_the_lowering() -> None:
    """§6:2: the steps the score records are kept apart: the trigger's score, each join's,
    lane M's lowering (``lowered``) and the hub's (``shown_stamps``)."""
    state = _taking_anothers_inputs()
    assert HUB_STAMP not in state.trigger.score.stamps
    assert all(HUB_STAMP not in one.score.stamps for one in state.joined)
    assert HUB_STAMP not in state.lowered
    assert {one.stamp for one in state.shown_stamps} == {HUB_STAMP}


# --- what PT-a changes, start by start ------------------------------------------------------


@pytest.mark.parametrize("start", list(_STARTS), ids=list(_STARTS))
def test_no_derived_value_or_verdict_moves(start: str) -> None:
    """ADR-0445 §2's note, §13's rows 17 and 18, for each start production makes."""
    with _as_on_main():
        main = _STARTS[start]()
    _compared(main, _STARTS[start]())


@pytest.mark.parametrize("start", list(_LATER_STARTS), ids=list(_LATER_STARTS))
async def test_no_derived_value_or_verdict_moves_for_a_task_a_tap_or_an_expiry(start: str) -> None:
    """The same for the works a task, a tap and an expiry start: the task's spawn, its
    effect record and its occurrence's trigger are each built as ``main`` builds them."""
    with _as_on_main():
        main = await _LATER_STARTS[start]()
    _compared(main, await _LATER_STARTS[start]())


def test_lowering_and_the_kept_steps_together_move_nothing_more() -> None:
    """Lane M's lowering beside the kept steps: each is its own step, and the hub's moves
    nothing the lowering left."""
    from test_the_lowering import _version as _doubted  # noqa: PLC0415

    from ai_assistant.core.types import RequesterDoubt  # noqa: PLC0415

    for doubt in RequesterDoubt:
        with _as_on_main():
            main = _owners()
            main.understood(_doubted(1, doubt), limit=4)
        built = _owners()
        built.understood(_doubted(1, doubt), limit=4)
        _compared(main, built)


def test_a_record_already_holding_the_hubs_stamp_holds_it_once() -> None:
    """A score is a set (ADR-0417 §4:4): an effect record's ``with_hubs_stamp`` over a score
    the kept step already put the hub in adds nothing."""
    built = _owners()
    written = built.written_now().at(_PLACEMENTS[0])
    assert with_hubs_stamp(written) == written
    assert [one for one in written.stamps if one == HUB_STAMP] == [HUB_STAMP]


def test_a_record_as_read_by_the_hub_stays_a_hold_of_the_hubs() -> None:
    """A block hub code builds from what it read keeps what ADR-0438 §2:3 gives it
    (ADR-0445 §2:4): its contribution is untouched by the kept steps."""
    block = Block(kind=BlockKind.TASK, people=PeopleSet.owner(), said=NOTHING)
    with _as_on_main():
        was = block.contribution
    assert block.contribution == was


def test_under_productions_arguments_the_hub_stays_skipped() -> None:
    """With a trusted entity marked and a fixed ground found, as the authorizer passes them,
    the hub's voice is still skipped, never one the ground asks to be ``confirmed``: so the
    comparison above is not vacuous for production's arguments."""
    for name, made in _checks(_owners()).items():
        if not name.startswith("as_production/"):
            continue
        assert isinstance(made, AuthorityCheck), name
        assert [one for one in made.voices if one.speaker == HUB_ENTITY_ID] == [_HUBS_VOICE]


# --- a story narrowed later ---------------------------------------------------------------

#: A placement that reaches no one: a changing write's, where the work's mark is no one.
_NO_ONE: Final = Placement(reach=PeopleSet.no_one(), set_by=PlacementSetter.DERIVED)


async def _narrowed(score: Score, *receivers: Score) -> tuple[Score, ...]:
    """A story started with ``score`` in the real story store, each of ``receivers`` a story
    holding it as a member, then the story linked by a work whose changing write reaches no
    one (``story_links._Writes``' score, ``rule_score`` of the work's mark): the story's
    header score after the store narrows it, then each receiver's, the narrowing passed on
    to it (ADR-0433 §2:2)."""
    from ai_assistant.core.types import (  # noqa: PLC0415
        StoryActor,
        StoryMember,
        StoryMemberKind,
        rule_score,
    )
    from ai_assistant.memory.story_store import SqliteStoryStore  # noqa: PLC0415

    store = SqliteStoryStore(path=":memory:")
    try:
        made = await store.create(
            [StoryMember(kind=StoryMemberKind.ACTIVATION, id="act-1")],
            score=score,
            actor=StoryActor.UNDERSTANDING,
            trigger="act-1",
        )
        assert made.story_id is not None
        holding = []
        for at, receiver in enumerate(receivers):
            held = await store.create(
                [StoryMember(kind=StoryMemberKind.STORY, id=made.story_id)],
                score=receiver,
                actor=StoryActor.UNDERSTANDING,
                trigger=f"act-r{at}",
            )
            assert held.story_id is not None
            holding.append(held.story_id)
        linked = await store.link(
            made.story_id,
            [StoryMember(kind=StoryMemberKind.ACTIVATION, id="act-2")],
            actor=StoryActor.UNDERSTANDING,
            trigger="act-2",
            score=rule_score(_NO_ONE),
        )
        assert linked.refusal is None
        scores = []
        for story_id in (made.story_id, *holding):
            header = await store.header(story_id)
            assert header is not None
            scores.append(header.score)
        return tuple(scores)
    finally:
        store.close()


async def test_a_story_narrowed_later_to_viewers_leaving_the_owner_out_keeps_no_one() -> None:
    """ADR-0450 §2:1: a story the owner's work started, whose header held the owner alone on
    ``main``, holds the hub beside them from this build. A later narrowing to viewers that
    leave the owner out keeps a record's one speaker that is not Unknown among its viewers
    (ADR-0417 §4:3), so on ``main`` it keeps the owner; with two speakers it is the meet, and
    the story reaches no one. Each story it is passed on to narrows under its own speakers:
    one whose header holds the owner beside the hub reaches no one where ``main``, handed the
    owner, keeps the owner; one whose header holds the owner alone, as a story the owner's
    command created does, keeps the owner in both builds. Narrower, never wider."""
    with _as_on_main():
        was = _owners().written_now().at(_PLACEMENTS[0])
    now = _owners().written_now().at(_PLACEMENTS[0])
    assert holders_of(was) == {OWNER_PERSON_ID}, "the premise: main's header, the owner's alone"
    assert holders_of(now) == {OWNER_PERSON_ID, HUB_ENTITY_ID}
    assert privacy_of(was) == privacy_of(now), "the same when written"
    assert derived_reach(was) == derived_reach(now) == PeopleSet.owner()
    # The receivers: one of the owner alone, and one of the owner beside the hub.
    on_main = await _narrowed(was, was, now)
    built = await _narrowed(now, was, now)
    assert [derived_reach(one) for one in on_main] == [PeopleSet.owner()] * 3
    assert [privacy_of(one).names for one in on_main] == [(OWNER_PERSON_ID,)] * 3
    assert [derived_reach(one) for one in built] == [
        PeopleSet.no_one(),
        PeopleSet.owner(),
        PeopleSet.no_one(),
    ]
    assert privacy_of(built[0]).names == ()
    assert privacy_of(built[1]).names == (OWNER_PERSON_ID,)


# --- what reads a check's voices ------------------------------------------------------------


def _an_expiry_at_none() -> ActivationState:
    """An expiry's work whose request was raised at none, built directly: its trigger holds
    Unknown alone, Unknown its one requester, so the check runs for Unknown's voice. No
    production work has Unknown its only requester (ADR-0450 §3:1)."""
    return admit_channel(
        ChannelInput(target=THE_APPROVALS, payload=TextChannelPayload(text="expired")),
        None,
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        said=(Say.owner(), Sureness.NONE),
        labels=(PeopleSet.owner(),),
        check_decides=True,
    )


async def test_an_approvals_work_with_its_asking_unread_still_says_so() -> None:
    """A test of the function, of a reading no production work reaches (ADR-0450 §3:1):
    ADR-0382 §4:4's reason is a work no person requested, a check of Unknown's voice and no
    other (``_unknown_alone``); the hub's voice, skipped in every check from this build, is
    no other, so the reason is given. Read without the skipped voice, it would say "nothing
    allows it" in place of where the request was asked."""
    from dataclasses import replace  # noqa: PLC0415

    from test_authorizer_check import _LINE, _approvals_texts, _Hub, _tables  # noqa: PLC0415

    from ai_assistant.core.types import CallKind  # noqa: PLC0415
    from ai_assistant.orchestration import authorizer  # noqa: PLC0415
    from ai_assistant.orchestration.approvals import AskedFrom  # noqa: PLC0415

    tables = await _tables()
    await tables.set_default_rows(
        CallKind(capability="send_text", name="to_household"),
        Sureness.NORMAL,
        unknown_may=False,
        by=OWNER_PERSON_ID,
    )
    hub = _Hub(tables=tables)
    round_ = _approvals_texts(_LINE, asked=AskedFrom(read=False), listed=(_LINE,))
    with _as_on_main():
        main = _an_expiry_at_none()
    built = _an_expiry_at_none()
    reasons = []
    for state in (main, built):
        decided = await hub.authorize(
            replace(round_, requesters=state.requesters, score=state.checked_score())
        )
        (refused,) = decided.call_messages
        assert refused.authority is not None
        reasons.append((refused.allowed, refused.reason))
        assert authorizer._unknown_alone(refused.authority)
    assert reasons == [(False, authorizer._ASKED_UNREAD)] * 2
    assert HUB_ENTITY_ID in {one.speaker for one in built.checked_score().stamps}
