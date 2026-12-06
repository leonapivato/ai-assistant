"""What planning is shown of a memory (ADR-0329 §6:6, ADR-0345 §12:3-§12:4).

Driven directly over the planning stage: open questions beside a memory, its holders, a
dispute, a future end and what the assistant said. While ``remember`` and
``note_reliance`` are not offered (ADR-0416 §6:1-§6:2), planning is shown no candidate's
result and no episode's pending candidates, so the tests of those left with them.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final

from exchange_support import section, tag
from test_planning import (
    _TOOLS,
    _inputs,
    _now,
    _Recorder,
    _remembered,
    _sent,
)

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    Memory,
    MemoryMark,
    MemoryOperation,
    MemoryOperationKind,
    MemorySource,
    MemorySupport,
    MemoryWriterName,
    OpenQuestion,
    OpenQuestionKind,
    RoundResponse,
    SupportDirection,
    SupportHolder,
    Validity,
)
from ai_assistant.orchestration.planning import (
    PLANNING_PROMPT,
    PlanningStage,
)
from ai_assistant.testing import FakeDiagnosticSink, FakeToolCallingCompleter, default_prompt

if TYPE_CHECKING:
    from ai_assistant.core.prompts import PromptTemplate
from ai_assistant.testing.memories import memory, message_support, said_support

_AT: Final = datetime(2026, 10, 18, 12, 0, tzinfo=UTC)

#: The test tools but its stand-in remember, which would disagree with the real one.
_OTHERS: Final = tuple(one for one in _TOOLS if one.capability != "remember")


def _stage(
    *responses: RoundResponse,
    prompt: PromptTemplate | None = None,
    diagnostics: FakeDiagnosticSink | None = None,
) -> tuple[PlanningStage, FakeToolCallingCompleter]:
    completer = FakeToolCallingCompleter.scripted(*(responses or (RoundResponse(text="ok"),)))
    ids = iter(f"round:{n}" for n in range(100))
    stage = PlanningStage(
        prompt=default_prompt(PLANNING_PROMPT) if prompt is None else prompt,
        completer=completer,
        recorder=_Recorder(),
        excerpt_chars=200,
        now=_now,
        new_id=lambda: next(ids),
        diagnostics=diagnostics,
    )
    return stage, completer


# --- open questions beside a memory (§6:6) -------------------------------------------------


def _questioned() -> Any:
    support = said_support(when=_AT, added_at=_AT)
    asked = OpenQuestion(
        id="q1",
        kind=OpenQuestionKind.CONFLICT,
        asks="Is the dentist still Dr Rao?",
        rests_on=(support.points_at,),
        raised_at=_AT,
        raised_by=MemoryWriterName.OBSERVER,
    )
    settled = OpenQuestion(
        id="q2",
        kind=OpenQuestionKind.RECHECK,
        asks="Was it Tuesdays?",
        rests_on=(support.points_at,),
        raised_at=_AT,
        raised_by=MemoryWriterName.OBSERVER,
        resolved_at=_AT,
        resolved_by=support.points_at,
        resolution="the user said so",
    )

    def operation(kind: MemoryOperationKind, question: str | None = None) -> MemoryOperation:
        return MemoryOperation(
            kind=kind,
            cites=support.points_at,
            at=_AT,
            by=MemoryWriterName.OBSERVER,
            question=question,
        )

    return memory(
        "m1",
        "my dentist is Dr Rao",
        support,
        operations=(
            operation(MemoryOperationKind.CREATE),
            operation(MemoryOperationKind.RAISE_QUESTION, "q1"),
            operation(MemoryOperationKind.RAISE_QUESTION, "q2"),
            operation(MemoryOperationKind.RESOLVE_QUESTION, "q2"),
        ),
        open_questions=(asked, settled),
    )


async def test_each_unresolved_open_question_goes_beside_its_memory() -> None:
    """§6:6: in words, wherever the memory reaches planning; a resolved one does not."""
    stage, completer = _stage()

    await stage.plan(_inputs(recalled=(_questioned(),)))

    shown = _recalled(completer)
    assert shown.get("label") == "M1"
    assert shown.get("open_questions") == "Is the dentist still Dr Rao?"


async def test_a_memory_with_no_open_question_shows_none() -> None:
    stage, completer = _stage()

    await stage.plan(
        _inputs(recalled=(_remembered("m1", MemorySource.USER_ASSERTED, "likes tea"),))
    )

    assert _recalled(completer).get("open_questions") is None


# --- ADR-0345 §12:3, §12:4: holders, disputes, a future end, and what the assistant said ---


def _held(*supports: MemorySupport, **fields: Any) -> Memory:
    return memory("m1", "Ana lives in Porto", *supports, **fields)


def _by(episode: str, holder: SupportHolder, **update: Any) -> MemorySupport:
    return said_support(episode, when=_AT, added_at=_AT).model_copy(
        update={"holder": holder, **update}
    )


_USER: Final = SupportHolder.person(OWNER_PERSON_ID)


def _recalled(completer: FakeToolCallingCompleter) -> Any:
    """The one memory the recalled-memories section shows, as its tag."""
    return tag(section(_sent(completer), "### Recalled memories"), "memory")


async def test_a_memory_the_user_alone_holds_names_no_holder() -> None:
    """§12:3: the holders are conveyed wherever they are not the owner alone."""
    stage, completer = _stage()

    await stage.plan(_inputs(recalled=(_held(_by("activation:a", _USER)),)))

    shown = _recalled(completer)
    assert shown.get("held_by") is None
    assert shown.get("disputed_by") is None


async def test_another_holder_and_a_dispute_are_conveyed() -> None:
    """§12:3: who else holds it, and who disputes it, so a disputed memory reads so."""
    stage, completer = _stage()
    held = _held(
        _by("activation:a", SupportHolder.person("tom")),
        _by("activation:b", _USER, direction=SupportDirection.AGAINST, backs_as_worded=False),
    )

    await stage.plan(_inputs(recalled=(held,)))

    shown = _recalled(completer)
    assert shown.get("held_by") == "a person the system knows"
    assert shown.get("disputed_by") == "P1"


async def test_a_future_validity_end_is_conveyed() -> None:
    """§12:3, §6:1: a memory that lapses says when."""
    stage, completer = _stage()
    end = _AT.replace(year=2027)
    held = _held(_by("activation:a", _USER, about_when=end), validity=Validity(valid_until=end))

    await stage.plan(_inputs(recalled=(held,)))

    assert _recalled(completer).get("holds_until") == "Mon 18 Oct 2027, 12:00 pm"


async def test_an_assistant_statement_is_conveyed_as_what_the_assistant_said() -> None:
    """§12:4: never as the user's word or a source's, citing when, and who kept it."""
    stage, completer = _stage()
    message = message_support("activation:said", when=_AT, added_at=_AT).model_copy(
        update={"backs_as_worded": False}
    )
    held = _held(
        _by("activation:kept", _USER),
        message,
        marks=(MemoryMark.ASSISTANT_STATEMENT,),
    )

    await stage.plan(_inputs(recalled=(held,)))

    shown = _recalled(completer)
    assert shown.get("kind") == (
        "what the system itself said, never what the owner said or a source reported"
    )
    assert shown.get("standing") is None
    assert shown.get("said_in") == "an earlier exchange at Sun 18 Oct 2026, 12:00 pm"
    assert shown.get("kept_by") == "P1"
    assert shown.get("held_by") is None
