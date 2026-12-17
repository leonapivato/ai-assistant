"""Lane Q1's ruled outcomes (ADR-0418 §5): one test for each row of the outcome table.

Each row of the lane's outcome table names a value that moves against ``main`` and, where
it says so, what still guards it. Each test is named for its row, asserts the new value,
and asserts the guard, over the real code paths: ``admit_channel`` as the engine admits a
work, ``check_authority`` over the work's requesters and the score it is handed as
authorizing decides a call from lane Q2c, ``check_confirmed`` as it decides a ticket's
call, and the Task Manager over the canonical fakes as acting runs a spawn and the owner's
replace command. The built check these rows were first read by (``say_check_facts``,
``runs_for``, ``worked_out``, ``tap_runs_for``) left with the check's swap (ADR-0418
§10:3); its readings "as the built check reads them" ended with it (ADR-0439 §11), and
where the new check decides a row otherwise the row says so, with ADR-0441 §12's row.

Where a row compares with ``main``, ``main``'s values are restated here, as the lane's
probes read them from the base build (``682f0fd64``) with the same inputs: a row that
moves without this file noticing is the drift worth failing on.
"""

from __future__ import annotations

import contextlib
import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING, Final
from zoneinfo import ZoneInfo

import pytest
from sight_support import OWNERS_DEFAULT_CHAT

from ai_assistant.core.channel_validation import arrived_message_score
from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    HUB_ENTITY_ID,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ActionRequest,
    ActivationEffect,
    Approval,
    ApprovalEnd,
    ApprovalGiven,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    ApprovalWriteAnswer,
    AuthorityKind,
    CallKind,
    ChannelIdentity,
    ChannelInput,
    CheckedFor,
    CheckVerdict,
    ClaimedAuthor,
    DueAt,
    DueNow,
    IdentityKind,
    InputSender,
    JoinedInput,
    KindTable,
    NewConversation,
    OccurrenceState,
    PeopleSet,
    PermissionDecision,
    PermissionOutcome,
    PermissionRuling,
    Placement,
    PlacementSetter,
    RecordedInputMessage,
    RecordedMessageScore,
    RecordHome,
    RequestedCall,
    Row,
    Say,
    ScheduledOccurrence,
    ScheduledTask,
    ScheduledTaskAuthor,
    Sight,
    Sureness,
    TapOnCard,
    TaskSpawn,
    TextChannelPayload,
    TicketState,
    ToolCall,
    ToolResult,
    Viewers,
    WholeTextReply,
    WorkAuthority,
    WorkFacts,
    WorkFor,
    converted_score,
    derived_level,
    derived_placement,
    derived_say,
    derived_work_facts,
    holders_of,
    identity_kind,
    lowest_sureness,
    privacy_of,
    said_score,
    speakers_under,
)
from ai_assistant.orchestration.acting import Unwritten
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    ActivationState,
    admit_channel,
)
from ai_assistant.orchestration.approvals import THE_APPROVALS, tap_of, tap_said
from ai_assistant.orchestration.authority_check import check_authority, check_confirmed
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.channel_kinds import SenderReads
from ai_assistant.orchestration.cut import Block, BlockKind, RunBlocks
from ai_assistant.orchestration.said import Said
from ai_assistant.orchestration.task_manager import (
    ScheduledTaskCalls,
    TaskManager,
    TaskManagerLimits,
)
from ai_assistant.orchestration.task_rules import PersonZones
from ai_assistant.orchestration.task_scheduler import (
    SCHEDULE,
    SPAWN,
    Spawner,
    decode_listing,
    spawning,
)
from ai_assistant.orchestration.work_facts import (
    NO_LINK,
    ReadSender,
    check_runs_for,
    persons_work,
)
from ai_assistant.testing import OWNERS_SCORE, FakeMemoryStore, FakePlanStore
from ai_assistant.testing.parties import OWNER_READ, OWNER_SENDER, tap_read_as
from ai_assistant.testing.scores import OWNERS_SAY, placed_home_stamps

if TYPE_CHECKING:
    from collections.abc import Iterator

    from ai_assistant.core.types import FrozenJson, ToolDefinition

AT: Final = datetime(2026, 12, 8, 12, tzinfo=UTC)
WORK_ID: Final = "0f8fad5b-d9cb-469f-a165-70867728950e"
LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="conn-1:424242")
CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
EVENT: Final = ChannelIdentity(channel_type="informational_event", instance_id="calendar")
OWNER: Final = PeopleSet.owner()
FOR_THE_OWNER: Final = WorkFor.for_person(OWNER_PERSON_ID)
UNIDENTIFIED: Final = WorkAuthority(kind=AuthorityKind.SENDERS, unidentified=True)
OWNER_AND_STRANGER: Final = Say(people=(OWNER_PERSON_ID,), stranger=True)
SOMEONE_ELSE: Final = "person:someone-else"


# --- the kinds' tables a call is checked against (ADR-0418 §2, §10:2) ---------------------

KIND: Final = CallKind(capability="probe", name="any")


def _row(subject: object, threshold: Sureness | None, number: int) -> Row:
    return Row.model_validate(
        {
            "id": f"row:{number}",
            "kind": KIND,
            "subject": subject,
            "threshold": threshold,
            "made_by": HUB_ENTITY_ID,
            "made_at": AT,
        }
    )


def _table(*rows: Row) -> KindTable:
    return KindTable(kind=KIND, rows=rows, audience=Viewers.no_one())


#: The tables the forward probe read, by name: none; a default row at weak, normal and
#: confirmed; Unknown's row alone; a default row at weak with Unknown's; and no row.
TABLES: Final[dict[str, KindTable | None]] = {
    "none": None,
    "default-weak": _table(_row(ANY_KNOWN_SPEAKER, Sureness.WEAK, 2)),
    "default-normal": _table(_row(ANY_KNOWN_SPEAKER, Sureness.NORMAL, 2)),
    "default-confirmed": _table(_row(ANY_KNOWN_SPEAKER, Sureness.CONFIRMED, 2)),
    "unknown-may": _table(_row(UNKNOWN, None, 3)),
    "weak+unknown": _table(_row(ANY_KNOWN_SPEAKER, Sureness.WEAK, 2), _row(UNKNOWN, None, 3)),
    "empty": _table(),
}


