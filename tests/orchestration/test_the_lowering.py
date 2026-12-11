"""ADR-0418 §8:3, §8:4: understanding's doubt lowers the work, through the activation's score.

Where a version records ``weak``, code adds to the activation's score (r, anyone, ``weak``)
for each requester r that is a person or an entity; where it records ``unknown``, (Unknown,
anyone); ``none`` adds nothing, and no other stamp is added (§8:3). It is a kept step of the
score's derivation (ADR-0438 §7:3, §2:1), so every reader of that score sees it: the check,
which reads a lowering only so (§8:4, §6:2), and every write that carries the score
(ADR-0438 §7:2). A lowering only lowers (ADR-0413 §7:2), sets no link's level and no input's
(§7:6), and stays apart from the relay mark (§7:7).

**Readings this lane made, each the safe one, since a lowering only takes power away**
(ADR-0413 §7's note):

* The lowering is held on the activation (§7:5) from the version that records it, and every
  version's counts: a later version's ``none``, an elided version and a re-run take none out.
  ADR-0438 §2:6's discount is of a run's blocks, which a lowering is not.
* The hub's entity is "an entity like any other" (``HUB_ENTITY_ID``), so a work the hub
  requests, which ``main`` builds none of, is lowered as an entity requester is.
* Unknown holds no sureness, so ``weak`` lowers no Unknown requester.

A scripted model where one is run; every other case builds the work's state as the engine
holds it.
"""

from __future__ import annotations

import itertools
from typing import TYPE_CHECKING, Any, Final

import pytest
from test_matters import _AT as _MATTERS_AT
from test_matters import _IDS as _MATTERS_IDS
from test_matters import _matters
from test_matters import _running as _running_on
from test_q2c_outcomes import _booked, _hub
from test_writes_carry_the_activations_score import (
    AT,
    BOTH,
    OWNERS_HOME,
    _handed,
    _shown_message,
    _work,
)
from voices_support import heard

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    SOLE_KIND,
    UNKNOWN,
    ActivationUnderstanding,
    CallKind,
    CheckVerdict,
    PeopleSet,
    RequesterDoubt,
    Say,
    Score,
    Speaker,
    Stamp,
    StartingTable,
    Sureness,
    UnderstandingProducer,
    Unknown,
    Viewers,
    VoiceOutcome,
    derived_home,
    derived_level,
    derived_placement,
    derived_say,
    holders_of,
    lowest_sureness,
    privacy_of,
    reach_score,
)
from ai_assistant.orchestration import authorizer
from ai_assistant.orchestration.authority_check import addressees_of, check_authority
from ai_assistant.orchestration.authorizer import Verdict
from ai_assistant.orchestration.channel_kinds import SenderReads
from ai_assistant.orchestration.cut import BlockKind, BlockList, TakenCut
from ai_assistant.orchestration.said import UNRULED, Recorded
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing import OWNERS_SAY, FakePermissionTableStore
from ai_assistant.testing.parties import OWNER_READ

if TYPE_CHECKING:
    from collections.abc import Callable

    from ai_assistant.core.types import KindTable
    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

_DOORBELL: Final = "entity:doorbell"
_DOUBTS: Final = list(RequesterDoubt)
_IDS: Final = [one.value for one in RequesterDoubt]
#: What ``weak`` adds for the owner, and what ``unknown`` adds (§8:3).
_OWNER_WEAK: Final = Stamp(
    speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.WEAK
)
_UNKNOWN: Final = Stamp(speaker=UNKNOWN, viewers=Viewers.anyone())
#: ADR-0445 §13's row 17: the hub's voice, a kept step of every score, skipped.
_HUBS_VOICE: Final = (HUB_ENTITY_ID, Sureness.NORMAL, VoiceOutcome.SKIPPED, None)


def _version(
    number: int, doubt: RequesterDoubt = RequesterDoubt.NONE, *, relayed: bool = False
) -> ActivationUnderstanding:
    return ActivationUnderstanding(
        version=number,
        recorded_at=AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning="a meaning",
        relayed=relayed,
        unsure_of_requester=doubt,
        score=reach_score(None),
    )


