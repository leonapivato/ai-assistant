"""What a work's authority could use: the tools it is offered and the connections it is shown.

ADR-0368 §8 filters what a work is offered and shown to what its authority **could use**: a
tool, or a connection, on which some call of the work could be allowed, at its level, by the
check, by a card (ADR-0367 §5:3) or under a ticket it holds (§5:5), or which the check would
not reach (§4:7). This module is that reading, and **nothing else**: a function of its
arguments, with no model, no store and no clock of its own. Its caller reads the kinds'
tables, and the records it may read, and hands them in; the outcome of each call it weighs
is the one check (:func:`~ai_assistant.orchestration.permission_check.checked`), read of
rows from ADR-0418's lane R (§6:21, §10:2), and what an outcome comes to is what the
authorizer makes of it, mirrored here:

* **The check allows it** for every one the check runs for: usable.
* **No row read**, for any one of them, or **tables that could not be read**: not
  usable. The authorizer leaves such a call not done, whoever would be asked (ADR-0367 §4:2,
  ADR-0368 §7:3), and a check that did not run leaves every call not done.
* **It needs a yes**: usable only by a card, so only in a work that is a person's (ADR-0368
  §7:4), and never for a ``request_approval``, which is never asked about (ADR-0361 §2:9),
  nor for a ``send_text`` into the system's own chat, whose conversations no card can tell
  apart (ADR-0408 §2:2, §3:7). A shortfall's card goes to the person whose authority the
  work carries (ADR-0367 §5:3); a grant that asks needs the yes of whoever the call's thing
  belongs to (§5:6), read from its record where the caller hands records in (ADR-0381 §6:1,
  §6:3), and for a call with no thing, the work's person (§6:2).

**Which kinds a call is weighed under** (ADR-0418 §4:5, §6:21). A call is sorted into its
kind when it is made, from facts the offer does not hold, so a tool is weighed under each
kind its declaration names, and could run where a call of any of them could; save a
``send_text`` on a connection, which goes into one place and is weighed under the one kind
that place sorts it into, as the authorizer sorts it (§4:8). A declaration that names no
kind is weighed under none, so no call of it could run (§4:3), save ``request_approval``,
which is never checked on its own kinds (§4:2) and could run in a person's work.

**Under a ticket** (:func:`ticket_could_run`): the ticket's call is checked for the person
whose tap approved it at ``confirmed``, as ADR-0418 §10:2 checks a ticket's call, and runs
where the check allows it, as the authorizer has it.

**What the check would not reach** (ADR-0367 §4:7), while ADR-0397's check counts: a message
into a place one of the work's own inputs came from. So ``send_text`` is one a work could use
wherever it has such a place, and that place is a connection it could use (ADR-0368 §8, its
closing note). In an approval's work, so is a place an input of the asking activation came
from (ADR-0382 §2:1, §2:5), held apart from the work's own: it is shown, and changes nothing
the work is offered, since that work's own input, the approvals', already offers it
``send_text``.

**Once ADR-0397's check decides** (:attr:`WorkAuthority.replies`), that exemption is read
nowhere: a message into a place a work's own inputs came from, or in an approval's work one
an input of the asking activation came from, is a reply (§6:3, §6:6), weighed under
``send_text``'s ``reply`` kind's rows (:func:`could_reply`, ADR-0418 §4:8), and a text into
a place that is the person's own under its ``to_self`` kind's, so a kind that reads no row
takes ``send_text`` out of the offer and the place out of what is shown.

**Which calls are on a connection** (:func:`connections_it_could_use`). A connection a call's
thing can be (ADR-0376 §2:3) is weighed with that thing: a place that takes a text message by
``send_text`` into it, and an email account by ``send_email`` from it. A connection no call's
thing is, is weighed by the capabilities that act in it or look things up in it, as its kind
declares it can be (ADR-0364 §3:3): the schedule by the Task Scheduler's calls, the approvals
by ``request_approval``, and the search and forecast accounts by the capability their caller
names for each. Any other, such as an event's place, could be used only as an input's own.

A filter shows what a work could use and never why (ADR-0368 §8:4): nothing here is rendered,
and every call is still checked when made, whatever was offered or shown (§8:5).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.core.types import (
    APPROVALS_CONNECTION,
    CHECK_NEEDS_A_YES,
    OWN_CHAT_CONNECTION,
    SCHEDULE_CONNECTION,
    CallCheck,
    CallCheckKind,
    CallKind,
    CheckedFor,
    CheckedForKind,
    CheckOutcomeKind,
    CheckRun,
    PeopleSet,
)
from ai_assistant.orchestration.approvals import (
    APPROVAL_CAPABILITIES,
    REQUEST_APPROVAL_CAPABILITY,
)
from ai_assistant.orchestration.call_kinds import BROKEN, sorted_kind
from ai_assistant.orchestration.channel_kinds import (
    EMAIL_ACCOUNT_KIND,
    asked_on_a_card,
    takes_text,
)
from ai_assistant.orchestration.message_tools import (
    EMAIL_CAPABILITY,
    REPLY_KIND,
    TEXT_CALL,
    TEXT_CAPABILITY,
    TO_CONTACT_KIND,
    TO_HOUSEHOLD_KIND,
    TO_SELF_KIND,
    text_kind,
)
from ai_assistant.orchestration.permission_check import (
    CheckSubject,
    call_thing,
    check_call,
    checked,
    place_connection,
    table_of,
)
from ai_assistant.orchestration.renames import current_name
from ai_assistant.orchestration.task_scheduler import TASK_SCHEDULER_CAPABILITIES
from ai_assistant.orchestration.work_facts import tap_runs_for

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Iterator, Sequence

    from ai_assistant.core.types import KindTable, ToolDefinition
    from ai_assistant.orchestration.approvals import Ticket
    from ai_assistant.orchestration.planning import ConnectionShown

__all__ = [
    "CouldUse",
    "WorkAuthority",
    "capabilities_it_could_use",
    "connection_key",
    "connections_it_could_use",
    "could_allow",
    "could_reply",
    "records_it_needs",
    "reply_kinds",
    "ticket_could_run",
]

_log = structlog.get_logger(__name__)

#: The calls a card never asks about: ``request_approval`` itself (ADR-0361 §2:9). One
#: that needs a yes is not done. A ``send_text`` is asked about as any call is (ADR-0408
#: §2:2), save into a place no card can name (:func:`_a_card_could_ask`).
_NEVER_ASKED: Final = frozenset({REQUEST_APPROVAL_CAPABILITY})

#: The calls that run only in a person's work, whatever their bar: ``request_approval``
#: asks the work's person for a yes (ADR-0361 §2:5), and the Task Scheduler's calls run
#: only in an activation offered spawn, a person's (ADR-0350 §3:4, ADR-0368 §9:5). Anyone's
#: voice may make them in a person's work (ADR-0407 §8:2); a work that is no person's has
#: no one to ask and no task list.
_A_PERSONS_WORK_ALONE: Final = TASK_SCHEDULER_CAPABILITIES | {REQUEST_APPROVAL_CAPABILITY}

#: The outcomes that leave a call not done, whoever would be asked (ADR-0367 §4:2).
_REFUSED: Final = frozenset({CheckOutcomeKind.NOT_DONE_LIMIT, CheckOutcomeKind.NOT_DONE_NO_GRANT})


@dataclass(frozen=True, slots=True)
class WorkAuthority:
    """What a work's calls are checked against, and whose yes a card in it asks.

    Attributes:
        tables: Every held kind's table, as the table store lists them; ``None`` where they
            could not be read, so the check would not run and no call it reaches is done.
        subject: Whom the check runs for in the work, at what level (ADR-0368 §7), as the
            authorizer is handed it.
        person: The person whose work it is, whom a card in it asks; ``None`` where it is
            no person's, which asks no one (ADR-0368 §7:4, §9:5).
        replies: Where ADR-0397's check decides, each place that takes a text a message is
            a reply into (§6:3, §6:6, ADR-0407 §8:5), with ``send_text``'s ``reply`` kind,
            and, in a person's work, each place it may write into that is that person's
            own, with its ``to_self`` kind (ADR-0418 §4:8, :func:`reply_kinds`); and then
            ADR-0367 §4:7's exemption is read nowhere. ``None``, the default, while the
            check counts, as built.
        audience: A place's audience as the hub looks it up (ADR-0393 §3:2), by which a
            ``send_text`` into a place that is no reply's and no person's own is sorted
            (ADR-0418 §4:8); ``None`` where none is attached, and then such a text is
            weighed under each of the two kinds an audience could sort it into.
    """

    tables: tuple[KindTable, ...] | None
    subject: CheckSubject
    person: str | None
    replies: Mapping[str, str] | None = None
    audience: Callable[[str], PeopleSet] | None = None

    @property
    def decides(self) -> bool:
        """Whether ADR-0397's check decides, so the reply kind replaces the exemption."""
        return self.replies is not None


