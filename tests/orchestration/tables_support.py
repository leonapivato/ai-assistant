"""Kinds' tables for the phases' suites, as a hub's start writes them (ADR-0418 §3:14 to §3:16).

A harness is built synchronously, so :func:`started_tables` writes the starting tables into
a :class:`~ai_assistant.testing.FakePermissionTableStore` without an event loop: the fake's
``write_starting_tables`` awaits nothing, so its coroutine runs to its end on its first step.

**Tables open to anyone** (:func:`open_tables`), for a harness that builds a stage to test
something other than the check. From lane Q2c a stage handed no table store has no table
to read, so every call it is handed is not done, the check not having run, as ADR-0397's
deciding check left it (ADR-0441 §8:1). A harness built to test another of the stage's
rules, or the phases around it (selection, the policy, tickets, cards, a work's rounds), is
handed :func:`open_tables` in place of none: every kind the harness's declarations name,
the hub's own calls' kinds and the kinds of every tool its registry holds when a check
reads them, each "anyone" (ADR-0418 §3's table: the default row at ``weak`` and Unknown's
row standing). Every voice of every work then reads a row it meets, so the real check
passes each call on its voices, and the harness's own rule decides. **A test of the
check's own outcome never uses it**: it builds the tables its case names. A declaration
that names no kind has no table here either (ADR-0418 §4:3), so a harness's tool names its
one kind (``SOLE_KIND``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final, final

from ai_assistant.core.types import SOLE_KIND, CallKind, StartingTable, Sureness, Viewers
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL
from ai_assistant.orchestration.lookups import LOOK_UPS
from ai_assistant.orchestration.matter_calls import MATTER_CALLS
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.remembering import REMEMBER_CANDIDATE
from ai_assistant.orchestration.task_scheduler import TASK_SCHEDULER_CALLS
from ai_assistant.permissions.starting_tables import STARTING_ROWS, starting_tables
from ai_assistant.testing import FakePermissionTableStore

if TYPE_CHECKING:
    from collections.abc import Coroutine, Iterable, Sequence

    from ai_assistant.core.protocols import ToolRegistry
    from ai_assistant.core.types import KindTable, Row, ToolDefinition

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
    audience=Viewers.no_one(),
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


def open_kinds(declarations: Iterable[ToolDefinition] = ()) -> tuple[StartingTable, ...]:
    """The "anyone" starting table of every kind ``declarations``, :data:`DECLARED` and
    ADR-0418 §3's table name, each kind once."""
    kinds = dict.fromkeys(CallKind(capability=one, name=name) for one, name in STARTING_ROWS)
    for declaration in (*DECLARED, *declarations):
        for name in declaration.kinds or ():
            kinds[CallKind(capability=declaration.capability, name=name)] = None
    return tuple(
        StartingTable(
            kind=kind, default_threshold=Sureness.WEAK, unknown_may=True, audience=Viewers.no_one()
        )
        for kind in kinds
    )


@final
class OpenTables:
    """A table store open to anyone on every kind a harness's calls are sorted into.

    Over a :class:`~ai_assistant.testing.FakePermissionTableStore`, :attr:`held`: each read
    of the tables first writes :func:`open_kinds` of its declarations and of every tool its
    registry then holds, so a tool a case registers later is covered too. A kind already
    held keeps its rows (a kind's table is written once), so a case may still change a row
    by the fake's own members, which are all reached through this store.
    """

    def __init__(
        self, declarations: Sequence[ToolDefinition] = (), *, registry: ToolRegistry | None
    ) -> None:
        self.held = FakePermissionTableStore()
        self._declarations = tuple(declarations)
        self._registry = registry
        _ran(self.held.write_starting_tables(open_kinds(self._declarations)))

    async def _opened(self) -> None:
        registered = () if self._registry is None else tuple(await self._registry.all_tools())
        await self.held.write_starting_tables(open_kinds((*self._declarations, *registered)))

    async def tables(self) -> tuple[KindTable, ...]:
        """Every held kind's table, each kind the harness's tools name held first."""
        await self._opened()
        return await self.held.tables()

    async def table(self, kind: CallKind) -> KindTable | None:
        """One kind's table, each kind the harness's tools name held first."""
        await self._opened()
        return await self.held.table(kind)

    async def row(self, row_id: str) -> Row | None:
        """One row by its identifier, standing or removed."""
        return await self.held.row(row_id)

    def __getattr__(self, name: str) -> Any:
        """Every other member, the fake's own."""
        return getattr(self.held, name)


def open_tables(*declarations: ToolDefinition, registry: ToolRegistry | None = None) -> OpenTables:
    """Tables open to anyone, for a stage built to test something other than the check.

    Args:
        declarations: Declarations whose kinds it holds, beside the hub's own.
        registry: A registry whose tools' kinds it holds, read at each read of the tables.

    Returns:
        The store.
    """
    return OpenTables(declarations, registry=registry)
