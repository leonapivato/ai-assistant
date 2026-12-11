"""What a work is offered and shown once ADR-0397's check decides, and nothing while it counts.

ADR-0397 §5:1: the capabilities offered to a work and its Connections section are weighed for
its ceiling, each one whose authority it carries as its facts record it, at its sureness, no
one else in its say counted, never for the check's subject; §5:2: fixed as its first round is
briefed, so a fall in its level, say or facts hides and shows nothing; §5:4's reply half and
§6:3, #3877: a message into a place an input came from is offered as ``send_text``'s
``reply`` kind's rows let it (ADR-0418 §4:8, §6:20, which retired the reply lines), so
``send_text``'s kinds left with no rows take it away and ADR-0367 §4:7's exemption is read
nowhere; §7:4: the ceiling's count is written only while the check counts. The tables are
the starting rows, ``starting_tables`` gives them, beside the owner's own row on the booking.

The mode is set by hand on the work's state, or on the engine, as the merged lanes do it
(``test_facts_and_sight_decide``, ``test_phases_tap_carries_authority``): no composed hub
holds a deciding mode before the switch, and the authorizer's construction refuses one.
Every case is run counting too, and pinned to what the build before this one offered.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from phases_support import (
    chat_turn,
    open_conversation,
    owners_things,
    phases_harness,
    replying,
    said,
    until,
    written,
)
from structlog.testing import capture_logs
from task_support import seams
from test_engine_phases import _CAPABILITIES
from test_facts_and_sight_decide import (
    _UNLINKED,
    _joining,
    _message,
    _on_the_line,
    _version,
    _working,
)
from test_phases_approval_outcome import _asks, _checked_harness, _Rounds, _Telling
from test_phases_approvals import _approving, _Planner
from test_phases_check import _linked, _texting_its_place
from test_phases_could_use import _DECLARED_BOOK, _calling_unoffered, tables_as_started
from test_phases_tap_carries_authority import State, _answered_at
from test_phases_task_scheduler import _responder, _spawning, _until_scheduled
from test_phases_work_facts import _one_frozen
from test_said import OWNERS, _block

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    SOLE_KIND,
    UNKNOWN,
    AuthorityKind,
    CallKind,
    CallOutcomeKind,
    CheckedFor,
    KindTable,
    MessageAuthor,
    PeopleSet,
    Sureness,
    ToolDefinition,
    VoiceOutcome,
    WorkAuthority,
    WorkFacts,
    WorkFor,
)
from ai_assistant.orchestration.channel_kinds import (
    CONNECTION_KINDS,
)
from ai_assistant.orchestration.could_use import WorkAuthority as Authority
from ai_assistant.orchestration.could_use import (
    capabilities_it_could_use,
    connections_it_could_use,
    could_reply,
    reply_kinds,
)
from ai_assistant.orchestration.cut import BlockKind, handed_round
from ai_assistant.orchestration.matter_calls import MATTER_CALLS
from ai_assistant.orchestration.matters import InputStanding, input_standing
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.permission_check import CheckSubject
from ai_assistant.orchestration.planning import ConnectionShown
from ai_assistant.orchestration.remembering import REMEMBER_CANDIDATE
from ai_assistant.orchestration.said import Recorded, Said
from ai_assistant.orchestration.say_check import CEILING_OFFER_COUNTED, SayCheckMode
from ai_assistant.permissions.starting_tables import starting_tables
from ai_assistant.testing import (
    FakeIdentityStore,
    FakePermissionTableStore,
    FakeThingRecordStore,
    FakeToolCallingCompleter,
)

if TYPE_CHECKING:
    from collections.abc import MutableMapping

    from test_engine import Harness

    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.phase_path import PhasePass, PhasePath, PhaseWorking
    from ai_assistant.orchestration.planning import PlanningWork
    from ai_assistant.testing.tool_calling import RoundCall

#: Each mode a build runs the check in: counting, as this build's, and deciding, as the
#: switch's (ADR-0397 §7:6).
_MODES: Final = pytest.mark.parametrize("decides", [False, True], ids=["counting", "deciding"])

#: The line's chat, where the cases' inputs come from: its kind declares a reply line at none.
_LINE_PLACE: Final = "telegram:conn-1:424242"
#: Another conversation of the system's own chat, no input's place.
_OTHER: Final = "conversation:c-other"
_APPROVALS: Final = "approvals:approvals"
_SCHEDULE: Final = "task_scheduler:schedule"

_OWNER_AT_NORMAL: Final = CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL)
_TEXT: Final = str(TEXT_CALL.capability)


#: ``send_text``'s kinds (ADR-0418 §4:8).
_TEXT_KINDS: Final = tuple(CallKind(capability=_TEXT, name=one) for one in TEXT_CALL.kinds or ())
_BOOK_KIND: Final = CallKind(capability="book", name=SOLE_KIND)


async def _store(
    tools: tuple[ToolDefinition, ...] = (),
    *,
    emptied: tuple[CallKind, ...] = (),
    owners: tuple[CallKind, ...] = (_BOOK_KIND,),
) -> FakePermissionTableStore:
    """A table store holding the starting tables of ``send_text``, ``remember_fact``, the
    calls on running work and ``tools``, each of ``emptied`` left with no rows, nobody may
    call it (ADR-0415 §3:5), and the owner's own row on each of ``owners``."""
    store = FakePermissionTableStore()
    await store.write_starting_tables(
        starting_tables((TEXT_CALL, REMEMBER_CANDIDATE, *MATTER_CALLS, *tools, _DECLARED_BOOK))
    )
    for kind in emptied:
        await store.set_default_rows(kind, None, unknown_may=False, by=OWNER_PERSON_ID)
    for kind in owners:
        await store.add_row(kind, OWNER_PERSON_ID, by=OWNER_PERSON_ID)
    return store


