"""The check, run first, decides, reading each call's kind's rows (ADR-0418 §10:2).

Every call the authorizer checks gets one outcome per one it runs for, recorded whole on its
verdict (ADR-0379 §3:2), read of the row ``read_row`` gives on the call's kind and mapped
onto ADR-0379 §3:1's outcomes by ADR-0418 §6's table, and the outcome decides as ADR-0379
§3:3's table rules on every path the check reaches: an ordinary call, the call a
``request_approval`` asks about, a ticket's call (for its tapper at ``confirmed``, §6:9 read
inside the built check), and a ``text`` call into a connection that is not one of the
work's inputs' (ADR-0367 §4:7); a text into the input's place stays outside the check. A
read of the tables that fails, and a check that raises, each leave the call not done. A
call allowed resting on a speaker's own row carries it, and its ruling names it (§6:15).
A call its sorting cannot read is a broken call, not done before any table is read
(ADR-0423 §3:2, §3:3). ``request_approval`` is never checked on its own kinds (§4:2).
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from sight_support import SIGHT, holder
from structlog.testing import capture_logs
from test_authorizer import _DIAGNOSED, _call, _diagnosed_clock, _episode, _Ids, _now, _round, _tool

from ai_assistant.core.diagnostics import diagnosed_activation
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    SOLE_KIND,
    ActionRequest,
    ActivationEffect,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    CallCheck,
    CallCheckKind,
    CallKind,
    CheckedFor,
    CheckOutcome,
    CheckOutcomeKind,
    CheckRun,
    DiagnosticKind,
    DiagnosticSource,
    KindTable,
    PeopleSet,
    PermissionOutcome,
    PermissionRuling,
    PlanningRound,
    ProposedCall,
    RecordHome,
    RequestedCall,
    RiskLevel,
    Row,
    RowChange,
    StartingTable,
    Sureness,
    ToolDefinition,
    Unknown,
    converted_score,
    reach_score,
)
from ai_assistant.orchestration import authorizer
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL, AskedFrom
from ai_assistant.orchestration.authorizer import (
    AuthorizingStage,
    CallToAuthorize,
    RoundAuthorization,
    RoundMessage,
    RoundToAuthorize,
    Verdict,
    WorkingRecord,
)
from ai_assistant.orchestration.call_kinds import BROKEN_CALL
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.permission_check import CheckSubject
from ai_assistant.orchestration.remembering import REMEMBER_CANDIDATE
from ai_assistant.permissions.starting_tables import starting_tables
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeActionPolicy,
    FakeAuditTrail,
    FakeDiagnosticSink,
    FakeEgressBinder,
    FakeMemoryStore,
    FakePermissionTableStore,
    FakePlanStore,
    FakeStoryStore,
    FakeToolRegistry,
)
from ai_assistant.testing.parties import tap_read_as
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps
from ai_assistant.tools.send_email import EMAIL, FROM_THE_PERSONS_ACCOUNT

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from ai_assistant.core.protocols import ActionPolicy, PermissionTableStore

_AT: Final = datetime(2026, 10, 11, 12, 0, tzinfo=UTC)
_NORMAL: Final = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL)
_OWNER: Final = CheckSubject(runs=(_NORMAL,))
_INPUT: Final = "place:chat"
_LINE: Final = "telegram:line"

#: A look-up and a booking, each one kind (ADR-0423 §3:4).
_LOOKUP: Final = _tool("lookup", kinds=(SOLE_KIND,))
_BOOK: Final = _tool("book", kinds=(SOLE_KIND,))
_LOOKUP_KIND: Final = CallKind(capability="lookup", name=SOLE_KIND)
_BOOK_KIND: Final = CallKind(capability="book", name=SOLE_KIND)

#: The look-up's table is anyone; the booking's normal; and every kind ``text`` and an email
#: name, as the starting values give them (ADR-0418 §3's table).
_STARTING: Final = (
    StartingTable(kind=_LOOKUP_KIND, default_threshold=Sureness.WEAK, unknown_may=True),
    StartingTable(kind=_BOOK_KIND, default_threshold=Sureness.NORMAL, unknown_may=False),
    *starting_tables((TEXT_CALL, EMAIL)),
)


async def _tables(*more: StartingTable) -> FakePermissionTableStore:
    """A table store holding :data:`_STARTING` and ``more``, as a hub's start writes it."""
    store = FakePermissionTableStore(now=_now)
    await store.write_starting_tables((*_STARTING, *more))
    return store


def _outcome(kind: CheckOutcomeKind, **carried: Any) -> CheckOutcome:
    return CheckOutcome(kind=kind, **carried)


def _ran(*runs: tuple[CheckedFor, CheckOutcome]) -> CallCheck:
    return CallCheck(
        kind=CallCheckKind.CHECKED,
        runs=tuple(CheckRun(checked_for=who, outcome=outcome) for who, outcome in runs),
    )


_NO_ROW: Final = _outcome(CheckOutcomeKind.ALLOWED_ON_NO_LINE)
_NOT_GRANTED: Final = _outcome(CheckOutcomeKind.NOT_DONE_NO_GRANT)


class _Hub:
    """The stage over fakes, with the table store ``tables`` or none.

    The trail resolves a row's name in the same table store (ADR-0418 §6:15).
    """

    def __init__(
        self,
        *tools: ToolDefinition,
        tables: PermissionTableStore | None = None,
        binder: FakeEgressBinder | None = None,
        diagnostics: FakeDiagnosticSink | None = None,
        policy: ActionPolicy | None = None,
    ) -> None:
        self.trail = FakeAuditTrail(now=_now, tables=tables)
        self.memory = FakeMemoryStore(now=_now)
        self.plans = FakePlanStore()
        self.stage = AuthorizingStage(
            stores=holder(stories=FakeStoryStore(now=_now), memory=self.memory, plans=self.plans),
            registry=FakeToolRegistry(tools or (_LOOKUP, _BOOK)),
            policy=FakeActionPolicy() if policy is None else policy,
            trail=self.trail,
            binder=binder,
            tables=tables,
            now=_now,
            new_decision_id=_Ids("decision"),
            new_effect_id=_Ids("effect"),
            diagnostics=diagnostics,
        )

    async def authorize(self, given: RoundToAuthorize) -> RoundAuthorization:
        episode = _episode()
        if await self.memory.get(episode.id) is None:
            await self.memory.add(episode)
        return await self.stage.authorize(given, sight=SIGHT)


async def _own_row(
    tables: FakePermissionTableStore, kind: CallKind, threshold: Sureness | None = None
) -> str:
    """The owner's own row on ``kind``, made in the store, at ``threshold`` where given."""
    added = await tables.add_row(kind, OWNER_PERSON_ID, by=OWNER_PERSON_ID)
    (row,) = added.made
    if threshold is None or threshold is row.threshold:
        return row.id
    changed = await tables.set_threshold(kind, OWNER_PERSON_ID, threshold, by=OWNER_PERSON_ID)
    (made,) = changed.made
    return made.id


