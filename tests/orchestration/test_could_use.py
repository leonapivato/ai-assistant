"""What a work's authority could use: the offer and the connections it is shown (ADR-0368 §8).

The reading is a function of the kinds' tables, the declarations and whom the check runs
for, using the one check read of rows (ADR-0418 §6:21, §10:2), a tool weighed under each
kind its declaration names, with what an outcome comes to mirrored from the authorizer:
allowed is usable; no row read is not; a yes is usable only by a card in a person's work,
never for a message or ``request_approval``; a ticket the work holds is checked for its
tapper at confirmed (§10:2); and a reply into the work's own place is outside the check
(ADR-0367 §4:7) while the check counts. The tables are ADR-0418 §3's starting values,
``starting_tables`` gives them, the search's as with a cost entered (§3:15).
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Final

import pytest
from understanding_support import OWNERS_SIGHT, bound_stores

from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    APPROVALS_CONNECTION,
    HUB_ENTITY_ID,
    LOWERS_NOTHING,
    OWN_CHAT_CONNECTION,
    OWNER_PERSON_ID,
    SCHEDULE_CONNECTION,
    UNKNOWN,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    CallKind,
    CheckedFor,
    KindTable,
    PeopleSet,
    RequestedCall,
    Row,
    StartingTable,
    Sureness,
    TicketState,
    Viewers,
    converted_score,
)
from ai_assistant.orchestration import could_use
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL, Ticket
from ai_assistant.orchestration.channel_kinds import (
    ACCOUNT_KINDS,
    CONNECTION_KINDS,
    connection_kind,
    takes_text,
)
from ai_assistant.orchestration.could_use import (
    CouldUse,
    WorkAuthority,
    capabilities_it_could_use,
    connection_key,
    connections_it_could_use,
    records_it_needs,
    reply_kinds,
    ticket_could_run,
)
from ai_assistant.orchestration.lookups import ConnectionSearch
from ai_assistant.orchestration.message_tools import (
    REPLY_KIND,
    TEXT_CALL,
    TO_CONTACT_KIND,
    TO_HOUSEHOLD_KIND,
    TO_SELF_KIND,
)
from ai_assistant.orchestration.permission_check import CheckSubject
from ai_assistant.orchestration.planning import ConnectionShown
from ai_assistant.orchestration.remembering import REMEMBER_CANDIDATE
from ai_assistant.orchestration.task_scheduler import TASK_SCHEDULER_CALLS
from ai_assistant.permissions.starting_tables import starting_tables
from ai_assistant.testing import OWNERS_SCORE, FakeConversationStore, FakeMemoryStore
from ai_assistant.testing.parties import tap_read_as
from ai_assistant.testing.scores import OWNERS_SAY, OWNERS_STAMPS
from ai_assistant.testing.searching import FAKE_WEB_SEARCH
from ai_assistant.tools.send_email import EMAIL

_AT: Final = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)
_HERE: Final = "conversation:c-here"
_OTHER: Final = "conversation:c-other"
_LINE: Final = "telegram:line"
_MAIL: Final = "account:mail"
_SEARCH: Final = "account:search"

#: Every declaration a hub offers, as these cases have it: a weak bar, a bar of none, a normal
#: one, the Task Scheduler's, ``request_approval`` and ``send_text``.
_DECLARED: Final = (
    REMEMBER_CANDIDATE,
    FAKE_WEB_SEARCH,
    EMAIL,
    *TASK_SCHEDULER_CALLS,
    REQUEST_APPROVAL,
    TEXT_CALL,
)
_ACCOUNTS: Final = {"search": str(FAKE_WEB_SEARCH.capability)}

#: The connections the hub has, as the section is built before anything filters it.
_HAD: Final = (
    ConnectionShown(place=_HERE, kind=CONNECTION_KINDS["conversation"]),
    ConnectionShown(place=_OTHER, kind=CONNECTION_KINDS["conversation"]),
    ConnectionShown(place=_LINE, kind=CONNECTION_KINDS["telegram"]),
    ConnectionShown(place=SCHEDULE_CONNECTION, kind=CONNECTION_KINDS["task_scheduler"]),
    ConnectionShown(place=APPROVALS_CONNECTION, kind=CONNECTION_KINDS["approvals"]),
    ConnectionShown(place=_MAIL, kind=ACCOUNT_KINDS["email"], account="email"),
    ConnectionShown(place=_SEARCH, kind=ACCOUNT_KINDS["search"], account="search"),
)
_EVERY_CAPABILITY: Final = frozenset(str(one.capability) for one in _DECLARED)


_SEARCH_KIND: Final = CallKind(capability=str(FAKE_WEB_SEARCH.capability), name="any")
_TEXT_KINDS: Final = tuple(
    CallKind(capability=str(TEXT_CALL.capability), name=one) for one in TEXT_CALL.kinds or ()
)


def _table(start: StartingTable) -> KindTable:
    """A kind's table holding its starting rows, as the store first writes them."""
    rows: list[Row] = []
    if start.default_threshold is not None:
        rows.append(
            Row(
                id=f"row:{start.kind.capability}/{start.kind.name}/default",
                kind=start.kind,
                subject=ANY_KNOWN_SPEAKER,
                threshold=start.default_threshold,
                made_by=HUB_ENTITY_ID,
                made_at=_AT,
            )
        )
    if start.unknown_may:
        rows.append(
            Row(
                id=f"row:{start.kind.capability}/{start.kind.name}/unknown",
                kind=start.kind,
                subject=UNKNOWN,
                made_by=HUB_ENTITY_ID,
                made_at=_AT,
            )
        )
    return KindTable(kind=start.kind, rows=tuple(rows), audience=Viewers.no_one())


