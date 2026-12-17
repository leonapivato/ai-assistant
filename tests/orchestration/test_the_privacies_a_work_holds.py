"""The privacies a work holds and ADR-0420 §10:4's start test, as PI-b1 builds them.

ADR-0449 §2:2: values PI-b1 built read by nothing, each as ``Viewers`` the engine holds on
the work's state, and one pure test in ``orchestration/``, of which PI-b2's person block is the
first reader (ADR-0449 §2:3, ADR-0454 §2:2):

- **present privacy** (ADR-0442 §4:1), ``privacy_of`` the activation's score and of nothing
  beside it, which follows the score;
- **starting privacy** (ADR-0420 §6:2, ADR-0449 §3:1), fixed at admission for each kind of
  work production admits, an approve's work's from its request's score;
- **the cut's privacy** (ADR-0420 §7:2), the starting privacy met with each join's, which no
  link and no shown block narrows;
- **the start** (ADR-0414 §15:7, the coordinator's ruling on PR #4143), the trigger's score
  with its requesters' live stamps as the check reads them, and never the activation's score;
- **the start test** (ADR-0420 §10:4, §9:5; ADR-0414 §15:8), its truth table, the reviewer's
  three shapes, and a grid against the clause read through the check's voices;

and the bound: nothing in ``src`` reads any of them but the person block's start test, which
reads the start and the starting privacy and the test of a whole score (ADR-0454 §2:2). Every
case builds its work as the engine's admission builds it (``admit_channel``), save the two that
drive the engine whole for an approve's work. The cut's mode is no argument of anything here:
``admit_channel`` is handed ``check_decides`` (the work's one reading of the mode), and the
cases that take it run in both readings to show no value reads it. Where a value is about a
default chat's starting viewers, the fixture gives the common providers' group a member and
links a carrier to the line's connection, so the owner alone is told from the owner with the
providers. An event, a task and an approve's work are scored by the build at a people set
naming no entity (ADR-0449 §8), so their cases with a provider show it is not named.
"""

from __future__ import annotations

import ast
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest
from phases_support import open_conversation, said
from test_phases_approval_outcome import (
    _approvals_episode,
    _asks,
    _checked_harness,
    _Rounds,
    _Telling,
)
from test_phases_approvals import _frozen, _Planner, _until_requests
from test_phases_check import _linked
from test_phases_tap_carries_authority import _tapped
from test_places_stamps_and_connection_links import _written_score
from test_said import _version

import ai_assistant
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    HUB_ENTITY_ID,
    HUB_STAMP,
    OWNER_PERSON_ID,
    UNKNOWN,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    CallKind,
    ChannelIdentity,
    ChannelInput,
    DueNow,
    JoinedInput,
    LinkAct,
    LinkActHow,
    NewConversation,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordedInputMessage,
    RecordedMessageScore,
    Say,
    ScheduledOccurrence,
    ScheduledTask,
    Score,
    Speaker,
    Stamp,
    Sureness,
    TextChannelPayload,
    Viewers,
    VoiceOutcome,
    WholeTextReply,
    converted_score,
    converted_viewers,
    holders_of,
    lowest_sureness,
    privacy_of,
    said_score,
    scores_together,
    viewers_cover,
    viewers_meet,
)
from ai_assistant.orchestration import engine as engine_module
from ai_assistant.orchestration.activation_state import ActivationState, admit_channel
from ai_assistant.orchestration.approvals import THE_APPROVALS, tap_of, tap_said
from ai_assistant.orchestration.authority_check import check_authority, voice_skipped
from ai_assistant.orchestration.channel_kinds import SenderReads
from ai_assistant.orchestration.cut import (
    Block,
    BlockKind,
    TakenCut,
    handed_digest,
    handed_round,
    handed_understanding,
)
from ai_assistant.orchestration.place_acts import (
    connection_account,
    start_level_now,
    starting_viewers_now,
    viewers_resolved,
)
from ai_assistant.orchestration.said import Said
from ai_assistant.orchestration.start_check import changes_nothing_at_start
from ai_assistant.orchestration.task_scheduler import SCHEDULE
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing import FakeIdentityStore, FakePlaceSettingsStore
from ai_assistant.testing.parties import OWNER_SENDER, tap_read_as
from ai_assistant.testing.scores import OWNERS_SAY

if TYPE_CHECKING:
    from collections.abc import Callable

_AT: Final = datetime(2026, 12, 11, 9, tzinfo=UTC)
_ID: Final = "6c1d2e3f-4a5b-4c6d-8e7f-9a0b1c2d3e4f"
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="poc-line")
_LINE_PLACE: Final = "telegram:poc-line"
_EVENT: Final = ChannelIdentity(channel_type="informational_event", instance_id="feed")
_EVENT_PLACE: Final = "informational_event:feed"
_CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")

_ANYONE: Final = Viewers.anyone()
_NO_ONE: Final = Viewers.no_one()
_OWNER: Final = Viewers.named((OWNER_PERSON_ID,))
_OTHER: Final = "person:someone-else"
_PROVIDER: Final = "entity:a-provider"
_TRUSTED: Final = "entity:trusted-provider"

#: Each reading of the check's mode a work holds (``check_decides``): production passes the
#: deciding one (``app/composition.py``); no value here reads either.
_MODES: Final = pytest.mark.parametrize("decides", [False, True], ids=["counting", "deciding"])


def _stamp(
    speaker: Speaker, viewers: Viewers, sureness: Sureness | None = Sureness.NORMAL
) -> Stamp:
    if speaker is UNKNOWN:
        return Stamp(speaker=UNKNOWN, viewers=viewers)
    return Stamp(speaker=speaker, viewers=viewers, sureness=sureness)


# --- the fixture a default chat with providers needs (ADR-0449 §8:3) --------------------------


async def _providers_and_carrier() -> tuple[FakeIdentityStore, str, str]:
    """An identity store whose common providers' group has a member and whose line's
    connection is linked to a carrier: the provider and the carrier, by identifier."""
    identities = FakeIdentityStore()
    provider = (await identities.create_entity(by=OWNER_PERSON_ID)).record_id
    carrier = (await identities.create_entity(by=OWNER_PERSON_ID)).record_id
    assert provider is not None
    assert carrier is not None
    await identities.set_group_members(COMMON_PROVIDERS_GROUP_ID, (provider,), by=OWNER_PERSON_ID)
    await identities.link(
        carrier,
        connection_account(_LINE_PLACE),
        act=LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID),
    )
    return identities, provider, carrier


async def _line_viewers(identities: FakeIdentityStore) -> Viewers:
    """The line chat's starting viewers as its intake fixes an update's label, each group
    named by its members (``Engine._line_labels_fixed``)."""
    held = await starting_viewers_now(FakePlaceSettingsStore(), identities, _LINE_PLACE)
    return await viewers_resolved(identities, held)


