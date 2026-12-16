"""A tap is an input from the person who tapped, at the level the tap came by (ADR-0402).

The facts a tap's outcome gives its work (§2:1, §2:2), the say and level its input carries
(§2:3), its tapper being no sender (§2:4), the joined case (§3:1) and an expiry as built
(§4:1), each admitted as the engine admits an approval's outcome (``admit_channel``) and
read as the readers read it. Nothing it gives decides before the check's switch (§1:2):
while the check's mode counts, the facts a work records, which every built reader reads,
are as built, and the tap's are kept beside them for its say and level and the check's
count alone; once it decides, they are the facts recorded. The engine's own path, the
reply and the refusals are ``test_phases_tap_carries_authority``'s.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

import pytest
from sight_support import by_whom
from test_approval_calls import _request
from test_authorizer_check import (
    _LINE,
    _approvals_texts,
    _Hub,
    _tables,
)
from voices_support import owners, unknowns

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ApprovalGiver,
    ApprovalRequestState,
    ApprovalTap,
    AuthorityCheck,
    AuthorityKind,
    CallKind,
    ChannelIdentity,
    ChannelInput,
    CheckedFor,
    CheckVerdict,
    DueNow,
    InputSender,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RefusalGround,
    Say,
    ScheduledOccurrence,
    ScheduledTask,
    SightBound,
    Speaker,
    Sureness,
    TextChannelPayload,
    Unknown,
    VoiceCheck,
    VoiceOutcome,
    WholeTextReply,
    WorkAuthority,
    WorkFacts,
    WorkFor,
    converted_score,
    said_score,
)
from ai_assistant.orchestration import authorizer
from ai_assistant.orchestration.activation_state import ActivationState, admit_channel
from ai_assistant.orchestration.approvals import THE_APPROVALS, AskedFrom, tap_of, tap_said
from ai_assistant.orchestration.cut import CutMode, has_a_sender
from ai_assistant.orchestration.matters import held_inputs
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.orchestration.task_scheduler import SCHEDULE
from ai_assistant.orchestration.work_facts import (
    check_runs_for,
    facts_now,
    found_requesters,
    persons_authority,
    persons_work,
    started,
    tapper,
)
from ai_assistant.testing.parties import tap_read_as
from ai_assistant.testing.scores import OWNERS_SAY, OWNERS_SCORE

if TYPE_CHECKING:
    from ai_assistant.core.types import ApprovalRequest, LevelField

_AT: Final = datetime(2026, 12, 1, 15, 21, tzinfo=UTC)
_LINE_PLACE: Final = ChannelIdentity(channel_type="telegram", instance_id="owner-line")
_OWNER: Final = Say.owner()
_STRANGER: Final = Say.a_stranger()
_BOTH: Final = Say.owner_with_a_stranger()
_FOR_THE_OWNER: Final = WorkFor.for_person(OWNER_PERSON_ID)
_OWNERS_NOW: Final = WorkAuthority(kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,))
_UNIDENTIFIED: Final = WorkAuthority(kind=AuthorityKind.SENDERS, unidentified=True)
_IN_ADVANCE: Final = WorkAuthority(kind=AuthorityKind.IN_ADVANCE, persons=(OWNER_PERSON_ID,))
_BUILT: Final = WorkFacts(
    for_whom=_FOR_THE_OWNER, authority=WorkAuthority.none(), level=Sureness.NONE
)

#: Each mode a build runs the check in: counting, as this build's, and deciding, as the
#: switch's (ADR-0397 §7:6).
_MODES: Final = pytest.mark.parametrize("decides", [False, True], ids=["counting", "deciding"])


def _tap(level: Sureness | None, *, person: str | None = OWNER_PERSON_ID) -> ApprovalTap:
    """A tap as its surface records it (ADR-0377 §4:1); ``level`` ``None`` as an answer
    recorded before the level was (§4:3)."""
    return tap_read_as(ApprovalGiver.USER_TAP_ON_HUB_PANEL, _AT, person=person, level=level)


def _answered(
    state: ApprovalRequestState,
    tap: ApprovalTap | None,
    *,
    level: LevelField = Sureness.NORMAL,
) -> ApprovalRequest:
    """A request the owner's work wrote at ``level``, ended ``state`` by ``tap``."""
    return _request(state=state, answer=tap, say=_OWNER, level=level)


