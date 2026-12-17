"""A work starts at its place's privacy and re-runs once when understanding asks.

ADR-0412 §3 and §4:3 to §4:5, over ADR-0394 §4:3 to §4:6's mechanics, driven where the mode
decides through the engine's controller over a chat turn. In a chat set to anyone, standing
in for a group (§10): a work's first pass, its recall included, is shown only what its
starting privacy admits, and it re-runs for nothing it was shown; where understanding's
first run asks to look narrower it re-runs once and only once, its second pass's recall and
understanding and its planning shown what its sight admits, the owner's records among them,
and its mark the owner; its episode records the re-run beside the first pass's recall, every
version it recorded unchanged. In the owner's own chat an ask re-runs nothing, and while
the mode counts no work re-runs, what it is shown unchanged (§6:2).

From PI-b3b what recall's first run is shown in a chat set wider is bounded by the memory
store bound to the work's sight, its ``covers`` bound from the starting privacy (ADR-0449
§4:1), and not by the keeping, whose people limb is removed over a memory (§5:2): the store
leaves the owner's memory out, in either mode.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final

import pytest
from phases_support import (
    chat_turn,
    entries,
    open_conversation,
    phases_harness,
    processing,
    replying,
)
from structlog.testing import capture_logs
from test_engine import AT, Harness
from understanding_support import STATED_PROPOSAL, Rendered, recall_stage, understanding_stage

from ai_assistant.core.errors import ConfigurationError
from ai_assistant.core.types import (
    ControllerRule,
    ControllerStage,
    PeopleSet,
    StageOutcome,
    converted_viewers,
)
from ai_assistant.orchestration.cut import GROUNDS_RERAN, RUN_DECIDED, CutMode
from ai_assistant.orchestration.planning import PlanningStage
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeModelProvider,
    FakePlaceSettingsStore,
)
from ai_assistant.testing.memories import memory
from ai_assistant.testing.tool_calling import DEFAULT_ROUND_TEXT

if TYPE_CHECKING:
    from collections.abc import MutableMapping

    from ai_assistant.core.types import EpisodeProcessingRecord, EpisodicMemory
    from ai_assistant.orchestration.planning import PlannedRound, PlanningInputs
    from ai_assistant.testing import FakeToolCallingCompleter

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
#: The person's words, which recall's first run searches by.
ASKED: Final = "camping trip"
#: What only the owner's memory says.
OWNERS_WORDS: Final = "camping trip with Ada"
#: Understanding's first run asking to look narrower (ADR-0412 §4:3), and its second's reply.
ASKING: Final = json.dumps({"understanding": "A question about a trip.", "look_narrower": True})


class _Chat:
    """One chat at a start level, over a memory recall searches, in ``mode``."""

    def __init__(
        self,
        mode: CutMode,
        *,
        level: PeopleSet,
        secret: bool,
        model: FakeModelProvider | None = None,
        plain: bool = True,
    ) -> None:
        self.level = level
        self.secret = secret
        self.plain = plain
        self.store = FakeMemoryStore(now=lambda: AT)
        self.model = model or FakeModelProvider(reply=STATED_PROPOSAL)
        self.planning: FakeToolCallingCompleter = replying()
        self.settings = FakePlaceSettingsStore()
        self.harness: Harness = phases_harness(
            self.planning,
            memory=self.store,
            understanding=understanding_stage(model=self.model),
            recall=recall_stage(self.store),
            place_settings=self.settings,
            cut_mode=mode,
        )
        self.conversation: str | None = None

    async def open(self) -> _Chat:
        if self.plain:
            await self.store.add(memory("m-plain", "camping trip by the lake"))
        if self.secret:
            await self.store.add(memory("m-secret", OWNERS_WORDS, placement=OWNERS_SCORE))
        self.conversation = await open_conversation(self.harness)
        await self.settings.set_starting_viewers(
            f"conversation:{self.conversation}", converted_viewers(self.level)
        )
        return self

    async def turn(self, text: str = ASKED, *, message_id: str = "m-1") -> EpisodicMemory:
        _, episode = await chat_turn(
            self.harness, text, conversation=self.conversation, message_id=message_id
        )
        return episode

    def understood(self, call: int) -> str:
        """What understanding's ``call``-th run was shown, as rendered."""
        return str(self.model.calls[call].messages[1].content)


