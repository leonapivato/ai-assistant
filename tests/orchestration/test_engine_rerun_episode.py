"""The episode of a work that re-ran, through the engine (ADR-0404 §2, §4:2, §5).

Driven over chat turns in the owner's chat at the owner's start level, with the cut's mode
and the check's both set to decide by hand, as PR #3903's suite sets them (the composition
root still pins the check's to ``COUNT``). An earlier work that searched is a stored
episode naming the owner at weak (§5, OUT-09), below a later work's cut on the strength
limb (ADR-0409 §2:1); one that relayed a forward is stored with a stranger in its say, below
it on the people limb. Each later work shown either re-runs once while it is in the episode
window, and its episode is stored at its second pass's say and level, so no work re-runs on
account of another's (#3905, ADR-0409 §2:6). A work whose pass ends before its second pass
records a version carries its first pass's; a restart in the window closes the record as it
stands; and a work that does not re-run is written at every stage end, as built.
"""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from itertools import pairwise
from typing import TYPE_CHECKING, Any, Final

import pytest
from phases_support import (
    chat_turn,
    entries,
    open_conversation,
    phases_harness,
    processing,
    replying,
    say,
    until,
)
from story_support import OWNER_ONLY, episode
from structlog.testing import capture_logs
from test_engine import AT
from understanding_support import recall_stage, understanding_stage

from ai_assistant.core.types import (
    ControllerRule,
    EpisodicMemory,
    MemoryWrite,
    PeopleSet,
    ProcessingReason,
    ProcessingStatus,
    Say,
    Sureness,
    converted_viewers,
    level_field_of,
)
from ai_assistant.orchestration.activation_writer import OpenEpisodes
from ai_assistant.orchestration.cut import GROUNDS_RERAN, CutMode
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeModelProvider,
    FakePlaceSettingsStore,
)
from ai_assistant.testing.memories import memory
from ai_assistant.testing.scores import rescored

if TYPE_CHECKING:
    from collections.abc import MutableMapping, Sequence

    from test_engine import Harness

    from ai_assistant.core.types import EpisodeProcessingRecord, Message

pytestmark = pytest.mark.anyio

OWNER: Final = PeopleSet.owner()
ANYONE: Final = PeopleSet.anyone()
#: The earlier work that searched, or relayed a forward.
SEARCHED: Final = "a-search"
#: Its words, which no later work's input or recall holds.
SEARCH_WORDS: Final = "Riverside campsites"
#: Three later requests in the chat, none continuing the search's matter.
REQUESTS: Final = ("kayak rental", "sunscreen brand", "train times")
#: An earlier work that relayed a forward, its episode holding a stranger, at weak: below
#: a later work's cut on the say's ground.
RELAYED: Final[dict[str, Any]] = {"say": Say.owner_with_a_stranger(), "level": Sureness.WEAK}


class _Writes(FakeMemoryStore):
    """A memory store keeping every episode written to it, in order."""

    def __init__(self) -> None:
        super().__init__(now=lambda: AT)
        self.written: list[EpisodicMemory] = []

    async def write_atomic(self, writes: Sequence[MemoryWrite]) -> Sequence[str]:
        done = await super().write_atomic(writes)
        self.written.extend(one.record for one in writes if isinstance(one.record, EpisodicMemory))
        return done

    def of(self, address: str) -> list[EpisodicMemory]:
        """Every write of the episode at ``address``, admission first."""
        return [one for one in self.written if one.id == address]


