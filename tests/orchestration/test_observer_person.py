"""What the observer reads and writes of the person model (ADR-0338 §9, ADR-0342 §5:6).

Driven over the canonical fakes, the person-model store's among them, with scripted
model routes: no test makes a model call or contacts a hub. Where no store is wired the
observer is as it was (§11:2); where one is, the leaving episode's person's five fields
reach the scout and framing (§9:1), the scout's suggestions and restating findings are
recorded and kept off memory (§9:2-§9:3), framing's style mark and pin suggestion are
recorded on the memory each framed memory is held at (§9:4-§9:5), every run confirms the
pins first (§9:6), and the writer confirms them again before each retrieval, so a placed
write is made against the supports a memory's pins give it (§9:9-§9:10). No test asserts a
template's wording (ADR-0334 §9:1): the flags each instruction was rendered under, and
the steps' data, are tested instead.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast

import pytest
from observer_support import (
    AT,
    SINCE,
    Harness,
    address,
    episode,
    framed,
    framing,
    placing,
    reply,
    said,
)
from structlog.testing import capture_logs

from ai_assistant.core.errors import PersonModelStoreError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ChannelIdentity,
    FindingUnwritten,
    InputPart,
    Memory,
    MemoryChange,
    MemoryOperation,
    MemoryOperationKind,
    MemoryStanding,
    MemoryStatus,
    MemoryWriterName,
    ObservationState,
    PeopleSet,
    PersonActHow,
    PersonModelAct,
    PersonModelWrite,
    PinPart,
    Placement,
    PlacementSetter,
    ProfileField,
    ReadingCertainty,
    RecordHome,
    Say,
    SuggestionKind,
    SupportDirection,
    SupportOrigin,
    Sureness,
)
from ai_assistant.orchestration.observer.prompts import (
    OBSERVER_FRAMING_PROMPT,
    OBSERVER_SCOUT_PROMPT,
)
from ai_assistant.testing import OWNERS_SCORE, FakeModelProvider, default_prompt
from ai_assistant.testing.memories import (
    memory,
    said_support,
)
from ai_assistant.testing.person_model import FakePersonModelStore
from ai_assistant.testing.scores import OWNERS_SAY

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.protocols import PersonModelStore
    from ai_assistant.core.types import Message, PersonModel, Sight

_PANEL = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)
_CLAIM = "The user prefers window seats."
_DOORBELL = ChannelIdentity(channel_type="doorbell", instance_id="front")


async def _three(harness: Harness, *, channel: ChannelIdentity | None = None) -> None:
    """Three episodes, a minute apart: with a window of two, ``one`` has left it."""
    extra: dict[str, Any] = {} if channel is None else {"channel": channel}
    await harness.hold(
        episode(
            "one",
            at=AT - timedelta(minutes=3),
            text="I prefer window seats when I fly.",
            rounds=[said("r1", "Noted: window seats.", at=AT - timedelta(minutes=3))],
            **extra,
        ),
        episode("two", at=AT - timedelta(minutes=2), text="What time is it?"),
        episode("three", at=AT - timedelta(minutes=1), text="Thanks."),
    )


def _store(harness: Harness) -> FakePersonModelStore:
    return FakePersonModelStore(now=harness.clock)


def _as_wide_as_the_episodes(store: FakePersonModelStore) -> FakePersonModelStore:
    """``store`` with the owner's profile scored for anyone, as this module's episodes are.

    The steps are shown the profile, so what they write takes its score (ADR-0393 §4:3). On
    a hub every episode and every profile is scored for its home's people (§4:4, §4:6), so
    the profile narrows nothing; here the episodes are anyone's, and a case about where a
    write lands, not its score, holds the profile alike. No write widens a score, so the
    case sets it on the fake's own record.
    """
    held = store._people[OWNER_PERSON_ID]
    held.profile = held.profile.model_copy(update={"placement": Placement()})
    return store


def _create(**extra: Any) -> str:
    return framing(framed(_CLAIM, "P1", **extra))


def _rendered(declaration: Any, *, person: bool) -> str:
    """The instruction as the step renders it: framing declares no flag (ADR-0346 §10:1)."""
    flags = {"person": person} if declaration.flags else {}
    return str(default_prompt(declaration).render(flags=flags))


def _payload(messages: Sequence[Message]) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(messages[1].content)
    return loaded


async def _model(store: FakePersonModelStore) -> PersonModel:
    model = await store.read(OWNER_PERSON_ID)
    assert model is not None
    return model


# --- inert without a store (§11:2) ----------------------------------------------------


async def test_without_a_store_each_step_is_as_it_was_and_reads_no_new_output() -> None:
    """§11:2: no person flag, no ``person`` key, and the new output is never read."""
    harness = Harness()
    await _three(harness)
    scout = FakeModelProvider.scripted(
        reply(
            findings=[
                {
                    "claim": _CLAIM,
                    "rests_on": ["P1"],
                    "restates": {"field": "name", "value": "Leo"},
                }
            ],
            suggestions=[{"field": "name", "value": "Leo", "part": "P1"}],
        )
    )
    commit = FakeModelProvider.scripted(_create(style=True, pin=True))
    observer = harness.observer(scout=scout, commit=commit)

    outcome = await observer.run()

    assert (outcome.processed, outcome.pinned) == (1, 0)
    for provider, declaration in (
        (scout, OBSERVER_SCOUT_PROMPT),
        (commit, OBSERVER_FRAMING_PROMPT),
    ):
        (call,) = provider.calls
        assert call.messages[0].content == _rendered(declaration, person=False)
        assert "person" not in _payload(call.messages)
    # The restating marker was not read: the finding was committed as any other.
    (record,) = await harness.plans.observations([address("one")])
    (finding,) = record.findings
    assert finding.outcome is not None
    assert finding.outcome.writes


async def test_an_episode_that_is_no_persons_is_given_no_fields() -> None:
    """§2:5, §7:4: a doorbell's input is no person's, so its steps are as they were."""
    harness = Harness()
    store = _store(harness)
    await _three(harness, channel=_DOORBELL)
    scout = FakeModelProvider.scripted(
        reply(
            findings=[{"claim": _CLAIM, "rests_on": ["P1"]}],
            suggestions=[{"field": "name", "value": "Leo", "part": "P1"}],
        )
    )
    commit = FakeModelProvider.scripted(_create(style=True))
    observer = harness.observer(scout=scout, commit=commit, person_model=store)

    await observer.run()

    for provider, declaration in (
        (scout, OBSERVER_SCOUT_PROMPT),
        (commit, OBSERVER_FRAMING_PROMPT),
    ):
        (call,) = provider.calls
        assert call.messages[0].content == _rendered(declaration, person=False)
        assert "person" not in _payload(call.messages)
    model = await _model(store)
    assert (model.suggestions, model.style_marks) == ((), ())


# --- the five fields reach both steps (§9:1) ------------------------------------------


async def test_both_steps_are_given_the_persons_five_fields_first() -> None:
    """§7:4, §9:1, §3:9: the fields, each set or not, under the person flag."""
    harness = Harness()
    store = _store(harness)
    await store.set_field(
        OWNER_PERSON_ID,
        ProfileField.NAME,
        "Robin Vale",
        act=_PANEL,
        placement=OWNERS_SCORE,
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
    )
    await _three(harness)
    scout = FakeModelProvider.scripted(reply(findings=[{"claim": _CLAIM, "rests_on": ["P1"]}]))
    commit = FakeModelProvider.scripted(_create())
    observer = harness.observer(scout=scout, commit=commit, person_model=store)

    await observer.run()

    fields = {
        "name": "Robin Vale",
        "address": None,
        "assistant_name": None,
        "time_zone": None,
        "language": None,
    }
    for provider, declaration in (
        (scout, OBSERVER_SCOUT_PROMPT),
        (commit, OBSERVER_FRAMING_PROMPT),
    ):
        (call,) = provider.calls
        assert call.messages[0].content == _rendered(declaration, person=True)
        payload = _payload(call.messages)
        assert next(iter(payload)) == "person", "ahead of what changes from call to call"
        assert payload["person"] == fields


async def test_a_store_that_cannot_be_read_fails_the_attempt_before_any_call() -> None:
    """§9:3: no step decides without the fields it is owed; the episode waits."""
    harness = Harness()
    store = _store(harness)
    await _three(harness)
    scout = FakeModelProvider.scripted()
    observer = harness.observer(
        scout=scout, person_model=cast("PersonModelStore", _FailingReads(store))
    )

    outcome = await observer.run()

    assert outcome.waiting == 1
    assert scout.calls == []
    (record,) = await harness.plans.observations([address("one")])
    assert record.state is ObservationState.WAITING


class _FailingReads:
    """The fake person-model store, whose ``read`` alone fails as a store fault would.

    Bound to a sight, it fails the same way (ADR-0383 §7:1): the observer reads a person's
    fields through the store bound to the episode's sight.
    """

    def __init__(self, store: FakePersonModelStore) -> None:
        self._store = store

    def bound(self, sight: Sight) -> _FailingReads:
        return _FailingReads(self._store.bound(sight))

    async def read(self, person_id: str) -> PersonModel | None:
        msg = "the person-model store cannot be read"
        raise PersonModelStoreError(msg)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._store, name)


# --- field suggestions and restating findings (§9:2-§9:3) -----------------------------


async def test_the_scouts_suggestion_is_recorded_pending_on_the_part_it_rests_on() -> None:
    """§9:2, §7:9: the field, the value, the episode, the part and its origin, by code."""
    harness = Harness()
    store = _store(harness)
    await _three(harness)
    scout = FakeModelProvider.scripted(
        reply(
            findings=[],
            suggestions=[
                {"field": "time_zone", "value": "Europe/Lisbon", "part": "P1"},
                # Dropped: no such field; a later episode's part; the assistant's words;
                # no part; and an entry that is no object.
                {"field": "pronouns", "value": "they", "part": "P1"},
                {"field": "name", "value": "Robin", "part": "P3"},
                {"field": "name", "value": "Robin", "part": "P2"},
                {"field": "language", "value": "Português"},
                "Europe/Lisbon",
            ],
        )
    )
    observer = harness.observer(scout=scout, person_model=store)

    outcome = await observer.run()

    assert outcome.processed == 1
    (suggestion,) = (await _model(store)).suggestions
    proposed = suggestion.proposed
    assert (proposed.kind, proposed.field, proposed.value) == (
        SuggestionKind.FIELD,
        ProfileField.TIME_ZONE,
        "Europe/Lisbon",
    )
    assert proposed.episode_id == address("one")
    assert proposed.part == InputPart(episode=address("one"))
    assert proposed.origin is SupportOrigin.USER_MESSAGE


async def test_an_invalid_value_is_refused_by_the_store_and_the_run_goes_on() -> None:
    """§3:2: a zone ``zoneinfo`` does not resolve is no suggestion; the episode is processed."""
    harness = Harness()
    store = _store(harness)
    await _three(harness)
    scout = FakeModelProvider.scripted(
        reply(findings=[], suggestions=[{"field": "time_zone", "value": "Mars/Base", "part": "P1"}])
    )
    observer = harness.observer(scout=scout, person_model=store)

    outcome = await observer.run()

    assert outcome.processed == 1
    assert (await _model(store)).suggestions == ()


async def test_a_finding_that_only_restates_a_field_becomes_a_suggestion_not_a_memory() -> None:
    """§9:3: never committed, nothing kept, and a suggestion where the profile lacks it."""
    harness = Harness()
    store = _store(harness)
    await _three(harness)
    scout = FakeModelProvider.scripted(
        reply(
            findings=[
                {
                    "claim": "The user wants to be called Leo.",
                    "rests_on": ["P1"],
                    "restates": {"field": "address", "value": "Leo"},
                }
            ]
        )
    )
    commit = FakeModelProvider.scripted()  # never called
    observer = harness.observer(scout=scout, commit=commit, person_model=store)

    outcome = await observer.run()

    assert outcome.processed == 1
    assert commit.calls == []
    (record,) = await harness.plans.observations([address("one")])
    (finding,) = record.findings
    assert finding.outcome is not None
    assert finding.outcome.unwritten is FindingUnwritten.NOT_KEPT
    assert [one for one in await harness.memory.export() if isinstance(one, Memory)] == []
    (suggestion,) = (await _model(store)).suggestions
    assert (suggestion.proposed.field, suggestion.proposed.value) == (ProfileField.ADDRESS, "Leo")


async def test_a_restated_value_the_profile_holds_writes_nothing() -> None:
    """§9:3: where the profile holds the value, nothing is written at all."""
    harness = Harness()
    store = _store(harness)
    await store.set_field(
        OWNER_PERSON_ID,
        ProfileField.ADDRESS,
        "Leo",
        act=_PANEL,
        placement=OWNERS_SCORE,
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
    )
    await _three(harness)
    scout = FakeModelProvider.scripted(
        reply(
            findings=[
                {
                    "claim": "The user goes by Leo.",
                    "rests_on": ["P1"],
                    "restates": {"field": "address", "value": "Leo"},
                }
            ]
        )
    )
    observer = harness.observer(scout=scout, person_model=store)

    await observer.run()

    assert (await _model(store)).suggestions == ()
    assert [one for one in await harness.memory.export() if isinstance(one, Memory)] == []


async def test_a_malformed_restating_marker_leaves_the_finding_to_be_committed() -> None:
    """Every new output is optional: one that is no field and value marks nothing."""
    harness = Harness()
    store = _store(harness)
    await _three(harness)
    scout = FakeModelProvider.scripted(
        reply(findings=[{"claim": _CLAIM, "rests_on": ["P1"], "restates": "name"}])
    )
    commit = FakeModelProvider.scripted(_create())
    observer = harness.observer(scout=scout, commit=commit, person_model=store)

    await observer.run()

    assert len(commit.calls) == 1
    assert [one.content for one in await harness.memory.export() if isinstance(one, Memory)] == [
        _CLAIM
    ]


# --- style marks and pin suggestions (§9:4-§9:5) --------------------------------------


async def test_framings_style_and_pin_are_recorded_on_the_memory_it_created() -> None:
    """§9:4, §9:5: a style mark and a pending pin suggestion, on the new memory alone."""
    harness = Harness()
    store = _store(harness)
    await _three(harness)
    scout = FakeModelProvider.scripted(reply(findings=[{"claim": _CLAIM, "rests_on": ["P1"]}]))
    commit = FakeModelProvider.scripted(_create(style=True, pin=True))
    observer = harness.observer(scout=scout, commit=commit, person_model=store)

    await observer.run()

    (created,) = [one for one in await harness.memory.export() if isinstance(one, Memory)]
    model = await _model(store)
    (mark,) = model.style_marks
    assert mark.memory_id == created.id
    (suggestion,) = model.suggestions
    assert suggestion.proposed.kind is SuggestionKind.PIN
    assert suggestion.proposed.memory_id == created.id
    assert suggestion.proposed.episode_id == address("one")


async def test_style_and_pin_left_out_or_false_record_nothing() -> None:
    """Their absence means nothing to record, and so does any value but ``true``."""
    harness = Harness()
    store = _store(harness)
    await _three(harness)
    scout = FakeModelProvider.scripted(reply(findings=[{"claim": _CLAIM, "rests_on": ["P1"]}]))
    commit = FakeModelProvider.scripted(_create(style="yes", pin=False))
    observer = harness.observer(scout=scout, commit=commit, person_model=store)

    await observer.run()

    model = await _model(store)
    assert (model.style_marks, model.suggestions) == ((), ())


async def test_a_mark_the_person_removed_is_not_made_again() -> None:
    """§5:3, §9:4: the store keeps a removed mark, so a later commit marks nothing."""
    harness = Harness()
    store = _as_wide_as_the_episodes(_store(harness))
    held = memory("m-seat", _CLAIM, said_support(address("one")))
    await harness.hold(held)
    marked = await store.add_style_mark(OWNER_PERSON_ID, "m-seat", placement=OWNERS_SCORE)
    assert marked.record_id is not None
    await store.remove_style_mark(OWNER_PERSON_ID, marked.record_id)
    await _three(harness)
    scout = FakeModelProvider.scripted(reply(findings=[{"claim": _CLAIM, "rests_on": ["P1"]}]))
    commit = FakeModelProvider.scripted(
        _create(style=True), placing(("M1", "restates", "The same claim."))
    )
    observer = harness.observer(scout=scout, commit=commit, person_model=store)

    await observer.run()

    model = await _model(store)
    assert model.standing_marks == ()
    assert len(model.style_marks) == 1


# --- the pin pass (§9:6, §9:10) -------------------------------------------------------


async def _pinned(harness: Harness, store: FakePersonModelStore, held: Memory) -> str:
    await harness.hold(held)
    written = await store.add_pin(OWNER_PERSON_ID, held.id, act=_PANEL, placement=OWNERS_SCORE)
    assert written.record_id is not None
    return written.record_id


async def _held(harness: Harness, memory_id: str) -> Memory:
    found = (await harness.memory.get_history([memory_id])).get(memory_id)
    assert found is not None
    return found


async def test_a_run_confirms_each_own_pin_with_no_model_call() -> None:
    """§9:6, §4:4: a ``pinned`` support, its ``when`` the pin's, added once."""
    harness = Harness()
    store = _store(harness)
    pin = await _pinned(harness, store, memory("m-veg", "The user is vegetarian."))
    pinned_at = (await _model(store)).pins[0].pinned_at
    harness.clock.advance(timedelta(minutes=5))
    observer = harness.observer(person_model=store)  # scripted with no replies

    first = await observer.run()
    second = await observer.run()

    assert (first.pinned, second.pinned) == (1, 0)
    held = await _held(harness, "m-veg")
    support = held.support_at(PinPart(pin=pin))
    assert support is not None
    assert support.origin is SupportOrigin.PINNED
    assert support.direction is SupportDirection.FOR
    assert support.backs_as_worded
    assert support.how_sure is ReadingCertainty.SURE
    assert (support.when, support.about_when) == (pinned_at, None)
    assert support.added_by is MemoryWriterName.OBSERVER
    assert held.operations[-1].kind is MemoryOperationKind.ADD_SUPPORT
    assert held.operations[-1].cites == PinPart(pin=pin)
    assert held.standing is MemoryStanding.CONFIRMED
    assert len(held.operations) == 2, "the second run added nothing"


