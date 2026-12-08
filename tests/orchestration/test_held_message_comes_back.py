"""ADR-0412's rule 3 through the phases: a held message comes back, and planning is told.

A work writes into a place only where its privacy covers that place's audience (§5:1). End
to end over the engine and the phases, the check of a send deciding and a scripted planner,
with the audience of one place built directly as the group's (the owner and a friend), since
no place shared with another person exists yet (§1:2):

- **the guard** (§12's last paragraph): in the owner's own chat, at its default privacy and
  set wider, nothing is held, no further round runs, no line is in front of planning, and
  *couldn't finish* is written as before;
- **a ``send_text`` held** (§5:2, §5:3): it comes back with its reason and a further round
  runs; a text into the person's own place then goes with no card; a planner that keeps
  writing there ends at the round limit; and nothing is written into the wide place on the
  work's behalf, *couldn't finish* included (§5:4);
- **the line** (§4:6): in front of every later round for a place the work's privacy no
  longer covers, for no other, carrying no voice, and absent before;
- **"let me check"** (§5's prose): written before the work narrows, it is sent;
- **the round's own message** (§5:3): no production round writes one (ADR-0356 §7:3), so a
  planning double hands one in; held, it comes back and a further round is due;
- **the card** (§5:2, ADR-0408): a ``send_text`` into a wide place asks where a card can
  name the place, and is not sent, saying why, where it cannot (#3918).
"""

from __future__ import annotations

import functools
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final

import pytest
from exchange_support import reported, says, text_call
from phases_support import (
    chat_turn,
    open_conversation,
    owners_things,
    phases_harness,
    processing,
    written,
)
from test_authorizer_send_check import _CHAT, _Hub, _messages

from ai_assistant.core.types import (
    ActionRequest,
    ControllerRule,
    MessageAuthor,
    PeopleSet,
    PermissionDecision,
    PermissionOutcome,
    PermissionRuling,
    PlanningRound,
    ProcessingStatus,
    ProposedCall,
    RoundResponse,
    converted_viewers,
    reach_score,
)
from ai_assistant.orchestration import authorizer
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.chat import couldnt_finish_text
from ai_assistant.orchestration.cut import RAW_RESULT_CLASS, ResultClass
from ai_assistant.orchestration.planning import PlannedRound
from ai_assistant.orchestration.send_check import SendCheckMode
from ai_assistant.testing import FakePlaceSettingsStore, FakeToolCallingCompleter

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from test_engine import Harness

    from ai_assistant.core.types import EpisodicMemory, OfferedTool, PlanningExchange
    from ai_assistant.orchestration.planning import PlanningInputs

pytestmark = pytest.mark.anyio

_AT: Final = datetime(2026, 7, 23, 9, 0, tzinfo=UTC)
OWNER: Final = PeopleSet.owner()
ANYONE: Final = PeopleSet.anyone()
#: A place's audience naming another person beside the owner.
GROUP: Final = PeopleSet.named(people=("owner", "friend"))

#: The words of §4:6's line, for a place by its label.
_LINE: Final = "- Not everyone in {} may see what this work has read."
#: Any line of §4:6, whatever place it names.
_ANY_LINE: Final = "may see what this work has read."
_ASKED: Final = "how did my appointment go?"
_ANSWER: Final = "It went fine."
#: What #3918's refusal says of a text into a conversation of the system's own chat.
_NO_CARD: Final = "cannot be asked about on a card"


def _line(place: str) -> str:
    return _LINE.format(place)


def _deciding() -> Callable[..., AuthorizingStage]:
    """The authorizer, its check of a send deciding, as the switch builds it."""
    return functools.partial(AuthorizingStage, send_check=SendCheckMode.DECIDE)


class _Allowing:
    """A policy allowing every call, so a booking runs and its result is shown."""

    async def decide(self, request: ActionRequest) -> PermissionRuling:
        del request
        return PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="test: allowed")

    async def resolve(self, confirmed: PermissionDecision, *, approved: bool) -> PermissionRuling:
        del confirmed, approved
        msg = "nothing is resumed here"
        raise AssertionError(msg)