class _A(StrEnum):
    """What a call comes to, as the authorizer turns the check's verdict (ADR-0441 §6:2)."""

    ALLOWED = "allowed"
    """It passes."""
    ASKS = "asks"
    """It asks, in a person's work: the person's yes is asked as built."""
    NOT_DONE = "not_done"
    """It is refused, or asks in a work that is no person's, which asks no one."""
    FIRST_CARD_ON_ANOTHER = "asks"
    FIRST_CARD_ON_THE_LEVEL = "asks"
    FIRST_CARD_ON_BOTH = "asks"


_NOT_DONE: Final = _A.NOT_DONE
_ALLOWED: Final = _A.ALLOWED


def _verdict(state: ActivationState, table: KindTable | None) -> _A:
    """What ADR-0418 §6's check makes of a call of the kind under ``table``.

    Over the work's requesters and the score it is handed (ADR-0441 §4:1), each person
    requester trusting no entity, turned as the authorizer turns it: an ask in a work that
    is no person's is not done, no one asked (ADR-0441 §6:2).
    """
    requesters = state.requesters
    assert requesters is not None
    trusted = {
        one: ()
        for one in requesters
        if isinstance(one, str) and identity_kind(one) is IdentityKind.PERSON
    }
    try:
        verdict = check_authority(
            KIND,
            table,
            score=state.checked_score(),
            requesters=requesters,
            trusted=trusted,
            fixed_grounds=(),
        ).verdict
    except ValueError:
        # ADR-0418 §6:2, ADR-0441 §5:1: a refused argument, which the authorizer turns
        # into a call not done.
        return _A.NOT_DONE
    if verdict is CheckVerdict.PASSES:
        return _A.ALLOWED
    if verdict is CheckVerdict.ASKS and persons_work(state.work_facts, state.held_senders):
        return _A.ASKS
    return _A.NOT_DONE


def _outcomes(state: ActivationState, *, reply: bool = False) -> dict[str, _A]:
    """What ADR-0418 §6's check makes of a call of the kind, under each table: a reply is a
    kind of its own, so ``reply`` changes no table here."""
    del reply
    return {name: _verdict(state, table) for name, table in TABLES.items()}


# --- admitting a work, as the engine admits one ------------------------------------------


def _hub_chat(
    *senders: ReadSender,
    message_scores: tuple[RecordedMessageScore, ...] = (),
    decides: bool = True,
) -> ActivationState:
    """A hub chat input from ``senders``, as the chat's reader's input is admitted, each
    sender's read held as the engine holds it (ADR-0439 §5:4), which the score the check is
    handed takes as a live stamp (ADR-0441 §4:2)."""
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="remind me")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=senders,
        message_scores=message_scores,
        said=None,
        check_decides=decides,
        starting_privacy=OWNERS_DEFAULT_CHAT,
    )
    state.sender_reads = SenderReads(
        trigger={position: one.link for position, one in enumerate(senders)}
    )
    return state


def _line_message(
    text: str, position: int, level: Sureness, *, forward: bool
) -> RecordedInputMessage:
    """The owner's message on the line, its score holding the owner at the link's level."""
    return RecordedInputMessage(
        text=text,
        sent_at=AT,
        position=position,
        forwarded_from=ClaimedAuthor(name="Sam", account_id=7) if forward else None,
        sender=OWNER_SENDER,
        score=said_score(Say.owner(), level),
    )


