"""A work starts at its place's privacy, and its understanding may ask to look narrower.

ADR-0412's rule 1 (§3:2 to §3:5) and the ask (§4:1 to §4:5), on the activation's state and
the keeping every stage reads (:func:`~ai_assistant.orchestration.cut.keeping`): every run,
the first pass's included, is bounded by the work's starting privacy; no story link narrows
the cut; no work re-runs for having been shown a block below its starting privacy; and
understanding's ask re-runs a person's work once, its second pass and every later stage
bounded by its sight alone, where its starting privacy is anyone or names a person other
than that person (:func:`~ai_assistant.orchestration.cut.ask_answers`), and nowhere else.
Where the voices' ground also applies, the one re-run serves both. A chat set wider stands
in for a group, as §10's rows read for one person.

From PI-b3b the keeping bounds by the starting privacy only the kinds no bound store returns
(another work's entry, a call's result, a digest's findings) and a ``task`` block's live
part; every other record is held to it by the store bound to the work's sight, its
``covers`` bound (ADR-0449 §4:1, §5:1, §5:2; ADR-0457 §2:1).

The engine's end of it, each row of §10 through a chat turn, is ``test_engine_rerun``'s.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from phases_support import phases_harness, until
from story_support import AT, activation, episode, memory_of
from structlog.testing import capture_logs
from task_support import AT as TASK_AT
from task_support import activation as task_activation
from task_support import seams, spawn_effect
from test_cut import WORK_ID, _stories, _version
from test_cut_grounds import OWNERS, SAY_ALONE, WORDS
from test_phases_approvals import _ask, _frozen, _held, _Planner, _start, _tap, _until_requests
from test_phases_approvals import _harness as _approvals_harness
from test_phases_task_scheduler import _responder, _silent, _until_scheduled

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    ChannelIdentity,
    ChannelInput,
    DueNow,
    InputSender,
    NewConversation,
    PeopleSet,
    Placement,
    RoundResponse,
    Say,
    Sureness,
    TaskSpawn,
    TextChannelPayload,
    WholeTextReply,
    converted_score,
    converted_viewers,
)
from ai_assistant.orchestration.activation_state import ActivationState, admit_channel
from ai_assistant.orchestration.approvals import THE_APPROVALS
from ai_assistant.orchestration.channel_kinds import place_of
from ai_assistant.orchestration.cut import (
    GROUNDS_RERAN,
    Block,
    BlockKind,
    CutMode,
    Keeping,
    RerunGround,
    ask_answers,
    counted_run,
    grounds_reran,
    handed_round,
    handed_understanding,
    keeping,
    take_cut,
)
from ai_assistant.orchestration.said import Said
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.orchestration.task_scheduler import SCHEDULE
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing import OWNERS_SCORE, FakeMemoryStore, FakePlaceSettingsStore
from ai_assistant.testing.parties import OWNER_READ

if TYPE_CHECKING:
    from collections.abc import MutableMapping

    from ai_assistant.core.types import PlanningExchange

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
NO_ONE: Final = PeopleSet.no_one()
#: A chat shared with a friend, for §10's group rows: the owner and one other person.
WITH_A_FRIEND: Final = PeopleSet.named(people=(OWNER.people[0], "person:friend"))
UNIDENTIFIED: Final = ReadSender(InputSender(speaker=UNKNOWN))

#: The owner's record, an episode the work is not handed unasked in a place set wider.
OWNERS_EPISODE: Final = Block(kind=BlockKind.EPISODE, people=OWNER)
#: The owner's profile, shown without asking (ADR-0410 §2:1).
OWNERS_PROFILE: Final = Block(
    kind=BlockKind.PROFILE, people=OWNER, said=Said(say=OWNERS, level=Sureness.NORMAL)
)
#: What planning's look-up returned: the owner's memory.
OWNERS_FIND: Final = Block(kind=BlockKind.MEMORY, people=OWNER, fetched=True)
#: The owner's running work, another work's entry: a kind no bound store returns, which the
#: keeping as built stays over (ADR-0449 §5:1).
OWNERS_WORK: Final = Block(kind=BlockKind.WORK, people=OWNER)
#: A call's result of the owner's, as a fetch returned it: a kind no bound store returns.
OWNERS_RESULT: Final = Block(kind=BlockKind.RESULT, people=OWNER, fetched=True)
#: The work's own input, at the place's privacy.
ANYONES_INPUT: Final = Block(kind=BlockKind.INPUT, people=ANYONE)
ANYONES_MESSAGE: Final = Block(kind=BlockKind.MESSAGE, people=ANYONE)


def _work(
    label: PeopleSet, *, sender: ReadSender | None = OWNER_READ, decides: bool = False
) -> ActivationState:
    """A message in a chat whose privacy is ``label``, from ``sender``; ``None`` for none."""
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text=WORDS)),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=() if sender is None else (sender,),
        labels=(label,),
        check_decides=decides,
    )


def _approvals_work(label: PeopleSet) -> ActivationState:
    """An approval's outcome's work: no person sent it, and it has no sender."""
    return admit_channel(
        ChannelInput(target=THE_APPROVALS, payload=TextChannelPayload(text="approved")),
        None,
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        labels=(label,),
    )


def _keeping(state: ActivationState, *, decides: bool = False) -> Keeping | None:
    return keeping(
        state,
        CutMode.DECIDE,
        say_check=SayCheckMode.DECIDE if decides else SayCheckMode.COUNT,
    )


def _answers(state: ActivationState, mode: CutMode = CutMode.DECIDE) -> bool:
    return ask_answers(state, mode, say_check=SayCheckMode.COUNT)


async def _first_pass(
    state: ActivationState,
    *blocks: Block,
    asked: bool = False,
    memory: FakeMemoryStore | None = None,
    links: tuple[Any, ...] = (),
) -> list[MutableMapping[str, Any]]:
    """The first pass's version recorded and its cut taken, as the engine does, the ask
    kept first where it answers; every event its re-run would begin with."""
    sight = state.sight
    assert sight is not None
    version = _version(1, *links)
    if asked and _answers(state):
        state.asked_narrower()
    state.understood(version, limit=8)
    handed_understanding(state, 1, blocks)
    await counted_run(
        state,
        version,
        blocks,
        counting=False,
        stories=_stories().bound(sight),
        memory=(memory or FakeMemoryStore(now=lambda: AT)).bound(sight),
    )
    with capture_logs() as logs:
        grounds_reran(state)
    return logs


def _reran(logs: list[MutableMapping[str, Any]]) -> list[list[str]]:
    return [one["grounds"] for one in logs if one["event"] == GROUNDS_RERAN]


# --- rule 1: where a work starts (§3:2 to §3:4) ---------------------------------------------


@pytest.mark.parametrize("label", [ANYONE, WITH_A_FRIEND], ids=["anyone", "with-a-friend"])
def test_a_first_pass_in_a_place_set_wider_is_bounded_by_its_starting_privacy(
    label: PeopleSet,
) -> None:
    """§3:2: its first pass is put in front of only what its starting privacy admits, its
    own input and what a fetch returned never kept back; ADR-0394 §2:2 retires.

    The keeping holds the owner's running work to it; the owner's episode, a kind a bound
    store returns, it now keeps, the store bound to the work's sight holding it (ADR-0449
    §5:2, ADR-0457 §2:1). On ``main`` the floor keeping's people limb kept it back."""
    state = _work(label)

    held = _keeping(state)

    assert held is not None
    assert (held.bound, held.against, held.fetch_floor) == (label, "floor", None)
    assert not held.keeps(OWNERS_WORK)
    assert held.keeps(OWNERS_EPISODE)
    assert held.keeps(ANYONES_MESSAGE)
    assert held.keeps(Block(kind=BlockKind.INPUT, people=OWNER))
    assert held.keeps(OWNERS_RESULT)
    assert held.keeps(OWNERS_FIND)