def reply_kinds(replies: Iterable[str], own: Iterable[str] = ()) -> dict[str, str]:
    """Each place a message into which is weighed under a kind of its own (ADR-0418 §4:8).

    Args:
        replies: The places a message is a reply into: each one a work's own inputs came
            from, in an approval's work each one an input of the asking activation came
            from (ADR-0397 §6:3, §6:6), and in a task's work each one on its place list
            (ADR-0407 §8:5).
        own: In a person's work, each place it may write into that is that person's own
            (ADR-0411 §2:3).

    Returns:
        Each such place that takes a text, once, in order, with its kind's name: ``reply``
        for a reply's, which decides first, and ``to_self`` for a person's own.
    """
    held: dict[str, str] = {}
    for place in replies:
        if takes_text(place):
            held.setdefault(place, REPLY_KIND)
    for place in own:
        if takes_text(place):
            held.setdefault(place, TO_SELF_KIND)
    return held


def _kinds(tool: ToolDefinition) -> tuple[CallKind, ...]:
    """Every kind a call of ``tool`` could be sorted into: each its declaration names."""
    return tuple(CallKind(capability=tool.capability, name=one) for one in tool.kinds or ())


def _text_place(key: str) -> str:
    """A place of the connection ``key``, for its audience (ADR-0393 §3:2).

    The connection's own place, or a conversation of the system's own chat, every one of
    which has its kind's audience.
    """
    return f"{OWN_CHAT_CONNECTION}:" if key == OWN_CHAT_CONNECTION else key


