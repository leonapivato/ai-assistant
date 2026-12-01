"""ADR-0397 §7:4's two events, worked out beside the built path and counted (§7:2, §7:5).

**The freezing event** (``capped_sight_counted``): where a work's say came to hold a
stranger while its sight held no anyone bound, the step at which it did (its start, a run,
a join, a relay mark) and what its runs were put in front of after it, by kind of record,
from the blocks its state kept. **The offer event** (``ceiling_offer_counted``): where the
capabilities §5:1's ceiling would offer at a work's first round differ from the built set,
how many it would add and how many take away, weighed over the lines the round read.

Each is read from what the work already holds and read: neither reads a line or a record
of its own, a fault in either changes nothing built, and with either on or off the
briefing, the offer and the episode are equal.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

from phases_support import chat_turn, phases_harness, processing, replying
from structlog.testing import capture_logs
from test_phases_check import _linked
from test_said import OWNERS, _block, _joined, _version, _work
from test_say_check import _BOOK, _LOOKUP, _OWNER, _UNIDENTIFIED, _message, _on_the_line
from understanding_support import understanding_stage

from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    CheckedFor,
    GrantHow,
    LineParts,
    PeopleSet,
    PermissionLineKind,
    Say,
    Sureness,
)
from ai_assistant.orchestration import activation_writer, phase_path, say_check
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    SaidCame,
)
from ai_assistant.orchestration.activation_writer import SHOWN_KINDS
from ai_assistant.orchestration.bound_stores import READ_STORES, BoundStores
from ai_assistant.orchestration.could_use import WorkAuthority, capabilities_it_could_use
from ai_assistant.orchestration.cut import (
    BlockKind,
    BuiltFrom,
    Findings,
    handed_digest,
    handed_round,
    handed_understanding,
)
from ai_assistant.orchestration.permission_check import CheckSubject
from ai_assistant.orchestration.said import UNRULED, Recorded, Said
from ai_assistant.orchestration.say_check import (
    CAPPED_SIGHT_COUNTED,
    CEILING_OFFER_COUNTED,
    CappedSight,
    CeilingOffer,
    WouldCarry,
    capped_sight,
    capped_sight_counted,
    ceiling_offer,
    ceiling_offer_counted,
    ceiling_subject,
    would_carry,
)
from ai_assistant.orchestration.work_facts import check_runs_for, persons_work
from ai_assistant.testing import FakeModelProvider, FakePermissionLineStore

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, MutableMapping, Sequence

    import pytest

    from ai_assistant.core.types import PermissionLine, ToolDefinition
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.cut import Block

_OWNERS_MEMORY: Final = Recorded(people=PeopleSet.owner(), said=OWNERS)
#: What a web search's result carries: the owner's say, at weak.
_SEARCHED: Final = Said(say=OWNERS.say, level=Sureness.WEAK)


def _memory() -> Block:
    """A memory of the owner's a run was shown, which adds no stranger."""
    return _block(BlockKind.MEMORY, _OWNERS_MEMORY)


def _note() -> Block:
    """A story's note of the owner's a run was shown."""
    return _block(BlockKind.NOTE, _OWNERS_MEMORY)


def _shown(**counts: int) -> tuple[tuple[str, int], ...]:
    """The shown field's pairs, every kind in its order, ``counts`` set and the rest none."""
    return tuple((kind, counts.get(kind, 0)) for kind in SHOWN_KINDS)


def _reads(**counts: int) -> tuple[tuple[str, int], ...]:
    """The reads field's pairs, every store in its order, ``counts`` set and the rest none."""
    return tuple((store, counts.get(store, 0)) for store in READ_STORES)


def _read(state: ActivationState, *stores: str) -> None:
    """A stage's binds of ``stores`` to the work's sight, as the holder notes each."""
    for store in stores:
        state.read_bound(store)


def _as_logged(event: Mapping[str, Any]) -> dict[str, Any]:
    """``event`` as the hub's log keeps it: through its redaction, as JSON renders it."""
    return dict(json.loads(json.dumps(dict(redact_sensitive(None, "info", dict(event))))))


def _events(logs: Sequence[MutableMapping[str, Any]], name: str) -> list[dict[str, Any]]:
    return [_as_logged(one) for one in logs if one["event"] == name]


def _frozen(state: ActivationState) -> list[dict[str, Any]]:
    with capture_logs() as logs:
        capped_sight_counted(state, kinds=SHOWN_KINDS)
    return _events(logs, CAPPED_SIGHT_COUNTED)


# --- the freezing event (§7:4's first half) -----------------------------------------------