async def _chat(  # noqa: PLR0913 — the mode, the chat's privacy, its records and understanding
    mode: CutMode = CutMode.DECIDE,
    *,
    level: PeopleSet = ANYONE,
    secret: bool = True,
    model: FakeModelProvider | None = None,
    plain: bool = True,
    asks: bool = False,
) -> _Chat:
    if asks:
        model = FakeModelProvider.scripted(ASKING, STATED_PROPOSAL)
    return await _Chat(mode, level=level, secret=secret, model=model, plain=plain).open()


def _ran(record: EpisodeProcessingRecord, stage: ControllerStage) -> list[ControllerRule]:
    return [rule for ran, rule, _ in entries(record) if ran is stage]


def _found(record: EpisodeProcessingRecord, *, rerun: bool = False) -> list[str]:
    if rerun:
        assert record.rerun is not None
        decided = record.rerun.recall
    else:
        assert record.recall is not None
        decided = record.recall
    return [item.id for item in decided.items]


def _decided(logs: list[MutableMapping[str, Any]], stage: str) -> list[dict[str, int]]:
    return [
        dict(one["kept_back"])
        for one in logs
        if one["event"] == RUN_DECIDED and one["stage"] == stage
    ]


# --- an ordinary request in a chat set wider (ADR-0412 §3, §10) ---------------------------


async def test_an_ordinary_request_is_shown_only_what_its_starting_privacy_admits() -> None:
    """§3:2, §3:4: the first pass, recall's first run included, is bounded by the chat's
    privacy; the owner's memory is never shown, so nothing re-runs and planning is never
    handed it."""
    chat = await _chat()

    with capture_logs() as logs:
        record = processing(await chat.turn())

    assert ControllerRule.RERUN_DUE not in _ran(record, ControllerStage.RECALL)
    assert record.rerun is None
    assert len(chat.model.calls) == 1
    assert _found(record) == ["m-plain"]
    assert "Ada" not in chat.understood(0)
    assert "camping trip by the lake" in chat.understood(0)
    assert "Ada" not in chat.planning.calls[0].exchange.briefing
    assert not [one for one in logs if one["event"] == GROUNDS_RERAN]


# --- a request whose understanding asks to look narrower (§4:3 to §4:5) --------------------


async def test_a_work_whose_understanding_asks_re_runs_once_and_only_once() -> None:
    """§4:3: ``rerun_due`` makes recall due once, understanding runs once more, and the pass
    goes on from the second pass as from a first: story links, recall's second run and
    planning each once (ADR-0372 §7:3)."""
    chat = await _chat(asks=True)

    with capture_logs() as logs:
        record = processing(await chat.turn())

    assert entries(record)[:7] == [
        (
            ControllerStage.BEGIN_CONVERSATION,
            ControllerRule.CONVERSATION_UNRESOLVED,
            StageOutcome.DONE,
        ),
        (ControllerStage.WINDOWS, ControllerRule.WINDOWS_UNASSEMBLED, StageOutcome.DONE),
        (ControllerStage.RECALL, ControllerRule.NOT_RECALLED, StageOutcome.DONE),
        (ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD, StageOutcome.DONE),
        (ControllerStage.RECALL, ControllerRule.RERUN_DUE, StageOutcome.DONE),
        (ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD, StageOutcome.DONE),
        (ControllerStage.RECALL, ControllerRule.UNDERSTOOD_NOT_RECALLED, StageOutcome.DONE),
    ]
    # The loop guard's counts: recall three times, understanding once more than the one
    # input the work holds; and the pass ended as any finished pass does.
    assert len(_ran(record, ControllerStage.RECALL)) == 3
    assert len(_ran(record, ControllerStage.UNDERSTANDING)) == 2
    assert _ran(record, ControllerStage.RECALL).count(ControllerRule.RERUN_DUE) == 1
    assert record.stages[-1].due is ControllerRule.NOTHING_DUE
    assert [one.version for one in record.understanding] == [1, 2]
    assert len(chat.model.calls) == 2
    # §12:3: the one event of the re-run names the ask.
    (reran,) = [one for one in logs if one["event"] == GROUNDS_RERAN]
    assert reran["grounds"] == ["ask"]