def _kinds_into(
    authority: WorkAuthority, tool: ToolDefinition, *, thing: str | None, place: str | None
) -> tuple[CallKind, ...]:
    """The kinds a call of ``tool`` on ``thing`` is weighed under (ADR-0418 §4:5, §4:8).

    A ``send_text`` goes into one place, so it is weighed under the one kind that place
    sorts it into, as the authorizer sorts it: its kind among the authority's replies where
    it is one, else by its audience, ``to_household`` or ``to_contact``, and under no kind
    where the audience gives none. Where no audience is attached, under each of those two.
    Any other call is weighed under each kind its declaration names, whose sorting reads
    values the offer does not hold.
    """
    if str(tool.capability) != TEXT_CAPABILITY or thing is None:
        return _kinds(tool)
    target = _text_place(thing) if place is None else place
    held = (authority.replies or {}).get(target)
    if held is not None:
        names: tuple[str, ...] = (held,)
    elif authority.audience is None:
        names = (TO_HOUSEHOLD_KIND, TO_CONTACT_KIND)
    else:
        name = text_kind(
            reply=False,
            own_requester=False,
            audience=authority.audience(target),
            household=PeopleSet.owner(),
        )
        names = () if name is None else (name,)
    declared = tool.kinds or ()
    return tuple(CallKind(capability=tool.capability, name=one) for one in names if one in declared)


def _comes_to_a_run(
    made: CallCheck,
    *,
    capability: str,
    person: str | None,
    thing: str | None,
    whose: Mapping[str, str] | None,
) -> bool:
    """Whether a checked call could run: allowed, or by a card in a person's work.

    A call of :data:`_A_PERSONS_WORK_ALONE` runs only in a person's work, whatever its bar.
    """
    if made.kind is not CallCheckKind.CHECKED:
        return False
    if capability in _A_PERSONS_WORK_ALONE and person is None:
        return False
    kinds = {one.outcome.kind for one in made.runs}
    needs = frozenset(kinds & CHECK_NEEDS_A_YES)
    if kinds & _REFUSED or not needs:
        return not kinds & _REFUSED
    return _a_card_could_ask(needs, capability=capability, person=person, thing=thing, whose=whose)


