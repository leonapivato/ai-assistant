"""ADR-0281's recall stage: what it searches, keeps, labels and records (§3 to §6)."""

from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final, Literal

import pytest
from understanding_support import OWNERS_SIGHT, bound_stores

from ai_assistant.core.channel_validation import declared_input
from ai_assistant.core.errors import MemoryStoreError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    UNDERSTANDING_REFERENT_EXCERPT_CHARS,
    UNKNOWN,
    ActivationUnderstanding,
    Attestation,
    BeliefBand,
    ChannelContext,
    ChannelIdentity,
    EpisodeProcessingRecord,
    EpisodicMemory,
    Memory,
    MemoryKind,
    MemorySource,
    MemoryWrite,
    MemoryWriteMode,
    NewConversation,
    PeopleSet,
    Placement,
    PlacementSetter,
    ProcessingReason,
    ProcessingStatus,
    Provenance,
    RecallCue,
    RecallOutcome,
    RecallProvenance,
    RecordedChannelTrigger,
    RecordedSpeechInput,
    RecordedTextInput,
    RecordHome,
    SpokenAudioFormat,
    SpokenReply,
    UnderstandingOmission,
    UnderstandingProducer,
    WholeTextReply,
    band_of,
    reach_score,
    said_score,
)
from ai_assistant.orchestration.disclosure import (
    BoundedAudienceSupply,
    UnboundedAudienceSupply,
)
from ai_assistant.orchestration.recall import RecallStage
from ai_assistant.testing import FakeMemoryStore
from ai_assistant.testing.activation import ended_pass
from ai_assistant.testing.memories import memory_in_band
from ai_assistant.testing.parties import (
    ASSISTANTS_WORDS,
    OWNER_SENDER,
    OWNERS_WORDS,
    UNIDENTIFIED_WORDS,
)
from ai_assistant.testing.scores import OWNERS_SAY, message_score, with_its_parts

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.types import MemoryRecord, MemorySearchResult, SupportHolder
    from ai_assistant.orchestration.disclosure import TurnSupply
    from ai_assistant.orchestration.recall import Recalled

AT: Final = datetime(2026, 9, 28, 12, 0, tzinfo=UTC)
CONVERSATION: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
EVENTS: Final = ChannelIdentity(channel_type="informational_event", instance_id="parks")
BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
UNBOUNDED: Final = UnboundedAudienceSupply(speakable_attested_sources=frozenset())
CUE: Final = "dentist appointment"
BUDGET: Final = timedelta(seconds=2)


def _provenance(source: MemorySource = MemorySource.USER_ASSERTED) -> Provenance:
    attestation = (
        Attestation(reported_by="calendar", reported_at=AT)
        if source is MemorySource.EXTERNAL
        else None
    )
    confidence = 1.0 if source is MemorySource.USER_ASSERTED else 0.9
    return Provenance(
        source=source, confidence=confidence, last_updated=AT, attestation=attestation
    )


def _fact(
    memory_id: str,
    content: str = "The dentist appointment is on Friday.",
    *,
    source: MemorySource = MemorySource.USER_ASSERTED,
    placement: Placement | None = None,
    about: str | None = None,
) -> Memory:
    """A memory in the band ``source`` names (ADR-0328 §12), from the calendar if attested."""
    return memory_in_band(
        memory_id,
        content,
        band_of(source),
        attestation=_provenance(source).attestation,
        placement=Placement() if placement is None else placement,
        subjects=None if about is None else (about,),
    )


def _processing(
    trigger: RecordedChannelTrigger,
    *,
    understanding: tuple[ActivationUnderstanding, ...] = (),
    failed: bool = False,
) -> EpisodeProcessingRecord:
    return EpisodeProcessingRecord(
        activation_id="4f1d7c0e-1a2b-4c3d-8e9f-0a1b2c3d4e5f",
        requesters=(UNKNOWN,),
        started_at=AT,
        ended_at=AT,
        trigger=trigger,
        status=ProcessingStatus.FAILED if failed else ProcessingStatus.COMPLETED,
        reason=ProcessingReason.TRANSCRIPTION_FAILED if failed else ProcessingReason.RETURNED,
        understanding=understanding,
        understanding_omitted=None if understanding else UnderstandingOmission.NOT_REACHED,
        stages=ended_pass(AT),
    )