class _Understanding(FakeModelProvider):
    """Understanding's model: each run's meaning names its call, and a call may wait or fail.

    ``held`` is the call that waits for :attr:`release`; ``fails`` the call whose reply
    cannot be read, which ends the stage on a model failure; with ``asks``, every run asks
    to look narrower (ADR-0412 §4:3).
    """

    def __init__(
        self, *, held: int | None = None, fails: int | None = None, asks: bool = False
    ) -> None:
        super().__init__(reply=self._reply)
        self.held = held
        self.fails = fails
        self.asks = asks
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    def _reply(self, _messages: Sequence[Message]) -> str:
        call = len(self.calls)
        if call - 1 == self.fails:
            msg = "the reply could not be read"
            raise ValueError(msg)
        return json.dumps({"understanding": f"meaning of run {call}", "look_narrower": self.asks})

    async def complete(self, messages: Sequence[Message], *, model: str | None = None) -> Message:
        if len(self.calls) == self.held:
            self.entered.set()
            await self.release.wait()
        return await super().complete(messages, model=model)

    def shown(self, call: int) -> str:
        """What understanding's ``call``-th run was shown, as rendered."""
        return str(self.calls[call].messages[1].content)


class _Chat:
    """The owner's chat at the owner's start level, both modes deciding (ADR-0398 §6:1)."""

    def __init__(
        self,
        *,
        model: _Understanding | None = None,
        level: PeopleSet = OWNER,
        records_mark: bool = False,
    ) -> None:
        self.level = level
        self.store = _Writes()
        self.model = model or _Understanding()
        self.settings = FakePlaceSettingsStore()
        self.harness: Harness = phases_harness(
            replying(),
            memory=self.store,
            understanding=understanding_stage(model=self.model),
            recall=recall_stage(self.store),
            place_settings=self.settings,
            cut_mode=CutMode.DECIDE,
        )
        # The check's mode, as the switch's build reads it from its phases (ADR-0397 §7:6).
        self.harness.engine._say_check = SayCheckMode.DECIDE
        if records_mark:
            # ADR-0393 §4:4's end, as the build holding both switches answers it.
            self.harness.engine._records_mark = True
        self.conversation: str | None = None
        self.turns = 0

    async def searched(self, *, at: timedelta = timedelta(hours=1), **said: Any) -> _Chat:
        """The earlier work's episode, the owner's, in the window (OUT-09): the owner's say
        at weak by default, or as ``said`` gives it."""
        held = episode(SEARCHED, at=AT - at, text=SEARCH_WORDS, placement=OWNER_ONLY)
        await self.store.add(
            rescored(
                held,
                say=said.get("say", Say.owner()),
                level=said.get("level", Sureness.WEAK),
            )
        )
        return self

    async def opened(self) -> str:
        if self.conversation is None:
            self.conversation = await open_conversation(self.harness)
            await self.settings.set_starting_viewers(
                f"conversation:{self.conversation}", converted_viewers(self.level)
            )
        return self.conversation

    async def turn(self, words: str) -> EpisodicMemory:
        conversation = await self.opened()
        self.turns += 1
        _, written = await chat_turn(
            self.harness, words, conversation=conversation, message_id=f"m-{self.turns}"
        )
        return written


def _reran(record: EpisodeProcessingRecord) -> int:
    return [rule for _, rule, _ in entries(record)].count(ControllerRule.RERUN_DUE)


def _grounds(logs: list[MutableMapping[str, Any]]) -> list[list[str]]:
    return [one["grounds"] for one in logs if one["event"] == GROUNDS_RERAN]


def _never_rises(episodes: Sequence[EpisodicMemory]) -> None:
    """ADR-0395 §3:5: each write's level is its predecessor's or lower."""
    for before, after in pairwise(episodes):
        assert level_field_of((before.level, after.level)) == after.level


def _versioned_only_with_the_re_run(episodes: Sequence[EpisodicMemory]) -> None:
    """§2:3: no write stored a first pass's version without the re-run and a version after."""
    for one in episodes:
        record = processing(one)
        if record.understanding and record.is_open:
            assert record.rerun is not None
            assert len(record.understanding) > record.rerun.replaced


# --- §5, OUT-09: the chain of #3905 is gone ---------------------------------------------------