async def _tables(*, emptied: tuple[CallKind, ...] = ()) -> tuple[KindTable, ...]:
    return tuple(await (await _store(emptied=emptied)).tables())


def _authority(
    tables: tuple[KindTable, ...] | None,
    *runs: CheckedFor,
    replies: dict[str, str] | None,
    person: str | None = OWNER_PERSON_ID,
) -> Authority:
    return Authority(
        tables=tables,
        subject=CheckSubject(runs=runs or (_OWNER_AT_NORMAL,)),
        person=person,
        replies=replies,
    )


# --- the reply kind, weighed (§6:3, #3877, ADR-0418 §4:8) ---------------------------------


def test_each_place_that_takes_a_text_is_a_reply_place_under_the_reply_kind() -> None:
    """§6:3 read of kinds: a message into each place a reply goes into is ``send_text``'s
    ``reply`` kind; the schedule and the approvals take no text, so a message into one is
    no reply; a person's own place is ``to_self``, a reply's deciding first."""
    places = ("conversation:c-1", _LINE_PLACE, _APPROVALS, _SCHEDULE)
    assert reply_kinds((*places, _LINE_PLACE)) == {
        "conversation:c-1": "reply",
        _LINE_PLACE: "reply",
    }
    assert reply_kinds((_LINE_PLACE,), (_LINE_PLACE, _OTHER)) == {
        _LINE_PLACE: "reply",
        _OTHER: "to_self",
    }


async def test_a_reply_runs_under_its_kind_and_its_kind_with_no_rows_takes_it_away() -> None:
    """§6:3: the reply kind's rows decide it, so with none it is not usable."""
    replies = reply_kinds((_LINE_PLACE,))
    free = _authority(await _tables(), replies=replies)
    emptied = _authority(await _tables(emptied=_TEXT_KINDS[:1]), replies=replies)

    assert could_reply(free, TEXT_CALL, place=_LINE_PLACE)
    assert not could_reply(emptied, TEXT_CALL, place=_LINE_PLACE)
    # A place no input came from is no reply, whatever the tables.
    assert not could_reply(free, TEXT_CALL, place=_OTHER)


async def test_an_unidentified_senders_reply_runs_on_the_reply_kinds_row_for_unknown() -> None:
    """Anyone's voice is Unknown, which reads Unknown's row on the reply kind, standing as
    it starts (ADR-0415 §5:7); with no rows it is taken away."""
    replies = reply_kinds((_LINE_PLACE,))
    anyone = CheckedFor.anyone()
    assert could_reply(
        _authority(await _tables(), anyone, replies=replies), TEXT_CALL, place=_LINE_PLACE
    )
    assert not could_reply(
        _authority(await _tables(emptied=_TEXT_KINDS[:1]), anyone, replies=replies),
        TEXT_CALL,
        place=_LINE_PLACE,
    )