def _line_message(text: str = "book it", position: int = 1) -> RecordedInputMessage:
    """The owner's message on the line; admission stamps it at its arrival viewers."""
    return RecordedInputMessage(
        text=text,
        sent_at=_AT,
        position=position,
        sender=OWNER_SENDER,
        score=said_score(OWNERS_SAY, Sureness.NORMAL),
    )


def _line_work(*viewers: Viewers, decides: bool = True) -> ActivationState:
    """A line input of one message per ``viewers``, as ``Engine._line_read_in``'s admission."""
    return admit_channel(
        ChannelInput(target=_LINE, payload=TextChannelPayload(text="book it")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        messages=tuple(_line_message(position=index) for index in range(1, len(viewers) + 1)),
        message_viewers=viewers,
        check_decides=decides,
    )


def _hub_chat(*scores: Score, decides: bool = True) -> ActivationState:
    """A hub chat input of one message per score, each as the transcript write stamped it,
    as the chat's reader's input is admitted (``Engine._read_in``'s admission)."""
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="book it")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        labels=(PeopleSet.owner(),),
        message_scores=tuple(
            RecordedMessageScore(position=index, score=one)
            for index, one in enumerate(scores, start=1)
        ),
        check_decides=decides,
    )


def _joined(viewers: Viewers, speaker: Speaker = OWNER_PERSON_ID) -> JoinedInput:
    """An input joining from the hub chat, its one message stamped at ``viewers``."""
    stamp = _stamp(speaker, viewers)
    message = RecordedInputMessage(text="and this", sent_at=_AT, score=Score.of(stamp))
    return JoinedInput(joined_at=_AT, channel=_CHAT, messages=(message,), score=message.score)


def _block(score: Score) -> Block:
    """A stored record a run is shown, contributing ``score`` (ADR-0438 §2:3)."""
    return Block(kind=BlockKind.MEMORY, people=PeopleSet.owner(), score=score)


def _converted_block() -> Block:
    """A block ADR-0438 §2:3 converts from its people, entities left out (``score_of_block``)."""
    return Block(
        kind=BlockKind.MEMORY,
        people=PeopleSet.owner(),
        said=Said(say=Say.owner(), level=Sureness.NORMAL),
    )


def _understood(state: ActivationState) -> None:
    state.understood(_version(state.next_understanding_version()), limit=4)


# --- the starting privacy, for each kind of work production admits (ADR-0420 §6:2) -------------


@_MODES
async def test_a_line_work_starts_at_its_chats_starting_viewers_with_providers_and_carrier(
    *, decides: bool
) -> None:
    """§6:2's first limb: the stamps of the input that started it, each fixed when it arrived
    from its place's starting viewers, here the owner, the provider and the line's carrier."""
    identities, provider, carrier = await _providers_and_carrier()
    viewers = await _line_viewers(identities)
    assert viewers == Viewers.named((OWNER_PERSON_ID, provider, carrier)), "the premise"

    state = _line_work(viewers, decides=decides)

    assert state.starting_privacy == viewers
    assert state.starting_privacy != _OWNER, "the owner alone is told from the providers"


async def test_a_hub_chat_work_starts_at_its_written_messages_privacy_with_a_provider() -> None:
    """§6:2's first limb, the hub chat: its message's score as the transcript write stamped it
    from a default chat's starting viewers, the common provider named (ADR-0424 §6:1)."""
    identities, provider, _ = await _providers_and_carrier()
    written = await _written_score(identities)

    state = _hub_chat(written)

    assert state.starting_privacy == privacy_of(written)
    assert state.starting_privacy == Viewers.named((OWNER_PERSON_ID, provider))


def test_a_batch_of_messages_starts_at_the_meet_of_every_messages_privacy() -> None:
    """ "The inputs that started it": a work started by several messages taken in at once has
    one trigger holding their scores taken together, every stamp kept (``_arrived_score``),
    so its starting privacy is the meet of each message's as it arrived."""
    wide = Score.of(_stamp(OWNER_PERSON_ID, Viewers.named((OWNER_PERSON_ID, _PROVIDER))))
    narrow = Score.of(_stamp(OWNER_PERSON_ID, _OWNER))

    assert _hub_chat(wide).starting_privacy == Viewers.named((OWNER_PERSON_ID, _PROVIDER))
    assert _hub_chat(wide, narrow).starting_privacy == _OWNER


def test_an_unidentified_senders_work_starts_at_the_viewers_its_unknown_stamp_arrived_at() -> None:
    """§6:2's first limb, a sender no link identifies: Unknown's stamp, fixed at its place's
    starting viewers when the message arrived (ADR-0417 §4:1)."""
    viewers = Viewers.named((OWNER_PERSON_ID, _PROVIDER))

    state = _hub_chat(Score.of(_stamp(UNKNOWN, viewers)))

    assert state.starting_privacy == viewers


async def test_an_informational_events_work_starts_at_its_places_start_level_when_it_arrived() -> (
    None
):
    """§6:2's first limb, an input no person sent: a stranger's at none at its place's start
    level when it arrived (``Engine._receive``'s admission, ``Engine._arrived_labels``). With
    the common providers' group holding a member and the place's audience naming it, the
    start level is the persons of its starting viewers (``place_acts.start_level_now``): the
    build converts an event at a people set, entities left out (ADR-0449 §8's last row), so no
    event's starting privacy names a provider; it is the owner alone here."""
    identities, provider, _ = await _providers_and_carrier()
    places = FakePlaceSettingsStore()
    audience = Viewers.named((OWNER_PERSON_ID, COMMON_PROVIDERS_GROUP_ID))
    await places.set_audience(_EVENT_PLACE, audience, starting_viewers=audience)
    viewers = await viewers_resolved(
        identities, await starting_viewers_now(places, identities, _EVENT_PLACE)
    )
    assert provider in viewers.names, "the premise: the place's starting viewers name it"
    label = await start_level_now(places, _EVENT_PLACE)

    state = admit_channel(
        ChannelInput(target=_EVENT, payload=TextChannelPayload(text="the feed says")),
        None,
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        labels=(label,),
        said=(Say.a_stranger(), Sureness.NONE),
    )

    assert state.starting_privacy == converted_viewers(label) == _OWNER
    assert state.starting_privacy == privacy_of(state.trigger.score)


def _task(score: Score) -> ScheduledTask:
    return ScheduledTask(
        id="t-1",
        requesters=(OWNER_PERSON_ID,),
        setting_connection=None,
        when=DueNow(),
        instruction="check the forecast",
        parent="act-0",
        set_in=_CHAT,
        set_at=_AT,
        chain_length=1,
        occurrences=(ScheduledOccurrence(number=1, due_at=_AT),),
        score=score,
    )