def test_the_owners_own_words_write_no_freezing_event() -> None:
    """A say that is the owner's alone, whatever was read: nothing would have been capped."""
    state = _work()
    _read(state, "memory", "stories")
    handed_understanding(state, 1, (_memory(), _note()))
    handed_round(state, "r-1", (_memory(),))
    assert capped_sight(state, kinds=SHOWN_KINDS) is None
    assert _frozen(state) == []


def test_a_forwards_work_is_counted_from_its_start_every_read_after_it() -> None:
    """The forward's words bring the stranger at its start, so every read counts, and every
    run's blocks, a digest's included; its own inputs are no read (ADR-0383 §7:9)."""
    state = _on_the_line(_message(_OWNER, forwarded=True))
    _read(state, "memory", "conversations")
    handed_understanding(state, 1, (_block(BlockKind.INPUT, state.trigger), _memory()))
    _read(state, "memory", "stories")
    handed_digest(state, "recall", (_memory(), _note()))
    _read(state, "person_model")
    handed_round(state, "r-1", (_note(),))

    reads = _reads(memory=2, conversations=1, stories=1, person_model=1)
    assert capped_sight(state, kinds=SHOWN_KINDS) == CappedSight(
        came=SaidCame.START, reads=reads, shown=_shown(memory=2, note=2)
    )
    (event,) = _frozen(state)
    assert event == {
        "event": CAPPED_SIGHT_COUNTED,
        "log_level": "info",
        "stage": "capture",
        "reader": "work",
        "bounds": ["person_owner"],
        "say": "both",
        "step": "start",
        "reads_after": [list(one) for one in reads],
        "shown_after": [list(one) for one in _shown(memory=2, note=2)],
    }


def test_a_relay_mark_on_a_later_run_counts_only_the_reads_after_it() -> None:
    """The step is the relay mark, kept as the version marking it is recorded: the runs
    before it, the one that recorded it included, read before it."""
    state = _work()
    _read(state, "memory")
    handed_understanding(state, 1, (_memory(),))
    state.understood(_version(1), limit=4)
    _read(state, "stories")
    handed_round(state, "r-1", (_memory(), _note()))
    handed_understanding(state, 2, (_note(),))
    state.understood(_version(2, relayed=True), limit=4)
    _read(state, "memory", "plans")
    handed_round(state, "r-2", (_memory(),))

    capped = capped_sight(state, kinds=SHOWN_KINDS)
    assert capped == CappedSight(
        came=SaidCame.RELAY, reads=_reads(memory=1, plans=1), shown=_shown(memory=1)
    )
    (event,) = _frozen(state)
    assert event["step"] == "relay"
    assert event["say"] == "both"


def test_a_join_that_brings_a_stranger_counts_from_the_join() -> None:
    state = _work()
    _read(state, "memory")
    handed_understanding(state, 1, (_memory(),))
    state.take_inputs((_joined(Say.a_stranger(), Sureness.NONE),), merged=())
    _read(state, "stories")
    handed_round(state, "r-1", (_note(), _note()))

    assert capped_sight(state, kinds=SHOWN_KINDS) == CappedSight(
        came=SaidCame.JOIN, reads=_reads(stories=1), shown=_shown(note=2)
    )


def test_a_joined_inputs_own_relay_mark_is_the_relay_step() -> None:
    """ADR-0395 §5:4: a joined input appended relayed brings the stranger by its mark."""
    state = _work()
    state.take_inputs((_joined(Say.owner(), Sureness.NORMAL, relayed=True),), merged=())
    handed_round(state, "r-1", (_note(),))

    assert capped_sight(state, kinds=SHOWN_KINDS) == CappedSight(
        came=SaidCame.RELAY, reads=_reads(), shown=_shown(note=1)
    )


def test_a_run_that_shows_a_stranger_counts_only_the_runs_after_its_own() -> None:
    """A block a run put in front of its model was read before it was shown."""
    state = _work()
    stranger = _block(BlockKind.RESULT, Recorded(people=PeopleSet.anyone(), said=UNRULED))
    handed_understanding(state, 1, (_memory(),))
    _read(state, "memory")
    handed_round(state, "r-1", (_memory(), stranger))
    _read(state, "stories", "stories")
    handed_round(state, "r-2", (_note(),))

    assert capped_sight(state, kinds=SHOWN_KINDS) == CappedSight(
        came=SaidCame.RUN, reads=_reads(stories=2), shown=_shown(note=1)
    )


_STRANGERS_MEMORY: Final = Recorded(people=PeopleSet.anyone(), said=UNRULED)


