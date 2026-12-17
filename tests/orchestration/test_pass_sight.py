"""A work's pass carries its sight, and recall and the windows read through it (ADR-0383).

Milestone 22's B8a: the sight is made from the work's recorded facts and every sender of
every input it holds when its facts are first recorded, and made again, never wider, each
time an input joins (§6:4 to §6:6); recall's two runs and the episode windows read the
stores :class:`~ai_assistant.orchestration.bound_stores.BoundStores` binds to it, and
nothing else (§7:7, §9:1). From ADR-0420's PI-a the sight is made from the work's
requesters and senders (§6:8) and sees by stamps (§6:7), and every store withholds
whatever mode it was built in (§6:10).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, Final

import pytest
from phases_support import chat_turn
from sight_support import OWNERS_DEFAULT_CHAT, by_whom, covers_of
from story_support import AT, activation, address, episode
from structlog.testing import capture_logs
from understanding_support import FAKE_RECALL_THRESHOLD, RECALL_BUDGET, RECALL_LIMIT

import ai_assistant.orchestration.work_facts as work_facts_module
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ChannelIdentity,
    ChannelInput,
    InputSender,
    JoinedInput,
    MemoryWrite,
    MemoryWriteMode,
    NewConversation,
    RecordedInputMessage,
    RecordHome,
    Sight,
    SightBound,
    SightMode,
    SightReader,
    StoryActor,
    Sureness,
    TextChannelPayload,
    WholeTextReply,
    said_score,
)
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    ActivationState,
    admit_channel,
    work_sight,
)
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply
from ai_assistant.orchestration.recall import Recalled, RecallStage
from ai_assistant.orchestration.understanding import (
    RecentEpisodes,
    TranscriptWindow,
    Windows,
    WindowsStage,
)
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing import OWNERS_SCORE, FakeMemoryStore, FakeStoryStore
from ai_assistant.testing.memories import memory, said_support
from ai_assistant.testing.scores import (
    OWNERS_SAY,
    messages_level,
    messages_say,
    placed_home_stamps,
    rescored,
)

if TYPE_CHECKING:
    from ai_assistant.core.types import MemoryRecord

_ID: Final = "60f3c223-6a54-4b06-aab8-4fc397c3d43b"
_CONVERSATION: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="conn-1:4242")
_BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())

_OWNER: Final = InputSender(speaker=OWNER_PERSON_ID)
_OWNER_WEAK: Final = ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK)
_UNIDENTIFIED: Final = InputSender(speaker=UNKNOWN)

#: The words every record a case means recall to keep holds, so the fake scores it 1.0.
_CUE: Final = "canoe booked Sunday"
_TEXT: Final = "The canoe is booked for Sunday."
#: The owner's memory and an episode of an earlier work of theirs, each the owner's alone:
#: from ADR-0420's PI-a a sight sees by stamps (§6:7), and a record of anyone is held by an
#: unidentified sender's work too (ADR-0442 §14's row A1).
_FACT: Final = rescored(
    memory("fact-canoe", _TEXT, said_support(when=AT, added_at=AT)), placement=OWNERS_SCORE
)
_EARLIER: Final = episode("a-earlier", text=_TEXT, placement=OWNERS_SCORE)


def _read(sender: InputSender | ReadSender) -> ReadSender:
    """``sender`` as its reader finds it: a bare person at normal, anyone else Unknown."""
    if isinstance(sender, ReadSender):
        return sender
    return ReadSender.of(sender.person, Sureness.NORMAL, links_unread=sender.links_unread)


def _admitted(*senders: InputSender | ReadSender, id_factory: str = _ID) -> ActivationState:
    """A hub chat message from ``senders``, admitted as the chat's reader admits one, at the
    owner's default hub chat's starting privacy (``OWNERS_DEFAULT_CHAT``, ADR-0449 §4:1)."""
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text=_CUE)),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: id_factory,
        senders=tuple(_read(one) for one in senders),
        starting_privacy=OWNERS_DEFAULT_CHAT,
    )


def _joining(sender: InputSender) -> JoinedInput:
    """An input from ``sender`` on the line, as a merge brings one in."""
    line = admit_channel(
        ChannelInput(target=_LINE, payload=TextChannelPayload(text="and Saturday")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: _ID,
        messages=(
            RecordedInputMessage(
                text="and Saturday",
                sent_at=AT,
                sender=sender,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
        ),
    )
    return JoinedInput(
        joined_at=AT,
        channel=_LINE,
        messages=line.trigger.messages,
        score=said_score(
            messages_say(line.trigger.messages), messages_level(line.trigger.messages)
        ),
    )


def _sight(state: ActivationState) -> Sight:
    sight = state.sight
    assert sight is not None
    return sight


class _Reads:
    """Recall and the windows over one memory store and one story store, both built to
    ``mode``, through the one holder, as the composition root wires them."""

    def __init__(self, mode: SightMode) -> None:
        self.memory = FakeMemoryStore(now=lambda: AT, sight_mode=mode)
        self.stories = FakeStoryStore(now=lambda: AT, sight_mode=mode)
        stores = BoundStores(memory=self.memory, stories=self.stories)
        self.recall = RecallStage(
            stores=stores,
            threshold=FAKE_RECALL_THRESHOLD,
            limit=RECALL_LIMIT,
            budget=RECALL_BUDGET,
        )
        self.windows = WindowsStage(
            episodes=RecentEpisodes(memory=self.memory, limit=10).walk, stores=stores
        )

    async def seed(self, *records: MemoryRecord) -> None:
        await self.memory.write_atomic(
            [MemoryWrite(record=one, mode=MemoryWriteMode.INSERT_IF_ABSENT) for one in records]
        )
        await self.stories.create(
            [activation("a-earlier")],
            actor=StoryActor.OWNER,
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        )

    async def recalled(self, state: ActivationState) -> list[str]:
        first = await self.recall.recall(
            _CUE, sight=_sight(state), audience=_BOUNDED, deadline=math.inf
        )
        again = await self.recall.recall_again(
            _CUE,
            (),
            sight=_sight(state),
            audience=_BOUNDED,
            deadline=math.inf,
            passed_over=frozenset(),
            cap=RECALL_LIMIT,
        )
        return _ids(first) + _ids(again)

    async def windowed(self, state: ActivationState) -> tuple[Windows, list[str]]:
        windows = await self.windows.assemble(
            TranscriptWindow(_CONVERSATION, ()),
            sight=_sight(state),
            audience=_BOUNDED,
            episodes=True,
        )
        fetched = await self.windows.fetch(
            sight=_sight(state),
            episode_ids=windows.episode_ids,
            recalled_ids=(_FACT.id,),
            audience=_BOUNDED,
        )
        return windows, [one.id for one in (*(fetched.episodes or ()), *fetched.recalled)]


def _ids(recalled: Recalled) -> list[str]:
    return [item.id for item in recalled.result.items]


async def _seeded(mode: SightMode) -> _Reads:
    reads = _Reads(mode)
    await reads.seed(_FACT, _EARLIER)
    return reads


# --- the sight: made at admission, made again at each join (§6:4 to §6:6) ----------------


def test_admission_makes_the_works_sight_from_its_facts_and_every_sender() -> None:
    state = _admitted(_OWNER)
    assert state.work_facts is not None
    # ADR-0449 §4:1, ADR-0455 §4: from PI-b3b its ``covers`` bound is its cut's privacy.
    assert state.sight == Sight.of_work(
        state.requesters,
        (_OWNER,),
        activation=_ID,
        covers=state.cut_privacy,
        ask_answered=False,
    )
    assert _sight(state).reader is SightReader.WORK
    assert _sight(state).activation == _ID
    assert by_whom(_sight(state)) == (SightBound.person(OWNER_PERSON_ID),)
    assert covers_of(_sight(state)) == (state.cut_privacy,)


@pytest.mark.parametrize("sender", [_OWNER, _OWNER_WEAK], ids=["normal", "weak"])
def test_the_owners_work_sees_the_owners_domain_at_every_level(
    sender: InputSender | ReadSender,
) -> None:
    """§6:9 and §6's first row: no level enters a sight."""
    assert by_whom(_sight(_admitted(sender))) == (SightBound.person(OWNER_PERSON_ID),)