@_MODES
def test_a_tasks_firing_starts_at_its_instructions_score(*, decides: bool) -> None:
    """§6:2's second limb: a task's firing, its instruction's score's privacy, as
    ``Engine._admit_task`` admits it (its trigger's score is the task's, ADR-0417 §6's row).

    The instruction's score is one the build writes: a §3 write scored at the spawning
    work's mark, a people set naming no entity (ADR-0438 §3:2), so in the build no task's
    starting privacy names a provider, whatever chat set it. The activation's score the
    write takes beside it is the spawning work's (ADR-0438 §3:1), here the owner and the hub."""
    built = converted_score(
        OWNERS_SAY,
        Sureness.NORMAL,
        Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED),
    )
    instruction = Score.of(*built.stamps, HUB_STAMP)
    task = _task(instruction)

    state = admit_channel(
        ChannelInput(target=SCHEDULE, payload=TextChannelPayload(text=task.instruction)),
        None,
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        task=task,
        check_decides=decides,
    )

    assert state.trigger.score == instruction
    assert state.starting_privacy == privacy_of(instruction) == _OWNER


def _tap(level: Sureness | None) -> ApprovalTap:
    return tap_read_as(
        ApprovalGiver.USER_TAP_ON_HUB_PANEL, _AT, person=OWNER_PERSON_ID, level=level
    )


def _request(score: Score, state: ApprovalRequestState, tap: ApprovalTap | None) -> ApprovalRequest:
    from test_approval_calls import _request as request  # noqa: PLC0415 — one builder, read once

    return request(score=score, state=state, answer=tap)


def _approve_work(request: ApprovalRequest) -> ActivationState:
    """An approve's work, admitted with exactly what ``Engine._admit_approval`` hands
    ``admit_channel``: its request's mark as its label, its said, its tap, and its request's
    score's privacy as its starting privacy."""
    tap = tap_of(request)
    return admit_channel(
        ChannelInput(target=THE_APPROVALS, payload=TextChannelPayload(text="approved")),
        None,
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        labels=(request.mark,),
        said=(request.say, request.level) if tap is None else tap_said(request, tap),
        tap=tap,
        check_decides=True,
        starting_privacy=privacy_of(request.score),
    )


_OWNERS_REQUEST: Final = converted_score(
    OWNERS_SAY, Sureness.NORMAL, Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED)
)


@pytest.mark.parametrize(
    ("state", "level"),
    [
        (ApprovalRequestState.APPROVED, Sureness.NORMAL),
        (ApprovalRequestState.DENIED, Sureness.WEAK),
        (ApprovalRequestState.APPROVED, None),
    ],
    ids=["approved", "denied-weak", "tap-at-none"],
)
def test_an_approves_work_starts_at_its_requests_privacy(
    state: ApprovalRequestState, level: Sureness | None
) -> None:
    """§6:2's third limb, ADR-0449 §3:1: its request's score's privacy; where the request's
    mark names a person the built trigger's privacy is the same (ADR-0449 §3's note). A tap's
    outcome alone starts a work: an expiry starts none (ADR-0403 §2:1)."""
    request = _request(_OWNERS_REQUEST, state, _tap(level))

    work = _approve_work(request)

    assert work.starting_privacy == privacy_of(request.score) == _OWNER
    assert privacy_of(work.trigger.score) == work.starting_privacy


@pytest.mark.parametrize("state", [ApprovalRequestState.APPROVED, ApprovalRequestState.DENIED])
def test_an_approves_work_whose_requests_mark_is_no_one_starts_at_no_one(
    state: ApprovalRequestState,
) -> None:
    """ADR-0449 §3's note, its row U9: the one case where the two differ. A request reaches a
    mark of no one only on a fault (ADR-0448 §3:1): its privacy is no one, while the trigger
    the build converts at that mark names the request's speaker (ADR-0417 §4:3). The work
    starts at the request's, and not at the trigger's."""
    # The owner's words beside a stamp only the hub may see: its privacy is no one, and its
    # say the owner's alone, so the trigger converts to the owner's stamp naming the owner.
    faulted = Score.of(
        _stamp(OWNER_PERSON_ID, _OWNER), _stamp(HUB_ENTITY_ID, Viewers.named((HUB_ENTITY_ID,)))
    )
    request = _request(faulted, state, _tap(Sureness.NORMAL))
    assert request.mark == PeopleSet.no_one(), "the premise: a fault's mark"

    work = _approve_work(request)

    assert work.starting_privacy == _NO_ONE
    assert privacy_of(work.trigger.score) == _OWNER, "the trigger's privacy differs"


_Handed = list[tuple[ChannelInput, dict[str, Any], ActivationState]]


async def _approval_driven(
    monkeypatch: pytest.MonkeyPatch, *, providers: bool = False, faulted: Score | None = None
) -> tuple[ApprovalRequest, _Handed, str | None]:
    """The owner asks in the hub chat and taps yes, through the engine whole, every
    admission spied: the request as stored, what each admission was handed and made, and
    the provider the common providers' group holds, where ``providers`` gives it one.

    ``faulted`` stands in for ADR-0448 §3:1's fault, which no driven path reaches: the
    outcome the engine pushes is its request with that score, as a store fault would hand
    it back, and the engine admits the approve's work from it as from any request."""
    handed: _Handed = []
    real: Callable[..., ActivationState] = admit_channel

    def spy(input: ChannelInput, *args: Any, **kwargs: Any) -> ActivationState:  # noqa: A002
        state = real(input, *args, **kwargs)
        handed.append((input, kwargs, state))
        return state

    monkeypatch.setattr(engine_module, "admit_channel", spy)
    if faulted is not None:
        push = engine_module.Engine._push_outcome

        async def pushed_faulted(
            engine: engine_module.Engine, request: ApprovalRequest, activation_id: str | None
        ) -> None:
            await push(engine, request.model_copy(update={"score": faulted}), activation_id)

        monkeypatch.setattr(engine_module.Engine, "_push_outcome", pushed_faulted)
    identities = _linked()
    provider = None
    if providers:
        provider = (await identities.create_entity(by=OWNER_PERSON_ID)).record_id
        assert provider is not None
        await identities.set_group_members(
            COMMON_PROVIDERS_GROUP_ID, (provider,), by=OWNER_PERSON_ID
        )
    harness = _checked_harness(
        _Planner(_asks, _Telling()),
        _Rounds(),
        identities=identities,
        place_settings=FakePlaceSettingsStore(),
    )
    await harness.engine.start()
    try:
        conversation = await open_conversation(harness)
        await harness.engine.write_message(conversation, message=said("m-1", "book the table"))
        (request,) = await _until_requests(harness, 1)
        await _frozen(harness, str(request.activation_id))
        await _tapped(harness, request, ApprovalRequestState.APPROVED, Sureness.NORMAL)
        await _approvals_episode(harness)
    finally:
        await harness.engine.aclose()
    return request, handed, provider