def test_after_a_re_run_the_first_passs_step_still_counts_up_to_the_re_run() -> None:
    """Round 1's second finding, and ADR-0397 §4:6: a stranger shown in the first pass is
    looked for over every run kept, and its reads count up to the re-run; the second pass,
    shown the owner's alone, counts from its own step, and here has none."""
    state = _work()
    handed_understanding(state, 1, (_block(BlockKind.MEMORY, _STRANGERS_MEMORY),))
    state.understood(_version(1), limit=4)
    _read(state, "stories")
    state.rerun_begins()
    _read(state, "memory")
    handed_understanding(state, 2, (_memory(),))
    state.understood(_version(2), limit=4)
    handed_round(state, "r-1", (_note(),))

    assert state.say == Say.owner(), "the second pass's say holds no stranger"
    assert capped_sight(state, kinds=SHOWN_KINDS) == CappedSight(
        came=SaidCame.RUN, reads=_reads(stories=1), shown=_shown()
    )


def test_a_first_pass_relay_mark_after_its_stranger_is_not_the_step() -> None:
    """The first transition is the run's, not the relay mark recorded after it; the mark
    holds on the second pass, which then counts every read from the re-run."""
    state = _work()
    handed_understanding(state, 1, (_block(BlockKind.MEMORY, _STRANGERS_MEMORY),))
    state.understood(_version(1, relayed=True), limit=4)
    _read(state, "stories")
    state.rerun_begins()
    _read(state, "memory")
    handed_understanding(state, 2, (_memory(),))
    state.understood(_version(2), limit=4)
    _read(state, "plans")
    handed_round(state, "r-1", (_note(),))

    assert capped_sight(state, kinds=SHOWN_KINDS) == CappedSight(
        came=SaidCame.RUN,
        reads=_reads(stories=1, memory=1, plans=1),
        shown=_shown(memory=1, note=1),
    )


def test_a_relay_mark_after_the_first_passs_last_run_counts_its_reads_up_to_the_re_run() -> None:
    """Round 2's finding: the mark is kept as many runs in as the re-run begins, before it,
    so it is the first pass's step, and the reads between it and the re-run count; it holds
    on the second pass, which counts every read from the re-run."""
    state = _work()
    _read(state, "memory")
    handed_understanding(state, 1, (_memory(),))
    state.understood(_version(1, relayed=True), limit=4)
    _read(state, "stories", "memory")
    state.rerun_begins()
    _read(state, "plans")
    handed_understanding(state, 2, (_note(),))
    state.understood(_version(2), limit=4)

    assert capped_sight(state, kinds=SHOWN_KINDS) == CappedSight(
        came=SaidCame.RELAY,
        reads=_reads(stories=1, memory=1, plans=1),
        shown=_shown(note=1),
    )


def test_a_join_after_the_re_run_began_is_the_second_passs() -> None:
    """A join kept as many runs in as the re-run, but after it began, is no first-pass step:
    the reads before it, in the first pass, do not count."""
    state = _work()
    handed_understanding(state, 1, (_memory(),))
    state.understood(_version(1), limit=4)
    _read(state, "stories")
    state.rerun_begins()
    state.take_inputs((_joined(Say.a_stranger(), Sureness.NONE),), merged=())
    _read(state, "plans")
    handed_understanding(state, 2, (_note(),))

    placed = [one for one in state.placed_said_steps() if one.came is SaidCame.JOIN]
    assert placed
    assert all(one.rerun_began for one in placed)
    assert capped_sight(state, kinds=SHOWN_KINDS) == CappedSight(
        came=SaidCame.JOIN, reads=_reads(plans=1), shown=_shown(note=1)
    )


def test_a_second_pass_that_shows_a_stranger_counts_from_its_own_step() -> None:
    state = _work()
    handed_understanding(state, 1, (_memory(),))
    state.understood(_version(1), limit=4)
    _read(state, "stories")
    state.rerun_begins()
    _read(state, "memory")
    handed_understanding(state, 2, (_block(BlockKind.MEMORY, _STRANGERS_MEMORY),))
    state.understood(_version(2), limit=4)
    _read(state, "plans")
    handed_round(state, "r-1", (_note(),))

    assert capped_sight(state, kinds=SHOWN_KINDS) == CappedSight(
        came=SaidCame.RUN, reads=_reads(plans=1), shown=_shown(note=1)
    )


def test_an_unidentified_senders_work_writes_no_freezing_event() -> None:
    """Its sight already holds an anyone bound (ADR-0383 §6:4), so nothing would change."""
    state = _on_the_line(_message(_UNIDENTIFIED))
    _read(state, "memory")
    handed_round(state, "r-1", (_memory(),))
    assert state.sight is not None
    assert "anyone" in state.sight.codes
    assert capped_sight(state, kinds=SHOWN_KINDS) is None
    assert _frozen(state) == []