#: §3:15: the search, its cost entered, starts as §3's table gives it, anyone.
_TABLES: Final = tuple(
    _table(
        StartingTable(
            kind=one.kind,
            default_threshold=Sureness.WEAK,
            unknown_may=True,
            audience=Viewers.no_one(),
        )
        if one.kind == _SEARCH_KIND
        else one
    )
    for one in starting_tables(_DECLARED)
)


def _emptied(*kinds: CallKind) -> tuple[KindTable, ...]:
    """:data:`_TABLES`, each of ``kinds`` left with no rows: nobody may call it (ADR-0415 §3:5)."""
    return tuple(
        KindTable(kind=one.kind, rows=(), audience=Viewers.no_one()) if one.kind in kinds else one
        for one in _TABLES
    )


def _owner(level: Sureness, tables: tuple[KindTable, ...] = _TABLES) -> WorkAuthority:
    return WorkAuthority(
        tables=tables,
        subject=CheckSubject(runs=(CheckedFor.for_person(OWNER_PERSON_ID, level),)),
        person=OWNER_PERSON_ID,
    )


def _no_ones(runs: CheckedFor, tables: tuple[KindTable, ...] = _TABLES) -> WorkAuthority:
    return WorkAuthority(tables=tables, subject=CheckSubject(runs=(runs,)), person=None)


def _shown(could: CouldUse) -> list[str]:
    return [one.place for one in _HAD if could.shows(one.place)]


def _connections(
    authority: WorkAuthority, *, whose: dict[str, str] | None = None, own: tuple[str, ...] = ()
) -> CouldUse:
    return connections_it_could_use(
        authority,
        _HAD,
        declarations=_DECLARED,
        accounts=_ACCOUNTS,
        own=own,
        whose={} if whose is None else whose,
    )


def _capabilities(
    authority: WorkAuthority, *, own_place: bool = True, tickets: tuple[Ticket, ...] = ()
) -> frozenset[str]:
    return capabilities_it_could_use(
        authority, _DECLARED, had=_HAD, own_place=own_place, tickets=tickets
    )


def test_the_owner_at_normal_could_use_everything_the_starting_rows_hold() -> None:
    """With the starting rows, the owner at normal could use every capability and connection,
    the email by a card, its kind starting at confirmed."""
    authority = _owner(Sureness.NORMAL)

    assert _capabilities(authority) == _EVERY_CAPABILITY
    assert _shown(_connections(authority)) == [one.place for one in _HAD]


