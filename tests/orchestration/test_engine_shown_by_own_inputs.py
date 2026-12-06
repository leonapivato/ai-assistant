"""What a work is shown without asking, chosen by its own inputs' voices, through the engine.

ADR-0410 §2, §3 and §5's rows, driven over a chat turn in the owner's own chat at the
owner's start level, with a person-model store wired and the cut's mode and the check's set
by hand, each build of the four as its engine reads them (the composition root's build is
the one where both decide). Where both decide, an item of the person block carrying a voice
the request's own input does not hold is shown to no run of the work, and costs it no
re-run; the owner's own chat with nothing weak or outside is shown every item, as built; and
in every other build every item is handed as built, the ``person_block`` event counting what
would have been left out (§2:8, §6:1).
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
from story_support import OWNER_ONLY, episode
from structlog.testing import capture_logs
from test_engine import AT
from understanding_support import STATED_PROPOSAL, recall_stage, understanding_stage

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ControllerRule,
    PeopleSet,
    PersonActHow,
    PersonModelAct,
    ProfileField,
    Say,
    Sureness,
    converted_score,
    converted_viewers,
)
from ai_assistant.orchestration.cut import GROUNDS_RERAN, CutMode
from ai_assistant.orchestration.person_block import PersonBlocks
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeMemoryStore,
    FakeModelProvider,
    FakePersonModelStore,
    FakePlaceSettingsStore,
)
from ai_assistant.testing.memories import memory
from ai_assistant.testing.scores import OWNERS_STAMPS

if TYPE_CHECKING:
    from collections.abc import MutableMapping

    from test_engine import Harness

    from ai_assistant.core.types import EpisodeProcessingRecord, LevelField, SayField
    from ai_assistant.testing import FakeToolCallingCompleter

pytestmark = pytest.mark.anyio

OWNER: Final = PeopleSet.owner()
OWNERS: Final = Say.owner()
PANEL: Final = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)
#: The person's words, which recall searches by; no item of the block holds them.
ASKED: Final = "camping trip"

#: The four builds: (the cut's mode, the check's mode decides).
BUILDS: Final = pytest.mark.parametrize(
    ("mode", "decides"),
    [
        pytest.param(CutMode.COUNT, False, id="both-count"),
        pytest.param(CutMode.COUNT, True, id="the-cut-counts"),
        pytest.param(CutMode.DECIDE, False, id="the-check-counts"),
        pytest.param(CutMode.DECIDE, True, id="both-decide"),
    ],
)

#: The earlier work that searched the web, its episode the owner's at weak.
SEARCHED: Final = "a-search"
#: Understanding's reply where the request continues the search's story (ADR-0300 §6:7).
CONTINUES_THE_SEARCH: Final = json.dumps(
    {"understanding": "The input continues the trip.", "belongs_to": ["P1"]}
)


class _Chat:
    """The owner's chat at the owner's start level, with the person model wired."""

    def __init__(self, mode: CutMode, *, decides: bool, reply: str = STATED_PROPOSAL) -> None:
        self.store = FakeMemoryStore(now=lambda: AT)
        self.people = FakePersonModelStore(now=lambda: AT)
        self.model = FakeModelProvider(reply=reply)
        self.planning: FakeToolCallingCompleter = replying()
        self.settings = FakePlaceSettingsStore()
        self.harness: Harness = phases_harness(
            self.planning,
            memory=self.store,
            understanding=understanding_stage(model=self.model),
            recall=recall_stage(self.store),
            place_settings=self.settings,
            cut_mode=mode,
            person_blocks=PersonBlocks(store=self.people, memory=self.store),
        )
        if decides:
            # The check's mode, as the switch's build reads it (ADR-0397 §7:6).
            self.harness.engine._say_check = SayCheckMode.DECIDE
        self.conversation: str | None = None

    async def field(
        self,
        field: ProfileField,
        value: str,
        *,
        say: SayField = OWNERS,
        level: LevelField = LOWERS_NOTHING,
    ) -> _Chat:
        await self.people.set_field(
            OWNER_PERSON_ID,
            field,
            value,
            act=PANEL,
            score=converted_score(say, level, OWNERS_SCORE),
        )
        return self

    async def pinned(
        self, record_id: str, words: str, *, say: SayField, level: LevelField
    ) -> _Chat:
        await self.store.add(memory(record_id, words, placement=OWNERS_SCORE, say=say, level=level))
        await self.people.add_pin(OWNER_PERSON_ID, record_id, act=PANEL, score=OWNERS_STAMPS)
        return self

    async def searched(self) -> _Chat:
        """An earlier work in the chat that searched the web: its episode the owner's at
        weak, shown to a later work as ``P1``."""
        held = episode(SEARCHED, text="camping trip at Riverside", placement=OWNER_ONLY)
        await self.store.add(held.model_copy(update={"say": Say.owner(), "level": Sureness.WEAK}))
        return self

    async def turn(self) -> EpisodeProcessingRecord:
        if self.conversation is None:
            self.conversation = await open_conversation(self.harness)
            await self.settings.set_start_level(
                f"conversation:{self.conversation}", converted_viewers(OWNER)
            )
        _, written = await chat_turn(
            self.harness, ASKED, conversation=self.conversation, message_id="m-1"
        )
        return processing(written)

    def understood(self, call: int = 0) -> str:
        return str(self.model.calls[call].messages[1].content)

    @property
    def briefing(self) -> str:
        return self.planning.calls[0].exchange.briefing


def _reran(record: EpisodeProcessingRecord) -> int:
    return [rule for _, rule, _ in entries(record)].count(ControllerRule.RERUN_DUE)


def _event(logs: list[MutableMapping[str, Any]], name: str) -> list[MutableMapping[str, Any]]:
    return [one for one in logs if one["event"] == name]


def _left_out(logs: list[MutableMapping[str, Any]]) -> tuple[str, int, int, int]:
    (event,) = _event(logs, "person_block")
    return (
        event["voices"],
        event["voices_left_out_fields"],
        event["voices_left_out_memories"],
        event["voices_left_out_suggestions"],
    )


def _deciding(mode: CutMode, *, decides: bool) -> bool:
    return mode is CutMode.DECIDE and decides


# --- §5's first row: the owner's own chat, nothing weak or outside ------------------------------


@BUILDS
async def test_the_owner_s_own_chat_is_shown_every_item_and_re_runs_nothing(
    mode: CutMode, *, decides: bool
) -> None:
    """§5's first row, §2's note: a field the owner set on the panel, one a work set at
    normal, and a pinned memory at normal are all shown to understanding and planning, in
    every build; nothing re-runs, and nothing is counted left out. If this fails, the lane
    stops."""
    chat = await _Chat(mode, decides=decides).field(ProfileField.NAME, "Robin")
    await chat.field(ProfileField.TIME_ZONE, "Europe/Paris", level=Sureness.NORMAL)
    await chat.pinned("m-diet", "Eats no meat.", say=Say.owner(), level=Sureness.NORMAL)

    with capture_logs() as logs:
        record = await chat.turn()

    assert _reran(record) == 0
    assert len(chat.model.calls) == 1
    for words in ("Robin", "Europe/Paris", "Eats no meat."):
        assert words in chat.understood()
        assert words in chat.briefing
    assert _left_out(logs) == ("decide" if _deciding(mode, decides=decides) else "count", 0, 0, 0)
    assert not _event(logs, GROUNDS_RERAN)


# --- §5's second row: a pinned memory at weak ---------------------------------------------------


@BUILDS
async def test_a_pinned_memory_at_weak_is_not_shown_and_costs_no_re_run(
    mode: CutMode, *, decides: bool
) -> None:
    """§5's second row: where both decide, the pin a weak message wrote is shown to no run
    and nothing re-runs (as built, the first pass was shown it and the work re-ran once
    without it); in every other build it is shown, and counted as what would be left out."""
    chat = await _Chat(mode, decides=decides).field(ProfileField.NAME, "Robin")
    await chat.pinned("m-weak", "Call me Robbie.", say=Say.owner(), level=Sureness.WEAK)
    await chat.pinned("m-diet", "Eats no meat.", say=Say.owner(), level=Sureness.NORMAL)

    with capture_logs() as logs:
        record = await chat.turn()

    deciding = _deciding(mode, decides=decides)
    assert _reran(record) == 0
    assert len(chat.model.calls) == 1
    assert "Eats no meat." in chat.understood()
    assert "Eats no meat." in chat.briefing
    assert ("Robbie" in chat.understood()) is not deciding
    assert ("Robbie" in chat.briefing) is not deciding
    # The slot never says the person pinned or keeps nothing (§2:6).
    assert "pinned nothing" not in chat.understood()
    assert _left_out(logs) == ("decide" if deciding else "count", 0, 1, 0)
    assert not _event(logs, GROUNDS_RERAN)


# --- §5's fourth row: a profile field at weak ---------------------------------------------------


async def test_a_field_at_weak_is_left_out_alone_and_nothing_says_it_is_not_set() -> None:
    """§5's fourth row, §2:6, §3: where both decide, the time zone a tap at weak set is not
    shown; the name is, and the rest of the profile; nothing says the zone is not set; every
    time is in the system's zone; nothing re-runs."""
    chat = await _Chat(CutMode.DECIDE, decides=True).field(ProfileField.NAME, "Robin")
    await chat.field(ProfileField.LANGUAGE, "English", level=Sureness.NORMAL)
    await chat.field(ProfileField.TIME_ZONE, "Europe/Paris", level=Sureness.WEAK)

    with capture_logs() as logs:
        record = await chat.turn()

    assert _reran(record) == 0
    assert len(chat.model.calls) == 1
    for shown in (chat.understood(), chat.briefing):
        assert "Robin" in shown
        assert "English" in shown
        assert "Europe/Paris" not in shown
        assert "not set a time zone" not in shown
        assert "holds no time zone" not in shown
    assert _left_out(logs) == ("decide", 1, 0, 0)