def _two_calls(subject: CheckSubject = _OWNER, person: str | None = None) -> RoundToAuthorize:
    return replace(
        _round(_call("c1", "lookup", q="trains to Lyon"), _call("c2", "book", q="a table")),
        check_for=subject,
        person=person,
    )


def _at(level: Sureness) -> CheckSubject:
    return CheckSubject(runs=(CheckedFor.for_person(OWNER_PERSON_ID, level),))


#: Every reason the check gives, which planning or the record may show: none names a row,
#: a line or a threshold (ADR-0367 §3:7).
_REASONS: Final = (
    authorizer._NOT_GRANTED,
    authorizer._CHECK_UNREAD,
    authorizer._CHECK_FAILED,
    authorizer._NO_ONE_ASKED,
    authorizer._NOT_SURE_ENOUGH,
    authorizer._NOT_ASKABLE,
    authorizer._MESSAGE_NOT_ASKED,
    authorizer._TAPPED_SHORT,
    authorizer._ASKED_UNREAD,
    BROKEN_CALL,
)


def test_no_reason_names_a_row_or_a_threshold() -> None:
    """ADR-0367 §3:7: a model is told a call's outcome and never the rows behind it."""
    for reason in _REASONS:
        words = reason.lower().split()
        assert "line" not in words, reason
        assert "row" not in words, reason
        assert all(level.value not in words for level in Sureness), reason


# --- rows decide --------------------------------------------------------------------------


async def test_the_owner_at_normal_is_allowed_on_no_row_and_the_check_is_recorded() -> None:
    """§10:2: the owner reads the default row, meets it, and is allowed on no row; nothing
    rests on a row, and the policy names none."""
    hub = _Hub(tables=await _tables())

    decided = await hub.authorize(_two_calls())

    assert [one.check for one in decided.verdicts] == [
        _ran((_NORMAL, _NO_ROW)),
        _ran((_NORMAL, _NO_ROW)),
    ]
    assert {one.verdict for one in decided.verdicts} == {Verdict.ALLOWED}
    assert all(one.call.request.rests_on is None for one in decided.allowed)
    assert all(one.call.decision.ruling.authorised_by is None for one in decided.allowed)


async def test_a_kind_with_no_rows_leaves_its_call_not_done_asking_no_one() -> None:
    """ADR-0415 §3:5: a kind with no rows is one nobody may call; the policy is never asked
    (ADR-0367 §4:2), and the call beside it runs."""
    tables = await _tables()
    await tables.set_default_rows(_BOOK_KIND, None, unknown_may=False, by=OWNER_PERSON_ID)
    hub = _Hub(tables=tables)

    decided = await hub.authorize(_two_calls())

    lookup, book = decided.verdicts
    assert lookup.verdict is Verdict.ALLOWED
    assert book.check == _ran((_NORMAL, _NOT_GRANTED))
    assert (book.verdict, book.reason, book.decision_id) == (
        Verdict.NOT_DONE,
        authorizer._NOT_GRANTED,
        None,
    )
    assert [one.tool.capability for one in await hub.trail.export()] == ["lookup"]


async def test_a_kind_not_held_and_a_declaration_naming_no_kind_are_not_done() -> None:
    """ADR-0418 §4:3: a declaration that names no kind has no table, and nor does a kind the
    store does not hold; either way no row is read, and nobody may make the call."""
    bare = _BOOK.model_copy(update={"kinds": None})
    for hub in (
        _Hub(_LOOKUP, _BOOK, tables=FakePermissionTableStore(now=_now)),
        _Hub(_LOOKUP, bare, tables=await _tables()),
    ):
        decided = await hub.authorize(_two_calls())

        _, book = decided.verdicts
        assert book.check == _ran((_NORMAL, _NOT_GRANTED))
        assert (book.verdict, book.reason) == (Verdict.NOT_DONE, authorizer._NOT_GRANTED)


# --- a broken call (ADR-0423 §3:2, §3:3) ------------------------------------------------------


class _Held:
    """A table store over a :class:`FakePermissionTableStore`, ``held``, every member its."""

    def __init__(self) -> None:
        self.held = FakePermissionTableStore(now=_now)

    async def tables(self) -> tuple[KindTable, ...]:
        return await self.held.tables()

    async def table(self, kind: CallKind) -> KindTable | None:
        return await self.held.table(kind)

    async def row(self, row_id: str) -> Row | None:
        return await self.held.row(row_id)

    async def history(self, kind: CallKind) -> tuple[Row, ...]:
        return await self.held.history(kind)

    async def write_starting_tables(self, tables: Sequence[StartingTable]) -> tuple[CallKind, ...]:
        return await self.held.write_starting_tables(tables)

    async def add_row(self, kind: CallKind, speaker: str | Unknown, *, by: str) -> RowChange:
        return await self.held.add_row(kind, speaker, by=by)

    async def set_threshold(
        self, kind: CallKind, speaker: str | Unknown, threshold: Sureness, *, by: str
    ) -> RowChange:
        return await self.held.set_threshold(kind, speaker, threshold, by=by)

    async def remove_row(self, kind: CallKind, speaker: str | Unknown, *, by: str) -> RowChange:
        return await self.held.remove_row(kind, speaker, by=by)

    async def set_default_rows(
        self, kind: CallKind, default_threshold: Sureness | None, *, unknown_may: bool, by: str
    ) -> RowChange:
        return await self.held.set_default_rows(
            kind, default_threshold, unknown_may=unknown_may, by=by
        )


class _Unread(_Held):
    """A table store counting each read of the tables, which a test asserts none of.

    Counted rather than raised: the authorizer reads a failed read as tables unread, so a
    raise would be caught and the read go unseen.
    """

    def __init__(self) -> None:
        super().__init__()
        self.reads = 0

    async def tables(self) -> tuple[KindTable, ...]:
        self.reads += 1
        return await super().tables()


@pytest.mark.parametrize(
    "tool",
    [
        # Several kinds, and no sorting beside its declaration.
        _tool("lookup", kinds=("near", "far")),
        # A sorting that gives a kind the declaration does not name: ``with_confirm``.
        REMEMBER_CANDIDATE.model_copy(update={"kinds": ("without_confirm",)}),
    ],
    ids=["unsortable", "an-undeclared-kind"],
)
async def test_a_broken_call_is_not_done_by_its_tools_own_checks_reading_no_table(
    tool: ToolDefinition,
) -> None:
    """ADR-0423 §3:2, §3:3: not done as a call its tool's own checks stop (ADR-0364 §6:2),
    no ruling sought, no decision recorded, no table read, and nothing run."""
    unread = _Unread()
    hub = _Hub(tool, tables=unread)
    name = str(tool.capability)
    arguments: dict[str, Any] = (
        {"fact": "likes window seats", "why": "travel", "rests_on_this_stimulus": True}
        | {"confirm": True}
        if name == "remember_fact"
        else {"q": "x"}
    )

    decided = await hub.authorize(replace(_round(_call("c1", name, **arguments)), check_for=_OWNER))

    (verdict,) = decided.verdicts
    assert (verdict.verdict, verdict.reason, verdict.tool_check) == (
        Verdict.NOT_DONE,
        BROKEN_CALL,
        True,
    )
    assert (verdict.decision_id, verdict.check) == (None, None)
    assert decided.allowed == ()
    assert await hub.trail.export() == []
    assert unread.reads == 0