def _line(*messages: RecordedInputMessage, decides: bool = True) -> ActivationState:
    """A line input taking ``messages`` in, its label the owner, as the line admits one."""
    return admit_channel(
        ChannelInput(target=LINE, payload=TextChannelPayload(text="x")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        messages=messages,
        labels=(OWNER,),
        check_decides=decides,
    )


def _task_work(task: ScheduledTask) -> ActivationState:
    """A task's occurrence's work, as ``Engine._admit_task`` admits it."""
    return admit_channel(
        ChannelInput(target=SCHEDULE, payload=TextChannelPayload(text=task.instruction)),
        None,
        clock=lambda: AT,
        id_factory=lambda: "5b6c7d8e-9f0a-4b1c-8d2e-3f4a5b6c7d8e",
        task=task,
        check_decides=True,
        starting_privacy=OWNERS_DEFAULT_CHAT,
    )


@contextlib.contextmanager
def _running(state: ActivationState) -> Iterator[ActivationState]:
    """Run inside ``state``'s work, as acting runs a call inside it."""
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        yield state
    finally:
        CURRENT_ACTIVATION.reset(token)


# --- the Task Manager over the canonical fakes --------------------------------------------


class _World:
    """A Task Manager over the fakes, as the engine wires one."""

    def __init__(self) -> None:
        self.plans = FakePlanStore(now=lambda: AT)
        memory = FakeMemoryStore(now=lambda: AT)
        self.manager = TaskManager(
            stores=BoundStores(
                memory=memory, stories=None, people=None, conversations=None, plans=self.plans
            ),
            plans=self.plans,
            running=lambda: (),
            is_running=lambda _one: False,
            starting=lambda _one: False,
            wake=lambda: None,
            limits=TaskManagerLimits(chain_limit=10, pending_limit=50, listing_bound=20),
            zones=PersonZones(default=ZoneInfo("UTC")),
            now=lambda: AT,
        )
        self.calls = ScheduledTaskCalls(manager=self.manager, now=lambda: AT)


def _activation() -> str:
    return str(uuid.uuid4())


def _effect(activation_id: str, *, ticket: str | None = None) -> ActivationEffect:
    """The effect record a spawn is claimed under (ADR-0350 §3:3)."""
    effect = ActivationEffect(
        id=f"effect:{uuid.uuid4().hex}",
        activation_id=activation_id,
        round="round:1",
        capability=SPAWN.capability,
        values_digest=uuid.uuid4().hex * 2,
        decision_id=f"decision:{uuid.uuid4().hex}",
        claimed_at=AT,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    return effect if ticket is None else effect.model_copy(update={"ticket": ticket})


def _decision(request: ActionRequest, approval: Approval | None = None) -> PermissionDecision:
    return PermissionDecision.from_request(
        request,
        PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="allowed"),
        id=f"decision:{_activation()}",
        decided_at=AT,
        effect=None if approval is None else f"effect:{_activation()}",
        approval=approval,
    )


def _spawn_call(request: ApprovalRequest | None = None) -> ToolCall:
    """A spawn call, allowed as authorizing allows one; under ``request``'s ticket if named."""
    call = ActionRequest(tool=SPAWN, parameters={"instruction": "check back", "delay_minutes": 30})
    approval = (
        None
        if request is None
        else Approval(
            who=ApprovalGiver.USER_TAP_ON_HUB_PANEL,
            how=TapOnCard(
                request=request.id,
                activation_id=request.activation_id,
                round=request.round,
                expires_at=request.expires_at,
            ),
            given=ApprovalGiven(activation_id=_activation(), at=AT),
            ends=ApprovalEnd.WHEN_USED_OR_EXPIRED,
        )
    )
    return ToolCall(request=call, decision=_decision(call, approval))


def _spawner(state: ActivationState, *, authority: str | None) -> Spawner:
    """Who calls the Task Scheduler in ``state``'s round, as the phases read it: the work's
    requesters, which a task it spawns stores (``PhasePath._spawner``)."""
    return Spawner(
        activation_id=str(state.activation_id),
        person=OWNER_PERSON_ID,
        authority=authority,
        set_in=CHAT,
        requesters=(UNKNOWN,) if state.requesters is None else state.requesters,
    )


async def _spawned(
    world: _World,
    state: ActivationState,
    spawner: Spawner,
    *,
    request: ApprovalRequest | None = None,
) -> ScheduledTask:
    """The task a spawn run in ``state``'s work wrote, as acting runs the call."""
    call = _spawn_call(request)
    effect = _effect(spawner.activation_id, ticket=None if request is None else request.id)
    with _running(state), spawning(spawner):
        answer = await world.calls.run_claiming(call, effect, match=None, deliberate_repeat=False)
    assert isinstance(answer, ToolResult), answer
    listing = decode_listing(answer.output)
    assert listing is not None
    assert listing.spawned is not None
    (task,) = await world.plans.scheduled_tasks([listing.spawned.task_id])
    return task


async def _approved(
    world: _World, tool: ToolDefinition, values: dict[str, FrozenJson], tap: ApprovalTap
) -> ApprovalRequest:
    """A request for one call of ``tool``, written with its effect and approved by ``tap``."""
    request = ApprovalRequest(
        id=f"request:{_activation()}",
        addressees=(OWNER_PERSON_ID,),
        activation_id=_activation(),
        round="round:ask",
        call=RequestedCall(tool=tool, values=values),
        why="You asked me to.",
        written_at=AT,
        expires_at=AT + timedelta(hours=24),
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    effect = ActivationEffect(
        id=f"effect:{_activation()}",
        activation_id=request.activation_id,
        round="round:ask",
        capability="request_approval",
        values_digest="0" * 64,
        decision_id=f"decision:{_activation()}",
        claimed_at=AT,
        request=request.id,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    written = await world.plans.write_approval_request(request, effect, match=None)
    assert written.answer is ApprovalWriteAnswer.WRITTEN, written
    await world.plans.answer_approval_request(request.id, ApprovalRequestState.APPROVED, tap)
    return request


def _tap(level: Sureness, *, person: str = OWNER_PERSON_ID) -> ApprovalTap:
    return tap_read_as(ApprovalGiver.USER_TAP_ON_HUB_PANEL, AT, person=person, level=level)


# --- row 1: a work no person sent has Unknown as its requester ------------------------------


def test_row_1_an_events_work_is_unknowns_and_reads_unknowns_row_alone() -> None:
    """ADR-0439 §5:1 (ADR-0418 §5:1, §10's note): an informational event's work has Unknown
    as its requester; its facts read "of its senders, unidentified, at none", for the owner
    as before; the check runs for anyone alone, so a table holding Unknown's row allows the
    call and one without it refuses it. ``main`` read "none at none" and ran for no one."""
    state = admit_channel(
        ChannelInput(target=EVENT, payload=TextChannelPayload(text="the dentist at three")),
        None,
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        check_decides=True,
        starting_privacy=OWNERS_DEFAULT_CHAT,
    )

    assert state.requesters == (UNKNOWN,)
    assert state.work_facts == WorkFacts(
        for_whom=FOR_THE_OWNER, authority=UNIDENTIFIED, level=Sureness.NONE
    )
    outcomes = _outcomes(state)
    assert outcomes["unknown-may"] is _ALLOWED
    assert outcomes["weak+unknown"] is _ALLOWED
    for name in ("none", "default-weak", "default-normal", "default-confirmed", "empty"):
        assert outcomes[name] is _NOT_DONE, name


# --- row 2: a tap's outcome work reads the confirmer's lowest stamp ------------------------


def test_row_2_a_tap_at_normal_of_a_weak_request_works_at_weak_and_the_ticket_is_as_built() -> None:
    """ADR-0439 §6:1 (the derivation after §5:9): approved at normal, a request its work
    wrote at weak gives its outcome's work the lowest sureness of the confirmer's stamps in
    its trigger's score, the request's weak, where ``main`` used the tap's normal.

    Still guarded: the confirmed call itself is decided on the ticket's path as built,
    for the tapper at the level the tap came by (``tap_runs_for``, ADR-0367 §5:5), which
    passes at normal; the work's lowered level reaches none of it.
    """
    tap = _tap(Sureness.NORMAL)
    request = ApprovalRequest(
        id="approval:1",
        addressees=(OWNER_PERSON_ID,),
        activation_id="act-ask",
        round="round:ask",
        call=RequestedCall(tool=SPAWN, values={"instruction": "check back"}),
        why="You asked me to.",
        written_at=AT,
        expires_at=AT + timedelta(hours=24),
        score=converted_score(OWNERS_SAY, Sureness.WEAK, OWNERS_SCORE),
        state=ApprovalRequestState.APPROVED,
        answer=tap,
        ticket=TicketState.HELD,
    )
    assert tap_of(request) == tap
    state = admit_channel(
        ChannelInput(target=THE_APPROVALS, payload=TextChannelPayload(text="approved")),
        None,
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        said=tap_said(request, tap),
        tap=tap,
        check_decides=True,
        starting_privacy=OWNERS_DEFAULT_CHAT,
    )

    assert state.requesters == (OWNER_PERSON_ID,)
    assert state.work_facts is not None
    assert state.work_facts.level is Sureness.WEAK
    # The ticket's path from lane Q2c: ``check_confirmed`` for the confirmer, the tap's
    # speaker, at ``confirmed`` (ADR-0418 §6:9, §7:4), which the work's weak never reaches.
    table = TABLES["default-normal"]
    made = check_confirmed(KIND, table, confirmer=tap.speaker)
    assert (made.verdict, made.confirmer) == (CheckVerdict.PASSES, OWNER_PERSON_ID)


# --- row 3: a task's setting level is read from its instruction's score ----------------------


async def test_row_3_a_task_set_by_a_work_shown_a_weak_record_is_set_at_weak() -> None:
    """ADR-0439 §7:1 (the derivation after §5:9): the owner's work at normal is shown the
    owner's record at weak; a task it sets reads the lowest of the owner's stamps in its
    instruction's score, weak, where ``main`` recorded the setting work's level, normal.
    It can only be lower than ``main``'s."""
    world = _World()
    state = _hub_chat(OWNER_READ)
    state.ran(
        RunBlocks(
            stage="planning",
            run="round:1",
            blocks=(
                Block(
                    kind=BlockKind.MEMORY,
                    people=OWNER,
                    said=Said(say=Say.owner(), level=Sureness.WEAK),
                ),
            ),
        )
    )
    assert state.work_facts is not None
    # ``main``'s setting level: the setting work's, normal.
    assert state.work_facts.level is Sureness.NORMAL

    task = await _spawned(world, state, _spawner(state, authority=OWNER_PERSON_ID))

    assert task.requesters == (OWNER_PERSON_ID,)
    assert task.author is ScheduledTaskAuthor.PERSON
    assert lowest_sureness(task.score, OWNER_PERSON_ID) is Sureness.WEAK
    assert task.setting_level is Sureness.WEAK
    assert task.setting_level <= state.work_facts.level


def test_row_3_a_task_whose_score_holds_no_stamp_of_its_author_is_set_at_none() -> None:
    """ADR-0439 §7:1, FLAG the ``none`` reading: a task whose requesters hold the owner but
    whose instruction's score holds no stamp of theirs is the owner's, set at none."""
    task = ScheduledTask(
        id="t-1",
        requesters=(OWNER_PERSON_ID,),
        setting_connection=None,
        when=DueNow(),
        instruction="check back",
        parent="act-0",
        set_in=CHAT,
        set_at=AT,
        chain_length=1,
        occurrences=(ScheduledOccurrence(number=1, due_at=AT),),
        score=said_score(Say.a_stranger(), Sureness.NONE, (OWNER,)),
    )

    assert task.author is ScheduledTaskAuthor.PERSON
    assert task.author_person == OWNER_PERSON_ID
    assert task.setting_level is Sureness.NONE


# --- row 4: a task a confirmed call set has its confirmer alone as requesters ----------------


@pytest.mark.parametrize(
    ("work", "tapped", "level"),
    [
        (Sureness.WEAK, Sureness.STRONG, Sureness.WEAK),
        (Sureness.NORMAL, Sureness.WEAK, Sureness.WEAK),
        (Sureness.NORMAL, Sureness.NORMAL, Sureness.NORMAL),
    ],
    ids=["weak-work-strong-tap", "normal-work-weak-tap", "both-normal"],
)
async def test_row_4_a_task_a_confirmed_call_set_is_its_confirmers_and_its_level_only_falls(
    work: Sureness, tapped: Sureness, level: Sureness
) -> None:
    """ADR-0439 §7:2 (§5:3): the task a spawn under a ticket sets has its confirmer, the
    owner who tapped, alone as its requesters, so its author is the person, as ``main``'s
    ``_ticket_caller`` made it. Its level is read from its instruction's score, which holds
    the tapper's voice at the tap's strength beside the setting work's own (ADR-0438 §4:1):
    the lowest of them, never above the tap's level ``main`` recorded."""
    world = _World()
    tap = _tap(tapped)
    request = await _approved(world, SPAWN, {"instruction": "check back"}, tap)
    state = _hub_chat(ReadSender.of(OWNER_PERSON_ID, work))
    # Authorizing keeps the tap of each ticket the round holds (``_held_tickets``).
    state.hold_taps([(request.id, tap)])

    task = await _spawned(world, state, _spawner(state, authority=None), request=request)

    assert task.requesters == (OWNER_PERSON_ID,)
    assert task.author is ScheduledTaskAuthor.PERSON
    assert task.setting_level is level
    assert task.setting_level <= tapped


async def test_row_4_a_tap_by_anyone_but_the_requests_person_sets_the_assistants_task() -> None:
    """ADR-0418 §7:4: a ticket's confirmer is the speaker of the approve that settled its
    request, so a task its call sets has that speaker alone as its requester. ADR-0439
    §9:3's reading of any other tapper as Unknown ended with the check's swap (ADR-0439
    §11's row on §9): on ``main`` the task's requesters were Unknown and its author the
    assistant. It cannot occur: no surface settles a request on an answer whose speaker is
    not among its addressees (ADR-0418 §7:3), and this test writes the tap straight to the
    store."""
    world = _World()
    tap = _tap(Sureness.NORMAL, person=SOMEONE_ELSE)
    request = await _approved(world, SPAWN, {"instruction": "check back"}, tap)
    state = _hub_chat(OWNER_READ)
    state.hold_taps([(request.id, tap)])

    task = await _spawned(world, state, _spawner(state, authority=None), request=request)

    assert task.requesters == (SOMEONE_ELSE,)


# --- row 5: a person beside Unknown sets the person's task ----------------------------------

#: What ``main`` made of a call in a hub chat work from the owner and an unidentified
#: sender, under each table: the setting call, decided as ``main`` decides it.
_MAIN_ROW_5: Final = {
    "none": _NOT_DONE,
    "default-weak": _NOT_DONE,
    "default-normal": _NOT_DONE,
    "default-confirmed": _NOT_DONE,
    "unknown-may": _ALLOWED,
    "weak+unknown": _ALLOWED,
    "empty": _NOT_DONE,
}


@pytest.mark.parametrize("records_mark", [False, True], ids=["harness", "mark-recorded"])
async def test_row_5_the_task_manager_refuses_a_mixed_works_spawn(records_mark: bool) -> None:
    """ADR-0440 §3:1 (ADR-0439 §7:3): a work a sender's input starts whose requesters are
    the owner and Unknown is decided as ``main`` decides it (its facts, its runs and its
    outcome under every table as ``main``'s), and the Task Manager refuses its spawn before
    anything is written: such a work is no person's (``persons_work``, an unidentified
    sender among its inputs), and spawning is a person's work's (ADR-0452 §7), read at the
    write (``_NotOffered``). Alike where the mark is recorded, as production records it,
    where the task would be scored at the mark, privacy anyone, which the work's sight sees
    by its stamps, so only the person's-work check refuses it. No work a sender's input
    starts with Unknown among its requesters sets a task through the Task Manager, so the
    row's author is reached by no production path."""
    world = _World()
    state = _hub_chat(OWNER_READ, NO_LINK)
    state.records_mark = records_mark
    assert state.requesters == (OWNER_PERSON_ID, UNKNOWN)
    assert state.work_facts == WorkFacts(
        for_whom=FOR_THE_OWNER,
        authority=WorkAuthority(
            kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,), unidentified=True
        ),
        level=Sureness.NONE,
    )
    assert _outcomes(state) == _MAIN_ROW_5
    assert state.sight is not None
    assert not state.sight.holds_person(OWNER_PERSON_ID)

    spawner = _spawner(state, authority=None)
    with _running(state), spawning(spawner):
        answer = await world.calls.run_claiming(
            _spawn_call(), _effect(spawner.activation_id), match=None, deliberate_repeat=False
        )

    assert isinstance(answer, Unwritten), answer
    assert answer.reason.startswith("the Task Scheduler's calls are offered only to")
    assert await world.plans.person_scheduled_tasks(OWNER_PERSON_ID, list(OccurrenceState)) == ()


async def test_row_5_the_task_such_a_work_would_write_is_the_persons_and_still_guarded() -> None:
    """ADR-0440 §3:2 (ADR-0439 §7:3): the write made as ``TaskManager._spawned`` makes it but
    straight to the plan store: the spawn the work's requesters and its score at the owner's
    home give is the owner's (author the person), and the task's work, in advance for the
    owner, takes the instruction's score in, Unknown's stamp among it, its say holding the
    stranger. The Task Manager's own path refuses the spawn first (the test above): this
    pins only what the stored task would derive."""
    world = _World()
    state = _hub_chat(OWNER_READ, NO_LINK)
    assert state.requesters == (OWNER_PERSON_ID, UNKNOWN)
    home = RecordHome.person(OWNER_PERSON_ID)
    spawn = TaskSpawn(
        id="t-mixed",
        requesters=state.requesters,
        setting_connection=None,
        when=DueAt(at=AT + timedelta(hours=1)),
        instruction="check back",
        set_in=CHAT,
        set_at=AT,
        score=state.written_now().at(state.score_at(home, AT)),
    )
    written = await world.plans.write_scheduled_task(
        spawn, _effect(str(state.activation_id)), match=None, chain_limit=10, pending_limit=50
    )

    task = written.task
    assert task is not None, written
    assert task.requesters == (OWNER_PERSON_ID, UNKNOWN)
    assert task.author is ScheduledTaskAuthor.PERSON
    assert task.author_person == OWNER_PERSON_ID
    work = _task_work(task)
    assert work.work_facts is not None
    assert work.work_facts.for_whom == FOR_THE_OWNER
    assert work.work_facts.authority == WorkAuthority(
        kind=AuthorityKind.IN_ADVANCE, persons=(OWNER_PERSON_ID,)
    )
    assert any(one.speaker == UNKNOWN for one in work.trigger.score.stamps)
    say = work.said_fold.say
    assert isinstance(say, Say)
    assert say.stranger
    # The setting work stood at none, so its write holds the owner's stamps as Unknown's
    # (``carried_score``): the task is set at none, and its work runs no call ``main``'s
    # setting work did not. From lane Q2c its requester the owner holds no stamp in the
    # score the check is handed, a refused argument: no call is done (ADR-0441 §5:1, §12's
    # row "A requester of whom the score holds no stamp", test-only). ``main`` allowed what
    # Unknown's row allows (``_MAIN_ROW_5``).
    assert task.setting_level is Sureness.NONE
    assert _MAIN_ROW_5["unknown-may"] is _ALLOWED
    assert set(_outcomes(work).values()) == {_NOT_DONE}
    # The task's own work, checked on two calls. One both the person's row and Unknown's
    # row allow runs: the owner at none reads Unknown's row, where ``main``'s assistant-set
    # task ran for no one and refused it (a call Unknown's row allows can now run). One only
    # the person's row allows is still refused, not asked about: the task is set at none,
    # so its work reads no row of the person's own.
    # The person's row at its lowest threshold, weak (ADR-0418 §2:6).
    persons = _row(OWNER_PERSON_ID, Sureness.WEAK, 4)
    both = _verdict(work, _table(persons, _row(UNKNOWN, None, 3)))
    assert both is _NOT_DONE, both
    alone = _verdict(work, _table(persons))
    assert alone is _NOT_DONE, alone


# --- row 6 (FLAG: can let a call run): the owner's replace command -------------------------

#: What ``main`` made of a call in the work of a task the owner's replace set, under the
#: table with a default row at normal: ``main`` recorded the task at none, and refused.
_MAIN_ROW_6_DEFAULT_NORMAL: Final = _NOT_DONE


async def test_row_6_the_owners_replace_sets_the_task_at_normal_and_a_call_now_runs() -> None:
    """ADR-0439 §7:4, FLAG: this row can let a call run that ``main`` refuses (§5:3, §5:7,
    ADR-0420 §9:1). The task the owner replaces by command has the owner as its requester
    and reads its setting level from the instruction's score, the owner's command at
    normal, where ``main`` recorded none; its work runs in advance for the owner at normal,
    so a call under a default row at normal, which ``main`` refused, now passes.

    No production caller reaches ``TaskManager.replace``: the command is reached here
    directly, as the owner's own act outside any work, by the owner's sight.
    """
    world = _World()
    setting = _hub_chat(OWNER_READ)
    old = await _spawned(world, setting, _spawner(setting, authority=OWNER_PERSON_ID))

    written = await world.manager.replace(
        old.id,
        sight=Sight.of_owners_act(None),
        instruction="the bins",
        when=DueAt(at=AT + timedelta(hours=2)),
    )

    task = written.task
    assert task is not None
    assert task.requesters == (OWNER_PERSON_ID,)
    assert task.setting_level is Sureness.NORMAL
    work = _task_work(task)
    assert work.work_facts == WorkFacts(
        for_whom=FOR_THE_OWNER,
        authority=WorkAuthority(kind=AuthorityKind.IN_ADVANCE, persons=(OWNER_PERSON_ID,)),
        level=Sureness.NORMAL,
    )
    assert _MAIN_ROW_6_DEFAULT_NORMAL is _NOT_DONE
    assert _outcomes(work)["default-normal"] is _ALLOWED


async def test_row_6_no_models_call_or_unidentified_sender_reaches_the_commands_level() -> None:
    """ADR-0439 §7:5: the owner's replace command is no tool, and the one way a model's
    call replaces a task, a spawn naming it, sets the new task from the calling work's own
    requesters and score: an owner's work at weak sets it at weak, never at the command's
    normal; and an unidentified sender's work, whose sight does not see the owner's home,
    replaces nothing."""
    world = _World()
    setting = _hub_chat(OWNER_READ)
    old = await _spawned(world, setting, _spawner(setting, authority=OWNER_PERSON_ID))

    def replacing() -> ToolCall:
        call = ActionRequest(
            tool=SPAWN,
            parameters={"instruction": "the bins", "delay_minutes": 30, "replaces": old.id},
        )
        return ToolCall(request=call, decision=_decision(call))

    weak = _hub_chat(ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK))
    spawner = _spawner(weak, authority=OWNER_PERSON_ID)
    with _running(weak), spawning(spawner):
        answer = await world.calls.run_claiming(
            replacing(), _effect(spawner.activation_id), match=None, deliberate_repeat=False
        )
    assert isinstance(answer, ToolResult), answer
    listing = decode_listing(answer.output)
    assert listing is not None
    assert listing.spawned is not None
    (task,) = await world.plans.scheduled_tasks([listing.spawned.task_id])
    assert task.requesters == (OWNER_PERSON_ID,)
    assert task.setting_level is Sureness.WEAK

    stranger = _hub_chat(NO_LINK)
    spawner = _spawner(stranger, authority=None)
    with _running(stranger), spawning(spawner):
        refused = await world.calls.run_claiming(
            replacing(), _effect(spawner.activation_id), match=None, deliberate_repeat=False
        )
    assert isinstance(refused, Unwritten), refused


# --- row A: a forward's arrival score holds its sender's stamp ------------------------------

#: What ``main``'s built check made of each forward case under each table, a reply or not
#: alike, as the lane's forward probe read it from the base build. No case may be allowed
#: where ``main``'s was not.
_MAIN_ROW_A: Final[dict[str, dict[str, _A]]] = {
    "forward alone, normal": {
        "none": _A.NOT_DONE,
        "default-weak": _A.NOT_DONE,
        "default-normal": _A.NOT_DONE,
        "default-confirmed": _A.NOT_DONE,
        "unknown-may": _A.ALLOWED,
        "weak+unknown": _A.ALLOWED,
        "empty": _A.NOT_DONE,
    },
    "forward alone, weak": {
        "none": _A.NOT_DONE,
        "default-weak": _A.NOT_DONE,
        "default-normal": _A.NOT_DONE,
        "default-confirmed": _A.NOT_DONE,
        "unknown-may": _A.ALLOWED,
        "weak+unknown": _A.ALLOWED,
        "empty": _A.NOT_DONE,
    },
    "own + forward": {
        "none": _A.NOT_DONE,
        "default-weak": _A.FIRST_CARD_ON_ANOTHER,
        "default-normal": _A.FIRST_CARD_ON_ANOTHER,
        "default-confirmed": _A.FIRST_CARD_ON_BOTH,
        "unknown-may": _A.ALLOWED,
        "weak+unknown": _A.ALLOWED,
        "empty": _A.NOT_DONE,
    },
}

#: Each forward case: its messages, and the link's level the work's fold stands at.
_FORWARDS: Final = {
    "forward alone, normal": (
        (_line_message("fwd", 1, Sureness.NORMAL, forward=True),),
        Sureness.NORMAL,
    ),
    "forward alone, weak": ((_line_message("fwd", 1, Sureness.WEAK, forward=True),), Sureness.WEAK),
    "own + forward": (
        (
            _line_message("fwd", 1, Sureness.NORMAL, forward=True),
            _line_message("see", 2, Sureness.NORMAL, forward=False),
        ),
        Sureness.NORMAL,
    ),
}

#: The placements a write is made at in the probe: the owner's, anyone's, and a set
#: naming another beside the owner.
_PLACEMENTS: Final = {
    "owner": Placement(reach=OWNER, set_by=PlacementSetter.DERIVED),
    "anyone": Placement(),
    "sam+owner": Placement(
        reach=PeopleSet.named(people=(OWNER_PERSON_ID, "person:sam")),
        set_by=PlacementSetter.DERIVED,
    ),
}


@pytest.mark.parametrize("case", list(_FORWARDS))
def test_row_a_a_forward_runs_no_call_main_did_not(case: str) -> None:
    """ADR-0439 §4 (ADR-0417 §6; #4080): the forward's arrival score holds its sender's
    stamp beside Unknown's, so the work stands at its sender's level with the stranger
    beside, and the built check may ask where ``main`` refused; but no call is allowed under
    any table, a reply or not, where ``main``'s was not."""
    messages, level = _FORWARDS[case]
    state = _line(*messages)

    assert state.said_now() == (OWNER_AND_STRANGER, level)
    for reply in (False, True):
        outcomes = _outcomes(state, reply=reply)
        newly = sorted(
            name
            for name, outcome in outcomes.items()
            if outcome is _ALLOWED and _MAIN_ROW_A[case][name] is not _ALLOWED
        )
        assert newly == [], (case, reply, outcomes)


@pytest.mark.parametrize("case", list(_FORWARDS))
def test_row_a_a_forwards_writes_keep_the_owners_privacy_and_hold_both_voices(case: str) -> None:
    """ADR-0439 §4 (§5:6): what such a work writes carries the sender's voice beside
    the stranger's, at the link's level, with the sender among the holders; its privacy and
    placement are the owner's at every placement, as on ``main``."""
    messages, level = _FORWARDS[case]
    write = _line(*messages).written_now()

    for name, placement in _PLACEMENTS.items():
        score = write.at(placement)
        assert privacy_of(score) == Viewers.named((OWNER_PERSON_ID,)), name
        assert derived_placement(score).reach == OWNER, name
        assert derived_say(score) == OWNER_AND_STRANGER, name
        assert derived_level(score) is level, name
        # ADR-0445 §13's row 18: the hub among the holders, its stamp a kept step.
        assert holders_of(score) == frozenset({UNKNOWN, OWNER_PERSON_ID, HUB_ENTITY_ID}), name


@pytest.mark.parametrize("level", [Sureness.NORMAL, Sureness.WEAK, Sureness.STRONG])
@pytest.mark.parametrize(
    "viewers", [Viewers.anyone(), Viewers.named((OWNER_PERSON_ID,))], ids=["anyone", "owner"]
)
def test_row_a_a_message_no_forward_arrives_scored_as_on_main(
    level: Sureness, viewers: Viewers
) -> None:
    """ADR-0439 §4: only a forward's arrival score moves; every other message's is, byte
    for byte, ``main``'s: its sender's stamp at the link's level under its viewers."""
    assert arrived_message_score(OWNER_SENDER, level, None, viewers) == speakers_under(
        said_score(Say.owner(), level), viewers
    )


# --- S1: a sender the hub does not admit is checked against Unknown's row alone --------------


@pytest.mark.parametrize(
    "sender",
    [
        ReadSender(InputSender(speaker="entity:doorbell"), Sureness.NORMAL),
        ReadSender.of("person:sam", Sureness.NORMAL),
    ],
    ids=["entity", "another-person"],
)
def test_row_s1_a_sender_the_hub_does_not_admit_is_checked_as_anyone(sender: ReadSender) -> None:
    """ADR-0439 §5:2, §5:3 (the derivation: "unidentified where Unknown or an entity other than
    the hub"; ADR-0429 §4:1, §9:3): an entity linked to an account, or a person other than
    the owner, is read as unidentified, at none, and the check runs for anyone alone
    against Unknown's row, where ``main`` ran for no one. It gets exactly what a sender no
    link ties gets."""
    state = _hub_chat(sender)
    unlinked = _hub_chat(NO_LINK)

    # ADR-0439 §5:3: stored as the sender and requester its link names.
    assert state.trigger.senders == (sender.sender,)
    assert state.requesters == (sender.sender.speaker,)
    facts = state.work_facts
    assert facts is not None
    assert facts.authority.kind is AuthorityKind.SENDERS
    assert facts.authority.unidentified
    assert facts.level is Sureness.NONE
    assert _outcomes(state) == _outcomes(unlinked)
    assert _outcomes(state)["unknown-may"] is _ALLOWED
    assert _outcomes(state)["default-normal"] is _NOT_DONE


# --- S2: a link lowered between a message's arrival and its take-in --------------------------


@pytest.mark.parametrize(
    ("arrived", "taken_in"),
    [(Sureness.NORMAL, Sureness.WEAK), (Sureness.WEAK, Sureness.NORMAL)],
    ids=["lowered-after-arrival", "raised-after-arrival"],
)
def test_row_s2_a_hub_chat_message_works_at_the_lower_of_its_arrival_and_its_take_in(
    arrived: Sureness, taken_in: Sureness
) -> None:
    """ADR-0439 §8, restated (§5:6, ADR-0439): nothing is added to the
    trigger's score, which is the messages' scores as they arrived, byte for byte. The live
    work starts at the lower of the arrival's level and its sender's as read at take-in,
    weak either way round, unstored; the stored record's derived facts read the scores
    alone, so they show the arrival's level."""
    scored = (RecordedMessageScore(position=0, score=said_score(Say.owner(), arrived)),)
    state = _hub_chat(ReadSender.of(OWNER_PERSON_ID, taken_in), message_scores=scored)

    assert state.work_facts is not None
    assert state.work_facts.level is Sureness.WEAK
    assert state.sureness is Sureness.WEAK
    # The trigger's score is the one message's as it arrived, nothing added.
    assert state.trigger.score.model_dump_json() == scored[0].score.model_dump_json()
    assert lowest_sureness(state.trigger.score, OWNER_PERSON_ID) is arrived
    assert state.trigger.message_scores == scored
    # The stored record's derived facts know only the scores: the arrival's level.
    assert state.open_processing().facts.level is arrived


# --- ADR-0439 §3:2: a person requester its inputs hold no stamp of ---------------------------


def test_ruling_14_a_person_requester_with_no_stamp_is_unidentified_at_none() -> None:
    """ADR-0439 §3:2 (the derivation after §5:9): a person among a work's requesters whose
    inputs' scores hold no stamp of them is no one the work is sure of, read as
    unidentified, at none, as a record stored before the step may be (a forward with no
    stamp of its sender). The check then reads anyone, Unknown's row, and runs the owner
    at none alone, where ``main``'s stored facts (the owner's, at normal) ran for the owner
    at normal."""
    facts = derived_work_facts(
        (OWNER_PERSON_ID,), (said_score(Say.a_stranger(), Sureness.NONE),), in_advance=False
    )

    assert facts.authority.kind is AuthorityKind.SENDERS
    assert facts.authority.unidentified
    assert facts.level is Sureness.NONE
    runs = check_runs_for(facts, own_input=True)
    assert CheckedFor.anyone() in runs
    assert all(one.level is Sureness.NONE for one in runs)
    assert CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL) not in runs
    # ``main``: the facts the record stored, the owner's own at normal, ran for the owner.
    mains = WorkFacts(
        for_whom=FOR_THE_OWNER,
        authority=WorkAuthority(kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,)),
        level=Sureness.NORMAL,
    )
    assert check_runs_for(mains, own_input=True) == (
        CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),
    )


