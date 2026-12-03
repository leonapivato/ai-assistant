"""A person's work writes into that person's own place at no authority (ADR-0411).

Over the reader of a person's own place (§2:2), the authorizer deciding, its count while the
check counts (§7:2), and the offer the phases weigh (§10:2):

- **the reader**: a place's audience names one person and no group, and its start level is
  that audience; a level set to anyone, or one that cannot be read, is no person's own; a hub
  with no store of place settings holds every place at its audience;
- **what changes** (§4's table), each in a work holding anyone's voice: the system's own chat
  into the line's chat, one conversation or the line's chat into another conversation, and an
  approval's work into another of the person's own places on its list, each sent, no card;
- **what stays** (§3, §4's first paragraph): a reply into the person's own chat, a task's
  report, a plain request's text; a work that is no person's, a signal's, upkeep's or an
  authorless task's whose ``persons_work`` alone would name the owner among them, gaining
  nothing; a place no person's own; a limit; the check of a send against the mark;
- **the three agree**: the authorizer, ``could_use``'s offer and Connections section, and the
  outcome the count works out.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from phases_support import phases_harness
from structlog.testing import capture_logs
from test_authorizer import _AT
from test_authorizer_say_check import (
    _ANYONE,
    _APPROVALS,
    _CHAT,
    _FORWARD,
    _LINE,
    _NO_AUTHORITY,
    _NO_ONE,
    _OWN_WORDS,
    _OWNER_AT_NORMAL,
    _SCHEDULE,
    _TASK_WITH_A_STRANGER,
    _UNIDENTIFIED,
    _as_built,
    _event,
    _read,
)
from test_authorizer_say_check_decides import _Hub, _runs
from test_authorizer_send_check import _sends
from test_engine_phases import _CAPABILITIES
from test_offer_at_the_ceiling import _kind_of_work
from test_phases_check import _linked
from test_phases_could_use import _DECLARED_BOOK

from ai_assistant.core.errors import PlaceSettingsStoreError
from ai_assistant.core.types import (
    ANYONE_GROUP_ID,
    OWNER_PERSON_ID,
    CheckedFor,
    CheckOutcomeKind,
    PeopleSet,
    PlanningRound,
    ProposedCall,
    Say,
    Sureness,
)
from ai_assistant.orchestration import authorizer, place_acts
from ai_assistant.orchestration.approvals import AskedFrom
from ai_assistant.orchestration.authorizer import (
    RoundAuthorization,
    RoundMessage,
    RoundToAuthorize,
    WorkingRecord,
)
from ai_assistant.orchestration.channel_kinds import CONNECTION_KINDS
from ai_assistant.orchestration.planning import ConnectionShown
from ai_assistant.orchestration.send_check import SendCheckMode
from ai_assistant.testing import FakePermissionLineStore, FakePlaceSettingsStore

if TYPE_CHECKING:
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.authorizer import MessageVerdict
    from ai_assistant.orchestration.phase_path import PhasePass, PhasePath, PhaseWorking
    from ai_assistant.orchestration.say_check import SayCheckFacts

pytestmark = pytest.mark.anyio

#: Another conversation of the system's own chat, which no input of the work came from.
_OTHER: Final = "conversation:c2"
#: A place whose kind declares anyone its audience: no person's own.
_EVENT: Final = "informational_event:t-1"
_WORDS: Final = "Your train leaves at nine."
_OWNER: Final = PeopleSet.owner()
_OWNERS_PLACES: Final = {_CHAT: OWNER_PERSON_ID, _LINE: OWNER_PERSON_ID, _OTHER: OWNER_PERSON_ID}

#: Works holding anyone's voice (ADR-0407 §3:3): the owner and a stranger, at normal, as a
#: forward or a relay mark leaves them; and at weak, as after a web search.
_ANYONES_VOICE: Final = (
    pytest.param(_FORWARD, id="forward"),
    pytest.param(_read(say=Say.owner_with_a_stranger(), level=Sureness.WEAK), id="searched"),
)


def _text(
    place: str,
    *,
    input_place: str = _CHAT,
    own: bool,
    message: bool = False,
    audience: PeopleSet = _OWNER,
    **facts: Any,
) -> RoundToAuthorize:
    """A ``send_text`` into ``place`` from a work whose input came from ``input_place``,
    as the phases hand it: the line's chat a card can name, and, where ``own``, the owner's
    places read as the owner's own. The round's own message goes into ``place`` too where
    ``message``."""
    call = ProposedCall(call_id="t1", name="send_text", arguments={"words": _WORDS})
    given = RoundToAuthorize(
        activation_id="act-1",
        round=PlanningRound(id="round:1", recorded_at=_AT, calls=(call,)),
        working=WorkingRecord(),
        input_place=input_place,
        input_places=(input_place,),
        shown_places=(place,),
        message=RoundMessage(_WORDS, place, audience=audience) if message else None,
        call_messages=(RoundMessage(_WORDS, place, "t1", audience=audience),),
        card_places=frozenset({_LINE}),
        own_places=dict(_OWNERS_PLACES) if own else {},
    )
    return _sends(given, **facts)


def _sent(decided: RoundAuthorization) -> MessageVerdict:
    (text,) = decided.call_messages
    return text


def _outcome(text: MessageVerdict) -> tuple[bool, bool, str | None]:
    return (text.allowed, text.needs_you, text.reason)


_SENT: Final = (True, False, None)
_ASKED: Final = (False, True, authorizer._NOT_SURE_ENOUGH)
_NOT_ASKED_THERE: Final = (False, False, authorizer._TEXT_NOT_ASKED_THERE)


# --- the reader (§2:2) ----------------------------------------------------------------------


@pytest.mark.parametrize("place", [_CHAT, _LINE])
async def test_a_place_whose_audience_is_the_owner_alone_is_the_owners_own(place: str) -> None:
    """§2:2: the system's own chat's conversations and the line's chat have the owner alone
    as their audience; with no record, or a record at that audience, the start level is it."""
    store = FakePlaceSettingsStore()
    assert await place_acts.whose_own(store, place) == OWNER_PERSON_ID
    await store.set_start_level(place, _OWNER)
    assert await place_acts.whose_own(store, place) == OWNER_PERSON_ID


@pytest.mark.parametrize("place", [_CHAT, _LINE])
async def test_a_place_with_no_store_of_settings_is_held_at_its_audience(place: str) -> None:
    """§2:2, ADR-0372 §2:2: a hub with no store of place settings."""
    assert await place_acts.whose_own(None, place) == OWNER_PERSON_ID


@pytest.mark.parametrize("place", [_CHAT, _LINE])
async def test_a_place_set_to_anyone_is_no_persons_own(place: str) -> None:
    """§2:2, §3:2: a chat whose start level the owner set to anyone is not their own."""
    store = FakePlaceSettingsStore()
    await store.set_start_level(place, PeopleSet.anyone())
    assert await place_acts.whose_own(store, place) is None


async def test_a_start_level_that_cannot_be_read_is_no_persons_own() -> None:
    """§2:2: a fault reading the start level fails closed, logged under a fixed name, where
    a label reads the place's audience (:func:`place_acts.start_level_now`)."""
    store = FakePlaceSettingsStore()
    store.fail_next()
    with capture_logs() as logs:
        assert await place_acts.whose_own(store, _CHAT) is None
    assert [one["event"] for one in logs] == ["start_level_unread"]