def _text_trigger(
    text: str,
    channel: ChannelIdentity = CONVERSATION,
    *,
    parties: tuple[SupportHolder, ...] | Literal["admitted"] = "admitted",
) -> RecordedChannelTrigger:
    """A text trigger whose parties are admission's for ``channel`` unless named."""
    event = channel.channel_type == "informational_event"
    return RecordedChannelTrigger(
        target=channel,
        channel=channel,
        payload=RecordedTextInput(text=text),
        context=ChannelContext(),
        reply=None if event else WholeTextReply(),
        parties=declared_input(channel, senders=(OWNER_SENDER,))[0]
        if parties == "admitted"
        else parties,
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )


def _understood(meaning: str) -> ActivationUnderstanding:
    return ActivationUnderstanding(
        version=1,
        recorded_at=AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning=meaning,
        score=reach_score(None),
    )


def _episode(
    episode_id: str,
    content: str = "The dentist appointment was booked.",
    *,
    processing: EpisodeProcessingRecord | None = None,
    placement: Placement | None = None,
) -> EpisodicMemory:
    return with_its_parts(
        EpisodicMemory(
            score=message_score(
                home=RecordHome.owners(),
                placement=Placement() if placement is None else placement,
                say=OWNERS_SAY,
                level=LOWERS_NOTHING,
            ),
            id=episode_id,
            content=content,
            occurred_at=AT,
            provenance=_provenance(MemorySource.OBSERVED),
            processing_record=processing,
        )
    )


@dataclass(frozen=True)
class _Search:
    query: str
    limit: int
    kinds: tuple[MemoryKind, ...] | None
    bands: tuple[BeliefBand, ...] | None


class _Recording(FakeMemoryStore):
    """The canonical fake, recording each search's arguments."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.searches: list[_Search] = []

    async def search(
        self,
        query: str,
        *,
        limit: int = 10,
        kinds: Sequence[MemoryKind] | None = None,
        bands: Sequence[BeliefBand] | None = None,
        **axes: Any,
    ) -> MemorySearchResult:
        self.searches.append(
            _Search(
                query,
                limit,
                None if kinds is None else tuple(kinds),
                None if bands is None else tuple(bands),
            )
        )
        return await super().search(
            query,
            limit=limit,
            kinds=kinds,
            bands=bands,
            **axes,
        )


class _Rescored(FakeMemoryStore):
    """A store returning its matches with one fixed score, or none."""

    def __init__(self, score: float | None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._score = score

    async def search(self, query: str, **kwargs: Any) -> MemorySearchResult:
        found = await super().search(query, **kwargs)
        rescored = tuple(r.model_copy(update={"relevance": self._score}) for r in found.records)
        return found.model_copy(update={"records": rescored})


class _Rebanding(FakeMemoryStore):
    """A store where one record is rewritten into another band after the first search."""

    def __init__(self, rewrite: MemoryRecord, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._rewrite: MemoryRecord | None = rewrite

    async def search(self, query: str, **kwargs: Any) -> MemorySearchResult:
        found = await super().search(query, **kwargs)
        if self._rewrite is not None:
            await self.write_atomic(
                [MemoryWrite(record=self._rewrite, mode=MemoryWriteMode.UPSERT)]
            )
            self._rewrite = None
        return found


class _Slow(FakeMemoryStore):
    """A store whose search outlasts any budget a case sets."""

    async def search(self, query: str, **kwargs: Any) -> MemorySearchResult:
        await asyncio.sleep(10)
        return await super().search(query, **kwargs)


class _OwnTimeout(FakeMemoryStore):
    """A store raising a ``TimeoutError`` of its own, not recall's budget."""

    async def search(self, query: str, **kwargs: Any) -> MemorySearchResult:
        msg = "the store's own timeout"
        raise TimeoutError(msg)


