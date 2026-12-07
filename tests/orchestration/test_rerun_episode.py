"""The episode of a work that re-ran, on its state and through its writer (ADR-0404 §2, §4:2).

A **re-run episode**, whose record holds the work's re-run and a version recorded after it,
carries at each write the say and level its second pass counts afresh, met with what the
writes before the cut carried (§2:1); from the finding until its record holds both, no write
of it is made but the freezing write, which carries every stage end since, so no first pass's
version is ever stored (§2:3); an episode whose pass ended before its record held both carries
its first pass's (§2:2); the write that ends the window meets the first pass's mark in, as the
withheld writes would have (§4:2); and no stored level rises (ADR-0395 §3:5). A restart in the
window closes the record as it stands (ADR-0286 §7).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import pairwise
from typing import TYPE_CHECKING, Final

import pytest
from test_said import _joined

from ai_assistant.core.types import (
    ActivationRecall,
    ActivationUnderstanding,
    ChannelInput,
    ControllerRule,
    ControllerStage,
    EpisodicMemory,
    MemoryWrite,
    NewConversation,
    PeopleSet,
    ProcessingReason,
    ProcessingStatus,
    RecallCue,
    RecallOutcome,
    Say,
    StageEntry,
    StageOutcome,
    Sureness,
    TextChannelPayload,
    UnderstandingProducer,
    WholeTextReply,
    level_field_of,
    reach_score,
)
from ai_assistant.orchestration.activation_state import ActivationState, admit_channel
from ai_assistant.orchestration.activation_writer import ActivationWriter, OpenEpisodes
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.cut import (
    Block,
    BlockKind,
    RerunGround,
    TakenCut,
    handed_understanding,
)
from ai_assistant.orchestration.said import Said
from ai_assistant.testing import OWNERS_SAY, FakeConversationStore, FakeMemoryStore
from ai_assistant.testing.parties import OWNER_SENDER

if TYPE_CHECKING:
    from collections.abc import Awaitable, Sequence

    from ai_assistant.core.types import EpisodeProcessingRecord

pytestmark = pytest.mark.anyio

AT: Final = datetime(2026, 12, 1, 9, tzinfo=UTC)
WORK_ID: Final = "5d0c6f1e-8a3b-4c2d-9e1f-0a2b3c4d5e6f"
ADDRESS: Final = f"activation:{WORK_ID}"
OWNER: Final = PeopleSet.owner()
ANYONE: Final = PeopleSet.anyone()
NO_ONE: Final = PeopleSet.no_one()
BOTH: Final = Say.owner_with_a_stranger()
#: The search's episode, the owner's at weak: below a cut at normal on the strength limb
#: (ADR-0409 §2:1).
WEAK_EPISODE: Final = Block(
    kind=BlockKind.EPISODE, people=OWNER, said=Said(say=OWNERS_SAY, level=Sureness.WEAK)
)
#: An episode holding a stranger, at weak: below a cut of the owner's say on the say's
#: ground, and lowering the work's level as it is shown.
STRANGER_AT_WEAK: Final = Block(
    kind=BlockKind.EPISODE, people=OWNER, said=Said(say=BOTH, level=Sureness.WEAK)
)
#: A forward's words at normal: below a cut of the owner's say on the say's ground.
FORWARDED: Final = Block(
    kind=BlockKind.MEMORY, people=OWNER, said=Said(say=BOTH, level=Sureness.NORMAL)
)
#: An episode holding a stranger, at normal: below the cut's say whatever the cut's level.
BOTH_EPISODE: Final = Block(
    kind=BlockKind.EPISODE, people=OWNER, said=Said(say=BOTH, level=Sureness.NORMAL)
)
#: A record scored for no one: below a cut of anyone on the audience's ground.
NO_ONES_MEMORY: Final = Block(kind=BlockKind.MEMORY, people=NO_ONE)
#: What the second pass is shown: the owner's own, at normal.
OWNERS_MESSAGE: Final = Block(
    kind=BlockKind.MESSAGE, people=OWNER, said=Said(say=OWNERS_SAY, level=Sureness.NORMAL)
)
FOUND_NOTHING: Final = ActivationRecall(
    outcome=RecallOutcome.NOTHING_FOUND, cues=(RecallCue.ACTIVATION_INPUT,)
)


async def _drain(work: Awaitable[None]) -> None:
    await work


class _Writes(FakeMemoryStore):
    """A memory store keeping every episode it was written, in order."""

    def __init__(self) -> None:
        super().__init__(now=lambda: AT)
        self.written: list[EpisodicMemory] = []

    async def write_atomic(self, writes: Sequence[MemoryWrite]) -> Sequence[str]:
        done = await super().write_atomic(writes)
        self.written.extend(one.record for one in writes if isinstance(one.record, EpisodicMemory))
        return done


class _Work:
    """One work, its writer and its store, driven stage by stage as the engine drives it."""

    def __init__(self, *, label: PeopleSet = OWNER, records_mark: bool = False) -> None:
        self.store = _Writes()
        self.conversations = FakeConversationStore(now=lambda: AT)
        self.writer = ActivationWriter(
            conversations=self.conversations,
            stores=BoundStores(memory=self.store, conversations=self.conversations),
            retention=timedelta(days=30),
            now=lambda: AT,
        )
        self.state: ActivationState = admit_channel(
            ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="kayaks?")),
            WholeTextReply(),
            clock=lambda: AT,
            id_factory=lambda: WORK_ID,
            senders=(OWNER_SENDER,),
            labels=(label,),
            records_mark=records_mark,
        )

    async def admitted(self) -> None:
        await self.writer.admit(self.state, payload_limit=1 << 16)

    async def ended(self, stage: ControllerStage, due: ControllerRule) -> None:
        """A stage's end, appended to the open episode (ADR-0286 §3)."""
        self.state.stages.append(
            StageEntry(stage=stage, due=due, started_at=AT, ended_at=AT, outcome=StageOutcome.DONE)
        )
        await self.writer.append(self.state, payload_limit=1 << 16, drain=_drain)

    async def first_pass(self, *shown: Block, cut: PeopleSet = OWNER, asked: bool = False) -> None:
        """Recall's first run, then understanding's, which the cut finds owes a re-run: on
        the voices' ground, or, ``asked``, on understanding's ask (ADR-0412 §4:3)."""
        await self.admitted()
        await self.ended(ControllerStage.RECALL, ControllerRule.NOT_RECALLED)
        if asked:
            self.state.asked_narrower()
        handed_understanding(self.state, 1, shown)
        self.state.understood(_version(1, "the first pass's meaning"), limit=8)
        self.state.take_cut(
            TakenCut(people=cut, links=0, unread=0, first_pass=shown, grounds_decide=True)
        )
        # As the engine finds it, where the mode decides (``Engine._recorded_and_cut``).
        self.state.rerun_pending = self.state.rerun_owed
        assert self.state.rerun_pending
        self.state.rerun_found()
        await self.ended(ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD)

    async def second_recall(self) -> None:
        self.state.rerun_begins()
        self.state.rerun_recalled(FOUND_NOTHING)
        await self.ended(ControllerStage.RECALL, ControllerRule.RERUN_DUE)

    async def second_understanding(self, *shown: Block) -> None:
        handed_understanding(self.state, 2, shown)
        self.state.understood(_version(2, "the second pass's meaning"), limit=8)
        await self.ended(ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD)

    async def frozen(self) -> EpisodicMemory:
        self.state.response = "Kayaks are for hire."
        self.state.stages.end(ControllerRule.NOTHING_DUE, AT)
        processing = self.state.processing(AT, None)
        await self.writer.write(
            self.state,
            processing,
            payload_limit=1 << 16,
            checked_output=lambda: self.state.processing(AT, None),
            drain=_drain,
        )
        stored = await self.store.get(ADDRESS)
        assert isinstance(stored, EpisodicMemory)
        return stored


