"""The model's one seam onto a score, ``keep_private`` (ADR-0393 §4:7, §4:8).

The declaration and its default grant at a bar of none (§4:7, ADR-0390 §4:2); planning's
check, which maps the memory's ``M`` label to its id and refuses whole, before
authorizing, a label it was never shown or one naming another kind of thing (ADR-0307
§5:3); and :class:`KeepPrivateCalls` over the canonical fake memory store, inside a work
admitted as the hub chat's reader admits one: it narrows a memory scored for anyone to its
home's people, setter ``PROPOSED``, at the work's clock, and refuses, writing nothing, a
memory of another home, one already as private or narrower, one a person set by their own
act, and a second call on the same memory (§4:8). Nothing an argument, an instruction or
an input says widens a score.
"""

from __future__ import annotations

import itertools
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from pydantic import ValidationError
from sight_support import holder, in_a_work

from ai_assistant.core.errors import MemoryStoreStaleError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActionRequest,
    CheckedFor,
    CheckOutcome,
    CheckOutcomeKind,
    DefaultGrant,
    GrantHow,
    LabelKind,
    Memory,
    PeopleSet,
    PermissionDecision,
    PermissionOutcome,
    PermissionRuling,
    Placement,
    PlacementSetter,
    PlanningLabel,
    ProposedCall,
    RecordHome,
    RoundResponse,
    Sureness,
    ToolCall,
    ToolOutcome,
    home_people,
)
from ai_assistant.orchestration.approval_rules import approval_rule
from ai_assistant.orchestration.narrowing import (
    KEEP_PRIVATE,
    KEEP_PRIVATE_CAPABILITY,
    KEEP_PRIVATE_LABEL_ARGUMENTS,
    MEMORY_ARGUMENT,
    KeepPrivateCalls,
)
from ai_assistant.orchestration.permission_check import check_call
from ai_assistant.orchestration.person_calls import NotDone
from ai_assistant.orchestration.planning import (
    PLANNING_PROMPT,
    PlaceWindow,
    PlanningInputs,
    PlanningStage,
    effects_line,
    offered_tools,
)
from ai_assistant.testing import FakeToolCallingCompleter, default_prompt
from ai_assistant.testing.memories import memory
from ai_assistant.testing.memory import FakeMemoryStore
from ai_assistant.testing.scores import OWNERS_SAY

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.types import MemoryWrite, PlanningRound, ToolResult

pytestmark = pytest.mark.anyio

#: The work's clock: what admission reads, and so the instant a narrowing is stamped at.
AT: Final = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
#: The runner's own clock, which a work carrying a clock never reads.
ELSEWHEN: Final = AT + timedelta(days=3)
EARLIER: Final = AT - timedelta(days=30)

MEMORY_ID: Final = "m:diet"
OWNER: Final = PeopleSet.owner()

#: Who said it, in a chat the owner had set to anyone: scored for anyone, by nothing.
OPEN: Final = Placement()
#: The owner's own act widening it: ``unguard`` (ADR-0217 §7, ADR-0390 §4:3).
UNGUARDED: Final = Placement(
    reach=PeopleSet.anyone(), set_by=PlacementSetter.OWNER_ACT, set_at=EARLIER
)


def _memory(placement: Placement, *, home: RecordHome | None = None) -> Memory:
    return memory(MEMORY_ID, "Eats no meat.", placement=placement, home=home or RecordHome.owners())


def _call(**parameters: Any) -> ToolCall:
    """The call as acting hands it on: authorized, its label already mapped to an id."""
    request = ActionRequest(tool=KEEP_PRIVATE, parameters=parameters)
    decision = PermissionDecision.from_request(
        request,
        PermissionRuling(outcome=PermissionOutcome.ALLOW, reason="allowed"),
        id="decision:1",
        decided_at=AT,
        effect="effect:1",
    )
    return ToolCall(request=request, decision=decision)


async def _stored(placement: Placement, **home: RecordHome) -> FakeMemoryStore:
    store = FakeMemoryStore(now=lambda: AT)
    await store.add(_memory(placement, **home))
    return store


async def _run(store: FakeMemoryStore, **parameters: Any) -> ToolResult | NotDone:
    calls = KeepPrivateCalls(stores=holder(memory=store), now=lambda: ELSEWHEN)
    with in_a_work(at=AT):
        return await calls.run(_call(**({MEMORY_ARGUMENT: MEMORY_ID} | parameters)))