def _a_card_could_ask(
    needs: frozenset[CheckOutcomeKind],
    *,
    capability: str,
    person: str | None,
    thing: str | None,
    whose: Mapping[str, str] | None,
) -> bool:
    """Whether a call needing a yes could be asked about, and by whose yes it would run.

    The authorizer's ``_yes_needed``: no card in a work that is no person's (ADR-0368 §7:4)
    or for a call never asked about; a shortfall's card goes to the work's person (ADR-0367
    §5:3); a grant that asks needs the yes of whoever the call's thing belongs to, by its
    record (§5:6, ADR-0381 §6:1), or for a call with no thing the work's person's (§6:2).
    Where no record is handed in, as for the offer, which reads none (§6:4), a card is one
    this work could make. A ``send_text`` is asked about only into a connection whose kind
    a card can name it by, never the system's own chat (ADR-0408 §3:6, §3:7).
    """
    if capability in _NEVER_ASKED or person is None:
        return False
    if capability == TEXT_CAPABILITY and (thing is None or not asked_on_a_card(thing)):
        return False
    if CheckOutcomeKind.NEEDS_YES_SHORTFALL in needs or thing is None or whose is None:
        return True
    return whose.get(thing) == person


def _checked(
    table: KindTable | None, *, subject: CheckSubject, confirmed: bool = False
) -> CallCheck:
    """The check for one call, recorded as failed where it raises, which fails closed."""
    try:
        return checked(table, subject=subject, confirmed=confirmed)
    except Exception:  # a check that raises is no outcome, and leaves the call unusable
        _log.warning("could_use_failed", stage="planning", reason="defect")
        return CallCheck(kind=CallCheckKind.FAILED)


def could_allow(
    authority: WorkAuthority,
    tool: ToolDefinition,
    *,
    thing: str | None,
    whose: Mapping[str, str] | None = None,
    place: str | None = None,
) -> bool:
    """Whether a call of ``tool`` on ``thing`` could run in the work, by the check or a card.

    Weighed under the kinds :func:`_kinds_into` gives, and could run where a call of any
    could (ADR-0418 §4:5, §6:21): a ``send_text`` under the one its place sorts it into,
    any other call under each its declaration names. ``request_approval`` is never checked
    on its own kinds (§4:2): it could run in a person's work whose check runs for someone,
    its nested call checked when made; for no one alone, no row is read for any call it
    could ask about (§10:2), so it could not.

    Args:
        authority: What the work's calls are checked against.
        tool: The declaration the call would be selected under.
        thing: The call's thing (ADR-0376 §2:3), or ``None``.
        whose: The person each connection's record names, as read; ``None`` where no
            record is read. A connection with no entry has no record, and is no one's
            (ADR-0381 §5:1).
        place: For a ``send_text``, the place it goes into, where one is in hand; else a
            place of the connection ``thing`` names.

    Returns:
        Whether it could run.
    """
    tables = authority.tables
    if tables is None:
        return False
    capability = str(tool.capability)
    if capability == REQUEST_APPROVAL_CAPABILITY:
        return authority.person is not None and any(
            one.kind is not CheckedForKind.NO_ONE for one in authority.subject.runs
        )
    return any(
        _comes_to_a_run(
            _checked(table_of(tables, kind), subject=authority.subject),
            capability=capability,
            person=authority.person,
            thing=thing,
            whose=whose,
        )
        for kind in _kinds_into(authority, tool, thing=thing, place=place)
    )


def _reply_run(table: KindTable | None, *, one: CheckedFor) -> CheckRun:
    """One run of the check on a reply, read of its kind's rows (ADR-0418 §4:8, §10:2).

    In a work whose facts give no authority the check runs for a reply as for a member of
    anyone at none (ADR-0397 §6:5), as the authorizer's deciding check has it.
    """
    checked_for = CheckedFor.anyone() if one.kind is CheckedForKind.NO_ONE else one
    return CheckRun(checked_for=checked_for, outcome=check_call(table, checked_for=checked_for))


