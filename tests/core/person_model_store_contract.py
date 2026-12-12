"""Shared conformance suite for the PersonModelStore Protocol (ADR-0338 §10).

Every ``PersonModelStore`` implementation must pass this suite (CONTRIBUTING, "Protocol
conformance suites"). A concrete test subclasses :class:`PersonModelStoreContract` and
supplies one fixture, ``factory``, which builds a subject as first created: holding the
owner, with a chosen bound on a text field's length and a chosen clock.

The cases follow the contract: one person, the owner (§2:1); a field's write, validated
and logged in the same step (§3:2-§3:5, §10:2); pins and style marks, each a pointer kept
when removed (§4:1-§4:2, §4:7, §5:3); suggestions, and their acceptance by any route
(§8:9, §9:2, §9:5); pointers only (§10:3); and the export and the clear (§10:5). What only
a persistent store owes — the file's mode, surviving a reopen, its upgrade under
ADR-0326, a backend fault — is the store's own test.

Named ``*_contract`` (not ``test_*``) so pytest collects it only via a ``Test``-prefixed
subclass.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import count
from typing import TYPE_CHECKING, Final, Protocol, cast
from zoneinfo import ZoneInfo

import pytest
import structlog

from ai_assistant.core.errors import PersonModelStoreError
from ai_assistant.core.protocols import PersonModelStore
from ai_assistant.core.types import (
    ADDS_NO_ONE,
    HUB_ENTITY_ID,
    HUB_STAMP,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    InputPart,
    InputSender,
    PeopleSet,
    PersonActHow,
    PersonModelAct,
    PersonModelRefusal,
    PersonModelWrite,
    PersonModelWriteKind,
    PersonRole,
    ProfileField,
    ProfilePart,
    ProposedSuggestion,
    QuestionPart,
    RecordHome,
    Say,
    Score,
    Sight,
    SightBoundKind,
    SightMode,
    Stamp,
    SuggestionKind,
    SuggestionState,
    SupportOrigin,
    Sureness,
    Viewers,
    ViewersKind,
    converted_score,
    derived_home,
    derived_level,
    derived_reach,
    derived_say,
    holders_of,
    narrowed_to_the_meet,
    privacy_of,
    profile_score,
    scores_together,
)
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.scores import OWNERS_SAY, OWNERS_STAMPS
from sight_equivalence import AN_ENTITY, OWN_ACTIVATION, SIGHTS, ReadCall, assert_answers_alike

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from ai_assistant.core.types import LevelField, PersonModel, PersonModelExport, SayField

pytestmark = pytest.mark.anyio

#: The bound on a text field's length every case builds its subject with.
FIELD_CHARS: Final = 40

#: A person the store does not hold.
STRANGER: Final = "person:someone-else"

MEMORY: Final = "memory:diet"
OTHER_MEMORY: Final = "memory:sister"
EPISODE: Final = "activation:act-1"

#: The hub's score, and a score of Unknown's voice at anyone (ADR-0417 §4), beside the owner's.
HUB_SCORE: Final = Score.of(HUB_STAMP)
A_STRANGERS: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))
#: An entity other than the hub, as a viewer (ADR-0417 §3:1).
_PROVIDER: Final = "entity:provider"
#: The owner at normal, seen by anyone.
OWNERS_SCORE_ANYONE: Final = Score.of(
    Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
)

#: Scores no write may carry (ADR-0417 §10:2), and one that is no score at all.
REFUSED_SCORES: Final[dict[str, Score]] = {
    "another-person-speaks": Score.of(
        Stamp(speaker=STRANGER, viewers=Viewers.named((STRANGER,)), sureness=Sureness.NORMAL)
    ),
    "a-stamp-built-round-validation": Score.model_construct(
        stamps=(
            Stamp.model_construct(
                speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.STRONG
            ),
        )
    ),
    "a-stamp-twice": Score.model_construct(stamps=(HUB_STAMP, HUB_STAMP)),
    "stamps-out-of-order": Score.model_construct(
        stamps=(
            Stamp(
                speaker=OWNER_PERSON_ID,
                viewers=Viewers.named((OWNER_PERSON_ID,)),
                sureness=Sureness.NORMAL,
            ),
            HUB_STAMP,
        )
    ),
    "not-a-score": cast("Score", OWNERS_SCORE),
}

#: Two says beside the owner's that a record's score may give (ADR-0417 §9's derivations).
A_STRANGER: Final = Say.a_stranger()
OWNER_WITH_A_STRANGER: Final = Say.owner_with_a_stranger()

#: A say and level pair, as a built write was handed them.
type Said = tuple[SayField, LevelField]

#: The owner's own act's (ADR-0395 §3), and a work's holding a stranger at weak.
OWNERS: Final[Said] = (Say.owner(), LOWERS_NOTHING)
WEAK_WORK: Final[Said] = (Say.owner_with_a_stranger(), Sureness.WEAK)

#: The owner's own act's say and level as a score derives them back: §9's conversion reads
#: ``LOWERS_NOTHING`` beside a person as ``normal`` (ADR-0417 §9, ADR-0414 §2:8).
OWNERS_READ: Final[Said] = (Say.owner(), Sureness.NORMAL)


def scored(said: Said) -> Score:
    """The score §9's conversion gives a write the owner's home's people place (§9:3).

    Args:
        said: The say and level a built write carried.

    Returns:
        The score.
    """
    return converted_score(said[0], said[1], OWNERS_SCORE)


#: A work's holding a stranger at weak, as one score.
WEAK_WORK_SCORE: Final = scored(WEAK_WORK)

PANEL: Final = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)
SEED: Final = PersonModelAct(how=PersonActHow.SEED)
BY_A_YES: Final = PersonModelAct(
    how=PersonActHow.APPROVAL,
    by=OWNER_PERSON_ID,
    approval=QuestionPart(round="round:r1", part=1),
    episode_id=EPISODE,
)

#: A yes on a card, run by its ticket: the act names the request, and the episode is the
#: approval's own, where the yes was given (ADR-0362 §2:1).
APPROVAL_EPISODE: Final = "activation:act-approval"
BY_A_TICKET: Final = PersonModelAct(
    how=PersonActHow.APPROVAL,
    by=OWNER_PERSON_ID,
    request="q-1",
    episode_id=APPROVAL_EPISODE,
)

WRITTEN: Final = PersonModelWriteKind.WRITTEN
UNCHANGED: Final = PersonModelWriteKind.UNCHANGED
REFUSED: Final = PersonModelWriteKind.REFUSED


def field_suggestion(
    field: ProfileField, value: str, *, episode: str = EPISODE
) -> ProposedSuggestion:
    """A field suggestion resting on the user's own message in ``episode``.

    Args:
        field: The field.
        value: Its value.
        episode: The episode it rests on.

    Returns:
        The suggestion.
    """
    return ProposedSuggestion(
        kind=SuggestionKind.FIELD,
        field=field,
        value=value,
        episode_id=episode,
        part=InputPart(episode=episode),
        origin=SupportOrigin.USER_MESSAGE,
    )


def pin_suggestion(memory_id: str) -> ProposedSuggestion:
    """A pin suggestion for ``memory_id``.

    Args:
        memory_id: The memory.

    Returns:
        The suggestion.
    """
    return ProposedSuggestion(kind=SuggestionKind.PIN, memory_id=memory_id, episode_id=EPISODE)


def ticking(start: datetime | None = None) -> Callable[[], datetime]:
    """A clock that reads one second later each time.

    Args:
        start: Its first reading.

    Returns:
        The clock.
    """
    first = start or datetime(2026, 10, 21, 9, 0, tzinfo=UTC)
    seconds = count()
    return lambda: first + timedelta(seconds=next(seconds))


#: The owner's sights, one for each domain an owner's act may name and one for none
#: (ADR-0385 §3:3), by name.
_OWNERS_ACTS: Final[dict[str, Sight]] = {
    "from-none": Sight.of_owners_act(None),
    "from-the-owners-domain": Sight.of_owners_act(RecordHome.owners()),
    "from-the-shared-things": Sight.of_owners_act(RecordHome.shared()),
}


class PersonModelStoreFactory(Protocol):
    """Builds a subject as first created, holding the owner."""

    def __call__(
        self, *, field_chars: int = ..., now: Callable[[], datetime] | None = ...
    ) -> PersonModelStore:
        """Build a subject.

        Args:
            field_chars: The bound on a text field's length.
            now: The clock it records instants from, or ``None`` for its own.
        """
        ...


async def owner(store: PersonModelStore) -> PersonModel:
    """The owner's model, which every case's subject holds.

    Args:
        store: The subject.

    Returns:
        The owner's model.
    """
    model = await store.read(OWNER_PERSON_ID)
    assert model is not None
    return model


#: A score whose privacy is no one, its one voice Unknown's.
NO_ONES: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.no_one()))

#: The hub's hold §2:2 of ADR-0436 adds where a suggestion's own speakers cannot carry a
#: privacy of no one: the hub's stamp at the handed viewers, ``entity:hub`` added.
HUBS_HOLD_AT_NO_ONE: Final = Stamp(
    speaker=HUB_ENTITY_ID, viewers=Viewers.named((HUB_ENTITY_ID,)), sureness=Sureness.NORMAL
)

#: Each write that decides a pending suggestion (ADR-0443 §4:1, §8:1), by name, with the
#: kind of suggestion it decides.
DECISIONS: Final[dict[str, SuggestionKind]] = {
    "dismiss-a-field": SuggestionKind.FIELD,
    "dismiss-a-pin": SuggestionKind.PIN,
    "accept-a-field": SuggestionKind.FIELD,
    "accept-a-pin": SuggestionKind.PIN,
    "set-the-field": SuggestionKind.FIELD,
    "add-the-pin": SuggestionKind.PIN,
}


async def decided(store: PersonModelStore, decision: str, suggested: Score, score: Score) -> Score:
    """Record a suggestion scored ``suggested``, decide it by ``decision`` handed ``score``.

    Args:
        store: The subject.
        decision: One of :data:`DECISIONS`.
        suggested: The suggestion's score as recorded.
        score: The deciding write's score.

    Returns:
        The decided suggestion's score.
    """
    kind = DECISIONS[decision]
    proposed = (
        field_suggestion(ProfileField.ADDRESS, "Rob")
        if kind is SuggestionKind.FIELD
        else pin_suggestion(MEMORY)
    )
    recorded = await store.record_suggestion(OWNER_PERSON_ID, proposed, score=suggested)
    assert recorded.record_id is not None
    if decision.startswith("dismiss"):
        write = await store.dismiss_suggestion(OWNER_PERSON_ID, recorded.record_id, score=score)
    elif decision.startswith("accept"):
        write = await store.accept_suggestion(
            OWNER_PERSON_ID, recorded.record_id, by=OWNER_PERSON_ID, score=score
        )
    elif kind is SuggestionKind.FIELD:
        write = await store.set_field(
            OWNER_PERSON_ID, ProfileField.ADDRESS, "Rob", act=PANEL, score=score
        )
    else:
        write = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=score)
    assert write.kind is WRITTEN
    (suggestion,) = (await store.export()).suggestions
    assert suggestion.state is not SuggestionState.PENDING
    return suggestion.score


def voices(score: Score) -> set[tuple[str, Sureness | None]]:
    """Each speaker ``score`` holds but the hub, with each sureness it holds them at.

    Args:
        score: The score.

    Returns:
        The persons and Unknown, each with its surenesses.
    """
    return {
        (str(one.speaker), one.sureness) for one in score.stamps if one.speaker != HUB_ENTITY_ID
    }


class SightStoreFactory(Protocol):
    """Builds a subject as first created, whose bindings withhold or count as ``mode`` says.

    On the clock and the id source given, so two subjects built alike and handed one
    history hold the same records under the same ids (ADR-0383 §7:10, §9:3).
    """

    def __call__(
        self,
        mode: SightMode,
        *,
        now: Callable[[], datetime],
        new_id: Callable[[str], str],
    ) -> PersonModelStore:
        """Build a subject in ``mode``, with the suite's bound on a field's length."""
        ...


class PersonModelStoreContract:
    """Behaviour every ``PersonModelStore`` implementation must exhibit (ADR-0338 §10)."""

    @pytest.fixture
    def factory(self) -> PersonModelStoreFactory:
        """Override in a subclass with a builder of conforming subjects."""
        raise NotImplementedError

    @pytest.fixture
    def store(self, factory: PersonModelStoreFactory) -> PersonModelStore:
        """The subject, with the suite's bound and a ticking clock."""
        return factory(field_chars=FIELD_CHARS, now=ticking())

    async def test_the_subject_is_a_person_model_store(self, store: PersonModelStore) -> None:
        assert isinstance(store, PersonModelStore)

    # --- one person, the owner (§2:1) -----------------------------------------------

    async def test_it_holds_the_owner_alone_with_an_empty_profile(
        self, store: PersonModelStore
    ) -> None:
        model = await owner(store)

        assert model.person.id == OWNER_PERSON_ID
        assert model.person.role is PersonRole.OWNER
        assert all(model.profile.value(field) is None for field in ProfileField)
        assert (model.changes, model.pins, model.style_marks, model.suggestions) == (
            (),
            (),
            (),
            (),
        )
        exported = await store.export()
        assert [one.id for one in exported.persons] == [OWNER_PERSON_ID]

    async def test_no_other_person_is_read(self, store: PersonModelStore) -> None:
        assert await store.read(STRANGER) is None

    async def test_every_write_naming_another_person_is_refused_and_writes_nothing(
        self, store: PersonModelStore
    ) -> None:
        before = await store.export()

        writes = [
            await store.set_field(
                STRANGER,
                ProfileField.NAME,
                "Robin",
                act=PANEL,
                score=OWNERS_STAMPS,
            ),
            await store.add_pin(STRANGER, MEMORY, act=PANEL, score=OWNERS_STAMPS),
            await store.remove_pin(STRANGER, "pin:1"),
            await store.add_style_mark(STRANGER, MEMORY, score=OWNERS_STAMPS),
            await store.remove_style_mark(STRANGER, "mark:1"),
            await store.record_suggestion(
                STRANGER,
                pin_suggestion(MEMORY),
                score=OWNERS_STAMPS,
            ),
            await store.accept_suggestion(
                STRANGER, "suggestion:1", by=OWNER_PERSON_ID, score=OWNERS_STAMPS
            ),
            await store.dismiss_suggestion(STRANGER, "suggestion:1"),
        ]

        assert {one.kind for one in writes} == {REFUSED}
        assert {one.refusal for one in writes} == {PersonModelRefusal.UNKNOWN_PERSON}
        assert await store.export() == before

    async def test_a_blank_id_is_a_value_error(self, store: PersonModelStore) -> None:
        with pytest.raises(ValueError, match="person_id"):
            await store.read("  ")
        with pytest.raises(ValueError, match="memory_id"):
            await store.add_pin(OWNER_PERSON_ID, "", act=PANEL, score=OWNERS_STAMPS)

    # --- a field's write, in one step (§3:2-§3:5, §10:2) ----------------------------

    async def test_a_field_write_records_its_change_in_the_same_step(
        self, store: PersonModelStore
    ) -> None:
        written = await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.ADDRESS,
            "Robin",
            act=PANEL,
            score=OWNERS_STAMPS,
        )

        assert written == PersonModelWrite(kind=WRITTEN)
        model = await owner(store)
        assert model.profile.address == "Robin"
        [change] = model.changes
        assert (change.person_id, change.field, change.old, change.new, change.act) == (
            OWNER_PERSON_ID,
            ProfileField.ADDRESS,
            None,
            "Robin",
            PANEL,
        )

    async def test_each_change_logs_its_old_value_and_the_act_that_made_it(
        self, store: PersonModelStore
    ) -> None:
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.TIME_ZONE,
            "Europe/Lisbon",
            act=SEED,
            score=OWNERS_STAMPS,
        )
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.TIME_ZONE,
            "America/New_York",
            act=BY_A_YES,
            score=OWNERS_STAMPS,
        )
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.TIME_ZONE,
            None,
            act=PANEL,
            score=OWNERS_STAMPS,
        )

        model = await owner(store)
        assert model.profile.time_zone is None
        assert [(one.old, one.new, one.act) for one in model.changes] == [
            (None, "Europe/Lisbon", SEED),
            ("Europe/Lisbon", "America/New_York", BY_A_YES),
            ("America/New_York", None, PANEL),
        ]
        assert [one.at for one in model.changes] == sorted(one.at for one in model.changes)

    async def test_a_change_made_under_a_ticket_logs_its_request_and_the_approvals_episode(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0362 §2:1, §2:4: the request form's act, held as it was handed."""
        written = await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.ADDRESS,
            "Robin",
            act=BY_A_TICKET,
            score=OWNERS_STAMPS,
        )

        assert written == PersonModelWrite(kind=WRITTEN)
        [change] = (await owner(store)).changes
        assert change.act == BY_A_TICKET
        assert (change.act.request, change.act.episode_id, change.act.approval) == (
            "q-1",
            APPROVAL_EPISODE,
            None,
        )

    async def test_a_write_of_the_value_held_changes_and_logs_nothing(
        self, store: PersonModelStore
    ) -> None:
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            "Robin Vale",
            act=PANEL,
            score=OWNERS_STAMPS,
        )
        before = await store.export()

        again = await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            "Robin Vale",
            act=PANEL,
            score=OWNERS_STAMPS,
        )
        cleared = await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.LANGUAGE,
            None,
            act=PANEL,
            score=OWNERS_STAMPS,
        )

        assert again.kind is UNCHANGED
        assert cleared.kind is UNCHANGED
        assert await store.export() == before

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            (ProfileField.TIME_ZONE, "Mars/Olympus_Mons"),
            (ProfileField.TIME_ZONE, "../etc/passwd"),
            (ProfileField.NAME, "x" * (FIELD_CHARS + 1)),
            (ProfileField.LANGUAGE, "   "),
        ],
    )
    async def test_a_value_that_fails_validation_is_refused_and_nothing_is_written(
        self, store: PersonModelStore, field: ProfileField, value: str
    ) -> None:
        before = await store.export()

        refused = await store.set_field(
            OWNER_PERSON_ID,
            field,
            value,
            act=PANEL,
            score=OWNERS_STAMPS,
        )

        assert refused.kind is REFUSED
        assert refused.refusal is PersonModelRefusal.INVALID_VALUE
        assert refused.reason
        assert await store.export() == before

    async def test_a_value_at_the_bound_is_taken(self, store: PersonModelStore) -> None:
        value = "x" * FIELD_CHARS

        written = await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            value,
            act=PANEL,
            score=OWNERS_STAMPS,
        )

        assert written.kind is WRITTEN
        assert (await owner(store)).profile.name == value

    async def test_the_bound_is_the_one_the_store_was_built_with(
        self, factory: PersonModelStoreFactory
    ) -> None:
        store = factory(field_chars=FIELD_CHARS + 10)

        written = await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            "x" * (FIELD_CHARS + 10),
            act=PANEL,
            score=OWNERS_STAMPS,
        )

        assert written.kind is WRITTEN

    @pytest.mark.parametrize("zone", ["é" * 200, "a" * 256], ids=["non-ascii", "ascii"])
    async def test_a_zone_name_the_file_system_refuses_is_an_invalid_value(
        self, factory: PersonModelStoreFactory, zone: str
    ) -> None:
        """§3:2: a name too long for a path is refused as a value, never raised as OSError.

        Built with a bound the name is within, so the zone lookup is what refuses it
        (#3328). Where the file system's ``NAME_MAX`` is 255 bytes, as on Linux and
        macOS, that lookup raises ``OSError`` (ENAMETOOLONG); where it admits the name,
        ``ZoneInfoNotFoundError``. Either way the refusal is the same, so the case
        pins the refusal rather than the platform.
        """
        store = factory(field_chars=len(zone))
        before = await store.export()

        written = await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.TIME_ZONE,
            zone,
            act=PANEL,
            score=OWNERS_STAMPS,
        )
        suggested = await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.TIME_ZONE, zone),
            score=OWNERS_STAMPS,
        )

        assert written.refusal is PersonModelRefusal.INVALID_VALUE
        assert suggested.refusal is PersonModelRefusal.INVALID_VALUE
        assert await store.export() == before

    async def test_only_accepting_a_suggestion_writes_a_field_as_a_suggestion(
        self, store: PersonModelStore
    ) -> None:
        act = PersonModelAct(how=PersonActHow.SUGGESTION, by=OWNER_PERSON_ID, episode_id=EPISODE)

        refused = await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            "Robin",
            act=act,
            score=OWNERS_STAMPS,
        )

        assert refused.refusal is PersonModelRefusal.INVALID_ACT
        assert (await owner(store)).changes == ()

    async def test_a_clock_reading_it_cannot_record_fails_the_write_and_changes_nothing(
        self, factory: PersonModelStoreFactory
    ) -> None:
        """§10:2's one step: a refused reading is a store fault raised before any write."""
        readings = iter([datetime(2026, 10, 21, 9, 0, tzinfo=UTC)] * 2)
        store = factory(
            field_chars=FIELD_CHARS,
            now=lambda: next(readings, datetime(2026, 10, 21, 9, 5)),  # noqa: DTZ001 — the naive reading under test
        )
        await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.NAME, "Robin Vale"),
            score=OWNERS_STAMPS,
        )
        before = await store.export()

        with pytest.raises(PersonModelStoreError):
            await store.set_field(
                OWNER_PERSON_ID,
                ProfileField.NAME,
                "Robin Vale",
                act=PANEL,
                score=OWNERS_STAMPS,
            )

        assert await store.export() == before

    async def test_an_aware_reading_in_another_zone_is_recorded_in_utc(
        self, factory: PersonModelStoreFactory
    ) -> None:
        lisbon = datetime(2026, 10, 21, 10, 0, tzinfo=ZoneInfo("Europe/Lisbon"))
        store = factory(field_chars=FIELD_CHARS, now=lambda: lisbon)

        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            "Robin Vale",
            act=PANEL,
            score=OWNERS_STAMPS,
        )

        [change] = (await owner(store)).changes
        assert change.at == lisbon
        assert change.at.utcoffset() == timedelta(0)

    # --- pins (§4:1-§4:2, §4:7) ------------------------------------------------------

    async def test_a_pin_points_at_its_memory_and_records_who_and_how(
        self, store: PersonModelStore
    ) -> None:
        written = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=BY_A_YES, score=OWNERS_STAMPS)

        assert written.kind is WRITTEN
        [pin] = (await owner(store)).pins
        assert (pin.id, pin.person_id, pin.memory_id, pin.act, pin.removed_at) == (
            written.record_id,
            OWNER_PERSON_ID,
            MEMORY,
            BY_A_YES,
            None,
        )

    async def test_a_pin_made_under_a_ticket_records_its_request(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0362 §2:4: a pin by a yes on a card names the request whose ticket ran it."""
        written = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=BY_A_TICKET, score=OWNERS_STAMPS)

        assert written.kind is WRITTEN
        [pin] = (await owner(store)).pins
        assert pin.act == BY_A_TICKET

    async def test_unpinning_leaves_the_act_that_made_the_pin(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0362 §2:5, ADR-0338 §4:7: a removed pin gains only when it was removed."""
        for act, memory in ((BY_A_TICKET, MEMORY), (BY_A_YES, OTHER_MEMORY)):
            pinned = await store.add_pin(OWNER_PERSON_ID, memory, act=act, score=OWNERS_STAMPS)
            assert pinned.record_id is not None
            await store.remove_pin(OWNER_PERSON_ID, pinned.record_id)

        pins = (await owner(store)).pins
        assert [pin.act for pin in pins] == [BY_A_TICKET, BY_A_YES]
        assert all(pin.removed_at is not None for pin in pins)

    async def test_pinning_a_memory_already_pinned_changes_nothing(
        self, store: PersonModelStore
    ) -> None:
        first = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)

        again = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=BY_A_YES, score=OWNERS_STAMPS)

        assert again == PersonModelWrite(kind=UNCHANGED, record_id=first.record_id)
        assert len((await owner(store)).pins) == 1

    @pytest.mark.parametrize("how", [PersonActHow.SEED, PersonActHow.SUGGESTION])
    async def test_a_pin_is_made_only_on_the_panel_or_by_a_yes(
        self, store: PersonModelStore, how: PersonActHow
    ) -> None:
        act = (
            SEED
            if how is PersonActHow.SEED
            else PersonModelAct(how=how, by=OWNER_PERSON_ID, episode_id=EPISODE)
        )

        refused = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=act, score=OWNERS_STAMPS)

        assert refused.refusal is PersonModelRefusal.INVALID_ACT
        assert (await owner(store)).pins == ()

    async def test_unpinning_keeps_the_pin_marked_removed(self, store: PersonModelStore) -> None:
        pinned = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        assert pinned.record_id is not None

        removed = await store.remove_pin(OWNER_PERSON_ID, pinned.record_id)
        again = await store.remove_pin(OWNER_PERSON_ID, pinned.record_id)

        assert removed.kind is WRITTEN
        assert again.kind is UNCHANGED
        model = await owner(store)
        [pin] = model.pins
        assert pin.id == pinned.record_id
        assert pin.removed_at is not None
        assert model.standing_pins == ()

    async def test_a_memory_unpinned_is_pinned_again_by_a_new_pin(
        self, store: PersonModelStore
    ) -> None:
        first = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        assert first.record_id is not None
        await store.remove_pin(OWNER_PERSON_ID, first.record_id)

        second = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)

        assert second.kind is WRITTEN
        assert second.record_id != first.record_id
        assert [pin.id for pin in (await owner(store)).standing_pins] == [second.record_id]

    async def test_every_pointer_is_held_verbatim_and_compared_as_given(
        self, store: PersonModelStore
    ) -> None:
        """Two ids that differ only in surrounding space name two memories (§4:1-§4:2)."""
        spaced = f" {MEMORY} "

        first = await store.add_pin(OWNER_PERSON_ID, spaced, act=PANEL, score=OWNERS_STAMPS)
        again = await store.add_pin(OWNER_PERSON_ID, spaced, act=PANEL, score=OWNERS_STAMPS)
        other = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        marked = await store.add_style_mark(OWNER_PERSON_ID, spaced, score=OWNERS_STAMPS)
        suggested = await store.record_suggestion(
            OWNER_PERSON_ID,
            pin_suggestion(MEMORY),
            score=OWNERS_STAMPS,
        )

        assert again == PersonModelWrite(kind=UNCHANGED, record_id=first.record_id)
        assert other.kind is WRITTEN
        assert other.record_id != first.record_id
        assert marked.kind is WRITTEN
        # A pin on the spaced id does not stand for the other memory's suggestion.
        assert suggested.kind is UNCHANGED
        model = await owner(store)
        assert [pin.memory_id for pin in model.pins] == [spaced, MEMORY]
        assert [mark.memory_id for mark in model.style_marks] == [spaced]

    async def test_removing_a_pin_not_held_is_refused(self, store: PersonModelStore) -> None:
        refused = await store.remove_pin(OWNER_PERSON_ID, "pin:never")

        assert refused.refusal is PersonModelRefusal.UNKNOWN_RECORD

    async def test_pins_read_in_the_order_made(self, store: PersonModelStore) -> None:
        await store.add_pin(OWNER_PERSON_ID, OTHER_MEMORY, act=PANEL, score=OWNERS_STAMPS)
        await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)

        pins = (await owner(store)).pins

        assert [pin.memory_id for pin in pins] == [OTHER_MEMORY, MEMORY]
        assert pins[0].pinned_at < pins[1].pinned_at

    # --- style marks (§5:3, §9:4) ----------------------------------------------------

    async def test_a_style_mark_points_at_its_memory_and_is_made_once(
        self, store: PersonModelStore
    ) -> None:
        written = await store.add_style_mark(OWNER_PERSON_ID, MEMORY, score=OWNERS_STAMPS)
        again = await store.add_style_mark(OWNER_PERSON_ID, MEMORY, score=OWNERS_STAMPS)

        assert written.kind is WRITTEN
        assert again == PersonModelWrite(kind=UNCHANGED, record_id=written.record_id)
        [mark] = (await owner(store)).style_marks
        assert (mark.id, mark.memory_id, mark.removed_at) == (written.record_id, MEMORY, None)

    async def test_a_memory_whose_mark_was_removed_is_not_marked_again(
        self, store: PersonModelStore
    ) -> None:
        marked = await store.add_style_mark(OWNER_PERSON_ID, MEMORY, score=OWNERS_STAMPS)
        assert marked.record_id is not None
        removed = await store.remove_style_mark(OWNER_PERSON_ID, marked.record_id)

        again = await store.add_style_mark(OWNER_PERSON_ID, MEMORY, score=OWNERS_STAMPS)

        assert removed.kind is WRITTEN
        assert again.kind is UNCHANGED
        model = await owner(store)
        assert len(model.style_marks) == 1
        assert model.standing_marks == ()

    async def test_removing_a_mark_not_held_is_refused(self, store: PersonModelStore) -> None:
        refused = await store.remove_style_mark(OWNER_PERSON_ID, "mark:never")

        assert refused.refusal is PersonModelRefusal.UNKNOWN_RECORD

    # --- suggestions (§8:9, §9:2, §9:5) ----------------------------------------------

    async def test_a_suggestion_is_recorded_pending_and_changes_nothing_in_the_profile(
        self, store: PersonModelStore
    ) -> None:
        proposed = field_suggestion(ProfileField.ADDRESS, "Robin")

        written = await store.record_suggestion(OWNER_PERSON_ID, proposed, score=OWNERS_STAMPS)

        assert written.kind is WRITTEN
        model = await owner(store)
        [suggestion] = model.suggestions
        assert (suggestion.id, suggestion.proposed, suggestion.state) == (
            written.record_id,
            proposed,
            SuggestionState.PENDING,
        )
        assert model.profile.address is None
        assert model.changes == ()

    async def test_a_suggestion_the_profile_already_holds_is_not_recorded(
        self, store: PersonModelStore
    ) -> None:
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.ADDRESS,
            "Robin",
            act=PANEL,
            score=OWNERS_STAMPS,
        )

        again = await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.ADDRESS, "Robin"),
            score=OWNERS_STAMPS,
        )

        assert again.kind is UNCHANGED
        assert (await owner(store)).suggestions == ()

    async def test_an_equal_suggestion_pending_or_dismissed_stops_another(
        self, store: PersonModelStore
    ) -> None:
        first = await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.ADDRESS, "Robin"),
            score=OWNERS_STAMPS,
        )
        assert first.record_id is not None
        pending = await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.ADDRESS, "Robin", episode="activation:act-2"),
            score=OWNERS_STAMPS,
        )
        await store.dismiss_suggestion(OWNER_PERSON_ID, first.record_id)
        dismissed = await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.ADDRESS, "Robin", episode="activation:act-3"),
            score=OWNERS_STAMPS,
        )

        assert pending == PersonModelWrite(kind=UNCHANGED, record_id=first.record_id)
        assert dismissed == PersonModelWrite(kind=UNCHANGED, record_id=first.record_id)
        assert (await owner(store)).suggestions == ()

    async def test_a_pin_suggestion_for_a_memory_pinned_is_not_recorded(
        self, store: PersonModelStore
    ) -> None:
        await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)

        again = await store.record_suggestion(
            OWNER_PERSON_ID,
            pin_suggestion(MEMORY),
            score=OWNERS_STAMPS,
        )

        assert again.kind is UNCHANGED

    async def test_a_field_suggestion_with_an_invalid_value_is_refused(
        self, store: PersonModelStore
    ) -> None:
        refused = await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.TIME_ZONE, "Atlantis/Central"),
            score=OWNERS_STAMPS,
        )

        assert refused.refusal is PersonModelRefusal.INVALID_VALUE
        assert (await owner(store)).suggestions == ()

    async def test_a_field_taking_a_suggestions_value_by_any_route_accepts_it(
        self, store: PersonModelStore
    ) -> None:
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.ADDRESS, "Robin"),
            score=OWNERS_STAMPS,
        )

        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.ADDRESS,
            "Robin",
            act=PANEL,
            score=OWNERS_STAMPS,
        )

        model = await owner(store)
        assert model.suggestions == ()
        [suggestion] = (await store.export()).suggestions
        assert (suggestion.id, suggestion.state) == (recorded.record_id, SuggestionState.ACCEPTED)
        assert suggestion.decided_at is not None

    async def test_pinning_a_suggested_memory_by_any_route_accepts_the_suggestion(
        self, store: PersonModelStore
    ) -> None:
        await store.record_suggestion(
            OWNER_PERSON_ID,
            pin_suggestion(MEMORY),
            score=OWNERS_STAMPS,
        )

        await store.add_pin(OWNER_PERSON_ID, MEMORY, act=BY_A_YES, score=OWNERS_STAMPS)

        [suggestion] = (await store.export()).suggestions
        assert suggestion.state is SuggestionState.ACCEPTED

    async def test_accepting_a_field_suggestion_writes_and_logs_it_as_one(
        self, store: PersonModelStore
    ) -> None:
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.LANGUAGE, "Português"),
            score=OWNERS_STAMPS,
        )
        assert recorded.record_id is not None

        accepted = await store.accept_suggestion(
            OWNER_PERSON_ID, recorded.record_id, by=OWNER_PERSON_ID, score=OWNERS_STAMPS
        )

        assert accepted == PersonModelWrite(kind=WRITTEN, record_id=recorded.record_id)
        model = await owner(store)
        assert model.profile.language == "Português"
        assert model.suggestions == ()
        [change] = model.changes
        assert change.act == PersonModelAct(
            how=PersonActHow.SUGGESTION, by=OWNER_PERSON_ID, episode_id=EPISODE
        )
        assert change.suggestion_id == recorded.record_id

    async def test_accepting_a_pin_suggestion_pins_its_memory_as_on_the_panel(
        self, store: PersonModelStore
    ) -> None:
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID,
            pin_suggestion(MEMORY),
            score=OWNERS_STAMPS,
        )
        assert recorded.record_id is not None

        accepted = await store.accept_suggestion(
            OWNER_PERSON_ID, recorded.record_id, by=OWNER_PERSON_ID, score=OWNERS_STAMPS
        )

        assert accepted.kind is WRITTEN
        [pin] = (await owner(store)).pins
        assert (pin.memory_id, pin.act) == (MEMORY, PANEL)

    async def test_a_suggestion_decided_is_not_decided_again(self, store: PersonModelStore) -> None:
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID,
            pin_suggestion(MEMORY),
            score=OWNERS_STAMPS,
        )
        assert recorded.record_id is not None
        await store.dismiss_suggestion(OWNER_PERSON_ID, recorded.record_id)
        before = await store.export()

        accepted = await store.accept_suggestion(
            OWNER_PERSON_ID, recorded.record_id, by=OWNER_PERSON_ID, score=OWNERS_STAMPS
        )
        dismissed = await store.dismiss_suggestion(OWNER_PERSON_ID, recorded.record_id)

        assert accepted.refusal is PersonModelRefusal.ALREADY_DECIDED
        assert dismissed.refusal is PersonModelRefusal.ALREADY_DECIDED
        assert await store.export() == before

    async def test_deciding_a_suggestion_not_held_is_refused(self, store: PersonModelStore) -> None:
        accepted = await store.accept_suggestion(
            OWNER_PERSON_ID, "suggestion:never", by=OWNER_PERSON_ID, score=OWNERS_STAMPS
        )
        dismissed = await store.dismiss_suggestion(OWNER_PERSON_ID, "suggestion:never")

        assert accepted.refusal is PersonModelRefusal.UNKNOWN_RECORD
        assert dismissed.refusal is PersonModelRefusal.UNKNOWN_RECORD

    # --- pointers only (§10:3) --------------------------------------------------------

    async def test_it_holds_only_what_it_was_handed_and_its_own_ids_and_instants(
        self, factory: PersonModelStoreFactory
    ) -> None:
        clock = ticking()
        readings: list[datetime] = []

        def now() -> datetime:
            readings.append(clock())
            return readings[-1]

        store = factory(field_chars=FIELD_CHARS, now=now)
        written = [
            await store.set_field(
                OWNER_PERSON_ID,
                ProfileField.NAME,
                "Robin Vale",
                act=BY_A_YES,
                score=OWNERS_STAMPS,
            ),
            await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS),
            await store.add_style_mark(OWNER_PERSON_ID, OTHER_MEMORY, score=OWNERS_STAMPS),
            await store.record_suggestion(
                OWNER_PERSON_ID,
                field_suggestion(ProfileField.ADDRESS, "Robin"),
                score=OWNERS_STAMPS,
            ),
            await store.record_suggestion(
                OWNER_PERSON_ID,
                pin_suggestion(OTHER_MEMORY),
                score=OWNERS_STAMPS,
            ),
        ]
        handed = {
            OWNER_PERSON_ID,
            "Robin Vale",
            "Robin",
            MEMORY,
            OTHER_MEMORY,
            EPISODE,
            "round:r1",
        }
        minted = {one.record_id for one in written if one.record_id is not None}
        instants = {one.isoformat().replace("+00:00", "Z") for one in readings} | {
            one.isoformat() for one in readings
        }
        vocabulary = {
            str(member.value)
            for enum in (PersonActHow, PersonRole, ProfileField, SuggestionKind, SuggestionState)
            for member in enum
        } | {"input", SupportOrigin.USER_MESSAGE.value}
        # The score handed each write, and the hub's stamp a new profile holds (ADR-0417
        # §4, §8:3): speakers, viewers and surenesses.
        handed |= {OWNER_PERSON_ID, HUB_ENTITY_ID, UNKNOWN.value}
        vocabulary |= {str(one.value) for enum in (ViewersKind, Sureness) for one in enum}

        exported = (await store.export()).model_dump(mode="json")

        held = set(_strings(exported))
        assert held <= handed | minted | instants | vocabulary, held - (
            handed | minted | instants | vocabulary
        )

    # --- the score on every record (ADR-0417 §6, ADR-0419 §2) ------------------------

    async def test_every_minted_record_carries_the_score_it_was_handed(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0417 §6: a change, a pin, a mark and a suggestion each carry their write's."""
        await store.set_field(
            OWNER_PERSON_ID, ProfileField.NAME, "Robin", act=PANEL, score=WEAK_WORK_SCORE
        )
        await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=HUB_SCORE)
        await store.add_style_mark(OWNER_PERSON_ID, OTHER_MEMORY, score=OWNERS_STAMPS)
        await store.record_suggestion(
            OWNER_PERSON_ID, field_suggestion(ProfileField.ADDRESS, "Rob"), score=A_STRANGERS
        )

        model = await owner(store)
        assert [one.score for one in model.changes] == [WEAK_WORK_SCORE]
        assert [one.score for one in model.pins] == [HUB_SCORE]
        assert [one.score for one in model.style_marks] == [OWNERS_STAMPS]
        assert [one.score for one in model.suggestions] == [A_STRANGERS]

    async def test_the_owners_first_profile_sets_no_field_and_carries_the_hub_s_stamp(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0417 §8:3, ADR-0419 §2:4: no part, and the hub's stamp alone, from which the
        built say adds no one and the level lowers nothing (§9's derivations)."""
        profile = (await owner(store)).profile

        assert profile.parts == ()
        assert profile.score == HUB_SCORE
        assert (profile.say, profile.level) == (ADDS_NO_ONE, LOWERS_NOTHING)
        assert profile.placement.reach.is_anyone

    async def test_a_field_s_part_carries_its_change_s_score_and_the_profile_theirs(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0419 §2:2 to §2:4: each field it sets is a part at the score of the change
        that set its value; the profile's score is its parts' and the hub's stamp; a field
        cleared leaves no part."""
        await store.set_field(
            OWNER_PERSON_ID, ProfileField.NAME, "Robin", act=PANEL, score=OWNERS_STAMPS
        )
        await store.set_field(
            OWNER_PERSON_ID, ProfileField.ADDRESS, "Rob", act=PANEL, score=WEAK_WORK_SCORE
        )
        both = (await owner(store)).profile
        await store.set_field(
            OWNER_PERSON_ID, ProfileField.ADDRESS, None, act=PANEL, score=HUB_SCORE
        )

        profile = (await owner(store)).profile
        assert both.parts == (
            ProfilePart(field=ProfileField.NAME, score=OWNERS_STAMPS),
            ProfilePart(field=ProfileField.ADDRESS, score=WEAK_WORK_SCORE),
        )
        assert both.score == scores_together(
            HUB_SCORE, scores_together(OWNERS_STAMPS, WEAK_WORK_SCORE)
        )
        assert profile.parts == (ProfilePart(field=ProfileField.NAME, score=OWNERS_STAMPS),)
        assert profile.score == scores_together(HUB_SCORE, OWNERS_STAMPS)

    async def test_a_write_that_changes_nothing_moves_no_score(
        self, store: PersonModelStore
    ) -> None:
        """§3:3: a field set to the value it holds writes nothing, its part's score too."""
        await store.set_field(
            OWNER_PERSON_ID, ProfileField.NAME, "Robin", act=PANEL, score=OWNERS_STAMPS
        )
        before = await owner(store)

        again = await store.set_field(
            OWNER_PERSON_ID, ProfileField.NAME, "Robin", act=PANEL, score=A_STRANGERS
        )

        assert again.kind is UNCHANGED
        assert await owner(store) == before

    async def test_a_removal_takes_its_score_into_the_pin_s_and_the_mark_s(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0417 §4:5: a removal gives the record its score and the one handed together."""
        pinned = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        marked = await store.add_style_mark(OWNER_PERSON_ID, MEMORY, score=OWNERS_STAMPS)
        assert pinned.record_id is not None
        assert marked.record_id is not None

        await store.remove_pin(OWNER_PERSON_ID, pinned.record_id, score=A_STRANGERS)
        await store.remove_style_mark(OWNER_PERSON_ID, marked.record_id, score=A_STRANGERS)

        model = await owner(store)
        together = scores_together(OWNERS_STAMPS, A_STRANGERS)
        assert [one.score for one in model.pins] == [together]
        assert [one.score for one in model.style_marks] == [together]

    async def test_a_removal_handed_no_score_keeps_the_record_s(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0417 §4:5: ``None`` adds nothing."""
        pinned = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=A_STRANGERS)
        assert pinned.record_id is not None

        await store.remove_pin(OWNER_PERSON_ID, pinned.record_id)

        assert [one.score for one in (await owner(store)).pins] == [A_STRANGERS]

    async def test_a_dismissal_narrows_the_suggestion_and_takes_no_stamp_of_its_score(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0443 §4:1, §8:1, ADR-0436 §2:1: the suggestion dismissed keeps every stamp it
        held and takes one under its own speaker at the dismissal's privacy, and none of
        the dismissal's speakers."""
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID, pin_suggestion(MEMORY), score=A_STRANGERS
        )
        assert recorded.record_id is not None

        await store.dismiss_suggestion(OWNER_PERSON_ID, recorded.record_id, score=OWNERS_STAMPS)

        (dismissed,) = (await store.export()).suggestions
        assert dismissed.score == Score.of(
            Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()),
            Stamp(speaker=UNKNOWN, viewers=Viewers.named((OWNER_PERSON_ID,))),
        )

    async def test_a_dismissal_handed_no_score_keeps_the_suggestion_s(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0443 §8:1: ``None`` narrows nothing."""
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID, pin_suggestion(MEMORY), score=A_STRANGERS
        )
        assert recorded.record_id is not None

        await store.dismiss_suggestion(OWNER_PERSON_ID, recorded.record_id)

        (dismissed,) = (await store.export()).suggestions
        assert dismissed.score == A_STRANGERS

    @pytest.mark.parametrize("decision", list(DECISIONS), ids=list(DECISIONS))
    async def test_a_stranger_s_suggestion_decided_by_the_owner_stays_a_stranger_s(
        self, store: PersonModelStore, decision: str
    ) -> None:
        """Issue #4079, ADR-0443 §4:1: a suggestion only Unknown spoke, decided by any
        route with a score holding the owner at ``normal``, takes in no stamp of that
        score: its derived say stays a stranger's and its level none, where taking the two
        together would raise it to ``normal``; it narrows to the deciding privacy."""
        before = A_STRANGERS

        after = await decided(store, decision, before, OWNERS_STAMPS)

        assert voices(after) == voices(before)
        assert OWNER_PERSON_ID not in holders_of(after)
        assert derived_say(after) == derived_say(before) == A_STRANGER
        assert derived_level(after) == derived_level(before)
        assert derived_level(after) is not Sureness.NORMAL
        assert set(before.stamps) <= set(after.stamps)
        assert privacy_of(after) == Viewers.named((OWNER_PERSON_ID,))

    @pytest.mark.parametrize("decision", list(DECISIONS), ids=list(DECISIONS))
    async def test_a_suggestion_a_person_spoke_at_weak_keeps_that_sureness(
        self, store: PersonModelStore, decision: str
    ) -> None:
        """ADR-0443 §4:1, ADR-0436 §2:1: the stamp the narrowing adds under the owner is at
        the owner's lowest sureness in the suggestion, ``weak``, and no stamp of the
        deciding score at ``normal`` is taken in."""
        before = Score.of(
            Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.WEAK)
        )

        after = await decided(store, decision, before, OWNERS_STAMPS)

        assert voices(after) == {(OWNER_PERSON_ID, Sureness.WEAK)}
        assert after == Score.of(
            Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.WEAK),
            Stamp(
                speaker=OWNER_PERSON_ID,
                viewers=Viewers.named((OWNER_PERSON_ID,)),
                sureness=Sureness.WEAK,
            ),
        )
        assert derived_level(after) is Sureness.WEAK
        assert privacy_of(after) == Viewers.named((OWNER_PERSON_ID,))

    @pytest.mark.parametrize("decision", list(DECISIONS), ids=list(DECISIONS))
    async def test_a_decision_wider_than_its_suggestion_widens_nothing(
        self, store: PersonModelStore, decision: str
    ) -> None:
        """ADR-0417 §4:5, ADR-0436 §2:1: a suggestion seen by the owner alone, decided with
        a privacy of anyone, keeps every stamp it held and its privacy, say, level and
        reach; it takes no stamp of the deciding score's."""
        before = OWNERS_STAMPS

        after = await decided(store, decision, before, OWNERS_SCORE_ANYONE)

        assert set(before.stamps) <= set(after.stamps)
        assert voices(after) == voices(before)
        assert privacy_of(after) == privacy_of(before) == Viewers.named((OWNER_PERSON_ID,))
        assert derived_reach(after) == derived_reach(before)
        assert derived_say(after) == derived_say(before)
        assert derived_level(after) == derived_level(before)

    @pytest.mark.parametrize("decision", list(DECISIONS), ids=list(DECISIONS))
    async def test_a_decision_its_suggestion_s_speakers_cannot_carry_takes_the_hub_s_hold(
        self, store: PersonModelStore, decision: str
    ) -> None:
        """ADR-0436 §2:2, ADR-0443 §4:1: a suggestion the owner alone speaks in, decided
        with a privacy of no one, cannot narrow there under the owner's stamp, which keeps
        the owner among its viewers (ADR-0417 §4:3); the decision adds the hub's hold at
        that privacy, and the derived say, level and home stay the suggestion's."""
        before = OWNERS_STAMPS

        after = await decided(store, decision, before, NO_ONES)

        assert HUBS_HOLD_AT_NO_ONE in after.stamps
        assert holders_of(after) == holders_of(before) | {HUB_ENTITY_ID}
        assert voices(after) == voices(before)
        assert set(before.stamps) <= set(after.stamps)
        assert privacy_of(after) == Viewers.no_one()
        assert derived_say(after) == derived_say(before)
        assert derived_level(after) == derived_level(before)
        assert derived_home(after) == derived_home(before)

    async def test_a_change_an_acceptance_makes_carries_the_suggestion_s_score(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0417 §4:14, ADR-0395 §3:6, ADR-0390 §5:5, ADR-0419 §2:2: the change names the
        suggestion, so it carries the suggestion's score as recorded, accepting being no
        review, narrowed to the acceptance's privacy under the suggestion's own speakers
        (ruling A1), and so does the field's part; the suggestion narrows the same way,
        taking in no stamp of the acceptance's (ADR-0443 §4:1, §4:2). Their privacy is the
        owner alone: the hub is not added beside them."""
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID, field_suggestion(ProfileField.ADDRESS, "Rob"), score=A_STRANGERS
        )
        assert recorded.record_id is not None

        await store.accept_suggestion(
            OWNER_PERSON_ID, recorded.record_id, by=OWNER_PERSON_ID, score=OWNERS_STAMPS
        )

        model = await owner(store)
        (change,) = model.changes
        (accepted,) = (await store.export()).suggestions
        named = Score.of(
            Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()),
            Stamp(speaker=UNKNOWN, viewers=Viewers.named((OWNER_PERSON_ID,))),
        )
        assert change.suggestion_id == accepted.id
        assert accepted.score == named
        assert change.score == named
        assert privacy_of(change.score) == Viewers.named((OWNER_PERSON_ID,))
        assert model.profile.part(ProfileField.ADDRESS) == ProfilePart(
            field=ProfileField.ADDRESS, score=named
        )

    async def test_an_acceptance_s_entity_viewers_reach_the_change_and_its_part(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0390 §5:5, ADR-0417 §3:1: the stamp the change and its part take under the
        suggestion's speaker (ruling A1) carries the acceptance's privacy whole, an entity
        among its viewers kept, and no other."""
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID, field_suggestion(ProfileField.ADDRESS, "Rob"), score=A_STRANGERS
        )
        assert recorded.record_id is not None
        with_provider = Score.of(
            Stamp(
                speaker=OWNER_PERSON_ID,
                viewers=Viewers.named((OWNER_PERSON_ID, HUB_ENTITY_ID, _PROVIDER)),
                sureness=Sureness.NORMAL,
            )
        )

        await store.accept_suggestion(
            OWNER_PERSON_ID, recorded.record_id, by=OWNER_PERSON_ID, score=with_provider
        )

        model = await owner(store)
        (change,) = model.changes
        part = model.profile.part(ProfileField.ADDRESS)
        assert part is not None
        viewers = Viewers.named((OWNER_PERSON_ID, HUB_ENTITY_ID, _PROVIDER))
        narrowed = Stamp(speaker=UNKNOWN, viewers=viewers)
        assert change.score == part.score == scores_together(A_STRANGERS, Score.of(narrowed))
        assert privacy_of(change.score) == privacy_of(part.score) == viewers

    @pytest.mark.parametrize(
        ("suggested", "accepting", "privacy"),
        [
            pytest.param(
                A_STRANGERS,
                OWNERS_STAMPS,
                Viewers.named((OWNER_PERSON_ID,)),
                id="anyone-accepted-as-the-owner-s",
            ),
            pytest.param(
                OWNERS_SCORE_ANYONE,
                OWNERS_STAMPS,
                Viewers.named((OWNER_PERSON_ID,)),
                id="owner-anyone-accepted-narrow",
            ),
            pytest.param(
                OWNERS_STAMPS,
                OWNERS_SCORE_ANYONE,
                Viewers.named((OWNER_PERSON_ID,)),
                id="narrow-accepted-as-anyone-s",
            ),
            pytest.param(
                A_STRANGERS,
                Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.no_one())),
                Viewers.no_one(),
                id="anyone-accepted-as-no-one-s",
            ),
            pytest.param(
                A_STRANGERS,
                Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.named((_PROVIDER,)))),
                Viewers.named((_PROVIDER,)),
                id="anyone-accepted-as-an-entity-s-alone",
            ),
        ],
    )
    async def test_an_acceptance_leaves_no_change_or_part_wider_than_its_suggestion(
        self, store: PersonModelStore, suggested: Score, accepting: Score, privacy: Viewers
    ) -> None:
        """ADR-0390 §5:5: the acceptance narrows the suggestion, and the change and part
        that name it narrow in the same step, so neither is left seen by anyone the
        accepted suggestion is not, the hub not added (ruling A1): their privacy is the
        accepted suggestion's exactly, no one and an entity alone included; and no speaker
        is added to the say and level they are read by (ADR-0395 §3:6, ADR-0410 §3:1)."""
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID, field_suggestion(ProfileField.ADDRESS, "Rob"), score=suggested
        )
        assert recorded.record_id is not None

        await store.accept_suggestion(
            OWNER_PERSON_ID, recorded.record_id, by=OWNER_PERSON_ID, score=accepting
        )

        model = await owner(store)
        (change,) = model.changes
        (accepted,) = (await store.export()).suggestions
        part = model.profile.part(ProfileField.ADDRESS)
        assert part is not None
        assert privacy_of(accepted.score) == privacy
        for written in (change.score, part.score):
            assert privacy_of(written) == privacy
            assert derived_reach(written) == derived_reach(accepted.score)
            assert derived_say(written) == derived_say(suggested)
            assert derived_level(written) == derived_level(suggested)

    async def test_the_owner_s_suggestion_accepted_as_no_one_s_comes_back_no_one_s_with_the_hub(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0390 §5:5 and ADR-0436 §2: a
        suggestion the owner alone speaks in, accepted with a score whose privacy is no
        one, narrows the change and its part exactly to the meet. The owner's stamp under
        the owner keeps the owner among its viewers (§4:3), so one stamp of the hub is
        added at the acceptance's privacy (``entity:hub`` added where named): their
        privacy and mark come back no one, as the tree ``14a5cad43`` held them, and the
        derived say, level and home are the suggestion's, unchanged."""
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID, field_suggestion(ProfileField.ADDRESS, "Rob"), score=OWNERS_STAMPS
        )
        assert recorded.record_id is not None
        no_ones = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.no_one()))
        assert privacy_of(no_ones) == Viewers.no_one()

        await store.accept_suggestion(
            OWNER_PERSON_ID, recorded.record_id, by=OWNER_PERSON_ID, score=no_ones
        )

        model = await owner(store)
        (change,) = model.changes
        part = model.profile.part(ProfileField.ADDRESS)
        assert part is not None
        hubs = Stamp(
            speaker=HUB_ENTITY_ID, viewers=Viewers.named((HUB_ENTITY_ID,)), sureness=Sureness.NORMAL
        )
        for written in (change.score, part.score):
            assert privacy_of(written) == Viewers.no_one()
            assert derived_reach(written) == PeopleSet.no_one()
            assert hubs in written.stamps
            assert holders_of(written) == holders_of(OWNERS_STAMPS) | {HUB_ENTITY_ID}
            assert set(OWNERS_STAMPS.stamps) <= set(written.stamps)
            assert derived_say(written) == derived_say(OWNERS_STAMPS)
            assert derived_level(written) == derived_level(OWNERS_STAMPS)
            assert derived_home(written) == derived_home(OWNERS_STAMPS)

    async def test_a_pin_an_acceptance_makes_takes_the_acceptance_s_score(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0443 §4:3: the pin names no suggestion and is scored as :meth:`add_pin`
        scores a pin, by the score handed; the suggestion accepted narrows to that score's
        privacy and takes in no stamp of it (§4:1)."""
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID, pin_suggestion(MEMORY), score=A_STRANGERS
        )
        assert recorded.record_id is not None

        await store.accept_suggestion(
            OWNER_PERSON_ID, recorded.record_id, by=OWNER_PERSON_ID, score=OWNERS_STAMPS
        )

        (pin,) = (await owner(store)).pins
        (accepted,) = (await store.export()).suggestions
        assert pin.score == OWNERS_STAMPS
        assert accepted.score == Score.of(
            Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()),
            Stamp(speaker=UNKNOWN, viewers=Viewers.named((OWNER_PERSON_ID,))),
        )

    async def test_a_write_that_takes_up_a_suggestion_narrows_it_to_its_score(
        self, store: PersonModelStore
    ) -> None:
        """§8:9, ADR-0443 §4:1, §8:1: a field's write and a pin accept what they take up,
        each narrowing it to the write's privacy and taking in no stamp of the write's: the
        hub's suggestion narrowed to the owner alone takes a stamp of its own speaker, the
        hub, there (``entity:hub`` added, ADR-0417 §4:3), and narrowed to anyone is as it
        was."""
        await store.record_suggestion(
            OWNER_PERSON_ID, field_suggestion(ProfileField.ADDRESS, "Rob"), score=HUB_SCORE
        )
        await store.record_suggestion(OWNER_PERSON_ID, pin_suggestion(MEMORY), score=HUB_SCORE)

        await store.set_field(
            OWNER_PERSON_ID, ProfileField.ADDRESS, "Rob", act=PANEL, score=OWNERS_STAMPS
        )
        await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=A_STRANGERS)

        decided = (await store.export()).suggestions
        assert [(one.state, one.score) for one in decided] == [
            (
                SuggestionState.ACCEPTED,
                Score.of(
                    HUB_STAMP,
                    Stamp(
                        speaker=HUB_ENTITY_ID,
                        viewers=Viewers.named((HUB_ENTITY_ID, OWNER_PERSON_ID)),
                        sureness=Sureness.NORMAL,
                    ),
                ),
            ),
            (SuggestionState.ACCEPTED, HUB_SCORE),
        ]

    @pytest.mark.parametrize("score", list(REFUSED_SCORES), ids=list(REFUSED_SCORES))
    async def test_every_write_refuses_a_score_no_write_may_carry(
        self, store: PersonModelStore, score: str
    ) -> None:
        """ADR-0417 §10:1, §10:2: a stamp naming a person other than the owner, one built
        round its type's validation, or no score at all, before anything is written."""
        refused = REFUSED_SCORES[score]
        pinned = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID, field_suggestion(ProfileField.ADDRESS, "Rob"), score=OWNERS_STAMPS
        )
        assert pinned.record_id is not None
        assert recorded.record_id is not None
        before = await store.export()
        writes: list[Callable[[], Awaitable[object]]] = [
            lambda: store.set_field(
                OWNER_PERSON_ID, ProfileField.NAME, "Robin", act=PANEL, score=refused
            ),
            lambda: store.add_pin(OWNER_PERSON_ID, OTHER_MEMORY, act=PANEL, score=refused),
            lambda: store.add_style_mark(OWNER_PERSON_ID, OTHER_MEMORY, score=refused),
            lambda: store.record_suggestion(
                OWNER_PERSON_ID, pin_suggestion(OTHER_MEMORY), score=refused
            ),
            lambda: store.accept_suggestion(
                OWNER_PERSON_ID, str(recorded.record_id), by=OWNER_PERSON_ID, score=refused
            ),
            lambda: store.remove_pin(OWNER_PERSON_ID, str(pinned.record_id), score=refused),
            lambda: store.remove_style_mark(OWNER_PERSON_ID, "mark:none", score=refused),
            lambda: store.dismiss_suggestion(
                OWNER_PERSON_ID, str(recorded.record_id), score=refused
            ),
        ]

        for write in writes:
            with pytest.raises((TypeError, ValueError), match=r"score|stamp"):
                await write()

        assert await store.export() == before

    # --- the say and the level, derived (ADR-0417 §9:2; ADR-0400 §2) ------------------

    async def _written(
        self, store: PersonModelStore, field: ProfileField, value: str | None, said: Said
    ) -> PersonModelWrite:
        return await store.set_field(OWNER_PERSON_ID, field, value, act=PANEL, score=scored(said))

    async def test_a_field_the_owner_sets_anew_clears_what_a_weak_work_left(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0400 §2:1, §2:3, §3:1, as the parts carry it (ADR-0419 §2:2): the owner names
        themselves; a work holding a stranger at weak sets the same field; the owner sets it
        anew by their own act. The field's part is that write's alone, so the profile is no
        longer weak; each change keeps its own."""
        await self._written(store, ProfileField.NAME, "Robin", OWNERS)
        await self._written(store, ProfileField.NAME, "Bob", WEAK_WORK)
        weakened = (await owner(store)).profile

        await self._written(store, ProfileField.NAME, "Robin", OWNERS)

        model = await owner(store)
        assert (weakened.say, weakened.level) == WEAK_WORK
        assert (model.profile.say, model.profile.level) == OWNERS_READ
        assert [(one.say, one.level) for one in model.changes] == [
            OWNERS_READ,
            WEAK_WORK,
            OWNERS_READ,
        ]

    async def test_typing_the_value_a_field_holds_changes_nothing(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0400 §2:3, ADR-0338 §3:3: the owner typing the value a weak work set is no
        write, so the field keeps the work's part; clearing it and setting it again is how
        the owner takes it back."""
        await self._written(store, ProfileField.NAME, "Robin", WEAK_WORK)
        before = await owner(store)

        again = await self._written(store, ProfileField.NAME, "Robin", OWNERS)

        assert again.kind is UNCHANGED
        assert await owner(store) == before
        await self._written(store, ProfileField.NAME, None, OWNERS)
        await self._written(store, ProfileField.NAME, "Robin", OWNERS)
        profile = (await owner(store)).profile
        assert (profile.say, profile.level) == OWNERS_READ

    async def test_a_field_counts_at_its_latest_change_and_one_holding_none_at_nothing(
        self, store: PersonModelStore
    ) -> None:
        """ADR-0400 §2:1, ADR-0419 §2:3: a field holding a value is a part at its latest
        change's score; a field holding none is no part, whoever cleared it."""
        await self._written(store, ProfileField.NAME, "Robin", WEAK_WORK)
        await self._written(store, ProfileField.ADDRESS, "Rob", (A_STRANGER, Sureness.NONE))

        await self._written(store, ProfileField.ADDRESS, None, WEAK_WORK)

        profile = (await owner(store)).profile
        assert (profile.say, profile.level) == WEAK_WORK
        await self._written(store, ProfileField.NAME, None, (A_STRANGER, Sureness.NONE))
        profile = (await owner(store)).profile
        assert (profile.say, profile.level) == (ADDS_NO_ONE, LOWERS_NOTHING)

    async def test_the_profile_is_its_parts_taken_together(self, store: PersonModelStore) -> None:
        """ADR-0400 §2:2, §2:3, as ADR-0419 §2:4 carries it: two fields at their own writes;
        a write of one replaces that field's part alone, so the owner setting another anew
        lifts the owner's none, and the part holding anyone's voice alone keeps the stranger
        in the derived say but lowers no level."""
        await self._written(store, ProfileField.NAME, "Robin", (A_STRANGER, Sureness.NONE))
        await self._written(store, ProfileField.LANGUAGE, "English", (OWNERS_SAY, Sureness.NONE))
        both = (await owner(store)).profile

        await self._written(store, ProfileField.LANGUAGE, "Português", OWNERS)

        profile = (await owner(store)).profile
        assert (both.say, both.level) == (A_STRANGER, Sureness.NONE)
        assert (profile.say, profile.level) == (OWNER_WITH_A_STRANGER, Sureness.NORMAL)

    async def test_every_field_write_logs_its_own_score_and_each_value_traces_to_one_change(
        self, store: PersonModelStore
    ) -> None:
        """§3:5, §3:6: the panel's, a work's and an accepted suggestion's writes each log a
        change carrying that write's own score, so each field's current value is the
        ``new`` of the last change of that field, whose score its part carries."""
        await store.set_field(
            OWNER_PERSON_ID, ProfileField.NAME, "Robin", act=PANEL, score=OWNERS_STAMPS
        )
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.TIME_ZONE,
            "Europe/Lisbon",
            act=BY_A_TICKET,
            score=WEAK_WORK_SCORE,
        )
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID, field_suggestion(ProfileField.LANGUAGE, "Português"), score=HUB_SCORE
        )
        assert recorded.record_id is not None
        await store.accept_suggestion(
            OWNER_PERSON_ID, recorded.record_id, by=OWNER_PERSON_ID, score=A_STRANGERS
        )

        model = await owner(store)
        expected = {
            ProfileField.NAME: OWNERS_STAMPS,
            ProfileField.TIME_ZONE: WEAK_WORK_SCORE,
            ProfileField.LANGUAGE: HUB_SCORE,
        }
        for field, score in expected.items():
            last = [one for one in model.changes if one.field is field][-1]
            assert last.new == model.profile.value(field)
            assert last.score == score
            assert model.profile.part(field) == ProfilePart(field=field, score=score)
        assert (await store.export()).changes == model.changes

    async def test_deciding_a_suggestion_keeps_the_say_it_was_recorded_with(
        self, store: PersonModelStore
    ) -> None:
        """A dismissal handed no score, and a field's write taking a suggestion up under the
        owner's own score, leave each suggestion's derived say as recorded: the owner's
        stamp adds no one a suggestion naming the owner did not name."""
        dismissed = await store.record_suggestion(
            OWNER_PERSON_ID, field_suggestion(ProfileField.ADDRESS, "Rob"), score=A_STRANGERS
        )
        taken_up = await store.record_suggestion(
            OWNER_PERSON_ID, field_suggestion(ProfileField.NAME, "Robin"), score=WEAK_WORK_SCORE
        )
        assert dismissed.record_id is not None
        assert taken_up.record_id is not None
        pending = {one.id: one.say for one in (await owner(store)).suggestions}

        await store.dismiss_suggestion(OWNER_PERSON_ID, dismissed.record_id)
        await store.set_field(
            OWNER_PERSON_ID, ProfileField.NAME, "Robin", act=PANEL, score=OWNERS_STAMPS
        )

        decided = {one.id: one.say for one in (await store.export()).suggestions}
        assert pending == {
            dismissed.record_id: A_STRANGER,
            taken_up.record_id: OWNER_WITH_A_STRANGER,
        }
        assert decided == pending

    # --- the export and the clear (§10:5) --------------------------------------------

    async def test_the_export_carries_every_record(self, store: PersonModelStore) -> None:
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            "Robin Vale",
            act=PANEL,
            score=OWNERS_STAMPS,
        )
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.LANGUAGE,
            "Portuguese",
            act=BY_A_TICKET,
            score=OWNERS_STAMPS,
        )
        await store.add_pin(OWNER_PERSON_ID, "memory:tea", act=BY_A_TICKET, score=OWNERS_STAMPS)
        pinned = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        assert pinned.record_id is not None
        await store.remove_pin(OWNER_PERSON_ID, pinned.record_id)
        await store.add_style_mark(OWNER_PERSON_ID, OTHER_MEMORY, score=OWNERS_STAMPS)
        dismissed = await store.record_suggestion(
            OWNER_PERSON_ID,
            pin_suggestion(OTHER_MEMORY),
            score=OWNERS_STAMPS,
        )
        assert dismissed.record_id is not None
        await store.dismiss_suggestion(OWNER_PERSON_ID, dismissed.record_id)
        await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.ADDRESS, "Robin"),
            score=OWNERS_STAMPS,
        )

        exported = await store.export()
        model = await owner(store)

        assert exported.persons == (model.person,)
        assert exported.profiles == ((OWNER_PERSON_ID, model.profile),)
        assert exported.changes == model.changes
        assert exported.pins == model.pins
        assert [one.act for one in exported.changes][-1] == BY_A_TICKET
        assert exported.pins[0].act == BY_A_TICKET
        assert exported.style_marks == model.style_marks
        assert [one.state for one in exported.suggestions] == [
            SuggestionState.DISMISSED,
            SuggestionState.PENDING,
        ]

    async def test_clear_erases_every_record_the_owner_included(
        self, store: PersonModelStore
    ) -> None:
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            "Robin Vale",
            act=PANEL,
            score=OWNERS_STAMPS,
        )
        await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        await store.add_style_mark(OWNER_PERSON_ID, OTHER_MEMORY, score=OWNERS_STAMPS)
        await store.record_suggestion(
            OWNER_PERSON_ID,
            pin_suggestion(OTHER_MEMORY),
            score=OWNERS_STAMPS,
        )

        erased = await store.clear()

        assert erased >= 5  # the person and the four records written
        exported = await store.export()
        assert exported.model_dump() == type(exported)().model_dump()
        assert await store.read(OWNER_PERSON_ID) is None

    # --- a store bound to a sight (ADR-0383 §7, §8, §9:3, §11) ---------------------

    @pytest.fixture
    def sight_store_factory(self) -> SightStoreFactory:
        """Override with a builder of subjects in a mode, on a given clock and id source."""
        raise NotImplementedError

    async def _sight_pair(
        self, factory: SightStoreFactory, mode: SightMode, history: _History | None = None
    ) -> tuple[PersonModelStore, PersonModelStore]:
        """Two subjects in ``mode`` that took one history, act by act.

        :func:`_sight_history`, or ``history`` where one is given.
        """
        made = []
        for _ in range(2):
            store = factory(mode, now=ticking(), new_id=_numbered())
            await (history or _sight_history)(store)
            made.append(store)
        return made[0], made[1]

    async def _holding_only(
        self, factory: SightStoreFactory, sight: Sight, history: _History | None = None
    ) -> PersonModelStore:
        """The same store holding only what ``sight`` holds (ADR-0383 §9:3).

        The history less what the sight does not hold: nothing where it does not hold the
        owner (ADR-0442 §9:3); otherwise every record of the owner but those of the last
        two pins it does not see by their stamps (§9:4), which the history writes last so
        that every id and instant before them is the one the whole history gave. For a
        sight carrying a ``covers`` bound, :func:`_covers_history`, which writes last every
        record such a bound of the owner and the entity leaves out (ADR-0455 §3:4).
        """
        store = factory(SightMode.WITHHOLD, now=ticking(), new_id=_numbered())
        await (history or _sight_history)(store, keeping=sight.sees)
        if not sight.holds_person(OWNER_PERSON_ID):
            await store.clear()
        return store

    @pytest.mark.parametrize("sight_name", list(SIGHTS))
    async def test_a_bound_store_answers_as_the_same_store_holding_only_what_its_sight_sees(
        self, sight_store_factory: SightStoreFactory, sight_name: str
    ) -> None:
        """§9:3's shared obligation, for every read member (§7:2, §8:1, §8:2).

        The store holds the owner alone. Bound to a sight, it answers every call in the
        battery as the same store holding only what the sight holds: the owner with
        their profile where every bound is the owner's (ADR-0442 §9:3), and of their pins
        those it sees by their stamps (§9:4); nothing at all otherwise, "no such person"
        included.
        """
        sight = SIGHTS[sight_name]
        # ADR-0455 §3:4: a sight carrying a ``covers`` bound reads a history whose records
        # it leaves out are written last, as every other sight's are.
        history = _covers_history if _carries_covers(sight) else None
        bound_store, _ = await self._sight_pair(sight_store_factory, SightMode.WITHHOLD, history)
        holding_only = await self._holding_only(sight_store_factory, sight, history)
        await assert_answers_alike(bound_store.bound(sight), holding_only, _sight_battery())

    async def test_the_sights_withhold_what_they_do_not_see(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """Each sight's held set, read off the pins' privacies, not off the predicate.

        The owner's work and a run hold the owner's model, but the pin scored the entity's
        alone (§9:4, §14's row A4); the owner's work in a default chat, whose ``covers``
        bound holds the owner and the entity, and the same work unminted, hold the owner
        and of their records those scored anyone alone, every other being the owner's
        alone (ADR-0455 §3:4; ADR-0442 §9:1, §9:3); every other sight holds nothing, an
        anyone bound, an entity's and a work with an unidentified sender beside the owner
        among them, the pin scored anyone included (§9:3).
        """
        store, _ = await self._sight_pair(sight_store_factory, SightMode.WITHHOLD)
        everything = await store.export()
        assert everything.persons
        assert everything.changes
        assert everything.style_marks
        assert everything.suggestions
        unseen = {one.id for one in everything.pins if OWNER_PERSON_ID not in _names(one.score)}
        anyones = {one.id for one in everything.pins if privacy_of(one.score).is_anyone}
        assert len(unseen) == 1
        assert anyones
        ((_, profile),) = everything.profiles
        assert profile.language == _HIDDEN, "the premise: a part at no one"
        for name, sight in SIGHTS.items():
            exported = await store.bound(sight).export()
            if name in {"owners-work", "run-over-the-owners-domain", "run-over-the-shared-things"}:
                assert exported == _seen_by_the_owner(everything), name
                model = await store.bound(sight).read(OWNER_PERSON_ID)
                assert model is not None, name
                assert {one.id for one in model.pins} & unseen == set(), name
                assert model.profile.language is None, name
                held = {one.field for one in model.profile.parts}
                assert ProfileField.LANGUAGE not in held, name
            elif name in _DEFAULT_CHATS:
                assert exported == _seen_by(everything, (OWNER_PERSON_ID, AN_ENTITY)), name
                model = await store.bound(sight).read(OWNER_PERSON_ID)
                assert model is not None, name
                assert {one.id for one in model.pins} == anyones, name
                assert model.profile.parts == (), name
                assert model.changes == (), name
                assert model.style_marks == (), name
                assert model.suggestions == (), name
            else:
                assert exported == type(exported)(), name
                assert await store.bound(sight).read(OWNER_PERSON_ID) is None, name

    async def test_the_owners_person_and_profile_are_held_by_the_owners_work_alone(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """ADR-0442 §9:3, §9:4: a ``Person`` where every bound is that person's own.

        The owner's ``Person`` and ``Profile`` are held by the owner's work and by no work
        whose bounds are not all the owner's: an unidentified sender's beside the owner,
        an entity's, and an event's with Unknown requesting; and so the profile's field
        and pin scored anyone are not held by them either.
        """
        store = sight_store_factory(SightMode.WITHHOLD, now=ticking(), new_id=_numbered())
        anyone = Score.of(
            Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
        )
        assert (
            await store.set_field(
                OWNER_PERSON_ID, ProfileField.NAME, "Sam", act=PANEL, score=anyone
            )
        ).kind is WRITTEN
        assert (
            await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=anyone)
        ).kind is WRITTEN
        held = await store.bound(SIGHTS["owners-work"]).read(OWNER_PERSON_ID)
        assert held is not None
        assert held.profile == (await owner(store)).profile
        owner_beside_a_stranger = Sight.of_work(
            (OWNER_PERSON_ID,),
            (InputSender(speaker=OWNER_PERSON_ID), InputSender(speaker=UNKNOWN)),
            activation=OWN_ACTIVATION,
            privacy=None,
            ask_answered=False,
        )
        for sight in (
            owner_beside_a_stranger,
            SIGHTS["entitys-work"],
            SIGHTS["unknowns-work-with-no-sender"],
            SIGHTS["unidentified-senders-work"],
        ):
            bound = store.bound(sight)
            assert await bound.read(OWNER_PERSON_ID) is None
            exported = await bound.export()
            assert exported == type(exported)()

    async def test_a_pin_naming_neither_the_owner_nor_anyone_is_not_held_by_the_owners_sight(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """ADR-0442 §9:4, §14's row A4: a pin is held with its person and by its stamps.

        A pin scored the entity's alone is in no read of the owner's sight nor of the
        owner's work, and ``remove_pin`` of it through them answers ``unknown_record``,
        writing nothing; the unbound store holds it.
        """
        store = sight_store_factory(SightMode.WITHHOLD, now=ticking(), new_id=_numbered())
        pinned = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=_ENTITYS)
        assert pinned.kind is WRITTEN
        assert pinned.record_id is not None
        for sight in (Sight.of_owners_act(None), SIGHTS["owners-work"]):
            bound = store.bound(sight)
            model = await bound.read(OWNER_PERSON_ID)
            assert model is not None
            assert model.pins == ()
            assert (await bound.export()).pins == ()
            removed = await bound.remove_pin(OWNER_PERSON_ID, pinned.record_id)
            assert (removed.kind, removed.refusal) == (
                REFUSED,
                PersonModelRefusal.UNKNOWN_RECORD,
            )
        unbound = await owner(store)
        assert [(one.id, one.removed_at) for one in unbound.pins] == [(pinned.record_id, None)]

    @pytest.mark.parametrize("sight_name", ["owners-act", "owners-work"])
    async def test_a_write_neither_stops_at_names_nor_takes_up_a_record_its_sight_does_not_hold(
        self, sight_store_factory: SightStoreFactory, sight_name: str
    ) -> None:
        """ADR-0442 §9:4 with ADR-0383 §7:5: a record not held is as one never held.

        A standing pin, a mark and a pending suggestion scored the entity's alone (row A4)
        do not make the owner's pin, mark or suggestion on the same memory ``unchanged``,
        are never named by the answer, and are not accepted by the owner's pin: each stays
        as it was, beside what the owner's sight wrote.
        """
        store = sight_store_factory(SightMode.WITHHOLD, now=ticking(), new_id=_numbered())
        theirs = [
            await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=_ENTITYS),
            await store.add_style_mark(OWNER_PERSON_ID, MEMORY, score=_ENTITYS),
            await store.record_suggestion(
                OWNER_PERSON_ID, pin_suggestion("memory:later"), score=_ENTITYS
            ),
            await store.add_pin(OWNER_PERSON_ID, "memory:third", act=PANEL, score=_ENTITYS),
        ]
        assert [one.kind for one in theirs] == [WRITTEN] * len(theirs)
        unseen = {one.record_id for one in theirs}
        bound = store.bound(_sight(sight_name))
        written = [
            await bound.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS),
            await bound.add_style_mark(OWNER_PERSON_ID, MEMORY, score=OWNERS_STAMPS),
            await bound.record_suggestion(
                OWNER_PERSON_ID, pin_suggestion("memory:later"), score=OWNERS_STAMPS
            ),
            await bound.record_suggestion(
                OWNER_PERSON_ID, pin_suggestion("memory:third"), score=OWNERS_STAMPS
            ),
        ]
        assert [one.kind for one in written] == [WRITTEN] * len(written)
        assert not unseen & {one.record_id for one in written}
        taken = await bound.add_pin(OWNER_PERSON_ID, "memory:later", act=PANEL, score=OWNERS_STAMPS)
        assert taken.kind is WRITTEN
        model = await bound.read(OWNER_PERSON_ID)
        assert model is not None
        assert {one.id for one in model.pins} == {written[0].record_id, taken.record_id}
        assert [one.id for one in model.style_marks] == [written[1].record_id]
        assert [one.id for one in model.suggestions] == [written[3].record_id]
        exported = {one.id: one for one in (await store.export()).suggestions}
        theirs_now = exported[str(theirs[2].record_id)]
        assert (theirs_now.state, theirs_now.score) == (SuggestionState.PENDING, _ENTITYS)
        assert exported[str(written[2].record_id)].state is SuggestionState.ACCEPTED

    # --- a profile's parts, each by its own score (ADR-0454 §2:1, §5) -------------------

    @pytest.mark.parametrize("sight_name", ["owners-act", "owners-work"])
    async def test_each_part_is_held_by_its_own_score_and_the_profile_scored_by_those_held(
        self, sight_store_factory: SightStoreFactory, sight_name: str
    ) -> None:
        """ADR-0454 §2:1, ADR-0442 §9:4 from PI-b2: a bound store holds each part of a
        profile with its person and also by its own score, through the sight as it stands.

        A part at the owner alone, one of two stamps whose meet names the owner and one at
        anyone are held; one at the entity alone and one at no one (two stamps met) are not.
        ``read`` and ``export`` give the profile without the parts not held, its score the
        parts held and the hub's stamp; the unbound store holds every part, so the stored
        score stays every part's.
        """
        store = sight_store_factory(SightMode.WITHHOLD, now=ticking(), new_id=_numbered())
        for field, value, score in (
            (ProfileField.NAME, "Sam", OWNERS_STAMPS),
            (ProfileField.ADDRESS, "Sammy", _TWO_STAMPS_HELD),
            (ProfileField.TIME_ZONE, "Europe/Rome", _ANYONES),
            (ProfileField.ASSISTANT_NAME, "Hal", _ENTITYS),
            (ProfileField.LANGUAGE, _HIDDEN, _NO_ONES_PART),
        ):
            written = await store.set_field(OWNER_PERSON_ID, field, value, act=PANEL, score=score)
            assert written.kind is WRITTEN
        bound = store.bound(_sight(sight_name))

        model = await bound.read(OWNER_PERSON_ID)

        assert model is not None
        held = {ProfileField.NAME, ProfileField.ADDRESS, ProfileField.TIME_ZONE}
        assert {one.field for one in model.profile.parts} == held
        assert (model.profile.name, model.profile.address, model.profile.time_zone) == (
            "Sam",
            "Sammy",
            "Europe/Rome",
        )
        assert model.profile.assistant_name is None
        assert model.profile.language is None
        assert model.profile.score == profile_score(model.profile.parts)
        assert {one.field for one in model.changes} == held
        ((_, exported),) = (await bound.export()).profiles
        assert exported == model.profile
        whole = (await owner(store)).profile
        assert {one.field for one in whole.parts} == set(ProfileField)
        assert whole.score == profile_score(whole.parts)
        assert model.profile == whole.without((ProfileField.ASSISTANT_NAME, ProfileField.LANGUAGE))

    async def _hidden(self, factory: SightStoreFactory) -> PersonModelStore:
        """A store whose owner's language is a part at no one, written unbound, as ADR-0448
        §3:1's fault leaves one: no sight of the owner holds it (ADR-0454 §5's routes)."""
        store = factory(SightMode.WITHHOLD, now=ticking(), new_id=_numbered())
        written = await store.set_field(
            OWNER_PERSON_ID, ProfileField.LANGUAGE, _HIDDEN, act=PANEL, score=_NO_ONES_PART
        )
        assert written.kind is WRITTEN
        return store

    @pytest.mark.parametrize("sight_name", ["owners-act", "owners-work"])
    async def test_a_set_of_the_hidden_value_is_written_with_no_old_and_replaces_the_part(
        self, sight_store_factory: SightStoreFactory, sight_name: str
    ) -> None:
        """ADR-0454 §5:1, its table's first row: a set equal to the value of a part the
        sight does not hold is decided as for a field holding no value: ``written``, a change
        holding no ``old`` at the write's score, and the field's part replaced, which the
        bound store then holds. The change that wrote the hidden part stays in the log under
        its own stamps (§5:3)."""
        store = await self._hidden(sight_store_factory)
        bound = store.bound(_sight(sight_name))

        written = await bound.set_field(
            OWNER_PERSON_ID, ProfileField.LANGUAGE, _HIDDEN, act=PANEL, score=OWNERS_STAMPS
        )

        assert (written.kind, written.refusal, written.record_id) == (WRITTEN, None, None)
        model = await bound.read(OWNER_PERSON_ID)
        assert model is not None
        assert model.profile.language == _HIDDEN
        assert model.profile.part(ProfileField.LANGUAGE) == ProfilePart(
            field=ProfileField.LANGUAGE, score=OWNERS_STAMPS
        )
        ((change),) = model.changes
        assert (change.old, change.new, change.score) == (None, _HIDDEN, OWNERS_STAMPS)
        log = (await store.export()).changes
        assert [(one.old, one.new, one.score) for one in log] == [
            (None, _HIDDEN, _NO_ONES_PART),
            (None, _HIDDEN, OWNERS_STAMPS),
        ]

    @pytest.mark.parametrize("sight_name", ["owners-act", "owners-work"])
    async def test_a_set_of_another_value_logs_no_old_and_replaces_value_and_part(
        self, sight_store_factory: SightStoreFactory, sight_name: str
    ) -> None:
        """ADR-0454 §5:1, its table's second row: ``written``, a change with no ``old``, and
        the row's value and part replaced; the hidden value enters no answer and no change
        the bound store holds (§5:3), and its own change stays in the log."""
        store = await self._hidden(sight_store_factory)
        bound = store.bound(_sight(sight_name))

        written = await bound.set_field(
            OWNER_PERSON_ID, ProfileField.LANGUAGE, "Latin", act=PANEL, score=OWNERS_STAMPS
        )

        assert written.kind is WRITTEN
        model = await bound.read(OWNER_PERSON_ID)
        assert model is not None
        assert [(one.old, one.new) for one in model.changes] == [(None, "Latin")]
        whole = await owner(store)
        assert whole.profile.language == "Latin"
        assert whole.profile.part(ProfileField.LANGUAGE) == ProfilePart(
            field=ProfileField.LANGUAGE, score=OWNERS_STAMPS
        )
        assert [(one.old, one.new, one.score) for one in whole.changes] == [
            (None, _HIDDEN, _NO_ONES_PART),
            (None, "Latin", OWNERS_STAMPS),
        ]
        assert _HIDDEN not in _strings(written.model_dump(mode="json"))
        assert _HIDDEN not in _strings(model.model_dump(mode="json"))
        assert _HIDDEN not in _strings((await bound.export()).model_dump(mode="json"))

    @pytest.mark.parametrize("sight_name", ["owners-act", "owners-work"])
    async def test_a_clear_of_a_part_not_held_is_unchanged_and_changes_nothing(
        self, sight_store_factory: SightStoreFactory, sight_name: str
    ) -> None:
        """ADR-0454 §5:1, its table's third row: clearing a field whose part the sight does
        not hold answers ``unchanged``, logs nothing, and the hidden part stays."""
        store = await self._hidden(sight_store_factory)
        before = await store.export()

        cleared = await store.bound(_sight(sight_name)).set_field(
            OWNER_PERSON_ID, ProfileField.LANGUAGE, None, act=PANEL, score=OWNERS_STAMPS
        )

        assert (cleared.kind, cleared.refusal, cleared.record_id) == (UNCHANGED, None, None)
        assert await store.export() == before

    @pytest.mark.parametrize("sight_name", ["owners-act", "owners-work"])
    async def test_an_accepted_suggestion_over_a_part_not_held_is_written_with_no_old(
        self, sight_store_factory: SightStoreFactory, sight_name: str
    ) -> None:
        """ADR-0454 §5:2, its table's fourth and fifth rows: a field suggestion equal to the
        hidden value is recorded, as for a field holding no value, where the unbound store
        holds it already; accepted, it is written as §5:1 has it, its change holding no
        ``old`` and its change and part at ADR-0443 §4:2's score, the suggestion's narrowed
        to the acceptance's privacy."""
        store = await self._hidden(sight_store_factory)
        bound = store.bound(_sight(sight_name))
        proposed = field_suggestion(ProfileField.LANGUAGE, _HIDDEN)
        unbound = await store.record_suggestion(OWNER_PERSON_ID, proposed, score=OWNERS_STAMPS)
        assert unbound.kind is UNCHANGED, "the premise: the store holds the value"

        recorded = await bound.record_suggestion(OWNER_PERSON_ID, proposed, score=OWNERS_STAMPS)
        assert recorded.kind is WRITTEN
        assert recorded.record_id is not None
        accepted = await bound.accept_suggestion(
            OWNER_PERSON_ID, recorded.record_id, by=OWNER_PERSON_ID, score=OWNERS_STAMPS
        )

        assert (accepted.kind, accepted.record_id) == (WRITTEN, recorded.record_id)
        model = await bound.read(OWNER_PERSON_ID)
        assert model is not None
        ((change),) = model.changes
        named = narrowed_to_the_meet(OWNERS_STAMPS, privacy_of(OWNERS_STAMPS))
        assert (change.old, change.new, change.suggestion_id) == (
            None,
            _HIDDEN,
            recorded.record_id,
        )
        assert change.score == named
        assert model.profile.part(ProfileField.LANGUAGE) == ProfilePart(
            field=ProfileField.LANGUAGE, score=named
        )
        assert len((await store.export()).changes) == 2

    async def test_a_bound_store_refuses_a_write_for_a_person_it_does_not_hold(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """§7:5, §8:2: every write naming a person not held is ``unknown_person``.

        Through an unidentified sender's work, which holds no person (ADR-0442 §9:3), as
        for a person the store never held: nothing is written, and no second model is
        created beside the one withheld (§7:11). ``clear`` holds no person here, so it
        erases and counts nothing. The unbound store answers as before.
        """
        store, _ = await self._sight_pair(sight_store_factory, SightMode.WITHHOLD)
        bound = store.bound(SIGHTS["unidentified-senders-work"])
        before = await store.export()
        held = await store.read(OWNER_PERSON_ID)
        assert held is not None
        pin, mark = held.pins[-1].id, held.style_marks[-1].id
        pending = held.suggestions[0].id
        refused = [
            await bound.set_field(
                OWNER_PERSON_ID,
                ProfileField.NAME,
                "Elsewhere",
                act=PANEL,
                score=OWNERS_STAMPS,
            ),
            await bound.add_pin(OWNER_PERSON_ID, "memory:later", act=PANEL, score=OWNERS_STAMPS),
            await bound.remove_pin(OWNER_PERSON_ID, pin),
            await bound.add_style_mark(OWNER_PERSON_ID, "memory:later", score=OWNERS_STAMPS),
            await bound.remove_style_mark(OWNER_PERSON_ID, mark),
            await bound.record_suggestion(
                OWNER_PERSON_ID,
                pin_suggestion("memory:later"),
                score=OWNERS_STAMPS,
            ),
            await bound.accept_suggestion(
                OWNER_PERSON_ID, pending, by=OWNER_PERSON_ID, score=OWNERS_STAMPS
            ),
            await bound.dismiss_suggestion(OWNER_PERSON_ID, pending),
        ]
        assert [(one.kind, one.refusal) for one in refused] == [
            (REFUSED, PersonModelRefusal.UNKNOWN_PERSON)
        ] * len(refused)
        assert await bound.clear() == 0
        assert await store.export() == before
        owners = store.bound(SIGHTS["owners-work"])
        written = await owners.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            "Later",
            act=PANEL,
            score=OWNERS_STAMPS,
        )
        assert written.kind is WRITTEN

    @pytest.mark.parametrize("unheld", ["change", "part", "pin", "mark", "suggestion"])
    async def test_a_bound_stores_clear_leaves_whole_a_person_keeping_a_record_it_does_not_hold(
        self, sight_store_factory: SightStoreFactory, unheld: str
    ) -> None:
        """ADR-0383 §7:2, §7:5, §8:1, as ADR-0452 §3:2 leaves a conversation.

        A person keeping a change, a part of their profile (from PI-b2, ADR-0454 §2:1: a
        field the sight never held, its part and its change both unheld), a pin, a mark or
        a suggestion the bound store does not hold by its stamps, written last beside records
        it holds, is left whole (ADR-0456 §7:1): nothing
        of theirs is erased or counted, and the answer is a clear that held no one. A
        person every record of whom it holds is erased whole and counted, as the unbound
        store counts them. No production caller binds ``clear``.
        """
        sight = SIGHTS["run-over-the-owners-domain"]

        async def held_wholly() -> PersonModelStore:
            built = sight_store_factory(SightMode.WITHHOLD, now=ticking(), new_id=_numbered())
            await built.set_field(
                OWNER_PERSON_ID, ProfileField.NAME, "Later", act=PANEL, score=OWNERS_STAMPS
            )
            await built.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
            return built

        store = await held_wholly()
        if unheld == "change":
            written = await store.set_field(
                OWNER_PERSON_ID, ProfileField.NAME, "Elsewhere", act=PANEL, score=_ENTITYS
            )
        elif unheld == "part":
            written = await store.set_field(
                OWNER_PERSON_ID, ProfileField.LANGUAGE, _HIDDEN, act=PANEL, score=_NO_ONES_PART
            )
        elif unheld == "pin":
            written = await store.add_pin(
                OWNER_PERSON_ID, "memory:later", act=PANEL, score=_ENTITYS
            )
        elif unheld == "mark":
            written = await store.add_style_mark(OWNER_PERSON_ID, "memory:later", score=_ENTITYS)
        else:
            written = await store.record_suggestion(
                OWNER_PERSON_ID, pin_suggestion("memory:later"), score=_ENTITYS
            )
        assert written.kind is WRITTEN
        before = await store.export()
        assert await store.bound(sight).clear() == 0
        assert await store.export() == before

        bound_store, twin = await held_wholly(), await held_wholly()
        cleared = await bound_store.bound(sight).clear()
        assert cleared == await twin.clear()
        assert cleared > 2
        exported = await bound_store.export()
        assert exported == type(exported)()

    async def test_a_store_built_to_count_withholds_all_the_same(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """ADR-0420 §6:10: ``SightMode`` is read by nothing from PI-a.

        A store built in the counting mode and bound to a sight answers every call in the
        battery as one built to withhold, writes no ``sight_counted`` event, and refuses a
        write naming a person its sight does not hold.
        """
        counting, _ = await self._sight_pair(sight_store_factory, SightMode.COUNT)
        withholding, _ = await self._sight_pair(sight_store_factory, SightMode.WITHHOLD)
        for sight in (SIGHTS["owners-work"], SIGHTS["unidentified-senders-work"]):
            with structlog.testing.capture_logs() as events:
                await assert_answers_alike(
                    counting.bound(sight), withholding.bound(sight), _sight_battery()
                )
            assert not [event for event in events if event["event"] == "sight_counted"]
        written = await counting.bound(SIGHTS["unidentified-senders-work"]).set_field(
            OWNER_PERSON_ID, ProfileField.NAME, "Counted", act=PANEL, score=OWNERS_STAMPS
        )
        assert (written.kind, written.refusal) == (REFUSED, PersonModelRefusal.UNKNOWN_PERSON)

    async def test_a_store_bound_twice_is_bound_to_the_meet_of_the_two_sights(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """§6:6, §7:1: binding again never widens; two sights that do not meet are refused."""
        store, _ = await self._sight_pair(sight_store_factory, SightMode.WITHHOLD)
        owners = SIGHTS["owners-work"]
        twice = store.bound(owners).bound(SIGHTS["unidentified-senders-work"])
        assert await twice.read(OWNER_PERSON_ID) is None
        with pytest.raises(ValueError, match="meet"):
            store.bound(owners).bound(SIGHTS["run-over-the-shared-things"])

    async def test_a_bound_store_reads_what_the_unbound_store_writes_after_binding(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """§7:1: a binding is over the store's own records, not a copy of them."""
        store = sight_store_factory(SightMode.WITHHOLD, now=ticking(), new_id=_numbered())
        bound = store.bound(SIGHTS["owners-work"])
        await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        model = await bound.read(OWNER_PERSON_ID)
        assert model is not None
        assert [one.memory_id for one in model.pins] == [MEMORY]

    # --- a store bound to the owner's sight (ADR-0420 §6:9; ADR-0442 §8:4) ----------

    @pytest.mark.parametrize("mode", list(SightMode))
    @pytest.mark.parametrize("act", list(_OWNERS_ACTS))
    async def test_the_owners_sight_is_withheld_for_in_either_mode_and_counts_nothing(
        self, sight_store_factory: SightStoreFactory, act: str, mode: SightMode
    ) -> None:
        """ADR-0385 §3:5, ADR-0420 §6:10: bound to the owner's sight, a store withholds.

        §9:3's obligation, with the bound store built in ``mode``: it answers every call
        in the battery as the same store holding only what the owner's sight holds, in
        the counting build too, and writes no ``sight_counted`` event (ADR-0383 §11:1).
        """
        sight = _OWNERS_ACTS[act]
        bound_store, _ = await self._sight_pair(sight_store_factory, mode)
        holding_only = await self._holding_only(sight_store_factory, sight)
        with structlog.testing.capture_logs() as events:
            await assert_answers_alike(bound_store.bound(sight), holding_only, _sight_battery())
        assert not [event for event in events if event["event"] == "sight_counted"]

    @pytest.mark.parametrize("mode", list(SightMode))
    async def test_the_owners_sight_holds_the_domain_it_names_and_from_none_both(
        self, sight_store_factory: SightStoreFactory, mode: SightMode
    ) -> None:
        """ADR-0420 §6:9, ADR-0442 §8:4, §9:1: the owner's model from none and from the
        owner's domain, a ``Person`` by its person's domain for ``export_domain``.

        The sight from the shared things holds nothing of it. Neither holds the pin scored
        the entity's alone (§9:4, §14's row A4), nor the part at no one (ADR-0454 §2:1).
        """
        store, _ = await self._sight_pair(sight_store_factory, mode)
        everything = await store.export()
        assert everything.persons
        seen = _seen_by_the_owner(everything)
        assert seen != everything
        for act in ("from-none", "from-the-owners-domain"):
            assert await store.bound(_OWNERS_ACTS[act]).export() == seen, act
        shared = store.bound(_OWNERS_ACTS["from-the-shared-things"])
        exported = await shared.export()
        assert exported == type(exported)()
        assert await shared.read(OWNER_PERSON_ID) is None

    async def test_under_the_exports_domain_bound_a_write_reads_a_part_carried_with_its_person(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """ADR-0456 §2:1 with ADR-0454 §5:1: the value a write decides on is the one the store,
        as bound, holds, by the same predicate its reads take. Under ``export_domain``'s
        domain bound the seeded zone's part, at the hub's stamp alone, goes with its person,
        so a set of the same value through that sight answers ``unchanged`` and logs nothing,
        as for a value held. No production writer is bound to that sight."""
        store = sight_store_factory(SightMode.WITHHOLD, now=ticking(), new_id=_numbered())
        seeded = await store.set_field(
            OWNER_PERSON_ID, ProfileField.TIME_ZONE, "UTC", act=PANEL, score=HUB_SCORE
        )
        assert seeded.kind is WRITTEN
        before = await store.export()

        again = await store.bound(_OWNERS_ACTS["from-the-owners-domain"]).set_field(
            OWNER_PERSON_ID, ProfileField.TIME_ZONE, "UTC", act=PANEL, score=OWNERS_STAMPS
        )

        assert again.kind is UNCHANGED
        assert await store.export() == before

    async def test_an_export_carries_a_persons_records_with_their_person(
        self, sight_store_factory: SightStoreFactory
    ) -> None:
        """ADR-0456 §2:1: under ``export_domain``'s domain bound, a change, pin, mark or
        suggestion goes with its ``Person``, by the person's domain, whatever home its own
        score derives.

        The hub's seed of the time zone, a change at the hub's stamp alone whose score
        derives the shared things, is in the owner's domain's export and not the shared
        things'; and so, from PI-b2, is its part, the seeded zone, held on its own score
        (ADR-0454 §2:1) and carried with its person (§2:1's limb for a part). The two exports
        together miss nothing the owner's model holds, a part included, and hold each once.
        """
        store = sight_store_factory(SightMode.WITHHOLD, now=ticking(), new_id=_numbered())
        seeded = await store.set_field(
            OWNER_PERSON_ID, ProfileField.TIME_ZONE, "UTC", act=PANEL, score=HUB_SCORE
        )
        assert seeded.kind is WRITTEN
        await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        # A pin, a mark and a suggestion of the other home, each at the hub's stamp alone.
        for written in (
            await store.add_pin(OWNER_PERSON_ID, "memory:hubs", act=PANEL, score=HUB_SCORE),
            await store.add_style_mark(OWNER_PERSON_ID, "memory:hubs", score=HUB_SCORE),
            await store.record_suggestion(
                OWNER_PERSON_ID, pin_suggestion("memory:later"), score=HUB_SCORE
            ),
        ):
            assert written.kind is WRITTEN
        everything = await store.export()
        assert derived_home(HUB_SCORE) == RecordHome.shared()
        owners = await store.bound(_OWNERS_ACTS["from-the-owners-domain"]).export()
        shared = await store.bound(_OWNERS_ACTS["from-the-shared-things"]).export()
        for part in ("changes", "pins", "style_marks", "suggestions"):
            hubs = [one for one in getattr(everything, part) if one.score == HUB_SCORE]
            assert hubs, part
            assert all(one in getattr(owners, part) for one in hubs), part
            assert not set(hubs) & set(getattr(shared, part)), part
        for part in ("changes", "pins", "style_marks", "suggestions"):
            union = {*getattr(owners, part), *getattr(shared, part)}
            assert union == set(getattr(everything, part)), part
        # ADR-0456 §2:1 from PI-b2: the seeded zone's part goes with its person.
        ((_, whole),) = everything.profiles
        seeded_part = whole.part(ProfileField.TIME_ZONE)
        assert seeded_part is not None
        assert seeded_part.score == HUB_SCORE, "the premise: a part at the hub's stamp alone"
        ((_, owners_profile),) = owners.profiles
        assert owners_profile == whole
        assert shared.profiles == ()
        exported_parts = [
            one for _, profile in (*owners.profiles, *shared.profiles) for one in profile.parts
        ]
        assert sorted(exported_parts, key=lambda one: one.field.value) == sorted(
            whole.parts, key=lambda one: one.field.value
        )

    @pytest.mark.parametrize("mode", list(SightMode))
    async def test_the_owners_sight_refuses_a_write_naming_a_person_it_does_not_see(
        self, sight_store_factory: SightStoreFactory, mode: SightMode
    ) -> None:
        """ADR-0383 §7:5, §8:2 for the owner's sight, in either mode.

        From the shared things, a write naming the owner is ``unknown_person``, as for a
        person never held, and ``clear`` erases nothing; nothing is written.
        """
        store, _ = await self._sight_pair(sight_store_factory, mode)
        bound = store.bound(_OWNERS_ACTS["from-the-shared-things"])
        before = await store.export()
        refused = [
            await bound.set_field(
                OWNER_PERSON_ID,
                ProfileField.NAME,
                "Elsewhere",
                act=PANEL,
                score=OWNERS_STAMPS,
            ),
            await bound.add_pin(OWNER_PERSON_ID, "memory:later", act=PANEL, score=OWNERS_STAMPS),
            await bound.add_style_mark(OWNER_PERSON_ID, "memory:later", score=OWNERS_STAMPS),
        ]
        assert [(one.kind, one.refusal) for one in refused] == [
            (REFUSED, PersonModelRefusal.UNKNOWN_PERSON)
        ] * len(refused)
        assert await bound.clear() == 0
        assert await store.export() == before


#: A score whose privacy is the entity's alone: names neither the owner nor anyone
#: (ADR-0442 §14's row A4).
_ENTITYS: Final = Score.of(
    Stamp(speaker=AN_ENTITY, viewers=Viewers.named((AN_ENTITY,)), sureness=Sureness.NORMAL)
)

#: A score whose privacy is anyone: the owner's stamp at anyone.
_ANYONES: Final = Score.of(
    Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
)

#: A part at privacy no one, as ADR-0448 §3:1's fault leaves one: no stamp names viewers of
#: no one alone, so two stamps whose viewers meet in no one (ADR-0454 §10's harness note).
_NO_ONES_PART: Final = Score.of(
    Stamp(
        speaker=OWNER_PERSON_ID,
        viewers=Viewers.named((OWNER_PERSON_ID,)),
        sureness=Sureness.NORMAL,
    ),
    Stamp(speaker=AN_ENTITY, viewers=Viewers.named((AN_ENTITY,)), sureness=Sureness.NORMAL),
)

#: A part of two stamps the owner's sights hold: its privacy, their meet, names the owner.
_TWO_STAMPS_HELD: Final = Score.of(
    Stamp(
        speaker=OWNER_PERSON_ID,
        viewers=Viewers.named((OWNER_PERSON_ID, AN_ENTITY)),
        sureness=Sureness.NORMAL,
    ),
    Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.WEAK),
)

#: The value of a part no sight of the owner holds: no answer of a bound store names it.
_HIDDEN: Final = "Quenya"


def _seen_by_the_owner(exported: PersonModelExport) -> PersonModelExport:
    """``exported`` less every record a sight of the owner does not hold by its stamps.

    Read off each record's privacy (:func:`_names`), not off the sight's predicate: each
    profile without its parts that name neither the owner nor anyone, and the changes, pins,
    marks and suggestions alike (ADR-0442 §9:4, ADR-0454 §2:1).
    """
    return _seen_by(exported, (OWNER_PERSON_ID,))


#: The sights of :data:`SIGHTS` that carry a ``covers`` bound of the owner and the entity.
_DEFAULT_CHATS: Final = frozenset(
    {"owners-work-in-a-default-chat", "unminted-owners-work-in-a-default-chat"}
)


def _carries_covers(sight: Sight) -> bool:
    return any(one.kind is SightBoundKind.COVERS for one in sight.bounds)


def _seen_by(exported: PersonModelExport, viewers: tuple[str, ...]) -> PersonModelExport:
    """``exported`` less every record whose privacy does not let all of ``viewers`` see it.

    Read off each record's privacy (:func:`_names`), not off a sight's predicate.
    """

    def held(score: Score) -> bool:
        return set(viewers) <= set(_names(score))

    return exported.model_copy(
        update={
            "profiles": tuple(
                (person, profile.without(one.field for one in profile.parts if not held(one.score)))
                for person, profile in exported.profiles
            ),
            "changes": tuple(one for one in exported.changes if held(one.score)),
            "pins": tuple(one for one in exported.pins if held(one.score)),
            "style_marks": tuple(one for one in exported.style_marks if held(one.score)),
            "suggestions": tuple(one for one in exported.suggestions if held(one.score)),
        }
    )


def _names(score: Score) -> tuple[str, ...]:
    """Whom a score's privacy lets see: anyone as the owner's own, else whom it names."""
    privacy = privacy_of(score)
    return (OWNER_PERSON_ID, AN_ENTITY) if privacy.is_anyone else privacy.names


def _sight(name: str) -> Sight:
    """The owner's own act's sight, from none, or the owner's work's, by name."""
    return Sight.of_owners_act(None) if name == "owners-act" else SIGHTS["owners-work"]


def _numbered() -> Callable[[str], str]:
    """An id source minting ``<kind>-1``, ``<kind>-2`` and on, one count for every kind."""
    numbers = count(1)
    return lambda kind: f"{kind}-{next(numbers)}"


class _History(Protocol):
    """Writes one history into a store, the records ``keeping`` does not keep left out."""

    async def __call__(
        self, store: PersonModelStore, *, keeping: Callable[[Score], bool] = ...
    ) -> None: ...


#: A score whose privacy is the owner and the entity: the owner's in a default chat with
#: providers (ADR-0449 §4:1).
_OWNERS_DEFAULT: Final = Score.of(
    Stamp(
        speaker=OWNER_PERSON_ID,
        viewers=Viewers.named((OWNER_PERSON_ID, AN_ENTITY)),
        sureness=Sureness.NORMAL,
    )
)


async def _covers_history(
    store: PersonModelStore, *, keeping: Callable[[Score], bool] = lambda _score: True
) -> None:
    """A history for a sight carrying a ``covers`` bound of the owner and the entity.

    ADR-0455 §3:4. First every kind of record scored the owner's in a default chat, which
    such a bound sees, and a pin scored anyone; last, each written only where ``keeping``
    keeps its score, every kind of record scored the owner's alone and a pin scored the
    entity's alone, which it leaves out, so a store given the history less those is the
    same store holding only what it sees, every id and instant before them unchanged.
    """
    assert (
        await store.set_field(
            OWNER_PERSON_ID, ProfileField.NAME, "Sam", act=PANEL, score=_OWNERS_DEFAULT
        )
    ).kind is WRITTEN
    pinned = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=_OWNERS_DEFAULT)
    marked = await store.add_style_mark(OWNER_PERSON_ID, MEMORY, score=_OWNERS_DEFAULT)
    suggested = await store.record_suggestion(
        OWNER_PERSON_ID, pin_suggestion("memory:third"), score=_OWNERS_DEFAULT
    )
    anyones = await store.add_pin(OWNER_PERSON_ID, "memory:anyones", act=PANEL, score=_ANYONES)
    assert pinned.kind is marked.kind is suggested.kind is anyones.kind is WRITTEN
    if keeping(OWNERS_STAMPS):
        assert (
            await store.set_field(
                OWNER_PERSON_ID,
                ProfileField.TIME_ZONE,
                "Europe/Rome",
                act=PANEL,
                score=OWNERS_STAMPS,
            )
        ).kind is WRITTEN
        written = (
            await store.add_pin(OWNER_PERSON_ID, OTHER_MEMORY, act=PANEL, score=OWNERS_STAMPS),
            await store.add_style_mark(OWNER_PERSON_ID, OTHER_MEMORY, score=OWNERS_STAMPS),
            await store.record_suggestion(
                OWNER_PERSON_ID,
                field_suggestion(ProfileField.NAME, "Samuel"),
                score=OWNERS_STAMPS,
            ),
        )
        assert all(one.kind is WRITTEN for one in written)
    if keeping(_ENTITYS):
        entitys = await store.add_pin(OWNER_PERSON_ID, "memory:entitys", act=PANEL, score=_ENTITYS)
        assert entitys.kind is WRITTEN


async def _sight_history(
    store: PersonModelStore, *, keeping: Callable[[Score], bool] = lambda _score: True
) -> None:
    """One history touching every kind of record the store holds, in one order.

    Last, a pin scored anyone and a pin scored the entity's alone (ADR-0420 §6:7), and a
    field whose part is at privacy no one, two stamps met (ADR-0454 §2:1), each written only
    where ``keeping`` keeps its score, so a store given the history less one a sight does
    not see is the same store holding only what it sees (ADR-0383 §9:3): a profile without
    that part, and a log without the change that wrote it.
    """
    for field, value in (
        (ProfileField.NAME, "Sam"),
        (ProfileField.TIME_ZONE, "Europe/Rome"),
    ):
        assert (
            await store.set_field(
                OWNER_PERSON_ID,
                field,
                value,
                act=PANEL,
                score=OWNERS_STAMPS,
            )
        ).kind is WRITTEN
    for memory in (MEMORY, OTHER_MEMORY):
        assert (
            await store.add_pin(OWNER_PERSON_ID, memory, act=PANEL, score=OWNERS_STAMPS)
        ).kind is WRITTEN
        assert (
            await store.add_style_mark(OWNER_PERSON_ID, memory, score=OWNERS_STAMPS)
        ).kind is WRITTEN
    first = await store.read(OWNER_PERSON_ID)
    assert first is not None
    await store.remove_pin(OWNER_PERSON_ID, first.pins[0].id)
    await store.remove_style_mark(OWNER_PERSON_ID, first.style_marks[0].id)
    pending = await store.record_suggestion(
        OWNER_PERSON_ID,
        pin_suggestion("memory:third"),
        score=OWNERS_STAMPS,
    )
    dismissed = await store.record_suggestion(
        OWNER_PERSON_ID,
        field_suggestion(ProfileField.NAME, "Samuel"),
        score=OWNERS_STAMPS,
    )
    assert pending.kind is dismissed.kind is WRITTEN
    assert dismissed.record_id is not None
    await store.dismiss_suggestion(OWNER_PERSON_ID, dismissed.record_id)
    for memory, score in (("memory:anyones", _ANYONES), ("memory:entitys", _ENTITYS)):
        if keeping(score):
            pinned = await store.add_pin(OWNER_PERSON_ID, memory, act=PANEL, score=score)
            assert pinned.kind is WRITTEN
    if keeping(_NO_ONES_PART):
        written = await store.set_field(
            OWNER_PERSON_ID, ProfileField.LANGUAGE, _HIDDEN, act=PANEL, score=_NO_ONES_PART
        )
        assert written.kind is WRITTEN


def _sight_battery() -> list[ReadCall[PersonModelStore]]:
    """Every read member, a person held and one never held among them."""
    return [
        ReadCall("read(owner)", lambda store: store.read(OWNER_PERSON_ID)),
        ReadCall("read(stranger)", lambda store: store.read(STRANGER)),
        ReadCall("export()", lambda store: store.export()),
    ]


def _strings(value: object) -> list[str]:
    """Every string in a JSON value, keys excepted."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [one for item in value.values() for one in _strings(item)]
    if isinstance(value, list):
        return [one for item in value for one in _strings(item)]
    return []
