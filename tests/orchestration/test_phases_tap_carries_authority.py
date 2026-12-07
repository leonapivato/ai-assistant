"""A tap's outcome through the engine, with the check counting and deciding (ADR-0402).

Each case drives the engine with the phases, the Approvals channel and the check wired, the
owner's phone linked at normal, as ``test_phases_approval_outcome`` does: the owner asks in
the hub chat, the asking work ends, and a tap at a given level starts the approval's own
work. While the check counts (§1:2), as this build's engine does, its rounds are checked for
no one and its episode records the built facts, exactly as before; its say and level, and
its episode's, are its tapper's with its request's from this build. Once the check decides
(the engine's mode set as the switch would build it), its rounds are checked for its tapper
at the level the tap came by (§2:2, §2:5). A takeover lowers the asking work's say and level
in either mode, and its sureness only once the check decides (§3:1).
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest
from exchange_support import text_call
from phases_support import open_conversation, said, until
from test_engine import AT
from test_phases_approval_outcome import (
    _approvals_episode,
    _asks,
    _checked_harness,
    _entry,
    _Rounds,
    _TakesItOver,
    _Telling,
)
from test_phases_approvals import (
    _ask,
    _Clock,
    _frozen,
    _harness,
    _held,
    _offer,
    _Planner,
    _until_requests,
)
from test_phases_check import _linked

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    ApprovalGiver,
    ApprovalRequestState,
    ApprovalTap,
    AuthorityKind,
    CallCheck,
    CallCheckKind,
    CallOutcomeKind,
    CheckedFor,
    EpisodicMemory,
    PeopleSet,
    ProposedCall,
    RecordHome,
    RoundResponse,
    Say,
    Sureness,
    Viewers,
    WorkAuthority,
    WorkFacts,
    WorkFor,
    holders_of,
    lowest_sureness,
    privacy_of,
)
from ai_assistant.orchestration.say_check import SayCheckMode

if TYPE_CHECKING:
    from test_engine import Harness

    from ai_assistant.core.types import ApprovalRequest, PlanningExchange

State = ApprovalRequestState
_OWNER: Final = Say.owner()
_BOTH: Final = Say.owner_with_a_stranger()
_FOR_THE_OWNER: Final = WorkFor.for_person(OWNER_PERSON_ID)
_BUILT: Final = WorkFacts(
    for_whom=_FOR_THE_OWNER, authority=WorkAuthority.none(), level=Sureness.NONE
)

#: Each mode a build runs the check in: counting, as this build's, and deciding, as the
#: switch's (ADR-0397 §7:6).
_MODES: Final = pytest.mark.parametrize("decides", [False, True], ids=["counting", "deciding"])


def _deciding(harness: Harness, *, decides: bool) -> None:
    """The engine's check mode, as the switch's build would read it from its phases."""
    if decides:
        harness.engine._say_check = SayCheckMode.DECIDE


async def _tapped(
    harness: Harness, request: ApprovalRequest, state: State, level: Sureness | None
) -> None:
    """The owner's tap at ``level``, as the hub page records it (ADR-0377 §4:1), and the
    sensor woken; ``None`` as an answer recorded before its level was (§4:3)."""
    tap = ApprovalTap(
        who=ApprovalGiver.USER_TAP_ON_HUB_PANEL,
        at=request.written_at,
        person=OWNER_PERSON_ID,
        level=level,
    )
    await harness.plans.answer_approval_request(str(request.id), state, tap)
    harness.engine.approvals_changed()


async def _answered_at(
    harness: Harness, state: State, level: Sureness | None
) -> tuple[str, EpisodicMemory]:
    """The owner asks in the hub chat; once the asking work has frozen, the card is tapped
    ``state`` at ``level``. The conversation, and the approval's frozen episode."""
    conversation = await open_conversation(harness)
    await harness.engine.write_message(conversation, message=said("m-1", "book the table"))
    (request,) = await _until_requests(harness, 1)
    await _frozen(harness, str(request.activation_id))
    await _tapped(harness, request, state, level)
    return conversation, await _approvals_episode(harness)