def _split(handed: _Handed) -> tuple[dict[str, Any], ActivationState, list[ActivationState]]:
    """The approve's work's keywords and state, and every other work's state."""
    ((kwargs, state),) = [(kw, st) for one, kw, st in handed if one.target == THE_APPROVALS]
    others = [st for one, kw, st in handed if one.target != THE_APPROVALS]
    assert all("starting_privacy" not in kw for one, kw, _ in handed if one.target != THE_APPROVALS)
    return kwargs, state, others


async def test_the_engine_admits_an_approves_work_at_its_requests_privacy_with_a_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0449 §3:1 through the engine, in a default chat whose common providers' group has a
    member: the asking work starts at the owner and the provider; the request it writes is
    scored at its mark, a people set naming no entity (ADR-0438 §3:2), so the build cannot
    write a request naming the provider, and the approve's work starts at the request's
    privacy, the owner alone. No other work is handed a starting privacy."""
    request, handed, provider = await _approval_driven(monkeypatch, providers=True)
    kwargs, state, others = _split(handed)
    assert provider is not None

    (asking,) = [one for one in others if one.activation_id == str(request.activation_id)]
    assert asking.starting_privacy == Viewers.named((OWNER_PERSON_ID, provider))
    assert provider not in privacy_of(request.score).names, "the build names no entity here"
    assert kwargs["starting_privacy"] == privacy_of(request.score) == _OWNER
    assert state.starting_privacy == privacy_of(request.score)


async def test_the_engine_admits_an_approves_work_at_its_requests_privacy_not_its_triggers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0449 §3's note, row U9, driven: the one fixture that tells the request's privacy
    from the trigger's. A request whose privacy is no one, its say the owner's alone; the
    engine converts its trigger at that mark, naming the owner (ADR-0417 §4:3), and admits
    the approve's work at the request's privacy, no one."""
    faulted = Score.of(
        _stamp(OWNER_PERSON_ID, _OWNER), _stamp(HUB_ENTITY_ID, Viewers.named((HUB_ENTITY_ID,)))
    )
    _, handed, _ = await _approval_driven(monkeypatch, faulted=faulted)
    kwargs, state, _ = _split(handed)

    assert kwargs["starting_privacy"] == _NO_ONE
    assert state.starting_privacy == _NO_ONE
    assert privacy_of(state.trigger.score) == _OWNER, "the trigger's privacy differs"


# --- what moves it, and what does not ----------------------------------------------------------


@_MODES
async def test_the_starting_privacy_does_not_move_as_the_score_narrows_widens_and_re_runs(
    *, decides: bool
) -> None:
    """Fixed at admission: a narrower block shown, a wider one, a join, the cut and a re-run
    move nothing in it, while the present privacy follows the score."""
    identities, provider, carrier = await _providers_and_carrier()
    start = Viewers.named((OWNER_PERSON_ID, provider, carrier))
    state = _line_work(await _line_viewers(identities), decides=decides)

    handed_understanding(state, 1, (_block(Score.of(_stamp(OWNER_PERSON_ID, _OWNER))),))
    _understood(state)
    assert state.present_privacy == _OWNER
    assert state.starting_privacy == start

    handed_round(state, "r-1", (_block(Score.of(_stamp(OWNER_PERSON_ID, _ANYONE))),))
    state.take_inputs([_joined(_ANYONE)], merged=["act-0"])
    state.take_cut(TakenCut(people=PeopleSet.anyone(), links=0, unread=0, first_pass=()))
    assert state.starting_privacy == start

    state.rerun_begins()

    assert state.starting_privacy == start
    assert state.present_privacy == start, "the re-run counts the score afresh"


# --- the cut's privacy: the starting privacy met with each join's (ADR-0420 §7:2) --------------


async def test_the_cuts_privacy_is_the_start_met_with_each_join_with_providers_and_carrier() -> (
    None
):
    """Zero joins: the start. A join narrower than the start narrows it; a wider one does not
    widen it; several meet in turn. A shown block and the cut taken move nothing."""
    identities, provider, carrier = await _providers_and_carrier()
    start = Viewers.named((OWNER_PERSON_ID, provider, carrier))
    state = _line_work(await _line_viewers(identities))
    assert state.cut_privacy == start

    handed_understanding(state, 1, (_converted_block(),))
    assert state.present_privacy == _OWNER
    assert state.cut_privacy == start, "no shown block narrows it"

    state.take_inputs([_joined(_ANYONE)], merged=["act-0"])
    assert state.cut_privacy == start, "a wider join widens nothing"

    state.take_inputs([_joined(Viewers.named((OWNER_PERSON_ID, provider)))], merged=["act-1"])
    narrower = Viewers.named((OWNER_PERSON_ID, provider))
    assert state.cut_privacy == narrower

    _understood(state)
    state.take_cut(TakenCut(people=PeopleSet.owner(), links=1, unread=0, first_pass=()))
    assert state.cut_privacy == narrower, "the cut taken is the same value"

    state.take_inputs([_joined(_OWNER), _joined(_ANYONE)], merged=["act-2"])
    assert state.cut_privacy == _OWNER
    assert state.starting_privacy == start


def test_the_cuts_privacy_over_one_join_is_the_meet_and_is_the_same_across_a_re_run() -> None:
    """One join; then the re-run: a join is no run, and a re-run discounts none, so the second
    pass holds the cut's privacy the first did; no link narrows it."""
    state = _hub_chat(Score.of(_stamp(OWNER_PERSON_ID, Viewers.named((OWNER_PERSON_ID, _OTHER)))))
    state.take_inputs([_joined(Viewers.named((OWNER_PERSON_ID, _PROVIDER)))], merged=["act-0"])
    expected = viewers_meet(
        Viewers.named((OWNER_PERSON_ID, _OTHER)), Viewers.named((OWNER_PERSON_ID, _PROVIDER))
    )
    assert state.cut_privacy == expected == _OWNER
    _understood(state)
    state.take_cut(TakenCut(people=PeopleSet.no_one(), links=3, unread=0, first_pass=()))
    first = state.cut_privacy

    state.rerun_begins()

    assert state.cut_privacy == first == expected


def test_a_join_from_another_person_narrows_the_cuts_privacy_to_no_one() -> None:
    """A join's privacy is its input's own, an input taken from another work keeping it."""
    state = _hub_chat(Score.of(_stamp(OWNER_PERSON_ID, _OWNER)))

    state.take_inputs([_joined(Viewers.named((_OTHER,)), speaker=_OTHER)], merged=["act-0"])

    assert state.cut_privacy == _NO_ONE
    assert state.starting_privacy == _OWNER


