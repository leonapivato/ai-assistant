"""An answer's view is built from its offer, read when the offer was made (reading 3).

What an answer to an offer shows of the offering work is the offer: its meaning, with what
the answer came to and why, which are code's own words (ADR-0349 §7:19-§7:23). So the view
is built from what the offer's meaning was built from, the offering work's in-progress entry
read in the step that made the offer (the coordinator's reading 3: its inputs' labels and
its episode's score, with their say and level, ADR-0395 §5:3), held with the offer and
handed back with its meaning. It no longer depends on whether that work still runs at the
answer:

- a take whose offering work ends while the take's stop record is written (ADR-0349 §7:21),
  which once read the entry after the write and found none;
- a withdrawn answer (ADR-0352 §4:2), the offering work stopped or ended before it ran,
  which never had an entry to read (#4126).

Either way the view was unread, which planning holds as no one's and Unknown's (ADR-0438
§2:3, ``_built``), so every record the answering work wrote afterwards was no one's. Now
those records carry the offering work's people and voices.

What still holds a view unread, each a fault or a shape no merged clause reads otherwise:

- an offer made with no entry, which only a work started from no place lacks;
- a stop's read of the stopped work that fails (ADR-0349 §4:11), the stop still done;
- a refused stop naming its absorber (§4:9), whose result renders no view at all, so its
  unread ``built_from`` contributes nothing.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Final

import pytest
from phases_support import owners_things, until, written
from said_support import built
from test_matter_calls import _AT, _call, _caller, _episode, _wired
from test_matters import _running, _understood
from test_phases_answer_first import (
    _answer_and_spawn,
    _answers,
    _offered,
    _older_script,
    _outcome_of,
    _round_shown,
    _started,
)
from test_phases_matters import _acted_on_one_place, _assistant, _beside, _frozen
from test_phases_matters import _Planner as _RoutedPlanner
from test_phases_matters import _Understanding as _RoutedUnderstanding
from test_planning import _call as _planning_call
from test_planning import _inputs, _stage
from test_planning_blocks import _blocks
from test_planning_decides import _deciding, _planned, _shown
from test_planning_results import _report_blocks

from ai_assistant.core.errors import MemoryStoreError
from ai_assistant.core.types import (
    UNKNOWN,
    MessageAuthor,
    PeopleSet,
    RoundResponse,
    Sureness,
    derived_level,
    derived_placement,
    derived_say,
)
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.cut import Block, BlockKind, Keeping, entry_built_from
from ai_assistant.orchestration.matter_calls import ANSWER_OFFER, STOP_ACTIVATION, calling
from ai_assistant.orchestration.matters import NotAsAsked
from ai_assistant.orchestration.phase_path import PhasePath
from ai_assistant.orchestration.planning import CallOutcome, CallOutcomeKind, OfferShown, PeerShown
from ai_assistant.orchestration.send_check import SendCheckMode
from ai_assistant.testing import OWNERS_SAY, FakePlaceSettingsStore

if TYPE_CHECKING:
    from test_engine import Harness

    from ai_assistant.core.types import FrozenJson, Score, Sight
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.matter_calls import MatterCalls
    from ai_assistant.orchestration.matters import InProgressEntry, Matters
    from ai_assistant.testing import FakePlanStore

OWNER: Final = PeopleSet.owner()
NO_ONE: Final = PeopleSet.no_one()

_OLDER: Final = "remind me about vitamins at 9:30"
_NEWER: Final = "make it 9pm, continues: vitamins"
#: The older's message in the round after the answer's: its first write once the round
#: after the take has been shown what the answer came back with.
_AFTER: Final = "Your reminder stays at 9:30 PM for now."

_A: Final = "0b8f8f0e-2a5c-4c55-9a6c-6a2c1f0b0d11"
_B: Final = "1c9a9f1f-3b6d-4d66-8b7d-7b3d2a1c1e22"
_C: Final = "2dab0a2a-4c7e-4e77-9c8e-8c4e3b2d2f33"


# --- through the phases: a take whose offering work ends while its stop is written ---------


async def _taken_as_the_offering_work_ends(
    monkeypatch: pytest.MonkeyPatch, **knobs: Any
) -> tuple[Harness, _RoutedPlanner, str, str, list[str]]:
    """The older takes the newer's offer; the newer ends before its stop record is written.

    The take sets the newer's stop mark, and the newer's pass, woken, ends on it while the
    answer awaits the stop record (ADR-0349 §7:21): the plan store's write is held until
    the newer has ended, as a store write slower than that pass leaves it.

    Returns:
        The harness, its planner, the conversation, the older's id, and what the hold saw:
        ``ended`` once for the newer's stop record, where the newer had ended before it
        was written.
    """
    understanding, planner = _RoutedUnderstanding(), _RoutedPlanner()
    _older_script(planner, _OLDER, _answer_and_spawn(("9pm", True)))
    harness = await _started(understanding, planner, **knobs)
    conversation, older = await _acted_on_one_place(harness, planner, monkeypatch, _OLDER)
    newer, newer_done = await _beside(harness, conversation, _NEWER, message_id="b-1")
    await _offered(harness, older)

    seen: list[str] = []
    record_stop = harness.plans.record_stop

    async def ended() -> bool:
        return harness.engine._matters.state_of(newer) is None

    async def stop_probe(activation_id: str, /) -> None:
        if activation_id == newer:
            await until(ended, what="the offering work to end")
            seen.append("ended")
        await record_stop(activation_id)

    monkeypatch.setattr(harness.plans, "record_stop", stop_probe)
    planner.hold(_OLDER)[1].set()
    await newer_done
    await _frozen(harness, 2)
    return harness, planner, conversation, older, seen


def _owners_alone(score: Score) -> None:
    """``score`` is the owner's, by the owner, at the owner's level: no Unknown, no no one."""
    assert derived_placement(score).reach == OWNER
    assert all(one.speaker != UNKNOWN for one in score.stamps), "no voice left unread"
    assert derived_say(score) == OWNERS_SAY
    assert derived_level(score) is Sureness.NORMAL


async def test_a_write_after_a_take_carries_the_offering_works_people_and_voice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reading 3: the take's view is the offer's, whatever its work does after the take.

    The older's message after the take is written from a score that took that view in: the
    owner's, the offering work's input being the owner's in the owner's own chat. Read after
    the stop record's write, the entry was gone and the view unread, so that message was
    no one's, its every voice Unknown (ADR-0438 §2:3).
    """
    harness, _, conversation, older, seen = await _taken_as_the_offering_work_ends(monkeypatch)
    try:
        assert seen == ["ended"], "the premise: the offering work ended before its stop record"
        (after,) = [
            one
            for one in await written(harness, conversation)
            if one.author is MessageAuthor.ASSISTANT and one.text == _AFTER
        ]
        _owners_alone(after.score)
        effects = [one for one in await harness.plans.activation_effects([older]) if one.place]
        assert effects, "the older's messages are claimed"
        for effect in effects:
            _owners_alone(effect.score)
    finally:
        await harness.engine.aclose()


