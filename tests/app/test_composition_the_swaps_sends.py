"""ADR-0461's rows T1 and T2 (in draft), driven through the production root as composed.

The swap (ADR-0455 §2:3) bounds a work's sight by its starting privacy, so a store bound to
that sight returns only records whose privacy covers it (ADR-0420 §6:3). Each case asserts
the reply is sent, and that nothing of the record the store did not return reached any
model or the reply: not its words, its id, a count of it, a label minted for it, or an
error's words. Every model input of the case is compared with the same work's in a hub
that never held the record, and must equal it.

**Nothing here opens a socket or contacts a hub.**
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from itertools import count
from typing import TYPE_CHECKING, Final

import pytest
from phases_composition_support import Phased, build_phased, reply_to

from ai_assistant.core.types import PeopleSet, ProposedCall, RoundResponse, converted_viewers
from ai_assistant.testing import FakeToolCallingCompleter
from ai_assistant.testing.memories import memory
from ai_assistant.testing.scores import NO_ONES_STAMPS, OWNERS_STAMPS

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from ai_assistant.core.types import OfferedTool, PlanningExchange, Score

pytestmark = pytest.mark.anyio

#: The record the store holds, and what the owner asks.
_HELD_ID: Final = "m-held"
_HELD: Final = "The boat code is kept in the blue tin."
_HELD_WORDS: Final = ("blue tin", _HELD_ID)
_ASKED: Final = "what is the boat code?"


@dataclass
class _Planning:
    """Planning for the asked work: with ``look``, a memory search first; then the reply
    ``Reply N`` into the origin's connection; then nothing."""

    look: bool
    replies: count[int] = field(default_factory=lambda: count(1))

    def __call__(self, exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
        step = len(exchange.steps)
        if self.look and step == 0:
            looked = ProposedCall(
                call_id="look",
                name="search_memories",
                arguments={"query": "boat code", "looking_for": "the boat code"},
            )
            return RoundResponse(calls=(looked,))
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


#: What differs between two builds of one case and says nothing of a record: an id, a
#: moment, a path.
_VOLATILE: Final = (
    re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"),
    re.compile(r"[0-9a-f]{32}"),
    re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2}| UTC)?"),
    re.compile(r"\d{1,2}:\d{2}( ?[ap]m)?"),
)


def _steady(text: str) -> str:
    for pattern in _VOLATILE:
        text = pattern.sub("<v>", text)
    return text


async def _run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    anyone: bool,
    look: bool,
    held: Score | None,
) -> _Ran:
    """The owner asks the boat code in their chat, set to anyone or at its own level; with
    ``held``, the store holds a memory of it scored so."""
    planning = FakeToolCallingCompleter(_Planning(look=look))
    phased: Phased = build_phased(tmp_path, monkeypatch, completer=planning)
    try:
        await phased.engine.start()
        conversation = await phased.start_conversation()
        if anyone:
            await phased.engine.set_starting_viewers(
                f"conversation:{conversation}", viewers=converted_viewers(PeopleSet.anyone())
            )
        if held is not None:
            await phased.memory.add(memory(_HELD_ID, _HELD, score=held))
        turn = await phased.say(_ASKED, conversation)
        answered = await phased.answered(conversation)
        episode = await phased.stored(turn.address)
        assert episode is not None
    finally:
        await phased.engine.aclose()
    understood = [str(one.messages[-1].content) for one in phased.model.calls]
    planned = [one.exchange.model_dump_json() for one in planning.calls]
    looked_up = [
        step.model_dump_json()
        for one in planning.calls
        for step in one.exchange.steps
        if any(call.call_id == "look" for call in step.response.calls)
    ]
    return _Ran(answered, understood, planned, looked_up, episode.placement.reach)


async def _with_and_without(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, anyone: bool, look: bool, held: Score
) -> tuple[_Ran, _Ran]:
    with monkeypatch.context() as patched:
        ran = await _run(tmp_path / "held", patched, anyone=anyone, look=look, held=held)
    with monkeypatch.context() as patched:
        never = await _run(tmp_path / "never", patched, anyone=anyone, look=look, held=None)
    return ran, never


def _nothing_of_it_shown(ran: _Ran, never: _Ran) -> None:
    """Nothing of the held record reached a model or the reply: every model input equals
    the same work's in a hub that never held it, its words and id appear nowhere."""
    for words in _HELD_WORDS:
        assert words not in ran.shown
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
    ask; planning searches memory, then replies. On `main` (driven) the search, exempt from
    the cut for a work with a sender, returned the memory to planning and the work's mark
    narrowed to the owner. From this change the store bound to the work's sight returns
    nothing (ADR-0420 §6:3, ADR-0442's row B2): the mark is not narrowed and the reply is
    sent, written by a pass never shown the memory. Nothing of it reached a model or the
    reply: the search's answer, every briefing and every understanding input equal a
    hub's that never held it, and the work's mark is that hub's, anyone.

    The fixture holds no record of the three set-asides that may still carry a count or a
    name of an unheld record through one the work holds (ADR-0456 §3:1, a held memory's
    evidence and track record; ADR-0452 §6:1, a held story's member count and
    ``merged_into``; ADR-0457 §4:7 with ADR-0452 §4:6, the claim's answers): this pins the
    look-up's own route, which carries no entry, count, label, name or error's words."""
    ran, never = await _with_and_without(
        tmp_path, monkeypatch, anyone=True, look=True, held=OWNERS_STAMPS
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

    The owner asks in their own hub chat, whose providers' group holds no member, so it
    starts at the owner alone as a sensitive chat does; the store holds a memory at viewers
    naming no person, which recall, and with ``look`` a memory search, would find for the
    question. Since PI-a the owner's sight holds no stored record at viewers naming no
    person, with or without a ``covers`` bound, so the first pass is shown the same records
    on both trees and the reply is sent on both (driven on `main` and on this change): the
    mark stays the owner, and every briefing and every understanding input equal a hub's
    that never held the memory."""
    ran, never = await _with_and_without(
        tmp_path, monkeypatch, anyone=False, look=look, held=NO_ONES_STAMPS
    )

    assert ran.answered == ["Reply 1"], "the reply is sent"
    assert ran.reach == PeopleSet.owner()
    _nothing_of_it_shown(ran, never)
