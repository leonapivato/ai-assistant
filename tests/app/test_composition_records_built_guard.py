"""A guard for PI-a: an owner's work that uses the records-built tools still sees what it wrote.

ADR-0448 §3:1 and its note on the guard: a result built from records is shown raw only
on a fault, never fed in production, and on that fallback its people are no one
(``cut._raw_result_people``), so every record the work writes after it would carry a
privacy of no one that, from ADR-0420's PI-a, no sight sees (ADR-0420 §6:7; pinned in
``tests/orchestration/test_pi_a_outcomes.py``). This case would catch a real one: through
the production root, an owner's work calls the records-built tools production registers
that the composed harness can drive, a look-up of memories and of episodes, a task listing
and a spawn, then writes; the owner's sight still sees every record it wrote, and none
has a privacy of no one.

**Nothing here opens a socket or contacts a hub.**
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from test_composition_authority_decides import build, call

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    CallOutcomeKind,
    InputSender,
    OccurrenceState,
    RoundResponse,
    Sight,
    Viewers,
    privacy_of,
)
from ai_assistant.orchestration.cut import RAW_RESULT_CLASS, ResultClass

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

_ASKED: Final = "what do I have on, and set a reminder to check the gate"

#: The records-built tools this case drives, each registered in production.
_TOOLS: Final = ("search_memories", "search_episodes", "list_tasks", "spawn_task")


def _plan(stimulus: str, _briefing: str, step: int) -> RoundResponse:
    if _ASKED not in stimulus or step:
        return RoundResponse()
    return RoundResponse(
        calls=(
            call("mem", "search_memories", query="gate", looking_for="the gate"),
            call("eps", "search_episodes", query="gate"),
            call("list", "list_tasks"),
            call("task", "spawn_task", instruction="Check the gate."),
        )
    )


async def test_an_owners_work_using_the_records_built_tools_still_sees_what_it_wrote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0420 §6:7: every record the work wrote is the owner's to see, by its stamps."""
    assert all(RAW_RESULT_CLASS[one] is ResultClass.BUILT_FROM_RECORDS for one in _TOOLS)
    phased = build(tmp_path, monkeypatch, _plan)
    try:
        await phased.engine.start()
        conversation = await phased.start_conversation()
        turn = await phased.say(_ASKED, conversation)
        episode = await phased.stored(turn.address)
        assert episode is not None
        record = episode.processing_record
        assert record is not None
        effects = await phased.engine._plans.activation_effects([record.activation_id])
        tasks = await phased.engine._plans.person_scheduled_tasks(
            OWNER_PERSON_ID, tuple(OccurrenceState)
        )
    finally:
        await phased.engine.aclose()

    ran = {one.capability for one in record.call_records if one.outcome is CallOutcomeKind.DONE}
    assert set(_TOOLS) <= ran, "the premise: every records-built tool ran"
    written = [episode.score, *(one.score for one in effects), *(one.score for one in tasks)]
    assert tasks, "the premise: the spawn wrote its task"
    owners_work = Sight.of_work(
        (OWNER_PERSON_ID,),
        (InputSender(speaker=OWNER_PERSON_ID),),
        activation="later",
        privacy=None,
        ask_answered=False,
    )
    # What each call showed is kept on its entry with the score it was read at; a task
    # listing keeps no entry part (``planning._SHOWN_KINDS``), so the listing a call's
    # entry is rendered from, whose people are no one where its listing's people were not
    # carried to that rendering (``planning._built``), reaches no record.
    showed = [
        part.score
        for one in record.call_records
        if one.showed is not None
        for part in one.showed.parts
        if getattr(part, "score", None) is not None
    ]
    written.extend(showed)
    for score in written:
        assert privacy_of(score) != Viewers.no_one(), score
        assert owners_work.sees(score), score
        assert Sight.of_owners_act(None).sees(score), score