def test_the_owner_at_weak_could_use_a_kind_above_weak_by_a_card() -> None:
    """ADR-0367 §5:3: a shortfall is a card to the work's person, so it is still usable."""
    authority = _owner(Sureness.WEAK)

    assert _capabilities(authority) == _EVERY_CAPABILITY
    assert _shown(_connections(authority)) == [one.place for one in _HAD]


def test_an_unidentified_senders_work_could_use_what_unknown_may() -> None:
    """ADR-0368 §7:2, §10:2: anyone's voice is Unknown, who reads Unknown's row alone: the
    search, its cost entered, and ``send_text``'s kinds that start as anyone (ADR-0415 §5:7,
    §5:8), into its own place or not; and their connections. ``request_approval`` and
    ``list_tasks`` run only in a person's work (ADR-0361 §2:5, ADR-0350 §3:4)."""
    authority = _no_ones(CheckedFor.anyone())

    assert _capabilities(authority) == {"send_text", "search_web"}
    assert _capabilities(authority, own_place=False) == {"send_text", "search_web"}
    could = _connections(authority, own=(_HERE,))
    assert _shown(could) == [_HERE, _OTHER, _LINE, _SEARCH]


def test_a_work_carrying_no_authority_could_use_only_a_reply_into_its_own_place() -> None:
    """ADR-0368 §7:5: no row is read for no one, so only a reply into its own place is
    left while the check counts (§4:7)."""
    authority = _no_ones(CheckedFor.no_one())

    assert _capabilities(authority) == {"send_text"}
    assert _capabilities(authority, own_place=False) == frozenset()
    could = _connections(authority, own=(_HERE,))
    assert _shown(could) == [_HERE]
    assert could.connections == frozenset()


def test_a_kind_with_no_rows_takes_its_capability_out_of_the_offer() -> None:
    """ADR-0415 §3:5: a kind with no rows is one nobody may call, so a capability whose
    every kind has none is not usable."""
    remember = tuple(one.kind for one in _TABLES if one.kind.capability == "remember_fact")

    assert _capabilities(_owner(Sureness.NORMAL, _emptied(*remember))) == (
        _EVERY_CAPABILITY - {"remember_fact"}
    )


def test_one_kind_with_no_rows_leaves_the_capabilitys_other_kinds() -> None:
    """ADR-0418 §4:5: a tool is weighed under each kind it names, so emptying one of
    ``send_text``'s leaves it offered and its connections shown."""
    authority = _owner(Sureness.NORMAL, _emptied(_TEXT_KINDS[-1]))

    assert "send_text" in _capabilities(authority, own_place=False)
    assert _LINE in _shown(_connections(authority))


def _text_kind(name: str) -> CallKind:
    return CallKind(capability=str(TEXT_CALL.capability), name=name)


def _audience(place: str) -> PeopleSet:
    """The line's chat's audience is anyone; every conversation's is the owner alone."""
    return PeopleSet.anyone() if place == _LINE else PeopleSet.owner()


@pytest.mark.parametrize(
    ("emptied", "shown"),
    [
        (TO_CONTACT_KIND, [_HERE, _OTHER]),
        (TO_HOUSEHOLD_KIND, [_LINE]),
    ],
    ids=["contacts emptied", "household emptied"],
)
def test_a_text_on_a_connection_is_weighed_under_the_kind_its_audience_sorts_it_into(
    emptied: str, shown: list[str]
) -> None:
    """ADR-0418 §4:8: a text goes into one place, so a connection is weighed under the one
    kind that place's audience sorts it into, as the authorizer sorts it, never under a
    kind another place's would: a chat whose audience is anyone under ``to_contact``, the
    system's own chat, the owner's alone, under ``to_household``."""
    authority = replace(_owner(Sureness.NORMAL, _emptied(_text_kind(emptied))), audience=_audience)

    could = _connections(authority)

    assert [one for one in _shown(could) if takes_text(one)] == shown
    assert "send_text" in _capabilities(authority, own_place=False)


def test_a_text_whose_place_has_no_kind_it_could_run_under_is_offered_nowhere() -> None:
    """With both kinds an audience sorts a text into emptied, no connection that takes a
    text is usable, and ``send_text`` is offered only into a place of the work's own."""
    tables = _emptied(_text_kind(TO_CONTACT_KIND), _text_kind(TO_HOUSEHOLD_KIND))
    authority = replace(_owner(Sureness.NORMAL, tables), audience=_audience)

    assert not [one for one in _shown(_connections(authority)) if takes_text(one)]
    assert "send_text" not in _capabilities(authority, own_place=False)


