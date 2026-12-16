"""The engine hands understanding and recall only what a bounded run keeps (ADR-0394 §2).

Driven where the mode decides, which no composed engine is built in until the switch, so
each case sets it on a harness's engine: every work's first pass is bounded by its floor,
a work with a sender's as a work with no sender's (ADR-0412 §3:2, superseding §2:2);
every understanding run after the cut is taken is bounded by the cut (§2:3); the
blocks kept for the mark are those the run is handed (§3:1); a pinned memory is recorded
as given only where shown; recall's first run of a work with no sender keeps nothing below
its floor (§4:5's keep, here at §2:2); and a second pass reads no relay mark its first
pass recorded (ADR-0372 §6:7). While the mode counts, nothing changes, which every
existing engine suite of understanding shows.
"""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any, Final

import pytest
from sight_support import OWNERS_DEFAULT_CHAT
from story_support import AT, OWNER_ONLY, episode
from structlog.testing import capture_logs
from test_engine import Harness
from understanding_support import STATED_PROPOSAL, Rendered, recall_stage, understanding_stage

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationUnderstanding,
    ChannelContext,
    ChannelIdentity,
    ChannelInput,
    Modality,
    NewConversation,
    PeopleSet,
    Placement,
    Sureness,
    TextChannelPayload,
    UnderstandingProducer,
    Viewers,
    WholeTextReply,
    converted_score,
    reach_score,
)
from ai_assistant.orchestration import engine as engine_module
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    admit_channel,
)
from ai_assistant.orchestration.channels import ResolvedChannelInput
from ai_assistant.orchestration.cut import RUN_DECIDED, BlockKind, CutMode, TakenCut
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply
from ai_assistant.orchestration.person_block import KeptInMind, PersonBlock
from ai_assistant.orchestration.said import Said
from ai_assistant.orchestration.understanding import SuppliedWindow, Windows
from ai_assistant.testing import OWNERS_SCORE, FakeMemoryStore, FakeModelProvider
from ai_assistant.testing.memories import memory
from ai_assistant.testing.parties import OWNER_READ
from ai_assistant.testing.person_model import profile_of
from ai_assistant.testing.scores import OWNERS_SAY, rescored

if TYPE_CHECKING:
    from collections.abc import MutableMapping

    from ai_assistant.core.types import Memory, MemoryRecord, Sight
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.work_facts import ReadSender

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
EVENTS: Final = ChannelIdentity(channel_type="informational_event", instance_id="calendar")
BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
INPUT: Final = ResolvedChannelInput(
    channel=EVENTS, text="camping trip", modality=Modality.TEXT, context=ChannelContext()
)
WORK_ID: Final = "5e0d4c1b-2a3f-4e5d-8c7b-6a5f4e3d2c1b"
PRIVATE: Final = "activation:a-1"
PUBLIC: Final = "activation:a-2"


def _work(*senders: ReadSender, starting_privacy: Viewers = OWNERS_DEFAULT_CHAT) -> ActivationState:
    """A work whose floor is anyone, as one in a chat set to anyone, or an event's; its
    ``covers`` bound from ``starting_privacy``."""
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=senders,
        labels=(ANYONE,),
        starting_privacy=starting_privacy,
    )


async def _deciding(
    *records: MemoryRecord, recall: bool = False, reply: str = STATED_PROPOSAL
) -> tuple[Harness, FakeModelProvider]:
    model = FakeModelProvider(reply=reply)
    memory_store = FakeMemoryStore(now=lambda: AT)
    for one in records:
        await memory_store.add(one)
    harness = Harness(
        memory=memory_store,
        understanding=understanding_stage(model=model),
        recall=recall_stage(memory_store) if recall else None,
    )
    # Set where it is read, as this suite's cases always have.
    harness.engine._cut_mode = CutMode.DECIDE
    return harness, model


def _pass(state: ActivationState) -> engine_module._EventPass:
    working = engine_module._EventPass(
        input=INPUT,
        deadline=asyncio.get_running_loop().time() + 30,
        supply=BOUNDED,
        understanding_wired=True,
        recall_wired=False,
        activation=state,
    )
    working.windows = Windows(
        channel=SuppliedWindow(ChannelContext()), episode_ids=(PRIVATE, PUBLIC), shared=frozenset()
    )
    return working


class _Active:
    """``state`` as the running worker's admission, as the engine's pass binds it."""

    def __init__(self, state: ActivationState) -> None:
        self._state = state

    def __enter__(self) -> None:
        self._token = CURRENT_ACTIVATION.set(ActivationScope(self._state))

    def __exit__(self, *_: object) -> None:
        CURRENT_ACTIVATION.reset(self._token)