def _outcome(
    request: ApprovalRequest,
    *,
    decides: bool,
    activation_id: str = "7a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d",
) -> ActivationState:
    """The activation the request's outcome starts, as ``Engine._admit_approval`` admits it."""
    tap = tap_of(request)
    said = (request.say, request.level) if tap is None else tap_said(request, tap)
    state = admit_channel(
        ChannelInput(target=THE_APPROVALS, payload=TextChannelPayload(text="approved")),
        None,
        clock=lambda: _AT,
        id_factory=lambda: activation_id,
        said=said,
        tap=tap,
        check_decides=decides,
    )
    state.input_messages = (
        RecordedInputMessage(
            text="approved",
            sent_at=_AT,
            score=said_score(
                ADDS_NO_ONE if tap is None else said[0], LOWERS_NOTHING if tap is None else said[1]
            ),
        ),
    )
    return state


def _asking(level: Sureness = Sureness.NORMAL) -> ActivationState:
    """The owner's work on the line, at ``level``, which asked."""
    held = InputSender(speaker=OWNER_PERSON_ID)
    return admit_channel(
        ChannelInput(target=_LINE_PLACE, payload=TextChannelPayload(text="book it")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: "3f2c1a9e-8b4d-4c6e-9f1a-2b3c4d5e6f70",
        messages=(
            RecordedInputMessage(
                text="book it",
                sent_at=_AT,
                sender=held,
                # ADR-0418 §5:6: the sender's level is its message's score's.
                score=said_score(_OWNER, level),
            ),
        ),
    )


def _task_work() -> ActivationState:
    """The owner's task's work, carrying their authority in advance at normal (ADR-0368 §6:1)."""
    task = ScheduledTask(
        id="t-1",
        requesters=(OWNER_PERSON_ID,),
        setting_connection=None,
        when=DueNow(),
        instruction="book the table",
        parent="act-0",
        set_in=_LINE_PLACE,
        set_at=_AT,
        chain_length=1,
        occurrences=(ScheduledOccurrence(number=1, due_at=_AT),),
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    return admit_channel(
        ChannelInput(target=SCHEDULE, payload=TextChannelPayload(text="book the table")),
        None,
        clock=lambda: _AT,
        id_factory=lambda: "5b6c7d8e-9f0a-4b1c-8d2e-3f4a5b6c7d8e",
        task=task,
        said=(_OWNER, Sureness.NORMAL),
    )


def _tap_started(trigger: RecordedChannelTrigger, tap: ApprovalTap) -> WorkFacts:
    """The facts a tap gives its outcome's work, its requesters found from the tap (§2:1)."""
    return started(trigger, found_requesters(trigger, tap=tap), tap=tap)


def _taken(asking: ActivationState, outcome: ActivationState) -> None:
    """The asking work takes the outcome over, as ``Matters.answer`` hands it in (§3:1)."""
    asking.take_inputs(
        held_inputs(outcome, at=_AT + timedelta(seconds=5)),
        merged=[str(outcome.activation_id)],
        tapped=outcome.tap_lowers,
    )


# --- §2:1, §2:2: the facts of a tap's work -------------------------------------------------


@pytest.mark.parametrize("state", [ApprovalRequestState.APPROVED, ApprovalRequestState.DENIED])
@pytest.mark.parametrize("level", [Sureness.NORMAL, Sureness.WEAK])
def test_a_tap_gives_its_work_its_tappers_authority_at_the_taps_level(
    state: ApprovalRequestState, level: Sureness
) -> None:
    """§2:1, §2:2: approved or denied alike, for the request's person, carrying its
    tapper's authority now, at the level the tap came by, as its sureness."""
    request = _answered(state, _tap(level))
    assert tap_of(request) == _tap(level)
    assert _tap_started(_outcome(request, decides=False).trigger, _tap(level)) == WorkFacts(
        for_whom=_FOR_THE_OWNER, authority=_OWNERS_NOW, level=level
    )


@pytest.mark.parametrize("tap", [_tap(None), _tap(Sureness.NONE), _tap(None, person=None)], ids=str)
def test_a_tapper_at_none_counts_as_an_unidentified_sender(tap: ApprovalTap) -> None:
    """§2:1: an answer recorded before its level was (ADR-0377 §4:3, §4:4), one at none, and
    one naming no one: an unidentified sender's authority, at none (ADR-0368 §3:4, §9:4)."""
    assert not tapper(tap).identified
    facts = _tap_started(
        _outcome(_answered(ApprovalRequestState.APPROVED, tap), decides=True).trigger, tap
    )
    assert facts == WorkFacts(for_whom=_FOR_THE_OWNER, authority=_UNIDENTIFIED, level=Sureness.NONE)
    assert persons_work(facts, ()) is None
    assert check_runs_for(facts, own_input=True) == (CheckedFor.anyone(),)


def test_an_expiry_is_no_taps_and_a_tap_on_another_input_reads_as_built() -> None:
    """§4:1: an expiry stays as built; and only an approval's outcome reads its tap."""
    expired = _request(state=ApprovalRequestState.EXPIRED, answer=None)
    assert tap_of(expired) is None
    assert tap_of(_request()) is None, "a pending request is no outcome"
    line = _asking()
    tap = _tap(Sureness.NORMAL)
    requesters = found_requesters(line.trigger, tap=tap)
    assert started(line.trigger, requesters, tap=tap) == line.started_facts


# --- §1:2: what decides, and what is kept ---------------------------------------------------


def test_while_the_check_counts_the_recorded_facts_are_the_taps_too() -> None:
    """§1:2: the count mode's reading, a tap's facts kept beside facts as built, none at none,
    ended with the check's swap (ADR-0441 §8:1, ADR-0439 §10:2): a work admitted counting
    records the tap's facts, and every reader reads them. On ``main`` it recorded none, at
    none, for the owner, ran the check for no one and read no person's authority."""
    state = _outcome(_answered(ApprovalRequestState.APPROVED, _tap(Sureness.NORMAL)), decides=False)

    tapped = WorkFacts(for_whom=_FOR_THE_OWNER, authority=_OWNERS_NOW, level=Sureness.NORMAL)
    assert state.started_facts == tapped
    assert state.work_facts == tapped
    assert state.tapped_facts == tapped
    assert not state.check_decides
    assert state.tap_lowers is Sureness.NORMAL
    assert check_runs_for(state.work_facts, own_input=True) == (
        CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),
    )
    assert persons_authority(state.work_facts, state.held_senders) == OWNER_PERSON_ID
    assert persons_work(state.work_facts, state.held_senders) == OWNER_PERSON_ID
    assert state.open_processing().facts == state.tapped_facts


def test_once_the_check_decides_the_recorded_facts_are_the_taps() -> None:
    """§1:2, §2:2, §2:5: the switch's build records the tap's facts, which every reader
    then reads as any work's whose facts give it authority."""
    state = _outcome(_answered(ApprovalRequestState.APPROVED, _tap(Sureness.NORMAL)), decides=True)

    tapped = WorkFacts(for_whom=_FOR_THE_OWNER, authority=_OWNERS_NOW, level=Sureness.NORMAL)
    assert state.started_facts == tapped
    assert state.tapped_facts == tapped
    assert state.tap_lowers is Sureness.NORMAL
    assert check_runs_for(state.work_facts, own_input=True) == (
        CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),
    )
    assert persons_authority(state.work_facts, state.held_senders) == OWNER_PERSON_ID
    assert persons_work(state.work_facts, state.held_senders) == OWNER_PERSON_ID