async def test_a_removed_pin_and_a_retired_memory_still_earn_the_support() -> None:
    """§4:5, §4:7, §9:10, ADR-0342 §5:6: read whatever its status, removed or not."""
    harness = Harness()
    store = _store(harness)
    held = memory("m-veg", "The user is vegetarian.", said_support(address("held")))
    pin = await _pinned(harness, store, held)
    await store.remove_pin(OWNER_PERSON_ID, pin)
    stored = await _held(harness, "m-veg")
    await harness.writer.apply(
        MemoryChange(
            memory=stored,
            operation=MemoryOperation(
                kind=MemoryOperationKind.END,
                cites=stored.supports[0].points_at,
                at=AT,
                by=MemoryWriterName.OBSERVER,
            ),
        )
    )
    observer = harness.observer(person_model=store)

    outcome = await observer.run()

    assert outcome.pinned == 1
    retired = await _held(harness, "m-veg")
    assert retired.status is MemoryStatus.ENDED
    assert retired.support_at(PinPart(pin=pin)) is not None


async def test_a_pin_the_owner_made_on_another_persons_behalf_earns_nothing() -> None:
    """§4:3: only a pin a person made on their own profile confirms the wording."""
    harness = Harness()
    store = _store(harness)
    await harness.hold(memory("m-veg", "The user is vegetarian."))
    other = PersonModelAct(how=PersonActHow.PANEL, by="person:someone-else")
    await store.add_pin(OWNER_PERSON_ID, "m-veg", act=other, placement=OWNERS_SCORE)
    observer = harness.observer(person_model=store)

    outcome = await observer.run()

    assert outcome.pinned == 0
    assert len((await _held(harness, "m-veg")).supports) == 1