# --- the count row (test-only): count mode stores the requesters ----------------------------


async def test_count_row_a_forwards_work_in_count_mode_stores_the_owner_as_requester() -> None:
    """ADR-0439 §10 (§5:3; ``SayCheckMode.COUNT``, which no production composition runs):
    a forward's work in count mode found the owner as its requester, which a task it sets
    stores, so the task's author is the person. Its facts now carry the owner's authority in
    count mode too: §10:2's count reading, none as built, ended with the check's swap
    (ADR-0441 §8:1, ADR-0439 §11's row on §10); on ``main`` they carried none."""
    world = _World()
    state = _line(_line_message("fwd", 1, Sureness.NORMAL, forward=True), decides=False)

    assert not state.check_decides
    assert state.requesters == (OWNER_PERSON_ID,)
    assert state.work_facts is not None
    assert state.work_facts.authority == WorkAuthority(
        kind=AuthorityKind.SENDERS, persons=(OWNER_PERSON_ID,)
    )

    task = await _spawned(world, state, _spawner(state, authority=None))

    assert task.requesters == (OWNER_PERSON_ID,)
    assert task.author is ScheduledTaskAuthor.PERSON


def test_ruling_14_the_work_reads_unknowns_row_alone_for_the_person_at_none() -> None:
    """ADR-0439 §3:2: the work whose person requester its inputs hold no stamp of. On
    ``main`` the built check ran for that person at none and for the unidentified sender,
    both reading Unknown's row alone, which decided alone. From lane Q2c, handed a score
    holding no stamp of its requester, no live read held, the check refuses the argument
    and no call is done (ADR-0441 §5:1, §12's row "A requester of whom the score holds no
    stamp", test-only); with the live read the line holds, it is §12's row on a raised
    link (``test_q2c_outcomes``)."""
    stranger = RecordedInputMessage(
        text="fwd",
        sent_at=AT,
        position=1,
        sender=OWNER_SENDER,
        score=said_score(Say.a_stranger(), Sureness.NONE),
    )
    state = _line(stranger)

    assert state.requesters == (OWNER_PERSON_ID,)
    persons = _row(OWNER_PERSON_ID, Sureness.WEAK, 4)
    for table in (_table(persons), TABLES["default-weak"], TABLES["default-normal"]):
        assert table is not None
        assert _verdict(state, table) is _NOT_DONE, table
    for table in (TABLES["unknown-may"], _table(persons, _row(UNKNOWN, None, 3))):
        assert table is not None
        assert _verdict(state, table) is _NOT_DONE, table