def _version(version: int, meaning: str) -> ActivationUnderstanding:
    return ActivationUnderstanding(
        version=version,
        recorded_at=AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning=meaning,
        score=reach_score(None),
    )


def _record(episode: EpisodicMemory) -> EpisodeProcessingRecord:
    assert episode.processing_record is not None
    return episode.processing_record


def _meanings(episode: EpisodicMemory) -> list[str]:
    return [one.meaning for one in _record(episode).understanding]


def _never_rises(episodes: Sequence[EpisodicMemory]) -> None:
    """ADR-0395 §3:5: each write's level is its predecessor's or lower."""
    for before, after in pairwise(episodes):
        assert level_field_of((before.level, after.level)) == after.level


# --- ADR-0409 §2: a weaker voice is shed --------------------------------------------------------


async def test_a_first_pass_shown_a_weaker_episode_alone_owes_a_re_run_on_its_strength() -> None:
    """ADR-0409 §2:1: the search's episode, the owner's at weak, is below a cut of the owner
    at normal on the strength limb: the cut finds the re-run owed on ``level``, and the
    work's episode is withheld until its record holds the re-run (ADR-0404 §2:3)."""
    work = _Work()
    await work.admitted()
    handed_understanding(work.state, 1, (WEAK_EPISODE,))
    work.state.understood(_version(1, "the first pass's meaning"), limit=8)
    work.state.take_cut(
        TakenCut(people=OWNER, links=0, unread=0, first_pass=(WEAK_EPISODE,), grounds_decide=True)
    )
    work.state.rerun_found()

    assert work.state.rerun_grounds == (RerunGround.LEVEL,)
    assert work.state.rerun_owed
    assert work.state.episode_withheld