async def test_a_work_with_no_authority_replies_as_a_member_of_anyone_at_none() -> None:
    """§6:5: its check runs for a reply alone as for a member of anyone at none."""
    replies = reply_kinds((_LINE_PLACE,))
    no_one = _authority(await _tables(), CheckedFor.no_one(), replies=replies, person=None)
    assert could_reply(no_one, TEXT_CALL, place=_LINE_PLACE)
    assert capabilities_it_could_use(no_one, (TEXT_CALL,), had=(), own_place=True) == {_TEXT}


async def test_tables_that_could_not_be_read_leave_no_reply() -> None:
    """The check would not run, so no message it reaches could be sent (ADR-0398 §2:2)."""
    authority = _authority(None, replies=reply_kinds((_LINE_PLACE,)))
    assert not could_reply(authority, TEXT_CALL, place=_LINE_PLACE)
    assert capabilities_it_could_use(authority, (TEXT_CALL,), had=(), own_place=True) == set()


@_MODES
async def test_text_with_no_rows_takes_send_text_out_of_the_offer_only_once_deciding(
    *, decides: bool
) -> None:
    """#3877, §5:4, ADR-0367 §4:7: while the check counts the reply exemption offers
    ``send_text`` whatever the tables, as built; once it decides, ``send_text``'s kinds with
    no rows take it away, and with their starting rows it is offered in both."""
    replies = reply_kinds((_LINE_PLACE,)) if decides else None
    for emptied, offered in (((), True), (_TEXT_KINDS, not decides)):
        authority = _authority(await _tables(emptied=emptied), replies=replies)
        usable = capabilities_it_could_use(authority, (TEXT_CALL,), had=(), own_place=True)
        assert (_TEXT in usable) is offered, emptied


@_MODES
async def test_an_inputs_place_is_shown_as_its_reply_kind_covers_it(*, decides: bool) -> None:
    """§5:1, §6:3: the Connections section shows the input's place by the exemption while
    counting; once deciding, only where a reply into it could run, so ``send_text``'s kinds
    with no rows hide it as they take ``send_text`` away."""
    replies = reply_kinds((_LINE_PLACE,)) if decides else None
    had = (ConnectionShown(place=_LINE_PLACE, kind=CONNECTION_KINDS["telegram"]),)
    for emptied, shown in (((), True), (_TEXT_KINDS, not decides)):
        could = connections_it_could_use(
            _authority(await _tables(emptied=emptied), replies=replies),
            had,
            declarations=(TEXT_CALL,),
            accounts={},
            own=(_LINE_PLACE,),
            whose={},
        )
        assert could.shows(_LINE_PLACE) is shown, emptied


# --- the offer, weighed by the phases for each kind of work (§5:1, §5:2, §7:4) --------------


#: What each case's Connections section is built over: the input's place on the line, and
#: another conversation of the system's own chat.
_HAD: Final = (
    ConnectionShown(place=_LINE_PLACE, kind=CONNECTION_KINDS["telegram"]),
    ConnectionShown(place=_OTHER, kind=CONNECTION_KINDS["conversation"]),
)


async def _narrowed(
    state: ActivationState,
    working: PhaseWorking,
    emptied: tuple[CallKind, ...] = (),
    *,
    tools: tuple[ToolDefinition, ...] = (_DECLARED_BOOK,),
    had: tuple[ConnectionShown, ...] = _HAD,
) -> tuple[frozenset[str] | None, tuple[str, ...], list[dict[str, Any]]]:
    """``_narrowed`` as planning runs it on a round: what is offered, what is shown, and
    the ceiling's count events, over a table store holding the starting tables, each of
    ``emptied`` with no rows and the owner's own row on the booking, ``tools`` declared and
    ``had`` the connections the hub has."""
    store = await _store(tools, emptied=emptied)
    harness = phases_harness(
        tools=tools,
        identities=_linked(),
        things=owners_things(),
        phases={
            "tables": store,
            "capabilities": (*_CAPABILITIES, *(str(one.capability) for one in tools)),
        },
    )
    path = cast("PhasePath", harness.engine._phases)
    offered = await path._offered()
    working.connections = had
    given = cast("PhasePass", SimpleNamespace(deadline=asyncio.get_running_loop().time() + 30))
    with capture_logs() as logs:
        usable = await path._narrowed(given, working, state, offered, ())
    shown = tuple(one.place for one in working.shown_connections)
    events = [dict(one) for one in logs if one["event"] == CEILING_OFFER_COUNTED]
    return usable, shown, events