# --- §2:3: the input's say and level, kept from this build ---------------------------------


@_MODES
@pytest.mark.parametrize("level", [Sureness.NORMAL, Sureness.WEAK])
def test_a_taps_input_carries_its_tappers_say_with_its_requests_at_the_lowest(
    level: Sureness, *, decides: bool
) -> None:
    """§2:3: the owner's say, at the lowest of the tap's level and the request's, on the
    trigger, its state's say and level and the episode's, in either mode."""
    state = _outcome(_answered(ApprovalRequestState.DENIED, _tap(level)), decides=decides)

    assert (state.trigger.say, state.trigger.level) == (_OWNER, level)
    assert (state.say, state.level) == (_OWNER, level)
    assert state.sureness is level
    assert state.episode_said() == (_OWNER, level)


def test_an_approval_of_a_request_a_weak_work_wrote_runs_at_weak() -> None:
    """§2's note, ADR-0395 §5:1: tapped at normal, its level of context is its request's."""
    request = _answered(ApprovalRequestState.APPROVED, _tap(Sureness.NORMAL), level=Sureness.WEAK)
    for decides in (False, True):
        state = _outcome(request, decides=decides)
        assert (state.say, state.level) == (_OWNER, Sureness.WEAK)
        # ADR-0439 §6:1: the confirmer's lowest stamp in the trigger's score, the request's.
        assert state.sureness is Sureness.WEAK
        assert state.episode_said() == (_OWNER, Sureness.WEAK)