async def test_a_pin_on_a_memory_the_store_does_not_hold_is_passed_over() -> None:
    """§9:6, ADR-0342 §5:4: held exactly where the history read returns it."""
    harness = Harness()
    store = _store(harness)
    await store.add_pin(OWNER_PERSON_ID, "m-forgotten", act=_PANEL, placement=OWNERS_SCORE)
    observer = harness.observer(person_model=store)

    outcome = await observer.run()

    assert outcome.pinned == 0


async def test_the_pass_runs_whatever_the_budget_and_before_the_episodes() -> None:
    """§9:6, ADR-0329 §16:9: it counts toward no budget, so a held run still confirms."""
    harness = Harness()
    store = _store(harness)
    pin = await _pinned(harness, store, memory("m-veg", "The user is vegetarian."))
    await _three(harness)
    scout = FakeModelProvider.scripted()
    observer = harness.observer(scout=scout, person_model=store, daily_calls=0)

    outcome = await observer.run()

    assert outcome.held
    assert outcome.pinned == 1
    assert scout.calls == []
    assert (await _held(harness, "m-veg")).support_at(PinPart(pin=pin)) is not None


async def test_a_pass_that_cannot_read_the_pins_is_tried_again_on_the_next_run() -> None:
    """§9:6: a failure leaves the pin for the next run, which confirms it."""
    harness = Harness()
    store = _store(harness)
    await _pinned(harness, store, memory("m-veg", "The user is vegetarian."))
    observer = harness.observer(person_model=store)
    store.fail_next()

    first = await observer.run()
    second = await observer.run()

    assert (first.pinned, second.pinned) == (0, 1)


