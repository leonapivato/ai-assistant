"""ADR-0461's rows T1, T2 and T5a (in draft), driven through the production root as composed.

The swap (ADR-0455 §2:3) bounds a work's sight by its starting privacy, so a store bound to
that sight returns only records whose privacy covers it (ADR-0420 §6:3). T1's and T2's cases
assert the reply is sent, and that nothing of the record the store did not return reached
any model or the reply: not its words, its id, its date, a count of it, a label minted for
it, or an error's words. Every model input of the case, every message of every model call
and every planning exchange with the tools it offered, is compared with the same work's in
a hub that never held the record, and must equal it. T5a's case drives the one call found
whose send moves: an email after the look-up returns less.

**Nothing here opens a socket or contacts a hub.**
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from itertools import count
from typing import TYPE_CHECKING, Any, Final

import pytest
from exchange_support import section
from phases_composition_support import PHONE, Phased, build_phased, reply_to
from test_composition_audience_decides import (
    _EMAIL_WORDS,
    _MAIL,
    _email,
    checked_sends,
    connected,
)

from ai_assistant.core.device_context import serving_device
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    SOLE_KIND,
    Account,
    CallKind,
    LinkAct,
    LinkActHow,
    LinkWriteKind,
    PeopleSet,
    ProposedCall,
    RequestingDevice,
    RoundResponse,
    Score,
    Stamp,
    Sureness,
    Viewers,
    converted_viewers,
)
from ai_assistant.orchestration.send_check import SendCheckOutcome
from ai_assistant.testing import FakeToolCallingCompleter
from ai_assistant.testing.memories import memory, said_support
from ai_assistant.testing.scores import NO_ONES_STAMPS, OWNERS_STAMPS

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from ai_assistant.core.types import ApprovalRequest, OfferedTool, PlanningExchange

pytestmark = pytest.mark.anyio

#: The record the store holds, and what the owner asks.
_HELD_ID: Final = "m-held"
_HELD: Final = "The boat code is kept in the blue tin."
#: When the held record's support was said and added: a year nothing else in a case holds,
#: so a trace of the record carried as a date alone is seen.
_SENTINEL: Final = datetime(1999, 3, 7, 11, 22, tzinfo=UTC)
_HELD_WORDS: Final = ("blue tin", _HELD_ID, "1999")
_ASKED: Final = "what is the boat code?"
_EMAIL_ASKED: Final = "email Bob the boat code"
#: The account the phone's messages are read by, which row T3b's case links to an entity.
_PHONE_ACCOUNT: Final = Account(kind="conversation", identifier=PHONE.device_id)


def _looked() -> ProposedCall:
    return ProposedCall(
        call_id="look",
        name="search_memories",
        arguments={"query": "boat code", "looking_for": "the boat code"},
    )


@dataclass
class _Planning:
    """Planning for the asked work: with ``look``, a memory search first; then the reply
    ``Reply N`` into the origin's connection; then nothing."""

    look: bool
    replies: count[int] = field(default_factory=lambda: count(1))

    def __call__(self, exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
        step = len(exchange.steps)
        if self.look and step == 0:
            return RoundResponse(calls=(_looked(),))
        if step != (1 if self.look else 0):
            return RoundResponse()
        connection = reply_to(exchange.briefing)
        assert connection is not None
        words = f"Reply {next(self.replies)}"
        return RoundResponse(
            calls=(
                ProposedCall(
                    call_id="reply",
                    name="send_text",
                    arguments={"connection": connection, "words": words},
                ),
            )
        )


@dataclass
class _Ran:
    """What one build of the case left: the replies, every model input, the mark."""

    answered: list[str]
    understood: list[str]
    planned: list[str]
    looked_up: list[str]
    #: The reach the work's episode was scored at: its mark (ADR-0417 §9).
    reach: PeopleSet

    @property
    def shown(self) -> str:
        return "\n".join([*self.understood, *self.planned, *self.answered])


#: What differs between two builds of one case and says nothing of a record: an id, then a
#: moment, a path. The ids come first, so :func:`_unhashed` strips them alone.
_IDS: Final = (
    re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"),
    re.compile(r"[0-9a-f]{32}"),
)
_VOLATILE: Final = (
    *_IDS,
    re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2}| UTC)?"),
    re.compile(r"(Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day \d{1,2} [A-Z][a-z]+ \d{4}"),
    re.compile(r"\d{1,2}:\d{2}( ?[ap]m)?"),
)