async def _held(store: FakeMemoryStore) -> Memory:
    record = await store.get(MEMORY_ID)
    assert isinstance(record, Memory)
    return record


def _not_done(answer: ToolResult | NotDone) -> str:
    assert isinstance(answer, NotDone), answer
    return answer.reason


# --- the declaration and its grant (§4:7) ---------------------------------------------


def test_it_is_an_inside_action_on_the_systems_own_records() -> None:
    """ADR-0292 §12:1: it changes only the system's records, safe to repeat, and no rule
    asks for approval of it (ADR-0364 §7:5)."""
    assert effects_line(KEEP_PRIVATE) == "It changes only the system's own records. Safe to repeat."
    assert approval_rule(KEEP_PRIVATE_CAPABILITY) is None
    assert KEEP_PRIVATE.discloses == ()
    assert not KEEP_PRIVATE.leaves_hub


def test_its_default_grant_allows_it_at_a_bar_of_none() -> None:
    """§4:7, ADR-0390 §4:2: narrowing is free."""
    assert KEEP_PRIVATE.default_grant == DefaultGrant(how=GrantHow.ALLOWED, bar=Sureness.NONE)


@pytest.mark.parametrize(
    "checked_for",
    [
        CheckedFor.anyone(),
        *(CheckedFor.for_person(OWNER_PERSON_ID, level) for level in Sureness),
        CheckedFor.for_person("person:p-2", Sureness.NONE),
    ],
    ids=lambda one: f"{one.kind.value}-{one.level.value}",
)
def test_the_check_allows_it_on_no_line_for_anyone_at_any_level(checked_for: CheckedFor) -> None:
    """ADR-0379 §2: the default grant covers anyone, at the least level there is."""
    outcome = check_call((), KEEP_PRIVATE, thing=None, checked_for=checked_for, met=None)
    assert outcome == CheckOutcome(kind=CheckOutcomeKind.ALLOWED_ON_NO_LINE)


def test_it_is_offered_naming_one_memory_by_its_m_label_and_nothing_else() -> None:
    """ADR-0364 §5:2: the label's pattern; the call's one argument decides which record."""
    (offered,) = offered_tools((KEEP_PRIVATE,), KEEP_PRIVATE_LABEL_ARGUMENTS)
    schema: dict[str, Any] = offered.model_dump(mode="json")["parameters"]
    assert offered.name == KEEP_PRIVATE_CAPABILITY
    assert schema["required"] == [MEMORY_ARGUMENT]
    assert schema["additionalProperties"] is False
    assert set(schema["properties"]) == {MEMORY_ARGUMENT}
    assert schema["properties"][MEMORY_ARGUMENT]["pattern"] == "^M[1-9][0-9]*$"


# --- planning's check (ADR-0307 §5:3) ---------------------------------------------------


class _Recorder:
    async def record(
        self, planning_round: PlanningRound, labels: tuple[PlanningLabel, ...]
    ) -> None:
        del planning_round, labels


async def _judged(*named: str) -> tuple[list[dict[str, Any]], list[str]]:
    """One round proposing a ``keep_private`` naming each of ``named``, and how each fared."""
    completer = FakeToolCallingCompleter.scripted(
        RoundResponse(
            calls=tuple(
                ProposedCall(
                    call_id=f"c{index}", name=KEEP_PRIVATE_CAPABILITY, arguments={"memory": one}
                )
                for index, one in enumerate(named)
            )
        )
    )
    stage = PlanningStage(
        prompt=default_prompt(PLANNING_PROMPT),
        completer=completer,
        recorder=_Recorder(),
        excerpt_chars=200,
        now=lambda: AT,
        new_id=lambda: "round:1",
    )
    planned = await stage.plan(
        PlanningInputs(
            activation_id="a1",
            place=PlaceWindow(takes_message=True, description="the hub chat"),
            capabilities=(KEEP_PRIVATE,),
            label_arguments=KEEP_PRIVATE_LABEL_ARGUMENTS,
            labels=(
                PlanningLabel(label="M1", kind=LabelKind.MEMORY, id=MEMORY_ID),
                PlanningLabel(label="S1", kind=LabelKind.STORY, id="story:s-1"),
                PlanningLabel(label="E1", kind=LabelKind.EPISODE, id="activation:a-0"),
            ),
        )
    )
    return (
        [dict(one.call.arguments) for one in planned.calls],
        [one.reason for one in planned.refused],
    )