# --- the pins before each placed write (§9:9) -----------------------------------------


async def test_a_pin_made_since_the_runs_pass_is_confirmed_before_its_memory_is_placed() -> None:
    """§9:9: the writer runs the pass strictly before each retrieval, so no placement is
    stale on a pin's support, and the write is made against the standing the pin gives."""
    harness = Harness()
    store = _as_wide_as_the_episodes(_store(harness))
    await _three(harness)
    held = memory("m-seat", _CLAIM, said_support(address("past")))
    await harness.hold(episode("past", at=SINCE - timedelta(days=1), text="Window seats."), held)
    scout = FakeModelProvider.scripted(reply(findings=[{"claim": _CLAIM, "rests_on": ["P1"]}]))
    shown: list[dict[str, Any]] = []

    def answer(messages: Sequence[Message]) -> str:
        payload = _payload(messages)
        if "claim" in payload:
            return _create()
        shown.append(payload)
        return placing(("M1", "restates", "The same claim."))

    observer = harness.observer(
        scout=scout, commit=FakeModelProvider(reply=answer), person_model=store
    )
    pin = None

    async def pin_between() -> None:
        nonlocal pin
        written = await store.add_pin(OWNER_PERSON_ID, "m-seat", act=_PANEL, placement=OWNERS_SCORE)
        pin = written.record_id

    # The run's own pass finds nothing; the pin is made after it, before the episode.
    run_pass = observer._pin_pass

    async def passing_then_pinning() -> int:
        added = await run_pass()
        await pin_between()
        return added

    observer._pin_pass = passing_then_pinning  # type: ignore[method-assign]

    outcome = await observer.run()

    assert outcome.processed == 1
    assert pin is not None
    seat = await _held(harness, "m-seat")
    assert seat.support_at(PinPart(pin=pin)) is not None
    (stored,) = shown[0]["stored"]
    assert stored["stands"] == "you confirmed this wording", "placed against the pin's support"