def _steady(text: str) -> str:
    for pattern in _VOLATILE:
        text = pattern.sub("<v>", text)
    return text


def _unhashed(text: str) -> str:
    """``text`` with its ids alone taken out, so a sentinel date in it is still seen."""
    for pattern in _IDS:
        text = pattern.sub("<id>", text)
    return text


async def _run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    starting: PeopleSet | None,
    look: bool,
    held: Score | None,
) -> _Ran:
    """The owner asks the boat code in their chat, its starting viewers set by the owner to
    ``starting`` or at its own level; with ``held``, the store holds a memory of it scored
    so, said and added at the sentinel date."""
    planning = FakeToolCallingCompleter(_Planning(look=look))
    phased: Phased = build_phased(tmp_path, monkeypatch, completer=planning)
    try:
        await phased.engine.start()
        conversation = await phased.start_conversation()
        if starting is not None:
            await phased.engine.set_starting_viewers(
                f"conversation:{conversation}", viewers=converted_viewers(starting)
            )
        if held is not None:
            support = said_support(when=_SENTINEL, added_at=_SENTINEL)
            await phased.memory.add(memory(_HELD_ID, _HELD, support, score=held))
        turn = await phased.say(_ASKED, conversation)
        answered = await phased.answered(conversation)
        episode = await phased.stored(turn.address)
        assert episode is not None
    finally:
        await phased.engine.aclose()
    understood = [
        "\n".join(message.model_dump_json() for message in one.messages)
        for one in phased.model.calls
    ]
    planned = [
        "\n".join(
            (
                one.exchange.model_dump_json(),
                *(json.dumps(tool, default=repr, sort_keys=True) for tool in one.tools),
            )
        )
        for one in planning.calls
    ]
    looked_up = [
        step.model_dump_json()
        for one in planning.calls
        for step in one.exchange.steps
        if any(call.call_id == "look" for call in step.response.calls)
    ]
    return _Ran(answered, understood, planned, looked_up, episode.placement.reach)


async def _with_and_without(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    starting: PeopleSet | None,
    look: bool,
    held: Score,
) -> tuple[_Ran, _Ran]:
    with monkeypatch.context() as patched:
        ran = await _run(tmp_path / "held", patched, starting=starting, look=look, held=held)
    with monkeypatch.context() as patched:
        never = await _run(tmp_path / "never", patched, starting=starting, look=look, held=None)
    return ran, never


def _nothing_of_it_shown(ran: _Ran, never: _Ran) -> None:
    """Nothing of the held record reached a model or the reply: every model input equals
    the same work's in a hub that never held it; its words, id and date appear nowhere."""
    assert ran.understood, "the premise: understanding ran"
    assert ran.planned, "the premise: planning ran"
    for words in _HELD_WORDS:
        assert words not in _unhashed(ran.shown)
    assert [_steady(one) for one in ran.understood] == [_steady(one) for one in never.understood]
    assert [_steady(one) for one in ran.planned] == [_steady(one) for one in never.planned]
    assert ran.answered == never.answered
    assert ran.reach == never.reach, "the record narrowed no mark"


