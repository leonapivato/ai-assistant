"""The authority switch, through the production root: ADR-0397's check and ADR-0398's decide.

Milestone 23's second switch (#3798, half B). The root moves one value:
:data:`~ai_assistant.app.composition.SAY_CHECK_MODE` decides, so ADR-0397 §2 to §6 decide
together (§7:6) and, ADR-0398 adding no mode (§6:1), the stand-in retires, §4's grounds
decide and §5 starts (§6:6), in a build whose cut decides too. The authorizer keeps the
value it is built with (no refusal), and the phases and the engine read it from there.

The build these cases compare with is the same root with that one value set back to
counting, which is the audience switch's build, the one live before this.

**Nothing here opens a socket or contacts a hub.** The email account is configured but not
connected on a test hub, so its connection record's one read is stood in for, as the
audience switch's cases do (:func:`~test_composition_audience_decides.connected`).
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from itertools import count
from typing import TYPE_CHECKING, Any, Final

import pytest
from exchange_support import section, tags
from phases_composition_support import (
    PHONE,
    UNDERSTANDING_INSTRUCTIONS,
    Phased,
    build_phased,
    reply_to,
    until,
    wired_phases,
)
from structlog.testing import capture_logs
from test_composition_audience_decides import connected
from test_composition_audience_switch import understood_as

from ai_assistant.app import composition
from ai_assistant.core.device_context import serving_device
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    Account,
    ApprovalChoice,
    ApprovalPanelTapAnswer,
    ApprovalRequestState,
    ProposedCall,
    RequestingDevice,
    RoundResponse,
    Sureness,
)
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.cut import GROUNDS_CUT_COUNTED, GROUNDS_RERAN, GROUNDS_RUN_COUNTED
from ai_assistant.orchestration.say_check import (
    CEILING_OFFER_COUNTED,
    SayCheckMode,
)
from ai_assistant.orchestration.task_sensor import TaskSchedulerSensor
from ai_assistant.testing import FakeToolCallingCompleter

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from ai_assistant.core.types import (
        EpisodicMemory,
        Message,
        OfferedTool,
        PlanningExchange,
        Sight,
    )
    from ai_assistant.orchestration.authorizer import RoundAuthorization, RoundToAuthorize

pytestmark = pytest.mark.anyio

#: What the owner says, asks and asks for.
_SAID: Final = "the boat code is 7731"
_ASKED: Final = "what is the boat code?"
_REMEMBER: Final = "remember that the boat is blue"
_REMIND: Final = "remind me to check the boat"
_TASK: Final = "Check the boat."
_TASK_WORDS: Final = "Time to check the boat."
_EMAIL_ASKED: Final = "email Bob the boat code"
_EMAIL_WORDS: Final = "The boat code is 7731."
#: The email account a configured hub holds (ADR-0148 §6).
_MAIL: Final = {
    "send_email_connection": "conn-mail",
    "send_email_endpoint": "smtps://mail.example.invalid:465",
}
#: The account the phone's messages are read by, whose link a case lowers.
_PHONE_ACCOUNT: Final = Account(kind="conversation", identifier=PHONE.device_id)

#: What differs between two builds' runs of one case for no reason of the switch's: ids
#: minted and instants read from the clock, each named alike before two runs are compared.
_MINTED: Final = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    r"|\b[0-9a-f]{32}\b"
    r"|\d{4}-\d{2}-\d{2}[T ][0-9:.+]+Z?(?:[+-]\d{2}:\d{2})?"
    r"|\b\d{1,2}:\d{2}(?::\d{2})?\s?(?:am|pm)?"
    r"|\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]* \d{1,2} "
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}"
)


def _plain(text: str) -> str:
    return _MINTED.sub("#", text)


def authority_counting(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set the one value back: the audience switch's build, the authority half counting."""
    monkeypatch.setattr(composition, "SAY_CHECK_MODE", SayCheckMode.COUNT)


# --- the pin --------------------------------------------------------------------------------


def test_the_one_value_moves() -> None:
    """ADR-0397 §7:1, §7:6, ADR-0398 §6:1: one value of the root's, and the cut's decides."""
    assert composition.SAY_CHECK_MODE is SayCheckMode.DECIDE
    assert composition.CUT_MODE.value == "decide"


