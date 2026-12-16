"""ADR-0397 §7:4's offer event, worked out beside the built path and counted (§7:2, §7:5).

**The offer event** (``ceiling_offer_counted``): where the capabilities §5:1's ceiling would
offer at a work's first round differ from the built set, how many it would add and how many
take away, weighed over the kinds' tables the round read. It is read from what the work
already holds and read: it reads no table or record of its own, a fault in it changes nothing built,
and with it on or off the briefing, the offer and the episode are equal.

**The freezing event** (``capped_sight_counted``, §7:4's first) is no longer written
(ADR-0407 §16:3): no work's say bounds what it reads (§7:2), so there is no capped sight to
count, and a relayed paste through the engine writes none.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

from phases_support import chat_turn, phases_harness, processing, replying
from structlog.testing import capture_logs
from test_authorizer import _tool
from test_phases_check import _linked
from test_said import OWNERS, _block, _joined, _version, _work
from test_say_check import _LOOKUP, _OWNER, _UNIDENTIFIED, _kind_table, _message, _on_the_line
from understanding_support import understanding_stage

from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    SOLE_KIND,
    CallKind,
    CheckedFor,
    KindTable,
    PeopleSet,
    Say,
    Sureness,
)
from ai_assistant.orchestration import phase_path, say_check
from ai_assistant.orchestration.activation_state import SaidCame
from ai_assistant.orchestration.could_use import WorkAuthority, capabilities_it_could_use
from ai_assistant.orchestration.cut import (
    BlockKind,
    BuiltFrom,
    Findings,
    handed_digest,
    handed_round,
    handed_understanding,
)
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.permission_check import CheckSubject
from ai_assistant.orchestration.said import Recorded, Said
from ai_assistant.orchestration.say_check import (
    CEILING_OFFER_COUNTED,
    CeilingOffer,
    WouldCarry,
    ceiling_offer,
    ceiling_offer_counted,
    ceiling_subject,
    would_carry,
)
from ai_assistant.orchestration.work_facts import check_runs_for, persons_work
from ai_assistant.permissions.starting_tables import starting_tables
from ai_assistant.testing import FakeModelProvider, FakePermissionTableStore

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, MutableMapping, Sequence

    import pytest

    from ai_assistant.core.types import ToolDefinition
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.cut import Block

_OWNERS_MEMORY: Final = Recorded(people=PeopleSet.owner(), said=OWNERS)
#: ADR-0397 §7:4's first event, which ADR-0407 §16:3 says is no longer written.
_CAPPED_SIGHT_COUNTED: Final = "capped_sight_counted"
#: What a web search's result carries: the owner's say, at weak.
_SEARCHED: Final = Said(say=OWNERS.say, level=Sureness.WEAK)


def _memory() -> Block:
    """A memory of the owner's a run was shown, which adds no stranger."""
    return _block(BlockKind.MEMORY, _OWNERS_MEMORY)


def _note() -> Block:
    """A story's note of the owner's a run was shown."""
    return _block(BlockKind.NOTE, _OWNERS_MEMORY)


def _as_logged(event: Mapping[str, Any]) -> dict[str, Any]:
    """``event`` as the hub's log keeps it: through its redaction, as JSON renders it."""
    return dict(json.loads(json.dumps(dict(redact_sensitive(None, "info", dict(event))))))


def _events(logs: Sequence[MutableMapping[str, Any]], name: str) -> list[dict[str, Any]]:
    return [_as_logged(one) for one in logs if one["event"] == name]


# --- the fold's placed walk ----------------------------------------------------------------


def test_the_steps_placed_are_the_steps_the_fold_takes() -> None:
    """The placed walk is the fold's walk: the same steps, in the same order."""
    state = _work()
    handed_understanding(state, 1, (_memory(),))
    state.understood(_version(1, relayed=True), limit=4)
    state.take_inputs((_joined(Say.owner(), Sureness.WEAK),), merged=())
    handed_digest(state, "recall", (_block(BlockKind.EVIDENCE, Findings(BuiltFrom())),))
    handed_round(state, "r-1", (_note(),))
    placed = list(state.placed_said_steps())
    assert [one.step for one in placed] == list(state.said_steps())
    assert [one.came for one in placed] == [
        SaidCame.START,
        SaidCame.RUN,
        SaidCame.RELAY,
        *(SaidCame.JOIN,) * (len(placed) - 4),
        SaidCame.RUN,
    ]