def _owners() -> ActivationState:
    """The owner's hub chat message, at normal, its link read as it arrived."""
    state = _work()
    state.sender_reads = SenderReads(trigger={0: OWNER_READ.link})
    return state


def _with_an_entity() -> ActivationState:
    """The owner's message beside a doorbell's, each read at normal when taken in: the
    owner and the entity its requesters, the entity's voice the live stamp its read gives."""
    doorbell = ReadSender.of(_DOORBELL, Sureness.NORMAL)
    state = _work(OWNER_READ, doorbell)
    state.sender_reads = SenderReads(trigger={0: OWNER_READ.link, 1: doorbell.link})
    assert state.requesters == (_DOORBELL, OWNER_PERSON_ID), "the premise: two requesters"
    return state


def _unidentified() -> ActivationState:
    """An unidentified sender's work: Unknown its one requester, at none."""
    state = _work(ReadSender.of(None, Sureness.NONE))
    assert state.requesters == (UNKNOWN,), "the premise: Unknown requests"
    return state


def _shown_a_page() -> ActivationState:
    """The owner's work shown a page anyone wrote: Unknown already holds a stamp in it."""
    state = _owners()
    _handed(state, "planning", "round:1", Recorded(people=PeopleSet.anyone(), said=UNRULED))
    return state


_WORKS: Final[dict[str, Callable[[], ActivationState]]] = {
    "the-owners": _owners,
    "the-owners-and-an-entitys": _with_an_entity,
    "an-unidentified-senders": _unidentified,
    "the-owners-shown-a-page": _shown_a_page,
}


def _lowered(make: Callable[[], ActivationState], doubt: RequesterDoubt) -> ActivationState:
    state = make()
    state.understood(_version(1, doubt), limit=4)
    return state


def _added(make: Callable[[], ActivationState], doubt: RequesterDoubt) -> set[Stamp]:
    """The stamps a lowering of ``doubt`` adds to the activation's score of ``make``'s work."""
    return set(_lowered(make, doubt).activation_score.stamps) - set(make().activation_score.stamps)


# --- §8:3: the stamps, and no other ----------------------------------------------------------


@pytest.mark.parametrize("work", list(_WORKS), ids=list(_WORKS))
def test_none_adds_nothing(work: str) -> None:
    """§8:3: ``none`` adds nothing, to the score or to anything read from it."""
    plain, lowered = _WORKS[work](), _lowered(_WORKS[work], RequesterDoubt.NONE)
    assert lowered.activation_score == plain.activation_score
    assert lowered.checked_score() == plain.checked_score()
    assert lowered.written_now() == plain.written_now()


def test_weak_adds_the_owner_at_weak_for_anyone() -> None:
    """§8:3: (r, anyone, ``weak``) for the owner, the one requester, and no other stamp."""
    assert _added(_owners, RequesterDoubt.WEAK) == {_OWNER_WEAK}


def test_weak_adds_each_person_or_entity_requester_at_weak_for_anyone() -> None:
    """§8:3: for each requester that is a person or an entity, the entity's included."""
    entity = Stamp(speaker=_DOORBELL, viewers=Viewers.anyone(), sureness=Sureness.WEAK)
    assert _added(_with_an_entity, RequesterDoubt.WEAK) == {_OWNER_WEAK, entity}


def test_weak_lowers_no_unknown_requester() -> None:
    """Unknown is no person and no entity, and holds no sureness: ``weak`` adds nothing."""
    assert _added(_unidentified, RequesterDoubt.WEAK) == set()
    state = _owners()
    state.requesters = (UNKNOWN, OWNER_PERSON_ID)
    state.understood(_version(1, RequesterDoubt.WEAK), limit=4)
    assert set(state.activation_score.stamps) - set(_owners().activation_score.stamps) == {
        _OWNER_WEAK
    }