async def test_a_broken_call_asked_about_comes_back_as_the_direct_call_does() -> None:
    """ADR-0423 §3:2: a ``request_approval`` whose call is broken is not asked about, and
    not done as a call its tool's own checks stop, as the same call made directly is; no
    table is read for it."""
    remember = REMEMBER_CANDIDATE.model_copy(update={"kinds": ("without_confirm",)})
    unread = _Unread()
    hub = _Hub(remember, REQUEST_APPROVAL, tables=unread)
    nested = {
        "fact": "likes window seats",
        "why": "travel",
        "rests_on_this_stimulus": True,
        "confirm": True,
    }
    asking = _call(
        "ask-1",
        "request_approval",
        call={"tool": "remember_fact", "arguments": nested},
        why="Asked.",
    )

    decided = await hub.authorize(replace(_round(asking), check_for=_OWNER))

    (verdict,) = decided.verdicts
    assert (verdict.verdict, verdict.tool_check) == (Verdict.NOT_DONE, True)
    assert verdict.reason is not None
    assert BROKEN_CALL in verdict.reason
    assert decided.allowed == ()
    assert unread.reads == 0


async def test_a_text_whose_audience_was_not_looked_up_is_broken() -> None:
    """ADR-0423 §3:2, ADR-0418 §4:8: a text into a place no reply goes into and no
    requester owns, whose audience could not be looked up, is sorted into no kind: not
    sent, as a call its tool's own checks stop, and no table is read."""
    unread = _Unread()
    hub = _Hub(tables=unread)

    decided = await hub.authorize(_texts(_LINE, audience=None))

    (into_line,) = decided.call_messages
    assert (into_line.allowed, into_line.reason, into_line.tool_check) == (
        False,
        BROKEN_CALL,
        True,
    )
    assert into_line.check is None
    assert unread.reads == 0


# --- a change bears on the calls checked after it --------------------------------------------


class _Between(_Held):
    """A table store that runs the owner's act after the round's first read, before the next.

    Each read is counted, so a test sees the check read the tables for each call's check.
    """

    def __init__(self, act: Callable[[FakePermissionTableStore], Awaitable[object]]) -> None:
        super().__init__()
        self._act = act
        self.reads = 0

    async def tables(self) -> tuple[KindTable, ...]:
        self.reads += 1
        if self.reads == 2:  # the first call is checked; the owner acts before the second
            await self._act(self.held)
        return await self.held.tables()


async def test_a_row_removed_between_two_calls_of_a_round_decides_the_later_call() -> None:
    """A change bears on the calls checked after it, in the same round; the call checked
    before it is decided as it was."""

    async def act(store: FakePermissionTableStore) -> None:
        await store.set_default_rows(_BOOK_KIND, None, unknown_may=False, by=OWNER_PERSON_ID)

    tables = _Between(act)
    await tables.write_starting_tables(_STARTING)
    decided = await _Hub(tables=tables).authorize(_two_calls())

    lookup, book = decided.verdicts
    assert (lookup.verdict, lookup.check) == (Verdict.ALLOWED, _ran((_NORMAL, _NO_ROW)))
    assert (book.verdict, book.check) == (Verdict.NOT_DONE, _ran((_NORMAL, _NOT_GRANTED)))
    assert tables.reads == 2


async def test_a_read_that_fails_mid_round_leaves_the_rest_of_the_round_not_done() -> None:
    """A read that fails after one that did not: the call before it is decided by its
    outcome, it and every later call are not done, logged once, and no further read is
    made."""

    async def act(store: FakePermissionTableStore) -> None:
        store.fail_next()

    tables = _Between(act)
    await tables.write_starting_tables(_STARTING)
    three = replace(
        _round(
            _call("c1", "lookup", q="trains to Lyon"),
            _call("c2", "book", q="a table"),
            _call("c3", "lookup", q="trains to Nice"),
        ),
        check_for=_OWNER,
    )

    with capture_logs() as logs:
        decided = await _Hub(tables=tables).authorize(three)

    unread = CallCheck(kind=CallCheckKind.LINES_UNREAD)
    assert [one.check for one in decided.verdicts] == [_ran((_NORMAL, _NO_ROW)), unread, unread]
    assert [(one.verdict, one.reason) for one in decided.verdicts[1:]] == [
        (Verdict.NOT_DONE, authorizer._CHECK_UNREAD),
        (Verdict.NOT_DONE, authorizer._CHECK_UNREAD),
    ]
    assert tables.reads == 2
    assert [one["reason"] for one in logs if one["event"] == "permission_check_unrun"] == [
        "tables_unread"
    ]


async def test_tables_that_cannot_be_read_leave_every_call_not_done() -> None:
    """ADR-0379 §3:2 recorded, and failing closed: nothing is ruled on or handed on."""
    tables = await _tables()
    tables.fail_next()
    hub = _Hub(tables=tables)

    decided = await hub.authorize(_two_calls())

    unread = CallCheck(kind=CallCheckKind.LINES_UNREAD)
    assert [one.check for one in decided.verdicts] == [unread, unread]
    assert {one.verdict for one in decided.verdicts} == {Verdict.NOT_DONE}
    assert decided.allowed == ()
    assert await hub.trail.export() == []