def _hub(
    completer: FakeToolCallingCompleter, *, round_limit: int = 3, allowing: bool = False
) -> Harness:
    phases: dict[str, Any] = {"authorizing": _deciding(), "round_limit": round_limit}
    if allowing:
        phases["policy"] = _Allowing()
    # The system's own chat's connection recorded the owner's, as a hub's start records
    # it, so whose own each chat is reads from its record (ADR-0427 §3:2): from lane Q2c a
    # text is sorted before it is checked, and one whose holder cannot be read is broken.
    return phases_harness(
        completer,
        phases=phases,
        place_settings=FakePlaceSettingsStore(),
        things=owners_things(),
    )


def _audiences(harness: Harness, wide: str, audience: PeopleSet = GROUP) -> None:
    """Build the state directly: ``wide``'s audience is ``audience``, every other place's
    the owner's, as the phases read them for the check of a send (ADR-0396 §3:1)."""
    phases = harness.engine._phases
    assert phases is not None
    phases._audience = lambda place: audience if place == f"conversation:{wide}" else OWNER


def _assistant(messages: Sequence[Any]) -> list[str]:
    return [one.text for one in messages if one.author is MessageAuthor.ASSISTANT]


def _briefing(completer: FakeToolCallingCompleter, at: int) -> str:
    return completer.calls[at].exchange.briefing


def _news(completer: FakeToolCallingCompleter, at: int) -> str:
    """The news of the report in front of round ``at`` (from 0), the first round having none."""
    return completer.calls[at].exchange.steps[-1].report.news


def _end(episode: EpisodicMemory) -> ControllerRule:
    return processing(episode).stages[-1].due