# --- the present privacy: the activation's score's, and nothing beside it (ADR-0442 §4:1) ------


async def test_a_converted_block_narrows_the_present_privacy_to_the_owner_alone() -> None:
    """ADR-0449 §8, accepted for the build: a default-chat work with providers shown a block
    ADR-0438 §2:3 converts, entities left out, holds a present privacy of the owner alone.
    The value reports the score as it is."""
    identities, provider, carrier = await _providers_and_carrier()
    state = _line_work(await _line_viewers(identities))
    assert state.present_privacy == Viewers.named((OWNER_PERSON_ID, provider, carrier))

    handed_understanding(state, 1, (_converted_block(),))

    assert state.present_privacy == privacy_of(state.activation_score) == _OWNER


def test_the_present_privacy_is_the_activation_scores_and_follows_it() -> None:
    """Each step: ``privacy_of`` the activation's score. A digest's run before its findings
    are shown is not in that score, nor a re-run's first pass (ADR-0438 §2:5, §2:6), nor the
    live stamps the authority check is handed."""
    state = _hub_chat(Score.of(_stamp(OWNER_PERSON_ID, _ANYONE)))
    assert state.present_privacy == _ANYONE

    handed_digest(state, "recall", (_block(Score.of(_stamp(OWNER_PERSON_ID, _OWNER))),))
    assert state.present_privacy == _ANYONE, "a digest's run contributes nothing"

    handed_understanding(
        state,
        1,
        (_block(Score.of(_stamp(OWNER_PERSON_ID, Viewers.named((OWNER_PERSON_ID, _OTHER))))),),
    )
    assert state.present_privacy == Viewers.named((OWNER_PERSON_ID, _OTHER))
    _understood(state)
    handed_round(state, "r-1", (_block(Score.of(_stamp(OWNER_PERSON_ID, _OWNER))),))
    assert state.present_privacy == _OWNER
    assert state.present_privacy == privacy_of(state.activation_score)
    assert privacy_of(state.checked_score()) == state.present_privacy

    state.rerun_begins()

    assert state.present_privacy == _ANYONE == privacy_of(state.activation_score)


# --- ADR-0420 §10:4's start test: its truth table ---------------------------------------------

#: A start holding the owner at normal and Unknown, at the owner's privacy.
_HOLDS_UNKNOWN: Final = Score.of(_stamp(OWNER_PERSON_ID, _OWNER), _stamp(UNKNOWN, _OWNER))
#: A start holding the owner at weak alone.
_OWNER_WEAK: Final = Score.of(_stamp(OWNER_PERSON_ID, _OWNER, Sureness.WEAK))
#: A start holding the owner at normal alone.
_OWNER_NORMAL: Final = Score.of(_stamp(OWNER_PERSON_ID, _OWNER))
#: A start holding the owner and another person, each at normal.
_BOTH_NORMAL: Final = Score.of(
    _stamp(OWNER_PERSON_ID, _ANYONE), _stamp(_OTHER, Viewers.named((_OTHER,)))
)
_REQUESTERS: Final = (OWNER_PERSON_ID,)
_TRUST: Final = {OWNER_PERSON_ID: frozenset({_TRUSTED})}
_TWO: Final = (OWNER_PERSON_ID, _OTHER)
#: Two requesters, the entity trusted by the owner alone.
_TRUSTED_BY_ONE: Final = {OWNER_PERSON_ID: frozenset({_TRUSTED}), _OTHER: frozenset[str]()}
#: Two requesters, the entity trusted by both.
_TRUSTED_BY_BOTH: Final = {OWNER_PERSON_ID: frozenset({_TRUSTED}), _OTHER: frozenset({_TRUSTED})}

_ONE: Final = (_REQUESTERS, _TRUST)

_TABLE: Final = [
    # The viewers limb: cover the starting privacy, or not.
    (
        "covers, held at its own",
        _stamp(OWNER_PERSON_ID, _ANYONE),
        _OWNER_NORMAL,
        _OWNER,
        _ONE,
        True,
    ),
    ("covers exactly", _stamp(OWNER_PERSON_ID, _OWNER), _OWNER_NORMAL, _OWNER, _ONE, True),
    ("does not cover", _stamp(OWNER_PERSON_ID, _OWNER), _OWNER_NORMAL, _ANYONE, _ONE, False),
    (
        "does not cover a provider in the start",
        _stamp(OWNER_PERSON_ID, _OWNER),
        _OWNER_NORMAL,
        Viewers.named((OWNER_PERSON_ID, _PROVIDER)),
        _ONE,
        False,
    ),
    # The voice limb: skipped.
    ("the hub's, skipped", HUB_STAMP, _OWNER_NORMAL, _OWNER, _ONE, True),
    (
        "a trusted entity at normal, skipped",
        _stamp(_TRUSTED, _ANYONE),
        _OWNER_NORMAL,
        _OWNER,
        _ONE,
        True,
    ),
    (
        "a trusted entity at weak, not skipped",
        _stamp(_TRUSTED, _ANYONE, Sureness.WEAK),
        _OWNER_NORMAL,
        _OWNER,
        _ONE,
        False,
    ),
    (
        "an untrusted entity, not skipped",
        _stamp(_PROVIDER, _ANYONE),
        _OWNER_NORMAL,
        _OWNER,
        _ONE,
        False,
    ),
    (
        "skipped, but narrowing",
        _stamp(_TRUSTED, Viewers.named((_TRUSTED,))),
        _OWNER_NORMAL,
        _OWNER,
        _ONE,
        False,
    ),
    # Two requesters: skipped only where every requester trusts it (ADR-0418 §6:3, §6:4).
    (
        "two requesters, trusted by one",
        _stamp(_TRUSTED, _ANYONE),
        _BOTH_NORMAL,
        _NO_ONE,
        (_TWO, _TRUSTED_BY_ONE),
        False,
    ),
    (
        "two requesters, trusted by both",
        _stamp(_TRUSTED, _ANYONE),
        _BOTH_NORMAL,
        _NO_ONE,
        (_TWO, _TRUSTED_BY_BOTH),
        True,
    ),
    (
        "two requesters, the other held at normal",
        _stamp(_OTHER, _ANYONE),
        _BOTH_NORMAL,
        _NO_ONE,
        (_TWO, _TRUSTED_BY_ONE),
        True,
    ),
    (
        "two requesters, the other at weak against its normal",
        _stamp(_OTHER, _ANYONE, Sureness.WEAK),
        _BOTH_NORMAL,
        _NO_ONE,
        (_TWO, _TRUSTED_BY_ONE),
        False,
    ),
    # The voice limb: the speaker held in the start, at a lower, equal or higher sureness.
    (
        "held lower than the stamp",
        _stamp(OWNER_PERSON_ID, _ANYONE),
        _OWNER_WEAK,
        _OWNER,
        _ONE,
        True,
    ),
    (
        "held equal to the stamp",
        _stamp(OWNER_PERSON_ID, _ANYONE),
        _OWNER_NORMAL,
        _OWNER,
        _ONE,
        True,
    ),
    (
        "held higher than the stamp",
        _stamp(OWNER_PERSON_ID, _ANYONE, Sureness.WEAK),
        _OWNER_NORMAL,
        _OWNER,
        _ONE,
        False,
    ),
    ("not held", _stamp(_OTHER, _ANYONE), _OWNER_NORMAL, _OWNER, _ONE, False),
    # ADR-0420 §9:5's own example: Unknown, against a start that does and does not hold it.
    ("Unknown, held in the start", _stamp(UNKNOWN, _ANYONE), _HOLDS_UNKNOWN, _OWNER, _ONE, True),
    (
        "Unknown, not held in the start",
        _stamp(UNKNOWN, _ANYONE),
        _OWNER_NORMAL,
        _OWNER,
        _ONE,
        False,
    ),
    (
        "Unknown, held but narrowing",
        _stamp(UNKNOWN, _NO_ONE),
        _HOLDS_UNKNOWN,
        _OWNER,
        _ONE,
        False,
    ),
]