async def test_planning_maps_a_memorys_label_to_its_id() -> None:
    calls, refused = await _judged("M1")
    assert calls == [{MEMORY_ARGUMENT: MEMORY_ID}]
    assert refused == []


async def test_a_label_never_shown_is_refused_before_authorizing() -> None:
    """§4:8: its label was not shown, so nothing reaches the store."""
    calls, refused = await _judged("M7")
    assert calls == []
    assert refused == ["'M7' names nothing you were shown"]


@pytest.mark.parametrize(
    ("label", "kind"), [("S1", "a matter"), ("E1", "an episode")], ids=["story", "episode"]
)
async def test_a_block_of_another_kind_is_refused_before_authorizing(label: str, kind: str) -> None:
    """A kind no store member narrows alone is left to a later decision, refused whole."""
    calls, refused = await _judged(label)
    assert calls == []
    assert refused == [f"'{label}' names {kind}, not a memory"]


# --- the narrowing (§4:7) ---------------------------------------------------------------


async def test_a_memory_scored_for_anyone_is_narrowed_to_its_homes_people_proposed() -> None:
    """§4:7: the home's people, setter ``PROPOSED``, at the work's clock; the rest as held."""
    store = await _stored(OPEN)
    before = await _held(store)

    answer = await _run(store)

    assert not isinstance(answer, NotDone)
    assert answer.outcome is ToolOutcome.SUCCEEDED
    assert answer.output == "kept private"
    after = await _held(store)
    assert after.placement == Placement(
        reach=home_people(RecordHome.owners()), set_by=PlacementSetter.PROPOSED, set_at=AT
    )
    assert after.placement.reach == OWNER
    # ADR-0395 §3:5: the work's write folds its say and level, the owner's at the hub
    # chat's level, into the memory's, which lowered nothing.
    assert (before.say, before.level) == (OWNERS_SAY, LOWERS_NOTHING)
    assert (after.say, after.level) == (OWNERS_SAY, Sureness.NORMAL)
    assert after.model_dump(exclude={"placement", "revision", "say", "level"}) == (
        before.model_dump(exclude={"placement", "revision", "say", "level"})
    )


async def test_a_memory_of_another_home_than_the_works_is_not_done_and_unchanged() -> None:
    """§4:8: the owner's work lands its records in the owner's domain, and a memory of the
    hub's shared things, which its sight sees, is of another home."""
    store = await _stored(OPEN, home=RecordHome.shared())

    answer = await _run(store)

    assert _not_done(answer) == (
        "it is kept for other people than this work's records are, so this work cannot "
        "change who may see it"
    )
    assert (await _held(store)).placement == OPEN


async def test_a_second_call_on_the_same_memory_is_not_done_and_writes_nothing() -> None:
    """§4:8: the narrowing would leave the score where it is."""
    store = await _stored(OPEN)
    await _run(store)
    first = await _held(store)

    answer = await _run(store)

    assert _not_done(answer) == "it is already private"
    assert await _held(store) == first


# --- the refusals (§4:8) ----------------------------------------------------------------


@pytest.mark.parametrize(
    "placement",
    [
        Placement(reach=OWNER, set_by=PlacementSetter.DERIVED, set_at=EARLIER),
        Placement(reach=OWNER, set_by=PlacementSetter.DERIVED, set_at=None),
        Placement(reach=OWNER, set_by=PlacementSetter.OWNER_ACT, set_at=EARLIER),
        Placement(reach=OWNER, set_by=PlacementSetter.PROPOSED, set_at=EARLIER),
        Placement(reach=OWNER, set_by=PlacementSetter.PROPOSED, set_at=ELSEWHEN),
        Placement(reach=PeopleSet.no_one(), set_by=PlacementSetter.OWNER_ACT, set_at=EARLIER),
        Placement(reach=PeopleSet.no_one(), set_by=PlacementSetter.PROPOSED, set_at=EARLIER),
    ],
    ids=[
        "derived",
        "derived-untimed",
        "guarded",
        "proposed",
        "proposed-later",
        "no-one-by-act",
        "no-one-proposed",
    ],
)
async def test_a_memory_already_as_private_or_narrower_is_not_done_and_unchanged(
    placement: Placement,
) -> None:
    """§4:8: leaving the score where it is, or widening it, is refused, writing nothing."""
    store = await _stored(placement)
    before = await _held(store)

    answer = await _run(store)

    assert _not_done(answer) == "it is already private"
    assert await _held(store) == before


