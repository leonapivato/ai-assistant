"""Recall's keep and the digests' records, where the mode decides (ADR-0394 §2:3, §2:4, §4:5).

Recall's runs search as they would and keep only what a bounded run does not keep back. A
digest's model is handed only the records its run keeps, decided as the call's records are
chosen, before any part is cut: recall's records by the cut, a fetch's result by a work
with no sender's floor alone (§2:4). A
record kept back takes no local label and is no block of the digest's; where all are, no
call is made and nothing is recorded. With no keeping, nothing changes.

A memory is a kind a bound store returns, so the floor keeping's people limb and fetch
floor no longer keep one back (ADR-0449 §5:2, ADR-0457 §2:1): the cases below keep a memory
back on the voices' limb (:data:`VOICES`), which still keeps every kind.
"""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from structlog.testing import capture_logs
from test_digesting import _DEADLINE, _QUESTION, _held, _Provider, _reply, _stage
from understanding_support import OWNERS_SIGHT, bound_stores

from ai_assistant.core.errors import MemoryStoreError
from ai_assistant.core.types import PeopleSet, RecallOutcome, Say, Sureness
from ai_assistant.orchestration.cut import RUN_DECIDED, Block, BlockKind, Keeping
from ai_assistant.orchestration.digesting import ActivationLabels
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply
from ai_assistant.orchestration.recall import RecallStage
from ai_assistant.orchestration.said import Said
from ai_assistant.testing import OWNERS_SCORE, FakeMemoryStore
from ai_assistant.testing.memories import memory

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.types import Memory, MemorySearchResult, Message

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
#: A work with a sender, after its cut is taken at anyone.
CUT: Final = Keeping(bound=ANYONE, against="cut")
#: A work with no sender whose floor is anyone, after its cut is taken.
NO_SENDER: Final = Keeping(bound=ANYONE, against="cut", fetch_floor=ANYONE)
#: A work with a sender whose voices' ground decides, after its cut is taken at anyone with
#: the owner at normal: a record the owner says at weak is below it (ADR-0409 §2:1, §2:5).
VOICES: Final = Keeping(
    bound=ANYONE, against="cut", said=Said(say=Say.owner(), level=Sureness.NORMAL)
)


def _records() -> tuple[Memory, ...]:
    return (
        memory("m-1", "The lower loop closes for Ada's party.", placement=OWNERS_SCORE),
        memory("m-2", "The lower loop closes on the 15th."),
    )


def _voiced() -> tuple[Memory, ...]:
    """:func:`_records`, both anyone's, the first said by the owner at weak."""
    return (
        memory("m-1", "The lower loop closes for Ada's party.", level=Sureness.WEAK),
        memory("m-2", "The lower loop closes on the 15th."),
    )


def _shown(messages: Sequence[Message]) -> list[dict[str, Any]]:
    """The records one call put in front of its model, as its document carries them."""
    records: list[dict[str, Any]] = json.loads(messages[-1].content)["records"]
    return records


def _of(blocks: tuple[Block, ...]) -> list[tuple[BlockKind, PeopleSet, bool]]:
    return [(one.kind, one.people, one.fetched) for one in blocks]


# --- recall --------------------------------------------------------------------------------


async def _recall(*records: Memory, keeping: Keeping | None, limit: int = 3) -> list[str]:
    store = FakeMemoryStore()
    for one in records:
        await store.add(one)
    stage = RecallStage(
        stores=bound_stores(store), threshold=0.5, limit=limit, budget=timedelta(seconds=2)
    )
    recalled = await stage.recall(
        "lower loop closes",
        sight=OWNERS_SIGHT,
        audience=BOUNDED,
        deadline=asyncio.get_running_loop().time() + 30,
        keeping=keeping,
    )
    return [item.id for item in recalled.result.items]


async def test_recall_keeps_no_find_a_bounded_run_keeps_back() -> None:
    """§4:5: the search runs as it would, and the owner's weak find is passed over."""
    with capture_logs() as logs:
        kept = await _recall(*_voiced(), keeping=VOICES)
    assert kept == ["m-2"]
    (event,) = [one for one in logs if one["event"] == RUN_DECIDED]
    assert (event["stage"], event["blocks"]) == ("recall", 1)
    assert ("memory", 1) in event["kept_back"]