def test_the_hub_requesting_is_lowered_as_an_entity() -> None:
    """The hub's entity is an entity like any other (ADR-0417 §3:3): a work it requests,
    which ``main`` builds none of, takes (hub, anyone, ``weak``)."""
    state = _owners()
    state.requesters = (HUB_ENTITY_ID,)
    before = set(state.activation_score.stamps)
    state.understood(_version(1, RequesterDoubt.WEAK), limit=4)
    assert set(state.activation_score.stamps) - before == {
        Stamp(speaker=HUB_ENTITY_ID, viewers=Viewers.anyone(), sureness=Sureness.WEAK)
    }


@pytest.mark.parametrize("work", ["the-owners", "an-unidentified-senders"])
def test_unknown_adds_unknown_for_anyone(work: str) -> None:
    """§8:3: (Unknown, anyone), whoever the requesters are, and no other stamp."""
    assert _added(_WORKS[work], RequesterDoubt.UNKNOWN) == {_UNKNOWN}


def test_the_stamps_stand_from_the_version_that_records_them() -> None:
    """§8:3: added where a version records the doubt, and not before."""
    state = _owners()
    state.understood(_version(1), limit=4)
    assert _OWNER_WEAK not in state.activation_score.stamps
    state.understood(_version(2, RequesterDoubt.WEAK), limit=4)
    assert _OWNER_WEAK in state.activation_score.stamps


def test_a_lowering_is_kept_past_a_later_none_and_past_its_versions_elision() -> None:
    """ADR-0413 §7:2, §7:5: held on the activation, never taken out; each version's adds."""
    state = _owners()
    state.understood(_version(1), limit=2)
    state.understood(_version(2, RequesterDoubt.WEAK), limit=2)
    state.understood(_version(3, RequesterDoubt.UNKNOWN), limit=2)
    state.understood(_version(4), limit=2)
    assert [one.version for one in state.understanding] == [1, 4], "the premise: 2 and 3 elided"
    assert {_OWNER_WEAK, _UNKNOWN} <= set(state.activation_score.stamps)


def test_a_first_pass_lowering_stands_through_the_re_run() -> None:
    """ADR-0413 §7:5, ADR-0438 §2:6: the re-run discounts its first pass's runs' blocks; a
    lowering is held on the activation and is no run's block, so it stands."""
    state = _owners()
    page = Recorded(people=PeopleSet.anyone(), said=UNRULED)
    _handed(state, "understanding", "1", page)
    state.understood(_version(1, RequesterDoubt.WEAK), limit=4)
    held = BlockList()
    held.add("page", BlockKind.MEMORY, page)
    state.take_cut(TakenCut(people=PeopleSet.owner(), links=0, unread=0, first_pass=held.blocks))
    state.rerun_begins()
    _handed(state, "understanding", "2", _shown_message())
    state.understood(_version(2), limit=4)
    assert UNKNOWN not in holders_of(state.activation_score), "the premise: the page discounted"
    assert _OWNER_WEAK in state.activation_score.stamps


@pytest.mark.parametrize("doubt", _DOUBTS[1:], ids=_IDS[1:])
def test_every_reader_of_the_score_takes_the_lowering(doubt: RequesterDoubt) -> None:
    """ADR-0438 §7:2, §7:3: the check's score, the score a write carries, and a write's."""
    added = _added(_owners, doubt)
    state = _lowered(_owners, doubt)
    assert added
    assert added <= set(state.checked_score().stamps)
    assert added <= set(state.carried_score().stamps)
    assert added <= set(state.written_now().carried.stamps)
    assert added <= set(state.written_now().at(state.score_at(OWNERS_HOME, AT)).stamps)


# --- a hand-over: the lowering comes with the inputs ------------------------------------------


def _lowering_version(doubt: RequesterDoubt, *continues: str) -> ActivationUnderstanding:
    return _version(1, doubt).model_copy(update={"continues": continues})


