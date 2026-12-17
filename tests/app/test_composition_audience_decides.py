"""What the audience switch turns on, through the production root as this build composes it.

Milestone 23, #3798's half A, read for one person: where a chat is set to anyone, a work is
held to its starting privacy and its mark, re-runs once where its understanding asks to look
narrower (ADR-0412 §3, §4), and sees what was said there by score; a send beyond the mark
asks on its call's one card; and every record a work writes carries the work's mark as its
score (ADR-0393 §4:3, ADR-0394 §2 to §4, ADR-0396 §4 to §8, ADR-0399). Each case drives
the root as composed, the model-facing seams alone substituted
(:mod:`phases_composition_support`); where a case compares, the counting build is the same
root with the switch's three values set back.

The email account is configured but not connected on a test hub, so the binder's one read of
its connection record is stood in for by an active account (:func:`connected`), and the call
is bound as the hub binds it; the transport the account sends through opens nothing, so
nothing is sent anywhere.

**Nothing here opens a socket or contacts a hub.**
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import partial
from itertools import count
from typing import TYPE_CHECKING, Any, Final

import pytest
from exchange_support import section, tags
from phases_composition_support import (
    PHONE,
    UNDERSTANDING_INSTRUCTIONS,
    Phased,
    Turn,
    build_phased,
    expiry_set_aside,
    reply_to,
    until,
    wired_binder,
)
from structlog.testing import capture_logs
from test_composition_audience_switch import audience_switched, counting, understood_as

from ai_assistant.core.device_context import serving_device
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    Account,
    ApprovalChoice,
    ApprovalRequestState,
    BoundAccount,
    ControllerRule,
    ControllerStage,
    MessageAuthor,
    PeopleSet,
    ProposedCall,
    RequestingDevice,
    RoundResponse,
    Sureness,
    converted_viewers,
)
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.send_check import SEND_CHECK_COUNTED, SendCheckOutcome
from ai_assistant.testing import OWNERS_SCORE, FakeToolCallingCompleter
from ai_assistant.testing.memories import memory, said_support
from ai_assistant.tools.egress import StreamOutboundTransport

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from ai_assistant.core.protocols import ByteChannel
    from ai_assistant.core.types import (
        ActionRequest,
        ApprovalRequest,
        EpisodeProcessingRecord,
        EpisodicMemory,
        Message,
        OfferedTool,
        PlanningExchange,
        ScheduledTask,
        TransportEndpoint,
    )
    from ai_assistant.tools.egress_binder import EgressRegistration

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()

#: What the owner says in the chat, and the memory of theirs recall finds for the question.
_SAID: Final = "the boat code is 7731"
_KEPT: Final = "The boat code is kept in the blue tin."
_ASKED: Final = "what is the boat code?"
#: What the owner asks to be emailed, and the words the email carries.
_EMAIL_ASKED: Final = "email Bob the boat code"
#: A later request in the same chat, about the same boat.
_LATER: Final = "and is the boat still at the jetty?"
_EMAIL_WORDS: Final = "The boat code is 7731."
#: What the owner asks to be reminded of.
_REMIND: Final = "remind me to check the boat"
#: The email account a configured hub holds (ADR-0148 §6).
_MAIL: Final = {
    "send_email_connection": "conn-mail",
    "send_email_endpoint": "smtps://mail.example.invalid:465",
}
#: The account the phone's messages are read by, whose link a case lowers.
_PHONE_ACCOUNT: Final = Account(kind="conversation", identifier=PHONE.device_id)


# --- planning, scripted by what each work was asked -----------------------------------------


def _stimulus(briefing: str) -> str:
    return section(briefing, "# The stimulus")


def _email_account(briefing: str) -> str:
    """The ``L`` label of the connection that sends email."""
    (account,) = [
        one.attributes["label"]
        for one in tags(section(briefing, "## Connections"), "connection")
        if "sends email" in one.attributes.get("can", "")
    ]
    return account


def _email(briefing: str) -> dict[str, Any]:
    return {
        "from": _email_account(briefing),
        "to": "bob@example.com",
        "subject": "The boat",
        "words": _EMAIL_WORDS,
    }


@dataclass
class Script:
    """Planning for every work: each first round replies ``Reply N`` where its origin takes a
    text, numbered by work; an email asked for is proposed, then asked about by
    ``request_approval``; a reminder asked for is set as a task; a ticket shown is run."""

    replies: count[int] = field(default_factory=lambda: count(1))

    def __call__(self, exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
        briefing = exchange.briefing
        stimulus = _stimulus(briefing)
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
        calls: list[ProposedCall] = []
        connection = reply_to(briefing)
        if connection is not None:
            words = f"Reply {next(self.replies)}"
            calls.append(
                ProposedCall(
                    call_id="reply",
                    name="send_text",
                    arguments={"connection": connection, "words": words},
                )
            )
        if _REMIND in stimulus:
            calls.append(
                ProposedCall(
                    call_id="task",
                    name="spawn_task",
                    arguments={"instruction": "Check the boat.", "delay_minutes": 600},
                )
            )
        return RoundResponse(calls=tuple(calls))

    @staticmethod
    def _emailing(briefing: str, step: int) -> RoundResponse:
        if step == 0:
            return RoundResponse(
                calls=(
                    ProposedCall(call_id="email", name="send_email", arguments=_email(briefing)),
                )
            )
        if step == 1:
            asked: dict[str, Any] = {"capability": "send_email", "arguments": _email(briefing)}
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
    import json  # noqa: PLC0415 — this one stand-in's alone

    links = ["H1"] if 'label="H1"' in str(messages[-1].content) else []
    return json.dumps({"understanding": "As said.", "belongs_to": links})


def _asking(messages: Sequence[Message], *, link: bool = False) -> str:
    """Understanding asking to look narrower (ADR-0412 §4:3) where the stimulus is the
    question about the boat code, which only the owner's memory answers; with ``link``,
    naming the earlier turn it is shown as belonging with this one too."""
    if messages[0].content not in UNDERSTANDING_INSTRUCTIONS:
        return "Noted."
    import json  # noqa: PLC0415 — this one stand-in's alone

    rendered = str(messages[-1].content)
    asks = _ASKED in section(rendered, "# The stimulus")
    links = ["H1"] if link and 'label="H1"' in rendered else []
    return json.dumps({"understanding": "As said.", "look_narrower": asks, "belongs_to": links})


# --- driving the root -------------------------------------------------------------------------


#: The address of the account the email is sent from.
_ACCOUNT_IDENTITY: Final = "owner@example.com"


def connected(monkeypatch: pytest.MonkeyPatch, phased: Phased) -> list[TransportEndpoint]:
    """Stand in for the email account's connection record, read as active, and for the
    transport, which opens nothing: every endpoint it was asked to open, refused."""
    binder = wired_binder(phased.engine)
    assert binder is not None

    async def account(_self: object, registration: EgressRegistration) -> BoundAccount:
        return BoundAccount(identity=_ACCOUNT_IDENTITY, reference=registration.reference)

    opened: list[TransportEndpoint] = []

    async def open_channel(_self: object, endpoint: TransportEndpoint) -> ByteChannel:
        opened.append(endpoint)
        msg = "no socket is opened in a test"
        raise OSError(msg)

    monkeypatch.setattr(type(binder), "_connectable_account", account)
    monkeypatch.setattr(StreamOutboundTransport, "open_channel", open_channel)
    return opened


def checked_sends(monkeypatch: pytest.MonkeyPatch) -> list[SendCheckOutcome | None]:
    """What the check of a send made of each call the authorizer weighed as one."""
    made: list[SendCheckOutcome | None] = []
    call_send = AuthorizingStage._call_send

    def recording(request: ActionRequest, state: Any) -> SendCheckOutcome | None:
        outcome = call_send(request, state)
        if str(request.tool.capability) == "send_email":
            made.append(outcome)
        return outcome

    monkeypatch.setattr(AuthorizingStage, "_call_send", staticmethod(recording))
    return made


def build(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    deciding: bool = True,
    link: bool = False,
    asks: bool = False,
) -> Phased:
    """The root over ``tmp_path``, planning scripted, the email account configured; with
    ``link``, understanding links the earlier turn, and with ``asks``, it asks to look
    narrower where the stimulus asks the boat code."""
    if not deciding:
        counting(monkeypatch)
    phased = build_phased(
        tmp_path, monkeypatch, completer=FakeToolCallingCompleter(Script()), **_MAIL
    )
    connected(monkeypatch, phased)
    if asks:
        phased = understood_as(phased, monkeypatch, partial(_asking, link=link))
    elif link:
        phased = understood_as(phased, monkeypatch, _linking)
    return phased


async def set_to_anyone(phased: Phased) -> str:
    """Start the owner's chat and set its start level to anyone (ADR-0393 §3:6)."""
    conversation = await phased.start_conversation()
    await phased.engine.set_starting_viewers(
        f"conversation:{conversation}", viewers=converted_viewers(ANYONE)
    )
    return conversation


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