def test_what_is_shown_without_asking_is_bounded_by_the_stores_not_the_keeping() -> None:
    """§3:5: the profile and pinned memories are put in front only where the starting
    privacy admits them; ADR-0449 §5:2, ADR-0457 §2:1: in a chat set to anyone the keeping
    keeps the owner's, kinds a bound store returns, the stores bound to the work's sight
    holding them to its ``covers`` bound. On ``main`` the floor keeping's people limb kept
    them back."""
    held = _keeping(_work(ANYONE))

    assert held is not None
    assert held.keeps(OWNERS_PROFILE)
    assert held.keeps(Block(kind=BlockKind.MEMORY, people=OWNER))


@pytest.mark.parametrize("decides", [False, True], ids=["voices-count", "voices-decide"])
def test_in_the_persons_own_private_chat_nothing_is_kept_back_and_nothing_re_runs(
    decides: bool,
) -> None:
    """The guard (§3's last paragraph, §12): the starting privacy is the owner, which admits
    everything the owner may see, so the first pass is put in front of what it was."""
    state = _work(OWNER, decides=decides)

    assert _keeping(state, decides=decides) is None
    assert not _answers(state)


async def test_no_story_link_narrows_the_cut_and_no_block_below_it_re_runs_the_work() -> None:
    """§3:3, §3:4: the link to the owner's episode is read for no privacy, so the cut stays
    the starting privacy; and a block of the first pass below it re-runs nothing."""
    state = _work(ANYONE)
    held = await memory_of(episode("a-1", placement=OWNERS_SCORE))

    logs = await _first_pass(
        state, ANYONES_INPUT, OWNERS_EPISODE, memory=held, links=(activation("a-1"),)
    )

    assert state.cut == ANYONE
    assert state.rerun_grounds == ()
    assert not state.rerun_owed
    assert _reran(logs) == []
    later = _keeping(state)
    assert later is not None
    assert (later.bound, later.against) == (ANYONE, "cut")