async def test_a_field_left_out_says_nothing_untrue_of_the_other_fields() -> None:
    """§2:6: with the name and the assistant's name both left out, neither is said to be
    not set; a field the owner never set still is."""
    chat = await _Chat(CutMode.DECIDE, decides=True).field(
        ProfileField.NAME, "Robin", level=Sureness.WEAK
    )
    await chat.field(ProfileField.ASSISTANT_NAME, "Hal", level=Sureness.WEAK)

    await chat.turn()

    for shown in (chat.understood(), chat.briefing):
        assert "Robin" not in shown
        assert "Hal" not in shown
        assert "has not set a name" not in shown
        assert "not set a name for" not in shown
        assert "not set how they like to be addressed" in shown


# --- §5's sixth row: a link adds no item back ---------------------------------------------------


async def test_a_request_continuing_the_search_s_story_is_not_shown_a_weak_pin() -> None:
    """§5's sixth row, §2:3: the request links the search's episode at weak, so the cut's
    level is weak and the weak pin is below it on no ground; but the pin was chosen by the
    request's own input, at normal, so no run of the work is shown it, planning included,
    and nothing re-runs."""
    chat = await _Chat(CutMode.DECIDE, decides=True, reply=CONTINUES_THE_SEARCH).searched()
    await chat.pinned("m-weak", "Call me Robbie.", say=Say.owner(), level=Sureness.WEAK)

    record = await chat.turn()

    (version,) = record.understanding
    assert [one.id for one in version.story_links] == [SEARCHED]
    assert _reran(record) == 0
    assert "Riverside" in chat.briefing
    assert "Robbie" not in chat.understood()
    assert "Robbie" not in chat.briefing