class _OneBand(FakeMemoryStore):
    """A store whose first search answers and whose every later one fails.

    Its searches are held in a list its bound copies share.
    """

    def __init__(self) -> None:
        super().__init__()
        self.searches: list[str] = []

    async def search(self, query: str, **kwargs: Any) -> MemorySearchResult:
        self.searches.append(query)
        if len(self.searches) > 1:
            msg = "the store could not be read"
            raise MemoryStoreError(msg)
        return await super().search(query, **kwargs)


async def test_a_find_kept_back_takes_its_slot_so_recall_searches_no_further() -> None:
    """§4:5: the searches stop where they would have: the band that filled the limit with a
    kept-back find is the last searched, and nothing is searched for in its place."""
    store = _OneBand()
    for one in _voiced():
        await store.add(one)
    stage = RecallStage(
        stores=bound_stores(store), threshold=0.5, limit=2, budget=timedelta(seconds=2)
    )

    recalled = await stage.recall(
        "lower loop closes",
        sight=OWNERS_SIGHT,
        audience=BOUNDED,
        deadline=asyncio.get_running_loop().time() + 30,
        keeping=VOICES,
    )

    assert len(store.searches) == 1
    assert recalled.result.outcome is RecallOutcome.FOUND
    assert [item.id for item in recalled.result.items] == ["m-2"]


async def test_recall_with_no_keeping_keeps_what_it_finds() -> None:
    with capture_logs() as logs:
        kept = await _recall(*_records(), keeping=None)
    assert sorted(kept) == ["m-1", "m-2"]
    assert [one for one in logs if one["event"] == RUN_DECIDED] == []


async def test_recall_whose_every_find_is_kept_back_found_nothing() -> None:
    store = FakeMemoryStore()
    await store.add(_voiced()[0])
    stage = RecallStage(
        stores=bound_stores(store), threshold=0.5, limit=3, budget=timedelta(seconds=2)
    )
    recalled = await stage.recall(
        "lower loop closes",
        sight=OWNERS_SIGHT,
        audience=BOUNDED,
        deadline=asyncio.get_running_loop().time() + 30,
        keeping=VOICES,
    )
    assert recalled.result.outcome is RecallOutcome.NOTHING_FOUND


# --- the digests ---------------------------------------------------------------------------


async def _digest_records(
    keeping: Keeping | None, *, result_id: str | None, voiced: bool = False
) -> tuple[Any, _Provider]:
    provider = _Provider(lambda _: _reply(("Closes on the 15th.", "D1")))
    stage, _ = _stage(provider)
    records = _voiced() if voiced else _records()

    async def fetch() -> tuple[Memory, ...]:
        return records

    digested = await stage.digest_records(
        fetch,
        result_id=result_id,
        question=_QUESTION,
        labels=ActivationLabels(),
        deadline=_DEADLINE,
        keeping=keeping,
    )
    return digested, provider


async def test_recall_s_digest_is_handed_only_records_not_below_the_cut() -> None:
    """§2:3: decided as the call's records are chosen, so the one kept is ``D1`` and the
    evidence it gives names that record's own label."""
    with capture_logs() as logs:
        digested, provider = await _digest_records(VOICES, result_id=None, voiced=True)

    assert digested is not None
    ((messages, _),) = provider.calls
    assert [(one["label"], one["text"]) for one in _shown(messages)] == [
        ("D1", "The lower loop closes on the 15th.")
    ]
    assert _of(digested.blocks) == [(BlockKind.MEMORY, ANYONE, False)]
    assert [(one.label, one.id) for one in digested.labels] == [("M1", "m-2")]
    (event,) = [one for one in logs if one["event"] == RUN_DECIDED]
    assert (event["stage"], event["against"], event["blocks"]) == ("digesting", "cut", 1)
    assert ("memory", 1) in event["kept_back"]


async def test_the_deciding_event_counts_what_the_calls_handed_none_where_none_was_made() -> None:
    """ADR-0394 §3:1: a record is shown as the call is made; a digest whose deadline had
    passed before its call was shown nothing, and its event says so."""
    from datetime import datetime  # noqa: PLC0415 — one case's instant

    provider = _Provider(lambda _: _reply())
    stage, _ = _stage(provider)
    past = datetime(2000, 1, 1, tzinfo=_DEADLINE.tzinfo)

    with capture_logs() as logs:
        digested = await stage.digest_result(
            _held(),
            question=_QUESTION,
            labels=ActivationLabels(),
            deadline=past,
            capability="search_web",
            keeping=CUT,
        )

    assert digested is not None
    assert provider.calls == []
    (event,) = [one for one in logs if one["event"] == RUN_DECIDED]
    assert event["blocks"] == 0