async def test_take_cut_reads_no_link_s_privacy() -> None:
    """§3:3: a link to the owner's episode, or one that cannot be read, leaves the floor."""
    memory = await memory_of(episode("a-1", placement=OWNERS_SCORE))
    sight = _work(ANYONE).sight
    assert sight is not None

    taken = await take_cut(
        ANYONE,
        (activation("a-1"), activation("gone")),
        first_pass=(),
        stories=None,
        memory=memory.bound(sight),
    )

    assert (taken.people, taken.links) == (ANYONE, 2)


# --- the ask (§4:3 to §4:5) ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("label", "sender", "answers"),
    [
        pytest.param(ANYONE, OWNER_READ, True, id="a-chat-set-to-anyone"),
        pytest.param(WITH_A_FRIEND, OWNER_READ, True, id="a-chat-with-a-friend"),
        pytest.param(OWNER, OWNER_READ, False, id="the-owners-own-chat"),
        pytest.param(NO_ONE, OWNER_READ, False, id="no-one"),
        pytest.param(ANYONE, UNIDENTIFIED, False, id="an-unidentified-sender"),
        pytest.param(ANYONE, None, False, id="no-sender"),
    ],
)
def test_the_ask_answers_in_a_persons_work_whose_starting_privacy_is_wider_than_them(
    label: PeopleSet, sender: ReadSender | None, *, answers: bool
) -> None:
    """§4:3: a person's work whose starting privacy is anyone or names someone other than
    that person; anywhere else it is read and nothing re-runs. §4:2: a work with no sender
    never becomes more private than it starts."""
    assert _answers(_work(label, sender=sender)) is answers


def test_an_approvals_work_and_a_counting_build_are_never_asked_into_a_re_run() -> None:
    """§4:2: an approval's outcome's work has no sender; §6:2: nothing decides while the
    mode counts."""
    assert not _answers(_approvals_work(ANYONE))
    assert not _answers(_work(ANYONE), CutMode.COUNT)


async def test_the_ask_re_runs_the_work_once_naming_the_ask() -> None:
    """§4:3, §12:3: one re-run, ``reading_grounds_reran`` naming the ask; from its second
    pass on, the work is bounded by its sight alone and is shown the owner's records and
    running work, which the cut kept back until then (the running work being a kind the
    keeping stays over, ADR-0449 §5:1)."""
    state = _work(ANYONE)

    logs = await _first_pass(state, ANYONES_INPUT, asked=True)

    owed = state.rerun_grounds
    assert owed == (RerunGround.ASK,)
    assert _reran(logs) == [["ask"]]
    before = _keeping(state)
    assert before is not None
    assert not before.keeps(OWNERS_WORK), "the cut stands until the re-run begins"

    state.rerun_begins()

    assert state.looks_narrower
    assert not state.rerun_owed, "at most once"
    after = _keeping(state)
    assert after is not None
    assert (after.bound, after.against) == (NO_ONE, "sight")
    assert after.keeps(OWNERS_WORK)
    assert after.keeps(OWNERS_EPISODE)
    assert after.keeps(OWNERS_PROFILE)


async def test_the_mark_meets_what_the_second_pass_is_shown() -> None:
    """§4:4: the ask makes the work as private as what it is then shown."""
    state = _work(ANYONE)
    await _first_pass(state, ANYONES_INPUT, asked=True)
    state.rerun_begins()

    handed_understanding(state, 2, (ANYONES_INPUT, OWNERS_EPISODE))

    assert state.mark == OWNER


@pytest.mark.parametrize("label", [OWNER, ANYONE], ids=["the-owners-own-chat", "anyone"])
async def test_an_ask_that_does_not_answer_re_runs_nothing(label: PeopleSet) -> None:
    """§4:3: in the private chat, and for an unidentified sender, the ask is read and nothing
    re-runs; the work stays at its starting privacy."""
    sender = OWNER_READ if label == OWNER else UNIDENTIFIED
    state = _work(label, sender=sender)

    logs = await _first_pass(state, ANYONES_INPUT, asked=True)

    assert not state.narrower_asked
    assert state.rerun_grounds == ()
    assert _reran(logs) == []


async def test_understanding_asks_on_its_first_run_alone() -> None:
    """§4:4: once the cut is taken, a later ask is not kept."""
    state = _work(ANYONE)
    await _first_pass(state, ANYONES_INPUT)

    state.asked_narrower()

    assert not state.narrower_asked
    assert not state.rerun_owed