class _FailingMarksOnce:
    """The fake person-model store, whose first style mark fails as a store fault would.

    Bound to a sight, it shares whether it has failed with the store it was bound from
    (ADR-0383 §7:1), so one mark fails across every binding.
    """

    def __init__(self, store: FakePersonModelStore, failed: list[bool] | None = None) -> None:
        self._store = store
        self._failed = [False] if failed is None else failed

    def bound(self, sight: Sight) -> _FailingMarksOnce:
        return _FailingMarksOnce(self._store.bound(sight), self._failed)

    async def add_style_mark(
        self, person_id: str, memory_id: str, *, placement: Placement
    ) -> PersonModelWrite:
        if not self._failed[0]:
            self._failed[0] = True
            msg = "the person-model store cannot be written"
            raise PersonModelStoreError(msg)
        return await self._store.add_style_mark(person_id, memory_id, placement=placement)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._store, name)


async def test_a_mark_the_store_failed_is_made_when_the_retry_adds_to_the_memory() -> None:
    """§9:4-§9:5, ADR-0329 §16:4: the attempt fails, and the episode stays to be retried.

    The memory the first attempt created is retrieved again by the retry, by an observer
    built afresh over the same stores, and placed as restated, so the framed memory is
    held at it: that memory, as framing judged it, is marked.
    """
    harness = Harness()
    store = _store(harness)
    await _three(harness)
    first = harness.observer(
        scout=FakeModelProvider.scripted(reply(findings=[{"claim": _CLAIM, "rests_on": ["P1"]}])),
        commit=FakeModelProvider.scripted(_create(style=True, pin=True)),
        person_model=cast("PersonModelStore", _FailingMarksOnce(store)),
    )

    failed = await first.run()

    assert (failed.processed, failed.waiting) == (0, 1)
    assert (await _model(store)).style_marks == ()
    (created,) = [one for one in await harness.memory.export() if isinstance(one, Memory)]
    harness.clock.advance(timedelta(minutes=2))  # past the first backoff
    restarted = harness.observer(
        commit=FakeModelProvider.scripted(
            _create(style=True, pin=True), placing(("M1", "restates", "The same claim."))
        ),
        person_model=store,
    )

    retried = await restarted.run()

    assert retried.processed == 1
    model = await _model(store)
    assert [one.memory_id for one in model.style_marks] == [created.id]
    assert [one.proposed.memory_id for one in model.suggestions] == [created.id]