async def _seed[S: FakeMemoryStore](memory: S, *records: MemoryRecord) -> S:
    await memory.write_atomic(
        [MemoryWrite(record=record, mode=MemoryWriteMode.INSERT_IF_ABSENT) for record in records]
    )
    return memory


async def _store(*records: MemoryRecord) -> _Recording:
    return await _seed(_Recording(now=lambda: AT), *records)


def _stage(
    memory: FakeMemoryStore,
    *,
    threshold: float = 0.5,
    limit: int = 3,
    budget: timedelta = BUDGET,
) -> RecallStage:
    return RecallStage(stores=bound_stores(memory), threshold=threshold, limit=limit, budget=budget)


async def _recall(
    stage: RecallStage,
    text: str = CUE,
    *,
    audience: TurnSupply = BOUNDED,
    deadline: float = math.inf,
) -> Recalled:
    return await stage.recall(text, sight=OWNERS_SIGHT, audience=audience, deadline=deadline)


def _ids(recalled: Recalled) -> list[str]:
    assert len(recalled.scores) == len(recalled.result.items)
    return [item.id for item in recalled.result.items]


# --- §3: what it searches ------------------------------------------------------------


async def test_it_searches_each_band_in_precedence_order_with_the_input_alone() -> None:
    memory = await _store()
    await _recall(_stage(memory), "the dentist, as before")
    both = (MemoryKind.EPISODIC, MemoryKind.MEMORY)
    assert memory.searches == [
        _Search("the dentist, as before", 3, both, (band,))
        for band in (BeliefBand.ASSERTED, BeliefBand.ATTESTED, BeliefBand.DERIVED)
    ]


async def test_an_assertion_is_kept_ahead_of_higher_scoring_inferences() -> None:
    inferred = [
        _fact(f"inferred-{n}", "dentist appointment", source=MemorySource.INFERRED)
        for n in range(3)
    ]
    asserted = _fact("asserted", "the dentist is Dr Rao")
    recalled = await _recall(_stage(await _store(*inferred, asserted)))
    assert _ids(recalled) == ["asserted", "inferred-0", "inferred-1"]


async def test_a_record_below_the_threshold_is_not_kept() -> None:
    half = _fact("half", "the dentist is Dr Rao")
    whole = _fact("whole", "dentist appointment on Friday")
    recalled = await _recall(_stage(await _store(half, whole), threshold=0.75))
    assert _ids(recalled) == ["whole"]


async def test_it_keeps_at_most_the_limit_and_stops_searching_once_filled() -> None:
    memory = await _store(*(_fact(f"m{n}") for n in range(5)))
    recalled = await _recall(_stage(memory, limit=2))
    assert len(recalled.result.items) == 2
    assert [search.bands for search in memory.searches] == [(BeliefBand.ASSERTED,)]


# --- ADR-0282 §4: past the windows ------------------------------------------------------


async def test_a_record_the_windows_hold_takes_no_slot_and_the_next_match_is_kept() -> None:
    first = _fact("first", "dentist appointment")
    below = _fact("below", "dentist appointment on Friday")
    memory = await _store(first, below)
    assert _ids(await _recall(_stage(memory, limit=1))) == ["first"]
    recalled = await _stage(memory, limit=1).recall(
        CUE, sight=OWNERS_SIGHT, audience=BOUNDED, deadline=math.inf, shown=frozenset({"first"})
    )
    assert _ids(recalled) == ["below"]


async def test_each_search_asks_for_the_limit_plus_the_ids_the_windows_hold() -> None:
    memory = await _store(_fact("m", "nothing alike"))
    await _stage(memory, limit=3).recall(
        CUE, sight=OWNERS_SIGHT, audience=BOUNDED, deadline=math.inf, shown=frozenset({"a", "b"})
    )
    assert [search.limit for search in memory.searches] == [5, 5, 5]