async def test_the_second_pass_is_shown_what_the_work_s_sight_admits() -> None:
    """§4:3, §4:4: recall's first run is bounded by the chat's privacy; once understanding
    asks, recall runs again and understanding is shown the owner's memory, straight to the
    work's limit (the mark meeting it is ``test_start_wide_and_the_ask``'s)."""
    chat = await _chat(asks=True)

    record = processing(await chat.turn())

    assert _found(record) == ["m-plain"]
    assert _found(record, rerun=True) == ["m-plain", "m-secret"]
    assert "Ada" not in chat.understood(0)
    assert "Ada" in chat.understood(1)


async def test_the_episode_records_the_re_run_beside_the_first_pass_s_recall() -> None:
    """ADR-0394 §4:6: ``rerun`` holds the second pass's run of recall and how many versions
    it replaced, ``recall`` keeps the first pass's, and no recorded version changes."""
    chat = await _chat(asks=True)

    record = processing(await chat.turn())

    assert record.rerun is not None
    assert record.rerun.replaced == 1
    assert record.recall is not None
    assert record.recall.items != record.rerun.recall.items
    first, second = record.understanding
    assert (first.version, second.version) == (1, 2)
    assert first.recorded_at <= second.recorded_at
    assert not record.is_open


async def test_planning_after_the_ask_keeps_nothing_back_for_the_chat_s_privacy() -> None:
    """§4:3: every later stage of the work is put in front of what its sight admits, so
    planning is shown the owner's memory and keeps nothing back for the chat's privacy."""
    chat = await _chat(asks=True)

    with capture_logs() as logs:
        await chat.turn()

    briefing = chat.planning.calls[0].exchange.briefing
    assert "Ada" in briefing
    planning = _decided(logs, "planning")
    assert planning, "planning decides what it is handed"
    assert all(one["memory"] == 0 for one in planning)


def _recalled_section(rendered: str) -> str:
    return Rendered(rendered).section("Recalled memories")


async def test_a_first_pass_whose_store_leaves_out_every_find_says_recall_found_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0449 §4:1, §5:2: the memory store bound to the work's sight leaves the owner's
    memory out below the chat's privacy, so recall finds nothing and holds nothing back:
    understanding says recall found no memory, and planning is told of nothing held back.
    On ``main`` the store returned it and the floor keeping's people limb held it back, so
    understanding said only that nothing is shown. That notice, where the keeping emptied
    the section, is ``test_understanding_emptied_notes``'s and
    ``test_cut_filter_understanding``'s."""
    handed: list[PlanningInputs] = []
    plan = PlanningStage.plan

    async def spied(stage: PlanningStage, inputs: PlanningInputs) -> PlannedRound:
        handed.append(inputs)
        return await plan(stage, inputs)

    monkeypatch.setattr(PlanningStage, "plan", spied)
    chat = await _chat(plain=False)

    record = processing(await chat.turn())

    assert _found(record) == []
    assert record.rerun is None
    assert _recalled_section(chat.understood(0)) == (
        "Nothing is shown: recall found no memory for this stimulus."
    )
    assert "Ada" not in chat.understood(0)
    assert handed
    assert all(one.recall_held_back == frozenset() for one in handed)


async def test_a_recall_that_truly_found_nothing_still_says_so() -> None:
    chat = await _chat(plain=False, secret=False)

    record = processing(await chat.turn())

    assert record.rerun is None
    assert _recalled_section(chat.understood(0)) == (
        "Nothing is shown: recall found no memory for this stimulus."
    )


async def test_a_later_request_is_not_shown_a_reply_more_private_than_the_chat() -> None:
    """§3:2, §3:3 (§10's next message in the group, and a request after a private exchange):
    a later turn starts at the chat's privacy again, so the earlier reply, scored for the
    owner (this harness records no mark, so ADR-0393 §4:4 scores it for its home's people),
    is not put in front of it, and nothing re-runs for it; the person's own earlier words,
    at the chat's privacy, are."""
    chat = await _chat(secret=False)
    first = processing(await chat.turn())
    assert first.rerun is None

    second = processing(await chat.turn("and the canoe?", message_id="m-2"))

    assert second.rerun is None
    assert DEFAULT_ROUND_TEXT not in chat.understood(1)
    assert "camping trip" in chat.understood(1), "the person's own earlier words, at anyone"