async def test_both_grounds_at_once_re_run_once_and_name_both() -> None:
    """§4:5: where the voices' ground also applies, the one re-run serves both: its second
    pass keeps back what that ground keeps back, and nothing for the starting privacy."""
    state = _work(ANYONE, decides=True)

    logs = await _first_pass(state, ANYONES_INPUT, SAY_ALONE, asked=True)

    owed = state.rerun_grounds
    assert owed == (RerunGround.SAY, RerunGround.ASK)
    assert _reran(logs) == [["say", "ask"]]
    state.rerun_begins()
    after = _keeping(state, decides=True)
    assert after is not None
    assert after.keeps(OWNERS_EPISODE)
    assert not after.keeps(SAY_ALONE)
    assert not state.rerun_owed


# --- the same need met by planning's look-up (§4:1, §4:2) ------------------------------------


async def test_a_look_up_narrows_the_mark_and_re_runs_nothing() -> None:
    """§4:1: planning's fetch returns the owner's memory, never kept back; the mark meets it
    and the work does not re-run."""
    state = _work(ANYONE)
    await _first_pass(state, ANYONES_INPUT)
    held = _keeping(state)
    assert held is not None

    assert held.keeps(OWNERS_FIND)
    handed_round(state, "r-2", (OWNERS_FIND,))

    assert state.mark == OWNER
    assert not state.rerun_owed


# --- a task's occurrence and an approval's outcome start at their recorded mark (§7) ---------


def _task_spawn(mark: PeopleSet) -> TaskSpawn:
    return TaskSpawn(
        id="task:privacy",
        requesters=(OWNER_PERSON_ID,),
        setting_connection=None,
        when=DueNow(),
        instruction="check the listings",
        set_in=ChannelIdentity(channel_type="conversation", instance_id="c-1"),
        set_at=TASK_AT,
        # ADR-0417 §9:2: the mark is derived from the score, so the score reaches it.
        score=converted_score(
            Say.a_stranger(),
            Sureness.NONE,
            Placement() if mark.is_anyone else OWNERS_SCORE.model_copy(update={"reach": mark}),
        ),
    )


@pytest.mark.parametrize(
    ("mark", "schedule"),
    [
        pytest.param(ANYONE, OWNER, id="set-in-a-chat-set-to-anyone"),
        pytest.param(OWNER, ANYONE, id="the-schedule-set-to-anyone"),
    ],
)
async def test_a_tasks_occurrence_starts_at_its_tasks_mark(
    mark: PeopleSet, schedule: PeopleSet
) -> None:
    """§7:2: the occurrence arrives with its task's privacy, the mark it records, not the
    schedule's start level, so its work's floor is the task's mark."""
    settings = FakePlaceSettingsStore()
    await settings.set_starting_viewers(place_of(SCHEDULE), converted_viewers(schedule))
    harness = phases_harness(
        _responder(_silent, _silent), task_scheduler=seams(), place_settings=settings
    )
    spawned = await harness.plans.write_scheduled_task(
        _task_spawn(mark),
        spawn_effect(task_activation()),
        match=None,
        replace_any=True,
        chain_limit=10,
        pending_limit=50,
    )
    assert spawned.task is not None
    assert spawned.task.mark == mark
    await harness.engine.start()
    try:
        (scheduled,) = await _until_scheduled(harness, 1)
    finally:
        await harness.engine.aclose()

    record = scheduled.processing_record
    assert record is not None
    assert record.trigger.labels == (mark,)
    assert record.floor == mark


async def test_an_approvals_outcome_starts_at_its_requests_mark() -> None:
    """§7:3: the outcome arrives with its request's privacy, the mark it records, not the
    approvals' start level."""

    async def person(exchange: PlanningExchange) -> RoundResponse:
        return RoundResponse(calls=(_ask(),)) if not exchange.steps else RoundResponse()

    async def approval(_exchange: PlanningExchange) -> RoundResponse:
        return RoundResponse()

    settings = FakePlaceSettingsStore()
    await settings.set_starting_viewers(place_of(THE_APPROVALS), converted_viewers(ANYONE))
    harness = _approvals_harness(_Planner(person, approval), place_settings=settings)
    await harness.engine.start()
    try:
        await _start(harness)
        (request,) = await _until_requests(harness, 1)
        await _frozen(harness, str(request.activation_id))
        await _tap(harness, request)

        async def pushed() -> bool:
            return (await _held(harness, str(request.id))).pushed_to is not None

        await until(pushed, what="the outcome to be pushed")
        outcome = (await _held(harness, str(request.id))).pushed_to
        assert outcome is not None
        own = await _frozen(harness, outcome)
    finally:
        await harness.engine.aclose()

    record = own.processing_record
    assert record is not None
    assert request.mark != ANYONE, "the premise: the request's mark is not the approvals' level"
    assert record.trigger.labels == (request.mark,)
    assert record.floor == request.mark
