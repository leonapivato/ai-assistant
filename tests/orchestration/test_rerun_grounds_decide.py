"""The re-run's say's ground decides where both modes do (ADR-0398 §4:5 to §4:7, §6).

On the activation's state: where the cut's mode and the work's one reading of the check's
both decide, read once as the cut is taken
(:attr:`~ai_assistant.orchestration.cut.TakenCut.grounds_decide`), the re-run is owed on
either of the two grounds, the audience's and the say's, once whichever apply
(:attr:`~ai_assistant.orchestration.activation_state.ActivationState.rerun_grounds`); every
run after the cut keeps back a block below it on either, a fetch staying a fetch
(:func:`~ai_assistant.orchestration.cut.keeping`); a later join widens the cut's say and
makes nothing re-run; one event names the grounds of a re-run
(:func:`~ai_assistant.orchestration.cut.grounds_reran`, the coordinator's ruling R2); and
§6:3's two counting events stop. In every other build nothing changes (§6:2).

No block is below a work's cut for its level (ADR-0407 §9:1): a block at a lower level than
the work's owes no re-run and is kept back by no run, in any build, and no event names a
level (§16:3).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from story_support import AT
from structlog.testing import capture_logs
from test_cut_grounds import (
    BOTH,
    FORWARD,
    LEVEL_ALONE,
    OWNERS,
    OWNERS_INPUT,
    OWNERS_MESSAGE,
    OWNERS_PROFILE,
    REPLY_AFTER_SEARCH,
    SAY_ALONE,
    STRANGER,
    WORDS,
    WORK_ID,
    _as_logged,
    _joined,
    _stories,
    _version,
)

from ai_assistant.core.types import (
    ChannelInput,
    NewConversation,
    PeopleSet,
    Say,
    Sureness,
    TextChannelPayload,
    WholeTextReply,
)
from ai_assistant.orchestration.activation_state import ActivationState, admit_channel
from ai_assistant.orchestration.cut import (
    GROUNDS_CUT_COUNTED,
    GROUNDS_RERAN,
    GROUNDS_RUN_COUNTED,
    Block,
    BlockKind,
    BuiltFrom,
    CutMode,
    Findings,
    RawResult,
    RerunGround,
    counted_digest,
    counted_round,
    counted_run,
    grounds_reran,
    handed_understanding,
    keeping,
)
from ai_assistant.orchestration.said import Recorded, Said
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.testing import FakeMemoryStore
from ai_assistant.testing.parties import OWNER_SENDER

if TYPE_CHECKING:
    from collections.abc import MutableMapping

    from ai_assistant.core.types import LevelField, SayField

pytestmark = pytest.mark.anyio

OWNER: Final = PeopleSet.owner()
ANYONE: Final = PeopleSet.anyone()

#: The four builds: (the cut's mode counts, the check's mode decides). The grounds decide in
#: the last alone (ADR-0398 §6:1).
BUILDS: Final = pytest.mark.parametrize(
    ("counting", "decides"),
    [
        pytest.param(True, False, id="both-count"),
        pytest.param(True, True, id="the-cut-counts"),
        pytest.param(False, False, id="the-check-counts"),
        pytest.param(False, True, id="both-decide"),
    ],
)

#: Below the cut on the audience's ground alone: the owner's, said and levelled as the
#: owner's chat is, under a cut of anyone.
AUDIENCE_ALONE: Final = Block(
    kind=BlockKind.EPISODE, people=OWNER, said=Said(say=OWNERS, level=Sureness.NORMAL)
)
#: Below the cut on the say's ground alone, anyone's: a stranger's say, at no lower level.
STRANGER_FOR_ANYONE: Final = Block(
    kind=BlockKind.MESSAGE, people=ANYONE, said=Said(say=STRANGER, level=Sureness.NORMAL)
)
#: What a fetch returned, below the cut on the say's ground: never kept back for it.
FETCHED_FORWARD: Final = Block(kind=BlockKind.RESULT, people=OWNER, fetched=True, said=FORWARD.said)


def _work(
    *labels: PeopleSet,
    decides: bool,
    said: tuple[SayField, LevelField] | None = None,
) -> ActivationState:
    """The owner's message in their private chat, or an input carrying ``said``."""
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text=WORDS)),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=() if said is not None else (OWNER_SENDER,),
        labels=labels or (OWNER,),
        check_decides=decides,
        said=said,
    )