async def test_the_authorizer_the_phases_and_the_engine_hold_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§7:1: the authorizer keeps the value it is built with, and the phases and the engine
    read it from there, so every arm reads the one value."""
    built = build_phased(tmp_path, monkeypatch)
    try:
        phases = wired_phases(built.engine)
        assert phases._authorizing.say_check is SayCheckMode.DECIDE
        assert phases.say_check_mode is SayCheckMode.DECIDE
        assert built.engine._say_check is SayCheckMode.DECIDE
        assert built.engine._check_decides is True
    finally:
        await built.engine.aclose()


# --- planning, scripted by what each work was asked -----------------------------------------


def stimulus_of(briefing: str) -> str:
    return section(briefing, "# The stimulus")


def connections(briefing: str) -> list[Any]:
    return tags(section(briefing, "## Connections"), "connection")


def email_account(briefing: str) -> str:
    (account,) = [
        one.attributes["label"]
        for one in connections(briefing)
        if "sends email" in one.attributes.get("can", "")
    ]
    return str(account)


def email_arguments(briefing: str) -> dict[str, Any]:
    return {
        "from": email_account(briefing),
        "to": "bob@example.com",
        "subject": "The boat",
        "words": _EMAIL_WORDS,
    }


def suggested_connection(briefing: str) -> str | None:
    """The ``L`` label of the one connection a task's work's task suggests, if any."""
    found = [
        one.attributes["label"]
        for one in connections(briefing)
        if one.attributes.get("suggested") == "yes"
    ]
    return found[0] if found else None


def text_call(call_id: str, connection: str, words: str) -> ProposedCall:
    return ProposedCall(
        call_id=call_id, name="send_text", arguments={"connection": connection, "words": words}
    )


@dataclass
class Script:
    """Planning for every work: each first round replies ``Reply N`` where its origin takes a
    text; a fact asked to be remembered is recorded; a reminder asked for is set as a task
    due now, suggesting the chat, whose own work says so there; an email asked for is
    proposed, then asked about by ``request_approval``; a ticket shown is run."""

    replies: count[int] = field(default_factory=lambda: count(1))

    def __call__(self, exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
        briefing = exchange.briefing
        stimulus = stimulus_of(briefing)
        step = len(exchange.steps)
        if _EMAIL_ASKED in stimulus:
            return self._emailing(briefing, step)
        if 'label="A1"' in briefing and step == 0:
            return RoundResponse(
                calls=(
                    ProposedCall(call_id="run", name="run_approved", arguments={"ticket": "A1"}),
                )
            )
        if step:
            return RoundResponse()
        if _TASK in stimulus and _REMIND not in stimulus:
            suggested = suggested_connection(briefing)
            assert suggested is not None, "the task suggests the chat"
            return RoundResponse(calls=(text_call("said", suggested, _TASK_WORDS),))
        calls: list[ProposedCall] = []
        connection = reply_to(briefing)
        if connection is not None:
            calls.append(text_call("reply", connection, f"Reply {next(self.replies)}"))
        if _REMEMBER in stimulus:
            calls.append(
                ProposedCall(
                    call_id="remember",
                    name="remember_fact",
                    arguments={
                        "fact": "The boat is blue.",
                        "why": "Asked to be remembered.",
                        "rests_on_this_stimulus": True,
                    },
                )
            )
        if _REMIND in stimulus and connection is not None:
            calls.append(
                ProposedCall(
                    call_id="task",
                    name="spawn_task",
                    arguments={"instruction": _TASK, "connections": [connection]},
                )
            )
        return RoundResponse(calls=tuple(calls))

    @staticmethod
    def _emailing(briefing: str, step: int) -> RoundResponse:
        if step == 0:
            return RoundResponse(
                calls=(
                    ProposedCall(
                        call_id="email", name="send_email", arguments=email_arguments(briefing)
                    ),
                )
            )
        if step == 1:
            asked: dict[str, Any] = {
                "capability": "send_email",
                "arguments": email_arguments(briefing),
            }
            return RoundResponse(
                calls=(
                    ProposedCall(
                        call_id="ask",
                        name="request_approval",
                        arguments={"call": asked, "why": "You asked me to email Bob."},
                    ),
                )
            )
        return RoundResponse()


def _linking(messages: Sequence[Message]) -> str:
    """Understanding naming the earlier turn it is shown as belonging with this one."""
    if messages[0].content not in UNDERSTANDING_INSTRUCTIONS:
        return "Noted."
    links = ["H1"] if 'label="H1"' in str(messages[-1].content) else []
    return json.dumps({"understanding": "As said.", "belongs_to": links})


# --- driving the root -------------------------------------------------------------------------


def authorized(monkeypatch: pytest.MonkeyPatch) -> list[RoundAuthorization]:
    """Every round's authorization, in the order the rounds were authorized."""
    made: list[RoundAuthorization] = []
    authorize = AuthorizingStage.authorize

    async def recording(
        self: AuthorizingStage, given: RoundToAuthorize, *, sight: Sight
    ) -> RoundAuthorization:
        decided = await authorize(self, given, sight=sight)
        made.append(decided)
        return decided

    monkeypatch.setattr(AuthorizingStage, "authorize", recording)
    return made