def could_reply(authority: WorkAuthority, tool: ToolDefinition, *, place: str) -> bool:
    """Whether a message of ``tool`` into ``place`` could run as a reply (ADR-0397 §6:3).

    Only where the check decides and ``place`` is one :attr:`WorkAuthority.replies` holds:
    checked for each one the work's subject names, against the rows of the kind it holds
    the place under, ``reply`` or ``to_self`` (ADR-0418 §4:8). It could run where every run
    allows it; one needing a yes is no reply that runs, a round's own message being never
    asked about (ADR-0397 §3:6) and a ``send_text`` only through ``request_approval``
    (ADR-0408 §2:1), which the card check counts apart. Tables that could not be read leave
    it unusable, as every call.

    Args:
        authority: What the work's calls are checked against.
        tool: The declaration the message would be sent under, ``send_text``'s.
        place: The place it goes into, as an effect record names it.

    Returns:
        Whether it could run.
    """
    replies = authority.replies
    name = None if replies is None else replies.get(place)
    if name is None or authority.tables is None or name not in (tool.kinds or ()):
        return False
    table = table_of(authority.tables, CallKind(capability=tool.capability, name=name))
    try:
        made = CallCheck(
            kind=CallCheckKind.CHECKED,
            runs=tuple(_reply_run(table, one=one) for one in authority.subject.runs),
        )
    except Exception:  # a check that raises is no outcome, and leaves the message unusable
        _log.warning("could_use_failed", stage="planning", reason="defect")
        return False
    return _comes_to_a_run(
        made,
        capability=str(tool.capability),
        person=authority.person,
        thing=connection_key(place),
        whose=None,
    )


def ticket_could_run(
    authority: WorkAuthority, ticket: Ticket, *, whose: Mapping[str, str] | None = None
) -> bool:
    """Whether a ticket the work holds could run its call (ADR-0418 §6:9, §10:2).

    Checked for the person whose tap approved it at ``confirmed``, the tap having arrived
    at ``normal`` or above, under the kind its call is sorted into: from its values, or,
    for a ``send_text``, from the place the request records, as :func:`_kinds_into` sorts
    a text into it in this work (ADR-0418 §4:8), and a text recording no place under none.
    It runs where the check allows it.

    Args:
        authority: What the work's calls are checked against: its tables and its person.
        ticket: The ticket.
        whose: Kept for the caller's shape; no outcome under a ticket reads a record.

    Returns:
        Whether it could run.
    """
    del whose
    answer = ticket.request.answer
    tables = authority.tables
    if tables is None or answer is None:
        return False
    call = ticket.request.call
    kinds: tuple[CallKind, ...]
    if str(call.tool.capability) == TEXT_CAPABILITY:
        place = call.place
        if place is None:
            return False
        kinds = _kinds_into(authority, call.tool, thing=connection_key(place), place=place)
    else:
        sorted_into = sorted_kind(call.tool, call.values)
        if sorted_into is BROKEN:
            return False
        kinds = _kinds(call.tool) if sorted_into is None else (sorted_into,)
    tapper = CheckSubject(runs=(tap_runs_for(answer),))
    for kind in kinds:
        made = _checked(table_of(tables, kind), subject=tapper, confirmed=True)
        # A check that did not run to an outcome leaves the call not done (ADR-0367 §4:2).
        if made.kind is CallCheckKind.CHECKED and all(one.outcome.allows for one in made.runs):
            return True
    return False


def connection_key(place: str) -> str:
    """The connection a place is in, or the place where it is in none (ADR-0376 §2:4).

    The system's own chat is one connection, whichever conversation; the schedule and the
    approvals are keyed by their places.
    """
    connection = place_connection(place)
    return place if connection is None else connection


def _by_capability(declarations: Iterable[ToolDefinition]) -> dict[str, list[ToolDefinition]]:
    held: dict[str, list[ToolDefinition]] = {}
    for one in declarations:
        held.setdefault(str(one.capability), []).append(one)
    return held


def _things(capability: str, had: Sequence[ConnectionShown]) -> tuple[str | None, ...]:
    """Every thing a call of ``capability`` could have, among the connections the hub has."""
    if capability == TEXT_CAPABILITY:
        return tuple(
            dict.fromkeys(
                (
                    OWN_CHAT_CONNECTION,
                    *(connection_key(one.place) for one in had if takes_text(one.place)),
                )
            )
        )
    if capability == EMAIL_CAPABILITY:
        return tuple(
            dict.fromkeys(
                connection_key(one.place) for one in had if one.account == EMAIL_ACCOUNT_KIND
            )
        )
    return (None,)