@pytest.mark.parametrize("score", [None, math.nan], ids=["no-score", "nan"])
async def test_a_record_with_no_score_or_a_nan_one_is_not_kept(score: float | None) -> None:
    memory = await _seed(_Rescored(score, now=lambda: AT), _fact("m"))
    recalled = await _recall(_stage(memory))
    assert recalled.result.outcome is RecallOutcome.NOTHING_FOUND


async def test_a_record_rewritten_into_a_later_band_is_kept_once() -> None:
    first = _fact("first")
    second = _fact("second", source=MemorySource.INFERRED)
    rewritten = _fact("first", source=MemorySource.INFERRED)
    memory = await _seed(_Rebanding(rewritten, now=lambda: AT), first, second)
    recalled = await _recall(_stage(memory, limit=2))
    assert _ids(recalled) == ["first", "second"]


async def test_a_failed_outside_episode_is_reached() -> None:
    """ADR-0284 §6:2: recall reads every episode its search returns, whatever its status."""
    failed = _episode(
        "event",
        processing=_processing(
            _text_trigger("parks", EVENTS), understanding=(_understood("closed"),), failed=True
        ),
    )
    recalled = await _recall(_stage(await _store(failed)))
    assert _ids(recalled) == ["event"]


# --- §4: audience ----------------------------------------------------------------


async def test_the_audience_predicate_filters_before_anything_is_kept() -> None:
    owner = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=AT)
    records = (
        _fact("owner-only", placement=owner),
        _fact("about-someone", about="Sam"),
        _fact("attested", source=MemorySource.EXTERNAL),
        _fact("speakable"),
    )
    spoken = await _recall(_stage(await _store(*records), limit=4), audience=UNBOUNDED)
    assert _ids(spoken) == ["speakable"]
    bounded = await _recall(_stage(await _store(*records), limit=4))
    assert sorted(_ids(bounded)) == ["about-someone", "attested", "owner-only", "speakable"]


async def test_an_unbounded_audience_searches_and_keeps_no_episode() -> None:
    """Keyed on the posture: the same episode, admitted by the predicate, is kept only
    on a bounded pass — recall is told no operation, modality or channel at all."""
    episode = _episode("episode")
    memory = await _store(episode)
    spoken = await _recall(_stage(memory), audience=UNBOUNDED)
    assert spoken.result.outcome is RecallOutcome.NOTHING_FOUND
    assert {search.kinds for search in memory.searches} == {(MemoryKind.MEMORY,)}
    bounded = await _recall(_stage(await _store(episode)))
    assert _ids(bounded) == ["episode"]


# --- §4, §6: provenance and structured origin ---------------------------------------------


async def test_each_kept_record_carries_its_provenance_and_structured_origin() -> None:
    records = (
        _fact("said"),
        _fact("reported", source=MemorySource.EXTERNAL),
        _episode("exchange", processing=_processing(_text_trigger("the dentist appointment"))),
        _episode("event", processing=_processing(_text_trigger("parks", EVENTS))),
    )
    recalled = await _recall(_stage(await _store(*records), limit=4))
    items = {item.id: item for item in recalled.result.items}
    assert {key: item.provenance for key, item in items.items()} == {
        "said": RecallProvenance.USER,
        "reported": RecallProvenance.OUTSIDE,
        "exchange": RecallProvenance.USER,
        "event": RecallProvenance.OUTSIDE,
    }
    reported = items["reported"]
    assert (reported.standing, reported.rests_on_recorded_external_content) == (
        BeliefBand.ATTESTED,
        True,
    )
    assert reported.attestation == Attestation(reported_by="calendar", reported_at=AT)
    said = items["said"]
    assert (said.kind, said.standing, said.rests_on_recorded_external_content) == (
        MemoryKind.MEMORY,
        BeliefBand.ASSERTED,
        False,
    )
    assert said.attestation is None
    # An informational event's episode is `outside` while its origin is not external.
    event = items["event"]
    assert (event.kind, event.standing, event.rests_on_recorded_external_content) == (
        MemoryKind.EPISODIC,
        BeliefBand.DERIVED,
        False,
    )
    assert all(item.found_by == (RecallCue.ACTIVATION_INPUT,) for item in items.values())
    assert recalled.result.cues == (RecallCue.ACTIVATION_INPUT,)