async def test_a_place_whose_audience_is_anyone_is_no_persons_own() -> None:
    """§2:2: an event's place, whose kind declares no audience, names no one person; its
    store is not read."""
    store = FakePlaceSettingsStore()
    store.fail_next()
    assert await place_acts.whose_own(store, _EVENT) is None
    with pytest.raises(PlaceSettingsStoreError):
        await store.settings(_EVENT)  # the fault it was told of is still to come


# --- what changes (§4's table) --------------------------------------------------------------


_CHANGED: Final = (
    pytest.param(_CHAT, _LINE, _ASKED, id="hub-chat-to-the-line"),
    pytest.param(_LINE, _OTHER, _NOT_ASKED_THERE, id="the-line-to-a-conversation"),
    pytest.param(_CHAT, _OTHER, _NOT_ASKED_THERE, id="a-conversation-to-another"),
)


@pytest.mark.parametrize("read", _ANYONES_VOICE)
@pytest.mark.parametrize(("came_from", "place", "as_built"), _CHANGED)
async def test_a_text_into_another_of_the_persons_own_places_is_sent_no_card(
    came_from: str, place: str, as_built: tuple[bool, bool, str | None], read: SayCheckFacts
) -> None:
    """§4's first two rows: as built, a text from the hub chat into the line's chat asked the
    first card (ADR-0408 §1:2), and one into another conversation was not sent, no card
    asked (§3:6, §3:7); in the owner's work it is now covered at none, the owner's run and
    anyone's both allowed."""
    given = _text(place, input_place=came_from, own=True, check_for=_OWNER_AT_NORMAL)
    before = await _Hub().authorize(replace(given, say_check=read, own_places={}))
    after = await _Hub().authorize(replace(given, say_check=read))

    assert _outcome(_sent(before)) == as_built
    assert _outcome(_sent(after)) == _SENT
    level = read.context_level
    assert _runs(_sent(after).check) == [
        (
            CheckedFor.for_person(OWNER_PERSON_ID, level),
            CheckOutcomeKind.ALLOWED_ON_NO_LINE,
        ),
        (CheckedFor.anyone(), CheckOutcomeKind.ALLOWED_ON_NO_LINE),
    ]