async def _understood(harness: Harness, state: ActivationState) -> list[MutableMapping[str, Any]]:
    """The run's deciding-mode events, once the engine ran understanding for ``state``."""
    working = _pass(state)
    with _Active(state), capture_logs() as logs:
        await harness.engine._understand(INPUT, working=working)
    return [one for one in logs if one["event"] == RUN_DECIDED]


def _shown(model: FakeModelProvider, call: int = -1) -> Rendered:
    return Rendered(model.calls[call].messages[1].content)


def _version(version: int, *, relayed: bool) -> ActivationUnderstanding:
    return ActivationUnderstanding(
        version=version,
        recorded_at=AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning="hello",
        relayed=relayed,
        score=reach_score(None),
    )


def _weak(record: Memory) -> Memory:
    """``record`` naming the owner at weak: below :func:`_voices_cut`'s on strength alone."""
    return rescored(record, level=Sureness.WEAK)


def _voices_cut(state: ActivationState) -> None:
    """Take ``state``'s cut of anyone where the voices' ground decides (ADR-0409 §2:5).

    Its say and level are its own input's, the owner's at normal, so a record naming the
    owner at weak is below it on strength (§2:1), whatever its people.
    """
    state.take_cut(TakenCut(people=ANYONE, links=0, unread=0, first_pass=(), grounds_decide=True))
    assert state.cut_said == Said(say=OWNERS_SAY, level=Sureness.NORMAL)


def _episodes() -> tuple[MemoryRecord, ...]:
    return (
        episode("a-1", placement=OWNER_ONLY, text="Ada's surprise party"),
        episode("a-2", text="Riverside campsite"),
    )


async def test_a_work_with_no_sender_is_shown_on_its_first_pass_nothing_below_its_floor() -> None:
    """§2:2's last limb: an event's work at anyone is not shown the owner's episode.

    From ADR-0420's PI-a its sight, Unknown requesting it, is an ``anyone`` bound alone
    (ADR-0442 §14's row A2), so the store withholds the owner's episode before the floor
    keeping reads it: nothing is kept back, and it is shown as before.
    """
    harness, model = await _deciding(*_episodes())
    state = _work()

    events = await _understood(harness, state)

    assert "Ada" not in _shown(model).content
    assert "Riverside" in _shown(model).content
    (run,) = state.run_blocks
    assert {one.kind for one in run.blocks} == {BlockKind.INPUT, BlockKind.EPISODE}
    assert all(one.people == ANYONE for one in run.blocks)
    assert state.mark == ANYONE
    (event,) = events
    assert (event["stage"], event["against"], event["bound"], event["blocks"]) == (
        "understanding",
        "floor",
        "anyone",
        2,
    )
    assert ("episode", 0) in event["kept_back"]


async def test_a_work_with_a_sender_is_bounded_by_its_floor_on_its_first_pass() -> None:
    """ADR-0412 §3:2, superseding §2:2: in a chat set to anyone the owner's work is not
    shown the owner's episode on its first pass.

    From the swap the store bound to the work's sight, whose ``covers`` bound is the chat's
    starting privacy, anyone, does not return it (ADR-0449 §4:1, ADR-0420 §6:3), and the
    run counts nothing kept back (ADR-0449 §5:2, ADR-0457 §2:1). On ``main`` the store
    returned it and the floor keeping's people limb kept it back, counting it.
    """
    harness, model = await _deciding(*_episodes())
    state = _work(OWNER_READ, starting_privacy=Viewers.anyone())

    events = await _understood(harness, state)

    assert "Ada" not in _shown(model).content
    assert "Riverside" in _shown(model).content
    assert state.mark == ANYONE
    (event,) = events
    assert (event["against"], event["bound"]) == ("floor", "anyone")
    assert ("episode", 0) in event["kept_back"]


async def test_after_the_first_pass_an_understanding_run_is_bounded_by_the_cut() -> None:
    """§2:3: a later version, after a join, is shown only what is not below the cut.

    From the swap the store bound to the work's sight leaves the owner's episode out by
    the ``covers`` bound (ADR-0449 §4:1), and the run counts nothing kept back (ADR-0449
    §5:2, ADR-0457 §2:1). On ``main`` the floor keeping's people limb kept it back.
    """
    harness, model = await _deciding(*_episodes())
    state = _work(OWNER_READ, starting_privacy=Viewers.anyone())
    state.take_cut(TakenCut(people=ANYONE, links=0, unread=0, first_pass=()))

    events = await _understood(harness, state)

    assert "Ada" not in _shown(model).content
    (event,) = events
    assert (event["against"], event["bound"]) == ("cut", "anyone")
    assert ("episode", 0) in event["kept_back"]