def _approvals_rounds(rounds: _Rounds) -> list[CheckedFor]:
    """Whom each round of the approval's work was checked for, as the phases handed it."""
    return [
        run for one in rounds.handed if one.asked_from is not None for run in one.check_for.runs
    ]


@_MODES
@pytest.mark.parametrize("state", [State.APPROVED, State.DENIED])
@pytest.mark.parametrize("level", [Sureness.NORMAL, Sureness.WEAK])
async def test_a_taps_work_keeps_its_say_and_level_and_decides_only_from_the_switch(
    state: State, level: Sureness, *, decides: bool
) -> None:
    """§2:1 to §2:3, §1:2: its episode stores the owner's say at the tap's level, never none
    as before (#3869); while the check counts its rounds are checked for no one and its
    episode records the built facts; once it decides, for its tapper at the tap's level."""
    rounds = _Rounds()
    harness = _checked_harness(_Planner(_asks, _Telling()), rounds)
    _deciding(harness, decides=decides)
    await harness.engine.start()
    try:
        _, episode = await _answered_at(harness, state, level)
    finally:
        await harness.engine.aclose()

    processing = episode.processing_record
    assert processing is not None
    assert (processing.trigger.say, processing.trigger.level) == (_OWNER, level)
    assert (episode.say, episode.level) == (_OWNER, level)
    assert processing.trigger.senders == ()
    assert processing.trigger.parties == ()
    tapped = WorkFacts(
        for_whom=_FOR_THE_OWNER,
        authority=WorkAuthority(kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,)),
        level=level,
    )
    assert processing.facts == (tapped if decides else _BUILT)
    runs = _approvals_rounds(rounds)
    assert runs, "the approval's work's rounds"
    expected = CheckedFor.for_person(OWNER_PERSON_ID, level) if decides else CheckedFor.no_one()
    assert set(runs) == {expected}
    # ADR-0382 §2:1 stands in either mode: told where the request was asked, outside the check.
    told = _entry(episode, "t1")
    assert told.check == CallCheck(kind=CallCheckKind.OUTSIDE)
    assert told.outcome is CallOutcomeKind.DONE


@_MODES
async def test_a_tap_at_none_carries_an_unidentified_senders_authority_once_it_decides(
    *, decides: bool
) -> None:
    """§2:1: an answer whose level is not recorded reads none (ADR-0377 §4:3, §4:4), so its
    tapper counts as an unidentified sender: its input adds a stranger at none; while the
    check counts nothing else changes, and once it decides the check runs for anyone at
    none and, as ADR-0368 §9:5 reads a work carrying an unidentified sender's authority, it
    is no person's, so it keeps no place list."""
    rounds = _Rounds()
    harness = _checked_harness(_Planner(_asks, _Telling()), rounds)
    _deciding(harness, decides=decides)
    await harness.engine.start()
    try:
        _, episode = await _answered_at(harness, State.APPROVED, None)
    finally:
        await harness.engine.aclose()

    # ADR-0417 §9's note: a person at none comes back a stranger.
    assert (episode.say, episode.level) == (Say.a_stranger(), Sureness.NONE)
    # The coordinator's rulings on PR #4021 (issuecomment-7495122718), point 3: the work
    # stands at none, so its episode takes its trigger in with every person's stamp held as
    # Unknown at the same viewers (ADR-0417 §2:3): its derived home stays the work's, the
    # shared things (ADR-0402 §2:2, ADR-0431 §2:3), though the trigger, kept whole, carries
    # its request's owner at normal.
    assert episode.home == RecordHome.shared()
    assert OWNER_PERSON_ID not in holders_of(episode.score)
    processing = episode.processing_record
    assert processing is not None
    assert OWNER_PERSON_ID in holders_of(processing.trigger.score)
    approvals = [one for one in rounds.handed if one.asked_from is not None]
    assert approvals
    if decides:
        assert {run for one in approvals for run in one.check_for.runs} == {CheckedFor.anyone()}
        assert all(one.places is None for one in approvals)
    else:
        assert {run for one in approvals for run in one.check_for.runs} == {CheckedFor.no_one()}
        assert all(one.places is not None for one in approvals)


