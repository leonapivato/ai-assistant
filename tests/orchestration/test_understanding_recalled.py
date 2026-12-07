"""ADR-0281 §7: the understanding stage reads what recall kept, as a third section."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final

import pytest
from understanding_support import Rendered, Tag, TextAsStructured

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    UNDERSTANDING_REFERENT_EXCERPT_CHARS,
    ActivationRecall,
    Attestation,
    BeliefBand,
    ChannelIdentity,
    EpisodicMemory,
    Memory,
    MemoryKind,
    MemorySource,
    MemoryWrite,
    MemoryWriteMode,
    Placement,
    Provenance,
    RecallCue,
    RecalledItem,
    RecallOutcome,
    RecallProvenance,
    RecordHome,
    UnderstandingReferent,
    band_of,
    record_band,
)
from ai_assistant.orchestration.disclosure import BoundedAudienceSupply
from ai_assistant.orchestration.understanding import (
    UNDERSTANDING_PROMPT,
    RecentEpisodes,
    TranscriptWindow,
    UnderstandingStage,
)
from ai_assistant.testing import FakeMemoryStore, FakeModelProvider, default_prompt
from ai_assistant.testing.memories import (
    memory,
    remembered_support,
    said_support,
    sourced_support,
)
from ai_assistant.testing.scores import OWNERS_SAY, message_score

#: Understanding's shipped template, as the composition root hands it the stage.
_UNDERSTANDING = default_prompt(UNDERSTANDING_PROMPT)

if TYPE_CHECKING:
    from ai_assistant.core.types import ActivationUnderstanding, MemoryRecord
    from ai_assistant.orchestration.recall import RecalledRecord

AT: Final = datetime(2026, 9, 28, 12, 0, tzinfo=UTC)
EARLIER: Final = datetime(2026, 3, 1, 9, 30, tzinfo=UTC)
CONVERSATION: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
CUES: Final = (RecallCue.ACTIVATION_INPUT,)


def _proposal(**fields: Any) -> str:
    return json.dumps({"understanding": "They mean the dentist."} | fields)


def _fact(
    memory_id: str,
    fact: str = "The dentist is Dr Rao.",
    source: MemorySource = MemorySource.INFERRED,
) -> Memory:
    """A memory in the band ``source`` names (ADR-0328 §12), last changed ``EARLIER``."""
    support = (
        said_support(when=EARLIER, added_at=EARLIER)
        if band_of(source) is BeliefBand.ASSERTED
        else remembered_support(when=EARLIER, added_at=EARLIER)
    )
    return memory(memory_id, fact, support)


def _episode(episode_id: str, at: datetime = EARLIER) -> EpisodicMemory:
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(), placement=Placement(), say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
        id=episode_id,
        content="The user asked to book the dentist.",
        occurred_at=at,
        outcome="Booked for Friday.",
        provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.9, last_updated=at),
    )


#: What recall decided, and the records of it the understanding phase fetched.
type _Recall = tuple[ActivationRecall, tuple[RecalledRecord, ...]]


def _found(*records: RecalledRecord) -> _Recall:
    items = tuple(
        RecalledItem(
            kind=MemoryKind(record.kind),
            id=record.id,
            excerpt=record.content[:200],
            provenance=RecallProvenance.USER,
            standing=record_band(record),
            rests_on_recorded_external_content=False,
            found_by=CUES,
            score=record.score,
        )
        for record in records
    )
    return ActivationRecall(outcome=RecallOutcome.FOUND, cues=CUES, items=items), records


def _decided(outcome: RecallOutcome) -> _Recall:
    return ActivationRecall(outcome=outcome, cues=CUES), ()


@dataclass(frozen=True)
class _Staged:
    """The stage, and the episode window the windows stage would hand it over ``records``."""

    stage: UnderstandingStage
    window: tuple[EpisodicMemory, ...]


async def _stage(model: FakeModelProvider, *records: MemoryRecord) -> _Staged:
    memory = FakeMemoryStore(now=lambda: AT)
    await memory.write_atomic(
        [MemoryWrite(record=record, mode=MemoryWriteMode.INSERT_IF_ABSENT) for record in records]
    )
    return _Staged(
        stage=UnderstandingStage(
            model=TextAsStructured(model), excerpt_chars=2000, prompt=_UNDERSTANDING
        ),
        window=await RecentEpisodes(memory=memory, limit=10)(frozenset()),
    )


async def _understand(
    staged: _Staged, recalled: _Recall | None, *, episodes: bool = True
) -> ActivationUnderstanding:
    return await staged.stage.understand(
        "Same as before.",
        channel=CONVERSATION,
        window=TranscriptWindow(CONVERSATION, ()),
        audience=BOUNDED,
        episodes=staged.window if episodes else None,
        version=1,
        now=lambda: AT,
        deadline=math.inf,
        recall=None if recalled is None else recalled[0],
        recalled=() if recalled is None else recalled[1],
    )


def _sent(model: FakeModelProvider, call: int = 0) -> Rendered:
    return Rendered(model.calls[call].messages[1].content)


def _facts(model: FakeModelProvider) -> list[Tag]:
    """The remembered facts recalled memories render, in order (ADR-0353 §2, §3:2)."""
    return [one for one in _sent(model).tags("Recalled memories") if one.name == "memory"]


def _note(model: FakeModelProvider) -> str:
    """Recalled memories' note, where they render nothing (ADR-0353 §8:1)."""
    return _sent(model).section("Recalled memories")