@pytest.mark.parametrize("doubt", _DOUBTS[1:], ids=_IDS[1:])
def test_an_absorption_brings_the_absorbed_works_lowering(doubt: RequesterDoubt) -> None:
    """§8:3: a work its understanding lowered, absorbed by a newer one that names it, lowers
    the absorber: no understanding runs again for what it brings (ADR-0349 §7:9), so the
    lowering comes with its inputs, as its senders as read do."""
    older = _running_on("a", _MATTERS_IDS[0], order=1)
    older.understood(_version(1, doubt), limit=4)
    newer = _running_on("b", _MATTERS_IDS[1], order=2, text="for two")
    newer.understood(_lowering_version(RequesterDoubt.NONE, _MATTERS_IDS[0]), limit=4)
    assert not newer.lowered, "the premise: the absorber's own understanding doubts nothing"

    _, absorbed = _matters([older, newer]).merge(newer, newer.understanding[-1], at=_MATTERS_AT)

    assert absorbed == [_MATTERS_IDS[0]]
    assert newer.lowered == older.lowered
    assert set(older.lowered) <= set(newer.activation_score.stamps)
    assert set(older.lowered) <= set(newer.carried_score().stamps)


@pytest.mark.parametrize("doubt", _DOUBTS[1:], ids=_IDS[1:])
async def test_a_take_brings_the_offering_works_lowering_and_still_asks(
    doubt: RequesterDoubt,
) -> None:
    """§8:3, §8:4: a newer work whose understanding lowered it, meant for an older one that
    has acted, is offered and taken: the older work's check reads the lowering, so a
    booking the default row lets at normal still asks, as it did in the newer work."""
    older = _running_on("a", _MATTERS_IDS[0], order=1)
    older.committed = True
    newer = _running_on("a", _MATTERS_IDS[1], order=2, text="only two bedrooms")
    matters = _matters([older, newer])
    version = _lowering_version(doubt, _MATTERS_IDS[0])
    newer.understood(version, limit=4)
    matters.merge(newer, version, at=_MATTERS_AT)
    hub = await _hub(("default", Sureness.NORMAL))
    before = await _booked(
        hub, person=OWNER_PERSON_ID, requesters=older.requesters, score=older.checked_score()
    )
    assert before.verdict is Verdict.ALLOWED, "the premise: the older work runs it"

    matters.answer(older, _MATTERS_IDS[1], take=True, reason=None)

    assert older.lowered == newer.lowered != ()
    after = await _booked(
        hub, person=OWNER_PERSON_ID, requesters=older.requesters, score=older.checked_score()
    )
    assert after.verdict is Verdict.NEEDS_YOU


# --- ADR-0413 §7:2: a lowering never raises anything ----------------------------------------


_BOOK_KIND: Final = CallKind(capability="book", name=SOLE_KIND)
_THRESHOLDS: Final = (None, Sureness.WEAK, Sureness.NORMAL, Sureness.CONFIRMED)


async def _tables() -> list[KindTable | None]:
    """Every table a kind can hold for the owner: its default row, Unknown's, the owner's own."""
    tables: list[KindTable | None] = [None]
    for default, unknown, own in itertools.product(_THRESHOLDS, (False, True), _THRESHOLDS):
        if unknown and default is not None and default > Sureness.WEAK:
            continue  # §2:9: no default row above weak while Unknown's row stands
        store = FakePermissionTableStore()
        start = StartingTable(
            kind=_BOOK_KIND,
            default_threshold=default,
            unknown_may=unknown,
            audience=Viewers.no_one(),
        )
        await store.write_starting_tables((start,))
        if own is not None:
            await store.add_row(_BOOK_KIND, OWNER_PERSON_ID, by=OWNER_PERSON_ID)
            await store.set_threshold(_BOOK_KIND, OWNER_PERSON_ID, own, by=OWNER_PERSON_ID)
        tables.append(await store.table(_BOOK_KIND))
    return tables


def _checked(state: ActivationState, table: KindTable | None) -> Any:
    requesters = state.requesters or ()
    persons = [one for one in requesters if isinstance(one, str) and one.startswith("person:")]
    return check_authority(
        _BOOK_KIND,
        table,
        score=state.checked_score(),
        requesters=requesters,
        trusted=dict.fromkeys(persons, ()),
        fixed_grounds=(),
    )