async def test_after_a_search_each_later_request_re_runs_once_and_stores_its_second_pass() -> None:
    """#3905, #3948, ADR-0409 §2: B, C and D each re-run once, on the strength limb, for
    the search's episode alone; each second pass is shown every exchange since the search,
    its episode's meaning included, and none of the search's; each episode is stored at its
    second pass's normal, so none re-runs on account of another's and the weak text holds no
    later work at weak; and no first pass's version or meaning is ever stored open or
    shown."""
    chat = await _Chat().searched()

    with capture_logs() as logs:
        stored = [await chat.turn(words) for words in REQUESTS]

    assert _grounds(logs) == [["level"]] * 3
    for one in stored:
        record = processing(one)
        assert _reran(record) == 1
        assert record.rerun is not None
        assert (one.say, one.level) == (Say.owner(), Sureness.NORMAL)
        _never_rises(chat.store.of(one.id))
        _versioned_only_with_the_re_run(chat.store.of(one.id))
    # Six runs: each request's first pass (shown the search), then its second.
    assert len(chat.model.calls) == 6
    for first in (0, 2, 4):
        assert SEARCH_WORDS in chat.model.shown(first)
    for second, earlier in ((1, ()), (3, (2,)), (5, (2, 4))):
        shown = chat.model.shown(second)
        assert SEARCH_WORDS not in shown
        for run in earlier:
            # Every exchange since: each earlier request's episode, at its second pass's.
            assert f"meaning of run {run}" in shown
        for run in (1, 3, 5):
            assert f"meaning of run {run}" not in shown, "no first pass's meaning is shown"


async def test_with_the_search_out_of_the_window_no_request_re_runs() -> None:
    """The episode window holds the ten most recent episodes (ADR-0276 §4): with ten of the
    owner's own after it, the search is out of it, and nothing below the cut is shown."""
    chat = await _Chat().searched(at=timedelta(hours=2))
    for index in range(10):
        held = episode(f"own-{index}", at=AT - timedelta(hours=1), text=f"errand {index}")
        await chat.store.add(rescored(held, say=Say.owner(), level=Sureness.NORMAL))

    with capture_logs() as logs:
        stored = [await chat.turn(words) for words in REQUESTS]

    assert _grounds(logs) == []
    assert len(chat.model.calls) == 3
    for one in stored:
        assert _reran(processing(one)) == 0
        assert (one.say, one.level) == (Say.owner(), Sureness.NORMAL)


async def test_after_a_forward_each_later_request_re_runs_once_for_it_on_the_say_s_ground() -> None:
    """The same chain on the say's ground: the forward's episode holds a stranger, which the
    cut's say, the owner's, does not; each later request re-runs once for it, and its
    episode is stored with the owner's say alone, so none re-runs for another's."""
    chat = await _Chat().searched(say=Say.owner_with_a_stranger(), level=Sureness.NORMAL)

    with capture_logs() as logs:
        stored = [await chat.turn(words) for words in REQUESTS]

    assert _grounds(logs) == [["say"]] * 3
    for one in stored:
        assert _reran(processing(one)) == 1
        assert (one.say, one.level) == (Say.owner(), Sureness.NORMAL)
    for second, earlier in ((3, (2,)), (5, (2, 4))):
        for run in earlier:
            assert f"meaning of run {run}" in chat.model.shown(second)


# --- §2:2: a pass that ended before its second pass recorded a version -----------------------


async def test_a_work_whose_second_pass_records_no_version_carries_its_first_pass_s() -> None:
    """§2:2: the second pass's understanding fails, so the pass ends with the re-run
    recorded and no version after it: the episode carries the first pass's say and weak,
    its one version the first pass's, and nothing was written open between the finding and
    the freeze."""
    chat = await _Chat(model=_Understanding(fails=1)).searched(**RELAYED)

    written = await chat.turn(REQUESTS[0])

    record = processing(written)
    assert record.rerun is not None
    assert [one.meaning for one in record.understanding] == ["meaning of run 1"]
    assert (written.say, written.level) == (Say.owner_with_a_stranger(), Sureness.WEAK)
    writes = chat.store.of(written.id)
    assert all(not processing(one).understanding for one in writes[:-1])
    _never_rises(writes)