# --- the offer event (§7:4's second half) -------------------------------------------------


#: The declarations the hub offers in these cases, each one kind: a look-up, its kind
#: starting as anyone, and a booking, which only the owner's own row covers.
_OFFERED: Final[tuple[ToolDefinition, ...]] = (
    _tool("lookup", kinds=(SOLE_KIND,)),
    _tool("book", kinds=(SOLE_KIND,)),
)


async def _owners_grant(capability: str) -> tuple[KindTable, ...]:
    """The look-up's table, as it starts, and ``capability``'s holding the owner's own row
    alone, at weak."""
    return (_LOOKUP, _kind_table(capability, None, own=Sureness.WEAK))


def _built(
    state: ActivationState, tables: tuple[KindTable, ...] | None
) -> tuple[Callable[[CheckSubject], frozenset[str]], frozenset[str]]:
    """The built weighing, for a subject handed it, and the built set, as ``_narrowed``
    weighs them: over the tables, for the check's subject and the work's person."""
    authority = WorkAuthority(
        tables=tables,
        subject=CheckSubject(
            runs=check_runs_for(
                state.work_facts,
                own_input=all(one.forwarded_from is None for one in state.trigger.messages),
            )
        ),
        person=persons_work(state.work_facts, state.held_senders),
    )

    def weigh(subject: CheckSubject) -> frozenset[str]:
        return capabilities_it_could_use(
            replace(authority, subject=subject), _OFFERED, had=(), own_place=True
        )

    return weigh, weigh(authority.subject)


def _offered(state: ActivationState, tables: tuple[KindTable, ...] | None) -> list[dict[str, Any]]:
    weigh, built = _built(state, tables)
    with capture_logs() as logs:
        ceiling_offer_counted(state, built=built, met=None, weigh=None if tables is None else weigh)
    return _events(logs, CEILING_OFFER_COUNTED)


async def test_the_owners_own_words_write_no_offer_event() -> None:
    """The ceiling is the check's subject: the owner at their sureness."""
    state = _on_the_line(_message(_OWNER))
    assert _offered(state, await _owners_grant("book")) == []


async def test_a_forwards_work_would_be_offered_its_authors_tools() -> None:
    """§5's closing note: the built check runs for no one at none, so neither the look-up
    nor the booking the owner's own row covers is offered; the ceiling runs for the owner at
    their sureness, and would offer both."""
    state = _on_the_line(_message(_OWNER, forwarded=True))
    lines = await _owners_grant("book")
    weigh, built = _built(state, lines)
    assert built == frozenset()
    carries = would_carry(state.work_facts, state.trigger, state.joined)
    subject = ceiling_subject(carries, state.sureness, met=None)
    assert subject.runs == (CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),)
    offer = ceiling_offer(weigh, built=built, subject=subject)
    assert offer == CeilingOffer(adds=2, takes_away=0)
    (event,) = _offered(state, lines)
    assert event == {
        "event": CEILING_OFFER_COUNTED,
        "log_level": "info",
        "stage": "planning",
        "reader": "work",
        # ADR-0449 §4:1: from PI-b3b the work's sight carries its ``covers`` bound beside
        # its bound by requester, and the event codes every bound (ADR-0383 §11:2).
        "bounds": ["covers", "person_owner"],
        "sureness": "normal",
        "would_add": 2,
        "would_take_away": 0,
    }


async def test_after_a_web_search_no_offer_event_a_search_hides_nothing() -> None:
    """§5:2: the ceiling is at the work's sureness, and a fall in its level shows and hides
    nothing (ADR-0392 §4:3)."""
    state = _on_the_line(_message(_OWNER))
    found = _block(BlockKind.RESULT, Recorded(people=PeopleSet.anyone(), said=_SEARCHED))
    handed_round(state, "r-1", (found,))
    assert state.level is Sureness.WEAK
    assert _offered(state, await _owners_grant("book")) == []


async def test_an_unidentified_senders_work_writes_no_offer_event() -> None:
    state = _on_the_line(_message(_UNIDENTIFIED))
    assert _offered(state, await _owners_grant("book")) == []


def test_the_ceiling_weighs_for_whose_authority_the_work_carries_at_its_sureness() -> None:
    """§5:1: each one whose authority it carries, at its sureness, no one else in its say;
    no one at none where it carries none, as the built check has it."""
    unidentified = WouldCarry(unidentified=True)
    assert ceiling_subject(unidentified, Sureness.NONE, met=None).runs == (CheckedFor.anyone(),)
    assert ceiling_subject(WouldCarry(), None, met="m").runs == (CheckedFor.no_one(),)
    assert ceiling_subject(WouldCarry(), None, met="m").met == "m"