async def test_a_check_that_raises_leaves_its_call_not_done(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Recorded as failed, logged in codes, and failing closed."""

    def raising(*args: object, **kwargs: object) -> CallCheck:
        del args, kwargs
        msg = "a defect in the check"
        raise RuntimeError(msg)

    monkeypatch.setattr(authorizer, "checked", raising)

    with capture_logs() as logs:
        decided = await _Hub(tables=await _tables()).authorize(_two_calls())

    failed = CallCheck(kind=CallCheckKind.FAILED)
    assert [one.check for one in decided.verdicts] == [failed, failed]
    assert [(one.verdict, one.reason) for one in decided.verdicts] == [
        (Verdict.NOT_DONE, authorizer._CHECK_FAILED),
        (Verdict.NOT_DONE, authorizer._CHECK_FAILED),
    ]
    assert [one["reason"] for one in logs if one["event"] == "permission_check_failed"] == [
        "defect",
        "defect",
    ]


async def test_with_no_table_store_wired_nothing_is_checked() -> None:
    """No store, no check: every verdict carries none, a stage built to test other checks."""
    decided = await _Hub().authorize(_two_calls())
    assert [one.check for one in decided.verdicts] == [None, None]


async def test_a_call_refused_before_the_check_carries_none() -> None:
    """Selection runs first (ADR-0306 §4:10): a call no tool takes never reaches the check."""
    hub = _Hub(tables=await _tables())
    decided = await hub.authorize(replace(_round(_call("c1", "fly", q="x")), check_for=_OWNER))

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.NOT_DONE
    assert verdict.check is None


async def test_the_diagnostic_record_notes_the_check_in_codes() -> None:
    """ADR-0314 §4: each check a call reached, the check's included, its outcome a code."""
    sink = FakeDiagnosticSink()
    hub = _Hub(tables=await _tables(), diagnostics=sink)

    with diagnosed_activation(_DIAGNOSED, clock=_diagnosed_clock):
        await hub.authorize(replace(_round(_call("c1", "lookup", q="x")), check_for=_OWNER))

    (entry,) = sink.of(DiagnosticSource.AUTHORIZING, DiagnosticKind.RETURNED)
    (call,) = entry.model_dump(mode="json")["body"]["calls"]
    assert [one["check"] for one in call["checks"]] == ["selection", "check", "policy", "stand_in"]
    assert call["checks"][1] == {"check": "check", "verdict": "allowed_on_no_line", "reason": None}


# --- whom it reads a row for, and a call needing a yes ------------------------------------


async def test_an_unidentified_sender_reads_unknowns_row_alone() -> None:
    """§10:2: a member of anyone is Unknown: it meets the look-up's Unknown's row, and reads
    no row on the booking, where Unknown may not."""
    anyone = CheckSubject(runs=(CheckedFor.anyone(),))
    hub = _Hub(tables=await _tables())

    decided = await hub.authorize(_two_calls(anyone))

    lookup, book = decided.verdicts
    assert lookup.check == _ran((CheckedFor.anyone(), _NO_ROW))
    assert lookup.verdict is Verdict.ALLOWED
    assert book.check == _ran((CheckedFor.anyone(), _NOT_GRANTED))
    assert (book.verdict, book.reason) == (Verdict.NOT_DONE, authorizer._NOT_GRANTED)


async def test_a_person_at_none_is_read_as_unknown_and_at_strong_as_normal() -> None:
    """§10:2: the owner at none reads Unknown's row, as anyone does; at strong, the
    booking's normal row is met."""
    at_none = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NONE)
    at_strong = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.STRONG)
    hub = _Hub(tables=await _tables())

    none = await hub.authorize(_two_calls(CheckSubject(runs=(at_none,))))
    strong = await hub.authorize(_two_calls(CheckSubject(runs=(at_strong,))))

    assert [one.check for one in none.verdicts] == [
        _ran((at_none, _NO_ROW)),
        _ran((at_none, _NOT_GRANTED)),
    ]
    assert [one.check for one in strong.verdicts] == [
        _ran((at_strong, _NO_ROW)),
        _ran((at_strong, _NO_ROW)),
    ]


async def test_several_senders_are_each_checked_and_done_only_where_every_one_is() -> None:
    """ADR-0368 §7:3: the owner at normal and an unidentified sender, each read so."""
    several = CheckSubject(runs=(_NORMAL, CheckedFor.anyone()))
    hub = _Hub(tables=await _tables())

    decided = await hub.authorize(_two_calls(several))

    lookup, book = decided.verdicts
    assert lookup.verdict is Verdict.ALLOWED
    assert book.check == _ran((_NORMAL, _NO_ROW), (CheckedFor.anyone(), _NOT_GRANTED))
    assert book.verdict is Verdict.NOT_DONE


async def test_a_round_handed_no_subject_reads_no_row() -> None:
    """ADR-0368 §7:5, §10:2: a round that names no one reads no row, and fails closed."""
    hub = _Hub(tables=await _tables())
    decided = await hub.authorize(_round(_call("c1", "lookup", q="x")))

    (verdict,) = decided.verdicts
    assert verdict.check == _ran((CheckedFor.no_one(), _NOT_GRANTED))
    assert (verdict.verdict, verdict.reason) == (Verdict.NOT_DONE, authorizer._NOT_GRANTED)


async def test_a_shortfall_in_the_persons_work_needs_them() -> None:
    """ADR-0367 §5:3, ADR-0361 §2:4: the owner's work at weak falls short of the booking's
    normal row: it needs the person's yes, ruled as every call is, and runs nothing."""
    hub = _Hub(tables=await _tables())

    decided = await hub.authorize(_two_calls(_at(Sureness.WEAK), person=OWNER_PERSON_ID))

    lookup, book = decided.verdicts
    assert lookup.verdict is Verdict.ALLOWED
    shortfall = _outcome(CheckOutcomeKind.NEEDS_YES_SHORTFALL, bar=Sureness.NORMAL)
    weak = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.WEAK)
    assert book.check == _ran((weak, shortfall))
    assert (book.verdict, book.reason) == (Verdict.NEEDS_YOU, authorizer._NOT_SURE_ENOUGH)
    assert book.decision_id is not None
    assert [str(one.call.request.tool.capability) for one in decided.allowed] == ["lookup"]


async def test_a_row_at_confirmed_is_a_shortfall_at_confirmed() -> None:
    """§10:2: ``CheckOutcome.bar`` admits ``confirmed``, a row's threshold: the owner at
    normal falls short of their own row at confirmed, and is asked."""
    tables = await _tables()
    await _own_row(tables, _BOOK_KIND, Sureness.CONFIRMED)
    hub = _Hub(tables=tables)

    decided = await hub.authorize(_two_calls(person=OWNER_PERSON_ID))

    _, book = decided.verdicts
    shortfall = _outcome(CheckOutcomeKind.NEEDS_YES_SHORTFALL, bar=Sureness.CONFIRMED)
    assert book.check == _ran((_NORMAL, shortfall))
    assert book.verdict is Verdict.NEEDS_YOU


async def test_a_shortfall_in_a_work_that_is_no_persons_asks_no_one() -> None:
    """ADR-0368 §7:4: no person's work, no card."""
    hub = _Hub(tables=await _tables())

    decided = await hub.authorize(_two_calls(_at(Sureness.WEAK)))

    _, book = decided.verdicts
    assert (book.verdict, book.reason) == (Verdict.NOT_DONE, authorizer._NO_ONE_ASKED)


async def test_a_policy_deny_still_refuses_a_call_the_check_has_need_a_yes() -> None:
    """ADR-0367 §4:5: a check never turns the policy's deny into anything else."""
    hub = _Hub(tables=await _tables(), policy=FakeActionPolicy(deny_at=RiskLevel.LOW))

    decided = await hub.authorize(_two_calls(_at(Sureness.WEAK), person=OWNER_PERSON_ID))

    _, book = decided.verdicts
    assert (book.verdict, book.reason) == (Verdict.NOT_DONE, authorizer._DENIED)


