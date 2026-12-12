"""A canonical :class:`~ai_assistant.core.protocols.PersonModelStore` fake (ADR-0338 §10).

The shared test double for the person model, so orchestration's person block, and the
lanes after it, can exercise a profile, its change log, pins through successors, style
marks, suggestions and a store that fails, without a file. It keeps everything in
memory and follows the contract's every rule, so a consumer's test sees what the store
would do.

**It holds the owner from the start** (§2:1): built, it holds the one person
:data:`~ai_assistant.core.types.OWNER_PERSON_ID`, created at its clock's first reading,
with a profile that sets no field and carries the hub's stamp alone, as the store is when
first created (ADR-0417 §8:3). The hub's seed (§3:7) is a write a test makes, as the
composition root makes it.

**Every record carries one score** (ADR-0417 §6, ADR-0419 §2), as the contract says: a
minting member records the score it is handed, a changing one the score held and the one
handed together (:func:`~ai_assistant.core.types.scores_together`), save a suggestion a
write decides, which narrows to the privacy of the score handed and takes in no stamp of
it (:func:`~ai_assistant.core.types.narrowed_to_the_meet`, ADR-0443 §4:1), a field's
write gives the field's part its change's score and the profile its parts' with the hub's
stamp, and the change an accepted field suggestion makes carries the suggestion's as
recorded, narrowed the same way (ADR-0443 §4:2). Every
built placement, say and level is derived from a score (§9:2). A score
:func:`~ai_assistant.core.types.checked_stamps` refuses is a ``ValueError``, and one that
is no score a ``TypeError``, before anything is read.

**It checks a field's value exactly as the contract says every store does** (ADR-0338
§3:2), in :func:`profile_value_fault`: the bound on a text field is the composition
root's, so the check is each store's own and the shared suite holds them to one answer,
and a consumer's test cannot pass over a write no deployment would take.

**It mints each record's id once** (§10:3): an id ``new_id`` mints that a record the
store holds already carries, removed or decided ones included, is a store fault, raised
before anything changes, so no two records ever answer to one id.

**It can be told to fail**: :meth:`FakePersonModelStore.fail_next` makes the next
member called raise :class:`~ai_assistant.core.errors.PersonModelStoreError` before it
reads or writes anything, as a store fault would.

Every member runs to its end without awaiting, so on one event loop each is one
indivisible step, which is the exclusion the contract asks of it.

**It can be bound to a sight** (ADR-0383 §7:1), as the store is:
:meth:`FakePersonModelStore.bound` returns a copy sharing every piece of this fake's
state, with the sight set, which withholds, whatever mode it was built in (ADR-0420
§6:10). The copy answers as this fake would holding only the people the sight holds
(ADR-0442 §9:3, :meth:`~ai_assistant.core.types.Sight.holds_person`), each with their
profile, and of their profile's parts, changes, pins, marks and suggestions those the
sight also sees by their own stamps (§9:4, ADR-0454 §2:1): a profile without each part it
does not see, its score then the parts it sees with the hub's stamp. It refuses a write
naming another person ``unknown_person``, and one naming a pin, a mark or a suggestion it
does not see ``unknown_record``; a write naming a field whose part it does not see is
decided as for a field holding no value, replacing that part where it sets one and
changing nothing where it clears it (ADR-0454 §5:1 to §5:3). A ``covers`` bound among the
sight's bounds is decided for each part, change, pin, mark and suggestion by its own
stamps, as every other bound is, and never read for a person, who carries no stamp
(ADR-0442 §9:1, §10:2; ADR-0455 §3:4).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import UTC, datetime
from itertools import count
from typing import TYPE_CHECKING, Final, final
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import ValidationError

from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.errors import PersonModelStoreError
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    Person,
    PersonActHow,
    PersonModel,
    PersonModelAct,
    PersonModelExport,
    PersonModelRefusal,
    PersonModelWrite,
    PersonModelWriteKind,
    PersonRole,
    PersonSuggestion,
    Pin,
    Profile,
    ProfileChange,
    ProfileField,
    RecordHome,
    Score,
    SightMode,
    StyleMark,
    SuggestionKind,
    SuggestionState,
    checked_stamps,
    encodable_text,
    narrowed_to_the_meet,
    privacy_of,
    scores_together,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from ai_assistant.core.types import ProposedSuggestion, Sight

__all__ = [
    "DEFAULT_PROFILE_FIELD_CHARS",
    "FakePersonModelStore",
    "profile_of",
    "profile_value_fault",
]

#: The fake's bound on a text field's length, where a test names none. The deployment's
#: is a composition-root constant (ADR-0338 §3:2); this is only the fake's default.
DEFAULT_PROFILE_FIELD_CHARS: Final = 200


_WRITTEN: Final = PersonModelWriteKind.WRITTEN
_UNCHANGED: Final = PersonModelWriteKind.UNCHANGED

#: The acts that may make a pin (ADR-0338 §4:1).
_PIN_ACTS: Final = frozenset({PersonActHow.PANEL, PersonActHow.APPROVAL})


def profile_value_fault(field: ProfileField, value: str | None, *, chars: int) -> str | None:
    """Why ``value`` is no valid value of ``field``, or ``None`` where it is (ADR-0338 §3:2).

    The contract's rule, as ``PersonModelStore.set_field`` states it: ``None`` clears the
    field; any other value is text, not blank, within ``chars`` characters, the bound a
    composition-root constant holds; and a time zone is a name ``zoneinfo`` resolves.

    Args:
        field: The field written.
        value: The value written, or ``None`` to clear it.
        chars: The bound on a text field's length.

    Returns:
        A code-owned reason, or ``None``.
    """
    if value is None:
        return None
    if not value.strip():
        return "a field is cleared, never set to blank text"
    if len(value) > chars:
        return f"a field's value is at most {chars} characters"
    try:
        encodable_text(value)
    except ValueError:
        return "a field's value is text with a UTF-8 encoding"
    if field is ProfileField.TIME_ZONE:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError, ValueError, OSError:
            # `OSError` too, as the SQLite store (#3328): a long name reaches the file
            # system as a path, and a name it refuses there (ENAMETOOLONG) is no zone.
            return "a time zone is a name zoneinfo resolves"
    return None


def profile_of(*, score: Score, **values: str | None) -> Profile:
    """A profile setting ``values``, each field's part at ``score``, for a test.

    As a store builds one from its writes (ADR-0419 §2:2 to §2:4): each field holding a
    value is a part at the score of the change that set it, here ``score`` for every one,
    and the profile's score is theirs and the hub's stamp. A field given ``None`` is unset.

    Args:
        score: The score of the change that set each field.
        **values: Each field's value, by its name.

    Returns:
        The profile.
    """
    profile = Profile.unset()
    for name, value in values.items():
        if value is not None:
            profile = profile.with_value(ProfileField(name), value, score)
    return profile


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _refused(
    refusal: PersonModelRefusal, *, reason: str | None = None, record_id: str | None = None
) -> PersonModelWrite:
    return PersonModelWrite(
        kind=PersonModelWriteKind.REFUSED, refusal=refusal, reason=reason, record_id=record_id
    )


def _home_of(person_id: str) -> RecordHome | None:
    """The home of a record keyed by ``person_id``: that person's domain (ADR-0383 §3).

    ``None`` where the id does not read back, unchanged, as a person's, as the store has it.
    """
    try:
        home = RecordHome.person(person_id)
    except ValidationError:
        return None
    return home if home.id == person_id else None


def _rule_score(score: object) -> Score | None:
    """A changing write's score: ``None``, or one :func:`checked_stamps` admits."""
    return None if score is None else checked_stamps(score)