def _short(check: Any) -> set[Speaker]:
    short = {VoiceOutcome.SHORT_BY_SURENESS, VoiceOutcome.SHORT_BY_SPEAKER}
    return {one.speaker for one in check.voices if one.outcome in short}


async def test_a_lowering_never_raises_a_voice_a_privacy_or_a_verdict() -> None:
    """ADR-0413 §7:2, over every doubt, every work above and every table a kind can hold:
    each stamp stays, no speaker's sureness rises, the privacy does not move, no voice that
    fell short stops falling short, a call that did not pass does not pass, and whom a call
    asks does not change; ``none`` changes nothing."""
    tables = await _tables()
    for (name, make), doubt in itertools.product(_WORKS.items(), _DOUBTS):
        plain, lowered = make(), _lowered(make, doubt)
        before, after = plain.checked_score(), lowered.checked_score()
        assert set(before.stamps) <= set(after.stamps), (name, doubt)
        for speaker in holders_of(before):
            was, now = lowest_sureness(before, speaker), lowest_sureness(after, speaker)
            assert was is None or (now is not None and now <= was), (name, doubt, speaker)
        assert privacy_of(after) == privacy_of(before), (name, doubt)
        assert derived_home(after) == derived_home(before), (name, doubt)
        assert derived_placement(after) == derived_placement(before), (name, doubt)
        for table in tables:
            was_checked, now_checked = _checked(plain, table), _checked(lowered, table)
            assert _short(was_checked) <= _short(now_checked), (name, doubt, table)
            if was_checked.verdict is not CheckVerdict.PASSES:
                assert now_checked.verdict is not CheckVerdict.PASSES, (name, doubt, table)
            asked = addressees_of(table, lowered.requesters or ())
            assert now_checked.addressees in {(), asked}, (name, doubt)
            if doubt is RequesterDoubt.NONE:
                assert now_checked == was_checked, (name, table)


# --- §8:4, through the deciding check -----------------------------------------------------


async def test_a_persons_work_marked_weak_is_checked_at_weak_and_asks() -> None:
    """§8:3, §8:4: the owner at normal, a booking whose default row is ``normal``: on ``main``
    it runs; marked ``weak``, the owner is checked at weak, falls short by sureness, and the
    owner's work asks the owner."""
    hub = await _hub(("default", Sureness.NORMAL))
    for doubt, verdict in ((RequesterDoubt.NONE, Verdict.ALLOWED), (RequesterDoubt.WEAK, None)):
        state = _lowered(_owners, doubt)
        booked = await _booked(
            hub, person=OWNER_PERSON_ID, requesters=state.requesters, score=state.checked_score()
        )
        if verdict is not None:
            assert booked.verdict is verdict, doubt
            assert heard(booked.authority) == [
                _HUBS_VOICE,
                (OWNER_PERSON_ID, Sureness.NORMAL, VoiceOutcome.ALLOWED_ON_NO_ROW, None),
            ]
            continue
        assert (booked.verdict, booked.reason) == (Verdict.NEEDS_YOU, authorizer._NOT_SURE_ENOUGH)
        assert booked.authority is not None
        assert booked.authority.verdict is CheckVerdict.ASKS
        assert booked.authority.addressees == (OWNER_PERSON_ID,)
        assert heard(booked.authority) == [
            _HUBS_VOICE,
            (OWNER_PERSON_ID, Sureness.WEAK, VoiceOutcome.SHORT_BY_SURENESS, Sureness.NORMAL),
        ]