async def test_a_memory_the_owner_widened_by_their_own_act_stays_as_they_set_it() -> None:
    """ADR-0217 §3:14, §3:15: a person's act is final over a model's proposal, so the meet
    leaves it where it is and the call writes nothing."""
    store = await _stored(UNGUARDED)
    before = await _held(store)

    answer = await _run(store)

    assert _not_done(answer) == "a person chose who may see it, and only a person changes that"
    assert await _held(store) == before


async def test_a_memory_no_longer_held_is_not_done() -> None:
    store = FakeMemoryStore(now=lambda: AT)
    assert _not_done(await _run(store)) == "that memory is no longer held"
    assert await store.export() == []


async def test_outside_a_work_nothing_is_read_or_written() -> None:
    store = await _stored(OPEN)
    calls = KeepPrivateCalls(stores=holder(memory=store), now=lambda: ELSEWHEN)

    answer = await calls.run(_call(memory=MEMORY_ID))

    assert _not_done(answer) == "it runs only inside a work"
    assert (await _held(store)).placement == OPEN


async def test_a_memory_named_by_nothing_but_spaces_is_not_done() -> None:
    store = await _stored(OPEN)
    assert _not_done(await _run(store, memory="  ")) == "the call's arguments are malformed"
    assert (await _held(store)).placement == OPEN


# --- nothing widens a score (§4:8, ADR-0372 §3:8) ---------------------------------------


@pytest.mark.parametrize(
    "said",
    [
        {MEMORY_ARGUMENT: MEMORY_ID, "audience": "anyone"},
        {MEMORY_ARGUMENT: MEMORY_ID, "reach": {"kind": "anyone"}},
        {MEMORY_ARGUMENT: MEMORY_ID, "set_by": "owner_act"},
        {MEMORY_ARGUMENT: ""},
        {MEMORY_ARGUMENT: 7},
        {MEMORY_ARGUMENT: None},
        {MEMORY_ARGUMENT: [MEMORY_ID]},
        {},
    ],
    ids=["audience", "reach", "setter", "empty", "number", "null", "list", "none"],
)
def test_a_call_carrying_anything_but_one_memory_is_no_request(said: dict[str, Any]) -> None:
    """The call's one argument names the record and nothing else is taken: a call that
    names a set, a setter or anything beside the memory fails its schema, so it is never
    authorized and never reaches the store (ADR-0306 §2:7)."""
    with pytest.raises(ValidationError, match="parameters_schema"):
        ActionRequest(tool=KEEP_PRIVATE, parameters=said)


async def test_a_narrower_score_stays_narrower() -> None:
    """§4:8: the home's people are wider than no one, so the call writes nothing."""
    narrower = Placement(reach=PeopleSet.no_one(), set_by=PlacementSetter.PROPOSED, set_at=AT)
    store = await _stored(narrower)

    await _run(store)

    assert (await _held(store)).placement == narrower


def _scores() -> list[Placement]:
    """Every score a memory of this milestone can hold, by ADR-0217 §1's table."""
    sets = (PeopleSet.anyone(), OWNER, PeopleSet.no_one())
    setters = (None, *PlacementSetter)
    instants = (None, EARLIER, ELSEWHEN)
    held: list[Placement] = []
    for reach, setter, at in itertools.product(sets, setters, instants):
        try:
            held.append(Placement(reach=reach, set_by=setter, set_at=at))
        except ValueError:
            continue
    return held


def _inside(narrower: PeopleSet, wider: PeopleSet) -> bool:
    """Whether every person ``narrower`` takes in, ``wider`` does too (this milestone's)."""
    if wider.is_anyone:
        return True
    return not narrower.is_anyone and set(narrower.people) <= set(wider.people)


@pytest.mark.parametrize("placement", _scores(), ids=repr)
async def test_whatever_a_memory_holds_the_call_never_widens_it(placement: Placement) -> None:
    """§4:8: from every score a memory can hold, what it holds after lies inside it, and
    changes at all only where nothing had narrowed it."""
    store = await _stored(placement)

    await _run(store)

    after = (await _held(store)).placement
    assert _inside(after.reach, placement.reach)
    if placement != OPEN:
        assert after == placement