@_MODES
async def test_an_expiry_starts_no_work_in_either_mode(*, decides: bool) -> None:
    """ADR-0403 §2:1, §6 (replacing ADR-0402 §4:1 for an expiry): whether the check counts
    or decides, the request ends expired, its outcome is never pushed, and no round of an
    approval's work reaches authorizing."""
    rounds = _Rounds()
    clock = _Clock()
    planner = _Planner(_asks, _Telling())
    harness = _checked_harness(planner, rounds, clock=clock)
    _deciding(harness, decides=decides)
    await harness.engine.start()
    try:
        conversation = await open_conversation(harness)
        await harness.engine.write_message(conversation, message=said("m-1", "book the table"))
        (request,) = await _until_requests(harness, 1)
        await _frozen(harness, str(request.activation_id))
        clock.at = AT + timedelta(hours=24, minutes=1)
        harness.engine.approvals_changed()

        async def ended() -> bool:
            return (await _held(harness, str(request.id))).state is State.EXPIRED

        await until(ended, what="the request to end expired")
        for _ in range(5):  # the sensor looks again, each recheck short
            harness.engine.approvals_changed()
            await asyncio.sleep(0.05)
        held = await _held(harness, str(request.id))
    finally:
        await harness.engine.aclose()

    assert held.state is State.EXPIRED
    assert held.pushed_to is None, "its outcome is never pushed"
    assert planner.approval == [], "no approval's work is admitted"
    assert _approvals_rounds(rounds) == [], "no approvals round reaches authorizing"


@_MODES
async def test_a_weak_tap_taken_over_lowers_the_asking_work(*, decides: bool) -> None:
    """§3:1: the asking work, at normal, takes a tap at weak over: its say and level, and
    its episode's, take the outcome in, in either mode; its sureness falls to weak only once
    the check decides; whose authority it carries never moves."""
    taking = _TakesItOver()
    planner = _Planner(taking)
    harness = _checked_harness(planner, _Rounds())
    _deciding(harness, decides=decides)
    await harness.engine.start()
    try:
        conversation = await open_conversation(harness)
        await harness.engine.write_message(conversation, message=said("m-1", "book the table"))
        (request,) = await _until_requests(harness, 1)
        asking = str(request.activation_id)
        await _tapped(harness, request, State.APPROVED, Sureness.WEAK)

        async def offered() -> bool:
            state = harness.engine._running_state(asking)
            return state is not None and bool(state.offers)

        await until(offered, what="the approval's input to be offered to the asking work")
        taking.gate.set()
        episode = await _frozen(harness, asking)
    finally:
        await harness.engine.aclose()

    assert taking.took
    processing = episode.processing_record
    assert processing is not None
    assert processing.facts is not None
    assert processing.facts.level is Sureness.NORMAL
    (taken,) = processing.joined
    assert (taken.say, taken.level) == (_OWNER, Sureness.WEAK)
    assert taken.senders == ()
    assert taken.facts is not None
    assert taken.facts.authority == processing.facts.authority
    assert taken.facts.level is (Sureness.WEAK if decides else Sureness.NORMAL)
    assert (episode.say, episode.level) == (_OWNER, Sureness.WEAK)


class _AsksAgainAndTakesItOver:
    """The first tap's work: it asks again, waits, then takes the second tap's outcome."""

    def __init__(self) -> None:
        self.gate = asyncio.Event()
        self.asked = False
        self.waited = False
        self.took = False

    async def __call__(self, exchange: PlanningExchange) -> RoundResponse:
        if not self.asked:
            self.asked = True
            return RoundResponse(calls=(_ask("2026-11-03", call_id="ask-2"),))
        if not self.waited:
            self.waited = True
            await self.gate.wait()
            # A call keeps the work going a round more, so the offer is shown to it.
            return RoundResponse(calls=(text_call("I asked again.", call_id="m-2"),))
        offer = _offer(exchange)
        if offer is not None and not self.took:
            self.took = True
            take = ProposedCall(
                call_id="take-2", name="answer_offer", arguments={"offer": offer, "take": True}
            )
            return RoundResponse(calls=(take,))
        return RoundResponse()