def test_a_tapper_at_none_adds_a_stranger_at_none() -> None:
    """§2:1, §2:3: read as an unidentified sender's words are (ADR-0395 §3's second row),
    taken with its request's as ADR-0407 §5:2 folds them (§17's row for §2:3): anyone's
    voice is added and lowers no level on the input; the work's sureness, none, still
    lowers its state's."""
    state = _outcome(_answered(ApprovalRequestState.APPROVED, _tap(None)), decides=False)

    assert (state.trigger.say, state.trigger.level) == (_BOTH, Sureness.NORMAL)
    assert state.episode_said() == (_BOTH, Sureness.NONE)
    # The count mode's reading, the facts as built, ended with the check's swap (ADR-0441
    # §8:1): an unidentified sender's, at none, in either mode; ``_BUILT`` on ``main``.
    assert state.started_facts == WorkFacts(
        for_whom=_FOR_THE_OWNER, authority=_UNIDENTIFIED, level=Sureness.NONE
    )


def test_the_episode_of_an_approved_card_from_a_normal_work_is_not_at_none() -> None:
    """#3869's case: its episode stores the owner's say at normal, where it stored none,
    so a later work shown it is not lowered (ADR-0395 §5:3, §5:6)."""
    state = _outcome(_answered(ApprovalRequestState.APPROVED, _tap(Sureness.NORMAL)), decides=False)
    stored = state.episode_said()
    assert stored == (_OWNER, Sureness.NORMAL)

    later = _asking()
    later.trigger = later.trigger.model_copy(
        update={"score": said_score(stored[0], stored[1], later.trigger.labels)}
    )
    assert (later.say, later.level) == (_OWNER, Sureness.NORMAL)


# --- §2:4: the tapper is no sender ---------------------------------------------------------


@_MODES
def test_the_tapper_is_no_sender(*, decides: bool) -> None:
    """§2:4: its parties stay empty and its trigger records no sender, so its sight and
    whether it is a work with a sender read it as before (ADR-0383 §6:5, ADR-0394 §2:2)."""
    tapped = _outcome(
        _answered(ApprovalRequestState.APPROVED, _tap(Sureness.NORMAL)), decides=decides
    )
    # ADR-0403 §2:1: an expiry starts no work, so the work as built is one whose answer
    # records no tap (``tap_of`` reads none), whose facts stay as built.
    untapped = _outcome(_answered(ApprovalRequestState.APPROVED, None), decides=decides)

    assert tapped.trigger.parties == ()
    assert tapped.trigger.senders == ()
    assert tapped.held_senders == ()
    # ADR-0439 §5:1: a work no person sent has Unknown as its requester, unidentified at none.
    assert untapped.started_facts == WorkFacts(
        for_whom=_FOR_THE_OWNER, authority=_UNIDENTIFIED, level=Sureness.NONE
    )
    # ADR-0420 §6:8: a sight takes a bound per requester and per sender. The tapper is no
    # sender but is the work's requester (ADR-0418 §5:1), so its sight is the owner's
    # ``person`` bound, as the build's bound for whom it was for gave it; an expiry,
    # Unknown requesting it, an ``anyone`` bound alone (ADR-0442 §14's row A2).
    assert tapped.sight is not None
    assert by_whom(tapped.sight) == (SightBound.person(OWNER_PERSON_ID),)
    assert untapped.sight is not None
    assert by_whom(untapped.sight) == (SightBound.anyone(),)
    for cut in CutMode:
        for check in SayCheckMode:
            assert not has_a_sender(tapped, cut=cut, say_check=check)


# --- §3:1: the joined case -------------------------------------------------------------------


