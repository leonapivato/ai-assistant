"""A whole work re-runs once on any ground of its cut, through the engine.

ADR-0398 §4, the voices' ground as ADR-0409 §2 has it: its people limb (``say``) and its
strength limb (``level``). Driven over a chat turn in the owner's chat at the owner's start
level, recall finding what its first run finds, with the cut's mode and the check's set by
hand, each build of the four as its engine reads them (the composition root's build is the
one where both decide). Where both decide, a work whose first pass was shown a block below
its cut on any ground re-runs once, its second pass and planning shown nothing below it,
its say and level counted afresh, so a work that shed a weaker voice runs and writes at its
own strength (ADR-0409 §2:6); in every other build nothing changes (ADR-0398 §6:2).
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
    written,
)
from story_support import OWNER_ONLY, episode
from structlog.testing import capture_logs
from test_engine import AT
from understanding_support import STATED_PROPOSAL, recall_stage, understanding_stage

from ai_assistant.core.types import (
    HUB_STAMP,
    OWNER_PERSON_ID,
    UNKNOWN,
    ControllerRule,
    MessageAuthor,
    PeopleSet,
    RecordHome,
    Say,
    Score,
    Stamp,
    Sureness,
    Viewers,
    converted_viewers,
)
from ai_assistant.orchestration.cut import (
    GROUNDS_CUT_COUNTED,
    GROUNDS_RERAN,
    GROUNDS_RUN_COUNTED,
    CutMode,
)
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
    from collections.abc import MutableMapping

    from test_engine import Harness

    from ai_assistant.core.types import EpisodeProcessingRecord, EpisodicMemory
    from ai_assistant.testing import FakeToolCallingCompleter

pytestmark = pytest.mark.anyio

OWNER: Final = PeopleSet.owner()
ANYONE: Final = PeopleSet.anyone()
#: The person's words, which recall searches by.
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


class _Chat:
    """The owner's chat at the owner's start level, over a memory store recall searches."""

    def __init__(
        self,
        mode: CutMode,
        *,
        decides: bool,
        level: PeopleSet = OWNER,
        reply: str = STATED_PROPOSAL,
    ) -> None:
        self.level = level
        self.store = FakeMemoryStore(now=lambda: AT)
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
        )
        if decides:
            # The check's mode, as the switch's build reads it from its phases (ADR-0397
            # §7:6): the work's one reading of it is taken at admission.
            self.harness.engine._say_check = SayCheckMode.DECIDE
        self.conversation: str | None = None

    async def holding(self, record_id: str, words: str, **said: Any) -> _Chat:
        await self.store.add(memory(record_id, words, **said))
        return self

    async def searched(self) -> _Chat:
        """An earlier work in the chat that searched the web: its episode, the owner's, at
        weak, which the episode window shows a later work as ``P1`` (ADR-0395 §3's row for
        what a work writes; ADR-0398 §4's note)."""
        held = episode(SEARCHED, text="camping trip at Riverside", placement=OWNER_ONLY)
        await self.store.add(rescored(held, say=Say.owner(), level=Sureness.WEAK))
        return self

    async def turn(self) -> EpisodicMemory:
        if self.conversation is None:
            self.conversation = await open_conversation(self.harness)
            await self.settings.set_start_level(
                f"conversation:{self.conversation}", converted_viewers(self.level)
            )
        _, episode = await chat_turn(
            self.harness, ASKED, conversation=self.conversation, message_id="m-1"
        )
        return episode

    def understood(self, call: int) -> str:
        """What understanding's ``call``-th run was shown, as rendered."""
        return str(self.model.calls[call].messages[1].content)

    @property
    def briefing(self) -> str:
        return self.planning.calls[0].exchange.briefing

    async def replied(self) -> list[tuple[object, object]]:
        """The say and level of each message the work sent into the chat."""
        assert self.conversation is not None
        sent = await written(self.harness, self.conversation)
        return [(one.say, one.level) for one in sent if one.author is MessageAuthor.ASSISTANT]


def _found(record: EpisodeProcessingRecord, *, rerun: bool = False) -> list[str]:
    decided = record.rerun.recall if rerun and record.rerun is not None else record.recall
    assert decided is not None
    return [item.id for item in decided.items]


def _reran(record: EpisodeProcessingRecord) -> int:
    return [rule for _, rule, _ in entries(record)].count(ControllerRule.RERUN_DUE)


def _events(logs: list[MutableMapping[str, Any]], name: str) -> list[MutableMapping[str, Any]]:
    return [one for one in logs if one["event"] == name]


#: The earlier work that searched the web.
SEARCHED: Final = "a-search"
#: Understanding's reply where the request continues the search's story: it belongs with
#: the search's episode, shown as ``P1`` (ADR-0300 §6:7).
CONTINUES_THE_SEARCH: Final = json.dumps(
    {"understanding": "The input continues the trip.", "belongs_to": ["P1"]}
)
#: The owner's own, at the owner's chat's level: below the cut on no ground.
THE_OWNERS: Final = {"placement": OWNERS_SCORE, "say": Say.owner(), "level": Sureness.NORMAL}


# --- OUT-09: a later request linking no story holding the search ------------------------------


@BUILDS
async def test_after_a_search_a_request_linking_no_story_re_runs_once_without_it_only_once_deciding(
    mode: CutMode, *, decides: bool
) -> None:
    """OUT-09, ADR-0409 §2, §4's first row: the cut is at the request's own strength, the
    owner at normal for the owner's chat, so the search's episode, naming the owner at weak,
    is below it; the work re-runs once without it on ``level``, its voices are counted
    afresh from the second pass, and what it writes after carries the owner at normal: its
    reply, and its episode, which ADR-0404 §2:1 has carry its second pass's. In every other
    build the work does not re-run, is shown what it is shown today, and its episode is weak
    (§6:2, ADR-0409 §7:2)."""
    chat = await _Chat(mode, decides=decides).searched()

    with capture_logs() as logs:
        written = await chat.turn()
    record = processing(written)

    deciding = mode is CutMode.DECIDE and decides
    assert "Riverside" in chat.understood(0)
    if deciding:
        assert _reran(record) == 1
        assert record.rerun is not None
        assert "Riverside" not in chat.understood(1)
        assert "Riverside" not in chat.briefing
        assert await chat.replied() == [(Say.owner(), Sureness.NORMAL)]
        assert (written.say, written.level) == (Say.owner(), Sureness.NORMAL)
        (event,) = _events(logs, GROUNDS_RERAN)
        assert (event["grounds"], event["cut_level"]) == (["level"], "normal")
        assert not _events(logs, GROUNDS_CUT_COUNTED)
        assert not _events(logs, GROUNDS_RUN_COUNTED)
    else:
        assert _reran(record) == 0
        assert record.rerun is None
        assert len(chat.model.calls) == 1
        assert "Riverside" in chat.briefing
        assert await chat.replied() == [(Say.owner(), Sureness.WEAK)]
        assert (written.say, written.level) == (Say.owner(), Sureness.WEAK)
        assert not _events(logs, GROUNDS_RERAN)
        (counted,) = _events(logs, GROUNDS_CUT_COUNTED)
        assert counted["rerun_beyond_audience"] is True
        assert dict(counted["level_below"])["episode"] == 1


# --- understanding's ask and the say's ground at once: one re-run (ADR-0412 §4:5) -----------

#: Understanding asking, on every run, to look narrower (ADR-0412 §4:3); code reads its first.
ASKING: Final = json.dumps({"understanding": "A question about a trip.", "look_narrower": True})


async def test_the_ask_and_a_block_below_on_the_say_s_ground_re_run_once() -> None:
    """§4:6, ADR-0412 §4:5: a work re-runs once whichever grounds apply. In a chat set to
    anyone, the owner's memory is not put in front of the first pass (ADR-0412 §3:2), and
    anyone's holding a stranger is below on the say's; understanding asks. One re-run, its
    event naming both, the second pass shown the owner's memory and not the stranger's."""
    chat = await _Chat(CutMode.DECIDE, decides=True, level=ANYONE, reply=ASKING).holding(
        "m-owners", "camping trip with Ada", **THE_OWNERS
    )
    await chat.holding(
        "m-stranger",
        "camping trip: Riverside has space",
        say=Say.a_stranger(),
        level=Sureness.NORMAL,
    )

    with capture_logs() as logs:
        episode = await chat.turn()

    record = processing(episode)
    assert _found(record) == ["m-stranger"]
    assert _reran(record) == 1
    assert record.rerun is not None
    assert record.rerun.replaced == 1
    assert _found(record, rerun=True) == ["m-owners"]
    assert [one.version for one in record.understanding] == [1, 2]
    assert len(chat.model.calls) == 2
    assert "Ada" not in chat.understood(0)
    assert "Riverside" in chat.understood(0)
    assert "Ada" in chat.understood(1)
    assert "Ada" in chat.briefing
    assert "Riverside" not in chat.understood(1)
    assert "Riverside" not in chat.briefing
    (event,) = _events(logs, GROUNDS_RERAN)
    assert event["grounds"] == ["say", "ask"]


async def test_the_ask_and_a_block_below_on_the_level_s_ground_re_run_once() -> None:
    """§4:6, ADR-0409 §2:5, ADR-0412 §4:5: in a chat set to anyone, anyone's memory naming
    the owner at weak is below on the strength limb, and understanding asks: one re-run, its
    event naming both, the second pass shown the owner's memory and not the weak one."""
    chat = await _Chat(CutMode.DECIDE, decides=True, level=ANYONE, reply=ASKING).holding(
        "m-owners", "camping trip with Ada", **THE_OWNERS
    )
    await chat.holding(
        "m-weak", "camping trip: Riverside has space", say=Say.owner(), level=Sureness.WEAK
    )

    with capture_logs() as logs:
        episode = await chat.turn()

    record = processing(episode)
    assert _found(record) == ["m-weak"]
    assert _reran(record) == 1
    assert _found(record, rerun=True) == ["m-owners"]
    assert len(chat.model.calls) == 2
    assert "Ada" not in chat.understood(0)
    assert "Riverside" in chat.understood(0)
    assert "Ada" in chat.understood(1)
    assert "Riverside" not in chat.understood(1)
    assert "Riverside" not in chat.briefing
    (event,) = _events(logs, GROUNDS_RERAN)
    assert event["grounds"] == ["level", "ask"]


async def test_a_block_below_on_both_limbs_re_runs_once_naming_both() -> None:
    """ADR-0409 §2:5: anyone's voice beside the owner's in one memory and the owner at weak
    in another, both the owner's people: one re-run, its event naming both limbs, and the
    work then runs and writes as the owner at normal."""
    chat = await _Chat(CutMode.DECIDE, decides=True).holding(
        "m-forwarded",
        "camping trip, forwarded: bring the tent",
        placement=OWNERS_SCORE,
        say=Say.owner_with_a_stranger(),
        level=Sureness.NORMAL,
    )
    await chat.holding(
        "m-weak",
        "camping trip: Riverside has space",
        placement=OWNERS_SCORE,
        say=Say.owner(),
        level=Sureness.WEAK,
    )

    with capture_logs() as logs:
        written = await chat.turn()

    record = processing(written)
    assert _reran(record) == 1
    for words in ("tent", "Riverside"):
        assert words in chat.understood(0)
        assert words not in chat.understood(1)
        assert words not in chat.briefing
    (event,) = _events(logs, GROUNDS_RERAN)
    assert event["grounds"] == ["say", "level"]
    assert (written.say, written.level) == (Say.owner(), Sureness.NORMAL)


# --- a forward's work sheds by the say's ground ------------------------------------------------


async def test_a_block_holding_a_stranger_is_shed_by_the_say_s_ground_once_deciding() -> None:
    """§4:2, §4's note: the cut's say is the owner's, so what holds a stranger the cut does
    not, as a forward's words do, is below it on the say's ground and shed by the re-run."""
    chat = await _Chat(CutMode.DECIDE, decides=True).holding(
        "m-forwarded",
        "camping trip, forwarded: bring the tent",
        placement=OWNERS_SCORE,
        say=Say.owner_with_a_stranger(),
        level=Sureness.NORMAL,
    )

    with capture_logs() as logs:
        episode = await chat.turn()

    record = processing(episode)
    assert _found(record) == ["m-forwarded"]
    assert _reran(record) == 1
    assert "tent" in chat.understood(0)
    assert "tent" not in chat.understood(1)
    assert "tent" not in chat.briefing
    (event,) = _events(logs, GROUNDS_RERAN)
    assert event["grounds"] == ["say"]


# --- the owner's own words in their own chat: nothing changes ----------------------------------


@BUILDS
async def test_the_owner_s_own_words_in_their_own_chat_re_run_nothing_and_are_shown_alike(
    mode: CutMode, *, decides: bool
) -> None:
    """#3798 "nothing changes", ADR-0409 §2's note: the owner's own chat with every block at
    normal: nothing below the cut on any ground, no re-run, nothing kept back, and the same
    shown in every build."""
    chat = await _Chat(mode, decides=decides).holding(
        "m-owners", "camping trip with Ada", **THE_OWNERS
    )

    with capture_logs() as logs:
        episode = await chat.turn()

    record = processing(episode)
    assert _reran(record) == 0
    assert record.rerun is None
    assert len(chat.model.calls) == 1
    assert "Ada" in chat.understood(0)
    assert "Ada" in chat.briefing
    assert episode.level is Sureness.NORMAL
    assert not _events(logs, GROUNDS_RERAN)


# --- the episode, and the sight after the re-run -----------------------------------------------


async def test_the_episode_of_a_work_that_re_ran_on_the_grounds_records_its_re_run_alone() -> None:
    """§4:7, ADR-0394 §4:6: the first pass's version is kept, replaced by the re-run's,
    ``rerun`` beside the first pass's recall; nothing of the grounds is recorded, and the
    episode's say and level are ADR-0404 §2:1's: its second pass's, counted afresh, met with
    the writes before the cut, nothing its first pass's run was shown met in. Here the re-run
    is on the say's ground, a forward's words the first pass was shown."""
    chat = await _Chat(CutMode.DECIDE, decides=True).holding(
        "m-forwarded",
        "camping trip, forwarded: bring the tent",
        placement=OWNERS_SCORE,
        say=Say.owner_with_a_stranger(),
        level=Sureness.NORMAL,
    )

    written = await chat.turn()

    record = processing(written)
    assert record.rerun is not None
    assert record.rerun.replaced == 1
    first, second = record.understanding
    assert (first.version, second.version) == (1, 2)
    assert (written.say, written.level) == (Say.owner(), Sureness.NORMAL)
    assert "level" not in record.rerun.model_dump()
    assert "grounds" not in record.model_dump()


#: A stranger's record seen by no one: below the cut on the say's ground, and narrower than
#: anything the owner's own chat gives once it is shed.
SEEN_BY_NO_ONE: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.no_one()))