def test_row_s2_a_join_keeps_each_inputs_take_in_bound() -> None:
    """ADR-0439 §3:1, §8:2, ADR-0368 §4:1: an input whose message arrived at normal and whose
    link was read at weak when it was taken in keeps that bound when another work takes it
    in: the owner's work at normal falls to weak at the join, and the check reads it as
    the weak work it joined from does, as the built facts read each joined input's senders
    at their take-in level. Nothing of the bound is stored: the joined input's score is the
    message's as it arrived."""
    weak = ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK)
    message = RecordedInputMessage(
        text="and the bins",
        sent_at=AT,
        position=3,
        sender=OWNER_SENDER,
        score=said_score(Say.owner(), Sureness.NORMAL),
    )
    joined = JoinedInput(joined_at=AT, channel=CHAT, messages=(message,), score=message.score)
    started_weak = _hub_chat(weak)
    taking = _hub_chat(OWNER_READ)
    assert taking.work_facts is not None
    assert taking.work_facts.level is Sureness.NORMAL, "the premise"

    taking.take_inputs((joined,), merged=(), reads={(CHAT, 3): weak.link})

    after = taking.work_facts
    assert after is not None
    assert after.level is Sureness.WEAK
    assert _outcomes(taking) == _outcomes(started_weak)
    assert lowest_sureness(taking.joined[0].score, OWNER_PERSON_ID) is Sureness.NORMAL