def test_an_unidentified_senders_work_carries_an_anyone_bound_alone() -> None:
    """ADR-0420 §6:8: Unknown requests it and sends it, so an ``anyone`` bound alone."""
    sight = _sight(_admitted(_UNIDENTIFIED))
    assert by_whom(sight) == (SightBound.anyone(),)


def test_a_join_narrows_the_sight_and_a_later_one_never_widens_it() -> None:
    """§6:6: the meet of the sight it had and the one its facts now give; the senders are
    every input's, not only those whose authority it carries (§6:4)."""
    state = _admitted(_OWNER)
    before = _sight(state)
    state.take_inputs((_joining(_UNIDENTIFIED),), merged=("act-other",))
    narrowed = _sight(state)
    assert set(by_whom(narrowed)) == {SightBound.person(OWNER_PERSON_ID), SightBound.anyone()}
    assert narrowed.activation == before.activation
    state.take_inputs((_joining(_OWNER),), merged=("act-third",))
    assert _sight(state) == narrowed


def test_a_work_whose_facts_were_not_recorded_sees_what_anyone_may_see(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A defect deciding the facts: §6:7's anyone bound alone, and the log says so.

    Such a work sees its own records and what anyone may see (ADR-0452 §5).
    """

    def _raises(*_: object, **__: object) -> None:
        raise RuntimeError("a defect")

    monkeypatch.setattr(work_facts_module, "started", _raises)
    with capture_logs() as logs:
        state = _admitted(_OWNER)
    assert state.work_facts is None
    assert by_whom(_sight(state)) == (SightBound.anyone(),)
    assert {"event": "work_sight_degraded", "at": "start", "reason": "facts"} in [
        {key: one[key] for key in ("event", "at", "reason") if key in one} for one in logs
    ]


def test_a_work_whose_activation_was_not_minted_reads_by_its_facts_with_nothing_its_own() -> None:
    state = _admitted(_OWNER, id_factory="not-a-uuid")
    assert state.activation_id is None
    assert by_whom(_sight(state)) == (SightBound.person(OWNER_PERSON_ID),)
    assert covers_of(_sight(state)) == (state.cut_privacy,), "ADR-0449 §7:1"
    assert _sight(state).activation is None


def test_a_stage_reads_the_sight_of_the_work_running_here_and_none_without_one() -> None:
    state = _admitted(_OWNER)
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        assert work_sight() == state.sight
    finally:
        CURRENT_ACTIVATION.reset(token)
    with pytest.raises(RuntimeError, match="sight"):
        work_sight()


# --- what the work reads, with stores that withhold (§6's table, §7:2) ---------------------


@pytest.mark.parametrize("sender", [_OWNER, _OWNER_WEAK], ids=["normal", "weak"])
async def test_the_owners_work_reads_as_today(sender: InputSender | ReadSender) -> None:
    reads = await _seeded(SightMode.WITHHOLD)
    state = _admitted(sender)
    recalled = await reads.recalled(state)
    assert set(recalled) == {_FACT.id, address("a-earlier")}
    windows, fetched = await reads.windowed(state)
    assert windows.episode_ids == (address("a-earlier"),)
    assert fetched == [address("a-earlier"), _FACT.id]


async def test_an_unidentified_senders_work_recalls_nothing_and_its_windows_are_empty() -> None:
    reads = await _seeded(SightMode.WITHHOLD)
    state = _admitted(_UNIDENTIFIED)
    assert await reads.recalled(state) == []
    windows, fetched = await reads.windowed(state)
    assert windows.episode_ids == ()
    assert fetched == []


async def test_a_join_that_narrows_the_sight_narrows_the_next_read() -> None:
    reads = await _seeded(SightMode.WITHHOLD)
    state = _admitted(_OWNER)
    assert await reads.recalled(state) != []
    state.take_inputs((_joining(_UNIDENTIFIED),), merged=("act-other",))
    assert await reads.recalled(state) == []
    windows, fetched = await reads.windowed(state)
    assert windows.episode_ids == ()
    assert fetched == []


# --- the engine's pass (ADR-0420 §6:8) ------------------------------------------------


async def test_the_engines_pass_reads_by_its_admitted_works_sight() -> None:
    """The engine hands recall and the windows the sight its pass carries: on a chat turn
    from the owner's linked device every memory read the work makes is bound to its sight,
    the owner's ``person`` bound alone (ADR-0420 §6:8). No store writes a count (§6:10)."""
    from test_engine import AT as RECALL_AT  # noqa: PLC0415 — the harness's clock
    from test_phases_recall import _BOOKED, _harness  # noqa: PLC0415 — one harness

    memory = _Binding(now=lambda: RECALL_AT)
    await memory.add(_BOOKED)
    harness = _harness(memory)
    with capture_logs() as logs:
        await chat_turn(harness, "book the campsite at Pine Flat")
    works = [one for one in memory.sights if one.reader is SightReader.WORK]
    assert works
    assert all(by_whom(one) == (SightBound.person(OWNER_PERSON_ID),) for one in works)
    assert not [one for one in logs if one["event"] == "sight_counted"]


class _Binding(FakeMemoryStore):
    """A memory fake that keeps each sight it is bound to; a binding shares the list."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.sights: list[Sight] = []

    def bound(self, sight: Sight) -> FakeMemoryStore:
        self.sights.append(sight)
        return super().bound(sight)