async def test_a_result_s_records_are_a_fetch_the_cut_never_keeps_back() -> None:
    """§2:4: a work with a sender reads every record its fetch returned."""
    digested, provider = await _digest_records(CUT, result_id="result:7")
    assert digested is not None
    ((messages, _),) = provider.calls
    assert len(_shown(messages)) == 2
    assert _of(digested.blocks) == [
        (BlockKind.MEMORY, OWNER, True),
        (BlockKind.MEMORY, ANYONE, True),
    ]


async def test_a_work_with_no_sender_reads_a_fetch_s_memory_below_its_floor() -> None:
    """ADR-0449 §5:2, ADR-0457 §2:1: the fetch floor is removed over a memory, a kind a bound
    store returns, so such a work reads the owner's fetched memory too. On ``main`` the floor
    keeping's fetch floor kept it back."""
    digested, provider = await _digest_records(NO_SENDER, result_id="result:7")
    assert digested is not None
    ((messages, _),) = provider.calls
    assert [one["text"] for one in _shown(messages)] == [
        "The lower loop closes for Ada's party.",
        "The lower loop closes on the 15th.",
    ]
    assert _of(digested.blocks) == [
        (BlockKind.MEMORY, OWNER, True),
        (BlockKind.MEMORY, ANYONE, True),
    ]


async def test_a_digest_whose_every_record_is_kept_back_makes_no_call_and_records_nothing() -> None:
    """As where no record came back to read: no call, no digest, nothing told of them."""
    provider = _Provider(lambda _: _reply())
    stage, recorder = _stage(provider)

    async def fetch() -> tuple[Memory, ...]:
        return (_voiced()[0],)

    digested = await stage.digest_records(
        fetch,
        result_id=None,
        question=_QUESTION,
        labels=ActivationLabels(),
        deadline=_DEADLINE,
        keeping=VOICES,
    )

    assert digested is None
    assert provider.calls == []
    assert recorder.recorded == []


@pytest.mark.parametrize(
    ("capability", "keeping", "read"),
    [
        # A result no ruling places is no one's (reading 5): a no-sender floor keeps it back.
        ("", NO_SENDER, False),
        # The cut never keeps a fetch back (§2:4).
        ("", CUT, True),
        # A provider's public content is anyone's.
        ("search_web", NO_SENDER, True),
        ("", None, True),
    ],
)
async def test_a_result_held_as_it_arrived_is_read_unless_a_no_sender_floor_keeps_it_back(
    capability: str, keeping: Keeping | None, read: bool
) -> None:
    provider = _Provider(lambda _: _reply())
    stage, recorder = _stage(provider)

    digested = await stage.digest_result(
        _held(),
        question=_QUESTION,
        labels=ActivationLabels(),
        deadline=_DEADLINE,
        capability=capability,
        keeping=keeping,
    )

    assert (digested is not None) is read
    assert bool(provider.calls) is read
    assert bool(recorder.recorded) is read


async def test_with_no_keeping_a_digest_is_handed_every_record_as_today() -> None:
    digested, provider = await _digest_records(None, result_id=None)
    assert digested is not None
    ((messages, _),) = provider.calls
    assert [one["label"] for one in _shown(messages)] == ["D1", "D2"]


@pytest.mark.parametrize(("keeping", "kept"), [(None, ["m-1"]), (CUT, ["m-1"]), (VOICES, [])])
async def test_a_find_kept_back_keeps_its_place_under_the_second_run_s_cap(
    keeping: Keeping | None, kept: list[str]
) -> None:
    """ADR-0308 §2:4's cap is taken over the finds as they would be kept, a kept-back one
    among them, so the next find does not take its place.

    The cut keeps the owner's memory, a kind a bound store returns (ADR-0449 §5:2, ADR-0457
    §2:1); on ``main`` the floor keeping's people limb kept it back. The voices' limb keeps
    it back for its weak say."""
    store = FakeMemoryStore()
    await store.add(memory("m-1", "lower loop closes", placement=OWNERS_SCORE, level=Sureness.WEAK))
    await store.add(memory("m-2", "the lower loop"))
    stage = RecallStage(
        stores=bound_stores(store), threshold=0.5, limit=2, budget=timedelta(seconds=2)
    )

    recalled = await stage.recall_again(
        "lower loop closes",
        (),
        sight=OWNERS_SIGHT,
        audience=BOUNDED,
        deadline=asyncio.get_running_loop().time() + 30,
        passed_over=frozenset(),
        cap=1,
        keeping=keeping,
    )

    assert [item.id for item in recalled.result.items] == kept