@pytest.mark.parametrize(
    ("stamp", "start", "privacy", "who", "expected"),
    [pytest.param(*row[1:], id=row[0]) for row in _TABLE],
)
def test_the_start_test_answers_its_truth_table(
    stamp: Stamp,
    start: Score,
    privacy: Viewers,
    who: tuple[tuple[Speaker, ...], dict[str, frozenset[str]]],
    *,
    expected: bool,
) -> None:
    """ADR-0420 §10:4: its viewers cover the starting privacy, and its voice is skipped or its
    speaker is held in the start at a lowest sureness no higher than the stamp's own."""
    requesters, trusted = who

    found = changes_nothing_at_start(
        stamp, start=start, starting_privacy=privacy, requesters=requesters, trusted=trusted
    )

    assert found is expected


async def test_the_start_test_on_a_line_work_with_providers_and_carrier() -> None:
    """A work's own start and starting privacy, with the common providers and a carrier: a
    stamp at the owner alone narrows it, one naming all three or anyone does not."""
    identities, provider, carrier = await _providers_and_carrier()
    state = _line_work(await _line_viewers(identities))
    assert state.requesters is not None

    def shown(viewers: Viewers) -> bool:
        return changes_nothing_at_start(
            _stamp(OWNER_PERSON_ID, viewers),
            start=state.start_score,
            starting_privacy=state.starting_privacy,
            requesters=state.requesters or (),
            trusted={OWNER_PERSON_ID: frozenset()},
        )

    assert not shown(_OWNER)
    assert shown(Viewers.named((OWNER_PERSON_ID, provider, carrier)))
    assert shown(_ANYONE)


def test_the_start_test_refuses_trust_marks_that_are_not_the_requesters() -> None:
    """The trust marks are an argument, checked as the authority check checks them."""
    with pytest.raises(ValueError, match="trusted entities"):
        changes_nothing_at_start(
            HUB_STAMP,
            start=_OWNER_NORMAL,
            starting_privacy=_OWNER,
            requesters=_REQUESTERS,
            trusted={},
        )


# --- the start, as ruled: the trigger's score with its requesters' live stamps ----------------


def _shown_at_its_start(state: ActivationState, stamp: Stamp, *, start: Score) -> bool:
    return changes_nothing_at_start(
        stamp,
        start=start,
        starting_privacy=state.starting_privacy,
        requesters=state.requesters or (),
        trusted=dict.fromkeys(
            (one for one in state.requesters or () if one is not UNKNOWN), frozenset[str]()
        ),
    )


def _taken_in(message: Score, read_as: Sureness) -> ActivationState:
    """A hub chat message stamped ``message`` when the transcript write fixed it, its sender
    read again at take-in as the owner at ``read_as``, as ``Engine._read_in`` admits it and
    ``Engine._phases_turn`` holds the read (ADR-0439 §5:4)."""
    read = ReadSender.of(OWNER_PERSON_ID, read_as)
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="book it")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        senders=(read,),
        labels=(PeopleSet.owner(),),
        message_scores=(RecordedMessageScore(position=1, score=message),),
        check_decides=True,
    )
    state.sender_reads = SenderReads(trigger={1: read.link})
    return state


def test_shape_a_a_link_changed_since_the_write_holds_the_requester_at_its_read() -> None:
    """The reviewer's shape (a): the message was stamped Unknown at the transcript write (its
    device then linked to no one), and the take-in reads the owner at normal, so the owner is
    the requester while the trigger's score holds no stamp of theirs. The clauses: the start
    holds "its requesters'" voices (ADR-0414 §15:7), the owner's read by the check at normal
    (ADR-0441 §4:2), and a further stamp of the owner at normal adds none (§15:8). So an owner
    stamp at normal changes nothing: True, where the trigger's score alone answered False."""
    state = _taken_in(Score.of(_stamp(UNKNOWN, _OWNER)), Sureness.NORMAL)
    assert state.requesters == (OWNER_PERSON_ID,), "the premise: the owner requested it"
    assert OWNER_PERSON_ID not in holders_of(state.trigger.score), "the premise"
    stamp = _stamp(OWNER_PERSON_ID, _ANYONE)

    assert _shown_at_its_start(state, stamp, start=state.start_score)
    assert not _shown_at_its_start(state, stamp, start=state.trigger.score)


def test_shape_b_a_link_lowered_since_the_write_holds_the_requester_at_the_lower() -> None:
    """The reviewer's shape (b): stamped at normal at the write, the link read at weak at
    take-in (ADR-0439 §8:2). The check reads the owner at weak, the lowest (ADR-0414 §2:5), so
    a further owner stamp at weak is "at a sureness no lower than theirs there" and adds no
    voice (§15:8): True, where the trigger's score alone, holding normal, answered False."""
    state = _taken_in(Score.of(_stamp(OWNER_PERSON_ID, _OWNER)), Sureness.WEAK)
    stamp = _stamp(OWNER_PERSON_ID, _ANYONE, Sureness.WEAK)

    assert lowest_sureness(state.start_score, OWNER_PERSON_ID) is Sureness.WEAK
    assert _shown_at_its_start(state, stamp, start=state.start_score)
    assert not _shown_at_its_start(state, stamp, start=state.trigger.score)