def _together(held: Score, score: Score | None) -> Score:
    """A changed record's score: the one it had and ``score`` together (ADR-0417 §4:5)."""
    return held if score is None else scores_together(held, score)


def _decided(held: Score, score: Score | None) -> Score:
    """A decided suggestion's score: ``held`` narrowed to the privacy of ``score``.

    ADR-0443 §4:1 and §8:1: as ADR-0436 §2:1 and §2:2 have it (:func:`narrowed_to_the_meet`),
    taking in no stamp of ``score``, so its persons, Unknown and their sureness stay as
    they were; ``None`` narrows nothing.
    """
    return held if score is None else narrowed_to_the_meet(held, privacy_of(score))


def _checked(value: object, *, name: str) -> str:
    """A non-blank ``str`` argument, or a ``ValueError`` before anything is read."""
    if not isinstance(value, str) or not value.strip():
        msg = f"{name} must be a non-blank str"
        raise ValueError(msg)
    return value


def _scores_of(held: _Held) -> tuple[Score, ...]:
    """The score of each part, change, pin, mark and suggestion of one person's records."""
    return (
        *(one.score for one in held.profile.parts),
        *(one.score for one in held.changes),
        *(one.score for one in held.pins),
        *(one.score for one in held.marks),
        *(one.score for one in held.suggestions),
    )


