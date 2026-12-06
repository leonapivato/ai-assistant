"""``remember``'s declaration and what a recorded call holds (ADR-0329 §§3-5).

The declaration, kept as the shape recorded calls are read by while ``remember`` is not
offered (ADR-0416 §6:1), and what a recorded call's arguments say; and the look-ups'
similar-memory search, under the round's audience. The runner is removed with the
offer. ADR-0328 §13's interim, under which a call wrote a memory, is retired with the
composition root's switch.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, Final

import pytest
from test_lookups import BOUNDED, UNBOUNDED, _Down, _fact, _Searched, _store
from understanding_support import bound_stores, owners_sight

from ai_assistant.core.types import (
    ActionRequest,
    CapabilityEffect,
    CapabilityResult,
    LabelKind,
    PermissionDecision,
    PermissionOutcome,
    PermissionRuling,
    ToolCall,
    ToolDefinition,
)
from ai_assistant.orchestration.lookups import LookUps
from ai_assistant.orchestration.planning import offered_tools
from ai_assistant.orchestration.remembering import (
    CANDIDATE_LABEL_ARGUMENTS,
    CONFIRM_ARGUMENT,
    EPISODE_ARGUMENT,
    OUTSIDE_CONTENT_ARGUMENT,
    REMEMBER_CANDIDATE,
    REMEMBER_CAPABILITY,
    Candidate,
    candidate_of,
)

_AT: Final = datetime(2026, 10, 18, 12, 0, tzinfo=UTC)

#: The hub-filled arguments, as authorizing fills them (ADR-0329 §3:4).
_FILLED: Final = {EPISODE_ARGUMENT: "activation:a1", OUTSIDE_CONTENT_ARGUMENT: False}


def _arguments(**fields: Any) -> dict[str, Any]:
    return {"fact": "The user prefers window seats.", "why": "a travel preference", **fields}


def _call(
    parameters: dict[str, Any],
    *,
    tool: ToolDefinition = REMEMBER_CANDIDATE,
    effect: str | None = "effect-1",
) -> ToolCall:
    request = ActionRequest(tool=tool, parameters=parameters)
    ruling = PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="allowed")
    decision = PermissionDecision.from_request(
        request, ruling, id="d1", decided_at=_AT, effect=effect
    )
    return ToolCall(request=request, decision=decision)


# --- the declaration (§3:7, §4:3, §5:1) ---------------------------------------------------


def test_the_candidates_declaration_is_as_ruled() -> None:
    """ADR-0306 §3:2, §3:7: own records, not safe to repeat, never leaves the hub, never unknown.

    §4:3: its result carries no outside text, so it goes to planning whole. The hub
    fills the episode and the outside mark (§3:4).
    """
    # ADR-0364 §8:1: renamed, its declaration keeping its id.
    assert REMEMBER_CANDIDATE.id == "remember"
    assert REMEMBER_CANDIDATE.capability == REMEMBER_CAPABILITY == "remember_fact"
    assert REMEMBER_CANDIDATE.effect is CapabilityEffect.OWN_RECORDS
    assert REMEMBER_CANDIDATE.leaves_hub is False
    assert REMEMBER_CANDIDATE.outcome_can_be_unknown is False
    assert REMEMBER_CANDIDATE.safe_to_repeat is False
    assert REMEMBER_CANDIDATE.system_supplied == (EPISODE_ARGUMENT, OUTSIDE_CONTENT_ARGUMENT)
    assert REMEMBER_CANDIDATE.result is CapabilityResult.NO_OUTSIDE_TEXT


def test_confirm_is_an_ordinary_argument_planning_is_offered() -> None:
    """§5:1: among the values the backstop compares and the exact line shows."""
    (offered,) = offered_tools([REMEMBER_CANDIDATE])
    properties = offered.parameters["properties"]
    assert isinstance(properties, Mapping)
    assert CONFIRM_ARGUMENT in properties
    assert CONFIRM_ARGUMENT not in REMEMBER_CANDIDATE.system_supplied
    # Neither of the hub's own is offered (ADR-0254 §3), and no *looking for* is added,
    # since the result carries no outside text (ADR-0306 §2:9).
    assert EPISODE_ARGUMENT not in properties
    assert OUTSIDE_CONTENT_ARGUMENT not in properties
    assert "looking_for" not in properties


def test_a_candidate_names_earlier_messages_results_and_a_memory_by_label() -> None:
    """§3:1, §3:4: each label argument is checked as ADR-0307 §5:3 checks one."""
    assert CANDIDATE_LABEL_ARGUMENTS == {
        REMEMBER_CAPABILITY: {
            "rests_on_stimuli": LabelKind.EPISODE,
            "rests_on_responses": LabelKind.EPISODE,
            "rests_on_results": LabelKind.RESULT,
            "memory": LabelKind.MEMORY,
        }
    }


# --- what a call records (§3:1-§3:2, §5:1) -------------------------------------------------


def test_a_call_records_one_fact_what_it_rests_on_and_why() -> None:
    candidate = candidate_of(
        _arguments(
            rests_on_this_stimulus=True,
            rests_on_stimuli=["activation:e1"],
            rests_on_results=["result:r1"],
            memory="m1",
            note="it narrows that",
            confirm=True,
            **_FILLED,
        )
    )
    assert candidate == Candidate(
        fact="The user prefers window seats.",
        why="a travel preference",
        rests_on_input=True,
        user_messages=("activation:e1",),
        results=("result:r1",),
        memory="m1",
        note="it narrows that",
        confirm=True,
    )


@pytest.mark.parametrize(
    ("arguments", "fault"),
    [
        pytest.param(_arguments(), "rests on the input", id="rests-on-nothing"),
        pytest.param(
            _arguments(rests_on_this_stimulus=False, rests_on_results=[]),
            "rests on the input",
            id="rests-on-nothing-said-twice",
        ),
        pytest.param(
            _arguments(fact=" ", rests_on_this_stimulus=True), "non-blank fact", id="blank"
        ),
        pytest.param(
            {"fact": "x", "rests_on_this_stimulus": True}, "why it is worth keeping", id="no-why"
        ),
        pytest.param(
            _arguments(rests_on_this_stimulus=True, note="bears on it"),
            "the memory it names",
            id="note",
        ),
        pytest.param(
            _arguments(rests_on_this_stimulus=True, memory="m1"), "says in a note how", id="memory"
        ),
        pytest.param(_arguments(rests_on_this_stimulus="yes"), "true or false", id="flag"),
        pytest.param(_arguments(rests_on_stimuli=[3]), "names things by label", id="labels"),
        pytest.param(
            _arguments(rests_on_this_stimulus=True, confirm=1), "true or false", id="confirm-type"
        ),
    ],
)
def test_a_malformed_candidate_is_refused(arguments: dict[str, Any], fault: str) -> None:
    with pytest.raises(ValueError, match=fault):
        candidate_of(arguments)


# --- the lookup (§4:1-§4:2) ----------------------------------------------------------------


async def test_the_lookup_is_one_search_by_relevance_alone() -> None:
    """§4:1, ADR-0328 §7:12: one search, no band searched on its own."""
    store = _Searched()
    look_ups = LookUps(stores=bound_stores(store), views=None, search_limit=5)

    with look_ups.scope(audience=BOUNDED, owner_records=True, sight=owners_sight):
        await look_ups.similar("window seats", limit=4)

    (search,) = store.searches
    assert search["query"] == "window seats"
    assert search["limit"] == 4
    assert [kind.value for kind in search["kinds"]] == ["memory"]
    assert search.get("bands") is None


async def test_the_lookup_keeps_no_memory_resting_on_outside_content() -> None:
    """§4:2: such a memory reaches planning only through a digest; the lookup digests none."""
    store = await _store(
        _fact("said", "window seats on long flights"),
        _fact("reported", "window seats booked by the airline", outside=True),
    )
    look_ups = LookUps(stores=bound_stores(store), views=None, search_limit=5)

    with look_ups.scope(audience=BOUNDED, owner_records=True, sight=owners_sight):
        found = await look_ups.similar("window seats", limit=5)

    assert found is not None
    assert [one.id for one in found] == ["said"]


async def test_the_lookup_reads_under_the_rounds_audience() -> None:
    """ADR-0282 §2:8: a fact about someone else is not kept on an unbounded audience."""
    store = await _store(
        _fact("said", "window seats please"),
        _fact("about-sam", "window seats for Sam", subjects=("Sam",)),
    )
    look_ups = LookUps(stores=bound_stores(store), views=None, search_limit=5)

    with look_ups.scope(audience=UNBOUNDED, owner_records=False, sight=owners_sight):
        found = await look_ups.similar("window seats", limit=5)

    assert found is not None
    assert [one.id for one in found] == ["said"]


async def test_a_lookup_that_cannot_read_answers_none() -> None:
    """§4:4: no scope, or a store that cannot be searched, is a lookup that failed."""
    look_ups = LookUps(stores=bound_stores(_Down()), views=None, search_limit=5)
    with look_ups.scope(audience=BOUNDED, owner_records=True, sight=owners_sight):
        assert await look_ups.similar("window seats", limit=5) is None

    unscoped = LookUps(
        stores=bound_stores(await _store(_fact("said", "window seats"))), views=None, search_limit=5
    )
    assert await unscoped.similar("window seats", limit=5) is None