def test_a_message_needing_a_yes_is_usable_by_a_card_where_a_card_can_name_its_place() -> None:
    """ADR-0408 §2:2: a ``send_text`` is a tool a work could use by a card, as any call is,
    so where its every kind asks more than the owner has it stays usable into the line's
    chat; never into the system's own chat, whose conversations no card can tell apart
    (§3:7). ``request_approval`` is never checked on its own kinds (ADR-0418 §4:2)."""
    asking = tuple(
        _table(
            StartingTable(
                kind=one,
                default_threshold=Sureness.NORMAL,
                unknown_may=False,
                audience=Viewers.no_one(),
            )
        )
        for one in _TEXT_KINDS
    )
    tables = tuple(one for one in _TABLES if one.kind not in _TEXT_KINDS) + asking
    authority = _owner(Sureness.WEAK, tables)

    usable = _capabilities(authority, own_place=False)

    assert "remember_fact" in usable
    assert "send_text" in usable
    assert "request_approval" in usable
    could = _connections(authority)
    assert OWN_CHAT_CONNECTION not in could.connections
    assert _HERE not in _shown(could)
    assert _LINE in _shown(could)
    assert APPROVALS_CONNECTION in _shown(could)
    assert SCHEDULE_CONNECTION in _shown(could)


def test_tables_that_cannot_be_read_leave_only_the_own_place() -> None:
    """The check would not run, so no call it reaches could be done (ADR-0379 §3:2)."""
    authority = WorkAuthority(
        tables=None,
        subject=CheckSubject(runs=(CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),)),
        person=OWNER_PERSON_ID,
    )

    assert _capabilities(authority) == {"send_text"}
    assert _shown(_connections(authority, own=(_HERE,))) == [_HERE]