# --- ADR-0286 §7: a restart in the window -----------------------------------------------------


async def test_a_restart_in_the_window_closes_the_record_as_it_stands() -> None:
    """§2's note: while the second pass's understanding runs, the stored record is the one
    written before the cut, with no version and the work's start level; the next process
    closes it as it stands, and no stored level rose."""
    model = _Understanding(held=1)
    chat = await _Chat(model=model).searched(**RELAYED)
    conversation = await chat.opened()

    await say(chat.harness, conversation, REQUESTS[0], message_id="m-1")
    await asyncio.wait_for(model.entered.wait(), 5)
    (address,) = {one.id for one in chat.store.written if one.id != f"activation:{SEARCHED}"}
    stored = await chat.store.get(address)
    assert isinstance(stored, EpisodicMemory)
    assert processing(stored).is_open
    assert processing(stored).understanding == ()
    assert (stored.say, stored.level) == (Say.owner(), Sureness.NORMAL)

    await OpenEpisodes(
        conversations=chat.harness.conversation_store,
        memory=chat.store,
        now=lambda: AT,
        holds=lambda _address: False,
    ).close_open(stage_limit=64, payload_limit=1 << 20)

    closed = await chat.store.get(address)
    assert isinstance(closed, EpisodicMemory)
    record = processing(closed)
    assert (record.status, record.reason) == (
        ProcessingStatus.INTERRUPTED,
        ProcessingReason.HUB_STOPPED,
    )
    assert record.understanding == ()
    assert (closed.say, closed.level) == (Say.owner(), Sureness.NORMAL)
    _never_rises(chat.store.of(address))
    model.release.set()

    async def ended() -> bool:
        digest = await chat.harness.engine.conversation(conversation)
        return digest is not None and not digest.state.working

    await until(ended, what="the work to end")


# --- §4:2: the score of a work that re-ran on understanding's ask --------------------------------


async def test_a_work_that_re_ran_on_the_ask_is_scored_as_private_as_its_second_pass() -> None:
    """§4:2, ADR-0412 §4:3, §4:4: in a chat set to anyone, the owner's memory is not put in
    front of the first pass; understanding asks, the second pass is shown it, and once the
    mark is recorded the episode is scored for the owner."""
    chat = _Chat(level=ANYONE, records_mark=True, model=_Understanding(asks=True))
    await chat.store.add(memory("m-owners", "kayak rental with Ada", placement=OWNERS_SCORE))

    with capture_logs() as logs:
        written = await chat.turn(REQUESTS[0])

    assert _grounds(logs) == [["ask"]]
    assert "Ada" not in chat.model.shown(0)
    assert "Ada" in chat.model.shown(1)
    assert written.placement.reach == OWNER
    assert {one.placement.reach for one in chat.store.of(written.id)} == {OWNER}


# --- a work that does not re-run --------------------------------------------------------------


async def test_a_work_that_does_not_re_run_is_written_at_admission_every_stage_end_and_freeze() -> (
    None
):
    """§2:2: nothing is withheld from a work whose re-run is not owed: its admission, every
    stage end, and its freeze, its say and level the fold's at each, as built."""
    chat = _Chat()

    written = await chat.turn(REQUESTS[0])

    writes = chat.store.of(written.id)
    record = processing(written)
    assert _reran(record) == 0
    # One open write at least at every stage end, the phases' own writes within a stage
    # beside them (``PhasePath.append``): none is withheld.
    stages = [len(processing(one).stages) for one in writes[:-1]]
    assert stages == sorted(stages)
    assert set(stages) == set(range(len(record.stages)))
    assert {(one.say, one.level) for one in writes} == {(Say.owner(), Sureness.NORMAL)}