# --- §2:3: the window -----------------------------------------------------------------------


async def test_no_open_write_is_made_from_the_finding_until_the_record_holds_both() -> None:
    """§2:3: the understanding stage's end and the second recall's are withheld; the write
    whose record holds the re-run and a version after it carries every stage end since,
    so no write ever stored the first pass's version without the second's."""
    work = _Work()
    withheld: list[bool] = []
    await work.first_pass(STRANGER_AT_WEAK)
    withheld.append(work.state.episode_withheld)
    await work.second_recall()
    withheld.append(work.state.episode_withheld)
    assert len(work.store.written) == 2, "the admission and recall's first run alone"

    await work.second_understanding(OWNERS_MESSAGE)

    withheld.append(work.state.episode_withheld)
    assert withheld == [True, True, False]
    admitted, recalled, ending = work.store.written
    assert _record(admitted).stages == ()
    assert [one.stage for one in _record(recalled).stages] == [ControllerStage.RECALL]
    assert [one.stage for one in _record(ending).stages] == [
        ControllerStage.RECALL,
        ControllerStage.UNDERSTANDING,
        ControllerStage.RECALL,
        ControllerStage.UNDERSTANDING,
    ]
    for one in work.store.written:
        assert not _record(one).understanding or _record(one).rerun is not None
    assert _meanings(ending) == ["the first pass's meaning", "the second pass's meaning"]


# --- §2:1: a re-run episode carries its second pass's ----------------------------------------