# --- a speaker's own row: the row the call rests on -----------------------------------------


async def test_an_allowed_call_rests_on_the_owners_own_row_and_its_ruling_names_it() -> None:
    """ADR-0418 §6:14, §6:15: the request carries the row, the policy names it, the trail
    records it and its name resolves to the row; the default row is never named."""
    tables = await _tables()
    row = await _own_row(tables, _BOOK_KIND, Sureness.WEAK)
    hub = _Hub(tables=tables)

    decided = await hub.authorize(_two_calls(_at(Sureness.WEAK), person=OWNER_PERSON_ID))

    lookup, book = decided.verdicts
    weak = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.WEAK)
    assert lookup.check == _ran((weak, _NO_ROW))
    resting = _outcome(CheckOutcomeKind.ALLOWED_ON_MADE_GRANT, line=row)
    assert book.check == _ran((weak, resting))
    assert book.verdict is Verdict.ALLOWED
    held = {str(one.call.request.tool.capability): one.call for one in decided.allowed}
    assert held["book"].request.rests_on == row
    assert held["lookup"].request.rests_on is None
    assert held["book"].decision.ruling.authorised_by == row
    assert held["lookup"].decision.ruling.authorised_by is None
    kept = await tables.row(row)
    assert kept is not None
    assert (kept.kind, kept.subject) == (_BOOK_KIND, OWNER_PERSON_ID)


# --- an email ---------------------------------------------------------------------------------


def _email_round() -> RoundToAuthorize:
    arguments = {
        "from": FROM_THE_PERSONS_ACCOUNT,
        "to": ["anna@example.com"],
        "subject": "Lunch",
        "words": "One o'clock?",
    }
    return replace(_round(_call("c1", "send_email", **arguments)), check_for=_OWNER)


def _bound_email_hub(tables: FakePermissionTableStore) -> _Hub:
    binder = FakeEgressBinder()
    binder.register_egress(EMAIL, reference="conn-a", identity="me@example.com")
    return _Hub(EMAIL, tables=tables, binder=binder)


async def test_an_email_needs_the_persons_yes_at_its_kinds_confirmed_row() -> None:
    """ADR-0415 §5:1, §5:9: an email's default row starts at confirmed, so the owner at
    normal falls short of it and is asked: the register's rule, as a row."""
    hub = _bound_email_hub(await _tables())

    decided = await hub.authorize(replace(_email_round(), person=OWNER_PERSON_ID))

    (verdict,) = decided.verdicts
    shortfall = _outcome(CheckOutcomeKind.NEEDS_YES_SHORTFALL, bar=Sureness.CONFIRMED)
    assert verdict.check == _ran((_NORMAL, shortfall))
    assert (verdict.verdict, verdict.reason) == (Verdict.NEEDS_YOU, authorizer._NOT_SURE_ENOUGH)
    assert decided.allowed == ()


async def test_an_email_on_the_owners_own_row_at_normal_runs() -> None:
    """ADR-0415 §6:7: a row the owner lowered for themselves is what is read, so the email
    the register once always asked about runs, resting on that row."""
    tables = await _tables()
    email = CallKind(capability="send_email", name=SOLE_KIND)
    row = await _own_row(tables, email, Sureness.NORMAL)
    hub = _bound_email_hub(tables)

    decided = await hub.authorize(replace(_email_round(), person=OWNER_PERSON_ID))

    (verdict,) = decided.verdicts
    assert verdict.check == _ran(
        (_NORMAL, _outcome(CheckOutcomeKind.ALLOWED_ON_MADE_GRANT, line=row))
    )
    assert verdict.verdict is Verdict.ALLOWED
    (ran,) = decided.allowed
    assert ran.call.decision.ruling.authorised_by == row


# --- a text call (ADR-0367 §4:7, ADR-0418 §4:8) --------------------------------------------


_OWNERS: Final = PeopleSet.owner()


def _texts(
    *places: str,
    subject: CheckSubject = _OWNER,
    person: str | None = None,
    audience: PeopleSet | None = _OWNERS,
) -> RoundToAuthorize:
    calls = tuple(
        ProposedCall(call_id=f"t{number}", name="send_text", arguments={"words": "hello"})
        for number, _ in enumerate(places, 1)
    )
    return RoundToAuthorize(
        activation_id="act-1",
        round=PlanningRound(id="round:1", recorded_at=_AT, calls=calls, score=reach_score(None)),
        working=WorkingRecord(),
        input_place=_INPUT,
        call_messages=tuple(
            RoundMessage("hello", place, f"t{number}", audience=audience)
            for number, place in enumerate(places, 1)
        ),
        shown_places=(_LINE,),
        check_for=subject,
        person=person,
    )


async def test_a_text_into_the_inputs_place_stays_outside_and_another_is_decided() -> None:
    """§4:7: into the input's place, outside the check; into another connection, checked
    under its kind, and a kind with no rows refuses it."""
    tables = await _tables()
    household = CallKind(capability="send_text", name="to_household")
    await tables.set_default_rows(household, None, unknown_may=False, by=OWNER_PERSON_ID)
    hub = _Hub(tables=tables)

    decided = await hub.authorize(_texts(_INPUT, _LINE))

    into_input, into_line = decided.call_messages
    assert into_input.check == CallCheck(kind=CallCheckKind.OUTSIDE)
    assert into_line.check == _ran((_NORMAL, _NOT_GRANTED))
    assert (into_input.allowed, into_line.allowed) == (True, False)
    assert (into_line.reason, into_line.effect_id) == (authorizer._NOT_GRANTED, None)


async def test_a_text_to_a_contact_reads_its_own_kinds_rows() -> None:
    """§4:8: a place whose audience is anyone is ``to_contact``, at normal: the owner at
    normal sends it, and at weak falls short of it."""
    hub = _Hub(tables=await _tables())
    to_anyone = _texts(_LINE, audience=PeopleSet.anyone(), person=OWNER_PERSON_ID)

    normal = await hub.authorize(to_anyone)
    weak = await hub.authorize(replace(to_anyone, check_for=_at(Sureness.WEAK)))

    (sent,) = normal.call_messages
    assert sent.allowed
    (held,) = weak.call_messages
    weak_owner = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.WEAK)
    shortfall = _outcome(CheckOutcomeKind.NEEDS_YES_SHORTFALL, bar=Sureness.NORMAL)
    assert held.check == _ran((weak_owner, shortfall))
    assert not held.allowed