async def test_a_work_marked_unknown_checks_unknowns_voice_beside_the_requesters() -> None:
    """§8:3, §8:4: marked ``unknown``, Unknown's voice is checked beside the owner's: where
    Unknown's row does not stand the call falls short by speaker and asks; where it stands,
    the call passes as on ``main``."""
    for unknown_may, verdict in ((False, Verdict.NEEDS_YOU), (True, Verdict.ALLOWED)):
        rows: list[tuple[object, Sureness | None]] = [("default", Sureness.WEAK)]
        if unknown_may:
            rows.append((UNKNOWN, None))
        hub = await _hub(*rows)
        plain = _owners()
        unmarked = await _booked(
            hub, person=OWNER_PERSON_ID, requesters=plain.requesters, score=plain.checked_score()
        )
        assert unmarked.verdict is Verdict.ALLOWED, "the premise: it runs on main"
        state = _lowered(_owners, RequesterDoubt.UNKNOWN)
        booked = await _booked(
            hub, person=OWNER_PERSON_ID, requesters=state.requesters, score=state.checked_score()
        )
        assert booked.verdict is verdict, unknown_may
        outcome = VoiceOutcome.ALLOWED_ON_NO_ROW if unknown_may else VoiceOutcome.SHORT_BY_SPEAKER
        assert (UNKNOWN, None, outcome, None) in heard(booked.authority)
        assert (OWNER_PERSON_ID, Sureness.NORMAL, VoiceOutcome.ALLOWED_ON_NO_ROW, None) in (
            heard(booked.authority)
        )


async def test_a_work_marked_none_is_checked_as_on_main() -> None:
    """§8:3: ``none`` adds nothing, so every outcome is ``main``'s, the outcome record too."""
    for rows in (
        (("default", Sureness.NORMAL),),
        (("default", Sureness.WEAK),),
        ((OWNER_PERSON_ID, Sureness.CONFIRMED),),
    ):
        hub = await _hub(*rows)
        plain, marked = _owners(), _lowered(_owners, RequesterDoubt.NONE)
        before = await _booked(
            hub, person=OWNER_PERSON_ID, requesters=plain.requesters, score=plain.checked_score()
        )
        after = await _booked(
            hub, person=OWNER_PERSON_ID, requesters=marked.requesters, score=marked.checked_score()
        )
        assert (after.verdict, after.reason, after.authority) == (
            before.verdict,
            before.reason,
            before.authority,
        ), rows


# --- ADR-0413 §7:6: no link's level, no input's ------------------------------------------------


@pytest.mark.parametrize("doubt", _DOUBTS, ids=_IDS)
def test_a_lowering_sets_no_links_level_and_no_inputs_score(doubt: RequesterDoubt) -> None:
    """§7:6: the input keeps the voice it arrived with (§7:5), its senders as read keep
    theirs, and the work's own say and level as its fold keeps them do not move."""
    plain, lowered = _owners(), _lowered(_owners, doubt)
    assert lowered.trigger == plain.trigger
    assert lowered.trigger.score == plain.trigger.score
    assert lowered.sender_reads == plain.sender_reads
    assert lowered.held_senders == plain.held_senders
    assert lowered.said_now() == plain.said_now() == (OWNERS_SAY, Sureness.NORMAL)
    assert lowered.work_facts == plain.work_facts
    assert lowered.requesters == plain.requesters, "the requester stays the requester (§7:2)"


# --- ADR-0413 §7:7: the relay mark stays its own --------------------------------------------


def test_a_work_relayed_and_marked_unknown_keeps_the_two_marks_apart() -> None:
    """§7:7: the relay mark is the version's ``relayed`` and a live stamp the check alone is
    handed (ADR-0441 §4:3), with its stranger in the work's say; the lowering is the
    version's doubt and a kept stamp every write carries. Neither sets the other."""
    relayed = _owners()
    relayed.understood(_version(1, relayed=True), limit=4)
    marked = _lowered(_owners, RequesterDoubt.UNKNOWN)
    both = _owners()
    both.understood(_version(1, RequesterDoubt.UNKNOWN, relayed=True), limit=4)

    (version,) = both.understanding
    assert (version.relayed, version.unsure_of_requester) == (True, RequesterDoubt.UNKNOWN)
    (alone,) = marked.understanding
    assert alone.relayed is False, "a lowering marks nothing relayed"
    # The relay mark: live for the check alone, never kept or carried (ADR-0441 §4:4).
    assert _UNKNOWN in relayed.checked_score().stamps
    assert _UNKNOWN not in relayed.activation_score.stamps
    assert _UNKNOWN not in relayed.carried_score().stamps
    # The lowering: kept, and carried by every write.
    for state in (marked, both):
        assert _UNKNOWN in state.activation_score.stamps
        assert _UNKNOWN in state.carried_score().stamps
        assert _UNKNOWN in state.checked_score().stamps
    # The relay mark's stranger in the work's say; the lowering puts none there.
    assert relayed.said_now()[0] == both.said_now()[0] == BOTH
    assert marked.said_now()[0] == OWNERS_SAY
    # Through the check, Unknown is one voice, whichever mark brought it.
    check = _checked(both, None)
    assert [one.speaker for one in check.voices].count(UNKNOWN) == 1