async def test_a_message_after_a_take_is_sent_under_the_deciding_send_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0396 §4, deciding: the message after the take is within the work's mark.

    With the view unread the work's mark was no one, and its next message, to the owner's
    own chat, reached beyond it and was refused ("the person this work is for is not one of
    them"); with the view read the mark is the owner's, and the message is sent, checked on
    the stamps the offering work's entry gives.
    """
    harness, planner, conversation, _, seen = await _taken_as_the_offering_work_ends(
        monkeypatch,
        phases={
            "authorizing": functools.partial(AuthorizingStage, send_check=SendCheckMode.DECIDE)
        },
        place_settings=FakePlaceSettingsStore(),
        things=owners_things(),
    )
    try:
        assert seen == ["ended"], "the premise: the offering work ended before its stop record"
        assert _outcome_of(_round_shown(planner, _OLDER, 4), "send_text") == "done"
        assert _AFTER in await _assistant(harness, conversation)
    finally:
        await harness.engine.aclose()


# --- through the phases: an answer withdrawn, the offering work ended before it ran ------


@dataclass
class _Withdrawn:
    """A withdrawn answer's case, as :func:`_withdrawn` drove it."""

    harness: Harness
    planner: _RoutedPlanner
    conversation: str
    older: str
    #: The offering work's entry, as the offer to the older was made with it.
    entry: InProgressEntry
    #: Each offer the older's rounds were shown once the offering work had ended.
    shown_ended: list[OfferShown] = field(default_factory=list)


async def _withdrawn(monkeypatch: pytest.MonkeyPatch, **knobs: Any) -> _Withdrawn:
    """The newer is stopped and has ended before the older's answer runs (§7:7's second).

    The older's round that answers is first shown the open offer, its offering work ended:
    what each such round is shown of an open offer is recorded.
    """
    understanding, planner = _RoutedUnderstanding(), _RoutedPlanner()
    _older_script(planner, _OLDER, _answer_and_spawn(("9pm", True)))
    harness = await _started(understanding, planner, **knobs)
    conversation, older = await _acted_on_one_place(harness, planner, monkeypatch, _OLDER)
    newer, newer_done = await _beside(harness, conversation, _NEWER, message_id="b-1")
    await _offered(harness, older)
    state = harness.engine._matters.state_of(older)
    assert state is not None
    entry = state.offers[newer].entry
    assert entry is not None, "the offer was made with its work's entry"
    case = _Withdrawn(harness, planner, conversation, older, entry)
    offers_open = PhasePath._offers_open

    def recording(self: PhasePath, working: ActivationState | None) -> tuple[OfferShown, ...]:
        shown = offers_open(self, working)
        if harness.engine._matters.state_of(newer) is None:
            case.shown_ended.extend(shown)
        return shown

    monkeypatch.setattr(PhasePath, "_offers_open", recording)
    await harness.engine.stop_activation(newer)
    await newer_done
    planner.hold(_OLDER)[1].set()
    await _frozen(harness, 2)
    return case


async def test_an_open_offer_shown_after_its_work_ended_is_the_offers_people(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#4126: an open offer is built from its own entry, not one read at the round.

    Read at the round, an offering work that had ended had no entry, and the offer was
    shown unread, held as no one's before the answer ran (``_built``).
    """
    case = await _withdrawn(monkeypatch)
    try:
        (shown,) = case.shown_ended
        assert shown.input is None, "an ended work's input is shown withheld, as before"
        assert shown.built_from == entry_built_from(case.entry)
        works = [
            one.people
            for one in await _blocks(_inputs(offers=(shown,)))
            if one.kind is BlockKind.WORK
        ]
        assert works == [OWNER], "the offer's people, not no one"
    finally:
        await case.harness.engine.aclose()


async def test_an_open_offer_after_its_work_ended_is_shown_under_the_deciding_cut(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Production's cut decides (``CUT_MODE``), and an offer's block is not a fetch.

    On ``main`` the offer of a work that had ended was built from no entry, ``_built(None)``:
    no one's, below every cut, so the deciding cut kept it back. It was not shown, the round
    was not offered to answer it, and nothing of it entered the score; ``held unread`` is the
    counting harness's account. Built from the offer's own entry it is the owner's, not below
    an owner's cut: shown, marked offered, with its meaning, and answerable.
    """
    case = await _withdrawn(monkeypatch)
    try:
        (shown,) = case.shown_ended
    finally:
        await case.harness.engine.aclose()

    planned, briefing, _ = await _planned(_deciding(OWNER, offers=(shown,)))
    assert _shown(planned).offers == frozenset({shown.activation_id})
    assert shown.meaning in briefing
    assert [one.people for one in planned.blocks if one.kind is BlockKind.WORK] == [OWNER]

    as_on_main = replace(shown, built_from=None)
    planned, briefing, _ = await _planned(_deciding(OWNER, offers=(as_on_main,)))
    assert _shown(planned).offers == frozenset(), "kept back by the cut, on main"
    assert shown.meaning not in briefing
    assert [one for one in planned.blocks if one.kind is BlockKind.WORK] == []


async def _answered_round(peer: PeerShown, keeping: Keeping) -> tuple[list[Block], str]:
    """The blocks and the request of the round after one whose answer came back as ``peer``."""
    stage, completer, _ = _stage(
        RoundResponse(calls=(_planning_call("c1", "answer_offer"),)), RoundResponse(text="done")
    )
    given = _inputs(keeping=keeping)
    planned = await stage.plan(given)
    later = replace(
        given,
        work=planned.work,
        rounds=(planned.round,),
        labels=planned.labels,
        outcomes=(
            CallOutcome(
                round_id=planned.round.id,
                call_id="c1",
                kind=CallOutcomeKind.DONE,
                result_id="result:1",
                peer=peer,
            ),
        ),
    )
    second = await stage.plan(later)
    return list(second.blocks), repr(completer.last_call.exchange)


async def test_a_withdrawn_answers_meaning_is_shown_to_a_work_with_no_sender() -> None:
    """A work with no sender keeps back what a fetch returned below its floor (§2:4).

    An answer's view is a call's result, so a fetch. On ``main`` a withdrawn answer's view,
    read after its offering work had ended, was unread, below the floor, and kept back: the
    meaning it would show was blanked (``_kept_outcome``). Built from the offer's entry, the
    owner's, it is not below an owner's floor, and the meaning is shown.
    """
    meaning = "Move the reminder to 9 PM."
    no_sender = Keeping(bound=OWNER, against="cut", fetch_floor=OWNER)
    peer = PeerShown(
        activation_id=_B,
        answered="withdrawn",
        not_as_asked=NotAsAsked.STOPPED,
        meaning=meaning,
        built_from=built(OWNER),
    )

    blocks, request = await _answered_round(peer, no_sender)
    assert [(one.kind, one.people, one.fetched) for one in blocks] == [
        (BlockKind.WORK, OWNER, True)
    ]
    assert meaning in request

    blocks, request = await _answered_round(replace(peer, built_from=None), no_sender)
    assert blocks == [], "kept back below the floor, on main"
    assert meaning not in request


async def test_a_write_after_a_withdrawn_answer_carries_the_offers_people_and_voice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#4126: the withdrawn answer's view is the offer's, though its work has ended.

    The older's message after the answer is the owner's: the offer was made from the
    owner's input in the owner's own chat. Read at the answer, the offering work had no
    entry, the view was unread, and that message was no one's, a stranger's voice in it.
    """
    case = await _withdrawn(monkeypatch)
    try:
        assert _answers(_round_shown(case.planner, _OLDER, 3)) == ["withdrawn"], "the premise"
        (after,) = [
            one
            for one in await written(case.harness, case.conversation)
            if one.author is MessageAuthor.ASSISTANT and one.text == _AFTER
        ]
        _owners_alone(after.score)
        for effect in await case.harness.plans.activation_effects([case.older]):
            if effect.place:
                _owners_alone(effect.score)
    finally:
        await case.harness.engine.aclose()


async def test_a_message_after_a_withdrawn_answer_is_sent_under_the_deciding_send_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#4126, deciding: the message after the withdrawn answer is checked on the offer's."""
    case = await _withdrawn(
        monkeypatch,
        phases={
            "authorizing": functools.partial(AuthorizingStage, send_check=SendCheckMode.DECIDE)
        },
        place_settings=FakePlaceSettingsStore(),
        things=owners_things(),
    )
    try:
        assert _answers(_round_shown(case.planner, _OLDER, 3)) == ["withdrawn"], "the premise"
        assert _outcome_of(_round_shown(case.planner, _OLDER, 4), "send_text") == "done"
        assert _AFTER in await _assistant(case.harness, case.conversation)
    finally:
        await case.harness.engine.aclose()


# --- the runner alone --------------------------------------------------------------------


def _an_offer() -> tuple[Matters, MatterCalls, FakePlanStore, ActivationState, ActivationState]:
    """An older that has acted, offered a newer's input on its own place (§7:17)."""
    older = _running("a", _A, order=1)
    older.committed = True
    newer = _running("a", _B, order=2)
    matters, calls, _, plans = _wired([older, newer])
    matters.merge(newer, _understood(newer, _A), at=_AT)
    return matters, calls, plans, older, newer


def _offers_entry(older: ActivationState) -> InProgressEntry:
    """The entry the offer to ``older`` was made with, read in the step that made it."""
    entry = older.offers[_B].entry
    assert entry is not None, "a running offering work started from a place has one"
    return entry


async def test_a_takes_view_is_the_offers_though_its_work_ends_during_the_stop() -> None:
    """The offering work ends while its stop record is written: the view is the offer's."""
    matters, calls, plans, older, newer = _an_offer()
    entry = _offers_entry(older)
    record_stop = plans.record_stop

    async def ending(activation_id: str, /) -> None:
        newer.processing(_AT, None)  # its pass ends on its stop mark
        await record_stop(activation_id)

    plans.record_stop = ending  # type: ignore[method-assign]  # the write, its work ending first
    caller = _caller(older)
    with calling(caller):
        await calls.run(_call(ANSWER_OFFER, offer=_episode(_B), take=True))
    assert matters.entry(_B) is None, "ended once its stop record is written"
    (shown,) = caller.shown.values()
    assert shown.answered == "taken"
    assert shown.built_from == entry_built_from(entry)


@pytest.mark.parametrize("ended", [False, True])
async def test_a_withdrawn_answers_view_is_the_offers(*, ended: bool) -> None:
    """#4126, ADR-0352 §4:2: stopped, or ended too, before the answer: the offer's view."""
    matters, calls, _, older, newer = _an_offer()
    entry = _offers_entry(older)
    newer.stop()
    if ended:
        newer.processing(_AT, None)
        assert matters.entry(_B) is None, "the premise: no entry to read at the answer"
    caller = _caller(older)
    with calling(caller):
        await calls.run(_call(ANSWER_OFFER, offer=_episode(_B), take=True))
    (shown,) = caller.shown.values()
    assert (shown.answered, shown.not_as_asked) == ("withdrawn", NotAsAsked.STOPPED)
    assert shown.built_from == entry_built_from(entry)


@pytest.mark.parametrize("take", [True, False])
async def test_a_views_offer_made_with_no_entry_is_unread_a_fault_only(*, take: bool) -> None:
    """Fault-only: an offer made with no entry leaves the view unread, no one's.

    Only a work started from no place has no entry (``Matters.entry``), and every offering
    work has begun its conversation before its understanding makes the offer, so this is a
    fault's case alone; the view fails closed (``_built``).
    """
    _, calls, _, older, _ = _an_offer()
    # The fault: the offer was made with no entry.
    older.offers[_B] = replace(older.offers[_B], entry=None)
    caller = _caller(older)
    arguments: dict[str, FrozenJson] = {"offer": _episode(_B), "take": take}
    if not take:
        arguments["reason"] = "not this work's"
    with calling(caller):
        await calls.run(_call(ANSWER_OFFER, **arguments))
    (shown,) = caller.shown.values()
    assert shown.answered == ("taken" if take else "declined")
    assert shown.built_from is None
    blocks = await _report_blocks("answer_offer", peer=shown)
    assert [(one.kind, one.people) for one in blocks] == [(BlockKind.WORK, NO_ONE)]


async def test_a_stops_failed_read_leaves_its_view_unread_a_fault_only() -> None:
    """ADR-0349 §4:11, fault-only: the stop is done, its view not read, so no one's."""
    older, asker = _running("a", _A, order=1), _running("b", _B, order=2)
    matters, calls, _, _ = _wired([older, asker])

    async def unreadable(activation_id: str, *, owner_records: bool, sight: Sight) -> None:
        del activation_id, owner_records, sight
        msg = "the memory store is unavailable"
        raise MemoryStoreError(msg)

    matters.peer_read = unreadable  # type: ignore[method-assign]  # the read fails, once stopped
    caller = _caller(asker, running=frozenset({_A}))
    with calling(caller):
        await calls.run(_call(STOP_ACTIVATION, work=_episode(_A)))
    (shown,) = caller.shown.values()
    assert (shown.stopped, shown.view, shown.built_from) == (True, None, None)
    blocks = await _report_blocks("stop_work", peer=shown)
    assert [(one.kind, one.people) for one in blocks] == [(BlockKind.WORK, NO_ONE)]


async def test_a_refused_stop_naming_its_absorber_renders_no_view_and_holds_no_block() -> None:
    """ADR-0349 §4:9: refused, code's own words and the absorber by its label, no view.

    Its ``built_from`` is never read: a call not done renders no result (ADR-0364 §6:1), so
    no block is held from it and nothing of it enters the work's score.
    """
    older = _running("a", _A, order=1)
    absorber = _running("c", _C, order=3)
    asker = _running("b", _B, order=2)
    matters, calls, stops, _ = _wired([older, absorber, asker])
    _understood(older)
    matters.merge(absorber, _understood(absorber, _A), at=_AT)
    caller = _caller(asker, running=frozenset({_A}))
    with calling(caller):
        refused = await calls.run(_call(STOP_ACTIVATION, work=_episode(_A)))
    (shown,) = caller.shown.values()
    assert shown == PeerShown(activation_id=_A, absorbed_by=_C)
    assert stops.stopped == []
    blocks = await _report_blocks(
        "stop_work",
        kind=CallOutcomeKind.NOT_DONE,
        result_id=None,
        reason=getattr(refused, "reason", None),
        peer=shown,
    )
    assert blocks == ()


async def test_a_view_read_is_held_as_what_it_is_built_from() -> None:
    """The contrast: a take's view built from an entry is held as that entry's people."""
    peer = PeerShown(activation_id=_B, answered="taken", built_from=built(OWNER))
    blocks = await _report_blocks("answer_offer", peer=peer)
    assert [(one.kind, one.people) for one in blocks] == [(BlockKind.WORK, OWNER)]