@pytest.mark.parametrize(
    ("person", "cards", "needs_you", "reason"),
    [
        (OWNER_PERSON_ID, frozenset({_LINE}), True, authorizer._NOT_SURE_ENOUGH),
        (OWNER_PERSON_ID, frozenset(), False, authorizer._TEXT_NOT_ASKED_THERE),
        (None, frozenset({_LINE}), False, authorizer._NO_ONE_ASKED),
    ],
    ids=["a person's work", "a place no card names", "no person's work"],
)
async def test_a_text_needing_a_yes_needs_the_person(
    person: str | None, cards: frozenset[str], needs_you: bool, reason: str
) -> None:
    """ADR-0408 §2:1: a text the check has need a yes runs nothing and needs the person, as
    any call does; not where no card can name its place (§3:6), and in a work that is no
    person's no one is asked (§2:4)."""
    hub = _Hub(tables=await _tables())

    decided = await hub.authorize(
        replace(
            _texts(_LINE, audience=PeopleSet.anyone(), subject=_at(Sureness.WEAK), person=person),
            card_places=cards,
        )
    )

    (into_line,) = decided.call_messages
    assert (into_line.allowed, into_line.needs_you, into_line.reason) == (False, needs_you, reason)
    assert into_line.effect_id is None


async def test_the_rounds_own_message_is_no_call_and_carries_no_check() -> None:
    hub = _Hub(tables=await _tables())
    decided = await hub.authorize(
        replace(_round(message=RoundMessage("hi", _INPUT)), check_for=_OWNER)
    )
    assert decided.message is not None
    assert decided.message.check is None


async def test_a_text_into_an_absorbed_inputs_place_stays_outside() -> None:
    """§4:7: a place any of the work's own inputs came from, an absorbed one's included,
    though it is neither the trigger's place nor a taken input's."""
    tables = await _tables()
    await tables.set_default_rows(
        CallKind(capability="send_text", name="reply"), None, unknown_may=False, by=OWNER_PERSON_ID
    )
    hub = _Hub(tables=tables)

    decided = await hub.authorize(replace(_texts(_LINE), input_places=(_INPUT, _LINE)))

    (into_line,) = decided.call_messages
    assert into_line.check == CallCheck(kind=CallCheckKind.OUTSIDE)
    assert into_line.allowed


# --- ADR-0382: an approval's work, where its request was asked --------------------------------

#: Where an approval's request was asked, and a second place the asking work's inputs came
#: from: each a conversation of the hub chat, each on the approval's work's place list.
_ASKED: Final = "conversation:asked"
_ALSO_ASKED: Final = "conversation:also-asked"
_THE_APPROVALS: Final = "approvals:approvals"


def _approvals_texts(
    *places: str, asked: AskedFrom | None, listed: tuple[str, ...] = (_ASKED, _LINE)
) -> RoundToAuthorize:
    """An approval's work's round, a ``send_text`` into each of ``places``, as the phases
    build it: its place list, its own input's place the approvals', the person its request
    is for, each place's audience the owner's, and the check run for no one (ADR-0368 §7's
    table)."""
    calls = tuple(
        ProposedCall(call_id=f"t{number}", name="send_text", arguments={"words": "booked"})
        for number, _ in enumerate(places, 1)
    )
    return RoundToAuthorize(
        activation_id="act-approval",
        round=PlanningRound(id="round:1", recorded_at=_AT, calls=calls, score=reach_score(None)),
        working=WorkingRecord(),
        call_messages=tuple(
            RoundMessage("booked", place, f"t{number}", audience=_OWNERS)
            for number, place in enumerate(places, 1)
        ),
        places=listed,
        person=OWNER_PERSON_ID,
        input_places=(_THE_APPROVALS,),
        asked_from=asked,
    )


_NO_ONE_NO_ROW: Final = _ran((CheckedFor.no_one(), _NOT_GRANTED))


async def test_an_approvals_text_where_its_request_was_asked_stays_outside() -> None:
    """ADR-0382 §2:1, §3:3: into the place its request was asked from, outside the check
    and sent; into the line's chat, on its place list too but where the request was not
    asked, checked for no one and not done."""
    hub = _Hub(tables=await _tables())

    with capture_logs() as logs:
        decided = await hub.authorize(
            _approvals_texts(_ASKED, _LINE, asked=AskedFrom(places=(_ASKED,)))
        )

    told, elsewhere = decided.call_messages
    assert told.check == CallCheck(kind=CallCheckKind.OUTSIDE)
    assert told.allowed
    assert told.effect_id is not None
    assert elsewhere.check == _NO_ONE_NO_ROW
    assert (elsewhere.allowed, elsewhere.reason) == (False, authorizer._NOT_GRANTED)
    assert [one["event"] for one in logs].count("approval_outcome_outside") == 1


async def test_without_the_asking_places_the_same_text_is_not_done() -> None:
    """ADR-0368 §7:5 as it stood: the place it was asked from is not one of the approval's
    work's own inputs' places, so without §2:1 the text passes the check, for no one."""
    hub = _Hub(tables=await _tables())

    decided = await hub.authorize(_approvals_texts(_ASKED, asked=None))

    (told,) = decided.call_messages
    assert told.check == _NO_ONE_NO_ROW
    assert (told.allowed, told.reason) == (False, authorizer._NOT_GRANTED)


async def test_several_asking_places_each_stay_outside_alike() -> None:
    """ADR-0382 §4:1: none is preferred; each on the place list is sent."""
    hub = _Hub(tables=await _tables())

    decided = await hub.authorize(
        _approvals_texts(
            _ASKED,
            _ALSO_ASKED,
            asked=AskedFrom(places=(_ASKED, _ALSO_ASKED)),
            listed=(_ASKED, _ALSO_ASKED, _LINE),
        ),
    )

    assert [(one.check, one.allowed) for one in decided.call_messages] == [
        (CallCheck(kind=CallCheckKind.OUTSIDE), True),
        (CallCheck(kind=CallCheckKind.OUTSIDE), True),
    ]


async def test_an_asking_place_off_the_place_list_stays_refused_by_its_place() -> None:
    """ADR-0382 §2:3: §2:1 widens no place; one off the list is refused by the list."""
    hub = _Hub(tables=await _tables())

    with capture_logs() as logs:
        decided = await hub.authorize(
            _approvals_texts(_ALSO_ASKED, asked=AskedFrom(places=(_ASKED, _ALSO_ASKED))),
        )

    (off,) = decided.call_messages
    assert off.check == CallCheck(kind=CallCheckKind.OUTSIDE)
    assert (off.allowed, off.reason) == (False, authorizer._OFF_THE_LIST)
    assert "approval_outcome_outside" not in [one["event"] for one in logs]