async def test_a_pin_on_a_stored_memory_carries_that_memorys_voices() -> None:
    """ADR-0407 §4:6: framing asks a pin on a memory placed as restating a stored one, which
    holds anyone's voice at none; the pin suggestion rests on that stored memory, so it
    carries its voices with the framed memory's, never the framed memory's alone."""
    harness = Harness()
    store = _as_wide_as_the_episodes(_store(harness))
    held = memory("m-seat", _CLAIM, said_support(address("one")))
    await harness.hold(held.model_copy(update={"say": Say.a_stranger(), "level": Sureness.NONE}))
    await _three(harness)
    scout = FakeModelProvider.scripted(reply(findings=[{"claim": _CLAIM, "rests_on": ["P1"]}]))
    commit = FakeModelProvider.scripted(
        _create(pin=True), placing(("M1", "restates", "The same claim."))
    )
    observer = harness.observer(scout=scout, commit=commit, person_model=store)

    await observer.run()

    (suggestion,) = (await _model(store)).suggestions
    assert suggestion.proposed.memory_id == "m-seat"
    assert (suggestion.say, suggestion.level) == (Say.owner_with_a_stranger(), LOWERS_NOTHING)


# --- names of another home (ADR-0383 §4:7, §5:2) --------------------------------------------


async def test_an_episode_of_another_home_than_its_persons_writes_no_suggestion_or_mark() -> None:
    """A suggestion and a mark are their person's domain's, and name the leaving episode
    and a memory written from it, here of the shared things: none is written, and the
    episode is processed all the same."""
    harness = Harness()
    store = _store(harness)
    await _three(harness)
    one = await harness.memory.get(address("one"))
    assert one is not None
    await harness.memory.delete(address("one"))
    await harness.hold(one.model_copy(update={"home": RecordHome.shared()}))
    scout = FakeModelProvider.scripted(
        reply(
            findings=[{"claim": _CLAIM, "rests_on": ["P1"]}],
            suggestions=[{"field": "time_zone", "value": "Europe/Lisbon", "part": "P1"}],
        )
    )
    commit = FakeModelProvider.scripted(_create(style=True, pin=True))
    observer = harness.observer(scout=scout, commit=commit, person_model=store)

    with capture_logs() as logs:
        outcome = await observer.run()

    assert outcome.processed == 1
    (created,) = [one for one in await harness.memory.export() if isinstance(one, Memory)]
    assert created.home == RecordHome.shared()
    model = await _model(store)
    assert (model.style_marks, model.suggestions) == ((), ())
    assert {one["stage"] for one in logs if one.get("reason") == "another_home"} == {
        "suggestion",
        "mark",
    }