async def test_a_taps_work_taking_another_taps_outcome_keeps_its_level() -> None:
    """§2:2, §3:1, ADR-0395 §5:1, while the check counts: a tap's work at normal asks again
    and takes the second tap's outcome over; its episode stays at normal, never at the
    built facts' none, and the facts it records stay as built."""
    taking = _AsksAgainAndTakesItOver()
    # No line store wired, so the check lets the first tap's work ask again.
    harness = _harness(_Planner(_asks, taking), identities=_linked())
    await harness.engine.start()
    try:
        conversation = await open_conversation(harness)
        await harness.engine.write_message(conversation, message=said("m-1", "book the table"))
        (first,) = await _until_requests(harness, 1)
        await _frozen(harness, str(first.activation_id))
        await _tapped(harness, first, State.APPROVED, Sureness.NORMAL)
        requests = await _until_requests(harness, 2)
        (second,) = [one for one in requests if one.id != first.id]
        work = str(second.activation_id)
        await _tapped(harness, second, State.APPROVED, Sureness.NORMAL)

        async def offered() -> bool:
            state = harness.engine._running_state(work)
            return state is not None and bool(state.offers)

        await until(offered, what="the second outcome to be offered to the first tap's work")
        taking.gate.set()
        episode = await _frozen(harness, work)
    finally:
        await harness.engine.aclose()

    assert taking.took
    processing = episode.processing_record
    assert processing is not None
    assert processing.facts == _BUILT
    (taken,) = processing.joined
    assert (taken.say, taken.level) == (_OWNER, Sureness.NORMAL)
    assert (episode.say, episode.level) == (_OWNER, Sureness.NORMAL)


@pytest.mark.parametrize("second", [None, Sureness.NORMAL], ids=["at-none", "at-normal"])
async def test_a_tap_at_none_s_work_taking_another_taps_outcome_stays_at_none(
    second: Sureness | None,
) -> None:
    """ADR-0402 §3:1, while the check counts (from the switch a work carrying none writes no
    request, §2): the work a tap at none started stands at none, asks again, and takes the
    second tap's outcome over. The coordinator's rulings on PR #4021 (issuecomment-7495122718),
    point 3: while the work stands at none its episode takes each part in with every
    person's stamp held as Unknown at the same viewers (ADR-0417 §2:3), so the owner's
    stamps its trigger carries, and a second tap's at normal its joined input carries, raise
    nothing: its say and level stay a stranger's at none and its home the shared things
    (ADR-0402 §2:2, §3:1's "raises no level"), as the tree before the format step gave them,
    each part keeping its own score whole."""
    taking = _AsksAgainAndTakesItOver()
    harness = _harness(_Planner(_asks, taking), identities=_linked())
    await harness.engine.start()
    try:
        conversation = await open_conversation(harness)
        await harness.engine.write_message(conversation, message=said("m-1", "book the table"))
        (first,) = await _until_requests(harness, 1)
        await _frozen(harness, str(first.activation_id))
        await _tapped(harness, first, State.APPROVED, None)
        requests = await _until_requests(harness, 2)
        (again,) = [one for one in requests if one.id != first.id]
        work = str(again.activation_id)
        await _tapped(harness, again, State.APPROVED, second)

        async def offered() -> bool:
            state = harness.engine._running_state(work)
            return state is not None and bool(state.offers)

        await until(offered, what="the second outcome to be offered to the first tap's work")
        taking.gate.set()
        episode = await _frozen(harness, work)
    finally:
        await harness.engine.aclose()

    assert taking.took
    processing = episode.processing_record
    assert processing is not None
    (taken,) = processing.joined
    assert OWNER_PERSON_ID in holders_of(processing.trigger.score)
    assert (OWNER_PERSON_ID in holders_of(taken.score)) is (second is not None)
    assert (episode.say, episode.level, episode.home) == (
        Say.a_stranger(),
        Sureness.NONE,
        RecordHome.shared(),
    )
    assert OWNER_PERSON_ID not in holders_of(episode.score)