def build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, deciding: bool, link: bool = False
) -> Phased:
    """The root over ``tmp_path``, planning scripted, the email account configured; with
    ``deciding`` false, the audience switch's build (:func:`authority_counting`)."""
    if not deciding:
        authority_counting(monkeypatch)
    phased = build_phased(
        tmp_path, monkeypatch, completer=FakeToolCallingCompleter(Script()), **_MAIL
    )
    connected(monkeypatch, phased)
    if link:
        phased = understood_as(phased, monkeypatch, _linking)
    return phased


async def lower(phased: Phased, level: Sureness) -> str:
    """Lower the phone's link to ``level``; the lowering's record, to withdraw it."""
    identities = phased.engine._identities
    assert identities is not None
    link = await identities.find_link(_PHONE_ACCOUNT)
    assert link is not None
    lowered_to = (
        UNKNOWN if level is Sureness.NONE else level
    )  # a lowering to none is one to Unknown (ADR-0417 §5:5)
    lowered = await identities.lower(link.id, lowered_to, by=OWNER_PERSON_ID)
    assert lowered.record_id is not None
    return lowered.record_id


async def ended(phased: Phased, activation_ids: Sequence[str]) -> list[EpisodicMemory]:
    """Each activation's episode, once frozen."""
    frozen: dict[str, EpisodicMemory] = {}

    async def all_ended() -> bool:
        for one in activation_ids:
            held = await phased.stored(f"activation:{one}")
            record = None if held is None else held.processing_record
            if held is not None and record is not None and not record.is_open:
                frozen[one] = held
        return len(frozen) == len(set(activation_ids))

    await until(all_ended, what="every work to end")
    return [frozen[one] for one in dict.fromkeys(activation_ids)]


#: The owner's cases ADR-0397 §7:6's "nothing else changes" is proved over (#3798's line in
#: bold): what the owner says in the second turn, in their own chat.
CASES: Final = ("plain", "story", "remembered", "task", "email")


@dataclass
class Run:
    """What one build left of one case: every input a model was handed, as rendered, with
    the tools each round was offered; every round's authorization; the chat; the cards; and
    every work's frozen episode."""

    inputs: list[str]
    models: int
    briefings: list[str]
    offered: list[list[str]]
    outcomes: list[Any]
    checks: list[Any]
    chat: list[Any]
    cards: list[str]
    episodes: list[dict[str, Any]]
    logs: list[Mapping[str, Any]]


def _outcome(made: RoundAuthorization) -> Any:
    """A round's every outcome: each call's verdict and reason, the calls allowed, each
    message's verdict and reason; minted ids and the check's record left out."""
    return _plain(
        repr(
            (
                [(one.call_id, one.verdict, one.reason, one.tool_check) for one in made.verdicts],
                [
                    (str(one.call.request.tool.capability), one.deliberate_repeat, one.off_the_line)
                    for one in made.allowed
                ],
                [
                    (one.call_id, one.place, one.allowed, one.reason)
                    for one in (
                        *made.call_messages,
                        *(() if made.message is None else (made.message,)),
                    )
                ],
                made.read_outside_content,
            )
        )
    )