def test_shape_c_a_task_whose_unknown_requester_holds_no_stamp_shows_less() -> None:
    """The reviewer's shape (c), read not driven: a task written on a fault path with
    requesters of Unknown alone and a score that does not hold Unknown. Its firing holds no
    sender's read, so the ruled start is its instruction's score, which holds no Unknown: an
    Unknown stamp is not held, and the test answers False. Read literally, §15:7 puts the
    requester Unknown's voice in the start, and Unknown holds no sureness to compare, so
    §15:8 would answer True: the ruled start shows less there, the safe direction, and that
    work's own check refuses its score anyway (ADR-0418 §6:2: a score holding no stamp of a
    requester is refused as an argument)."""
    task = _task(Score.of(_stamp(OWNER_PERSON_ID, _OWNER))).model_copy(
        update={"requesters": (UNKNOWN,)}
    )
    state = admit_channel(
        ChannelInput(target=SCHEDULE, payload=TextChannelPayload(text=task.instruction)),
        None,
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        task=task,
        check_decides=True,
    )
    assert state.requesters == (UNKNOWN,), "the premise"
    assert state.start_score == state.trigger.score == task.score

    assert not _shown_at_its_start(state, _stamp(UNKNOWN, _ANYONE), start=state.start_score)


def test_the_start_is_never_the_activation_score() -> None:
    """The start holds no run's block, join or kept step: a block the work is shown, a join
    and understanding's lowering leave it as its trigger and its senders' reads made it, so
    a stamp of what the work was shown is not counted as held (the coordinator's ruling)."""
    state = _taken_in(Score.of(_stamp(OWNER_PERSON_ID, _OWNER)), Sureness.NORMAL)
    start = state.start_score

    handed_understanding(state, 1, (_block(Score.of(_stamp(_OTHER, _ANYONE))),))
    state.take_inputs([_joined(_ANYONE, speaker=_OTHER)], merged=["act-0"])

    assert state.start_score == start
    assert _OTHER in holders_of(state.activation_score)
    assert not _shown_at_its_start(state, _stamp(_OTHER, _ANYONE), start=state.start_score)


def test_the_hubs_kept_stamps_narrow_no_privacy_and_are_not_in_the_start() -> None:
    """PT-a's kept steps (ADR-0445 §2:2, §6:2): every activation's score holds the hub's stamp
    from admission. Its viewers are anyone, so the present privacy is its trigger's; the
    starting privacy and the cut's privacy read the trigger's and the joins' scores, which a
    kept step is not in; and the start is not the activation's score, so a kept stamp is not
    held in it where its trigger's score does not hold it (ADR-0414 §15:7: the input's voices,
    not what the work is shown)."""
    state = _taken_in(Score.of(_stamp(OWNER_PERSON_ID, _OWNER)), Sureness.NORMAL)
    assert state.shown_stamps, "the premise: the hub's kept steps"
    assert HUB_STAMP in state.activation_score.stamps
    assert HUB_STAMP not in state.trigger.score.stamps

    assert state.present_privacy == privacy_of(state.trigger.score) == _OWNER
    assert state.starting_privacy == state.cut_privacy == _OWNER
    assert HUB_STAMP not in state.start_score.stamps
    assert HUB_ENTITY_ID not in holders_of(state.start_score)


def test_a_hub_stamp_the_trigger_itself_carries_is_in_the_start() -> None:
    """Where the input that started the work itself carries the hub's stamp, a task's
    instruction written beside it, it is in the start as "whatever that input itself carries"
    (ADR-0414 §15:7); it narrows nothing and its voice is skipped either way (ADR-0418 §6:3)."""
    built = converted_score(
        OWNERS_SAY,
        Sureness.NORMAL,
        Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED),
    )
    task = _task(Score.of(*built.stamps, HUB_STAMP))
    state = admit_channel(
        ChannelInput(target=SCHEDULE, payload=TextChannelPayload(text=task.instruction)),
        None,
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        task=task,
        check_decides=True,
    )

    assert state.start_score == task.score
    assert HUB_STAMP in state.start_score.stamps
    assert state.present_privacy == state.starting_privacy == _OWNER


# --- the start test against the clause, over a grid --------------------------------------------

_SURENESSES: Final = (Sureness.WEAK, Sureness.NORMAL)
_SPEAKERS: Final = (OWNER_PERSON_ID, _OTHER, _TRUSTED, _PROVIDER, HUB_ENTITY_ID, UNKNOWN)
_KIND: Final = CallKind(capability="probe", name="any")
#: Requesters with their trust marks, the second two split across two persons.
_WHO: Final = (
    (_REQUESTERS, _TRUST),
    (_TWO, _TRUSTED_BY_ONE),
    (_TWO, _TRUSTED_BY_BOTH),
)


def _unskipped_voices(
    score: Score, requesters: tuple[Speaker, ...], trusted: dict[str, frozenset[str]]
) -> set[tuple[Speaker, Sureness | None]]:
    """The voices the authority check reads in ``score`` and does not skip (ADR-0418 §6:2 to
    §6:4), each at its lowest sureness."""
    checked = check_authority(
        _KIND, None, score=score, requesters=requesters, trusted=trusted, fixed_grounds=()
    )
    return {
        (one.speaker, one.sureness)
        for one in checked.voices
        if one.outcome is not VoiceOutcome.SKIPPED
    }


def test_the_start_test_is_the_clause_over_a_grid() -> None:
    """ADR-0414 §15:8 with ADR-0420 §10:4, as an expectation the function does not compute: a
    stamp changes nothing where its viewers cover the starting privacy and the voices the
    check reads unskipped in the start taken with it are those it reads in the start, so it
    neither adds a voice nor lowers one. Over every start, stamp, requesters and trust of the
    grid, Unknown among the speakers."""
    seen = 0
    for requesters, trusted in _WHO:
        for held in _SPEAKERS:
            for held_at in _SURENESSES:
                start = Score.of(
                    *(_stamp(one, _ANYONE) for one in requesters), _stamp(held, _ANYONE, held_at)
                )
                before = _unskipped_voices(start, requesters, trusted)
                for speaker in _SPEAKERS:
                    for own in _SURENESSES:
                        for viewers in (_ANYONE, Viewers.named((OWNER_PERSON_ID,))):
                            if speaker is not UNKNOWN and viewers != _ANYONE:
                                viewers = Viewers.named((OWNER_PERSON_ID, speaker))  # noqa: PLW2901
                            stamp = _stamp(speaker, viewers, own)
                            after = _unskipped_voices(
                                scores_together(start, Score.of(stamp)), requesters, trusted
                            )
                            expected = viewers_cover(viewers, _OWNER) and after == before
                            found = changes_nothing_at_start(
                                stamp,
                                start=start,
                                starting_privacy=_OWNER,
                                requesters=requesters,
                                trusted=trusted,
                            )
                            assert found is expected, (requesters, trusted, start, stamp)
                            seen += 1
    assert seen == len(_WHO) * len(_SPEAKERS) ** 2 * len(_SURENESSES) ** 2 * 2