def capabilities_it_could_use(
    authority: WorkAuthority,
    declarations: Sequence[ToolDefinition],
    *,
    had: Sequence[ConnectionShown],
    own_place: bool,
    tickets: Sequence[Ticket] = (),
) -> frozenset[str]:
    """The capabilities a work's authority could use, by name (ADR-0368 §8:1).

    A capability where a call of one of its declarations, on some thing such a call could
    have among the connections the hub has, could run (:func:`could_allow`; no record is
    read, ADR-0381 §6:4); ``send_text`` wherever the work has a place its own input came
    from, which the check would not reach (ADR-0367 §4:7), while ADR-0397's check counts,
    and once it decides, where a reply could run under its place's reply line
    (:func:`could_reply`, §6:3); and the capability of each ticket it holds that could run
    its call (:func:`ticket_could_run`).

    Args:
        authority: What the work's calls are checked against.
        declarations: Every declaration the hub offers.
        had: The connections the hub has, as the Connections section was built, before
            anything filtered it.
        own_place: Whether the work has a place one of its own inputs came from; read only
            while the check counts.
        tickets: The tickets the work holds.

    Returns:
        Each capability it could use.
    """
    usable: set[str] = set()
    for capability, tools in _by_capability(declarations).items():
        if capability == TEXT_CAPABILITY and (
            any(
                could_reply(authority, tool, place=place)
                for tool in tools
                for place in authority.replies or ()
            )
            if authority.decides
            else own_place
        ):
            usable.add(capability)
            continue
        if any(
            could_allow(authority, tool, thing=thing)
            for tool in tools
            for thing in _things(capability, had)
        ):
            usable.add(capability)
    usable.update(
        current_name(str(one.request.call.tool.capability))
        for one in tickets
        if ticket_could_run(authority, one)
    )
    return frozenset(usable)


@dataclass(frozen=True, slots=True)
class CouldUse:
    """The connections a work's authority could use, read for the section and the search.

    A place is shown only on positive evidence (ADR-0368 §8:2): one of the work's own
    inputs came from it, in an approval's work an input of the asking activation came from
    it (ADR-0382 §2:5), each once ADR-0397's check decides only where a reply into it could
    run (:func:`could_reply`), or it is in a connection the work could use. A place outside the
    connections weighed, such as one an item names by ``where`` that the hub no longer
    lists, is weighed when it is asked about by the same rules: a place that takes a text
    message by ``send_text`` into it, which no record bears on, since a message is never
    asked about; any other is one no call of the work is made on, and is not shown.

    Attributes:
        connections: Each connection it could use, keyed by :func:`connection_key`.
        own: Each place one of its own inputs came from, which it could use whatever the
            check would make of a call into it (ADR-0367 §4:7), while ADR-0397's check
            counts; once it decides, each place a reply into which could run under its
            reply line (§6:3, §6:6), the asking activation's places among them.
        weighed: Each connection, by key, already weighed into ``connections``.
        authority: What the work's calls are checked against, for a place not weighed;
            ``None`` weighs none, so only ``connections``, ``own`` and ``asked`` are shown.
        asked: In an approval's work, each place an input of the asking activation came
            from, which it could use as it could ``own`` (ADR-0382 §2:1, §2:5), while the
            check counts; empty for every other work, and once it decides, when such a
            place is in ``own`` only as a reply into it could run.
        owner_of: Once the check decides, whose own place a place is (ADR-0411 §2:2), read
            through the one reader of it, for a place a search reaches that the authority's
            replies do not hold (:meth:`finds`); ``None`` reads none.
        requesters: The persons among the activation's requesters, as the check reads
            them, a place owned by one of whom is sorted into ``to_self`` (ADR-0418 §4:8).
        texts: Whether the work could use ``send_text`` on some place it was weighed for,
            as :func:`capabilities_it_could_use` offers it: where it could not, it is not
            offered, so no place a search reaches is one the work could use by it.
    """

    connections: frozenset[str]
    own: frozenset[str]
    weighed: frozenset[str] = frozenset()
    authority: WorkAuthority | None = None
    asked: frozenset[str] = frozenset()
    owner_of: Callable[[str], Awaitable[str | None]] | None = None
    requesters: frozenset[str] = frozenset()
    texts: bool = True

    def shows(self, place: str) -> bool:
        """Whether the place may be shown to the work.

        Once ADR-0397's check decides, a place among the authority's replies is shown only
        as ``own`` holds it: a text into it is sorted into its reply's or its person's own
        kind (ADR-0418 §4:8), never the kind its connection was weighed under.
        """
        if place in self.own or place in self.asked:
            return True
        authority = self.authority
        if authority is not None and place in (authority.replies or {}):
            return False
        key = connection_key(place)
        if key in self.connections:
            return True
        if key in self.weighed or self.authority is None or not takes_text(place):
            return False
        return could_allow(self.authority, TEXT_CALL, thing=key, place=place)

    async def finds(self, place: str) -> bool:
        """Whether a connections search may find the place (ADR-0368 §8:2).

        As :meth:`shows`, save a place that takes a text, which the authority's replies do
        not hold, and that is the own place of a person among the requesters: a text into
        it is sorted into ``to_self`` (ADR-0418 §4:8), as the check sorts it, so it is
        found only where a text of that kind could run there, whatever its connection was
        weighed as, and only where ``send_text`` is one the work could use at all
        (:attr:`texts`), a work's tools being fixed at its first round (ADR-0368 §8:1).
        """
        authority = self.authority
        if (
            authority is None
            or authority.replies is None
            or self.owner_of is None
            or place in self.own
            or place in self.asked
            or place in authority.replies
            or not takes_text(place)
        ):
            return self.shows(place)
        owner = await self.owner_of(place)
        if owner is None or owner not in self.requesters:
            return self.shows(place)
        if not self.texts:
            return False
        owned = replace(authority, replies={**authority.replies, place: TO_SELF_KIND})
        return could_reply(owned, TEXT_CALL, place=place)


