"""A work re-runs once without what is below its cut (ADR-0394 §4:3 to §4:6).

Driven where the mode decides, through the engine's controller over a chat turn: a work
whose first pass was put in front of a block below its cut re-runs once and only once; its
second pass's recall and understanding hold nothing below the cut; its episode records the
re-run beside the first pass's recall, every version it recorded unchanged; and planning is
given the second pass's recall. A work whose first pass was shown nothing below its cut does
not re-run, and while the mode counts no work re-runs, what it is shown unchanged (§6:2).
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
)
from ai_assistant.orchestration.cut import RUN_DECIDED, BlockKind, CutMode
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
        await self.settings.set_start_level(f"conversation:{self.conversation}", self.level)
        return self

    async def turn(self, text: str = ASKED, *, message_id: str = "m-1") -> EpisodicMemory:
        _, episode = await chat_turn(
            self.harness, text, conversation=self.conversation, message_id=message_id
        )
        return episode

    def understood(self, call: int) -> str:
        """What understanding's ``call``-th run was shown, as rendered."""
        return str(self.model.calls[call].messages[1].content)


async def _chat(
    mode: CutMode = CutMode.DECIDE,
    *,
    level: PeopleSet = ANYONE,
    secret: bool = True,
    model: FakeModelProvider | None = None,
    plain: bool = True,
) -> _Chat:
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


# --- a work whose first pass was shown a block below its cut ---------------------------


async def test_a_work_shown_a_block_below_its_cut_re_runs_once_and_only_once() -> None:
    """§4:3, §4:4: ``rerun_due`` makes recall due once, understanding runs once more, and
    the pass goes on from the second pass as from a first: story links, recall's second
    run and planning each once (ADR-0372 §7:3)."""
    chat = await _chat()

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


async def test_the_second_pass_s_recall_and_understanding_hold_nothing_below_the_cut() -> None:
    """§4:5: recall searches as the first run does and keeps only what is not below the
    cut; understanding is shown that recall, and nothing the first pass found."""
    chat = await _chat()

    record = processing(await chat.turn())

    assert _found(record) == ["m-plain", "m-secret"], "the first pass is unbounded (§2:2)"
    assert _found(record, rerun=True) == ["m-plain"]
    assert "Ada" in chat.understood(0)
    assert "Ada" not in chat.understood(1)
    assert "camping trip by the lake" in chat.understood(1)


async def test_the_episode_records_the_re_run_beside_the_first_pass_s_recall() -> None:
    """§4:6: ``rerun`` holds the second pass's run of recall and how many versions it
    replaced, ``recall`` keeps the first pass's, and no recorded version changes."""
    chat = await _chat()

    record = processing(await chat.turn())

    assert record.rerun is not None
    assert record.rerun.replaced == 1
    assert record.recall is not None
    assert record.recall.items != record.rerun.recall.items
    first, second = record.understanding
    assert (first.version, second.version) == (1, 2)
    assert first.recorded_at <= second.recorded_at
    assert not record.is_open


async def test_planning_is_given_the_second_pass_s_recall() -> None:
    """§4:6's last sentence: planning reads ``rerun``'s recall, so nothing it is handed is
    below the cut and its own filter keeps nothing back; the briefing names no find of the
    first pass's alone."""
    chat = await _chat()

    with capture_logs() as logs:
        await chat.turn()

    briefing = chat.planning.calls[0].exchange.briefing
    assert "camping trip by the lake" in briefing
    assert "Ada" not in briefing
    planning = _decided(logs, "planning")
    assert planning, "planning decides what it is handed"
    assert all(one["memory"] == 0 for one in planning)


def _recalled_section(rendered: str) -> str:
    return Rendered(rendered).section("Recalled memories")