async def test_an_episodes_provenance_and_excerpt_read_its_origin_never_its_channel() -> None:
    """ADR-0284 §2:3: no reader of a stored episode branches on its channel type.

    Each episode's ``origin`` is set against its channel's declaration here, so a
    reader testing the channel type would label every one of them the other way.
    """
    records = (
        _episode("told", processing=_processing(_text_trigger("TOLD", parties=UNIDENTIFIED_WORDS))),
        _episode(
            "spoke", processing=_processing(_text_trigger("SPOKE", EVENTS, parties=OWNERS_WORDS))
        ),
    )
    recalled = await _recall(_stage(await _store(*records), limit=3))
    items = {item.id: item for item in recalled.result.items}
    assert {key: (item.provenance, item.excerpt) for key, item in items.items()} == {
        "told": (RecallProvenance.OUTSIDE, "a report received on conversation:c-1"),
        "spoke": (RecallProvenance.USER, "SPOKE"),
    }


# --- §6: excerpts ------------------------------------------------------------------------


async def test_an_outside_episodes_excerpt_never_carries_its_raw_input() -> None:
    understood = _episode(
        "understood",
        processing=_processing(
            _text_trigger("RAW-SENTINEL", EVENTS),
            understanding=(_understood("An old reading."), _understood("The park closed.")),
        ),
    )
    bare = _episode("bare", processing=_processing(_text_trigger("RAW-SENTINEL", EVENTS)))
    recalled = await _recall(_stage(await _store(understood, bare)))
    excerpts = {item.id: item.excerpt for item in recalled.result.items}
    assert excerpts == {
        "understood": "The park closed.",
        "bare": "a report received on informational_event:parks",
    }


async def test_a_scheduled_steps_episode_is_never_the_users_and_never_shows_its_instruction() -> (
    None
):
    """ADR-0350 §6:12: a task's instruction is the assistant's words, never the user's."""
    schedule = ChannelIdentity(channel_type="task_scheduler", instance_id="schedule")
    understood = _episode(
        "understood",
        processing=_processing(
            _text_trigger("INSTRUCTION-SENTINEL", schedule, parties=ASSISTANTS_WORDS),
            understanding=(_understood("Checking the listing again."),),
        ),
    )
    bare = _episode(
        "bare",
        processing=_processing(
            _text_trigger("INSTRUCTION-SENTINEL", schedule, parties=ASSISTANTS_WORDS)
        ),
    )
    recalled = await _recall(_stage(await _store(understood, bare)))
    items = {item.id: (item.provenance, item.excerpt) for item in recalled.result.items}
    assert items == {
        "understood": (RecallProvenance.OUTSIDE, "Checking the listing again."),
        "bare": (
            RecallProvenance.OUTSIDE,
            "work the assistant scheduled on task_scheduler:schedule",
        ),
    }


async def test_another_episodes_excerpt_is_its_input_text_or_its_content() -> None:
    speech = RecordedChannelTrigger(
        target=NewConversation(),
        channel=None,
        payload=RecordedSpeechInput(media_type=SpokenAudioFormat.WEBM_OPUS, transcript=None),
        context=ChannelContext(),
        reply=SpokenReply(plays=(SpokenAudioFormat.WEBM_OPUS,)),
        parties=OWNERS_WORDS,
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )
    records = (
        _episode("typed", processing=_processing(_text_trigger("Book the dentist."))),
        _episode("untranscribed", processing=_processing(speech, failed=True)),
        _episode("unprocessed"),
    )
    recalled = await _recall(_stage(await _store(*records), limit=4))
    content = "The dentist appointment was booked."
    assert {item.id: item.excerpt for item in recalled.result.items} == {
        "typed": "Book the dentist.",
        "untranscribed": content,
        "unprocessed": content,
    }