@_MODES
def test_a_tap_taken_by_a_normal_work_at_weak_lowers_its_level_and_keeps_its_authority(
    *, decides: bool
) -> None:
    """§3:1: the asking work's say and level take the outcome in, in either mode, and its
    sureness is lowered to the tap's too (ADR-0439 §6:1); its authority never moves."""
    asking = _asking()
    outcome = _outcome(
        _answered(ApprovalRequestState.APPROVED, _tap(Sureness.WEAK)), decides=decides
    )

    _taken(asking, outcome)

    (taken,) = asking.joined
    assert (taken.say, taken.level) == (_OWNER, Sureness.WEAK)
    assert (asking.say, asking.level) == (_OWNER, Sureness.WEAK)
    facts = asking.work_facts
    assert facts is not None
    assert facts.authority == _OWNERS_NOW
    # ADR-0439 §6:1: the outcome's score lowers the taking work, in count mode too.
    assert facts.level is Sureness.WEAK


@_MODES
def test_a_tap_taken_by_a_weak_work_raises_nothing(*, decides: bool) -> None:
    """§3:1: a tap never raises the asking work, whose own level is its request's."""
    asking = _asking(Sureness.WEAK)
    outcome = _outcome(
        _answered(ApprovalRequestState.APPROVED, _tap(Sureness.NORMAL), level=Sureness.WEAK),
        decides=decides,
    )

    _taken(asking, outcome)

    assert (asking.say, asking.level) == (_OWNER, Sureness.WEAK)
    facts = asking.work_facts
    assert facts is not None
    assert (facts.authority, facts.level) == (_OWNERS_NOW, Sureness.WEAK)


@_MODES
def test_a_tasks_work_taking_its_own_taps_outcome_keeps_its_authors_authority(
    *, decides: bool
) -> None:
    """§3:1, §8: ``joined`` compares authority kinds, not people; a tap's outcome is compared
    with nothing, so the task's work keeps its author's authority in advance."""
    asking = _task_work()
    outcome = _outcome(
        _answered(ApprovalRequestState.APPROVED, _tap(Sureness.WEAK)), decides=decides
    )

    _taken(asking, outcome)

    facts = asking.work_facts
    assert facts is not None
    assert facts.authority == _IN_ADVANCE
    # ADR-0439 §6:1: the outcome's score lowers the taking work, in count mode too.
    assert facts.level is Sureness.WEAK
    assert check_runs_for(facts, own_input=False) == (
        CheckedFor.for_person(OWNER_PERSON_ID, facts.level),
    )


def test_a_join_with_a_taps_level_lowers_and_never_raises() -> None:
    """A tap's outcome joined (``facts_now``): the lower of the two, the authority untouched.

    ``joined`` and its ``tapped`` level are gone (ADR-0418 §5:7): the facts as they stand
    are derived from the requesters' stamps across the work's inputs' scores, its own
    input's, the owner at weak, then the joined one's.
    """
    held = WorkFacts(for_whom=_FOR_THE_OWNER, authority=_IN_ADVANCE, level=Sureness.WEAK)
    own = said_score(_OWNER, Sureness.WEAK)

    def joined_by(tap: ApprovalTap | None) -> WorkFacts:
        outcome = _outcome(_answered(ApprovalRequestState.APPROVED, tap), decides=True)
        (one, *_) = held_inputs(outcome, at=_AT)
        return facts_now(held, (OWNER_PERSON_ID,), (own, one.score), in_advance=True)

    assert joined_by(_tap(Sureness.NORMAL)) == held
    assert joined_by(None) == held, "an input no person sent lowers nothing"
    # Q1 "S3: cannot occur": a tap at none is refused before it is recorded, so none is
    # taken in; ``test_telegram_cards``'s ``test_a_tap_whose_link_stands_at_none_...`` and
    # ``test_a_tap_by_an_account_no_link_ties_changes_nothing`` assert the refusal.


@_MODES
def test_a_taps_work_taking_another_taps_outcome_keeps_its_level(*, decides: bool) -> None:
    """§2:2, §3:1, ADR-0395 §5:1: a tap's work that asked again takes the second tap's
    outcome over; its say and level, and its episode's, stay at the taps' level, never at
    the built facts' none, and the facts it records are its tapper's in either mode."""
    first = _outcome(
        _answered(ApprovalRequestState.APPROVED, _tap(Sureness.NORMAL)), decides=decides
    )
    second = _outcome(
        _answered(ApprovalRequestState.APPROVED, _tap(Sureness.NORMAL)),
        decides=decides,
        activation_id="9c8b7a6f-5e4d-4c3b-8a29-1f0e9d8c7b6a",
    )
    assert first.episode_said() == (_OWNER, Sureness.NORMAL)

    _taken(first, second)

    assert (first.say, first.level) == (_OWNER, Sureness.NORMAL)
    assert first.episode_said() == (_OWNER, Sureness.NORMAL)
    assert first.cut_said is None or first.cut_said.level is Sureness.NORMAL
    (_taken_in,) = first.joined
    # A joined input records no facts (ADR-0418 §5:7): the work's, derived, stand for them.
    # The count mode's reading, the facts as built, none at none, ended with the check's
    # swap (ADR-0441 §8:1): on ``main`` a counting work's were ``_BUILT``.
    assert first.work_facts == first.tapped_facts
    assert first.requesters == (OWNER_PERSON_ID,)