# --- rendering --------------------------------------------------------------------------


async def test_no_recall_decision_renders_no_section_and_keeps_the_instruction() -> None:
    model = FakeModelProvider.scripted(_proposal(), _proposal())
    await _understand(await _stage(model), None)
    assert _note(model).startswith("The system does not have it")
    # The same instruction a stage built before recall existed renders.
    await _understand(await _stage(model), None)
    assert model.calls[1].messages[0] == model.calls[0].messages[0]


async def test_recalled_records_render_under_m_labels_in_recalls_order() -> None:
    model = FakeModelProvider.scripted(_proposal())
    fact = _fact("fact", source=MemorySource.USER_ASSERTED)
    episode = _episode("episode")
    await _understand(await _stage(model), _found(fact, episode), episodes=False)
    section = _sent(model).section("Recalled memories")
    (first,) = _facts(model)
    assert first.attributes == {
        "label": "M1",
        "from": "the system",
        "kind": "something the owner said",
        # ADR-0353 §5:1: in full, in the call's zone, UTC where none is handed.
        "learned": "Sun 1 Mar 2026, 9:30 am",
    }
    assert first.text == "The dentist is Dr Rao."
    (second,) = _sent(model).containers("Recalled memories")
    assert second.attributes == {
        "label": "M2",
        "origin": "a text capture",
        "at": "Sun 1 Mar 2026, 9:30 am",
    }
    assert second.tags[-1].text == "Booked for Friday."
    # Recall's order: the fact, then the episode.
    assert section.index('label="M1"') < section.index('label="M2"')


@pytest.mark.parametrize(
    ("source", "attribution"),
    [
        (MemorySource.USER_ASSERTED, "something the owner said"),
        (MemorySource.INFERRED, "something the system worked out"),
        (MemorySource.OBSERVED, "something the system worked out"),
    ],
)
async def test_a_recalled_fact_is_attributed_by_its_band(
    source: MemorySource, attribution: str
) -> None:
    model = FakeModelProvider.scripted(_proposal())
    await _understand(await _stage(model), _found(_fact("fact", source=source)))
    assert _facts(model)[0].get("kind") == attribution