def test_voice_skipped_is_the_rule_the_authority_check_applies() -> None:
    """Over every speaker of the grid, Unknown among them, at each sureness and for each
    requesters and trust, the check records a voice skipped exactly where
    :func:`voice_skipped` says it is: the rule is read once, and ``check_authority``'s answer
    is unchanged."""
    for requesters, trusted in _WHO:
        for speaker in _SPEAKERS:
            for sureness in _SURENESSES:
                score = Score.of(
                    *(_stamp(one, _ANYONE) for one in requesters),
                    _stamp(speaker, _ANYONE, sureness),
                )
                checked = check_authority(
                    _KIND,
                    None,
                    score=score,
                    requesters=requesters,
                    trusted=trusted,
                    fixed_grounds=(),
                )
                (voice,) = [one for one in checked.voices if one.speaker == speaker]
                lowest = lowest_sureness(score, speaker)
                skipped = voice_skipped(speaker, lowest, requesters=requesters, trusted=trusted)
                assert (voice.outcome is VoiceOutcome.SKIPPED) is skipped, (speaker, sureness)


# --- the bound: read by the person block alone (ADR-0449 §2:2, §2:3) --------------------------

#: The module PI-b1 adds, which PI-b2's person block alone imports until PT-b.
_UNWIRED: Final = "ai_assistant.orchestration.start_check"
#: The one reader PI-b2 adds (ADR-0454 §2:2, §3:1): the person block, which imports the test of
#: a whole score and reads the start and the starting privacy in one function, ``start_test``,
#: which every reader of the chosen profile, the engine's and the phases', calls.
_PERSON_BLOCK: Final = "ai_assistant.orchestration.person_block"
_WHOLE_SCORE: Final = f"{_UNWIRED}.score_changes_nothing_at_start"
#: The values PI-b1 adds on the work's state, and the field one of them holds, which nothing
#: in ``src`` reads.
_VALUES: Final = frozenset(
    {"present_privacy", "starting_privacy", "cut_privacy", "start_score", "_starting_privacy"}
)
_STATE_MODULE: Final = "ai_assistant.orchestration.activation_state"
_CHECK_MODULE: Final = "ai_assistant.orchestration.authority_check"
_SKIP_RULE: Final = f"{_CHECK_MODULE}.voice_skipped"


def _imports(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(one.name for one in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module)
            names.update(f"{node.module}.{one.name}" for one in node.names)
    return names


def _referred(tree: ast.Module) -> set[str]:
    """Every name the code refers to, as a name, an attribute or an imported name, an alias
    and the name it aliases both."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.ImportFrom | ast.Import):
            for one in node.names:
                names.add(one.name)
                if one.asname is not None:
                    names.add(one.asname)
    return names


def _attribute_uses(tree: ast.Module) -> dict[tuple[str, str], set[str]]:
    """Each value used as an attribute, by whether it is read or written, and by the scope
    using it: its function, async or not, its class body, or the module."""
    found: dict[tuple[str, str], set[str]] = {}

    def visit(node: ast.AST, scope: str) -> None:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            scope = node.name
        if isinstance(node, ast.Attribute) and node.attr in _VALUES:
            use = "read" if isinstance(node.ctx, ast.Load) else "written"
            found.setdefault((node.attr, use), set()).add(scope)
        for child in ast.iter_child_nodes(node):
            visit(child, scope)

    visit(tree, "<module>")
    return found


def test_only_the_person_block_reads_the_values_or_the_start_test() -> None:
    """ADR-0449 §2:2 as PI-b2 and PI-b3b leave it (§2:3, ADR-0454 §2:2, ADR-0455 §12): of the
    package, the person block alone imports the start test's module, and only its test of a
    whole score, under that name; no module but the start test's refers to its one-stamp
    function; none but the start test's and the check's imports or refers to the skip rule,
    under its own name or an alias; and no module uses a value, or the field the starting
    privacy is held in, as an attribute, in a function, async or not, a class body or at
    module level, save two: the state's own, where the cut's privacy alone reads the starting
    privacy, the starting privacy alone reads its field, ``admit_channel`` alone writes it,
    and ``_see`` alone reads the cut's privacy, to make the work's ``covers`` bound from it
    (PI-b3b, ADR-0449 §4:1, ADR-0455 §4:1); and the person block, where ``start_test`` alone
    reads the start and the starting privacy, and nothing reads the present privacy or the
    cut's privacy. So what it still pins: no reader of the present privacy anywhere, the
    cut's privacy read by the sight's maker alone, and the start test read by the person
    block alone. The engine's approve admission hands the starting privacy in by keyword,
    which writes it and reads nothing; a docstring naming a value is no read. A further
    reader, PT-b's and PO-d2's among them, fails this until it is named here.

    What this cannot see: a read by a name built at run time, ``getattr(state,
    "starting_privacy")`` or the like, and a read through ``vars`` or ``__dict__``."""
    package = Path(ai_assistant.__file__).parent
    for path in sorted(package.rglob("*.py")):
        module = ".".join(path.relative_to(package.parent).with_suffix("").parts)
        if module == _UNWIRED:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported = {one for one in _imports(tree) if one.startswith(_UNWIRED)}
        if module == _PERSON_BLOCK:
            assert imported == {_UNWIRED, _WHOLE_SCORE}, module
        else:
            assert not imported, module
        assert "changes_nothing_at_start" not in _referred(tree), module
        if module != _CHECK_MODULE:
            assert _SKIP_RULE not in _imports(tree), module
            assert "voice_skipped" not in _referred(tree), module
        uses = _attribute_uses(tree)
        if module == _STATE_MODULE:
            assert uses == {
                ("starting_privacy", "read"): {"cut_privacy"},
                ("_starting_privacy", "read"): {"starting_privacy"},
                ("_starting_privacy", "written"): {"admit_channel"},
                ("cut_privacy", "read"): {"_see"},
            }
            continue
        if module == _PERSON_BLOCK:
            assert uses == {
                ("start_score", "read"): {"start_test"},
                ("starting_privacy", "read"): {"start_test"},
            }
            continue
        assert not uses, (module, uses)


def test_admission_fixes_the_starting_privacy_once() -> None:
    """Held on the work's state from admission (ADR-0449 §3's note), never stored: no
    episode record carries it, and a later admission of another work leaves it alone."""
    first = _hub_chat(Score.of(_stamp(OWNER_PERSON_ID, _OWNER)))
    second = _hub_chat(Score.of(_stamp(OWNER_PERSON_ID, _ANYONE)))

    assert first.starting_privacy == _OWNER
    assert second.starting_privacy == _ANYONE
    fields = type(first.open_processing()).model_fields
    assert not {"starting_privacy", "present_privacy", "cut_privacy", "start_score"} & set(fields)