def _owners(*, decides: bool) -> tuple[ActivationState, PhaseWorking]:
    """The owner's own words on the line, at normal, with nothing outside."""
    state = _on_the_line(_message(), decides=decides)
    return state, _working(state, own_input=True, authored_input=True)


def _searched(state: ActivationState) -> None:
    """A round shown a web search's result: the owner's say, at weak (ADR-0395 §3)."""
    found = _block(
        BlockKind.RESULT,
        Recorded(people=PeopleSet.anyone(), said=Said(say=OWNERS.say, level=Sureness.WEAK)),
    )
    handed_round(state, "r-1", (found,))
    assert state.level is Sureness.WEAK


def _in_advance(state: ActivationState, *, relayed: bool = False) -> PhaseWorking:
    """A task's work: its author's authority in advance, at the level the task records."""
    state.started_facts = WorkFacts(
        for_whom=WorkFor.for_person(OWNER_PERSON_ID),
        authority=WorkAuthority(kind=AuthorityKind.IN_ADVANCE, persons=(OWNER_PERSON_ID,)),
        level=Sureness.WEAK,
    )
    working = _working(state, own_input=True, authored_input=True)
    if relayed:
        _version(state, relayed=True)
        working.understood(1, relayed=True)
    return working


def _kind_of_work(kind: str, *, decides: bool) -> tuple[ActivationState, PhaseWorking]:
    """Each kind of work ADR-0397 §2's table names, admitted with the mode's one reading."""
    if kind in {"owner", "search"}:
        state, working = _owners(decides=decides)
        if kind == "search":
            _searched(state)
        return state, working
    if kind == "forward":
        state = _on_the_line(_message("see this", forwarded=True), decides=decides)
        return state, _working(state, own_input=False, authored_input=True)
    if kind == "relayed":
        state, working = _owners(decides=decides)
        _version(state, relayed=True)
        working.understood(1, relayed=True)
        return state, working
    if kind == "unidentified":
        state = _on_the_line(_message(sender=_UNLINKED), decides=decides)
        return state, _working(state, own_input=True, authored_input=True)
    state = _on_the_line(_message(), decides=decides)
    return state, _in_advance(state, relayed=kind == "task, relayed")


#: The owner's tools in these cases: the booking the owner's own row covers, the candidate's
#: ``remember_fact``, the calls on running work the engine attaches, and ``send_text``.
_OWNERS_TOOLS: Final = frozenset({"book", "remember_fact", "stop_work", "answer_offer", _TEXT})
_REPLY_ALONE: Final = frozenset({_TEXT})
_EVERY_PLACE: Final = (_LINE_PLACE, _OTHER)
_ITS_OWN: Final = (_LINE_PLACE,)
#: The ceiling's count, as a forward's or a relayed paste's work writes it while counting.
_WOULD_ADD_FOUR: Final = {
    "event": CEILING_OFFER_COUNTED,
    "log_level": "info",
    "stage": "planning",
    "reader": "work",
    "bounds": ["person_owner"],
    "sureness": "normal",
    "would_add": 4,
    "would_take_away": 0,
}