@pytest.mark.parametrize(
    ("place", "as_built"),
    [
        pytest.param(_LINE, _ASKED, id="the-line"),
        pytest.param(_OTHER, _NOT_ASKED_THERE, id="another-conversation"),
    ],
)
async def test_an_approvals_work_writes_into_the_persons_other_place_on_its_list(
    place: str, as_built: tuple[bool, bool, str | None]
) -> None:
    """§4's third row: a tap's outcome's work, carrying its tapper's authority with anyone's
    voice, writes into a place of the tapper's own on its list that the asking work's input
    did not come from: sent, no card. Its list still decides where it may write (§2:5)."""
    given = _text(
        place,
        input_place=_APPROVALS,
        own=True,
        check_for=_OWNER_AT_NORMAL,
        say_check=_FORWARD,
        asked_from=AskedFrom(places=(_CHAT,), read=True),
        places=(_CHAT, place),
    )
    before = await _Hub().authorize(replace(given, own_places={}))
    after = await _Hub().authorize(given)

    assert _outcome(_sent(before)) == as_built
    assert _outcome(_sent(after)) == _SENT
    off_the_list = await _Hub().authorize(replace(given, places=(_CHAT,)))
    assert _outcome(_sent(off_the_list)) == (False, False, authorizer._OFF_THE_LIST)


async def test_the_rounds_own_message_into_the_persons_own_place_is_sent() -> None:
    """§2:3 for a round's own message, which is never asked about (ADR-0397 §3:6): an
    approval's work holding anyone's voice, its own message into another of the tapper's
    places on its list, was not sent; the line now covers it, so it goes."""
    given = _text(
        _OTHER,
        input_place=_APPROVALS,
        own=True,
        message=True,
        check_for=_OWNER_AT_NORMAL,
        say_check=_FORWARD,
        asked_from=AskedFrom(places=(_CHAT,), read=True),
        places=(_CHAT, _OTHER),
    )
    before = await _Hub().authorize(replace(given, own_places={}))
    after = await _Hub().authorize(given)

    assert before.message is not None
    assert (before.message.allowed, before.message.reason) == (
        False,
        authorizer._MESSAGE_NOT_ASKED,
    )
    assert after.message is not None
    assert (after.message.allowed, after.message.reason) == (True, None)


# --- what stays (§3, §4's first paragraph) --------------------------------------------------


async def _alike(given: RoundToAuthorize, **hub: Any) -> RoundAuthorization:
    """``given`` decided with the owner's places read as the owner's own, and without: every
    verdict, message and ruling alike. The one with them."""
    with_own, without = _Hub(**hub), _Hub(**hub)
    after = await with_own.authorize(given)
    before = await without.authorize(replace(given, own_places={}))
    assert after.call_messages == before.call_messages
    assert after.message == before.message
    assert after.verdicts == before.verdicts
    assert await with_own.trail.export() == await without.trail.export()
    return after