def _ticket(level: Sureness) -> Ticket:
    tap = tap_read_as(
        ApprovalGiver.USER_TAP_ON_TELEGRAM_CARD,
        _AT + timedelta(minutes=1),
        person=OWNER_PERSON_ID,
        level=level,
    )
    return Ticket(
        request=ApprovalRequest(
            id="approval:1",
            addressees=(OWNER_PERSON_ID,),
            activation_id="act-asker",
            round="round:ask",
            call=RequestedCall(
                tool=REMEMBER_CANDIDATE,
                values={
                    "fact": "The owner waters the plants on Sundays.",
                    "why": "worth keeping",
                    "rests_on_this_stimulus": True,
                    "episode": "activation:act-asker",
                    "rests_on_outside_content": False,
                },
            ),
            why="You asked me to look it up.",
            written_at=_AT,
            expires_at=_AT + timedelta(hours=24),
            state=ApprovalRequestState.APPROVED,
            answer=tap,
            ticket=TicketState.HELD,
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
    )


@pytest.mark.parametrize(
    ("level", "usable"),
    [(Sureness.NORMAL, True), (Sureness.WEAK, False)],
    ids=["tapped at normal", "tapped below it"],
)
def test_a_ticket_the_work_holds_puts_its_call_in_the_offer_where_the_tap_could_run_it(
    level: Sureness, usable: bool
) -> None:
    """ADR-0418 §10:2: a ticket's call is checked for its tapper at confirmed, whatever the
    work carries, the tap having arrived at normal or above; a tap below it runs nothing."""
    authority = _no_ones(CheckedFor.no_one())

    offered = _capabilities(authority, tickets=(_ticket(level),))

    assert ("remember_fact" in offered) is usable


def _text_ticket(place: str) -> Ticket:
    """A ticket for a text into ``place``, as a request records one (ADR-0408 §3:1)."""
    held = _ticket(Sureness.NORMAL)
    call = RequestedCall(
        tool=TEXT_CALL, values={"connection": "L3", "words": "Running late."}, place=place
    )
    return Ticket(request=held.request.model_copy(update={"call": call}))


def test_a_text_ticket_runs_where_a_kind_of_send_text_holds_a_row_for_its_tapper() -> None:
    """ADR-0418 §10:2: with no audience attached, a text's ticket is weighed under each
    kind an audience could sort it into; with every one emptied, it runs nowhere."""
    held = _no_ones(CheckedFor.no_one())
    emptied = _no_ones(CheckedFor.no_one(), _emptied(*_TEXT_KINDS))

    assert ticket_could_run(held, _text_ticket(_LINE))
    assert not ticket_could_run(emptied, _text_ticket(_LINE))


@pytest.mark.parametrize(
    ("replies", "usable"),
    [((), False), ((_LINE,), True)],
    ids=["into a contact's chat", "a reply into it"],
)
def test_a_text_ticket_is_weighed_under_the_kind_its_recorded_place_sorts_it_into(
    replies: tuple[str, ...], usable: bool
) -> None:
    """ADR-0418 §4:8: a ticket's text goes into the place its request records, sorted as
    the work would sort a text into it: a chat whose audience is anyone, with
    ``to_contact`` emptied, runs nothing, however ``reply`` holds; a reply into it runs."""
    authority = replace(
        _no_ones(CheckedFor.no_one(), _emptied(_text_kind(TO_CONTACT_KIND))),
        replies=reply_kinds(replies),
        audience=_audience,
    )

    assert ticket_could_run(authority, _text_ticket(_LINE)) is usable
    assert (_LINE in _shown(_connections_holding(authority, _text_ticket(_LINE)))) is usable


def test_a_text_ticket_recording_no_place_runs_nothing() -> None:
    held = _text_ticket(_LINE)
    call = held.request.call.model_copy(update={"place": None})
    ticket = Ticket(request=held.request.model_copy(update={"call": call}))

    assert not ticket_could_run(_no_ones(CheckedFor.no_one()), ticket)


def _connections_holding(authority: WorkAuthority, ticket: Ticket) -> CouldUse:
    return connections_it_could_use(
        authority,
        _HAD,
        declarations=_DECLARED,
        accounts=_ACCOUNTS,
        own=(),
        whose={},
        tickets=(ticket,),
    )


def test_a_reply_place_is_shown_only_where_a_reply_into_it_could_run() -> None:
    """ADR-0418 §4:8: once the check decides, a conversation a reply goes into is sorted
    into ``reply``, so with that kind emptied it is not shown, though the system's own chat
    is usable under ``to_household`` and shows every other conversation."""
    authority = replace(
        _owner(Sureness.NORMAL, _emptied(_text_kind(REPLY_KIND))),
        replies=reply_kinds((_HERE,)),
        audience=_audience,
    )

    could = _connections(authority)

    assert OWN_CHAT_CONNECTION in could.connections
    assert not could.shows(_HERE)
    assert could.shows(_OTHER)


def test_a_ticket_whose_check_fails_runs_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """ADR-0367 §4:2: a check that raises is no outcome, so the ticket's call could not
    run, and its capability is not offered for it."""

    def _raises(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError

    monkeypatch.setattr(could_use, "checked", _raises)
    authority = _no_ones(CheckedFor.no_one())

    assert not ticket_could_run(authority, _ticket(Sureness.NORMAL))
    assert "remember_fact" not in _capabilities(authority, tickets=(_ticket(Sureness.NORMAL),))


def test_a_work_of_several_senders_could_use_only_what_every_one_of_them_could() -> None:
    """ADR-0368 §7:3: done only where the check allows it for every one; anyone's voice may
    search, its cost entered, and text where ``send_text``'s kinds start as anyone; and this
    work is no person's, so it may not list tasks (ADR-0350 §3:4)."""
    authority = WorkAuthority(
        tables=_TABLES,
        subject=CheckSubject(
            runs=(
                CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),
                CheckedFor.anyone(),
            )
        ),
        person=None,
    )

    assert _capabilities(authority) == {"send_text", "search_web"}


def test_a_connection_no_call_is_made_on_is_shown_only_as_an_inputs_own() -> None:
    """ADR-0368 §8:2: shown only on positive evidence. On an event's place, or on the
    schedule where no Task Scheduler call is declared, no call is made, so neither is one
    the work could use, the owner's included; its own input's place always is."""
    kind = connection_kind("informational_event:door")
    assert kind is not None
    event = ConnectionShown(place="informational_event:door", kind=kind)

    def could(authority: WorkAuthority) -> CouldUse:
        return connections_it_could_use(
            authority,
            (*_HAD, event),
            declarations=(TEXT_CALL,),
            accounts={},
            own=(_HERE,),
            whose={},
        )

    owners = could(_owner(Sureness.NORMAL))
    assert not owners.shows("informational_event:door")
    assert not owners.shows(SCHEDULE_CONNECTION)
    assert not owners.shows(_SEARCH)
    assert owners.shows(_LINE)
    # Unknown with no row on any of ``send_text``'s kinds: only its own input's place.
    at_none = could(_no_ones(CheckedFor.anyone(), _emptied(*_TEXT_KINDS)))
    assert at_none.shows(_HERE)
    assert not at_none.shows(_OTHER)
    assert not at_none.shows(_LINE)


def test_a_place_the_hub_no_longer_lists_is_weighed_as_the_listed_ones_are() -> None:
    """A place an item names by ``where``, absent from the connections the hub lists, is
    shown only where a call into it could run: ``send_text``'s kinds with no rows hide it."""
    gone = "telegram:previous-line"

    def shows(authority: WorkAuthority) -> bool:
        return connections_it_could_use(
            authority, _HAD, declarations=_DECLARED, accounts=_ACCOUNTS, own=(), whose={}
        ).shows(gone)

    assert shows(_owner(Sureness.NORMAL))
    assert not shows(_owner(Sureness.NORMAL, _emptied(*_TEXT_KINDS)))
    assert shows(_no_ones(CheckedFor.anyone()))
    assert not shows(_no_ones(CheckedFor.anyone(), _emptied(*_TEXT_KINDS)))
    assert not shows(_no_ones(CheckedFor.no_one()))
    assert not CouldUse(connections=frozenset(), own=frozenset()).shows(gone)


def test_a_conversation_is_shown_as_the_systems_own_chat_is() -> None:
    """ADR-0376 §2:4: every conversation is the one connection, the system's own chat."""
    could = CouldUse(connections=frozenset({OWN_CHAT_CONNECTION}), own=frozenset())

    assert connection_key(_OTHER) == OWN_CHAT_CONNECTION
    assert connection_key(SCHEDULE_CONNECTION) == SCHEDULE_CONNECTION
    assert could.shows("conversation:any")
    assert not could.shows(_LINE)


def test_no_record_is_read_where_no_outcome_needs_a_things_yes() -> None:
    """ADR-0381 §6:1, §6:3: a record is read only where an outcome needs its thing's yes,
    which only a grant that asks gave; no row has a how (ADR-0418 §6's note), so none is."""

    def needed(authority: WorkAuthority) -> frozenset[str]:
        return records_it_needs(
            authority, _HAD, declarations=_DECLARED, accounts=_ACCOUNTS, own=(_HERE,)
        )

    assert needed(_owner(Sureness.NORMAL)) == frozenset()
    assert needed(_owner(Sureness.WEAK)) == frozenset()
    assert needed(_no_ones(CheckedFor.anyone())) == frozenset()


def test_a_ticket_the_work_holds_shows_the_connection_its_call_acts_in() -> None:
    """ADR-0368 §8: a connection a ticket it holds could run its call on is one it could
    use, though the work carries no authority: the schedule, for a Task Scheduler call."""
    tap = ApprovalTap(
        who=ApprovalGiver.USER_TAP_ON_TELEGRAM_CARD,
        at=_AT + timedelta(minutes=1),
        speaker=OWNER_PERSON_ID,
        sureness=Sureness.NORMAL,
    )
    listing = next(one for one in TASK_SCHEDULER_CALLS if str(one.capability) == "list_tasks")
    ticket = Ticket(
        request=ApprovalRequest(
            id="approval:2",
            addressees=(OWNER_PERSON_ID,),
            activation_id="act-asker",
            round="round:ask",
            call=RequestedCall(tool=listing, values={}),
            why="You asked what is scheduled.",
            written_at=_AT,
            expires_at=_AT + timedelta(hours=24),
            state=ApprovalRequestState.APPROVED,
            answer=tap,
            ticket=TicketState.HELD,
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
    )
    authority = _no_ones(CheckedFor.no_one())

    def shown(tickets: tuple[Ticket, ...]) -> bool:
        return connections_it_could_use(
            authority,
            _HAD,
            declarations=_DECLARED,
            accounts=_ACCOUNTS,
            own=(APPROVALS_CONNECTION,),
            whose={},
            tickets=tickets,
        ).shows(SCHEDULE_CONNECTION)

    assert not shown(())
    assert shown((ticket,))
    assert "list_tasks" in _capabilities(authority, tickets=(ticket,))


async def test_a_connections_search_finds_only_what_the_work_could_use() -> None:
    """ADR-0368 §8:2: ``search_connections`` finds only connections the work could use."""
    store = FakeConversationStore()
    first = await store.start(score=OWNERS_STAMPS)
    second = await store.start(score=OWNERS_STAMPS)
    search = ConnectionSearch(
        stores=bound_stores(FakeMemoryStore(), conversations=store), scan=10, page_size=5
    )
    own_place = f"conversation:{first.id}"
    at_none = CouldUse(connections=frozenset(), own=frozenset({own_place}))
    owners = CouldUse(connections=frozenset({OWN_CHAT_CONNECTION}), own=frozenset())

    narrowed = await search.search("text messages", 1, sight=OWNERS_SIGHT, shows=at_none.finds)
    whole = await search.search("text messages", 1, sight=OWNERS_SIGHT, shows=owners.finds)

    assert [one.place for one in narrowed.connections] == [own_place]
    assert {one.place for one in whole.connections} == {own_place, f"conversation:{second.id}"}


def test_an_approvals_work_is_shown_where_its_request_was_asked_apart_from_its_own() -> None:
    """ADR-0382 §2:5: a work carrying no authority is shown the places its request was
    asked from, as it is its own input's, and no other; the places stay apart from its own,
    and what it is offered is its own input's alone."""
    authority = _no_ones(CheckedFor.no_one())

    could = connections_it_could_use(
        authority,
        _HAD,
        declarations=_DECLARED,
        accounts=_ACCOUNTS,
        own=(APPROVALS_CONNECTION,),
        whose={},
        asked=(_HERE, _LINE),
    )

    assert _shown(could) == [_HERE, _LINE, APPROVALS_CONNECTION]
    assert could.own == {APPROVALS_CONNECTION}
    assert could.asked == {_HERE, _LINE}
    assert could.connections == frozenset()
    assert not could.shows(_OTHER)
    assert _connections(authority, own=(APPROVALS_CONNECTION,)).shows(_HERE) is False


async def test_a_connections_search_finds_where_an_approvals_request_was_asked() -> None:
    """ADR-0382 §2:5: ``search_connections`` finds it, and no other conversation."""
    store = FakeConversationStore()
    asked = await store.start(score=OWNERS_STAMPS)
    await store.start(score=OWNERS_STAMPS)
    search = ConnectionSearch(
        stores=bound_stores(FakeMemoryStore(), conversations=store), scan=10, page_size=5
    )
    place = f"conversation:{asked.id}"
    approvals = CouldUse(
        connections=frozenset(), own=frozenset({APPROVALS_CONNECTION}), asked=frozenset({place})
    )

    found = await search.search("text messages", 1, sight=OWNERS_SIGHT, shows=approvals.finds)

    assert [one.place for one in found.connections] == [place]


def test_a_persons_work_holding_anyones_voice_lists_tasks_and_asks_with_no_card() -> None:
    """ADR-0407 §8:2, §15's forward: the owner at normal and anyone at none. The list pull,
    which Unknown may make, and ``request_approval``, never checked on its own kinds, are
    usable; a spawn is not, Unknown reading no row on its kinds (ADR-0415 §5:12), which
    ADR-0418 §10:2 reads as not done for that run."""
    authority = WorkAuthority(
        tables=_TABLES,
        subject=CheckSubject(
            runs=(
                CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),
                CheckedFor.anyone(),
            )
        ),
        person=OWNER_PERSON_ID,
    )

    usable = _capabilities(authority, own_place=False)

    assert {"list_tasks", "request_approval", "search_web", "send_text"} <= usable
    assert "spawn_task" not in usable


async def test_a_search_finds_an_older_own_conversation_usable_only_as_to_self() -> None:
    """ADR-0418 §4:8: once the check decides, a conversation a search reaches that the
    offer never weighed, and that is the owner's own, is sorted into ``to_self``, as the
    check sorts it: with ``to_household`` emptied it is found, though the system's own chat
    was weighed and refused under ``to_household``; another older conversation, no one's
    own, is not."""
    store = FakeConversationStore()
    mine = await store.start(score=OWNERS_STAMPS)
    other = await store.start(score=OWNERS_STAMPS)
    search = ConnectionSearch(
        stores=bound_stores(FakeMemoryStore(), conversations=store), scan=10, page_size=5
    )
    owned_place = f"conversation:{mine.id}"

    async def owner_of(place: str) -> str | None:
        return OWNER_PERSON_ID if place == owned_place else None

    authority = replace(
        _owner(Sureness.NORMAL, _emptied(_text_kind(TO_HOUSEHOLD_KIND))),
        replies={},
        audience=_audience,
    )
    could = connections_it_could_use(
        authority,
        _HAD,
        declarations=_DECLARED,
        accounts=_ACCOUNTS,
        own=(),
        whose={},
        owner_of=owner_of,
        requesters=frozenset({OWNER_PERSON_ID}),
    )

    assert OWN_CHAT_CONNECTION not in could.connections
    assert not could.shows(owned_place)
    assert await could.finds(owned_place)
    assert not await could.finds(f"conversation:{other.id}")
    found = await search.search("text messages", 1, sight=OWNERS_SIGHT, shows=could.finds)
    assert [one.place for one in found.connections] == [owned_place]


async def test_an_own_conversation_whose_to_self_kind_holds_no_row_is_not_found() -> None:
    """The other direction: an owner's own conversation is sorted into ``to_self`` alone,
    so with that kind emptied it is not found, though ``to_household`` holds rows."""
    owned_place = "conversation:c-older"

    async def owner_of(place: str) -> str | None:
        return OWNER_PERSON_ID if place == owned_place else None

    authority = replace(
        _owner(Sureness.NORMAL, _emptied(_text_kind(TO_SELF_KIND))),
        replies={},
        audience=_audience,
    )
    could = connections_it_could_use(
        authority,
        _HAD,
        declarations=_DECLARED,
        accounts=_ACCOUNTS,
        own=(),
        whose={},
        owner_of=owner_of,
        requesters=frozenset({OWNER_PERSON_ID}),
    )

    assert could.shows(owned_place)
    assert not await could.finds(owned_place)


async def test_a_search_finds_no_own_conversation_where_send_text_is_not_offered() -> None:
    """ADR-0368 §8:1, §8:2: with ``reply``, ``to_household`` and ``to_contact`` emptied, no
    place the work was weighed for takes a text it could send, so ``send_text`` is not
    offered, and a work's tools are fixed at its first round: an older conversation that
    is the owner's own, which a text of ``to_self`` could reach, is not one the work could
    use, and a search does not find it."""
    owned_place = "conversation:c-older"

    async def owner_of(place: str) -> str | None:
        return OWNER_PERSON_ID if place == owned_place else None

    tables = _emptied(
        _text_kind(REPLY_KIND), _text_kind(TO_HOUSEHOLD_KIND), _text_kind(TO_CONTACT_KIND)
    )
    authority = replace(
        _owner(Sureness.NORMAL, tables), replies=reply_kinds((_HERE,)), audience=_audience
    )
    could = connections_it_could_use(
        authority,
        _HAD,
        declarations=_DECLARED,
        accounts=_ACCOUNTS,
        own=(),
        whose={},
        owner_of=owner_of,
        requesters=frozenset({OWNER_PERSON_ID}),
    )

    assert "send_text" not in _capabilities(authority, own_place=False)
    assert not could.texts
    assert not await could.finds(owned_place)