@dataclass
class _Script:
    """Planning that answers the first work in the owner's own chat, then plays ``rounds``
    for the work asked ``_ASKED``, one response per round, in order."""

    rounds: list[RoundResponse]
    played: int = 0

    def __call__(self, exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
        if _ASKED not in exchange.briefing:
            return says("hello") if not exchange.steps else RoundResponse()
        self.played += 1
        return self.rounds.pop(0) if self.rounds else RoundResponse()


async def _in_the_group(
    rounds: list[RoundResponse], *, round_limit: int = 3
) -> tuple[Harness, FakeToolCallingCompleter, str, str, EpisodicMemory]:
    """The owner's own chat answered once, then ``_ASKED`` in a conversation whose audience
    is the group: L1 is that conversation, the origin, and L2 the owner's own."""
    completer = FakeToolCallingCompleter(_Script(rounds))
    harness = _hub(completer, round_limit=round_limit)
    own = await open_conversation(harness)
    await chat_turn(harness, "hello", conversation=own)
    group = (await harness.engine.start_conversation()).id
    _audiences(harness, group)
    _, episode = await chat_turn(harness, _ASKED, conversation=group, message_id="m-2")
    return harness, completer, own, group, episode


# --- the guard: the owner's own chat (§12's last paragraph) -----------------------------------


@pytest.mark.parametrize("wider", [False, True], ids=["default", "set-to-anyone"])
async def test_in_the_owners_own_chat_nothing_is_held_and_no_line_is_shown(*, wider: bool) -> None:
    """At its default privacy and set wider, its audience still the owner: the reply goes,
    two rounds as before, and no line of §4:6 is in front of either."""
    completer = FakeToolCallingCompleter(
        lambda ex, _t: says(_ANSWER) if not ex.steps else RoundResponse()
    )
    harness = _hub(completer)
    conversation = await open_conversation(harness)
    if wider:
        await harness.engine.set_starting_viewers(
            f"conversation:{conversation}", viewers=converted_viewers(ANYONE)
        )

    _, episode = await chat_turn(harness, _ASKED, conversation=conversation)

    assert _assistant(await written(harness, conversation)) == [_ANSWER]
    assert len(completer.calls) == 2, "no further round"
    assert reported(completer.calls[1])[0]["outcome"] == "done"
    assert _ANY_LINE not in _briefing(completer, 0)
    assert _ANY_LINE not in _news(completer, 1)
    assert _end(episode) is ControllerRule.NOTHING_DUE
    await harness.engine.aclose()


@pytest.mark.parametrize("wider", [False, True], ids=["default", "set-to-anyone"])
async def test_in_the_owners_own_chat_couldnt_finish_is_written_as_before(*, wider: bool) -> None:
    """This lane's guard: a place whose audience the work's privacy covers still gets
    *couldn't finish* where ADR-0317 §3:2 owes it, here at the round limit."""
    nowhere = ProposedCall(call_id="c", name="nowhere", arguments={})
    completer = FakeToolCallingCompleter(
        lambda ex, _t: RoundResponse(
            calls=(nowhere.model_copy(update={"call_id": f"c{len(ex.steps)}"}),)
        )
    )
    harness = _hub(completer)
    conversation = await open_conversation(harness)
    if wider:
        await harness.engine.set_starting_viewers(
            f"conversation:{conversation}", viewers=converted_viewers(ANYONE)
        )

    _, episode = await chat_turn(harness, _ASKED, conversation=conversation)

    assert _end(episode) is ControllerRule.ROUND_LIMIT_REACHED
    assert _assistant(await written(harness, conversation)) == [couldnt_finish_text()]
    await harness.engine.aclose()


# --- a send_text held (§5:2 to §5:4) ----------------------------------------------------------


async def test_a_text_held_comes_back_and_one_into_the_persons_own_place_goes() -> None:
    """The text into the group is held, comes back with its reason, and a further round
    runs; that round's text into the owner's own place is sent with no card (ADR-0411); the
    group sees nothing, and the owner nothing but the answer."""
    harness, completer, own, group, episode = await _in_the_group(
        [says(_ANSWER), RoundResponse(calls=(text_call(_ANSWER, call_id="own", connection="L2"),))]
    )

    (held,) = reported(completer.calls[-2])
    assert held["outcome"] == "refused"
    assert "not sent" in held["because"]
    (sent,) = reported(completer.calls[-1])
    assert sent["outcome"] == "done"
    assert _assistant(await written(harness, group)) == []
    assert _assistant(await written(harness, own)) == ["hello", _ANSWER]
    assert _end(episode) is ControllerRule.NOTHING_DUE
    # Its last message was delivered: finished, as on ``main`` (ADR-0317 §3:4).
    assert processing(episode).status is ProcessingStatus.COMPLETED
    await harness.engine.aclose()


async def test_a_text_held_beside_one_delivered_writes_no_couldnt_finish_anywhere() -> None:
    """The same round writes into both: the owner's own place gets the answer alone, and
    the group, whose audience the work does not cover, gets no *couldn't finish* (§5:4)."""
    both = RoundResponse(
        calls=(
            text_call(_ANSWER, call_id="wide"),
            text_call(_ANSWER, call_id="own", connection="L2"),
        )
    )
    harness, _completer, own, group, episode = await _in_the_group([both])

    assert _assistant(await written(harness, group)) == []
    assert _assistant(await written(harness, own)) == ["hello", _ANSWER]
    # Its last message was refused, so ADR-0317 §3:4 still records it unfinished, as built:
    # a record, which writes nothing anywhere.
    assert processing(episode).status is ProcessingStatus.FAILED
    await harness.engine.aclose()


async def test_a_work_that_writes_nowhere_after_a_held_text_leaves_the_group_nothing() -> None:
    """Neither a card nor another place (§5:2): on ``main`` the group got *couldn't finish*;
    now nothing is written there on the work's behalf (§5:4)."""
    harness, completer, _own, group, episode = await _in_the_group([says(_ANSWER)])

    assert len([one for one in completer.calls if _ASKED in one.exchange.briefing]) == 2
    assert _end(episode) is ControllerRule.NOTHING_DUE
    assert _assistant(await written(harness, group)) == []
    await harness.engine.aclose()


async def test_a_planner_that_keeps_writing_there_ends_at_the_round_limit() -> None:
    harness, completer, _own, group, episode = await _in_the_group(
        [says(_ANSWER, call_id=f"s{at}") for at in range(5)]
    )

    assert len([one for one in completer.calls if _ASKED in one.exchange.briefing]) == 3
    assert _end(episode) is ControllerRule.ROUND_LIMIT_REACHED
    assert _assistant(await written(harness, group)) == [], "nothing sent, couldn't finish neither"
    await harness.engine.aclose()


# --- the line (§4:6) --------------------------------------------------------------------------


async def test_the_line_is_in_front_of_every_round_for_that_place_alone() -> None:
    """The work's privacy, the owner's, never covered the group: the first round's briefing
    and every report after say so for L1, the group, and never for L2, the owner's own."""
    _harness, completer, *_ = await _in_the_group([says(_ANSWER), says(_ANSWER, call_id="s2")])
    rounds = [at for at, one in enumerate(completer.calls) if _ASKED in one.exchange.briefing]
    assert len(rounds) == 3

    briefing = _briefing(completer, rounds[0])
    situation = briefing.split("## The situation")[1].split("## Connections")[0]
    assert _line("L1") in situation
    for at in rounds[1:]:
        assert _news(completer, at).count(_ANY_LINE) == 1
        assert _line("L1") in _news(completer, at)
    assert _line("L2") not in "".join(one.exchange.model_dump_json() for one in completer.calls)
    # It carries no voice: a line of code's own, in no tag naming who said it.
    assert f'from="the system">{_line("L1")}' not in briefing
    await _harness.engine.aclose()


async def test_let_me_check_goes_and_the_line_comes_only_once_the_work_narrows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A place set to start at anyone, whose audience is anyone: the work starts there and
    its "let me check", written beside the fetch that narrows it, is sent. The fetch's
    result, built directly as a read of the owner's own account, is in front of round 2,
    which narrows the work to the owner (§4:1); round 2's answer there is then held, and
    the line, absent until then, is in front of round 3."""
    monkeypatch.setitem(RAW_RESULT_CLASS, "book", ResultClass.PERSONS_ACCOUNT)
    fetch = ProposedCall(call_id="fetch", name="book", arguments={"date": "tomorrow"})
    completer = FakeToolCallingCompleter.scripted(
        RoundResponse(calls=(text_call("Let me check."), fetch)),
        says(_ANSWER, call_id="s2"),
        RoundResponse(),
    )
    harness = _hub(completer, allowing=True)
    conversation = await open_conversation(harness)
    await harness.engine.set_starting_viewers(
        f"conversation:{conversation}", viewers=converted_viewers(ANYONE)
    )
    _audiences(harness, conversation, ANYONE)

    _, episode = await chat_turn(harness, _ASKED, conversation=conversation)

    assert _assistant(await written(harness, conversation)) == ["Let me check."]
    assert [one["outcome"] for one in reported(completer.calls[1])] == ["done", "done"]
    assert reported(completer.calls[2])[0]["outcome"] == "refused"
    assert _ANY_LINE not in _briefing(completer, 0)
    assert _ANY_LINE not in _news(completer, 1), "round 2 was not yet narrowed when asked"
    assert _line("L1") in _news(completer, 2)
    assert _end(episode) is ControllerRule.NOTHING_DUE
    await harness.engine.aclose()


# --- the round's own message, by a planning double (§5:3, ADR-0356 §7:3) ----------------------


@dataclass
class _Planning:
    """A planning double whose first round writes its own message, and nothing after.

    Production planning writes none (ADR-0356 §7:3); this hands one in, as some other
    planning could, so the path that holds it is reached."""

    inputs: list[PlanningInputs] = field(default_factory=list)

    async def plan(self, inputs: PlanningInputs) -> PlannedRound:
        self.inputs.append(inputs)
        number = len(self.inputs)
        text = _ANSWER if number == 1 else ""
        return PlannedRound(
            round=PlanningRound(
                id=f"round-{number}", recorded_at=_AT, text=text, score=reach_score(None)
            ),
            labels=(),
            recorded=False,
            message=text or None,
        )


async def _own_message(audience: PeopleSet) -> tuple[Harness, _Planning, str, EpisodicMemory]:
    harness = _hub(FakeToolCallingCompleter())
    planning = _Planning()
    phases = harness.engine._phases
    assert phases is not None
    phases._planning = planning  # type: ignore[assignment]  # the double stands in for the stage
    conversation = await open_conversation(harness)
    _audiences(harness, conversation, audience)
    _, episode = await chat_turn(harness, _ASKED, conversation=conversation)
    return harness, planning, conversation, episode


async def test_a_rounds_own_message_held_comes_back_and_a_further_round_runs() -> None:
    harness, planning, conversation, episode = await _own_message(GROUP)

    assert len(planning.inputs) == 2, "a further round, ROUND_DUE"
    first, second = planning.inputs
    assert first.message_held is None
    assert second.message_held == authorizer._MESSAGE_BEYOND_THE_MARK
    assert second.not_covered == first.not_covered == (f"conversation:{conversation}",)
    assert [one.due for one in processing(episode).stages].count(ControllerRule.ROUND_DUE) == 1
    assert _assistant(await written(harness, conversation)) == []
    await harness.engine.aclose()


async def test_a_rounds_own_message_in_the_owners_own_chat_is_sent_and_no_round_follows() -> None:
    """The guard, for the round's own message: sent, nothing held, nothing more."""
    harness, planning, conversation, episode = await _own_message(OWNER)

    assert len(planning.inputs) == 1
    assert planning.inputs[0].not_covered == ()
    assert _assistant(await written(harness, conversation)) == [_ANSWER]
    assert _end(episode) is ControllerRule.NOTHING_DUE
    await harness.engine.aclose()


# --- the verdict and the card, as authorizing makes them ---------------------------------------


async def test_only_the_rounds_own_message_the_check_of_a_send_holds_is_marked_held() -> None:
    decided = await _Hub(SendCheckMode.DECIDE).authorize(
        _messages("event:open-board", GROUP, own=True)
    )
    assert decided.message is not None
    assert (decided.message.allowed, decided.message.held) == (False, True)
    assert not any(one.held for one in decided.call_messages), "a text call comes back as a call"

    inside = await _Hub(SendCheckMode.DECIDE).authorize(_messages(_CHAT, OWNER, own=True))
    assert inside.message is not None
    assert (inside.message.allowed, inside.message.held) == (True, False)

    counting = await _Hub(SendCheckMode.COUNT).authorize(
        _messages("event:open-board", GROUP, own=True)
    )
    assert counting.message is not None
    assert counting.message.held is False, "while it counts, nothing is held"


@pytest.mark.parametrize(
    ("place", "card"),
    [("telegram:conn-1:424242", True), (_CHAT, False)],
    ids=["a-card-can-name-it", "no-card-can-name-it"],
)
async def test_a_text_into_the_wide_place_asks_a_card_only_where_one_can_name_it(
    place: str, *, card: bool
) -> None:
    decided = await _Hub(SendCheckMode.DECIDE).authorize(
        _messages(place, GROUP, card_places=frozenset({"telegram:conn-1:424242"}))
    )

    (text,) = decided.call_messages
    assert not text.allowed
    assert text.needs_you is card
    if card:
        assert text.reason == authorizer._BEYOND_THE_MARK
    else:
        assert text.reason is not None
        assert _NO_CARD in text.reason


# --- read as authorizing reads it, failing closed (ADR-0396 §3:1, §4:2) ------------------------


async def test_with_no_audience_read_a_place_is_held_as_anyones() -> None:
    """Deciding, a place whose audience no reader gives is anyone's, as authorizing reads
    it: the owner's work does not cover it, so the line is shown for it and *couldn't
    finish* is not written there."""
    nowhere = ProposedCall(call_id="c", name="nowhere", arguments={})
    completer = FakeToolCallingCompleter(
        lambda ex, _t: RoundResponse(
            calls=(nowhere.model_copy(update={"call_id": f"c{len(ex.steps)}"}),)
        )
    )
    harness = _hub(completer)
    phases = harness.engine._phases
    assert phases is not None
    phases._audience = None
    conversation = await open_conversation(harness)

    _, episode = await chat_turn(harness, _ASKED, conversation=conversation)

    assert _end(episode) is ControllerRule.ROUND_LIMIT_REACHED
    assert _line("L1") in _briefing(completer, 0)
    assert _assistant(await written(harness, conversation)) == []
    await harness.engine.aclose()


@pytest.mark.parametrize(
    ("mode", "covers"), [(SendCheckMode.DECIDE, False), (SendCheckMode.COUNT, True)]
)
async def test_with_no_works_state_nothing_is_covered_while_the_check_decides(
    mode: SendCheckMode, *, covers: bool
) -> None:
    """No mark and no home to read: no one, as authorizing's ``_marked`` gives; counting,
    nothing is held back."""
    harness = phases_harness(
        FakeToolCallingCompleter(),
        phases={"authorizing": functools.partial(AuthorizingStage, send_check=mode)},
    )
    phases = harness.engine._phases
    assert phases is not None

    assert phases._covers(None, "conversation:c1") is covers
    await harness.engine.aclose()