_UNCHANGED_SENT: Final = (
    pytest.param(
        _text(_CHAT, own=True, message=True, check_for=_NO_ONE, say_check=_FORWARD),
        id="a-reply-in-the-persons-own-chat",
    ),
    pytest.param(
        _text(
            _LINE,
            input_place=_SCHEDULE,
            own=True,
            message=True,
            check_for=_OWNER_AT_NORMAL,
            say_check=_TASK_WITH_A_STRANGER,
            places=(_LINE,),
            task_places=(_LINE,),
        ),
        id="a-tasks-report",
    ),
    pytest.param(
        _text(_LINE, own=True, check_for=_OWNER_AT_NORMAL, say_check=_OWN_WORDS),
        id="a-plain-requests-text",
    ),
)


@pytest.mark.parametrize("given", _UNCHANGED_SENT)
async def test_what_was_sent_is_sent_alike(given: RoundToAuthorize) -> None:
    """§4: a reply into the person's own chat, a task's report into a place on its list and
    a plain request's text were sent, and are, by the same verdicts."""
    decided = await _alike(given)
    assert _outcome(_sent(decided)) == _SENT
    if given.message is not None:
        assert decided.message is not None
        assert decided.message.allowed


#: Works that are no person's (§2:1, §3:1): a signal's, upkeep's or an authorless task's,
#: carrying no one's authority, which ``persons_work`` alone names the owner's; the same
#: with no person; and an unidentified sender's.
_NO_PERSONS: Final = (
    pytest.param({"person": OWNER_PERSON_ID, "say_check": _NO_AUTHORITY}, id="signal-or-upkeep"),
    pytest.param({"person": None, "say_check": _NO_AUTHORITY}, id="no-person"),
    pytest.param(
        {"person": None, "check_for": _ANYONE, "say_check": _UNIDENTIFIED}, id="unidentified"
    ),
)


@pytest.mark.parametrize("facts", _NO_PERSONS)
@pytest.mark.parametrize("place", [_LINE, _OTHER])
async def test_a_work_that_is_no_persons_gains_nothing(place: str, facts: dict[str, Any]) -> None:
    """§3:1: a text into a place no input of its came from is not done, though the place is
    the owner's own; checked as before, by the same verdicts."""
    given = _text(place, input_place=_SCHEDULE, own=True, **{"check_for": _NO_ONE, **facts})
    decided = await _alike(given)
    assert not _sent(decided).allowed
    assert not _sent(decided).needs_you


@pytest.mark.parametrize("facts", _NO_PERSONS)
async def test_a_work_that_is_no_persons_still_replies(facts: dict[str, Any]) -> None:
    """§3:1, ADR-0397 §6:5: its reply into the place its input came from, as a member of
    anyone at none, under that place's kind's line."""
    given = _text(_LINE, input_place=_LINE, own=True, **{"check_for": _NO_ONE, **facts})
    assert _outcome(_sent(await _alike(given))) == _SENT


@pytest.mark.parametrize("read", _ANYONES_VOICE)
async def test_a_place_not_the_persons_own_is_checked_as_before(read: SayCheckFacts) -> None:
    """§3:2: a chat whose start level is set to anyone is no one's own, its owner's work
    included; the phases hand it in as no one's (:func:`place_acts.whose_own`), and a text
    into it from anyone's voice is checked as before, by the same verdicts."""
    given = _text(_LINE, own=True, check_for=_OWNER_AT_NORMAL, say_check=read)
    given = replace(given, own_places={_CHAT: OWNER_PERSON_ID})
    assert _outcome(_sent(await _alike(given))) == _ASKED


@pytest.mark.parametrize("who", [OWNER_PERSON_ID, ANYONE_GROUP_ID])
async def test_a_limit_on_text_still_stops_a_text_into_the_persons_own_place(who: str) -> None:
    """§2:4, ADR-0379 §2:2: the line is weighed beside every other line, so a limit the
    owner made decides, for the owner's run or for anyone's."""
    hub = _Hub()
    await hub.limit("send_text", who=who)
    given = _text(_OTHER, own=True, check_for=_OWNER_AT_NORMAL, say_check=_FORWARD)
    decided = await hub.authorize(given)
    assert _outcome(_sent(decided)) == (False, False, authorizer._LIMITED)