def test_tables_that_could_not_be_read_write_nothing() -> None:
    """The built check would not run; the count has nothing to weigh."""
    assert _offered(_on_the_line(_message(_OWNER, forwarded=True)), None) == []


async def test_a_fault_in_the_offer_count_is_logged_and_raises_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing(*_args: object, **_kwargs: object) -> CeilingOffer:
        raise RuntimeError

    state = _on_the_line(_message(_OWNER, forwarded=True))
    weigh, built = _built(state, await _owners_grant("book"))
    monkeypatch.setattr(say_check, "ceiling_offer", failing)
    with capture_logs() as logs:
        ceiling_offer_counted(state, built=built, met=None, weigh=weigh)
    assert [(one["event"], one.get("reason")) for one in logs] == [
        ("ceiling_offer_unrun", "defect")
    ]


# --- end to end: a relayed paste, with the counts on, off and failing ---------------------


#: An id the engine mints: a UUID, with or without its dashes.
_MINTED: Final = re.compile(r"[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}")


async def _relayed_turn() -> tuple[list[Any], str, list[MutableMapping[str, Any]]]:
    """The owner's paste, its model marking it relayed, through the engine with tables wired.

    Returns each round's request (its tools and exchange), the frozen episode's processing
    record without its times, and the logs.
    """
    model = FakeModelProvider.scripted(
        json.dumps({"understanding": "A pasted note about a trip.", "relayed": True}),
    )
    booking = _tool("book", kinds=(SOLE_KIND,))
    tables = FakePermissionTableStore()
    await tables.write_starting_tables(starting_tables((TEXT_CALL, booking)))
    await tables.add_row(
        CallKind(capability="book", name=SOLE_KIND), OWNER_PERSON_ID, by=OWNER_PERSON_ID
    )
    planning = replying()
    harness = phases_harness(
        planning,
        understanding=understanding_stage(model=model),
        identities=_linked(),
        tools=(booking,),
        phases={"tables": tables},
    )
    with capture_logs() as logs:
        _, episode = await chat_turn(harness, "a note someone sent me")
    await harness.engine.aclose()
    requests = [
        (
            [one.model_dump_json() for one in call.tools],
            call.exchange.model_dump_json(),
        )
        for call in planning.calls
    ]
    # Each id the engine mints afresh, a round's, a conversation's, an activation's, masked.
    record = _MINTED.sub("<id>", processing(episode).model_dump_json())
    return requests, record, logs


async def test_a_relayed_paste_writes_no_offer_event_and_no_freezing_event() -> None:
    """ADR-0407 §16:3, §16:4: the freezing event of a sight a stranger would have capped is
    not written, though the relay mark put a stranger in the work's say. Nor is the offer
    event: the built subject no longer reads a relay mark as taking the authority away (the
    count mode's reading, which ended with the check's swap, ADR-0441 §8:1's row on
    ``PhaseWorking``), so it weighs what the ceiling does. On ``main`` it wrote one event
    adding at least one capability."""
    _, _, logs = await _relayed_turn()
    assert _events(logs, CEILING_OFFER_COUNTED) == []
    assert _events(logs, _CAPPED_SIGHT_COUNTED) == []


async def test_with_the_counts_on_off_or_failing_the_offer_briefing_and_episode_are_equal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§7:2: every offer and read runs as built, whatever the counts do."""
    on_requests, on_record, _ = await _relayed_turn()

    with monkeypatch.context() as off:
        off.setattr(phase_path, "ceiling_offer_counted", lambda *_a, **_k: None)
        off_requests, off_record, off_logs = await _relayed_turn()
    assert _events(off_logs, CEILING_OFFER_COUNTED) == []

    def failing(*_args: object, **_kwargs: object) -> Any:
        raise RuntimeError

    with monkeypatch.context() as faulty:
        faulty.setattr(say_check, "ceiling_offer", failing)
        faulty_requests, faulty_record, faulty_logs = await _relayed_turn()
    assert "ceiling_offer_unrun" in {one["event"] for one in faulty_logs}

    assert on_requests == off_requests == faulty_requests
    assert on_record == off_record == faulty_record