async def test_a_pin_on_a_memory_of_another_home_earns_no_support() -> None:
    """§4:7: the support would point at the owner's pin from a memory of the shared things."""
    harness = Harness()
    store = _store(harness)
    await _pinned(
        harness, store, memory("m-wifi", "The wifi is downstairs.", home=RecordHome.shared())
    )
    await _pinned(harness, store, memory("m-veg", "The user is vegetarian."))
    observer = harness.observer(person_model=store)

    outcome = await observer.run()

    assert outcome.pinned == 1
    assert len((await _held(harness, "m-wifi")).supports) == 1
    assert len((await _held(harness, "m-veg")).supports) == 2


async def test_no_mark_names_a_memory_of_another_home_whose_validity_has_closed() -> None:
    """§4:7: a memory kept as history, its end already past (ADR-0345 §6:2), is still the
    shared things', which a live read would leave out; the history read judges it."""
    harness = Harness()
    store = _store(harness)
    await _three(harness)
    one = await harness.memory.get(address("one"))
    assert one is not None
    await harness.memory.delete(address("one"))
    await harness.hold(one.model_copy(update={"home": RecordHome.shared()}))
    end = (AT - timedelta(days=1)).isoformat()
    scout = FakeModelProvider.scripted(reply(findings=[{"claim": _CLAIM, "rests_on": ["P1"]}]))
    commit = FakeModelProvider.scripted(
        framing(
            {
                "wording": _CLAIM,
                "supports": [
                    {
                        "part": "P1",
                        "direction": "for",
                        "backs_as_worded": True,
                        "how_sure": "sure",
                        "about_when": end,
                    }
                ],
                "subjects": [],
                "involved": [],
                "valid_until": end,
                "style": True,
            }
        )
    )
    observer = harness.observer(scout=scout, commit=commit, person_model=store)

    with capture_logs() as logs:
        outcome = await observer.run()

    assert outcome.processed == 1
    (created,) = [one for one in await harness.memory.export() if isinstance(one, Memory)]
    assert created.home == RecordHome.shared()
    assert created.validity.valid_until is not None
    assert await harness.memory.get_many([created.id]) == {}, "a live read leaves it out"
    assert (await _model(store)).style_marks == ()
    assert [one["stage"] for one in logs if one.get("reason") == "another_home"] == ["mark"]