async def test_a_pinned_memory_is_recorded_as_given_only_where_shown() -> None:
    """What code records of the person block as seen is what the run rendered (ADR-0309
    §5:10's supply); the state keeps the block whole for planning. The memory is kept
    back on the voices' limb (:func:`_voices_cut`)."""
    secret = _weak(memory("m-1", "Ada's party is a surprise.", placement=OWNERS_SCORE))
    plain = memory("m-2", "Eats no meat.")
    block = PersonBlock(
        person_id=OWNER_PERSON_ID,
        profile=profile_of(
            name="Robin", score=converted_score(OWNERS_SAY, LOWERS_NOTHING, Placement())
        ),
        kept=(KeptInMind(memory=secret, pinned=True), KeptInMind(memory=plain, pinned=True)),
    )
    harness, model = await _deciding(secret, plain)

    class _Blocks:
        async def still_held(self, held: PersonBlock, *, sight: Sight) -> PersonBlock:
            del sight
            return held

    harness.engine._person_blocks = _Blocks()  # type: ignore[assignment]  # the one read a run makes
    state = _work(OWNER_READ)
    state.person_block_assembled = True
    state.person_block = block
    _voices_cut(state)

    await _understood(harness, state)

    assert state.person_given == (plain,)
    assert state.person_block is block
    assert "Ada" not in _shown(model).content
    assert "Eats no meat." in _shown(model).content


async def _always_in_mind(*pinned: Memory) -> str:
    """Always in mind, as a run after the cut of anyone where the voices' ground decides
    renders the owner's block."""
    block = PersonBlock(
        person_id=OWNER_PERSON_ID,
        profile=profile_of(
            name="Robin", score=converted_score(OWNERS_SAY, LOWERS_NOTHING, Placement())
        ),
        kept=tuple(KeptInMind(memory=one, pinned=True) for one in pinned),
    )
    harness, model = await _deciding(*pinned)

    class _Blocks:
        async def still_held(self, held: PersonBlock, *, sight: Sight) -> PersonBlock:
            del sight
            return held

    harness.engine._person_blocks = _Blocks()  # type: ignore[assignment]  # the one read a run makes
    state = _work(OWNER_READ)
    state.person_block_assembled = True
    state.person_block = block
    _voices_cut(state)
    await _understood(harness, state)
    return _shown(model).section("Always in mind")


async def test_the_run_is_handed_where_its_filter_kept_records_back() -> None:
    """ADR-0353 §8:2, wired: what :class:`Shown` kept back reaches the renderer, so a person
    whose every pinned memory the cut kept back, here on the voices' limb, is not said to
    have pinned nothing; one who truly pinned nothing still is."""
    secret = _weak(memory("m-1", "Ada's party is a surprise.", placement=OWNERS_SCORE))

    emptied = await _always_in_mind(secret)
    assert "has pinned nothing" not in emptied
    assert "Ada" not in emptied

    truly = await _always_in_mind()
    assert "has pinned nothing for the system to keep in mind." in truly


async def test_recall_s_first_run_for_a_work_with_no_sender_keeps_nothing_below_its_floor() -> None:
    """§2:2, §4:5's keep: the search runs as it would, and the owner's find is not kept.

    From ADR-0420's PI-a the store bound to its sight, an ``anyone`` bound alone (ADR-0442
    §14's row A2), withholds the owner's memory, so the keeping has none to keep back.
    """
    secret = memory("m-1", "camping trip with Ada", placement=OWNERS_SCORE)
    plain = memory("m-2", "camping trip by the lake")
    harness, _ = await _deciding(secret, plain, recall=True)
    state = _work()
    working = _pass(state)

    with _Active(state), capture_logs() as logs:
        await harness.engine._recall_stage(working)

    assert working.recalled is not None
    assert [item.id for item in working.recalled.result.items] == ["m-2"]
    (event,) = [one for one in logs if one["event"] == RUN_DECIDED]
    assert (event["stage"], event["against"], event["blocks"]) == ("recall", "floor", 1)
    assert ("memory", 0) in event["kept_back"]


async def test_recall_s_first_run_for_a_work_with_a_sender_keeps_back_no_stored_find() -> None:
    """ADR-0412 §3:2: recall's first run is bounded by the starting privacy too.

    From the swap the bound is the ``covers`` bound: in a chat whose starting privacy is
    anyone, as its labels say, the store bound to the work's sight does not return the
    owner's memory (ADR-0449 §4:1, ADR-0420 §6:3), so nothing is found, nothing is held
    back and the run counts nothing kept back (ADR-0449 §5:2, ADR-0457 §2:1). On ``main``
    the store returned it and the floor keeping's people limb held it back.
    """
    secret = memory("m-1", "camping trip with Ada", placement=OWNERS_SCORE)
    harness, _ = await _deciding(secret, recall=True)
    state = _work(OWNER_READ, starting_privacy=Viewers.anyone())
    working = _pass(state)

    with _Active(state), capture_logs() as logs:
        await harness.engine._recall_stage(working)

    assert working.recalled is not None
    assert [item.id for item in working.recalled.result.items] == []
    assert working.recalled.held_back == frozenset()
    (event,) = [one for one in logs if one["event"] == RUN_DECIDED]
    assert (event["stage"], event["against"]) == ("recall", "floor")
    assert ("memory", 0) in event["kept_back"]