def test_row_s2_a_join_keeps_the_trigger_s_own_take_in_bound() -> None:
    """ADR-0439 §3:1, §8:2: a work whose trigger arrived at normal and whose sender's link was
    read at weak at take-in starts at weak; when it takes in a joined input of the same person
    arriving and read at normal, it stays at weak, as before the join: the trigger's bound is
    not lost by re-deriving the level from the inputs' scores. Nothing of it is stored."""
    scored = (RecordedMessageScore(position=0, score=said_score(Say.owner(), Sureness.NORMAL)),)
    weak = ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK)
    taking = _hub_chat(weak, message_scores=scored)
    assert taking.work_facts is not None
    assert taking.work_facts.level is Sureness.WEAK, "the premise"
    before = _outcomes(taking)
    message = RecordedInputMessage(
        text="and the bins",
        sent_at=AT,
        position=3,
        sender=OWNER_SENDER,
        score=said_score(Say.owner(), Sureness.NORMAL),
    )
    joined = JoinedInput(joined_at=AT, channel=CHAT, messages=(message,), score=message.score)

    taking.take_inputs((joined,), merged=(), reads={(CHAT, 3): OWNER_READ.link})

    after = taking.work_facts
    assert after is not None
    assert after.level is Sureness.WEAK
    assert _outcomes(taking) == before
    assert lowest_sureness(taking.trigger.score, OWNER_PERSON_ID) is Sureness.NORMAL