async def test_a_text_beyond_the_works_mark_is_still_asked_or_not_sent() -> None:
    """§2:4, ADR-0396 §4:4, §4:8, ADR-0408 §2:1: the check of a send runs on it unchanged.
    A text call whose audience is wider than the mark needs the person's yes; the round's
    own message beyond it is not sent; where the work's person is outside the mark, neither
    is sent."""
    given = _text(
        _LINE,
        input_place=_LINE,
        own=True,
        message=True,
        audience=PeopleSet.anyone(),
        check_for=_OWNER_AT_NORMAL,
        say_check=_FORWARD,
    )
    deciding = SendCheckMode.DECIDE
    beyond = await _Hub(send_check=deciding).authorize(given)
    assert _outcome(_sent(beyond)) == (False, True, authorizer._BEYOND_THE_MARK)
    assert beyond.message is not None
    assert (beyond.message.allowed, beyond.message.reason) == (
        False,
        authorizer._MESSAGE_BEYOND_THE_MARK,
    )

    outside = await _Hub(send_check=deciding).authorize(replace(given, mark=PeopleSet.no_one()))
    assert _outcome(_sent(outside)) == (False, False, authorizer._MESSAGE_FOR_OUTSIDE_THE_MARK)


# --- while the check counts: the outcome worked out (§7:2) -----------------------------------


async def test_counting_a_text_into_the_persons_own_place_is_worked_out_allowed() -> None:
    """§7:2: built, the owner's text into the line's chat is allowed (``send_text``'s grant
    at weak); worked out it took the first card on another, and wrote the event; now it is
    worked out as allowed and writes none. Nothing built changes (``_as_built``)."""
    given = _text(_LINE, own=True, check_for=_OWNER_AT_NORMAL, say_check=_TASK_WITH_A_STRANGER)

    assert await _as_built(replace(given, own_places={})) == [
        _event("send_text", _TASK_WITH_A_STRANGER, built="allowed", worked="first_card_on_another")
    ]
    assert await _as_built(given) == []


async def test_counting_a_reply_still_says_it_is_one() -> None:
    """§7:2: ``into_input_place`` still says whether the text is a reply: a forward's work
    built for no one, worked out allowed either way, the reply into its input's place."""
    reply = _text(_CHAT, own=True, check_for=_NO_ONE, say_check=_FORWARD)
    other = _text(_LINE, own=True, check_for=_NO_ONE, say_check=_FORWARD)

    assert await _as_built(reply) == []
    assert await _as_built(other) == [
        _event("send_text", _FORWARD, built="not_done", worked="allowed", reply=False)
    ]


@pytest.mark.parametrize("facts", _NO_PERSONS)
async def test_counting_a_work_that_is_no_persons_works_out_as_before(
    facts: dict[str, Any],
) -> None:
    """§3:1, §7:2: the same events, the owner's places read as theirs or not."""
    given = _text(_OTHER, input_place=_SCHEDULE, own=True, **{"check_for": _NO_ONE, **facts})
    assert await _as_built(given) == await _as_built(replace(given, own_places={}))


# --- the offer the phases weigh, and the three agreeing (§10:2) -------------------------------


#: What each case's Connections section is built over: the line's chat, where the input came
#: from, and another conversation of the system's own chat.
_HAD: Final = (
    ConnectionShown(place=_LINE, kind=CONNECTION_KINDS["telegram"]),
    ConnectionShown(place=_OTHER, kind=CONNECTION_KINDS["conversation"]),
)


#: A task's work set at none, as the authorizer reads it: its author's authority alone, at
#: none, below ``send_text``'s default bar of weak.
_AT_NONE: Final = _read(level=Sureness.NONE, sureness=Sureness.NONE)