def _acting_in(
    entry: ConnectionShown, accounts: Mapping[str, str]
) -> tuple[frozenset[str], str | None]:
    """The capabilities whose calls are on ``entry``, and the thing such a call has."""
    key = connection_key(entry.place)
    if takes_text(entry.place):
        return frozenset({TEXT_CAPABILITY}), key
    if entry.account == EMAIL_ACCOUNT_KIND:
        return frozenset({EMAIL_CAPABILITY}), key
    if entry.account is not None:
        named = accounts.get(entry.account)
        return (frozenset() if named is None else frozenset({named})), None
    if key == SCHEDULE_CONNECTION:
        return TASK_SCHEDULER_CAPABILITIES, None
    if key == APPROVALS_CONNECTION:
        return APPROVAL_CAPABILITIES, None
    return frozenset(), None


def connections_it_could_use(  # noqa: PLR0913 — the authority, what the hub has, and each reading a connection takes
    authority: WorkAuthority,
    had: Sequence[ConnectionShown],
    *,
    declarations: Sequence[ToolDefinition],
    accounts: Mapping[str, str],
    own: Collection[str],
    whose: Mapping[str, str],
    tickets: Sequence[Ticket] = (),
    asked: Collection[str] = (),
    owner_of: Callable[[str], Awaitable[str | None]] | None = None,
    requesters: frozenset[str] = frozenset(),
    texts: bool | None = None,
) -> CouldUse:
    """The connections a work's authority could use (ADR-0368 §8:2, ADR-0381 §6:3).

    Each connection the hub has on which some call of the work could run
    (:func:`could_allow`), or which a ticket it holds could run its call on
    (:func:`ticket_could_run`), each record read as ``whose`` hands it in; the system's own
    chat weighed whether or not a conversation of it is listed, since a search finds them;
    each place its own input came from; and, in an approval's work, each place an input of
    the asking activation came from (ADR-0382 §2:5). Once ADR-0397's check decides, each of
    those last two only where a reply into it could run (:func:`could_reply`), whose places
    are the authority's (:attr:`WorkAuthority.replies`), not ``own`` and ``asked``.

    Args:
        authority: What the work's calls are checked against.
        had: The connections the hub has, as the Connections section was built.
        declarations: Every declaration the hub offers, ``send_text``'s included.
        accounts: For each account kind whose calls carry no thing, the capability its
            calls are made under, such as the search account's search.
        own: Each place one of the work's own inputs came from.
        whose: The person each connection's record names, as read; a connection missing
            from it has no record (ADR-0381 §5:1).
        tickets: The tickets the work holds.
        asked: In an approval's work, each place an input of the asking activation came
            from (ADR-0382 §2:1); empty for every other work.
        owner_of: Whose own place a place is, for a place a search reaches
            (:attr:`CouldUse.owner_of`); ``None`` reads none.
        requesters: The persons among the activation's requesters, as the check reads them.
        texts: Whether the work's first round offered ``send_text``, where it was briefed;
            ``None`` weighs it as :func:`capabilities_it_could_use` would offer it now.

    Returns:
        What the work could use, and what it may not be shown.
    """
    tools = _by_capability((*declarations, TEXT_CALL))
    acted_on: dict[str, tuple[frozenset[str], str | None]] = {
        OWN_CHAT_CONNECTION: (frozenset({TEXT_CAPABILITY}), OWN_CHAT_CONNECTION)
    }
    for entry in had:
        capabilities, thing = _acting_in(entry, accounts)
        declared = frozenset(one for one in capabilities if one in tools)
        if declared:
            acted_on.setdefault(connection_key(entry.place), (declared, thing))
    usable = {
        key
        for key, (capabilities, thing) in acted_on.items()
        if any(
            could_allow(authority, tool, thing=thing, whose=whose)
            for capability in sorted(capabilities)
            for tool in tools[capability]
        )
    }
    for ticket in tickets:
        if ticket_could_run(authority, ticket, whose=whose):
            usable.update(_ticketed(ticket, acted_on))
    if authority.decides:
        own = [
            place
            for place in authority.replies or ()
            if any(could_reply(authority, tool, place=place) for tool in tools[TEXT_CAPABILITY])
        ]
        asked = ()
    # As :func:`capabilities_it_could_use` offers ``send_text`` once the check decides: a
    # reply into a place, or a text into a person's own, that could run, or a connection
    # taking a text that could be used.
    if texts is None:
        texts = bool(own) or any(
            TEXT_CAPABILITY in acted_on[key][0] for key in usable if key in acted_on
        )
    return CouldUse(
        connections=frozenset(usable),
        own=frozenset(own),
        texts=texts,
        weighed=frozenset(acted_on),
        authority=authority,
        asked=frozenset(asked),
        owner_of=owner_of,
        requesters=requesters,
    )