async def test_a_tasks_request_keeps_no_place_outside_so_its_suggested_place_is_not_done() -> None:
    """ADR-0382 §4:3: an asking activation the Task Scheduler started holds no place its
    input came from that takes a message, so a text into its task's suggested place,
    which its place list holds, passes the check for no one and is not done."""
    hub = _Hub(tables=await _tables())

    decided = await hub.authorize(_approvals_texts(_ASKED, asked=AskedFrom()))

    (suggested,) = decided.call_messages
    assert suggested.check == _NO_ONE_NO_ROW
    assert (suggested.allowed, suggested.reason) == (False, authorizer._NOT_GRANTED)


async def test_an_asking_activation_that_could_not_be_read_says_so() -> None:
    """ADR-0382 §4:4, ADR-0379 §3:1: no place is kept outside; a text the place list
    allows is not done, *no grant covers it*, its reason saying where the request was
    asked could not be read; one off the list keeps the check's own reason."""
    hub = _Hub(tables=await _tables())

    decided = await hub.authorize(
        _approvals_texts(_LINE, _ASKED, asked=AskedFrom(read=False), listed=(_LINE,))
    )

    listed, off = decided.call_messages
    assert listed.check == _NO_ONE_NO_ROW
    assert (listed.allowed, listed.reason) == (False, authorizer._ASKED_UNREAD)
    assert off.check == _NO_ONE_NO_ROW
    assert (off.allowed, off.reason) == (False, authorizer._NOT_GRANTED)


async def test_tables_that_cannot_be_read_still_leave_an_asking_place_outside() -> None:
    """ADR-0382 §2:1 with ADR-0379 §3:2: the check never reaches a text it keeps outside,
    so a read that would fail is not needed for it; any other text is not done."""
    tables = await _tables()
    tables.fail_next()
    hub = _Hub(tables=tables)

    decided = await hub.authorize(
        _approvals_texts(_ASKED, _LINE, asked=AskedFrom(places=(_ASKED,)))
    )

    told, elsewhere = decided.call_messages
    assert (told.check, told.allowed) == (CallCheck(kind=CallCheckKind.OUTSIDE), True)
    assert (elsewhere.allowed, elsewhere.reason) == (False, authorizer._CHECK_UNREAD)


# --- request_approval and a ticket ------------------------------------------------------------


_BOOKING: Final = _BOOK.model_copy(update={"id": "book", "capability": "book"})


class _Policy:
    """Allows every call, so a ticket's call runs under its approval."""

    async def decide(self, request: ActionRequest) -> PermissionRuling:
        return PermissionRuling(
            outcome=PermissionOutcome.ALLOW,
            reason="test: allowed",
            authorised_by=request.rests_on,
        )

    async def resolve(self, confirmed: object, *, approved: bool) -> PermissionRuling:
        del confirmed, approved
        raise AssertionError


def _ticket_hub(tables: FakePermissionTableStore) -> tuple[AuthorizingStage, FakePlanStore]:
    plans = FakePlanStore()
    stage = AuthorizingStage(
        stores=holder(
            stories=FakeStoryStore(now=_now), memory=FakeMemoryStore(now=_now), plans=plans
        ),
        registry=FakeToolRegistry((_BOOKING, REQUEST_APPROVAL)),
        policy=_Policy(),
        trail=FakeAuditTrail(now=_now, tables=tables),
        tables=tables,
        now=_now,
        new_decision_id=_Ids("decision"),
        new_effect_id=_Ids("effect"),
    )
    return stage, plans


def _asking(subject: CheckSubject = _OWNER) -> RoundToAuthorize:
    asking = CallToAuthorize(
        ProposedCall(
            call_id="ask-1",
            name="request_approval",
            arguments={"call": {"tool": "book", "arguments": {"q": "a table"}}, "why": "Asked."},
        )
    )
    return RoundToAuthorize(
        activation_id="act-1",
        round=PlanningRound(
            id="round:1", recorded_at=_AT, calls=(asking.call,), score=reach_score(None)
        ),
        working=WorkingRecord(),
        calls=(asking,),
        input_place=_INPUT,
        person=OWNER_PERSON_ID,
        check_for=subject,
    )


async def test_request_approval_is_never_checked_on_its_own_kinds() -> None:
    """ADR-0418 §4:2, §4:3: it names no kind, its nested call checked as its own kind; the
    request is written, resting on no row, and its verdict records no check of its own."""
    stage, _ = _ticket_hub(await _tables())

    decided = await stage.authorize(_asking(), sight=SIGHT)

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.ALLOWED
    assert verdict.check is None
    (asked,) = decided.allowed
    assert asked.requested is not None
    assert asked.call.request.rests_on is None


async def test_the_call_no_row_allows_is_not_asked_about() -> None:
    """ADR-0361 §2:3, ADR-0367 §4:2: the call it asks about is checked as a call made; one
    whose kind holds no row gets no request, and planning is told not to ask."""
    tables = await _tables()
    await tables.set_default_rows(_BOOK_KIND, None, unknown_may=False, by=OWNER_PERSON_ID)
    stage, _ = _ticket_hub(tables)

    decided = await stage.authorize(_asking(), sight=SIGHT)

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.NOT_DONE
    assert verdict.reason is not None
    assert authorizer._NOT_GRANTED in verdict.reason
    assert "do not ask" in verdict.reason
    assert decided.allowed == ()


async def test_a_call_falling_short_is_asked_about() -> None:
    """ADR-0367 §5:3: a shortfall is what a request is for: the request is written."""
    stage, _ = _ticket_hub(await _tables())

    decided = await stage.authorize(_asking(_at(Sureness.WEAK)), sight=SIGHT)

    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.ALLOWED
    (asked,) = decided.allowed
    assert asked.requested is not None