def test_the_freezing_event_carries_no_text_and_every_value_survives_the_redaction() -> None:
    """§7:5: codes and counts alone; a store or a kind as a value in a pair, never a key."""
    state = _on_the_line(_message(_OWNER, forwarded=True))
    _read(state, "memory")
    handed_round(state, "r-1", (_memory(),))
    (event,) = _frozen(state)
    assert "[redacted]" not in json.dumps(event)
    assert "see this" not in json.dumps(event)
    assert not (set(SHOWN_KINDS) | set(READ_STORES)) & set(event)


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


def test_a_fault_in_the_freezing_count_is_logged_and_raises_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing(_state: ActivationState, **_kwargs: object) -> CappedSight:
        raise RuntimeError

    state = _on_the_line(_message(_OWNER, forwarded=True))
    monkeypatch.setattr(say_check, "capped_sight", failing)
    with capture_logs() as logs:
        capped_sight_counted(state, kinds=SHOWN_KINDS)
    assert [(one["event"], one.get("reason")) for one in logs] == [("capped_sight_unrun", "defect")]


# --- the offer event (§7:4's second half) -------------------------------------------------


async def _owners_grant(action: str) -> tuple[PermissionLine, ...]:
    """The standing lines with one grant to the owner of ``action``, at weak."""
    lines = FakePermissionLineStore()
    await lines.record_making(
        LineParts(
            kind=PermissionLineKind.GRANT,
            who=OWNER_PERSON_ID,
            action=action,
            how=GrantHow.ALLOWED,
            bar=Sureness.WEAK,
        ),
        by=OWNER_PERSON_ID,
    )
    return tuple(await lines.standing())


#: The declarations the hub offers in these cases: a look-up, its default grant to anyone at
#: weak, and a booking, which only a grant the owner makes covers.
_OFFERED: Final[tuple[ToolDefinition, ...]] = (_LOOKUP, _BOOK)


def _built(
    state: ActivationState, lines: tuple[PermissionLine, ...] | None
) -> tuple[Callable[[CheckSubject], frozenset[str]], frozenset[str]]:
    """The built weighing, for a subject handed it, and the built set, as ``_narrowed``
    weighs them: over the lines, for the check's subject and the work's person."""
    relayed = any(one.step.kind == "relay" for one in state.placed_said_steps())
    authority = WorkAuthority(
        lines=lines,
        subject=CheckSubject(
            runs=check_runs_for(
                state.work_facts,
                own_input=all(one.forwarded_from is None for one in state.trigger.messages),
                relayed=relayed,
            )
        ),
        person=persons_work(state.work_facts, state.held_senders),
    )

    def weigh(subject: CheckSubject) -> frozenset[str]:
        return capabilities_it_could_use(
            replace(authority, subject=subject), _OFFERED, had=(), own_place=True
        )

    return weigh, weigh(authority.subject)


def _offered(
    state: ActivationState, lines: tuple[PermissionLine, ...] | None
) -> list[dict[str, Any]]:
    weigh, built = _built(state, lines)
    with capture_logs() as logs:
        ceiling_offer_counted(state, built=built, met=None, weigh=None if lines is None else weigh)
    return _events(logs, CEILING_OFFER_COUNTED)


async def test_the_owners_own_words_write_no_offer_event() -> None:
    """The ceiling is the check's subject: the owner at their sureness."""
    state = _on_the_line(_message(_OWNER))
    assert _offered(state, await _owners_grant("book")) == []


async def test_a_forwards_work_would_be_offered_its_authors_tools() -> None:
    """§5's closing note: the built check runs for no one at none, so neither the look-up,
    its default grant at weak, nor the booking the owner granted is offered; the ceiling
    runs for the owner at their sureness, and would offer both."""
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
        "bounds": ["person_owner"],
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