# --- a write that lands meanwhile (ADR-0219 §2) ------------------------------------------


class _Racing(FakeMemoryStore):
    """A memory store where another write lands between the call's read and its write.

    ``landed`` is what that write leaves the memory's score at, ``None`` for a write that
    changes nothing but the revision; ``races`` how many of the call's writes it beats.
    """

    def __init__(self, landed: Placement | None, races: int) -> None:
        super().__init__(now=lambda: AT)
        self._landed = landed
        # Held in a list, so every bound copy of this fake counts down the one count.
        self._left = [races]

    async def write_atomic(self, writes: Sequence[MemoryWrite]) -> Sequence[str]:
        if self._left[0]:
            self._left[0] -= 1
            held = await self.get(MEMORY_ID)
            assert held is not None
            update = {} if self._landed is None else {"placement": self._landed}
            await self.add(held.model_copy(update=update))
            msg = "the memory moved under the call"
            raise MemoryStoreStaleError(msg)
        return await super().write_atomic(writes)


async def test_a_write_landing_meanwhile_is_decided_again_on_what_it_left() -> None:
    store = _Racing(landed=None, races=1)
    await store.add(_memory(OPEN))

    answer = await _run(store)

    assert not isinstance(answer, NotDone)
    assert (await _held(store)).placement.set_by is PlacementSetter.PROPOSED


async def test_an_act_landing_meanwhile_is_kept_and_nothing_is_written_over_it() -> None:
    """The owner widened it between the read and the write: their act stands."""
    store = _Racing(landed=UNGUARDED, races=1)
    await store.add(_memory(OPEN))

    answer = await _run(store)

    assert _not_done(answer) == "a person chose who may see it, and only a person changes that"
    assert (await _held(store)).placement == UNGUARDED


async def test_a_second_write_landing_meanwhile_is_not_done_and_writes_nothing() -> None:
    store = _Racing(landed=None, races=2)
    await store.add(_memory(OPEN))

    answer = await _run(store)

    assert _not_done(answer) == "the memory could not be read or written"
    assert (await _held(store)).placement == OPEN


# --- the clock a narrowing is stamped by (ADR-0026 §2, §4) ------------------------------


async def test_a_work_with_no_clock_is_stamped_by_the_runners() -> None:
    store = await _stored(OPEN)
    calls = KeepPrivateCalls(stores=holder(memory=store), now=lambda: ELSEWHEN)

    with in_a_work(at=AT) as state:
        state.clock = None
        answer = await calls.run(_call(memory=MEMORY_ID))

    assert not isinstance(answer, NotDone)
    assert (await _held(store)).placement.set_at == ELSEWHEN


@pytest.mark.parametrize(
    "reading",
    [datetime(2026, 11, 29, 12, 0), datetime.max.replace(tzinfo=UTC)],  # noqa: DTZ001 — the naive reading under test
    ids=["naive", "out-of-range"],
)
@pytest.mark.parametrize("whose", ["the-runners", "the-works"])
async def test_a_reading_no_score_can_carry_is_not_done_and_writes_nothing(
    reading: datetime, whose: str
) -> None:
    store = await _stored(OPEN)
    runners = reading if whose == "the-runners" else ELSEWHEN
    calls = KeepPrivateCalls(stores=holder(memory=store), now=lambda: runners)

    with in_a_work(at=AT) as state:
        state.clock = None if whose == "the-runners" else (lambda: reading)
        answer = await calls.run(_call(memory=MEMORY_ID))

    assert _not_done(answer) == "the memory could not be read or written"
    assert (await _held(store)).placement == OPEN


class _ClockDownError(RuntimeError):
    """The clock's own failure, which is not a reading to refuse."""


@pytest.mark.parametrize("whose", ["the-runners", "the-works"])
async def test_a_failure_of_the_clock_itself_propagates_and_writes_nothing(whose: str) -> None:
    """ADR-0026 §2: the guard covers the reading, not the invocation."""

    def broken() -> datetime:
        raise _ClockDownError

    store = await _stored(OPEN)
    calls = KeepPrivateCalls(
        stores=holder(memory=store), now=broken if whose == "the-runners" else (lambda: AT)
    )

    with in_a_work(at=AT) as state:
        state.clock = None if whose == "the-runners" else broken
        with pytest.raises(_ClockDownError):
            await calls.run(_call(memory=MEMORY_ID))

    assert (await _held(store)).placement == OPEN