async def _first_pass(
    state: ActivationState, blocks: tuple[Block, ...], *, counting: bool, relayed: bool = False
) -> list[MutableMapping[str, Any]]:
    """Record the first pass's version and take its cut as the engine does; every event."""
    version = _version(1).model_copy(update={"relayed": relayed})
    state.understood(version, limit=8)
    return await _counted(state, version.version, blocks, counting=counting)


async def _counted(
    state: ActivationState, version: int, blocks: tuple[Block, ...], *, counting: bool
) -> list[MutableMapping[str, Any]]:
    sight = state.sight
    assert sight is not None
    handed_understanding(state, version, blocks)
    with capture_logs() as logs:
        await counted_run(
            state,
            _version(version),
            blocks,
            counting=counting,
            stories=_stories().bound(sight),
            memory=FakeMemoryStore(now=lambda: AT).bound(sight),
        )
    return logs


def _keeping(state: ActivationState, *, counting: bool, decides: bool) -> Any:
    """The keeping a run of the work is bounded by, as the engine builds it."""
    return keeping(
        state,
        CutMode.COUNT if counting else CutMode.DECIDE,
        say_check=SayCheckMode.DECIDE if decides else SayCheckMode.COUNT,
    )


def _events(logs: list[MutableMapping[str, Any]], *names: str) -> list[MutableMapping[str, Any]]:
    return [one for one in logs if one["event"] in names]


# --- whether it is owed, and on which grounds (§4:6, §6:2) -----------------------------------


@BUILDS
@pytest.mark.parametrize(
    ("block", "grounds"),
    [
        pytest.param(SAY_ALONE, (RerunGround.SAY,), id="the-say-alone"),
        pytest.param(LEVEL_ALONE, (), id="a-lower-level-alone"),
        pytest.param(REPLY_AFTER_SEARCH, (), id="a-reply-after-a-search"),
        pytest.param(FORWARD, (RerunGround.SAY,), id="a-forward"),
    ],
)
async def test_the_re_run_is_owed_on_the_say_s_ground_only_where_both_modes_decide(
    block: Block, grounds: tuple[RerunGround, ...], *, counting: bool, decides: bool
) -> None:
    """§4:6 where both decide; §6:2 in every other build: no ground of §4 is answered on.
    A block at a lower level than the work's owes no re-run for that, in any build
    (ADR-0407 §9:1)."""
    state = _work(OWNER, decides=decides)

    await _first_pass(state, (OWNERS_INPUT, block), counting=counting)

    deciding = decides and not counting
    taken = state.taken_cut
    assert taken is not None
    assert taken.grounds_decide is deciding
    assert state.rerun_grounds == (grounds if deciding else ())
    assert state.rerun_owed is (deciding and bool(grounds))


async def test_a_block_below_on_the_audience_s_and_another_on_the_say_s_owe_one_re_run() -> None:
    """§4:6: a work re-runs once whichever grounds apply; never a second re-run."""
    state = _work(ANYONE, decides=True)
    await _first_pass(state, (OWNERS_INPUT, AUDIENCE_ALONE, STRANGER_FOR_ANYONE), counting=False)

    owed = state.rerun_grounds
    state.rerun_begins()

    assert owed == (RerunGround.AUDIENCE, RerunGround.SAY)
    assert not state.rerun_grounds
    assert not state.rerun_owed
    with pytest.raises(RuntimeError, match="re-runs once"):
        state.rerun_begins()


@BUILDS
async def test_the_owner_s_own_words_in_their_own_chat_owe_no_re_run_and_keep_everything(
    *, counting: bool, decides: bool
) -> None:
    """#3798 "nothing changes", ADR-0398 §4's note: in the owner's private chat with nothing
    outside every record is the owner's or adds no one; no ground answers, in any build,
    and no run after the cut is shown less."""
    state = _work(OWNER, decides=decides)
    shown = (OWNERS_INPUT, OWNERS_MESSAGE, OWNERS_PROFILE)

    await _first_pass(state, shown, counting=counting)

    assert state.cut_say == OWNERS
    assert state.rerun_grounds == ()
    held = _keeping(state, counting=counting, decides=decides)
    if counting:
        assert held is None
    else:
        assert all(held.keeps(one) for one in shown)


# --- what every run after the cut keeps back (§4:6) -------------------------------------------