async def test_a_re_run_episode_s_mark_is_the_pushed_tree_s_its_first_pass_shown_narrower() -> None:
    """The coordinator's rulings on PR #4021 (issuecomment-7495122718), point 2: the episode's
    score takes in no stamp of the version its re-run replaced, and the first pass's privacy
    stays in its score as built (ADR-0404 §4:2): the writer meets the mark the first pass
    held at the finding into the score it gives the episode beside its parts.

    Where both modes decide and the mark is recorded (ADR-0393 §4:4's end), every run, the
    first pass included, is bounded by the work's starting privacy (ADR-0412 §3:2), save a
    person's work in a place taking in no one but that person, which keeps nothing back
    before the cut: so only there is a first pass shown narrower than its second pass gives,
    and only no one or an entity alone. Here the owner's chat at the owner's level: the first
    pass is shown a stranger's record seen by no one, which the re-run sheds on the say's
    ground, so the first version's shown is no one and the second's the owner alone. The
    episode's derived mark is what the tree before the format step gave (head 14a5cad43,
    probed): the owner alone, a person's reach of no one coming back that person alone
    (ADR-0417 §9's list), and its score exactly that tree's."""
    chat = await _Chat(CutMode.DECIDE, decides=True).holding(
        "m-secret", "camping trip secret spot", score=SEEN_BY_NO_ONE
    )
    await chat.holding("m-owners", "camping trip with Ada", **THE_OWNERS)
    # ADR-0393 §4:4's end, as the engine reads it from both modes deciding (ADR-0394 §3:4):
    # set by hand, as the check's mode is above, the send check's being the authorizer's.
    chat.harness.engine._records_mark = True

    written = await chat.turn()

    record = processing(written)
    assert _reran(record) == 1
    assert _found(record) == ["m-secret", "m-owners"]
    assert _found(record, rerun=True) == ["m-owners"]
    assert "secret" in chat.understood(0)
    assert "secret" not in chat.understood(1)
    first, second = record.understanding
    assert (first.shown, second.shown) == (PeopleSet.no_one(), OWNER)
    assert written.placement.reach == OWNER
    assert (written.say, written.level, written.home) == (
        Say.owner(),
        Sureness.NORMAL,
        RecordHome.owners(),
    )
    assert written.score == Score.of(
        HUB_STAMP,
        Stamp(
            speaker=OWNER_PERSON_ID,
            viewers=Viewers.named((OWNER_PERSON_ID,)),
            sureness=Sureness.NORMAL,
        ),
    )


# --- OUT-10: a request continuing the search's story ------------------------------------------


@BUILDS
async def test_a_request_continuing_the_search_s_story_keeps_weak_and_re_runs_nothing(
    mode: CutMode, *, decides: bool
) -> None:
    """OUT-10, ADR-0409 §4's second row: the request links the search's episode, the
    owner's at weak, so the cut's level is weak (§2:2): nothing is below it on the strength
    limb, nothing is shed, no re-run, and the work and its episode keep weak; alike in every
    build (ADR-0404 §5)."""
    chat = await _Chat(mode, decides=decides, reply=CONTINUES_THE_SEARCH).searched()

    with capture_logs() as logs:
        written = await chat.turn()
    record = processing(written)

    (version,) = record.understanding
    assert [one.id for one in version.story_links] == [SEARCHED]
    assert _reran(record) == 0
    assert record.rerun is None
    assert "Riverside" in chat.understood(0)
    assert "Riverside" in chat.briefing
    assert await chat.replied() == [(Say.owner(), Sureness.WEAK)]
    assert (written.say, written.level) == (Say.owner(), Sureness.WEAK)
    assert not _events(logs, GROUNDS_RERAN)