# --- §8:3's derived values, read from a write's score (ADR-0438 §7:3) ---------------------


def _expected(doubt: RequesterDoubt, plain: Score, lowered: Score) -> None:
    """What a lowering changes in a write's derived values, against ``none``'s.

    ``weak``: the say as it was, the level no higher than ``weak``. ``unknown``: a stranger
    added to the say, the level as it was. Each: the home and the placement as they were.
    """
    assert derived_home(lowered) == derived_home(plain)
    assert derived_placement(lowered) == derived_placement(plain)
    say, level = derived_say(plain), derived_level(plain)
    # A person's work writes these: no derived value of the hub's alone (ADR-0417 §9).
    assert isinstance(say, Say)
    assert isinstance(level, Sureness)
    if doubt is RequesterDoubt.NONE:
        assert lowered == plain
    elif doubt is RequesterDoubt.WEAK:
        assert derived_say(lowered) == say
        assert derived_level(lowered) == min(level, Sureness.WEAK)
    else:
        assert derived_say(lowered) == Say(people=say.people, stranger=True)
        assert derived_level(lowered) == level


@pytest.mark.parametrize("doubt", _DOUBTS, ids=_IDS)
def test_a_writes_derived_values_with_a_lowering(doubt: RequesterDoubt) -> None:
    """ADR-0438 §3:1's write, at the owner's home's mark: ``weak`` gives the owner's say at
    weak, ``unknown`` the owner's say with a stranger at normal; home and placement kept."""
    plain = _owners()
    lowered = _lowered(_owners, doubt)
    at = plain.score_at(OWNERS_HOME, AT)
    before, after = plain.written_now().at(at), lowered.written_now().at(at)
    assert set(after.stamps) == set(before.stamps) | _added(_owners, doubt)
    _expected(doubt, before, after)
    expected = {
        RequesterDoubt.NONE: (OWNERS_SAY, Sureness.NORMAL),
        RequesterDoubt.WEAK: (OWNERS_SAY, Sureness.WEAK),
        RequesterDoubt.UNKNOWN: (BOTH, Sureness.NORMAL),
    }
    assert (derived_say(after), derived_level(after)) == expected[doubt]


@pytest.mark.parametrize("doubt", _DOUBTS, ids=_IDS)
def test_a_write_in_a_work_at_none_derives_what_it_did(doubt: RequesterDoubt) -> None:
    """ADR-0438 §3:3: an unidentified sender's work stands at none; ``weak`` adds nothing,
    and ``unknown``'s Unknown adds no one its say did not hold: a stranger at none."""
    plain, lowered = _unidentified(), _lowered(_unidentified, doubt)
    at = plain.score_at(OWNERS_HOME, AT)
    before, after = plain.written_now().at(at), lowered.written_now().at(at)
    assert (derived_say(after), derived_level(after)) == (derived_say(before), Sureness.NONE)
    assert derived_home(after) == derived_home(before)
    assert derived_placement(after) == derived_placement(before)


def test_unknown_is_a_speaker_and_never_a_sureness() -> None:
    """ADR-0417 §2:4: the stamp ``unknown`` adds holds no sureness."""
    assert isinstance(_UNKNOWN.speaker, Unknown)
    assert _UNKNOWN.sureness is None