@BUILDS
async def test_every_run_after_the_cut_keeps_back_a_block_below_it_on_either_ground_once_deciding(
    *, counting: bool, decides: bool
) -> None:
    """§4:6: no later stage is put in front of a block below the cut on either ground; the
    work's own input is never below it, and a fetch stays a fetch. A block at a lower level
    than the work's is shed by no run, in any build (ADR-0407 §9:1). In every other build
    the keeping is as built: none while the cut counts, the audience's alone otherwise."""
    state = _work(OWNER, decides=decides)
    await _first_pass(state, (OWNERS_INPUT, OWNERS_MESSAGE), counting=counting)
    held = _keeping(state, counting=counting, decides=decides)

    if counting:
        assert held is None
        return
    assert held is not None
    for kept in (OWNERS_INPUT, OWNERS_MESSAGE, OWNERS_PROFILE, FETCHED_FORWARD):
        assert held.keeps(kept)
    for lower in (LEVEL_ALONE, REPLY_AFTER_SEARCH):
        assert held.keeps(lower)
    further = (SAY_ALONE, FORWARD)
    assert [held.keeps(one) for one in further] == [not decides] * len(further)


async def test_a_record_is_kept_back_by_its_own_say_alone_once_deciding() -> None:
    """A stage decides a record from its source (``keeps_source``), its say read from it as
    its block is listed, never its level (ADR-0407 §9:1); a people set alone adds no one;
    what a fetch returned is kept."""
    state = _work(OWNER, decides=True)
    await _first_pass(state, (OWNERS_INPUT,), counting=False)
    held = _keeping(state, counting=False, decides=True)
    assert held is not None

    weak = Recorded(people=OWNER, said=Said(say=OWNERS, level=Sureness.WEAK))
    stranger = Recorded(people=OWNER, said=Said(say=STRANGER, level=Sureness.NORMAL))
    owners = Recorded(people=OWNER, said=Said(say=OWNERS, level=Sureness.NORMAL))
    assert held.keeps_source(BlockKind.MEMORY, weak)
    assert not held.keeps_source(BlockKind.MEMORY, stranger)
    assert held.keeps_source(BlockKind.EVIDENCE, Findings(built_from=BuiltFrom((owners,))))
    assert held.keeps_source(BlockKind.MEMORY, owners)
    assert held.keeps_source(BlockKind.STANDING, OWNER)
    assert held.keeps_source(BlockKind.RESULT, RawResult("search_web"), fetched=True)
    findings = Findings(built_from=BuiltFrom((owners,)))
    assert held.keeps_source(BlockKind.EVIDENCE, findings, fetched=True)


# --- a later join (§4:5) -------------------------------------------------------------------------


async def test_a_later_join_widens_the_cut_s_say_and_makes_nothing_re_run_once_deciding() -> None:
    """§4:5, as built by the count, holds once deciding: a join takes its say into the
    cut's, owes no re-run, and later runs keep what it now admits."""
    state = _work(OWNER, decides=True)
    await _first_pass(state, (OWNERS_INPUT, OWNERS_MESSAGE), counting=False)
    held = _keeping(state, counting=False, decides=True)
    assert held is not None
    assert held.keeps(LEVEL_ALONE)
    assert not held.keeps(SAY_ALONE)
    assert not held.keeps(FORWARD)

    # ADR-0407 §5:2: anyone's voice alone is at none, so the weak join names the owner too.
    state.take_inputs((_joined(BOTH, Sureness.WEAK),), merged=())

    assert state.cut_say == BOTH
    assert not state.rerun_owed
    assert state.rerun_replaced is None
    later = _keeping(state, counting=False, decides=True)
    assert later is not None
    assert later.keeps(LEVEL_ALONE)
    assert later.keeps(SAY_ALONE)
    assert later.keeps(FORWARD), "the cut's say now holds a stranger, and no level sheds it"


async def test_a_join_after_a_re_run_was_owed_never_owes_a_second() -> None:
    """A join only takes blocks out of below the cut: a re-run owed stays one re-run."""
    state = _work(OWNER, decides=True)
    await _first_pass(state, (OWNERS_INPUT, SAY_ALONE), counting=False)
    state.rerun_begins()

    state.take_inputs((_joined(STRANGER, Sureness.NONE),), merged=())

    assert not state.rerun_owed


# --- a task's work, a relayed work (§4's note, ruling R3) ---------------------------------------


async def test_a_task_s_work_keeps_what_is_weaker_than_its_instruction() -> None:
    """ADR-0407 §9:1: no block is below a task's work's cut for its level, so what is as
    weak as its instruction, or weaker, is kept and owes no re-run; a stranger's say is still
    below the cut on the say's ground."""
    state = _work(OWNER, decides=True, said=(Say.owner(), Sureness.WEAK))

    await _first_pass(state, (OWNERS_INPUT, LEVEL_ALONE), counting=False)

    assert state.cut_say == OWNERS
    assert not state.rerun_owed
    held = _keeping(state, counting=False, decides=True)
    assert held is not None
    assert held.keeps(LEVEL_ALONE)
    assert not held.keeps(FORWARD), "a stranger's say is still below the cut's"