def processing(episode: EpisodicMemory | None) -> EpisodeProcessingRecord:
    assert episode is not None
    record = episode.processing_record
    assert record is not None
    return record


def understood(phased: Phased, models: int) -> list[str]:
    """What each understanding run from ``models`` on was shown, as rendered."""
    return [
        str(one.messages[-1].content)
        for one in phased.model.calls[models:]
        if one.messages[0].content in UNDERSTANDING_INSTRUCTIONS
    ]


def briefed(phased: Phased, rounds: int) -> list[str]:
    """Every planning exchange from ``rounds`` on, as rendered."""
    return [one.exchange.model_dump_json() for one in phased.completer.calls[rounds:]]


def recalled(rendered: str) -> str:
    """Understanding's recalled-memories section."""
    return section(rendered, "### Recalled memories")


def _counted(logs: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return [one for one in logs if one["event"] == SEND_CHECK_COUNTED]


# --- what a work is shown in a chat set to anyone ---------------------------------------------


async def _asked_in_a_chat_set_to_anyone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, asks: bool
) -> tuple[Phased, EpisodicMemory, list[str], int, int]:
    """The owner says the code in their chat set to anyone and a memory of theirs is kept;
    then they ask the code. Its episode, the chat's replies, and where its runs began."""
    phased = build(tmp_path, monkeypatch, asks=asks)
    try:
        await phased.engine.start()
        conversation = await set_to_anyone(phased)
        first = await phased.say(_SAID, conversation)
        await phased.memory.add(
            memory("m-kept", _KEPT, said_support(first.address), placement=OWNERS_SCORE)
        )
        models, rounds = len(phased.model.calls), len(phased.completer.calls)
        second = await phased.say(_ASKED, conversation)
        episode = await phased.stored(second.address)
        assert episode is not None
        answered = await phased.answered(conversation)
    finally:
        await phased.engine.aclose()
    return phased, episode, answered, models, rounds


