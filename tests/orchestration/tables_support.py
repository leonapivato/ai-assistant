"""Kinds' tables for the phases' suites, as a hub's start writes them (ADR-0418 §3:14 to §3:16).

A harness is built synchronously, so :func:`started_tables` writes the starting tables into
a :class:`~ai_assistant.testing.FakePermissionTableStore` without an event loop: the fake's
``write_starting_tables`` awaits nothing, so its coroutine runs to its end on its first step.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from ai_assistant.core.types import SOLE_KIND, CallKind, StartingTable, Sureness
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL
from ai_assistant.orchestration.lookups import LOOK_UPS
from ai_assistant.orchestration.matter_calls import MATTER_CALLS
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.remembering import REMEMBER_CANDIDATE
from ai_assistant.orchestration.task_scheduler import TASK_SCHEDULER_CALLS
from ai_assistant.permissions.starting_tables import starting_tables
from ai_assistant.testing import FakePermissionTableStore

if TYPE_CHECKING:
    from collections.abc import Coroutine

    from ai_assistant.core.types import ToolDefinition

#: The calls the phases declare in these suites: ``send_text``, ``remember_fact``,
#: ``request_approval``, the Task Scheduler's, the look-ups and the calls on running work.
DECLARED: Final[tuple[ToolDefinition, ...]] = (
    TEXT_CALL,
    REMEMBER_CANDIDATE,
    REQUEST_APPROVAL,
    *TASK_SCHEDULER_CALLS,
    *LOOK_UPS,
    *MATTER_CALLS,
)

#: The harness's booking's one kind, which no value of ADR-0418 §3's table covers: its
#: table here starts at normal, as a deployment's command would set it.
BOOK_STARTS: Final = StartingTable(
    kind=CallKind(capability="book", name=SOLE_KIND),
    default_threshold=Sureness.NORMAL,
    unknown_may=False,
)


def _ran[T](step: Coroutine[Any, Any, T]) -> T:
    """The value of a coroutine that awaits nothing, run to its end on its first step."""
    try:
        step.send(None)
    except StopIteration as done:
        return done.value  # type: ignore[no-any-return]
    step.close()
    msg = "the fake's write awaited something"
    raise AssertionError(msg)


def started_tables(
    *declarations: ToolDefinition, extra: tuple[StartingTable, ...] = (BOOK_STARTS,)
) -> FakePermissionTableStore:
    """A table store holding the starting tables of :data:`DECLARED` and ``declarations``,
    as a hub's start writes them, each of ``extra`` in place of its kind's."""
    held = {one.kind: one for one in starting_tables((*DECLARED, *declarations))}
    held.update({one.kind: one for one in extra})
    store = FakePermissionTableStore()
    _ran(store.write_starting_tables(tuple(held.values())))
    return store