#: Per kind of work: what it is offered and shown, and the count it writes, counting (as
#: the build before this one, ``f1e0f0ffa``) and deciding.
_TABLE: Final[dict[str, tuple[tuple[Any, ...], tuple[Any, ...]]]] = {
    "owner": ((_OWNERS_TOOLS, _EVERY_PLACE, []), (_OWNERS_TOOLS, _EVERY_PLACE)),
    "search": ((_OWNERS_TOOLS, _EVERY_PLACE, []), (_OWNERS_TOOLS, _EVERY_PLACE)),
    # Counting, a forward's and a relayed paste's built subject is now its author's too: the
    # count mode's reading of them as carrying none ended with the check's swap (ADR-0441
    # §8:1's row on ``PhaseWorking``), so the built offer is the ceiling's and nothing is
    # counted. On ``main``: ``(_REPLY_ALONE, _ITS_OWN, [_WOULD_ADD_FOUR])``.
    "forward": ((_OWNERS_TOOLS, _EVERY_PLACE, []), (_OWNERS_TOOLS, _EVERY_PLACE)),
    "relayed": ((_OWNERS_TOOLS, _EVERY_PLACE, []), (_OWNERS_TOOLS, _EVERY_PLACE)),
    # Unknown may text where ``send_text``'s kinds start as anyone (ADR-0415 §5:7, §5:8),
    # so the other conversation is shown too.
    "unidentified": ((_REPLY_ALONE, _EVERY_PLACE, []), (_REPLY_ALONE, _EVERY_PLACE)),
    "task": ((_OWNERS_TOOLS, _EVERY_PLACE, []), (_OWNERS_TOOLS, _EVERY_PLACE)),
}


@_MODES
@pytest.mark.parametrize("kind", list(_TABLE))
async def test_each_kind_of_work_is_offered_its_ceiling_only_once_deciding(
    kind: str, *, decides: bool
) -> None:
    """§5:1, §7:4, point 7's table. Counting, every kind is offered and shown what the build
    before this one offered it, the ceiling's count written where it differs. Deciding: the
    owner's own words, and after a search (a search hides nothing, §5's closing note), the
    same; a forward's and a relayed paste's work its author's tools (ADR-0392 §6's note); an
    unidentified sender's what Unknown may, ``send_text``; a task's its author's; and no
    count is written."""
    state, working = _kind_of_work(kind, decides=decides)
    counting, deciding = _TABLE[kind]

    usable, shown, events = await _narrowed(state, working)

    if decides:
        assert (usable, shown, events) == (*deciding, [])
    else:
        assert (usable, shown, events) == counting


@_MODES
async def test_a_tasks_relayed_work_is_offered_its_authors_tools_only_once_deciding(
    *, decides: bool
) -> None:
    """§2:7, §5:1: a relay mark took a task's work's authority away while counting, as
    built, and the ceiling's count says what it would add; deciding, the ceiling reads its
    facts, which no mark changes, and nothing is counted."""
    state, working = _kind_of_work("task, relayed", decides=decides)

    usable, shown, events = await _narrowed(state, working)

    # Counting as deciding: no relay mark takes the authority away from the built subject
    # either (ADR-0441 §8:1); on ``main`` counting offered ``_REPLY_ALONE`` and counted 4.
    del decides
    assert (usable, shown, events) == (_OWNERS_TOOLS, _EVERY_PLACE, [])


@_MODES
async def test_text_with_no_rows_takes_send_text_away_and_hides_the_place_once_deciding(
    *, decides: bool
) -> None:
    """#3877 through the phases: the owner's own words, and ``send_text``'s kinds left with
    no rows. Counting, the exemption still offers ``send_text`` and shows its place, as
    built; deciding, the reply kind's rows decide it, and there are none. The other
    conversation is hidden in both, no kind of a message into it holding a row."""
    state, working = _owners(decides=decides)

    usable, shown, _ = await _narrowed(state, working, _TEXT_KINDS)

    tools = _OWNERS_TOOLS - {_TEXT}
    assert usable == (tools if decides else tools | {_TEXT})
    assert shown == (() if decides else _ITS_OWN)