@dataclass
class _Held:
    """One person's records, in the order written."""

    person: Person
    profile: Profile
    changes: list[ProfileChange] = field(default_factory=list)
    pins: list[Pin] = field(default_factory=list)
    marks: list[StyleMark] = field(default_factory=list)
    suggestions: list[PersonSuggestion] = field(default_factory=list)


@final
class FakePersonModelStore:
    """An in-memory person-model store holding the owner (ADR-0338 §2:1, §10)."""

    def __init__(
        self,
        *,
        field_chars: int = DEFAULT_PROFILE_FIELD_CHARS,
        now: Callable[[], datetime] = _utcnow,
        new_id: Callable[[str], str] | None = None,
        sight_mode: SightMode = SightMode.COUNT,  # noqa: ARG002 — read by nothing (ADR-0420 §6:10)
    ) -> None:
        """Build the store as first created: the owner, with an empty profile.

        Args:
            field_chars: The bound on a text field's length (§3:2).
            now: The clock every instant the store records is read from.
            new_id: Mints a record's id from its kind (``pin``, ``mark`` or
                ``suggestion``); sequential per kind where ``None``. An id it mints
                that a held record carries is refused as a store fault.
            sight_mode: Read by nothing (ADR-0420 §6:10): a copy bound to a sight
                withholds whatever it is.

        Raises:
            ValueError: If ``field_chars`` is below 1.
            PersonModelStoreError: If the clock's first reading, the owner's creation, is
                not an aware instant, as a store's creation would fail.
        """
        if field_chars < 1:
            msg = "a field's bound is at least one character"
            raise ValueError(msg)
        self._chars = field_chars
        # ADR-0026 §2: every reading aware and converted to UTC, checked where it is read.
        self._clock = checked_clock(now, owner="FakePersonModelStore")
        numbers = count(1)
        self._new_id = new_id or (lambda kind: f"{kind}:{next(numbers)}")
        owner = Person(id=OWNER_PERSON_ID, role=PersonRole.OWNER, created_at=self._now())
        # It sets no field and carries the hub's stamp alone (ADR-0417 §8:3).
        first = Profile.unset()
        self._people: dict[str, _Held] = {owner.id: _Held(person=owner, profile=first)}
        #: Whether the next member fails, held in a list so a bound copy shares it.
        self._fail = [False]
        self._sight: Sight | None = None

    def _now(self) -> datetime:
        """One reading of the clock, taken before the write it dates changes anything.

        A reading the clock check refuses is a store fault, raised before any record is
        touched, as the store's own refusal would be (ADR-0026 §4).

        Raises:
            PersonModelStoreError: If the reading is not an aware instant.
        """
        try:
            return self._clock()
        except ClockReadingError as exc:
            msg = f"the person-model store cannot record its clock's reading: {exc}"
            raise PersonModelStoreError(msg) from exc

    def fail_next(self) -> None:
        """Make the next member called raise ``PersonModelStoreError``, touching nothing."""
        self._fail[0] = True

    def _fault(self) -> None:
        if self._fail[0]:
            self._fail[0] = False
            msg = "the fake person-model store was told to fail"
            raise PersonModelStoreError(msg)

    # --- a copy bound to a sight (ADR-0383 §7, §11) -----------------------------------

    def bound(self, sight: Sight) -> FakePersonModelStore:
        """This fake, bound to ``sight`` (ADR-0383 §7:1); the Protocol states the rest.

        A shallow copy sharing every piece of this fake's state, with the sight set: the
        meet of the one it was already bound to, where it was (§6:6).

        It withholds, whatever mode it was built in (ADR-0420 §6:10).

        Raises:
            ValueError: If this fake is already bound to a sight of another reader or
                activation.
        """
        view = copy.copy(self)
        view._sight = sight if self._sight is None else self._sight.meet(sight)
        return view

    def _sees(self, person_id: str) -> bool:
        """Whether this fake, as bound, holds ``person_id``'s records (§7:2)."""
        if self._sight is None:
            return True
        return _home_of(person_id) is not None and self._sight.holds_person(person_id)

    def _sees_own(self, score: Score, person_id: str) -> bool:
        """Whether this fake, as bound, sees a change, pin, mark or suggestion (§9:4).

        Under ``export_domain``'s domain bound it goes with its person, by the person's
        domain (ADR-0456 §2:1, ``Sight.sees_carried``).
        """
        return self._sight is None or self._sight.sees_carried(score, RecordHome.person(person_id))

    def _profile(self, held: _Held) -> Profile:
        """The person's profile as this fake, as bound, holds it (ADR-0454 §2:1).

        Without each part the sight does not see by its score, the score then the parts it
        sees and the hub's stamp (:meth:`~ai_assistant.core.types.Profile.without`); under
        ``export_domain``'s domain bound a part goes with its person, by the person's domain
        (ADR-0456 §2:1, as :meth:`_sees_own` has it).
        """
        profile = held.profile
        if self._sight is None:
            return profile
        return profile.without(
            one.field for one in profile.parts if not self._sees_own(one.score, held.person.id)
        )

    def _held(self, person_id: str) -> _Held | None:
        """The person's records, where this fake, as bound, holds them."""
        return self._people.get(person_id) if self._sees(person_id) else None

    def _holding(self) -> list[_Held]:
        """Every person this fake, as bound, holds, in the order created."""
        return [one for one in self._people.values() if self._sees(one.person.id)]

    def _mint(self, kind: str) -> str:
        """A new record's id, never one a held record carries, minted before any change.

        Raises:
            PersonModelStoreError: If the id minted is one a pin, mark or suggestion the
                store holds already carries, removed or decided ones included.
        """
        minted = self._new_id(kind)
        held = {
            *(pin.id for one in self._people.values() for pin in one.pins),
            *(mark.id for one in self._people.values() for mark in one.marks),
            *(suggestion.id for one in self._people.values() for suggestion in one.suggestions),
        }
        if minted in held:
            msg = f"the person-model store minted an id a record already carries: {kind}"
            raise PersonModelStoreError(msg)
        return minted

    # --- reads ------------------------------------------------------------------------

    async def read(self, person_id: str) -> PersonModel | None:
        """Read one person's model (ADR-0338 §10:2)."""
        _checked(person_id, name="person_id")
        self._fault()
        held = self._held(person_id)
        if held is None:
            return None
        # ADR-0442 §9:4: each change, pin, mark and suggestion also by its own stamps.
        return PersonModel(
            person=held.person,
            profile=self._profile(held),
            changes=tuple(one for one in held.changes if self._sees_own(one.score, one.person_id)),
            pins=tuple(one for one in held.pins if self._sees_own(one.score, one.person_id)),
            style_marks=tuple(
                one for one in held.marks if self._sees_own(one.score, one.person_id)
            ),
            suggestions=tuple(
                one
                for one in held.suggestions
                if one.state is SuggestionState.PENDING and self._sees_own(one.score, one.person_id)
            ),
        )

    async def export(self) -> PersonModelExport:
        """Every record held (ADR-0338 §10:5)."""
        self._fault()
        people = self._holding()
        sees = self._sees_own
        return PersonModelExport(
            persons=tuple(one.person for one in people),
            profiles=tuple((one.person.id, self._profile(one)) for one in people),
            changes=tuple(
                change
                for one in people
                for change in one.changes
                if sees(change.score, change.person_id)
            ),
            pins=tuple(pin for one in people for pin in one.pins if sees(pin.score, pin.person_id)),
            style_marks=tuple(
                mark for one in people for mark in one.marks if sees(mark.score, mark.person_id)
            ),
            suggestions=tuple(
                suggestion
                for one in people
                for suggestion in one.suggestions
                if sees(suggestion.score, suggestion.person_id)
            ),
        )

    async def clear(self) -> int:
        """Erase every record, the owner included (ADR-0338 §10:5)."""
        self._fault()
        # Bound, a person keeping a record this fake does not see by its stamps, a part of
        # their profile among them from PI-b2, is left whole, uncounted (ADR-0456 §7:1; as
        # ADR-0452 §3:2 leaves a conversation).
        sees = self._sees_own
        held = [
            one
            for one in self._holding()
            if all(sees(score, one.person.id) for score in _scores_of(one))
        ]
        erased = sum(
            2 + len(one.changes) + len(one.pins) + len(one.marks) + len(one.suggestions)
            for one in held
        )
        for one in held:
            del self._people[one.person.id]
        return erased

    # --- the profile (§3) -------------------------------------------------------------

    async def set_field(
        self,
        person_id: str,
        field: ProfileField,
        value: str | None,
        *,
        act: PersonModelAct,
        score: Score,
    ) -> PersonModelWrite:
        """Set or clear one field, logging the change in the same step (§3:2-§3:5)."""
        checked_stamps(score)
        _checked(person_id, name="person_id")
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        if act.how is PersonActHow.SUGGESTION:
            return _refused(PersonModelRefusal.INVALID_ACT)
        if (fault := profile_value_fault(field, value, chars=self._chars)) is not None:
            return _refused(PersonModelRefusal.INVALID_VALUE, reason=fault)
        return self._write_field(held, field, value, act, suggestion_id=None, score=score)

    def _write_field(  # noqa: PLR0913 — one write's every part, as the store's
        self,
        held: _Held,
        field: ProfileField,
        value: str | None,
        act: PersonModelAct,
        *,
        suggestion_id: str | None,
        score: Score,
        accepting: Score | None = None,
    ) -> PersonModelWrite:
        # ADR-0454 §5:1: the value this fake, as bound, holds; none where its sight does not
        # see the field's part, so a set replaces that part and a clear changes nothing.
        old = self._profile(held).value(field)
        profile = held.profile
        at = self._now()
        # Everything the write records is built before anything held changes (§10:2).
        written: tuple[Profile, ProfileChange] | None = None
        if old != value:
            change = ProfileChange(
                person_id=held.person.id,
                field=field,
                old=old,
                new=value,
                at=at,
                act=act,
                suggestion_id=suggestion_id,
                score=score,
            )
            # ADR-0419 §2:2 to §2:4: the part takes the change's score, and the profile
            # its parts' with the hub's stamp.
            written = (profile.with_value(field, value, score), change)
        if value is not None:
            self._accept_equal(
                held,
                lambda one: one.field is field and one.value == value,
                at=at,
                score=score if accepting is None else accepting,
            )
        if written is None:
            return PersonModelWrite(kind=_UNCHANGED)
        held.profile, change = written
        held.changes.append(change)
        return PersonModelWrite(kind=_WRITTEN)

    def _accept_equal(
        self,
        held: _Held,
        matches: Callable[[ProposedSuggestion], bool],
        *,
        at: datetime,
        score: Score,
    ) -> None:
        """Mark every pending suggestion ``matches`` holds accepted (ADR-0338 §8:9).

        Each narrows to the privacy of ``score``, the accepting write's, and takes in no
        stamp of it (ADR-0443 §4:1, :func:`_decided`). Only one this fake, as bound, holds
        by its stamps is taken up (ADR-0442 §9:4).
        """
        for index, one in enumerate(held.suggestions):
            if (
                one.state is SuggestionState.PENDING
                and matches(one.proposed)
                and self._sees_own(one.score, one.person_id)
            ):
                held.suggestions[index] = one.model_copy(
                    update={
                        "state": SuggestionState.ACCEPTED,
                        "decided_at": at,
                        "score": _decided(one.score, score),
                    }
                )

    # --- pins (§4) --------------------------------------------------------------------

    async def add_pin(
        self, person_id: str, memory_id: str, *, act: PersonModelAct, score: Score
    ) -> PersonModelWrite:
        """Pin a memory; a standing pin on it changes nothing (§4:1-§4:2)."""
        checked_stamps(score)
        _checked(person_id, name="person_id")
        _checked(memory_id, name="memory_id")
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        if act.how not in _PIN_ACTS:
            return _refused(PersonModelRefusal.INVALID_ACT)
        return self._pin(held, memory_id, act, score)

    def _pin(
        self, held: _Held, memory_id: str, act: PersonModelAct, score: Score
    ) -> PersonModelWrite:
        at = self._now()
        standing = next(
            (
                pin
                for pin in held.pins
                if pin.memory_id == memory_id
                and pin.removed_at is None
                and self._sees_own(pin.score, pin.person_id)
            ),
            None,
        )

        def accepting(one: ProposedSuggestion) -> bool:
            return one.kind is SuggestionKind.PIN and one.memory_id == memory_id

        if standing is not None:
            self._accept_equal(held, accepting, at=at, score=score)
            return PersonModelWrite(kind=_UNCHANGED, record_id=standing.id)
        # The pin is minted and built before any suggestion is accepted (§10:2), so a
        # write that fails leaves every suggestion as it was.
        pin = Pin(
            id=self._mint("pin"),
            person_id=held.person.id,
            memory_id=memory_id,
            pinned_at=at,
            act=act,
            score=score,
        )
        self._accept_equal(held, accepting, at=at, score=score)
        held.pins.append(pin)
        return PersonModelWrite(kind=_WRITTEN, record_id=pin.id)

    async def remove_pin(
        self, person_id: str, pin_id: str, *, score: Score | None = None
    ) -> PersonModelWrite:
        """Mark a pin removed, erasing nothing (§4:7), taking ``score`` in (§4:5)."""
        held_score = _rule_score(score)
        _checked(person_id, name="person_id")
        _checked(pin_id, name="pin_id")
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        for index, pin in enumerate(held.pins):
            if pin.id == pin_id and self._sees_own(pin.score, pin.person_id):
                if pin.removed_at is not None:
                    return PersonModelWrite(kind=_UNCHANGED, record_id=pin.id)
                held.pins[index] = pin.model_copy(
                    update={"removed_at": self._now(), "score": _together(pin.score, held_score)}
                )
                return PersonModelWrite(kind=_WRITTEN, record_id=pin.id)
        return _refused(PersonModelRefusal.UNKNOWN_RECORD)

    # --- style marks (§5:3) -----------------------------------------------------------

    async def add_style_mark(
        self, person_id: str, memory_id: str, *, score: Score
    ) -> PersonModelWrite:
        """Mark a memory, unless it is marked or its mark was removed (§5:3, §9:4)."""
        checked_stamps(score)
        _checked(person_id, name="person_id")
        _checked(memory_id, name="memory_id")
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        existing = next(
            (
                mark
                for mark in held.marks
                if mark.memory_id == memory_id and self._sees_own(mark.score, mark.person_id)
            ),
            None,
        )
        if existing is not None:
            return PersonModelWrite(kind=_UNCHANGED, record_id=existing.id)
        mark = StyleMark(
            id=self._mint("mark"),
            person_id=held.person.id,
            memory_id=memory_id,
            marked_at=self._now(),
            score=score,
        )
        held.marks.append(mark)
        return PersonModelWrite(kind=_WRITTEN, record_id=mark.id)

    async def remove_style_mark(
        self, person_id: str, mark_id: str, *, score: Score | None = None
    ) -> PersonModelWrite:
        """Remove a mark, keeping it as removed (§5:3), taking ``score`` in (§4:5)."""
        held_score = _rule_score(score)
        _checked(person_id, name="person_id")
        _checked(mark_id, name="mark_id")
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        for index, mark in enumerate(held.marks):
            if mark.id == mark_id and self._sees_own(mark.score, mark.person_id):
                if mark.removed_at is not None:
                    return PersonModelWrite(kind=_UNCHANGED, record_id=mark.id)
                held.marks[index] = mark.model_copy(
                    update={"removed_at": self._now(), "score": _together(mark.score, held_score)}
                )
                return PersonModelWrite(kind=_WRITTEN, record_id=mark.id)
        return _refused(PersonModelRefusal.UNKNOWN_RECORD)

    # --- suggestions (§9:2, §9:5) -----------------------------------------------------

    async def record_suggestion(
        self,
        person_id: str,
        suggestion: ProposedSuggestion,
        *,
        score: Score,
    ) -> PersonModelWrite:
        """Record a pending suggestion, unless held, pending or dismissed (§9:2, §9:5)."""
        checked_stamps(score)
        _checked(person_id, name="person_id")
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        if suggestion.kind is SuggestionKind.FIELD:
            assert suggestion.field is not None  # noqa: S101 — the type requires it
            fault = profile_value_fault(suggestion.field, suggestion.value, chars=self._chars)
            if fault is not None:
                return _refused(PersonModelRefusal.INVALID_VALUE, reason=fault)
            # ADR-0454 §5:2: only a part this fake, as bound, sees.
            if self._profile(held).value(suggestion.field) == suggestion.value:
                return PersonModelWrite(kind=_UNCHANGED)
        elif any(
            pin.memory_id == suggestion.memory_id
            and pin.removed_at is None
            and self._sees_own(pin.score, pin.person_id)
            for pin in held.pins
        ):
            return PersonModelWrite(kind=_UNCHANGED)
        equal = next(
            (
                one
                for one in held.suggestions
                if one.state is not SuggestionState.ACCEPTED
                and one.proposed.equals(suggestion)
                and self._sees_own(one.score, one.person_id)
            ),
            None,
        )
        if equal is not None:
            return PersonModelWrite(kind=_UNCHANGED, record_id=equal.id)
        recorded = PersonSuggestion(
            id=self._mint("suggestion"),
            person_id=held.person.id,
            proposed=suggestion,
            recorded_at=self._now(),
            score=score,
        )
        held.suggestions.append(recorded)
        return PersonModelWrite(kind=_WRITTEN, record_id=recorded.id)

    def _pending(self, held: _Held, suggestion_id: str) -> PersonSuggestion | PersonModelWrite:
        found = next(
            (
                one
                for one in held.suggestions
                if one.id == suggestion_id and self._sees_own(one.score, one.person_id)
            ),
            None,
        )
        if found is None:
            return _refused(PersonModelRefusal.UNKNOWN_RECORD)
        if found.state is not SuggestionState.PENDING:
            return _refused(PersonModelRefusal.ALREADY_DECIDED, record_id=found.id)
        return found

    async def accept_suggestion(
        self, person_id: str, suggestion_id: str, *, by: str, score: Score
    ) -> PersonModelWrite:
        """Take a suggestion's field to its value, or pin its memory, in one step."""
        checked_stamps(score)
        _checked(person_id, name="person_id")
        _checked(suggestion_id, name="suggestion_id")
        _checked(by, name="by")
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        found = self._pending(held, suggestion_id)
        if isinstance(found, PersonModelWrite):
            return found
        proposed = found.proposed
        # The change a field's acceptance makes names the suggestion, so it takes the
        # suggestion's score as recorded (ADR-0417 §4:14, ADR-0395 §3:6), narrowed exactly
        # to the acceptance's privacy (`narrowed_to_the_meet`, ADR-0436 §2): it narrows with the
        # suggestion, which narrows the same way in the same step (ADR-0390 §5:5, ADR-0443
        # §4:1, §4:2), and no voice is added. A pin suggestion's pin takes ``score``, as
        # `add_pin`'s does (ADR-0443 §4:3).
        named = narrowed_to_the_meet(found.score, privacy_of(score))
        if proposed.kind is SuggestionKind.FIELD:
            assert proposed.field is not None  # noqa: S101 — the type requires it
            # §3:2: validated again, as every field write is, against the bound held now.
            # This fake's bound is fixed for its lifetime and a suggestion is validated
            # when recorded, so it cannot fail here; the check keeps it the contract's.
            fault = profile_value_fault(proposed.field, proposed.value, chars=self._chars)
            if fault is not None:
                return _refused(PersonModelRefusal.INVALID_VALUE, reason=fault, record_id=found.id)
            act = PersonModelAct(how=PersonActHow.SUGGESTION, by=by, episode_id=proposed.episode_id)
            self._write_field(
                held,
                proposed.field,
                proposed.value,
                act,
                suggestion_id=found.id,
                score=named,
                accepting=score,
            )
        else:
            assert proposed.memory_id is not None  # noqa: S101 — the type requires it
            panel = PersonModelAct(how=PersonActHow.PANEL, by=by)
            self._pin(held, proposed.memory_id, panel, score)
        return PersonModelWrite(kind=_WRITTEN, record_id=found.id)

    async def dismiss_suggestion(
        self, person_id: str, suggestion_id: str, *, score: Score | None = None
    ) -> PersonModelWrite:
        """Dismiss a pending suggestion (§9:2), narrowed to ``score``'s privacy (ADR-0443 §4:1)."""
        held_score = _rule_score(score)
        _checked(person_id, name="person_id")
        _checked(suggestion_id, name="suggestion_id")
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        found = self._pending(held, suggestion_id)
        if isinstance(found, PersonModelWrite):
            return found
        index = held.suggestions.index(found)
        held.suggestions[index] = found.model_copy(
            update={
                "state": SuggestionState.DISMISSED,
                "decided_at": self._now(),
                "score": _decided(found.score, held_score),
            }
        )
        return PersonModelWrite(kind=_WRITTEN, record_id=found.id)