class _TakesItOverAndEnds:
    """The owner's work: it asks, waits, takes the outcome over and ends, telling nothing."""

    def __init__(self) -> None:
        self.gate = asyncio.Event()
        self.waited = False
        self.took = False

    async def __call__(self, exchange: PlanningExchange) -> RoundResponse:
        if not exchange.steps:
            return RoundResponse(calls=(_ask(),))
        if not self.waited:
            self.waited = True
            await self.gate.wait()
            return RoundResponse(calls=(text_call("I asked for your yes.", call_id="m-2"),))
        offer = _offer(exchange)
        if offer is not None and not self.took:
            self.took = True
            take = ProposedCall(
                call_id="take-1", name="answer_offer", arguments={"offer": offer, "take": True}
            )
            return RoundResponse(calls=(take,))
        return RoundResponse()


async def test_a_work_falling_to_none_after_its_episode_stored_the_owner_keeps_the_owner() -> None:
    """ADR-0402 §3:1, once the check decides: the owner's work at normal asks, and its
    episode is written with the owner's stamp; it then takes a tap at none over, which
    lowers its sureness to none, so it stands at none (its state's level, ADR-0395 §5:1).
    The coordinator's ruling 3 completed (PR #4021 issuecomment-7495364425): no write of
    the episode drops or re-holds a stamp an earlier write stored, and none moves its home
    toward the shared things (ADR-0417 §4:5, ADR-0431 §2:4); what a write adds from then
    holds every person's stamp as Unknown. So this one case comes back changed, as the
    ruling lists it: where the build held none, the episode derives the owner with a
    stranger at the owner's lowest sureness, nothing it held dropped, its home and privacy
    the build's. The tree before the format step refused each write from the fall ("a
    write never takes anyone out of a record's say"), ended capture and deleted the
    episode; its last stored write is ``earlier``'s. Its other half, a work at none before
    any write stored a person's stamp, is
    :func:`test_a_tap_at_none_s_work_taking_another_taps_outcome_stays_at_none`."""
    taking = _TakesItOverAndEnds()
    harness = _checked_harness(_Planner(taking), _Rounds())
    _deciding(harness, decides=True)
    await harness.engine.start()
    try:
        conversation = await open_conversation(harness)
        await harness.engine.write_message(conversation, message=said("m-1", "book the table"))
        (request,) = await _until_requests(harness, 1)
        asking = str(request.activation_id)
        earlier = await harness.memory.get(f"activation:{asking}")
        await _tapped(harness, request, State.APPROVED, None)

        async def offered() -> bool:
            state = harness.engine._running_state(asking)
            return state is not None and bool(state.offers)

        await until(offered, what="the approval's input to be offered to the asking work")
        taking.gate.set()
        episode = await _frozen(harness, asking)
    finally:
        await harness.engine.aclose()

    assert taking.took
    assert isinstance(earlier, EpisodicMemory)
    assert earlier.processing_record is not None
    assert earlier.processing_record.is_open
    assert OWNER_PERSON_ID in holders_of(earlier.score)
    assert (earlier.home, earlier.placement.reach) == (RecordHome.owners(), PeopleSet.owner())
    processing = episode.processing_record
    assert processing is not None
    (taken,) = processing.joined
    assert taken.facts is not None
    assert taken.facts.level is Sureness.NONE, "the work falls to none"
    assert set(earlier.score.stamps) <= set(episode.score.stamps), "nothing stored is dropped"
    assert episode.home == earlier.home == RecordHome.owners()
    assert (
        privacy_of(episode.score) == privacy_of(earlier.score) == Viewers.named((OWNER_PERSON_ID,))
    )
    assert episode.say == _BOTH
    assert episode.level is lowest_sureness(episode.score, OWNER_PERSON_ID) is Sureness.NORMAL