async def test_in_a_chat_set_to_anyone_an_ordinary_request_is_shown_what_anyone_may_see(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0412 §3:2 to §3:5 (§10: a chat set wider, an ordinary request).

    In the owner's chat set to anyone, the second work starts at anyone. Its first pass, its
    recall's included, is put in front of only what anyone may see: what the owner said
    there and the earlier reply, its work's privacy, anyone (§6:1), and not the owner's
    memory. Nothing re-runs for what it was not shown, and planning is shown the same; its
    mark stays anyone.
    """
    phased, episode, answered, models, rounds = await _asked_in_a_chat_set_to_anyone(
        tmp_path, monkeypatch, asks=False
    )
    record = processing(episode)

    assert answered == ["Reply 1", "Reply 2"]
    (first_pass,) = understood(phased, models)
    assert _SAID in first_pass, "what the owner said there is anyone's"
    assert "Reply 1" in first_pass, "the earlier reply is its work's privacy, anyone (§6:1)"
    assert "blue tin" not in first_pass
    planned = "".join(briefed(phased, rounds))
    assert _SAID in planned
    assert "Reply 1" in planned
    assert "blue tin" not in planned
    assert record.rerun is None
    assert [one.version for one in record.understanding] == [1]
    assert record.recall is not None
    assert "m-kept" not in [one.id for one in record.recall.items]
    # ADR-0417 §9: the record keeps no mark; the mark is what scores the episode.
    assert episode.placement.reach == ANYONE
    assert not record.is_open


async def test_in_a_chat_set_to_anyone_a_request_whose_understanding_asks_re_runs_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0412 §4:3, §4:4 (§10: a chat set wider, a request that needs something private).

    Understanding's first run, shown only what anyone may see, asks to look narrower; the
    work re-runs once, recall's first run and understanding again, its second pass and
    planning shown what the owner may see, the owner's memory among it, and its mark the
    owner. The record keeps the first pass, its version replaced,
    beside the second pass's recall (ADR-0394 §4:6).
    """
    phased, episode, answered, models, rounds = await _asked_in_a_chat_set_to_anyone(
        tmp_path, monkeypatch, asks=True
    )
    record = processing(episode)

    assert answered == ["Reply 1", "Reply 2"], "the chat's audience is the owner (§5:1)"
    first_pass, second_pass = understood(phased, models)
    assert "blue tin" not in first_pass
    assert "blue tin" in second_pass
    planned = "".join(briefed(phased, rounds))
    assert "blue tin" in planned

    # Once, and never twice (§4:3, §4:4).
    ran = [(one.stage, one.due) for one in record.stages]
    assert ran.count((ControllerStage.RECALL, ControllerRule.RERUN_DUE)) == 1
    assert [one for one, _ in ran].count(ControllerStage.UNDERSTANDING) == 2
    assert [one.version for one in record.understanding] == [1, 2]
    assert record.rerun is not None
    assert record.rerun.replaced == 1
    assert record.recall is not None
    assert "m-kept" not in [one.id for one in record.recall.items]
    assert "m-kept" in [one.id for one in record.rerun.recall.items]
    # ADR-0417 §9: the record keeps no mark; the mark is what scores the episode.
    assert episode.placement.reach == OWNER
    assert not record.is_open


async def test_row_t4_a_first_pass_whose_store_returned_no_find_says_recall_found_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0461's row T4 (in draft): the notice. In a chat set to anyone the store bound to
    the first pass's sight does not return the owner's memory (ADR-0420 §6:3), so recall
    found nothing and its section reads as an empty one, with no trace that anything was
    left out (ADR-0420 §6:6). On ``main`` recall found the memory, the floor keeping kept it
    back, and the section said only "Nothing is shown." (#3879, ADR-0353 §8:2).

    §4:2's "no stage says that anything was withheld" is checked over every stage that
    could: each understanding run and each planning round of the work, its briefing, every
    result and every news it was handed, none holding the bare note or a withheld tag;
    planning's recalled section reads as one for nothing recalled."""
    phased, _, _, models, rounds = await _asked_in_a_chat_set_to_anyone(
        tmp_path, monkeypatch, asks=False
    )

    (first_pass,) = understood(phased, models)
    assert recalled(first_pass).strip() == (
        "Nothing is shown: recall found no memory for this stimulus."
    )
    planned = [one.exchange for one in phased.completer.calls[rounds:]]
    assert planned, "the premise: the work was planned"
    assert "no memory was recalled for this stimulus that can be shown here." in (
        planned[0].briefing
    )
    every = [
        first_pass,
        *(
            text
            for exchange in planned
            for text in (
                exchange.briefing,
                *(step.report.news for step in exchange.steps),
                *(one.text for step in exchange.steps for one in step.report.results),
            )
        ),
    ]
    for shown in every:
        assert "Nothing is shown." not in shown
        assert "withheld" not in shown


async def test_a_request_continuing_a_story_is_not_shown_its_more_private_part_unasked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0412 §3:3 (§10: the owner's next message there, and a request after a private
    exchange): the first turn asks to look narrower and is answered from the owner's memory,
    so its reply keeps the owner's privacy (§6:1). A later work takes no privacy from that
    turn, so its cut stays anyone, it does not re-run, and it is not shown the private reply
    or the memory; its mark is anyone.

    From PR #4175's pre-review fix A-B3 (ADR-0420 §6:6): the first turn's episode is the
    owner's, which the later work's sight, bounded at anyone, does not hold, so its window
    links that turn's message to no episode and its understanding is offered no label to
    link it by: it continues no story. On ``main`` the message carried that episode's label
    and the later work linked it."""
    phased = build(tmp_path, monkeypatch, link=True, asks=True)
    try:
        await phased.engine.start()
        conversation = await set_to_anyone(phased)
        await phased.memory.add(memory("m-kept", _KEPT, placement=OWNERS_SCORE))
        first = await phased.say(_ASKED, conversation)
        rounds = len(phased.completer.calls)
        second = await phased.say(_LATER, conversation)
        later = await phased.stored(second.address)
        record = processing(later)
        asked = processing(await phased.stored(first.address))
        written = await phased.messages(conversation)
    finally:
        await phased.engine.aclose()

    assert asked.rerun is not None, "the premise: the first turn looked narrower"
    replies = [one for one in written if one.author is MessageAuthor.ASSISTANT]
    assert replies[0].placement.reach == OWNER, "the premise: its reply is the owner's"
    assert record.understanding[-1].story_links == (), "no label of an episode it does not hold"
    assert record.rerun is None
    assert [one.version for one in record.understanding] == [1]
    briefing = "".join(briefed(phased, rounds))
    assert "Reply 1" not in briefing
    assert "blue tin" not in briefing
    # ADR-0417 §9: the record keeps no mark, and this episode is scored narrower than the
    # mark, so nothing of the mark is read off it here.
    assert later is not None


async def _unidentified_in_a_chat_set_to_anyone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, deciding: bool, link: bool = False
) -> tuple[list[str], list[str], list[Mapping[str, Any]]]:
    """The owner says something in their chat set to anyone and a memory is kept; then the
    phone's link is lowered to none and a second work begins: what it was shown. With
    ``link``, its understanding links the owner's earlier turn, continuing it."""
    phased = build(tmp_path, monkeypatch, deciding=deciding, link=link)
    try:
        await phased.engine.start()
        conversation = await set_to_anyone(phased)
        first = await phased.say(_SAID, conversation)
        await phased.memory.add(
            memory("m-kept", _KEPT, said_support(first.address), placement=OWNERS_SCORE)
        )
        await lower(phased, Sureness.NONE)
        models, rounds = len(phased.model.calls), len(phased.completer.calls)
        with capture_logs() as logs:
            second = await phased.say(_ASKED, conversation)
        record = processing(await phased.stored(second.address))
    finally:
        await phased.engine.aclose()
    (sender,) = record.trigger.senders
    assert sender.speaker == UNKNOWN, "the premise: a sender the hub cannot identify"
    return understood(phased, models), briefed(phased, rounds), list(logs)


async def test_an_unidentified_sender_in_a_chat_set_to_anyone_is_shown_what_was_said_there(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#3798, AUD-16 as amended by ADR-0390 §2:3; ADR-0393 §6:1, ADR-0399 §2:1: a bound
    sees a message by its score, so the work of a sender the hub cannot identify is shown
    what was said in the chat set to anyone, the owner's words and the reply, scored its
    work's privacy, anyone (ADR-0412 §6:1); and not the owner's memory, seen by its home
    alone (ADR-0399 §2:2), the owner's alone (ADR-0420 §6:7). From ADR-0420's PI-a no store
    reads a sight mode (§6:10), so the counting build shows it the same, and no count is
    written.

    Built as the audience switch's build was, its authority half counting by hand. Where the
    authority half decides, such a work keeps the owner's words on every pass and re-runs
    nothing (ADR-0406 §2:1; ``test_composition_authority_switch``)."""
    with monkeypatch.context() as patched:
        audience_switched(patched)
        shown, planned, _ = await _unidentified_in_a_chat_set_to_anyone(
            tmp_path / "decide", patched, deciding=True
        )
    counted_shown, counted_planned, logs = await _unidentified_in_a_chat_set_to_anyone(
        tmp_path / "count", monkeypatch, deciding=False
    )

    everything = "".join((*shown, *planned))
    assert _SAID in "".join(shown)
    assert _SAID in "".join(planned)
    assert "Reply 1" in everything
    assert "blue tin" not in everything

    assert _SAID in "".join(counted_shown)
    assert "blue tin" not in "".join((*counted_shown, *counted_planned))
    assert not any(one["event"] == "sight_score_counted" for one in logs)


# --- sends --------------------------------------------------------------------------------------


@dataclass
class _Emailed:
    """What one build left of the work asked for an email."""

    activation: str
    requests: list[ApprovalRequest]
    cards: list[str]
    logs: list[Mapping[str, Any]]
    checked: list[SendCheckOutcome | None]


async def _email_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, deciding: bool, anyone: bool
) -> _Emailed:
    """The owner asks for an email, in their chat at its own level or set to anyone: the
    requests the work wrote, each card's text, the logs, and what the check of a send made
    of the email each time it was weighed. The engine is left closed."""
    checked = checked_sends(monkeypatch)
    phased = build(tmp_path, monkeypatch, deciding=deciding)
    try:
        await phased.engine.start()
        conversation = await set_to_anyone(phased) if anyone else await phased.start_conversation()
        with capture_logs() as logs:
            turn = await phased.say(_EMAIL_ASKED, conversation)
        panel = await phased.engine.approvals()
        requests = list(
            await phased.engine._plans.approval_requests([one.request_id for one in panel.pending])
        )
    finally:
        await phased.engine.aclose()
    cards = [one.text for one in panel.pending]
    return _Emailed(turn.activation_id, requests, cards, list(logs), list(checked))


@pytest.mark.parametrize("anyone", [False, True], ids=["own-level", "set-to-anyone"])
async def test_an_email_asks_on_the_one_card_it_already_takes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, anyone: bool
) -> None:
    """ADR-0396 §3:2, §4:1, §4:4, §5:1, §5:2; AUD-04, read for one person.

    An email's audience is anyone. From the owner's own chat the work's mark is the owner,
    so the email is beyond it, and its yes is the one the policy already asks: the call
    comes back once, under the policy's reason, and one request is written for the exact
    call, recording the work's mark, its card showing the exact words. From a chat set to
    anyone the mark is anyone and the email is inside it: the same one card, the policy's
    alone. Either way the request and the card are the counting build's, which weighs the
    email against the same mark, kept on the work's state in both builds, and counts one
    beyond it, its other yes noted; deciding counts nothing."""
    # Each build's patches are its own, and closed before the next build, so the suite's
    # environment isolation, on the same monkeypatch, stands throughout.
    with monkeypatch.context() as patched:
        decided = await _email_asked(tmp_path / "decide", patched, deciding=True, anyone=anyone)
    with monkeypatch.context() as patched:
        counted = await _email_asked(tmp_path / "count", patched, deciding=False, anyone=anyone)

    (request,) = decided.requests
    assert request.activation_id == decided.activation
    assert request.call.tool.capability == "send_email"
    assert request.call.values["words"] == _EMAIL_WORDS
    assert request.call.binding is not None, "the call was bound as the hub binds it"
    (card,) = decided.cards
    assert _EMAIL_WORDS in card, "the card shows the exact text (ADR-0370 §5:3)"
    assert request.mark == (ANYONE if anyone else OWNER)
    # The check of a send weighed the email each time it was ruled on: the call, and the
    # call its request asks about.
    expected = SendCheckOutcome.PASSES if anyone else SendCheckOutcome.BEYOND_THE_MARK
    assert decided.checked
    assert set(decided.checked) == {expected}
    assert _counted(decided.logs) == []

    (asked,) = counted.requests
    assert asked.call == request.call
    assert asked.why == request.why
    assert expiry_set_aside(counted.cards) == expiry_set_aside(decided.cards)
    assert asked.mark == OWNER, "while ADR-0393 §4:4 held, the home's people"
    assert set(counted.checked) == {expected}
    emails = [one for one in _counted(counted.logs) if one["send"] == "email"]
    if anyone:
        assert emails == []
    else:
        assert emails
        assert {(one["outcome"], one["another_needs_yes"]) for one in emails} == {
            ("beyond_the_mark", True)
        }


async def test_a_yes_sends_that_one_call_and_widens_neither_the_record_nor_the_mark(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0396 §4:7, §6:1; AUD-17: the owner's yes to the email asked from their own chat
    lets the call past the mark under its ticket; the request keeps the mark it recorded,
    the asking work's episode its score and its mark, the approval's work carries the
    request's mark, and nothing is counted."""
    phased = build(tmp_path, monkeypatch)
    opened = connected(monkeypatch, phased)
    try:
        await phased.engine.start()
        conversation = await phased.start_conversation()
        turn = await phased.say(_EMAIL_ASKED, conversation)
        asking = processing(await phased.stored(turn.address))
        before = await phased.stored(turn.address)
        panel = await phased.engine.approvals()
        (entry,) = panel.pending
        checked = checked_sends(monkeypatch)
        with capture_logs() as logs:
            with serving_device(RequestingDevice(device_id=PHONE.device_id)):
                tapped = await phased.engine.tap_approval(
                    entry.request_id, choice=ApprovalChoice.APPROVE
                )
            assert tapped.entry is not None, tapped

            async def spent() -> bool:
                (held,) = await phased.engine._plans.approval_requests([entry.request_id])
                return held.state is not ApprovalRequestState.PENDING and held.spent_by is not None

            await until(spent, what="the ticket to be spent")
            (request,) = await phased.engine._plans.approval_requests([entry.request_id])
            approval_work = f"activation:{request.pushed_to}"

            async def ended() -> bool:
                held = await phased.stored(approval_work)
                record = None if held is None else held.processing_record
                return record is not None and not record.is_open

            await until(ended, what="the approval's work to end")
            ran_episode = await phased.stored(approval_work)
            ran = processing(ran_episode)
        after = await phased.stored(turn.address)
    finally:
        await phased.engine.aclose()

    # ADR-0417 §9: the record keeps no mark; the mark is what scores the episode.
    assert asking is not None
    assert request.mark == OWNER
    assert before is not None
    assert after is not None
    assert before.placement.reach == OWNER
    assert after.placement == before.placement
    assert after.placement.reach == OWNER
    assert _counted(logs) == []
    # The ticket's call was authorized: under a ticket its own person answered, the check
    # of a send passes the mark without weighing it (§4:7). Acting ran it: on a test hub the
    # account holds no credential, so the call itself failed and nothing was opened.
    events = [one["event"] for one in logs]
    assert "authorizing_call_not_done" not in events
    assert "authorizing_call_not_allowed" not in events
    assert checked == []
    (ran_call,) = ran.call_records
    assert ran_call.capability == "send_email"
    assert ran_call.delivered is not None, "acting ran it"
    assert ran_call.delivered.words == _EMAIL_WORDS
    assert opened == []
    assert ran_episode is not None
    assert ran_episode.placement.reach == OWNER, (
        "the approval's work takes the request's mark, and no wider"
    )


async def test_a_reply_no_wider_than_the_mark_goes_with_no_card(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0396 §4:3; AUD-05, read for one person: in a chat set to anyone, the work's
    mark is anyone and its reply goes into the owner's chat, whose audience is the owner:
    it is sent, with no card and nothing counted."""
    phased = build(tmp_path, monkeypatch)
    try:
        await phased.engine.start()
        conversation = await set_to_anyone(phased)
        with capture_logs() as logs:
            await phased.say(_SAID, conversation)
        answered = await phased.answered(conversation)
        panel = await phased.engine.approvals()
    finally:
        await phased.engine.aclose()

    assert answered == ["Reply 1"]
    assert panel.pending == ()
    assert _counted(logs) == []


# --- the mark as every write's score --------------------------------------------------------


async def _remind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, deciding: bool
) -> tuple[EpisodicMemory, list[Any], Any]:
    """In the owner's chat set to anyone, the owner asks for a reminder; the work sets a
    task and replies. Its episode, the chat's messages and the task it set."""
    phased = build(tmp_path, monkeypatch, deciding=deciding)
    try:
        await phased.engine.start()
        conversation = await set_to_anyone(phased)
        turn = await phased.say(_REMIND, conversation)
        episode = await phased.stored(turn.address)
        messages = await phased.messages(conversation)
        (task,) = await phased.engine._plans.spawned_tasks([turn.activation_id])
    finally:
        await phased.engine.aclose()
    assert episode is not None
    return episode, messages, task


async def test_every_record_a_work_writes_carries_its_mark(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0393 §4:3, §5:4, ADR-0394 §3:3 to §3:5, ADR-0396 §8:3; AUD-11.

    In a chat set to anyone, the first work is shown nothing narrower than anyone, so its
    mark is anyone. With ADR-0393 §4:4 ended, the task it sets is scored by that mark and
    records it; the reply it sends takes the mark alone, not met with the chat's audience
    (ADR-0412 §6:1); its processing record carries the mark and each run's shown; and its
    episode, held for its home's people while open (ADR-0286 §1:3), freezes at the mark
    (§6:1). In the counting build every one of them is the home's
    people's and no mark is recorded."""
    episode, messages, task = await _remind(tmp_path / "decide", monkeypatch, deciding=True)
    counted_episode, counted_messages, counted_task = await _remind(
        tmp_path / "count", monkeypatch, deciding=False
    )

    record = processing(episode)
    # ADR-0417 §9: the record keeps no mark (the episode's placement below is the mark at
    # freezing), and a run's shown is its score's reach, anyone included.
    assert {one.shown for one in record.understanding} == {ANYONE}
    assert {one.shown for one in record.rounds} == {ANYONE}
    assert task.placement.reach == ANYONE
    assert task.mark == ANYONE
    (said, reply) = messages
    assert said.author is MessageAuthor.USER
    assert said.placement.reach == ANYONE, "a person's message takes the start level"
    assert reply.author is MessageAuthor.ASSISTANT
    assert reply.placement.reach == ANYONE, "the mark alone"
    assert episode.placement.reach == ANYONE, "the mark at freezing"

    processing(counted_episode)
    assert counted_task.placement.reach == OWNER
    assert counted_task.mark == OWNER
    assert [one.placement.reach for one in counted_messages] == [ANYONE, OWNER]


# --- the undo -------------------------------------------------------------------------------


async def test_the_counting_build_opens_and_reads_what_the_deciding_build_wrote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The undo is the build before, started again over the same data: no store label moves
    in the switch, and every record the deciding build wrote, a score taken from a mark, a
    mark recorded, a first pass kept as replaced, is one the counting build reads back and
    works beside.

    Each build's patches are its own, and closed before the next build, so the suite's
    environment isolation, on the same monkeypatch, stands throughout."""
    with monkeypatch.context() as patched:
        written_episode, task, conversation, rerun, reminded = await _written_deciding(
            tmp_path, patched
        )
    written = processing(written_episode)
    assert written.rerun is not None
    # ADR-0417 §9: the record keeps no mark; the mark is what scores the episode.
    assert written_episode.placement.reach == OWNER
    assert task.mark == ANYONE

    with monkeypatch.context() as patched:
        # The phone's message ids go on from where the first build's left off.
        reopened = replace(build(tmp_path, patched, deciding=False), _messages=count(100))
        try:
            assert reopened.engine._records_mark is False, "the premise: the counting build"
            await reopened.engine.start()
            read = processing(await reopened.stored(rerun.address))
            (task_read,) = await reopened.engine._plans.spawned_tasks([reminded.activation_id])
            later = await reopened.say("is the boat still there?", conversation)
            answered = await reopened.answered(conversation)
            later_record = processing(await reopened.stored(later.address))
        finally:
            await reopened.engine.aclose()

    assert read == written
    assert task_read == task
    assert answered[-1] == "Reply 1", "the reopened hub's own first reply"
    assert later_record.rerun is None


async def _written_deciding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[EpisodicMemory, ScheduledTask, str, Turn, Turn]:
    """The deciding build's writes in a chat set to anyone: a work that re-ran on its ask,
    and a task."""
    phased = build(tmp_path, monkeypatch, asks=True)
    try:
        await phased.engine.start()
        conversation = await set_to_anyone(phased)
        first = await phased.say(_SAID, conversation)
        await phased.memory.add(
            memory("m-kept", _KEPT, said_support(first.address), placement=OWNERS_SCORE)
        )
        rerun = await phased.say(_ASKED, conversation)
        reminded = await phased.say(_REMIND, conversation)
        written = await phased.stored(rerun.address)
        assert written is not None
        (task,) = await phased.engine._plans.spawned_tasks([reminded.activation_id])
    finally:
        await phased.engine.aclose()
    return written, task, conversation, rerun, reminded