def test_a_taps_work_at_weak_taking_a_normal_tap_stays_at_weak() -> None:
    """§3:1: the kept level is lowered by a join, never raised by it."""
    first = _outcome(_answered(ApprovalRequestState.APPROVED, _tap(Sureness.WEAK)), decides=False)
    second = _outcome(
        _answered(ApprovalRequestState.APPROVED, _tap(Sureness.NORMAL)),
        decides=False,
        activation_id="9c8b7a6f-5e4d-4c3b-8a29-1f0e9d8c7b6a",
    )

    _taken(first, second)

    assert (first.say, first.level) == (_OWNER, Sureness.WEAK)
    # The count mode's facts as built (``_BUILT`` on ``main``) ended with the swap (§8:1).
    assert first.work_facts == WorkFacts(
        for_whom=_FOR_THE_OWNER, authority=_OWNERS_NOW, level=Sureness.WEAK
    )


# --- §2:5, §7's table: ADR-0382 §4:4's refusal ----------------------------------------------


async def test_a_text_the_place_list_allows_is_checked_for_its_tapper() -> None:
    """ADR-0382 §4:4's "a text the list allows is not done" no longer holds for a tap's work
    whose facts carry its tapper's authority, as from the switch: its text into the line's
    chat, where the request was not asked, is checked for the tapper as any work's text and
    sent. A work Unknown alone requests, whose voice reads no row on the text's kind, is
    refused saying where the request was asked could not be read; on ``main`` a work
    carrying none was checked for no one. Unknown's row is taken off the kind here, so the
    case still reads no row."""
    tables = await _tables()
    await tables.set_default_rows(
        CallKind(capability="send_text", name="to_household"),
        Sureness.NORMAL,
        unknown_may=False,
        by=OWNER_PERSON_ID,
    )
    hub = _Hub(tables=tables)
    round_ = _approvals_texts(_LINE, asked=AskedFrom(read=False), listed=(_LINE,))

    built = await hub.authorize(replace(round_, **unknowns()))
    (refused,) = built.call_messages
    assert refused.authority is not None
    assert [(one.speaker, one.outcome) for one in refused.authority.voices] == [
        (UNKNOWN, VoiceOutcome.SHORT_BY_SPEAKER)
    ]
    assert (refused.allowed, refused.reason) == (False, authorizer._ASKED_UNREAD)

    tappers = owners(Sureness.NORMAL)
    switched = await hub.authorize(replace(round_, **tappers))
    (sent,) = switched.call_messages
    assert (sent.allowed, sent.reason) == (True, None)


def test_only_a_check_of_unknowns_voice_alone_says_where_the_request_was_asked_is_unread() -> None:
    """ADR-0382 §4:4's reason is a work no person requested: a check of Unknown's voice
    alone; one of a person's voice, a tapper's, keeps its own reason (ADR-0402 §2:5). The
    built check's run for no one, which said it on ``main``, left with the swap."""
    kind = CallKind(capability="send_text", name="to_household")

    def refused(speaker: Speaker) -> AuthorityCheck:
        sureness = None if isinstance(speaker, Unknown) else Sureness.NORMAL
        voice = VoiceCheck(
            speaker=speaker, sureness=sureness, outcome=VoiceOutcome.SHORT_BY_SPEAKER
        )
        return AuthorityCheck(
            kind=kind,
            verdict=CheckVerdict.REFUSES,
            voices=(voice,),
            refusal=RefusalGround.NO_ONE_TO_ASK,
        )

    assert authorizer._unknown_alone(refused(UNKNOWN))
    assert not authorizer._unknown_alone(refused(OWNER_PERSON_ID))
    assert not authorizer._unknown_alone(None)