async def test_row_t1_a_send_after_a_look_up_returns_less(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0461's row T1 (in draft): a send after a look-up returns less.

    The owner's chat is set to anyone, so a work there starts at anyone; the store holds a
    memory at the owner alone, which does not cover that bound. Understanding does not
    ask; planning searches memory, then replies. The reply is sent on both trees (driven on
    `main` and on this change): `main`'s check of a reply reads the audience the hub chat's
    kind declares, the owner (``place_acts.audience_of``), which a mark narrowed to the
    owner takes in, so no send moves here; the one that does is row T5a's email. What this
    pins is what the model is shown and the mark. On `main` the search, exempt from the cut
    for a work with a sender, returned the memory to planning and the work's mark narrowed
    to the owner. From this change the store bound to the work's sight returns nothing
    (ADR-0420 §6:3, ADR-0442's row B2): the mark is not narrowed, and the reply is written
    by a pass never shown the memory. Nothing of it reached a model or the reply: the
    search's answer, every planning exchange and every understanding input equal a hub's
    that never held it, and the work's mark is that hub's, anyone.

    The fixture holds no record of the three set-asides that may still carry a count or a
    name of an unheld record through one the work holds (ADR-0456 §3:1, a held memory's
    evidence and track record; ADR-0452 §6:1, a held story's member count and
    ``merged_into``; ADR-0457 §4:7 with ADR-0452 §4:6, the claim's answers): this pins the
    look-up's own route, which carries no entry, count, label, name, date or error's
    words."""
    ran, never = await _with_and_without(
        tmp_path, monkeypatch, starting=PeopleSet.anyone(), look=True, held=OWNERS_STAMPS
    )

    assert ran.answered == ["Reply 1"], "the reply is sent"
    (looked,) = {_steady(one) for one in ran.looked_up}
    assert {_steady(one) for one in never.looked_up} == {looked}, "the search answered as empty"
    assert ran.reach == PeopleSet.anyone()
    _nothing_of_it_shown(ran, never)


@pytest.mark.parametrize("look", [False, True], ids=["recall", "recall-and-search"])
async def test_row_t2_a_send_after_a_first_pass_not_shown_a_record_at_no_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, look: bool
) -> None:
    """ADR-0461's row T2 (in draft): no change against `main`; the row records the case as
    one that cannot occur.

    The owner asks in a sensitive hub chat of theirs, its starting viewers set by the owner
    to the owner alone (ADR-0461 §3:2); the store holds a memory at viewers naming no
    person, which recall, and with ``look`` a memory search, would find for the question.
    Since PI-a the owner's sight holds no stored record at viewers naming no person, with or
    without a ``covers`` bound, so the first pass is shown the same records on both trees
    and the reply is sent on both (`main` driven with a default chat whose providers' group
    is empty, the same privacy; this change driven): the mark stays the owner, and every
    planning exchange and every understanding input equal a hub's that never held the
    memory."""
    ran, never = await _with_and_without(
        tmp_path, monkeypatch, starting=PeopleSet.owner(), look=look, held=NO_ONES_STAMPS
    )

    assert ran.answered == ["Reply 1"], "the reply is sent"
    assert ran.reach == PeopleSet.owner()
    _nothing_of_it_shown(ran, never)


# --- T3b: an entity sender's work -------------------------------------------------------------


@dataclass
class _EntitysPlanning:
    """Planning for the entity's work: a memory search first; then, where the origin takes a
    text, the reply ``Reply N`` into it; then nothing. Unlike :class:`_Planning` it records,
    rather than fails on, an origin that takes no text, so what the tree does is seen."""

    replies: count[int] = field(default_factory=lambda: count(1))
    #: The ``L`` label each reply round found for the origin, ``None`` where it takes no text.
    origins: list[str | None] = field(default_factory=list)

    def __call__(self, exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
        step = len(exchange.steps)
        if step == 0:
            return RoundResponse(calls=(_looked(),))
        if step != 1:
            return RoundResponse()
        connection = reply_to(exchange.briefing)
        self.origins.append(connection)
        if connection is None:
            return RoundResponse()
        words = f"Reply {next(self.replies)}"
        return RoundResponse(
            calls=(
                ProposedCall(
                    call_id="reply",
                    name="send_text",
                    arguments={"connection": connection, "words": words},
                ),
            )
        )


@dataclass
class _EntitysRan:
    """What one build of the entity's case left, beside :class:`_Ran`'s."""

    ran: _Ran
    #: The entity the phone's account was linked to, as the identity store minted it.
    entity: str
    #: The names of the tools each planning round offered, in order.
    offered: list[list[str]]
    #: What the look-up's step told planning, raw (ids kept).
    looked_up_raw: list[str]
    #: What each reply round found for the origin.
    origins: list[str | None]
    #: The capabilities the work's episode records, in order.
    capabilities: list[str]
    #: The senders the work's trigger records, each as its speaker.
    senders: list[str]
    #: What planning was told of the reply, each time a later round was.
    replied: list[str]
    #: The first planning round's stimulus, as its briefing gives it.
    stimulus: str


async def _entitys_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, held: bool
) -> _EntitysRan:
    """An entity's work in the hub chat set to anyone: the phone's account is linked to an
    entity the owner made, by an act of ``command`` as ``link_entity`` records one, before
    the conversation starts (so :meth:`Phased.start_conversation` finds it linked and does
    not link it to the owner); with ``held``, the store holds a memory whose one stamp is
    the entity's, its viewers the entity alone, said and added at the sentinel date."""
    script = _EntitysPlanning()
    planning = FakeToolCallingCompleter(script)
    phased: Phased = build_phased(tmp_path, monkeypatch, completer=planning)
    try:
        await phased.engine.start()
        identities = phased.engine._identities
        assert identities is not None, "the composition root wires the identity store"
        created = await identities.create_entity(by=OWNER_PERSON_ID)
        assert created.kind is LinkWriteKind.WRITTEN, created
        entity = created.record_id
        assert entity is not None
        act = LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID)
        linked = await identities.link(entity, _PHONE_ACCOUNT, act=act)
        assert linked.kind is LinkWriteKind.WRITTEN, linked
        conversation = await phased.start_conversation()
        found = await identities.find_link(_PHONE_ACCOUNT)
        assert found is not None
        assert found.person_id == entity, "the premise: the phone writes as the entity"
        await phased.engine.set_starting_viewers(
            f"conversation:{conversation}", viewers=converted_viewers(PeopleSet.anyone())
        )
        if held:
            score = Score.of(
                Stamp(speaker=entity, viewers=Viewers.named((entity,)), sureness=Sureness.NORMAL)
            )
            support = said_support(when=_SENTINEL, added_at=_SENTINEL)
            await phased.memory.add(memory(_HELD_ID, _HELD, support, score=score))
        # Written from the phone and come through it: a message come through the hub's own
        # machine is read from both links (ADR-0378 §4:3 to §4:5), and the machine's is the
        # owner's, so the two would tie different identities and read as no one.
        with serving_device(RequestingDevice(device_id=PHONE.device_id)):
            turn = await phased.say(_ASKED, conversation)
        answered = await phased.answered(conversation)
        episode = await phased.stored(turn.address)
        assert episode is not None
    finally:
        await phased.engine.aclose()
    understood = [
        "\n".join(message.model_dump_json() for message in one.messages)
        for one in phased.model.calls
    ]
    planned = [
        "\n".join(
            (
                one.exchange.model_dump_json(),
                *(json.dumps(tool, default=repr, sort_keys=True) for tool in one.tools),
            )
        )
        for one in planning.calls
    ]
    looked_up = [
        step.model_dump_json()
        for one in planning.calls
        for step in one.exchange.steps
        if any(call.call_id == "look" for call in step.response.calls)
    ]
    record = episode.processing_record
    return _EntitysRan(
        ran=_Ran(answered, understood, planned, looked_up, episode.placement.reach),
        entity=entity,
        offered=[[tool.name for tool in one.tools] for one in planning.calls],
        looked_up_raw=looked_up,
        origins=script.origins,
        capabilities=[] if record is None else [one.capability for one in record.call_records],
        senders=[] if record is None else [str(one.speaker) for one in record.trigger.senders],
        replied=[
            result.text
            for one in planning.calls
            for step in one.exchange.steps
            for result in step.report.results
            if result.call_id == "reply"
        ],
        stimulus=section(planning.calls[0].exchange.briefing, "# The stimulus"),
    )


def _print_t3b_observations(held: _EntitysRan, never: _EntitysRan) -> None:
    """Print what the tree did with row T3b's case, so a run on any tree shows it (``-s``,
    or pytest's captured output on a failure)."""
    ran = held.ran
    print("T3b: entity sender:", held.entity)
    print("T3b: senders the trigger records:", held.senders)
    print("T3b: the stimulus planning was given:", held.stimulus)
    print("T3b: tools offered per planning round:", held.offered)
    print("T3b: search_memories offered in round 1:", "search_memories" in held.offered[0])
    print("T3b: look-up step(s) told planning:", ran.looked_up)
    print(
        "T3b: the record returned by the look-up:",
        any(words in _unhashed(one) for one in held.looked_up_raw for words in _HELD_WORDS),
    )
    print("T3b: look-up equals the never-held hub's:", ran.looked_up == never.ran.looked_up)
    print("T3b: the work's mark (episode placement reach):", ran.reach)
    print("T3b: the never-held hub's mark:", never.ran.reach)
    print("T3b: reply origin(s) found:", held.origins)
    print("T3b: what planning was told of the reply:", held.replied)
    print("T3b: replies sent:", ran.answered, "never-held:", never.ran.answered)
    print("T3b: calls the episode records:", held.capabilities)
    print(
        "T3b: record words in any model input or the reply:",
        [words for words in _HELD_WORDS if words in _unhashed(ran.shown)],
    )
    print(
        "T3b: understanding inputs equal the never-held hub's:",
        [_steady(one) for one in ran.understood] == [_steady(one) for one in never.ran.understood],
    )
    print(
        "T3b: planning inputs equal the never-held hub's:",
        [_steady(one) for one in ran.planned] == [_steady(one) for one in never.ran.planned],
    )


async def test_row_t3b_an_entity_senders_look_up_in_a_place_wider_than_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0461's row T3b (in draft): an entity sender's work in a place whose starting
    privacy is wider than that entity, whose look-up would find a record at that entity
    alone.

    The phone's account is linked to an entity the owner made (an act of ``command``, as
    ``link_entity`` records one), so the phone's messages are the entity's (ADR-0418 §5:2);
    the hub chat is set to anyone, so the entity's work starts at anyone; the store holds a
    memory whose one stamp is the entity's, its viewers the entity alone. Planning searches
    memory, then replies. The message is written from the phone and comes through it, so
    its sender is read from the phone's link alone (ADR-0378 §4:3).

    On ``main`` (driven, from a checkout of it) the entity's work is offered
    ``search_memories``; its sight is its ``entity`` bound alone (row A3), so the search
    returned the memory to planning, its words and its date; the work's mark narrowed to
    the memory's viewers (``named``), and the reply was refused as reaching beyond it ("this
    work is no person's, so it is not sent"): nothing was sent. From this change the sight
    also carries the ``covers`` bound of its starting privacy, anyone (ADR-0449 §4:1),
    which a record at the entity alone does not cover, so the store bound to it returns
    nothing (ADR-0420 §6:3): the look-up answers as a hub's that never held the memory,
    the mark stays anyone and the reply is sent. Every model input equals that hub's.
    What happens is printed by :func:`_print_t3b_observations` on any tree; the asserts
    are this change's."""
    with monkeypatch.context() as patched:
        held = await _entitys_run(tmp_path / "held", patched, held=True)
    with monkeypatch.context() as patched:
        never = await _entitys_run(tmp_path / "never", patched, held=False)
    _print_t3b_observations(held, never)

    assert "search_memories" in held.offered[0], "the entity's work is offered the look-up"
    assert held.capabilities[:1] == ["search_memories"], "the look-up ran"
    (looked,) = {_steady(one) for one in held.ran.looked_up}
    assert {_steady(one) for one in never.ran.looked_up} == {looked}, "it returned nothing"
    assert held.senders == [held.entity], "the premise: the entity's work"
    assert held.replied == ['{"outcome": "done"}']
    assert held.ran.answered == ["Reply 1"], "the reply is sent"
    assert held.ran.reach == PeopleSet.anyone(), "the mark is kept"
    _nothing_of_it_shown(held.ran, never.ran)


# --- T5a: a call that sends -------------------------------------------------------------------


@dataclass
class _Emailing:
    """Planning for the asked work: a memory search; then the email; then, where the email
    came back needing a yes, ``request_approval`` for it; then nothing."""

    #: What each round after the first was told of the last round's calls.
    told: list[list[dict[str, Any]]] = field(default_factory=list)

    def __call__(self, exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
        step = len(exchange.steps)
        if step:
            self.told.append([json.loads(one.text) for one in exchange.steps[-1].report.results])
        if step == 0:
            return RoundResponse(calls=(_looked(),))
        if step == 1:
            emailed = ProposedCall(
                call_id="email", name="send_email", arguments=_email(exchange.briefing)
            )
            return RoundResponse(calls=(emailed,))
        if step == 2 and "request_approval" in str(self.told[-1][0].get("because", "")):
            asked: dict[str, Any] = {
                "capability": "send_email",
                "arguments": _email(exchange.briefing),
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


@dataclass
class _Emailed:
    """What one build left of the asked work: what each round was told, the requests, what
    the check of a send made of the email, the calls its episode records, its mark."""

    told: list[list[dict[str, Any]]]
    requests: list[ApprovalRequest]
    checked: list[SendCheckOutcome | None]
    capabilities: list[str]
    delivered: list[str]
    #: Every model input of the work, its email's words as the reply, and its mark, as
    #: :func:`_nothing_of_it_shown` compares them with a hub's that never held the memory.
    ran: _Ran


async def _emailed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, lowered: bool, held: bool = True
) -> _Emailed:
    """The owner asks for an email in their chat set to anyone, with ``held`` the store
    holding a memory at the owner alone; with ``lowered``, the email's row is lowered by the
    owner's command to the owner at normal, so the permission table asks no yes of the
    owner's work."""
    checked = checked_sends(monkeypatch)
    script = _Emailing()
    planning = FakeToolCallingCompleter(script)
    phased = build_phased(tmp_path, monkeypatch, completer=planning, **_MAIL)
    opened = connected(monkeypatch, phased)
    try:
        await phased.engine.start()
        if lowered:
            change = await phased.engine.set_default_rows(
                kind=CallKind(capability="send_email", name=SOLE_KIND),
                default_threshold=Sureness.NORMAL,
                unknown_may=False,
            )
            assert change.kind.value == "changed", change
        conversation = await phased.start_conversation()
        await phased.engine.set_starting_viewers(
            f"conversation:{conversation}", viewers=converted_viewers(PeopleSet.anyone())
        )
        if held:
            support = said_support(when=_SENTINEL, added_at=_SENTINEL)
            await phased.memory.add(memory(_HELD_ID, _HELD, support, score=OWNERS_STAMPS))
        turn = await phased.say(_EMAIL_ASKED, conversation)
        panel = await phased.engine.approvals()
        requests = list(
            await phased.engine._plans.approval_requests([one.request_id for one in panel.pending])
        )
        episode = await phased.stored(turn.address)
    finally:
        await phased.engine.aclose()
    assert opened == [], "on a test hub the account holds no credential: nothing is opened"
    assert episode is not None
    record = episode.processing_record
    assert record is not None
    calls = record.call_records
    delivered = [
        one.delivered.words
        for one in calls
        if one.capability == "send_email" and one.delivered is not None
    ]
    understood = [
        "\n".join(message.model_dump_json() for message in one.messages)
        for one in phased.model.calls
    ]
    planned = [
        "\n".join(
            (
                one.exchange.model_dump_json(),
                *(json.dumps(tool, default=repr, sort_keys=True) for tool in one.tools),
            )
        )
        for one in planning.calls
    ]
    looked_up = [
        step.model_dump_json()
        for one in planning.calls
        for step in one.exchange.steps
        if any(call.call_id == "look" for call in step.response.calls)
    ]
    return _Emailed(
        told=script.told,
        requests=requests,
        checked=list(checked),
        capabilities=[one.capability for one in calls],
        delivered=delivered,
        ran=_Ran(delivered, understood, planned, looked_up, episode.placement.reach),
    )


@pytest.mark.parametrize("lowered", [True, False], ids=["row-lowered", "starting-row"])
async def test_row_t5a_an_email_after_a_look_up_returns_less(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lowered: bool
) -> None:
    """ADR-0461's row T5a (in draft): within T1, a call `main` asks about as beyond the mark
    runs where the check passes. The only call found that moves is one through a connection
    that reaches named addresses, ``send_email``, whose audience is anyone; every reply and
    card `main` sends too, its check reading the audience the place's kind declares (T1).

    The owner's chat is set to anyone, the look-up finds nothing of the owner's memory at
    the owner alone (ADR-0420 §6:3), the work's mark stays anyone and the check of a send
    passes the email (driven on this change). `main` is read, not driven: its look-up
    returned the memory, the mark narrowed to the owner and the check found the email beyond
    it (``send_outcome``, ``AuthorizingStage._call_send``).

    - **The email's row lowered by the owner's command** to the owner at normal, so the
      permission table asks no yes: on `main` the email is asked about, as beyond the mark;
      on this change it runs unasked (acting ran it: on a test hub the account holds no
      credential, so the transmission fails and nothing is opened).
    - **At the starting row**, which asks the owner's yes: asked about on both, on `main` as
      beyond the mark as well, on this change for the row alone; one request is written,
      recording the mark, anyone here.

    Nothing of the memory reached a model or the email (second read MIN-4, as row T3b's case
    checks it): every understanding input and every planning exchange, with the tools it
    offered, equals the same work's in a hub that never held the memory, and the memory's
    words, id and date appear in none of them."""
    with monkeypatch.context() as patched:
        ran = await _emailed(tmp_path / "held", patched, lowered=lowered)
    with monkeypatch.context() as patched:
        never = await _emailed(tmp_path / "never", patched, lowered=lowered, held=False)

    looked, emailed, *_ = ran.told
    assert looked == [{"outcome": "done", "result": {"label": "R1", "remembered": "none"}}], (
        "the look-up found nothing"
    )
    _nothing_of_it_shown(ran.ran, never.ran)
    assert ran.ran.reach == PeopleSet.anyone(), "the mark is not narrowed"
    assert ran.checked, "the premise: the check of a send weighed the email"
    assert set(ran.checked) == {SendCheckOutcome.PASSES}
    if lowered:
        (one,) = emailed
        assert "request_approval" not in str(one.get("because", "")), "not asked about"
        assert ran.requests == []
        assert ran.capabilities == ["search_memories", "send_email"]
        assert ran.delivered == [_EMAIL_WORDS], "run unasked"
    else:
        (one,) = emailed
        assert one == {
            "outcome": "refused",
            "because": "it needs approval: ask for it with request_approval",
        }
        (request,) = ran.requests
        assert request.call.tool.capability == "send_email"
        assert request.mark == PeopleSet.anyone()
        assert ran.delivered == [], "not run"