async def _recalled_section(*records: MemoryRecord) -> str:
    """Recall's first run then understanding, as the engine runs them for a work with no
    sender."""
    harness, model = await _deciding(*records, recall=True)
    state = _work()
    working = _pass(state)
    with _Active(state):
        await harness.engine._recall_stage(working)
        await harness.engine._understand(INPUT, working=working)
    return _shown(model).section("Recalled memories")


async def test_a_find_the_sight_withholds_from_a_work_with_no_sender_leaves_no_trace() -> None:
    """ADR-0420 §6:6, ADR-0383 §8:3: a work with no sender's first recall never finds the
    owner's memory, which its sight, an ``anyone`` bound alone from PI-a, withholds
    (ADR-0442 §14's row A2): the section reads as one for a recall that found nothing,
    and nothing in it says a record was left out.

    On ``main`` the sight saw it and the floor keeping held it back, so the section said
    "Nothing is shown." alone.
    """
    secret = memory("m-1", "camping trip with Ada", placement=OWNERS_SCORE)

    unfound = "Nothing is shown: recall found no memory for this stimulus."
    assert await _recalled_section(secret) == unfound
    assert await _recalled_section() == unfound, "a recall that truly found nothing says so"


def test_a_second_pass_reads_no_relay_mark_its_first_pass_recorded() -> None:
    """ADR-0372 §6:7: nothing that pass wrote; the versions recorded after it still count."""
    state = _work(OWNER_READ)
    for version in (1, 2, 3):
        state.understood(_version(version, relayed=version == 1), limit=8)
    read = engine_module._versions_read
    assert [one.version for one in read(state, None)] == [1, 2, 3]
    assert [one.version for one in read(state, 2)] == [3]
    assert read(None, None) == ()


async def _rendered_after(*, relayed: bool, second_pass: int | None) -> tuple[str, bool]:
    """What understanding's model was shown for version 2, and whether that version is
    relayed, after a version 1 that recorded ``relayed``."""
    harness, model = await _deciding(*_episodes())
    state = _work(OWNER_READ)
    state.understood(_version(1, relayed=relayed), limit=8)
    state.take_cut(TakenCut(people=ANYONE, links=0, unread=0, first_pass=()))
    working = _pass(state)

    with _Active(state):
        await harness.engine._understand(INPUT, working=working, second_pass=second_pass)

    assert state.understanding[-1].version == 2
    return _shown(model).content, state.understanding[-1].relayed


async def test_a_second_pass_is_shown_no_relay_mark_its_first_pass_recorded() -> None:
    """ADR-0372 §6:7: its model is rendered the input as a work with no mark would be; and
    ADR-0351 §5:9 holds the mark for the activation, so the version it records carries
    it, as every version after a marked one must (``EpisodeProcessingRecord``)."""
    unmarked, unmarked_relayed = await _rendered_after(relayed=False, second_pass=None)
    marked, marked_relayed = await _rendered_after(relayed=True, second_pass=None)
    second, second_relayed = await _rendered_after(relayed=True, second_pass=1)

    assert not unmarked_relayed
    assert (marked_relayed, second_relayed) == (True, True)
    assert second == unmarked
    assert marked != unmarked, "the mark changes what a run that reads it is shown"


@pytest.mark.parametrize(("asks", "pending"), [(True, True), (False, False)])
async def test_a_deciding_first_pass_leaves_the_work_unsettled_while_a_re_run_is_owed(
    *, asks: bool, pending: bool
) -> None:
    """ADR-0394 §4:3, ADR-0349 §7:15: once the first pass's version is recorded and the cut
    taken, a work owed a re-run, here on understanding's ask (ADR-0412 §4:3), is not
    settled for the waits on it; one owed none is."""
    from ai_assistant.orchestration.matters import settled  # noqa: PLC0415 — one case's reader

    reply = json.dumps({"understanding": "A trip.", "look_narrower": asks})
    harness, _ = await _deciding(*_episodes(), reply=reply)
    state = _work(OWNER_READ)

    await _understood(harness, state)

    assert state.taken_cut is not None
    assert (state.rerun_pending, state.rerun_owed) == (pending, pending)
    assert settled(state) is not pending
