"""Planning's side of the observer end to end (ADR-0329 §§3-6).

The phases as the composition root builds them, ``remember`` recording candidates,
through the engine over fakes: a candidate recorded with nothing written and its lookup
shown in the next round, a *confirm* that needs you, reliance noted with nothing
recorded but the round, and the episode window's pending candidates read from the plan
store until the observer has processed the episode.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

from exchange_support import reported, section, tag, tags
from structured_support import structured
from test_engine import AT, Harness
from test_engine_phases import _BOOK, _DIGESTED, _PHONE, _call, _conversation, _Policy, _settled
from understanding_support import bound_stores, understanding_stage

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    EpisodicMemory,
    Memory,
    ObservationRecord,
    ObservationState,
    RecordHome,
    RoundResponse,
    ToolOutcome,
    UserMessage,
)
from ai_assistant.orchestration.acting import ActingStage, OwnRecordsByCapability
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.chat import ChatWriter
from ai_assistant.orchestration.digesting import DIGESTING_PROMPT
from ai_assistant.orchestration.lookups import LookUps
from ai_assistant.orchestration.payloads import DEFAULT_MAX_PAYLOAD_BYTES
from ai_assistant.orchestration.phase_path import PhasePath, PhaseTools
from ai_assistant.orchestration.planning import PLANNING_PROMPT
from ai_assistant.orchestration.reliance import NOTE_RELIANCE, RELIANCE_LABEL_ARGUMENTS
from ai_assistant.orchestration.remembering import (
    CANDIDATE_LABEL_ARGUMENTS,
    REMEMBER_CANDIDATE,
    CandidateCalls,
)
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeModelProvider,
    FakeStoryStore,
    FakeToolCallingCompleter,
    default_prompt,
)
from ai_assistant.testing.memories import memory as memory_record
from ai_assistant.testing.memories import said_support
from ai_assistant.testing.scores import OWNERS_SAY

if TYPE_CHECKING:
    from collections.abc import Callable


_FACT: Final = "The user prefers window seats."


def _phases(
    completer: FakeToolCallingCompleter, stories: FakeStoryStore
) -> Callable[[Harness], PhasePath]:
    """The thin path as the composition root builds it."""

    def build(harness: Harness) -> PhasePath:
        # ADR-0383 §9:1: the one holder, as the composition root builds it.
        holder = bound_stores(harness.memory, stories, plans=harness.plans)
        looking = LookUps(stores=holder, views=None, search_limit=5)
        tools = PhaseTools(
            registry=harness.invoker,
            invoker=harness.invoker,
            own_records=(REMEMBER_CANDIDATE,),
            reliance=NOTE_RELIANCE,
        )
        return PhasePath(
            planning_prompt=default_prompt(PLANNING_PROMPT),
            digesting_prompt=default_prompt(DIGESTING_PROMPT),
            completer=completer,
            provider=structured(FakeModelProvider(reply=_DIGESTED)),
            authorizing=AuthorizingStage(
                registry=tools,
                policy=_Policy(),
                trail=harness.trail,
                stores=holder,
                now=lambda: AT,
            ),
            acting=ActingStage(
                stores=holder,
                invoker=tools,
                own_records=OwnRecordsByCapability(
                    {"remember_fact": CandidateCalls(similar=looking, limit=3)}
                ),
                timeout=timedelta(seconds=5),
                now=lambda: AT,
            ),
            tools=tools,
            stores=holder,
            writer=ChatWriter(
                conversations=harness.conversation_store,
                stores=bound_stores(harness.memory, conversations=harness.conversation_store),
                max_payload_bytes=DEFAULT_MAX_PAYLOAD_BYTES,
            ),
            capabilities=("remember_fact", "note_reliance"),
            label_arguments={**CANDIDATE_LABEL_ARGUMENTS, **RELIANCE_LABEL_ARGUMENTS},
            look_ups=looking,
            round_limit=4,
            round_wait=timedelta(seconds=5),
            excerpt_chars=2000,
            part_chars=4000,
            recall_cap=6,
            recall_digest_wait=timedelta(seconds=5),
            now=lambda: AT,
        )

    return build


class _Harness(Harness):
    """The engine harness, its phases built as the composition root builds them."""

    def __init__(self, completer: FakeToolCallingCompleter) -> None:
        super().__init__(
            understanding=understanding_stage(),
            tools=(_BOOK,),
            phases=_phases(completer, FakeStoryStore(now=lambda: AT)),
        )


async def _say(harness: Harness, conversation: str, text: str, message_id: str) -> None:
    message = UserMessage(device_id=_PHONE.device_id, message_id=message_id, text=text)
    await harness.engine.write_message(conversation, message=message)


def _candidate(call_id: str = "c1", **fields: Any) -> Any:
    return _call(
        call_id, "remember_fact", fact=_FACT, why="travel", rests_on_this_stimulus=True, **fields
    )


async def test_a_candidate_is_recorded_writes_no_memory_and_shows_its_lookup_next_round() -> None:
    """§3:3, §5:7: the effect record done and nothing written; §4:1, §6:5: the lookup."""
    completer = FakeToolCallingCompleter.scripted(
        RoundResponse(text="Got it, I'll remember.", calls=(_candidate(),)),
        RoundResponse(),
    )
    harness = _Harness(completer)
    await harness.memory.add(memory_record("aisle", "prefers aisle seats", said_support()))
    conversation = await _conversation(harness)

    await _say(harness, conversation, "remember I like window seats", "m-1")
    episode = await _settled(harness, conversation)

    effects = await harness.plans.activation_effects([episode.id.removeprefix("activation:")])
    (recorded,) = [one for one in effects if one.capability == "remember_fact"]
    assert recorded.outcome is ToolOutcome.SUCCEEDED
    held = [one for one in await harness.memory.export() if isinstance(one, Memory)]
    assert [one.id for one in held] == ["aisle"]
    (call,) = reported(completer.calls[1], 0)
    assert call["outcome"] == "done"
    value = call["result"]  # ADR-0364 §5:1: a candidate's fields, under no label
    assert value["candidate"].startswith("recorded as a candidate for long-term memory")
    similar = [tag(one, "memory") for one in value["similar_memories"]]
    assert [(one.get("label"), one.text) for one in similar] == [("M1", "prefers aisle seats")]


async def test_a_candidate_with_confirm_set_needs_you_and_records_nothing() -> None:
    """§5:2: needs you by rule; §5:4: unanswered, it records nothing."""
    completer = FakeToolCallingCompleter.scripted(
        RoundResponse(calls=(_candidate(confirm=True),)),
        RoundResponse(text="Want me to remember you prefer window seats?"),
    )
    harness = _Harness(completer)
    conversation = await _conversation(harness)

    await _say(harness, conversation, "I always take the window seat", "m-1")
    episode = await _settled(harness, conversation)

    effects = await harness.plans.activation_effects([episode.id.removeprefix("activation:")])
    assert [one for one in effects if one.capability == "remember_fact"] == []
    (call,) = reported(completer.calls[1], 0)
    # ADR-0364 §6:3: refused, and with no approvals wired nothing here can ask for it.
    assert call == {
        "outcome": "refused",
        "because": "it needs approval, and nothing here can ask for it, so it will not run",
    }


async def test_reliance_is_noted_in_the_round_and_nowhere_else() -> None:
    """§6:7: no effect, no record, done, and nothing returned; the round keeps it."""
    completer = FakeToolCallingCompleter.scripted(
        RoundResponse(calls=(_candidate(),)),
        RoundResponse(
            text="A window seat, as you like.",
            calls=(_call("c2", "note_reliance", memories=["M1"], shaped="the seat suggested"),),
        ),
        RoundResponse(),
    )
    harness = _Harness(completer)
    await harness.memory.add(memory_record("window", "prefers window seats", said_support()))
    conversation = await _conversation(harness)

    await _say(harness, conversation, "pick me a seat, and remember I like windows", "m-1")
    episode = await _settled(harness, conversation)

    effects = await harness.plans.activation_effects([episode.id.removeprefix("activation:")])
    assert [one.capability for one in effects if one.capability is not None] == ["remember_fact"]
    assert episode.processing_record is not None
    noted = episode.processing_record.rounds[1].calls[0]
    assert (noted.name, dict(noted.arguments)["memories"]) == ("note_reliance", ("M1",))
    reliance = reported(completer.calls[2], 1)[0]
    assert reliance["outcome"] == "done"
    assert "result" not in reliance


async def _first(harness: _Harness, conversation: str) -> EpisodicMemory:
    await _say(harness, conversation, "remember I like window seats", "m-1")
    return await _settled(harness, conversation)


def _window_candidates(
    completer: FakeToolCallingCompleter, index: int
) -> list[list[tuple[str | None, str | None]] | None]:
    """Each short-term episode's candidates, each its fact and whether it is pending, or
    ``None`` where the episode shows none (ADR-0356 §9:1)."""
    briefing = completer.calls[index].exchange.briefing
    shown = tags(section(briefing, "## Short-term memory"), "episode")
    return [
        [(one.text, one.get("pending")) for one in episode.held("candidate")] or None
        for episode in shown
    ]


async def test_an_unprocessed_episodes_candidates_reach_the_next_activations_window() -> None:
    """§6:9, §3:3: read from the round, joined to the effect record that shows it done.

    The second round's candidate names a memory by the M label its lookup showed, so the
    join maps the episode's own labels as planning's check did.
    """
    completer = FakeToolCallingCompleter.scripted(
        RoundResponse(text="Got it.", calls=(_candidate(),)),
        RoundResponse(
            calls=(
                _call(
                    "c2",
                    "remember_fact",
                    fact="The user prefers window seats over aisle seats.",
                    why="a correction of a held memory",
                    rests_on_this_stimulus=True,
                    memory="M1",
                    note="it replaces the aisle preference",
                ),
            )
        ),
        RoundResponse(),
        RoundResponse(text="Sure."),
    )
    harness = _Harness(completer)
    await harness.memory.add(memory_record("aisle", "prefers aisle seats", said_support()))
    conversation = await _conversation(harness)
    first = await _first(harness, conversation)

    await _say(harness, conversation, "thanks", "m-2")
    await _settled(harness, conversation, seeded=frozenset({first.id}))

    assert _window_candidates(completer, 3) == [
        [(_FACT, "yes"), ("The user prefers window seats over aisle seats.", "yes")]
    ]


async def test_a_processed_episode_shows_no_candidate() -> None:
    """§6:9, §16:2: once the observer has processed it, its candidates are not pending."""
    completer = FakeToolCallingCompleter.scripted(
        RoundResponse(text="Got it.", calls=(_candidate(),)),
        RoundResponse(),
        RoundResponse(text="Sure."),
    )
    harness = _Harness(completer)
    conversation = await _conversation(harness)
    first = await _first(harness, conversation)
    await harness.plans.write_observation(
        ObservationRecord(
            placement=OWNERS_SCORE,
            say=OWNERS_SAY,
            level=LOWERS_NOTHING,
            home=RecordHome.owners(),
            episode=first.id,
            state=ObservationState.PROCESSED,
        ),
        expected_revision=0,
    )

    await _say(harness, conversation, "thanks", "m-2")
    await _settled(harness, conversation, seeded=frozenset({first.id}))

    assert _window_candidates(completer, 2) == [None]


async def test_a_waiting_episode_still_shows_its_candidates() -> None:
    """§16:1-§16:2: an attempted episode not yet processed is still pending."""
    completer = FakeToolCallingCompleter.scripted(
        RoundResponse(text="Got it.", calls=(_candidate(),)),
        RoundResponse(),
        RoundResponse(text="Sure."),
    )
    harness = _Harness(completer)
    conversation = await _conversation(harness)
    first = await _first(harness, conversation)
    await harness.plans.write_observation(
        ObservationRecord(
            placement=OWNERS_SCORE,
            say=OWNERS_SAY,
            level=LOWERS_NOTHING,
            home=RecordHome.owners(),
            episode=first.id,
            state=ObservationState.WAITING,
        ),
        expected_revision=0,
    )

    await _say(harness, conversation, "thanks", "m-2")
    await _settled(harness, conversation, seeded=frozenset({first.id}))

    assert _window_candidates(completer, 2) == [[(_FACT, "yes")]]