async def test_a_second_pass_whose_every_find_recall_held_back_says_only_that_nothing_is_shown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0353 §8:2: recall found the owner's memory, and the re-run's recall held it back
    below the cut before understanding or planning was handed it. The second pass says only
    that nothing is shown, never that recall found no memory; planning is told so too."""
    handed: list[PlanningInputs] = []
    plan = PlanningStage.plan

    async def spied(stage: PlanningStage, inputs: PlanningInputs) -> PlannedRound:
        handed.append(inputs)
        return await plan(stage, inputs)

    monkeypatch.setattr(PlanningStage, "plan", spied)
    chat = await _chat(plain=False)

    record = processing(await chat.turn())

    assert _found(record) == ["m-secret"]
    assert _found(record, rerun=True) == []
    assert "Ada" in chat.understood(0)
    assert _recalled_section(chat.understood(1)) == "Nothing is shown."
    assert "Ada" not in chat.understood(1)
    assert handed
    assert all(one.recall_held_back == {BlockKind.MEMORY} for one in handed)


async def test_a_recall_that_truly_found_nothing_still_says_so() -> None:
    chat = await _chat(plain=False, secret=False)

    record = processing(await chat.turn())

    assert record.rerun is None
    assert _recalled_section(chat.understood(0)) == (
        "Nothing is shown: recall found no memory for this stimulus."
    )


async def test_the_window_s_records_below_the_cut_are_left_out_of_the_second_pass() -> None:
    """§2:3, §4:5: a later turn's first pass is shown the earlier reply, its home's people's,
    which is below a chat set to anyone; the second pass is not."""
    chat = await _chat(secret=False)
    first = processing(await chat.turn())
    assert first.rerun is None, "the first turn's pass was shown nothing below its cut"

    second = processing(await chat.turn("and the canoe?", message_id="m-2"))

    assert second.rerun is not None
    assert DEFAULT_ROUND_TEXT in chat.understood(1)
    assert DEFAULT_ROUND_TEXT not in chat.understood(2)
    assert "camping trip" in chat.understood(2), "the person's own earlier words, at anyone"


# --- a work whose first pass was not ---------------------------------------------------


@pytest.mark.parametrize(
    ("level", "secret"),
    [
        pytest.param(ANYONE, False, id="nothing-below-anyone"),
        pytest.param(OWNER, True, id="a-chat-at-its-own-level"),
    ],
)
async def test_a_work_shown_nothing_below_its_cut_does_not_re_run(
    level: PeopleSet, secret: bool
) -> None:
    """§4:3: no block of its first pass below its cut, so the first pass counts."""
    chat = await _chat(level=level, secret=secret)

    record = processing(await chat.turn())

    assert ControllerRule.RERUN_DUE not in _ran(record, ControllerStage.RECALL)
    assert record.rerun is None
    assert [one.version for one in record.understanding] == [1]
    assert len(chat.model.calls) == 1


# --- while the mode counts ---------------------------------------------------------------


async def test_while_the_mode_counts_no_work_re_runs_and_nothing_shown_changes() -> None:
    """§6:2: ``rerun_due`` never answers; the first pass is the pass, shown everything."""
    chat = await _chat(CutMode.COUNT)

    with capture_logs() as logs:
        record = processing(await chat.turn())

    assert _ran(record, ControllerStage.RECALL) == [
        ControllerRule.NOT_RECALLED,
        ControllerRule.UNDERSTOOD_NOT_RECALLED,
    ]
    assert _ran(record, ControllerStage.UNDERSTANDING) == [ControllerRule.NOT_UNDERSTOOD]
    assert record.rerun is None
    assert _found(record) == ["m-plain", "m-secret"]
    assert len(chat.model.calls) == 1
    assert "Ada" in chat.understood(0)
    assert "Ada" in chat.planning.calls[0].exchange.briefing
    assert not [one for one in logs if one["event"] == RUN_DECIDED]


def test_an_engine_that_could_not_re_run_is_not_built_deciding() -> None:
    """§4:3: the re-run makes recall due, so the deciding mode needs it beside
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
        json.dumps({"understanding": "A pasted note about a trip.", "relayed": True}),
        json.dumps({"understanding": "A note about a trip.", "relayed": False}),
    )
    chat = await _chat(model=model)

    record = processing(await chat.turn())

    assert record.rerun is not None
    assert [(one.version, one.relayed) for one in record.understanding] == [(1, True), (2, True)]
    assert record.status is not None
    assert not record.is_open