@_MODES
async def test_a_fall_after_the_first_round_hides_nothing_once_deciding(*, decides: bool) -> None:
    """§5:2: the ceiling is fixed as the first round is briefed. A relay mark takes the
    owner's work's say; counting, a later round's Connections section narrows, as built;
    deciding, it shows what it showed. The capabilities are kept by planning in both, as
    built. (ADR-0439 §9:2: an unidentified sender's words joining the owner's work, this case's
    other fall, cannot occur: ``matters.InputStanding.meets`` refuses that join, ADR-0349
    §7:5; :func:`test_the_join_rule_refuses_an_unidentified_or_other_authoritys_input`.)"""
    state, working = _owners(decides=decides)
    first, shown_first, _ = await _narrowed(state, working)
    assert (first, shown_first) == (_OWNERS_TOOLS, _EVERY_PLACE)
    working.work = cast("PlanningWork", object())  # its first round is briefed

    _version(state, relayed=True)
    working.understood(1, relayed=True)
    later, shown_later, _ = await _narrowed(state, working)

    assert later is None, "planning keeps its first round's capabilities"
    # Counting as deciding: the relay mark takes nothing from the built subject (ADR-0441
    # §8:1); on ``main`` counting narrowed to ``_ITS_OWN``.
    del decides
    assert shown_later == _EVERY_PLACE


# --- through the engine ---------------------------------------------------------------------


def _deciding(harness: Harness, *, decides: bool, authorizer: bool = False) -> None:
    """The engine's check mode, as the switch's build would read it from its phases; and,
    where ``authorizer``, its authorizer's too, which no build constructs before the switch."""
    if decides:
        harness.engine._say_check = SayCheckMode.DECIDE
        if authorizer:
            harness.engine._phases._authorizing._say_check = SayCheckMode.DECIDE  # type: ignore[union-attr]


async def _chat_rounds(
    emptied: tuple[CallKind, ...] = (), *, decides: bool
) -> tuple[list[tuple[list[str], str]], list[MutableMapping[str, Any]]]:
    """The owner's own words in their own chat, over a table store holding the starting
    tables, each of ``emptied`` with no rows: each round's request, its tools and its
    exchange, and the logs."""
    planning = replying()
    harness = phases_harness(
        planning, identities=_linked(), phases={"tables": await _store(emptied=emptied)}
    )
    _deciding(harness, decides=decides)
    try:
        with capture_logs() as logs:
            await chat_turn(harness, "what's on today?")
    finally:
        await harness.engine.aclose()
    requests = [
        ([one.model_dump_json() for one in call.tools], call.exchange.model_dump_json())
        for call in planning.calls
    ]
    return requests, logs


async def test_the_owners_own_words_are_offered_and_shown_the_same_in_both_modes() -> None:
    """#3798, "nothing changes": every round's request, its tools and its exchange, its
    Connections section among it, is byte for byte the same counting and deciding, and no
    ceiling count is written in either."""
    counting, counting_logs = await _chat_rounds(decides=False)
    deciding, deciding_logs = await _chat_rounds(decides=True)

    assert len(counting) >= 2
    assert deciding == counting
    for logs in (counting_logs, deciding_logs):
        assert [one for one in logs if one["event"] == CEILING_OFFER_COUNTED] == []


@_MODES
async def test_text_with_no_rows_through_the_engine(*, decides: bool) -> None:
    """#3877 end to end: ``send_text``'s kinds with no rows take it out of the offer once
    deciding; counting, the exemption offers it, as built."""
    requests, _ = await _chat_rounds(_TEXT_KINDS, decides=decides)

    first = [json.loads(one)["name"] for one in requests[0][0]]
    assert (_TEXT in first) is not decides


async def _task_rounds(*, decides: bool) -> list[RoundCall]:
    """The owner's message at normal, which sets a task, and the task's work: every round."""
    completer = _responder(_spawning(connections="first place"), _texting_its_place)
    harness = phases_harness(
        completer,
        tools=(_DECLARED_BOOK,),
        task_scheduler=seams(),
        identities=_linked(),
        things=owners_things(),
        phases={"tables": await tables_as_started(), "things": FakeThingRecordStore()},
    )
    _deciding(harness, decides=decides)
    await harness.engine.start()
    try:
        conversation = await open_conversation(harness)
        await harness.engine.write_message(conversation, message=said("m-1", "say hello soon"))
        await _until_scheduled(harness, 1)

        async def spoken() -> bool:
            return any(
                one.author is MessageAuthor.ASSISTANT and one.text == "hello"
                for one in await written(harness, conversation)
            )

        await until(spoken, what="the task's message")
    finally:
        await harness.engine.aclose()
    return completer.calls