async def test_an_attested_fact_is_attributed_to_its_source() -> None:
    reported = memory(
        "reported",
        "The dentist moved to Elm Street.",
        sourced_support(
            Attestation(reported_by="calendar", reported_at=EARLIER),
            when=EARLIER,
            added_at=EARLIER,
        ),
    )
    model = FakeModelProvider.scripted(_proposal())
    await _understand(await _stage(model), _found(reported))
    assert _facts(model)[0].get("kind") == "something from a source, never something the owner said"


async def test_a_recalled_record_already_in_a_window_is_not_rendered_twice() -> None:
    episode = _episode("episode")
    model = FakeModelProvider.scripted(_proposal())
    await _understand(await _stage(model, episode), _found(episode, _fact("fact")))
    sent = _sent(model)
    assert sent.labelled("Short-term memory") == ["P1"]
    assert sent.labelled("Recalled memories") == ["M1"]
    assert _facts(model)[0].text == "The dentist is Dr Rao."


async def test_a_section_whose_every_record_is_in_a_window_says_so() -> None:
    episode = _episode("episode")
    model = FakeModelProvider.scripted(_proposal())
    await _understand(await _stage(model, episode), _found(episode))
    assert _note(model) == "Nothing is shown: everything recall found is already shown above."


async def test_a_fact_longer_than_the_excerpt_bound_renders_cut_with_the_cut_disclosed() -> None:
    long = "Dr Rao " + "x" * 2500
    model = FakeModelProvider.scripted(_proposal())
    await _understand(await _stage(model), _found(_fact("fact", long)))
    (rendered,) = _facts(model)
    assert rendered.text == long[:2000]
    assert rendered.get("cut") == "yes"


@pytest.mark.parametrize(
    ("outcome", "statement"),
    [
        (RecallOutcome.NOTHING_FOUND, "Nothing is shown: recall found no memory"),
        (RecallOutcome.FAILED, "It could not be read: recall failed"),
        (RecallOutcome.TIMED_OUT, "It could not be read: recall failed"),
    ],
)
async def test_a_recall_that_kept_nothing_or_failed_says_so(
    outcome: RecallOutcome, statement: str
) -> None:
    model = FakeModelProvider.scripted(_proposal())
    await _understand(await _stage(model), _decided(outcome))
    assert _note(model).startswith(statement)


# --- resolution -----------------------------------------------------------------------


async def test_m_labels_resolve_to_episode_and_memory_referents() -> None:
    model = FakeModelProvider.scripted(_proposal(cites=["M1", "M2"]))
    episode, fact = _episode("episode"), _fact("  fact id ")
    understood = await _understand(await _stage(model), _found(episode, fact), episodes=False)
    # ADR-0417 §6:2, §4:14: each beside the score its record had as read.
    assert understood.meaning_referents == (
        UnderstandingReferent(
            kind="episode",
            id="episode",
            source="capture modality text",
            excerpt="The user asked to book the dentist.",
            score=episode.score,
        ),
        UnderstandingReferent(
            kind="memory",
            id="  fact id ",
            source="memory",
            excerpt="The dentist is Dr Rao.",
            score=fact.score,
        ),
    )
    assert understood.grounding_dropped == 0


async def test_a_memory_referents_excerpt_is_bounded() -> None:
    model = FakeModelProvider.scripted(_proposal(cites=["M1"]))
    understood = await _understand(await _stage(model), _found(_fact("fact", "y" * 2500)))
    (referent,) = understood.meaning_referents
    assert referent.excerpt == "y" * UNDERSTANDING_REFERENT_EXCERPT_CHARS


async def test_the_repair_statement_names_the_recalled_sequence() -> None:
    model = FakeModelProvider.scripted(_proposal(cites=["M9"]), _proposal())
    await _understand(await _stage(model), _found(_fact("fact")), episodes=False)
    statement = model.calls[1].messages[3].content
    assert "no H labels (the origin's messages)" in statement
    assert "M1 (always in mind and the recalled memories)" in statement
    assert "no P labels (the stimuli in memory)" in statement
    assert '"M9"' in statement