def _ticketed(
    ticket: Ticket, acted_on: Mapping[str, tuple[frozenset[str], str | None]]
) -> set[str]:
    """The connections a ticket's call is on: its thing, or each its capability acts in."""
    call = ticket.request.call
    capability = current_name(str(call.tool.capability))
    thing = call_thing(str(call.tool.capability), binding=call.binding, place=call.place)
    if thing is not None:
        return {thing}
    return {key for key, (capabilities, _) in acted_on.items() if capability in capabilities}


class _Asked(Mapping[str, str]):
    """A mapping holding no record, which notes each connection a reading asks about."""

    def __init__(self) -> None:
        self.asked: set[str] = set()

    def __getitem__(self, key: str) -> str:
        self.asked.add(key)
        raise KeyError(key)

    def __iter__(self) -> Iterator[str]:
        return iter(())

    def __len__(self) -> int:
        return 0


def records_it_needs(  # noqa: PLR0913 — as connections_it_could_use takes them
    authority: WorkAuthority,
    had: Sequence[ConnectionShown],
    *,
    declarations: Sequence[ToolDefinition],
    accounts: Mapping[str, str],
    own: Collection[str],
    tickets: Sequence[Ticket] = (),
) -> frozenset[str]:
    """The connections whose records :func:`connections_it_could_use` would read.

    Only those on which an outcome needs the yes of whoever the call's thing belongs to,
    the one outcome that reads a record (ADR-0381 §6:1, §6:3); none where every outcome is
    decided without one, so a caller reads only these.
    """
    asked = _Asked()
    connections_it_could_use(
        authority,
        had,
        declarations=declarations,
        accounts=accounts,
        own=own,
        whose=asked,
        tickets=tickets,
    )
    return frozenset(asked.asked)