async def test_a_tasks_work_is_offered_and_shown_the_same_in_both_modes() -> None:
    """§5:1 for authority in advance: the ceiling is its author at the level the task
    records, which the built subject is; the owner's message that set it, likewise."""
    counting = await _task_rounds(decides=False)
    deciding = await _task_rounds(decides=True)

    assert len(deciding) == len(counting) >= 2
    for one, other in zip(counting, deciding, strict=True):
        assert other.tools == one.tools
        assert other.exchange.model_dump_json() == one.exchange.model_dump_json()


async def _tap_offer(*, decides: bool) -> tuple[list[str], list[str]]:
    """The owner asks in the hub chat, then taps the card at normal: the tools the asking
    work's first round and the approval's work's first round were offered."""
    planner = _Planner(_asks, _Telling())
    harness = _checked_harness(planner, _Rounds())
    _deciding(harness, decides=decides)
    await harness.engine.start()
    try:
        await _answered_at(harness, State.APPROVED, Sureness.NORMAL)
    finally:
        await harness.engine.aclose()
    asked, approval = (
        sorted(one.name for one in call.tools)
        for call in (
            next(one for one in planner.calls if not _approving(one.exchange)),
            next(one for one in planner.calls if _approving(one.exchange)),
        )
    )
    return asked, approval


async def test_a_taps_work_is_offered_its_tappers_tools_once_deciding() -> None:
    """Point 6, ADR-0402 §2:2, §2:5 with §5:1: a tap's work carries its tapper's authority
    at the tap's level once the check decides, so it is offered the owner's tools, as the
    owner's own work that asked is; and, from lane Q2c, counting too, the count mode's
    reading of a tap's work as carrying none having ended with the check's swap (ADR-0441
    §8:1, ADR-0439 §10:2). On ``main`` counting offered what a work carrying none is: the
    call its ticket runs, and its reply (``book``, ``run_approved``, ``send_text``)."""
    asked, counting = await _tap_offer(decides=False)
    asked_deciding, deciding = await _tap_offer(decides=True)

    assert asked_deciding == asked
    assert counting == deciding
    assert deciding == asked
    assert deciding == [
        "answer_offer",
        "book",
        "remember_fact",
        "request_approval",
        "run_approved",
        "send_text",
        "stop_work",
    ]


async def test_a_call_on_a_tool_not_shown_is_still_checked_once_deciding() -> None:
    """§5:3, ADR-0368 §8:5 with both the engine and its authorizer deciding: an unidentified
    sender's work is offered only what Unknown may, ``send_text``; a ``remember_fact`` it
    was not offered is checked for Unknown's voice, reads no row, and is refused, its record
    keeping the check's outcome (ADR-0418 §6:16)."""
    completer = FakeToolCallingCompleter(response=_calling_unoffered)
    harness = phases_harness(
        completer,
        identities=FakeIdentityStore(),
        phases={"tables": await tables_as_started(), "things": FakeThingRecordStore()},
    )
    _deciding(harness, decides=True, authorizer=True)
    conversation = await open_conversation(harness)
    await harness.engine.write_message(conversation, message=said("m-1", "remember this"))

    episode = await _one_frozen(harness)

    assert [one.name for one in completer.calls[0].tools] == ["send_text"]
    assert episode.processing_record is not None
    (entry,) = [one for one in episode.processing_record.call_records if one.call_id == "r1"]
    assert entry.outcome is CallOutcomeKind.REFUSED
    assert entry.check is None
    assert entry.authority is not None
    # ADR-0445 §13's row 17: the hub's voice, a kept step of every score, skipped.
    assert [(one.speaker, one.outcome) for one in entry.authority.voices] == [
        (HUB_ENTITY_ID, VoiceOutcome.SKIPPED),
        (UNKNOWN, VoiceOutcome.SHORT_BY_SPEAKER),
    ]


def _standing(state: ActivationState) -> InputStanding:
    """``state``'s input's standing, as the engine sets it once the input is read."""
    trigger = state.trigger
    return input_standing(parties=trigger.parties, senders=trigger.senders, facts=state.work_facts)