async def _answered(plans: FakePlanStore, tap: ApprovalTap) -> ApprovalRequest:
    request = ApprovalRequest(
        id="approval:1",
        addressees=(OWNER_PERSON_ID,),
        activation_id="act-asker",
        round="round:ask",
        call=RequestedCall(tool=_BOOKING, values={"q": "a table"}),
        why="You asked me to book the table.",
        written_at=_AT,
        expires_at=_AT + timedelta(hours=24),
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    effect = ActivationEffect(
        id="effect:ask",
        activation_id="act-asker",
        round="round:ask",
        capability="request_approval",
        values_digest="0" * 64,
        decision_id="decision:ask",
        claimed_at=_AT,
        request=request.id,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    await plans.write_approval_request(request, effect, match=None)
    step = await plans.answer_approval_request(request.id, ApprovalRequestState.APPROVED, tap)
    return step.request


async def _run_ticket(
    stage: AuthorizingStage,
    plans: FakePlanStore,
    tap: ApprovalTap,
    *,
    asked: AskedFrom | None = None,
) -> RoundAuthorization:
    request = await _answered(plans, tap)
    running = CallToAuthorize(
        ProposedCall(call_id="run-1", name="book", arguments={"q": "a table"}),
        ticket=str(request.id),
    )
    return await stage.authorize(
        RoundToAuthorize(
            activation_id="act-holder",
            round=PlanningRound(
                id="round:1",
                recorded_at=_AT,
                calls=(ProposedCall(call_id="run-1", name="run_approved", arguments={}),),
                score=reach_score(None),
            ),
            working=WorkingRecord(),
            calls=(running,),
            input_place="approvals:approvals",
            person=OWNER_PERSON_ID,
            tickets=frozenset({str(request.id)}),
            check_for=CheckSubject(),
            asked_from=asked,
        ),
        sight=SIGHT,
    )


def _tap(level: Sureness | None, person: str | None = OWNER_PERSON_ID) -> ApprovalTap:
    return tap_read_as(ApprovalGiver.USER_TAP_ON_HUB_PANEL, _AT, person=person, level=level)


_TAPPED_SHORT: Final = _outcome(CheckOutcomeKind.NEEDS_YES_SHORTFALL, bar=Sureness.NORMAL)


_OWNER_AT: Final = {
    level: CheckedFor.for_person(OWNER_PERSON_ID, level)
    for level in (Sureness.WEAK, Sureness.NORMAL)
}


@pytest.mark.parametrize(
    ("tap_level", "tapper", "expected", "verdict", "reason"),
    [
        (Sureness.NORMAL, _OWNER_AT[Sureness.NORMAL], _NO_ROW, Verdict.ALLOWED, None),
        # ADR-0418 §7:2, ADR-0417 §2:3: a tap holds no ``strong``, read as ``normal``.
        (Sureness.STRONG, _OWNER_AT[Sureness.NORMAL], _NO_ROW, Verdict.ALLOWED, None),
        (
            Sureness.WEAK,
            _OWNER_AT[Sureness.WEAK],
            _TAPPED_SHORT,
            Verdict.NOT_DONE,
            authorizer._TAPPED_SHORT,
        ),
        # ADR-0418 §7:5: a tap whose level was not recorded is Unknown's, run for anyone
        # alone, whom no row allows: not done, as it was when it fell short.
        (None, CheckedFor.anyone(), _NOT_GRANTED, Verdict.NOT_DONE, authorizer._NOT_GRANTED),
    ],
    ids=["tapped-at-normal", "tapped-at-strong", "tapped-at-weak", "level-not-recorded"],
)
async def test_a_tickets_call_is_checked_at_confirmed_and_its_tap_at_normal(
    tap_level: Sureness | None,
    tapper: CheckedFor,
    expected: CheckOutcome,
    verdict: Verdict,
    reason: str | None,
) -> None:
    """ADR-0418 §10:2, §6:9: whatever the work carries, the tapper at ``confirmed``, which
    meets the booking's normal row, the run recorded at the sureness the tap came by; and
    the built condition beside it: a tap that arrived below normal answers nothing."""
    stage, plans = _ticket_hub(await _tables())

    decided = await _run_ticket(stage, plans, _tap(tap_level))

    (one,) = decided.verdicts
    assert one.check == _ran((tapper, expected))
    assert (one.verdict, one.reason) == (verdict, reason)


async def test_a_tickets_call_runs_on_a_kind_whose_default_row_is_confirmed() -> None:
    """§10:2's note: checked at the tap's level, an approved call whose row is confirmed
    could never run; at confirmed it meets it."""
    tables = await _tables()
    await tables.set_default_rows(
        _BOOK_KIND, Sureness.CONFIRMED, unknown_may=False, by=OWNER_PERSON_ID
    )
    stage, plans = _ticket_hub(tables)

    decided = await _run_ticket(stage, plans, _tap(Sureness.NORMAL))

    (one,) = decided.verdicts
    assert one.check == _ran((CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL), _NO_ROW))
    assert one.verdict is Verdict.ALLOWED


@pytest.mark.parametrize("level", [Sureness.NORMAL, Sureness.WEAK], ids=["normal", "weak"])
async def test_an_approvals_ticket_is_checked_for_its_tapper_wherever_it_was_asked(
    level: Sureness,
) -> None:
    """ADR-0382 §3:2: where the request was asked changes nothing for the ticket's call,
    checked for the tapper, as without it."""
    stage, plans = _ticket_hub(await _tables())
    other, other_plans = _ticket_hub(await _tables())

    asked = await _run_ticket(
        stage, plans, _tap(level), asked=AskedFrom(places=("conversation:asked",))
    )
    plain = await _run_ticket(other, other_plans, _tap(level))

    (one,) = asked.verdicts
    (before,) = plain.verdicts
    assert (one.verdict, one.reason, one.check) == (before.verdict, before.reason, before.check)
    tapper = CheckedFor.for_person(OWNER_PERSON_ID, level)
    assert one.check is not None
    assert [run.checked_for for run in one.check.runs] == [tapper]


async def test_a_tickets_call_on_a_kind_with_no_rows_is_not_done() -> None:
    """§6:9: no row read for the tapper, so a yes gives no more than they hold."""
    tables = await _tables()
    await tables.set_default_rows(_BOOK_KIND, None, unknown_may=False, by=OWNER_PERSON_ID)
    stage, plans = _ticket_hub(tables)

    decided = await _run_ticket(stage, plans, _tap(Sureness.NORMAL))

    (one,) = decided.verdicts
    assert (one.verdict, one.reason) == (Verdict.NOT_DONE, authorizer._NOT_GRANTED)
    assert decided.allowed == ()


async def test_a_tickets_call_resting_on_the_tappers_own_row_names_it() -> None:
    """ADR-0418 §6:15: under a ticket too, the row the tapper's call rests on is named."""
    tables = await _tables()
    row = await _own_row(tables, _BOOK_KIND, Sureness.CONFIRMED)
    stage, plans = _ticket_hub(tables)

    decided = await _run_ticket(stage, plans, _tap(Sureness.NORMAL))

    (ran,) = decided.allowed
    assert ran.call.request.rests_on == row
    assert ran.call.decision.ruling.authorised_by == row


class _Raising:
    """A policy that raises once asked: a fault after the check has run."""

    async def decide(self, request: object) -> PermissionRuling:
        del request
        msg = "the policy failed"
        raise RuntimeError(msg)

    async def resolve(self, confirmed: object, *, approved: bool) -> PermissionRuling:
        del confirmed, approved
        raise AssertionError


async def test_a_check_made_before_authorizing_fails_is_kept_in_the_sink() -> None:
    """ADR-0379 §3:2: what the check made of a call it reached is written as it is made,
    so a round whose authorizing then raises still keeps it."""
    hub = _Hub(tables=await _tables())
    hub.stage._policy = _Raising()
    sink: dict[str, CallCheck] = {}

    with pytest.raises(RuntimeError, match="the policy failed"):
        await hub.authorize(
            replace(_round(_call("c1", "lookup", q="x")), check_for=_OWNER, check_sink=sink),
        )

    assert sink == {"c1": _ran((_NORMAL, _NO_ROW))}