async def test_a_relayed_work_shown_a_lower_level_alone_owes_no_re_run() -> None:
    """The coordinator's ruling R3 (#3867), the level's half gone (ADR-0407 §9:1): the
    cut's say is §4:2's as written, and a relay mark is not in it; a relayed work shown a
    block of the owner's at weak re-runs on no ground. The relay mark adds anyone's voice
    and the owner's block at weak gives the level (ADR-0407 §4:3, §5:2)."""
    state = _work(OWNER, decides=True)
    await _first_pass(state, (OWNERS_INPUT, LEVEL_ALONE), counting=False, relayed=True)

    assert state.cut_say == OWNERS
    assert (state.say, state.level) == (BOTH, Sureness.WEAK)
    assert state.rerun_grounds == ()


# --- the events (§4:7, §6:3; rulings R2) ---------------------------------------------------------


@BUILDS
async def test_the_grounds_counts_stop_where_the_grounds_decide(
    *, counting: bool, decides: bool
) -> None:
    """§6:3's two events are written only while the grounds count: at the cut, at a later
    understanding run, at a planning round and at a digest."""
    state = _work(OWNER, decides=decides)
    logs = await _first_pass(state, (OWNERS_INPUT, REPLY_AFTER_SEARCH), counting=counting)
    logs += await _counted(state, 2, (LEVEL_ALONE,), counting=counting)
    with capture_logs() as later:
        counted_round(state, (LEVEL_ALONE,), briefing=True, counting=counting)
        counted_digest(state, (FORWARD,), counting=counting)
    logs += later

    written = [one["event"] for one in _events(logs, GROUNDS_CUT_COUNTED, GROUNDS_RUN_COUNTED)]
    if decides and not counting:
        assert written == []
    else:
        assert written == [GROUNDS_CUT_COUNTED, *[GROUNDS_RUN_COUNTED] * 3]


async def test_the_re_run_s_event_names_its_grounds_in_codes_alone() -> None:
    """Ruling R2: one event, the grounds as codes, the cut's say's kind, and the work's kind
    and bounds; no text, no identifier, kept whole through the redaction, and no level of
    any key (ADR-0407 §16:3), though the forward's level is below the work's."""
    state = _work(ANYONE, decides=True)
    await _first_pass(state, (OWNERS_INPUT, AUDIENCE_ALONE, FORWARD), counting=False)
    sight = state.sight
    assert sight is not None

    with capture_logs() as logs:
        grounds_reran(state)
        state.rerun_begins()
        grounds_reran(state)

    (event,) = [_as_logged(one) for one in logs]
    assert event == {
        "event": GROUNDS_RERAN,
        "log_level": "info",
        "grounds": ["audience", "say"],
        "say": "owner",
        "reader": sight.reader.value,
        "bounds": list(sight.codes),
    }
    written = repr(event)
    for forbidden in (WORDS, WORK_ID, "activation:", "person:", "[redacted]"):
        assert forbidden not in written


@pytest.mark.parametrize(
    ("counting", "decides"),
    [
        pytest.param(True, False, id="both-count"),
        pytest.param(True, True, id="the-cut-counts"),
        pytest.param(False, False, id="the-check-counts"),
    ],
)
async def test_no_re_run_event_is_written_where_the_grounds_count(
    *, counting: bool, decides: bool
) -> None:
    """Ruling R2 is the deciding build's: in every other, no event, whatever re-runs."""
    state = _work(ANYONE, decides=decides)
    await _first_pass(state, (OWNERS_INPUT, AUDIENCE_ALONE, FORWARD), counting=counting)

    with capture_logs() as logs:
        grounds_reran(state)
        grounds_reran(None)

    assert logs == []


# --- the sight after the re-run (ADR-0407 §7:2) --------------------------------------------


async def test_a_re_run_on_the_say_s_ground_makes_no_sight_again() -> None:
    """ADR-0407 §7:2, replacing ADR-0397 §4:6 and ADR-0391 §8:4's say: a re-run on the say's
    ground begins as any re-run does, and the work's sight, which takes no bound from its
    say, is left as its inputs made it."""
    state = _work(OWNER, decides=True)
    before = state.sight
    await _first_pass(state, (OWNERS_INPUT, SAY_ALONE), counting=False)
    assert state.rerun_grounds == (RerunGround.SAY,)
    assert state.sight == before

    state.rerun_begins()

    assert state.sight == before