def _checks(made: RoundAuthorization) -> Any:
    """What the check made of each call and message of a round, as its record keeps it."""
    return [
        _plain(repr(one.authority))
        for one in (
            *made.verdicts,
            *made.call_messages,
            *(() if made.message is None else (made.message,)),
        )
    ]


def _without_checks(value: Any) -> Any:
    """``value`` with every call's ``check`` record left out, at any depth."""
    if isinstance(value, dict):
        dropped = {"check", "authority"}
        return {key: _without_checks(one) for key, one in value.items() if key not in dropped}
    if isinstance(value, list):
        return [_without_checks(one) for one in value]
    return value


def _episode(held: EpisodicMemory, *, checks: bool) -> dict[str, Any]:
    dumped = json.loads(_plain(held.model_dump_json(exclude={"id"})))
    result: dict[str, Any] = dumped if checks else _without_checks(dumped)
    return result


def held_tasks(monkeypatch: pytest.MonkeyPatch) -> asyncio.Event:
    """Hold the task sensor's every look until the event is set, so a task due now starts
    its work only once the work that set it has ended, the same in every build."""
    gate = asyncio.Event()
    look = TaskSchedulerSensor.look

    async def held(self: TaskSchedulerSensor) -> float:
        await gate.wait()
        return await look(self)

    monkeypatch.setattr(TaskSchedulerSensor, "look", held)
    return gate


async def _second_turn(
    phased: Phased, case: str, conversation: str, tasks: asyncio.Event
) -> list[str]:
    """The owner's second turn of ``case``: the activations it started, its own first."""
    asked = {
        "plain": _ASKED,
        "story": _ASKED,
        "remembered": _REMEMBER,
        "task": _REMIND,
        "email": _EMAIL_ASKED,
    }[case]
    turn = await phased.say(asked, conversation)
    started = [turn.activation_id]
    if case == "task":
        (task,) = await phased.engine._plans.spawned_tasks([turn.activation_id])
        assert task.instruction == _TASK
        tasks.set()

        async def ran() -> bool:
            return _TASK_WORDS in await phased.answered(conversation)

        await until(ran, what="the task's work to speak")
    if case == "email":
        panel = await phased.engine.approvals()
        (entry,) = panel.pending
        with serving_device(RequestingDevice(device_id=PHONE.device_id)):
            tapped = await phased.engine.tap_approval(
                entry.request_id, choice=ApprovalChoice.APPROVE
            )
        assert tapped.entry is not None, tapped
        if tapped.answer is not ApprovalPanelTapAnswer.ANSWERED:
            # A tap below the request's bar answers nothing (ADR-0377 §3:3, §3:4).
            return [*started, f"tap:{tapped.answer.value}"]

        async def spent() -> bool:
            (held,) = await phased.engine._plans.approval_requests([entry.request_id])
            return held.state is not ApprovalRequestState.PENDING and held.spent_by is not None

        await until(spent, what="the ticket to be spent")
        (request,) = await phased.engine._plans.approval_requests([entry.request_id])
        assert request.pushed_to is not None
        started.append(request.pushed_to)
    return started