def test_the_join_rule_refuses_an_unidentified_or_other_authoritys_input() -> None:
    """ADR-0439 §9:2, ADR-0349 §7:5, deciding: no join carries an unidentified sender's input, or
    an input of another authority, into the owner's work, so whose work it is and its
    level are never moved by one (ADR-0368 §2:5, ADR-0418 §5:4). ``InputStanding.meets``
    refuses both; it meets the owner's own words alike, the premise."""
    owners = _standing(_on_the_line(_message(), decides=True))
    strangers = _standing(_on_the_line(_message("me too", sender=_UNLINKED), decides=True))
    others = replace(owners, authority=())

    assert owners.meets(owners, relayed=False, other_relayed=False), "the premise"
    assert not owners.meets(strangers, relayed=False, other_relayed=False)
    assert not owners.meets(others, relayed=False, other_relayed=False)


async def test_mixed_senders_are_shown_the_owners_own_place_as_the_check_sorts_it() -> None:
    """ADR-0418 §4:8: the owner's words and an unidentified sender's admitted together in
    one input, so the work carries the owner's authority and anyone's beside it. The check finds the
    owner among the requesters and sorts a text into the owner's own conversation into
    ``to_self``, so the offer weighs it so too: with ``to_household`` emptied and
    ``to_self`` at its starting rows (anyone), that conversation is still shown; with
    ``to_self`` emptied and ``to_household`` at its starting rows, it is not."""
    household = CallKind(capability=_TEXT, name="to_household")
    to_self = CallKind(capability=_TEXT, name="to_self")

    def mixed() -> tuple[ActivationState, PhaseWorking]:
        state = _on_the_line(_message(), _message("me too", sender=_UNLINKED), decides=True)
        return state, _working(state, own_input=True, authored_input=True)

    state, working = mixed()
    _, shown, _ = await _narrowed(state, working, (household,))
    assert _OTHER in shown

    state, working = mixed()
    _, shown, _ = await _narrowed(state, working, (to_self,))
    assert _OTHER not in shown


async def test_a_join_after_the_first_round_keeps_the_owners_own_place_shown() -> None:
    """ADR-0392 §4, ADR-0418 §4:8: the requesters are fixed with the ceiling as the first
    round is briefed. The owner's own work, ``to_household`` emptied and ``to_self`` at its
    starting rows, is shown the owner's own conversation as ``to_self``; an unidentified
    sender's words joining it later take the authority away, but hide nothing."""
    household = CallKind(capability=_TEXT, name="to_household")
    state, working = _owners(decides=True)
    _, first, _ = await _narrowed(state, working, (household,))
    assert _OTHER in first
    working.work = cast("PlanningWork", object())  # its first round is briefed

    # ADR-0439 §9:2: a join the join rule refuses; kept for what it pins of the place list
    state.take_inputs((_joining(_message("me too", sender=_UNLINKED)),), merged=("act-0",))
    _, later, _ = await _narrowed(state, working, (household,))

    assert later == first


async def test_a_search_reads_whether_send_text_was_offered_at_the_first_round() -> None:
    """ADR-0368 §8:1: a work's tools are fixed at its first round. The hub listing the
    line's chat alone, ``reply`` and ``to_self`` allowing, ``send_text`` is offered and a
    search finds an older own conversation as ``to_self``; ``reply``'s rows removed before
    the next round leave the tool offered, so the search still finds it, ``to_self`` still
    allowing it."""
    household = CallKind(capability=_TEXT, name="to_household")
    contact = CallKind(capability=_TEXT, name="to_contact")
    reply = CallKind(capability=_TEXT, name="reply")
    older = "conversation:c-older"
    state, working = _owners(decides=True)
    line_alone = (_HAD[0],)
    first, _, _ = await _narrowed(state, working, (household, contact), had=line_alone)
    assert first is not None
    assert _TEXT in first
    assert working.could_show is not None
    assert await working.could_show.finds(older)
    working.work = cast("PlanningWork", object())  # its first round is briefed

    await _narrowed(state, working, (household, contact, reply), had=line_alone)

    assert working.could_show is not None
    assert working.could_show.texts
    assert await working.could_show.finds(older)