async def test_a_memory_excerpt_is_its_wording_cut_to_the_referent_bound() -> None:
    long = "dentist appointment " + "x" * UNDERSTANDING_REFERENT_EXCERPT_CHARS
    recalled = await _recall(_stage(await _store(_fact("long", long))))
    assert recalled.result.items[0].excerpt == long[:UNDERSTANDING_REFERENT_EXCERPT_CHARS]


# --- §5, §6: outcomes, failure and the two deadlines -----------------------------------


async def test_a_found_recall_carries_its_items_and_scores() -> None:
    recalled = await _recall(_stage(await _store(_fact("m"))))
    assert recalled.result.outcome is RecallOutcome.FOUND
    assert len(recalled.scores) == len(recalled.result.items) == 1
    assert recalled.error is None


async def test_nothing_above_the_threshold_is_nothing_found() -> None:
    recalled = await _recall(_stage(await _store(_fact("m"))), "yes")
    assert (recalled.result.outcome, recalled.result.items, recalled.scores) == (
        RecallOutcome.NOTHING_FOUND,
        (),
        (),
    )


async def test_a_store_failure_is_a_failed_decision_returned_not_raised() -> None:
    memory = await _seed(FakeMemoryStore(now=lambda: AT, failure="down"), _fact("m"))
    recalled = await _recall(_stage(memory))
    assert (recalled.result.outcome, recalled.scores) == (RecallOutcome.FAILED, ())
    assert isinstance(recalled.error, MemoryStoreError)


async def test_a_spent_budget_is_a_timed_out_decision_returned_not_raised() -> None:
    stage = _stage(await _seed(_Slow(now=lambda: AT)), budget=timedelta(milliseconds=10))
    recalled = await _recall(stage)
    assert (recalled.result.outcome, recalled.scores) == (RecallOutcome.TIMED_OUT, ())
    assert isinstance(recalled.error, TimeoutError)


async def test_the_pass_deadline_caps_the_budget() -> None:
    stage = _stage(await _seed(_Slow(now=lambda: AT)))
    started = asyncio.get_running_loop().time()
    recalled = await _recall(stage, deadline=started + 0.01)
    assert recalled.result.outcome is RecallOutcome.TIMED_OUT
    assert asyncio.get_running_loop().time() - started < BUDGET.total_seconds()


async def test_a_passed_deadline_raises_and_searches_nothing() -> None:
    memory = await _store(_fact("m"))
    with pytest.raises(TimeoutError, match="before recall"):
        await _recall(_stage(memory), deadline=asyncio.get_running_loop().time())
    assert memory.searches == []


async def test_a_timeout_that_is_not_the_budgets_escapes() -> None:
    with pytest.raises(TimeoutError, match="the store's own timeout"):
        await _recall(_stage(_OwnTimeout(now=lambda: AT)))


# --- construction ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("threshold", "limit", "budget"),
    [
        (math.nan, 3, BUDGET),
        (math.inf, 3, BUDGET),
        (0.5, 0, BUDGET),
        (0.5, 17, BUDGET),
        (0.5, 3, timedelta(0)),
    ],
    ids=["nan-threshold", "infinite-threshold", "no-limit", "above-the-ceiling", "no-budget"],
)
def test_the_stage_refuses_a_value_outside_its_bounds(
    threshold: float, limit: int, budget: timedelta
) -> None:
    with pytest.raises(ValueError, match="ADR-0281"):
        RecallStage(
            stores=bound_stores(FakeMemoryStore()),
            threshold=threshold,
            limit=limit,
            budget=budget,
        )