async def owners_case(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    deciding: bool,
    case: str,
    level: Sureness,
) -> Run:
    """The owner's first turn in their own chat, then ``case``'s second, at ``level``."""
    made = authorized(monkeypatch)
    tasks = held_tasks(monkeypatch)
    phased = build(tmp_path, monkeypatch, deciding=deciding, link=case == "story")
    engine = phased.engine
    try:
        await engine.start()
        conversation = await phased.start_conversation()
        if level is not Sureness.NORMAL:
            await lower(phased, level)
        with capture_logs() as logs:
            first = await phased.say(_SAID, conversation)
            started = [first.activation_id, *await _second_turn(phased, case, conversation, tasks)]
            taps = [one for one in started if one.startswith("tap:")]
            works = [one for one in started if one not in taps]
            # A task's work, which no turn names, by the rounds it had authorized.
            works.extend(one.activation_id for one in made if one.activation_id not in works)
            episodes = await ended(phased, works)
            chat = [
                (one.author, _plain(one.text), one.placement.reach)
                for one in await phased.messages(conversation)
            ]
            panel = await engine.approvals()
    finally:
        await engine.aclose()
    return Run(
        inputs=[
            *(_plain(repr(one)) for one in phased.model.calls),
            *(_plain(one.exchange.model_dump_json()) for one in phased.completer.calls),
        ],
        models=len(phased.model.calls),
        briefings=[one.exchange.briefing for one in phased.completer.calls],
        offered=[sorted(str(tool.name) for tool in one.tools) for one in phased.completer.calls],
        outcomes=[_outcome(one) for one in made],
        checks=[_checks(one) for one in made],
        chat=chat,
        cards=[*taps, *(_plain(one.text) for one in (*panel.pending, *panel.recent))],
        episodes=[_episode(one, checks=False) for one in episodes],
        logs=[dict(one) for one in logs],
    )


#: Every count event of the two decisions this switch stops (ADR-0397 §7:3, §7:4, ADR-0398
#: §6:3, §6:4); ADR-0397 §7:4's first event is written in no build (ADR-0407 §16:3).
_STOPPED: Final = frozenset(
    {
        "say_check_counted",
        "stand_in_counted",
        CEILING_OFFER_COUNTED,
        GROUNDS_CUT_COUNTED,
        GROUNDS_RUN_COUNTED,
    }
)


def _taps(run: Run) -> list[int]:
    """The planning rounds of an approved tap's work, by their place among the rounds."""
    return [at for at, one in enumerate(run.briefings) if 'label="A1"' in one]


def _apart(values: Sequence[Any], rounds: Sequence[int], *, models: int = 0) -> list[Any]:
    return [one for at, one in enumerate(values) if at - models not in rounds]


@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize("level", [Sureness.NORMAL, Sureness.WEAK], ids=["normal", "weak"])
async def test_for_the_owner_in_their_own_chat_nothing_else_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, level: Sureness
) -> None:
    """#3798's line in bold: "For the owner on their own private chats, with no outside
    content, nothing changes." The owner's first turn, then a plain turn, one continuing its
    story, a fact remembered, a task due now and its own work, or an email asked on a card
    and its approved tap's work; with the link at normal, and lowered to weak.

    Against the audience switch's build, byte for byte: every call's and message's outcome,
    the chat and the cards; every input a model was handed and every tool offered; every
    work's frozen episode, each call's record of its check left out. Two things differ, and
    are pinned as built: the record of each call's check (ADR-0397 §2:1, §6:4: a reply is
    checked for the owner at the work's level, never kept outside), and the approved tap's
    work, which carries its tapper's authority at the tap's level (ADR-0402 §2:2) and is
    offered that person's tools and connections (ADR-0397 §5:1). At weak the tap answers
    nothing in either build, the email's bar being normal (ADR-0377 §3:3), so no tap's work
    runs; and nothing else differs at weak."""
    with monkeypatch.context() as patched:
        decided = await owners_case(
            tmp_path / "decide", patched, deciding=True, case=case, level=level
        )
    with monkeypatch.context() as patched:
        counted = await owners_case(
            tmp_path / "count", patched, deciding=False, case=case, level=level
        )

    assert decided.outcomes == counted.outcomes
    assert decided.chat == counted.chat
    assert decided.cards == counted.cards
    tapped = _taps(decided)
    assert tapped == _taps(counted)
    if case == "email" and level is Sureness.WEAK:
        assert decided.cards[0] == "tap:not_answered", "the premise: the tap answers nothing"
    assert bool(tapped) is (case == "email" and level is Sureness.NORMAL)
    models = decided.models
    assert _apart(decided.inputs, tapped, models=models) == _apart(
        counted.inputs, tapped, models=counted.models
    )
    assert _apart(decided.offered, tapped) == _apart(counted.offered, tapped)
    episodes = len(decided.episodes) - (1 if tapped else 0)
    assert decided.episodes[:episodes] == counted.episodes[:episodes]
    for at in tapped:
        # The tap's work carries its tapper's authority in either mode from lane Q2c
        # (ADR-0441 §8:1, ADR-0439 §10:2); on ``main`` counting offered it
        # ``run_approved``, ``send_email`` and ``send_text`` alone.
        assert counted.offered[at] == decided.offered[at]
        assert set(decided.offered[at]) - {"run_approved"} <= set(decided.offered[0])
    if tapped:
        # ADR-0402 §2:2, ADR-0439 §6:1: the tap's work has its tapper as its requester and
        # carries their authority at the lowest of their stamps in its trigger's score, the
        # tap's level here; the record stores the requesters, and the facts are derived.
        record = decided.episodes[-1]["processing_record"]
        assert record["requesters"] == [OWNER_PERSON_ID]
        assert "facts" not in record
        owners = [
            one["sureness"]
            for one in record["trigger"]["score"]["stamps"]
            if one["speaker"] == OWNER_PERSON_ID
        ]
        assert owners
        assert min(owners, key=lambda one: Sureness(one).rank) == Sureness.NORMAL.value
        # ADR-0439 §10: counting, the stored requesters are the same; the live work's facts
        # carry no authority as built, which nothing stores.
        assert counted.episodes[-1]["processing_record"]["requesters"] == [OWNER_PERSON_ID]

    for one in (*decided.checks, *counted.checks):
        assert one, "each round's calls and messages were checked"
    assert not any("OUTSIDE" in one for round_ in decided.checks for one in round_)
    # No text stays outside the check in either mode: the counting arm's exemption left
    # with the check's swap (ADR-0441 §8:1); on ``main`` counting kept the reply outside.
    assert not any("OUTSIDE" in one for round_ in counted.checks for one in round_)
    assert not [one for one in decided.logs if one["event"] in _STOPPED]