# --- where an ask re-runs nothing --------------------------------------------------------


@pytest.mark.parametrize(
    ("level", "asks"),
    [
        pytest.param(ANYONE, False, id="no-ask"),
        pytest.param(OWNER, True, id="the-owners-own-chat-asking"),
        pytest.param(OWNER, False, id="the-owners-own-chat"),
    ],
)
async def test_a_work_re_runs_only_on_an_ask_that_answers(level: PeopleSet, *, asks: bool) -> None:
    """§4:3: no ask, no re-run; and in the owner's own chat at its default privacy, which
    admits everything the owner may see, an ask is read and nothing re-runs: its one pass is
    shown the owner's memory, as it was before (the guard)."""
    chat = await _chat(level=level, asks=asks)

    record = processing(await chat.turn())

    assert ControllerRule.RERUN_DUE not in _ran(record, ControllerStage.RECALL)
    assert record.rerun is None
    assert [one.version for one in record.understanding] == [1]
    assert len(chat.model.calls) == 1
    if level == OWNER:
        assert _found(record) == ["m-plain", "m-secret"]
        assert "Ada" in chat.understood(0)
        assert "Ada" in chat.planning.calls[0].exchange.briefing


# --- while the mode counts ---------------------------------------------------------------


async def test_while_the_mode_counts_no_work_re_runs_and_nothing_shown_changes() -> None:
    """§6:2: ``rerun_due`` never answers, an ask included; the first pass is the pass, and
    the keeping keeps nothing back. ADR-0449 §4:1: the memory store bound to the work's
    sight leaves the owner's memory out below the chat's privacy in this mode too, so it is
    not shown (ADR-0449's row U7, "decide whatever the mode", test-only); on ``main`` the
    store returned it and the first pass was shown it."""
    chat = await _chat(CutMode.COUNT, asks=True)

    with capture_logs() as logs:
        record = processing(await chat.turn())

    assert _ran(record, ControllerStage.RECALL) == [
        ControllerRule.NOT_RECALLED,
        ControllerRule.UNDERSTOOD_NOT_RECALLED,
    ]
    assert _ran(record, ControllerStage.UNDERSTANDING) == [ControllerRule.NOT_UNDERSTOOD]
    assert record.rerun is None
    assert _found(record) == ["m-plain"]
    assert len(chat.model.calls) == 1
    assert "Ada" not in chat.understood(0)
    assert "Ada" not in chat.planning.calls[0].exchange.briefing
    assert not [one for one in logs if one["event"] == RUN_DECIDED]


def test_an_engine_that_could_not_re_run_is_not_built_deciding() -> None:
    """ADR-0394 §4:3: the re-run makes recall due, so the deciding mode needs it beside
    understanding; an engine without understanding takes no cut and re-runs nothing."""
    with pytest.raises(ConfigurationError, match="recall stage wired beside understanding"):
        Harness(understanding=understanding_stage(), cut_mode=CutMode.DECIDE)
    assert Harness(cut_mode=CutMode.DECIDE).engine._cut_mode is CutMode.DECIDE
    store = FakeMemoryStore(now=lambda: AT)
    wired = Harness(
        memory=store,
        understanding=understanding_stage(),
        recall=recall_stage(store),
        cut_mode=CutMode.DECIDE,
    )
    assert wired.engine._cut_mode is CutMode.DECIDE


# --- a relay mark the first pass recorded (ADR-0351 §5:9) ----------------------------------


async def test_a_relay_mark_the_first_pass_recorded_holds_on_the_second_pass_s_version() -> None:
    """The second pass's model is shown no first-pass relay mark (ADR-0372 §6:7), and the
    version it records carries it, so the episode is captured whole."""
    model = FakeModelProvider.scripted(
        json.dumps(
            {"understanding": "A pasted note about a trip.", "relayed": True, "look_narrower": True}
        ),
        json.dumps({"understanding": "A note about a trip.", "relayed": False}),
    )
    chat = await _chat(model=model)

    record = processing(await chat.turn())

    assert record.rerun is not None
    assert [(one.version, one.relayed) for one in record.understanding] == [(1, True), (2, True)]
    assert record.status is not None
    assert not record.is_open