def test_lines_that_could_not_be_read_write_nothing() -> None:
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
    """The owner's paste, its model marking it relayed, through the engine with lines wired.

    Returns each round's request (its tools and exchange), the frozen episode's processing
    record without its times, and the logs.
    """
    model = FakeModelProvider.scripted(
        json.dumps({"understanding": "A pasted note about a trip.", "relayed": True}),
    )
    lines = FakePermissionLineStore()
    await lines.record_making(
        LineParts(
            kind=PermissionLineKind.GRANT,
            who=OWNER_PERSON_ID,
            action="book",
            how=GrantHow.ALLOWED,
            bar=Sureness.WEAK,
        ),
        by=OWNER_PERSON_ID,
    )
    planning = replying()
    harness = phases_harness(
        planning,
        understanding=understanding_stage(model=model),
        identities=_linked(),
        phases={"lines": lines},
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


async def test_a_relayed_paste_writes_both_events_through_the_engine() -> None:
    _, _, logs = await _relayed_turn()
    (offer,) = _events(logs, CEILING_OFFER_COUNTED)
    assert offer["would_add"] >= 1
    (capped,) = _events(logs, CAPPED_SIGHT_COUNTED)
    assert capped["step"] == "relay"
    # The engine's own stages' binds, noted by the holder, after the relay mark.
    assert [store for store, _ in capped["reads_after"]] == list(READ_STORES)
    assert sum(count for _, count in capped["reads_after"]) > 0


async def test_with_the_counts_on_off_or_failing_the_offer_briefing_and_episode_are_equal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§7:2: every offer and read runs as built, whatever the counts do."""
    on_requests, on_record, _ = await _relayed_turn()

    with monkeypatch.context() as off:
        off.setattr(phase_path, "ceiling_offer_counted", lambda *_a, **_k: None)
        off.setattr(activation_writer, "capped_sight_counted", lambda _state, **_k: None)
        off_requests, off_record, off_logs = await _relayed_turn()
    assert _events(off_logs, CEILING_OFFER_COUNTED) == []

    def failing(*_args: object, **_kwargs: object) -> Any:
        raise RuntimeError

    with monkeypatch.context() as faulty:
        faulty.setattr(say_check, "ceiling_offer", failing)
        faulty.setattr(say_check, "capped_sight", failing)
        faulty_requests, faulty_record, faulty_logs = await _relayed_turn()
    assert {"ceiling_offer_unrun", "capped_sight_unrun"} <= {one["event"] for one in faulty_logs}

    assert on_requests == off_requests == faulty_requests
    assert on_record == off_record == faulty_record


# --- each reading store's bind is noted on the running work (the ruling on #3874) ---------


class _Binding:
    """A store whose ``bound`` gives back one held value for each sight, so a test can tell
    whether the holder handed back the store's own bound store."""

    def __init__(self) -> None:
        self.given: dict[object, object] = {}

    def bound(self, sight: object) -> object:
        return self.given.setdefault(sight, object())


def _holder() -> tuple[BoundStores, dict[str, _Binding]]:
    stores = {
        name: _Binding()
        for name in ("memory", "stories", "people", "conversations", "plans", "notifications")
    }
    stores["writer"] = _Binding()
    holder = BoundStores(**stores)  # type: ignore[arg-type]  # the bind is all a holder uses
    return holder, stores


def _bind_each(holder: BoundStores, sight: Any) -> list[object]:
    return [
        holder.memory(sight),
        holder.stories(sight),
        holder.people(sight),
        holder.conversations(sight),
        holder.plans(sight),
        holder.notifications(sight),
        holder.writer(sight),
    ]


def test_each_reading_bind_for_the_running_works_sight_is_noted_and_the_writers_is_not() -> None:
    state = _work()
    holder, stores = _holder()
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        handed_understanding(state, 1, (_memory(),))
        given = _bind_each(holder, state.sight)
    finally:
        CURRENT_ACTIVATION.reset(token)
    assert given == [
        stores[name].given[state.sight]
        for name in ("memory", "stories", "people", "conversations", "plans", "notifications")
    ] + [stores["writer"].given[state.sight]], "each the store's own bound store"
    assert state.bound_reads == tuple((1, store, False) for store in READ_STORES)


def test_a_bind_outside_any_work_or_for_another_sight_notes_nothing() -> None:
    state = _work()
    other = _on_the_line(_message(_OWNER))
    holder, _ = _holder()
    _bind_each(holder, state.sight)
    assert other.sight is not None
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        _bind_each(holder, other.sight.model_copy(update={"activation": "a-other"}))
    finally:
        CURRENT_ACTIVATION.reset(token)
    assert state.bound_reads == ()


def test_a_bind_returns_the_same_store_with_the_note_on_off_and_failing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A count may never change a read: the note is beside the bind, never in its place."""
    state = _work()
    holder, _ = _holder()
    off = _bind_each(holder, state.sight)
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        on = _bind_each(holder, state.sight)

        def failing(_store: str) -> None:
            raise RuntimeError

        monkeypatch.setattr(state, "read_bound", failing)
        with capture_logs() as logs:
            faulty = _bind_each(holder, state.sight)
    finally:
        CURRENT_ACTIVATION.reset(token)
    assert on == off == faulty
    assert [one["event"] for one in logs] == ["bound_read_unnoted"] * len(READ_STORES)