def _a_task_at_none() -> tuple[ActivationState, PhaseWorking]:
    """A task's work whose author's authority it carries at none: its ceiling falls short of
    ``send_text``'s default bar of weak, so a text no line but its kind's covers needs a yes."""
    state, working = _kind_of_work("task", decides=True)
    assert state.started_facts is not None
    state.started_facts = state.started_facts.model_copy(update={"level": Sureness.NONE})
    return state, working


async def _shown(
    state: ActivationState,
    working: PhaseWorking,
    *,
    reader: bool = True,
    places: FakePlaceSettingsStore | None = None,
) -> tuple[str, ...]:
    """The Connections section the phases weigh for a round over no made line; with no
    reader of a person's own place where not ``reader``, as built."""
    harness = phases_harness(
        tools=(_DECLARED_BOOK,),
        identities=_linked(),
        place_settings=places,
        phases={
            "lines": FakePermissionLineStore(),
            "capabilities": (*_CAPABILITIES, str(_DECLARED_BOOK.capability)),
        },
    )
    path = cast("PhasePath", harness.engine._phases)
    if not reader:
        path._whose_own = None
    offered = await path._offered()
    working.connections = _HAD
    given = cast("PhasePass", SimpleNamespace(deadline=asyncio.get_running_loop().time() + 30))
    await path._narrowed(given, working, state, offered, ())
    return tuple(one.place for one in working.shown_connections)


async def test_the_offer_shows_the_persons_own_place_its_line_covers() -> None:
    """§10:2: a person's work whose ceiling falls short of ``send_text``'s bar could reach
    another conversation only by a card no conversation can carry, so it was hidden; read as
    the author's own, its kind's line covers it, so it is shown, as the authorizer then sends
    a text into it. The line's chat, which a card can name, was shown either way."""
    state, working = _a_task_at_none()
    assert await _shown(state, working, reader=False) == (_LINE,)
    state, working = _a_task_at_none()
    assert await _shown(state, working) == (_LINE, _OTHER)

    given = _text(_OTHER, input_place=_LINE, own=True, check_for=_OWNER_AT_NORMAL)
    before = await _Hub().authorize(replace(given, say_check=_AT_NONE, own_places={}))
    after = await _Hub().authorize(replace(given, say_check=_AT_NONE))
    assert _outcome(_sent(before)) == _NOT_ASKED_THERE
    assert _outcome(_sent(after)) == _SENT


async def test_the_offer_shows_no_place_not_the_persons_own() -> None:
    """§3:2 through the phases' reader: a conversation set to anyone stays hidden, as the
    authorizer, handed no entry for it, sends nothing into it."""
    places = FakePlaceSettingsStore()
    await places.set_start_level(_OTHER, PeopleSet.anyone())
    state, working = _a_task_at_none()
    assert await _shown(state, working, places=places) == (_LINE,)

    given = _text(_OTHER, input_place=_LINE, own=False, check_for=_OWNER_AT_NORMAL)
    decided = await _Hub().authorize(replace(given, say_check=_AT_NONE))
    assert _outcome(_sent(decided)) == _NOT_ASKED_THERE


async def test_the_offer_of_a_work_that_is_no_persons_gains_nothing() -> None:
    """§3:1: an unidentified sender's work is shown its own place alone, the reader attached
    or not."""
    state, working = _kind_of_work("unidentified", decides=True)
    with_reader = await _shown(state, working)
    state, working = _kind_of_work("unidentified", decides=True)
    assert with_reader == await _shown(state, working, reader=False) == (_LINE,)


async def test_the_phases_read_whose_own_each_messages_place_is_failing_closed() -> None:
    """§2:2 as the phases read it for a round: each place once; one set to anyone, or whose
    level cannot be read, is no one's own."""
    places = FakePlaceSettingsStore()
    await places.set_start_level(_OTHER, PeopleSet.anyone())
    harness = phases_harness(place_settings=places)
    path = cast("PhasePath", harness.engine._phases)

    assert await path._places_owned([_CHAT, _LINE, _OTHER, _EVENT, None, _CHAT]) == {
        _CHAT: OWNER_PERSON_ID,
        _LINE: OWNER_PERSON_ID,
    }
    places.fail_next()
    assert await path._places_owned([_CHAT]) == {}