@pytest.mark.parametrize("profile", ["as-created", "narrowed-to-no-one"])
async def test_what_the_observer_writes_is_scored_for_the_meet_of_what_it_was_written_from(
    profile: str,
) -> None:
    """ADR-0393 §4:3: a producer's record; the person's profile it was shown among its sources.

    A suggestion, a style mark and a pin suggestion each take the meet of the person's
    domain's people, the episode's reading, the profile, and, for a mark, what it framed:
    the owner's people while every episode is (§4:4), and no one's where the profile is.
    """
    harness = Harness()
    store = _store(harness)
    if profile == "narrowed-to-no-one":
        no_one = Placement(
            reach=PeopleSet.no_one(), set_by=PlacementSetter.DERIVED, set_at=harness.clock()
        )
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.ASSISTANT_NAME,
            "Iris",
            act=PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID),
            placement=no_one,
            say=OWNERS_SAY,
            level=LOWERS_NOTHING,
        )
    await _three(harness)
    scout = FakeModelProvider.scripted(
        reply(
            findings=[{"claim": _CLAIM, "rests_on": ["P1"]}],
            suggestions=[{"field": "time_zone", "value": "Europe/Lisbon", "part": "P1"}],
        )
    )
    commit = FakeModelProvider.scripted(_create(style=True, pin=True))
    observer = harness.observer(scout=scout, commit=commit, person_model=store)

    await observer.run()

    model = await _model(store)
    scores = [
        *(one.placement for one in model.suggestions),
        *(one.placement for one in model.style_marks),
    ]
    assert len(scores) == 3
    wanted = PeopleSet.no_one() if profile == "narrowed-to-no-one" else PeopleSet.owner()
    assert {one.reach for one in scores} == {wanted}
    assert {one.set_by for one in scores} == {PlacementSetter.DERIVED}
    # The memory written from the same steps, and the record of what the run did, take
    # the profile's score too: each is written from what the steps were shown.
    (created,) = [one for one in await harness.memory.export() if isinstance(one, Memory)]
    (record,) = await harness.plans.observations([address("one")])
    assert created.placement.reach == wanted
    assert record.placement.reach == wanted
    assert {one.supply.reach for one in record.findings if one.supply is not None} == {wanted}


@pytest.mark.parametrize("profile", ["as-created", "written-by-a-weak-work"])
async def test_what_the_observer_writes_carries_what_it_rests_on_not_the_profile(
    profile: str,
) -> None:
    """ADR-0407 §4:6: the profile the steps were shown is read for context, not what a
    record's text restates or rests on, so it adds no voice. A field suggestion carries
    its part's voices, a pin suggestion its memory's, and the memory and the observation
    record the parts they rest on: the owner's words here, whatever the profile holds."""
    harness = Harness()
    store = _store(harness)
    if profile == "written-by-a-weak-work":
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.ASSISTANT_NAME,
            "Iris",
            act=PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID),
            placement=OWNERS_SCORE,
            say=Say.owner_with_a_stranger(),
            level=Sureness.WEAK,
        )
    await _three(harness)
    scout = FakeModelProvider.scripted(
        reply(
            findings=[{"claim": _CLAIM, "rests_on": ["P1"]}],
            suggestions=[{"field": "time_zone", "value": "Europe/Lisbon", "part": "P1"}],
        )
    )
    commit = FakeModelProvider.scripted(_create(pin=True))
    observer = harness.observer(scout=scout, commit=commit, person_model=store)

    await observer.run()

    said = {(one.proposed.kind, one.say, one.level) for one in (await _model(store)).suggestions}
    (created,) = [one for one in await harness.memory.export() if isinstance(one, Memory)]
    (record,) = await harness.plans.observations([address("one")])
    # The owner's words in the episode, which carry the episode's own say and level.
    wanted = (OWNERS_SAY, LOWERS_NOTHING)
    assert (created.say, created.level) == wanted, profile
    assert said == {
        (SuggestionKind.FIELD, *wanted),
        (SuggestionKind.PIN, *wanted),
    }
    assert (record.say, record.level) == wanted