@pytest.mark.parametrize(
    ("shown", "first"),
    [
        pytest.param(WEAK_EPISODE, (OWNERS_SAY, Sureness.WEAK), id="the-owner-at-weak"),
        pytest.param(STRANGER_AT_WEAK, (BOTH, Sureness.WEAK), id="a-stranger-at-weak"),
        pytest.param(FORWARDED, (BOTH, Sureness.NORMAL), id="a-stranger-at-normal"),
    ],
)
async def test_a_re_run_episode_carries_its_second_pass_s_say_and_level(
    shown: Block, first: tuple[Say, Sureness]
) -> None:
    """§2:1: every write of it takes the second pass's, counted afresh, met with the writes
    before the cut, which held the work's own input alone; its first pass's is met into
    none. The work's own state still counted the first pass's at the finding."""
    work = _Work()
    await work.first_pass(shown)
    assert work.state.said_now() == first, "the first pass counted it"
    await work.second_recall()
    await work.second_understanding(OWNERS_MESSAGE)

    frozen = await work.frozen()

    assert [(one.say, one.level) for one in work.store.written] == [
        (OWNERS_SAY, Sureness.NORMAL)
    ] * 4
    assert (frozen.say, frozen.level) == (OWNERS_SAY, Sureness.NORMAL)
    assert _record(frozen).rerun is not None


async def test_a_re_run_episode_s_later_writes_still_never_rise() -> None:
    """ADR-0395 §5:6 stands for what follows: a round shown a weak block lowers every write
    after it, and a write after that does not rise."""
    work = _Work()
    await work.first_pass(STRANGER_AT_WEAK)
    await work.second_recall()
    await work.second_understanding(OWNERS_MESSAGE)
    handed_understanding(work.state, 3, (WEAK_EPISODE,))

    frozen = await work.frozen()

    assert frozen.level is Sureness.WEAK
    _never_rises(work.store.written)


# --- §2:2: a pass that ended before its record held both --------------------------------------


@pytest.mark.parametrize("recalled", [False, True], ids=["before-the-second-recall", "after-it"])
async def test_an_episode_whose_pass_ended_in_the_window_carries_its_first_pass_s(
    *, recalled: bool
) -> None:
    """§2:2: frozen before its second pass recorded a version, it carries its first pass's
    say and weak, though the state counts afresh once the re-run begins; the freeze is the
    one write made since the finding, and carries every stage end since."""
    work = _Work()
    await work.first_pass(STRANGER_AT_WEAK)
    if recalled:
        await work.second_recall()
        assert work.state.said_now() == (OWNERS_SAY, Sureness.NORMAL), "counted afresh"

    frozen = await work.frozen()

    assert (frozen.say, frozen.level) == (BOTH, Sureness.WEAK)
    assert len(work.store.written) == 3
    assert _meanings(frozen) == ["the first pass's meaning"]
    assert len(_record(frozen).stages) == (4 if recalled else 3)
    _never_rises(work.store.written)


# --- ADR-0395 §3:5: no stored level rises ------------------------------------------------------


async def test_no_write_before_the_cut_carries_more_than_the_afresh_count_holds() -> None:
    """Point 3's proof, on the state: the writes before the cut hold the work's start and
    its joins, which the afresh count holds too and only meets further, so the write
    ending the window stores no level above theirs; with a join before the cut at weak, the
    re-run episode carries weak, and not the stranger its first pass was shown."""
    work = _Work()
    await work.admitted()
    work.state.take_inputs((_joined(OWNERS_SAY, Sureness.WEAK),), merged=())
    await work.ended(ControllerStage.RECALL, ControllerRule.NOT_RECALLED)
    stored_before = work.store.written[-1]
    assert stored_before.level is Sureness.WEAK
    handed_understanding(work.state, 1, (BOTH_EPISODE,))
    work.state.understood(_version(1, "the first pass's meaning"), limit=8)
    work.state.take_cut(
        TakenCut(people=OWNER, links=0, unread=0, first_pass=(BOTH_EPISODE,), grounds_decide=True)
    )
    work.state.rerun_pending = work.state.rerun_owed
    assert work.state.rerun_pending
    work.state.rerun_found()
    await work.ended(ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD)
    await work.second_recall()
    await work.second_understanding(OWNERS_MESSAGE)

    frozen = await work.frozen()

    assert (frozen.say, frozen.level) == (OWNERS_SAY, Sureness.WEAK)
    _never_rises(work.store.written)


# --- §4:2: the audience's score ---------------------------------------------------------------