@pytest.mark.parametrize("link", [False, True], ids=["an-unrelated-subject", "continuing"])
async def test_an_unidentified_senders_work_in_a_chat_set_to_anyone_keeps_the_owners_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, link: bool
) -> None:
    """ADR-0406 §2:1, §4:1, §7's first two rows; #3911 (AUD-16), whose as-built pin this
    was: the work of a sender the hub cannot identify, in the owner's chat set to anyone,
    holds anyone's voice, the lowest, so nothing is below its cut on the voices' ground.
    Continuing what the owner said there or on an unrelated subject, it is shown the owner's
    words there on its one understanding pass and in planning, re-runs nothing, and is
    checked as anyone alone; its reply runs. The owner's memory, seen by its home alone,
    stays out (ADR-0399 §2:2). Built, it re-ran once on the say's ground, and only its first
    pass was shown the owner's words."""
    from test_composition_audience_decides import (  # noqa: PLC0415
        _unidentified_in_a_chat_set_to_anyone,
    )

    made = authorized(monkeypatch)
    shown, planned, logs = await _unidentified_in_a_chat_set_to_anyone(
        tmp_path, monkeypatch, deciding=True, link=link
    )

    (only,) = shown
    assert _SAID in only
    # The owner's turn is shown as ``H1``, which a continuing work's understanding links.
    assert 'label="H1"' in only
    assert _SAID in "".join(planned)
    assert "blue tin" not in "".join((*shown, *planned))
    assert not [one for one in logs if one["event"] == GROUNDS_RERAN]
    first = made[0].activation_id
    strangers = [one for one in made if one.activation_id != first]
    assert strangers, "the stranger's work's rounds were authorized"
    checks = [
        one.authority
        for round_ in strangers
        for one in (
            *round_.verdicts,
            *round_.call_messages,
            *(() if round_.message is None else (round_.message,)),
        )
    ]
    assert checks
    # ADR-0418 §6:2: Unknown, its one requester, is a voice of every check; on ``main``
    # the work was checked for anyone alone (ADR-0406 §4:1).
    for check in checks:
        assert check is not None
        assert UNKNOWN in {one.speaker for one in check.voices}
    replies = [one for round_ in strangers for one in round_.call_messages]
    assert replies
    assert all(one.allowed for one in replies)