async def test_the_write_ending_the_window_meets_the_first_pass_s_mark_in() -> None:
    """§4:2, ADR-0394 §4:7: once the mark is recorded, the first pass's mark, no one's here,
    is met into the write that ends the window and so into every later one, as the
    withheld writes would have; the second pass's own mark is anyone's."""
    work = _Work(label=ANYONE, records_mark=True)
    await work.first_pass(NO_ONES_MEMORY, cut=ANYONE, asked=True)
    assert work.state.first_pass_mark == NO_ONE
    await work.second_recall()
    await work.second_understanding(Block(kind=BlockKind.MESSAGE, people=ANYONE))
    assert work.state.mark == ANYONE

    frozen = await work.frozen()

    admitted, recalled, ending, _ = work.store.written
    assert admitted.placement.reach == recalled.placement.reach == OWNER
    # ADR-0417 §9's note: the owner's reach of no one comes back the owner alone.
    assert ending.placement.reach == frozen.placement.reach == OWNER


async def test_no_mark_is_met_in_while_the_mark_is_not_recorded() -> None:
    """ADR-0393 §4:4: while it holds, every write is scored for the home's people, as built."""
    work = _Work(label=ANYONE)
    await work.first_pass(NO_ONES_MEMORY, cut=ANYONE, asked=True)
    await work.second_recall()
    await work.second_understanding(Block(kind=BlockKind.MESSAGE, people=ANYONE))

    frozen = await work.frozen()

    assert {one.placement.reach for one in work.store.written} == {OWNER}
    assert frozen.placement.reach == OWNER


# --- ADR-0286 §7: a restart in the window -----------------------------------------------------


async def test_a_restart_in_the_window_closes_the_record_as_it_stands() -> None:
    """§2's note: a crash in the window leaves the record written before the cut, with no
    version, which the next process closes as it stands: at its own say and level, which
    rise above nothing stored."""
    work = _Work()
    await work.first_pass(STRANGER_AT_WEAK)
    await work.second_recall()
    stored = await work.store.get(ADDRESS)
    assert isinstance(stored, EpisodicMemory)

    await OpenEpisodes(
        conversations=work.conversations,
        memory=work.store,
        now=lambda: AT,
        holds=lambda _address: False,
    ).close_open(stage_limit=64, payload_limit=1 << 16)

    closed = await work.store.get(ADDRESS)
    assert isinstance(closed, EpisodicMemory)
    record = _record(closed)
    assert (record.status, record.reason) == (
        ProcessingStatus.INTERRUPTED,
        ProcessingReason.HUB_STOPPED,
    )
    assert record.understanding == ()
    assert record.rerun is None
    assert (closed.say, closed.level) == (stored.say, stored.level) == (OWNERS_SAY, Sureness.NORMAL)
    _never_rises(work.store.written)


# --- a work whose re-run is not owed ----------------------------------------------------------


async def test_a_work_whose_re_run_is_not_owed_is_written_at_every_stage_as_built() -> None:
    """§2:2: no finding, nothing kept, nothing withheld: every stage's end is written."""
    work = _Work()
    await work.admitted()
    await work.ended(ControllerStage.RECALL, ControllerRule.NOT_RECALLED)
    handed_understanding(work.state, 1, (OWNERS_MESSAGE,))
    work.state.understood(_version(1, "the meaning"), limit=8)
    work.state.take_cut(
        TakenCut(people=OWNER, links=0, unread=0, first_pass=(OWNERS_MESSAGE,), grounds_decide=True)
    )
    work.state.rerun_found()
    assert not work.state.rerun_owed
    assert work.state.first_pass_mark is None
    assert not work.state.episode_withheld
    assert not work.state.meaning_replaced
    await work.ended(ControllerStage.UNDERSTANDING, ControllerRule.NOT_UNDERSTOOD)

    await work.frozen()

    assert len(work.store.written) == 4
