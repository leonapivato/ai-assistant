"""A canonical :class:`~ai_assistant.core.protocols.PersonModelStore` fake (ADR-0338 §10).

The shared test double for the person model, so orchestration's person block, and the
lanes after it, can exercise a profile, its change log, pins through successors, style
marks, suggestions and a store that fails, without a file. It keeps everything in
memory and follows the contract's every rule, so a consumer's test sees what the store
would do.

**It holds the owner from the start** (§2:1): built, it holds the one person
:data:`~ai_assistant.core.types.OWNER_PERSON_ID`, created at its clock's first reading,
with an empty profile scored for their home's people at that reading, as the store is
when first created. The hub's seed (§3:7) is a write a test makes, as the composition root
makes it.

**Every record carries its score** (ADR-0393 §4:2), as the contract says: a minting
member records the score it is handed, a changing one the meet of the score held and the
one handed (§4:5), a field's write meets its change's into the profile's, and the change
an accepted field suggestion makes takes the suggestion's as the acceptance leaves it. A score
:func:`~ai_assistant.core.types.checked_score` refuses is a ``ValueError`` before anything
is read.

**The profile, each change and each suggestion carry their say and level** (ADR-0395
§4:1), as the contract says: :meth:`FakePersonModelStore.set_field` and
:meth:`FakePersonModelStore.record_suggestion` record the say and level they are handed, the
change an accepted field suggestion makes carries the suggestion's (§3:6), and each change's
set the profile's as its fields stand (ADR-0400 §2, §3:1): each field holding a value at its
latest change's, taken together by ADR-0407 §5:2's one fold
(:func:`~ai_assistant.core.types.said_taken_together`): their people together, and the
lowest of the levels of those naming a person. A new profile adds no one and
lowers nothing. A say or
a level :func:`~ai_assistant.core.types.checked_said` refuses, judged as handed, is a
``ValueError`` before anything is read.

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

**It can be bound to a sight** (ADR-0383 §7:1), as the store is: a record's home is its
person's domain (§3, §5:2), and :meth:`FakePersonModelStore.bound` returns a copy sharing
every piece of this fake's state, with the sight set. Built to withhold, the copy answers
as this fake would holding only the people whose domain the sight sees, and refuses a
write naming another ``unknown_person``; built to count, the default, it answers as
unbound and logs ``sight_counted`` for each read (§11:1).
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
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    LevelField,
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
    Placement,
    Profile,
    ProfileChange,
    ProfileField,
    RecordHome,
    SayField,
    SightMode,
    StyleMark,
    SuggestionKind,
    SuggestionState,
    checked_said,
    checked_score,
    encodable_text,
    home_score,
    said_taken_together,
)
from ai_assistant.testing._home_count import count_homes

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from ai_assistant.core.types import ProposedSuggestion, Sight

__all__ = ["DEFAULT_PROFILE_FIELD_CHARS", "FakePersonModelStore", "profile_value_fault"]

#: The fake's bound on a text field's length, where a test names none. The deployment's
#: is a composition-root constant (ADR-0338 §3:2); this is only the fake's default.
DEFAULT_PROFILE_FIELD_CHARS: Final = 200

#: The store's code in ADR-0383 §11:1's event, as the person-model store writes it.
_STORE_CODE: Final = "person_model"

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


def _rule_score(placement: object) -> Placement | None:
    """A changing write's score: ``None``, or one :func:`checked_score` admits."""
    return None if placement is None else checked_score(placement)


def _met(held: Placement, score: Placement | None) -> Placement:
    """A changed record's score: the meet of the one it had and ``score`` (ADR-0393 §4:5)."""
    return held if score is None else Placement.narrowest_of((held, score))


def _fields_said(
    profile: Profile, changes: Sequence[ProfileChange], *, held: Profile
) -> tuple[SayField, LevelField]:
    """The profile's say and level from its fields as they stand (ADR-0400 §2).

    Each field holding a value counts at its latest change's say and level; one holding
    none adds no one and lowers nothing. A field a test planted on the fake's own record,
    with no change logged, counts at the say and level the profile held before the write.
    They are taken together by ADR-0407 §5:2's one fold, as the store's are.
    """
    texts: list[tuple[SayField, LevelField]] = []
    for one_field in ProfileField:
        if profile.value(one_field) is None:
            continue
        latest = next((one for one in reversed(changes) if one.field is one_field), None)
        texts.append((held.say, held.level) if latest is None else (latest.say, latest.level))
    return said_taken_together(texts)


def _checked(value: object, *, name: str) -> str:
    """A non-blank ``str`` argument, or a ``ValueError`` before anything is read."""
    if not isinstance(value, str) or not value.strip():
        msg = f"{name} must be a non-blank str"
        raise ValueError(msg)
    return value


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
        sight_mode: SightMode = SightMode.COUNT,
    ) -> None:
        """Build the store as first created: the owner, with an empty profile.

        Args:
            field_chars: The bound on a text field's length (§3:2).
            now: The clock every instant the store records is read from.
            new_id: Mints a record's id from its kind (``pin``, ``mark`` or
                ``suggestion``); sequential per kind where ``None``. An id it mints
                that a held record carries is refused as a store fault.
            sight_mode: Whether a copy bound to a sight withholds or only counts
                (ADR-0383 §7:10).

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
        # Brought in outside any work: their home's people (ADR-0393 §4:3).
        # It holds no text, so it adds no one and lowers nothing (ADR-0395 §3).
        first = Profile(
            placement=home_score(RecordHome.owners(), at=owner.created_at),
            say=ADDS_NO_ONE,
            level=LOWERS_NOTHING,
        )
        self._people: dict[str, _Held] = {owner.id: _Held(person=owner, profile=first)}
        #: Whether the next member fails, held in a list so a bound copy shares it.
        self._fail = [False]
        self._sight_mode = sight_mode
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

        The mode it answers in is :meth:`~ai_assistant.core.types.Sight.answered_in`'s:
        withholding for the owner's sight whatever mode this store was built in, with no
        count event (ADR-0385 §3:5), and the mode it was built in for every other.

        Raises:
            ValueError: If this fake is already bound to a sight of another reader or
                activation.
        """
        view = copy.copy(self)
        view._sight = sight if self._sight is None else self._sight.meet(sight)
        view._sight_mode = view._sight.answered_in(self._sight_mode)
        return view

    def _sees(self, person_id: str) -> bool:
        """Whether this fake, as bound, holds ``person_id``'s records (§7:2)."""
        if self._sight is None or self._sight_mode is SightMode.COUNT:
            return True
        return self._sight.sees(_home_of(person_id))

    def _held(self, person_id: str) -> _Held | None:
        """The person's records, where this fake, as bound, holds them."""
        return self._people.get(person_id) if self._sees(person_id) else None

    def _holding(self) -> list[_Held]:
        """Every person this fake, as bound, holds, in the order created."""
        return [one for one in self._people.values() if self._sees(one.person.id)]

    def _counted(self, member: str, given: Iterable[str]) -> None:
        """Write §11:1's count of one read, given each record's person, where counting."""
        if self._sight is None or self._sight_mode is not SightMode.COUNT:
            return
        count_homes(
            self._sight, store=_STORE_CODE, member=member, homes=(_home_of(one) for one in given)
        )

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
            self._counted("read", ())
            return None
        self._counted(
            "read",
            [held.person.id]
            * (
                1
                + len(held.changes)
                + len(held.pins)
                + len(held.marks)
                + sum(one.state is SuggestionState.PENDING for one in held.suggestions)
            ),
        )
        return PersonModel(
            person=held.person,
            profile=held.profile,
            changes=tuple(held.changes),
            pins=tuple(held.pins),
            style_marks=tuple(held.marks),
            suggestions=tuple(
                one for one in held.suggestions if one.state is SuggestionState.PENDING
            ),
        )

    async def export(self) -> PersonModelExport:
        """Every record held (ADR-0338 §10:5)."""
        self._fault()
        people = self._holding()
        self._counted(
            "export",
            [
                one.person.id
                for one in people
                for _ in range(
                    1 + len(one.changes) + len(one.pins) + len(one.marks) + len(one.suggestions)
                )
            ],
        )
        return PersonModelExport(
            persons=tuple(one.person for one in people),
            profiles=tuple((one.person.id, one.profile) for one in people),
            changes=tuple(change for one in people for change in one.changes),
            pins=tuple(pin for one in people for pin in one.pins),
            style_marks=tuple(mark for one in people for mark in one.marks),
            suggestions=tuple(suggestion for one in people for suggestion in one.suggestions),
        )

    async def clear(self) -> int:
        """Erase every record, the owner included (ADR-0338 §10:5)."""
        self._fault()
        held = self._holding()
        erased = sum(
            2 + len(one.changes) + len(one.pins) + len(one.marks) + len(one.suggestions)
            for one in held
        )
        for one in held:
            del self._people[one.person.id]
        return erased

    # --- the profile (§3) -------------------------------------------------------------

    async def set_field(  # noqa: PLR0913 — ADR-0395 §4:1 adds the say and the level
        self,
        person_id: str,
        field: ProfileField,
        value: str | None,
        *,
        act: PersonModelAct,
        placement: Placement,
        say: SayField,
        level: LevelField,
    ) -> PersonModelWrite:
        """Set or clear one field, logging the change in the same step (§3:2-§3:5)."""
        said = checked_said(say, level)
        _checked(person_id, name="person_id")
        score = checked_score(placement)
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        if act.how is PersonActHow.SUGGESTION:
            return _refused(PersonModelRefusal.INVALID_ACT)
        if (fault := profile_value_fault(field, value, chars=self._chars)) is not None:
            return _refused(PersonModelRefusal.INVALID_VALUE, reason=fault)
        return self._write_field(
            held, field, value, act, suggestion_id=None, score=score, said=said
        )

    def _write_field(  # noqa: PLR0913 — one write's every part, as the store's
        self,
        held: _Held,
        field: ProfileField,
        value: str | None,
        act: PersonModelAct,
        *,
        suggestion_id: str | None,
        score: Placement,
        said: tuple[SayField, LevelField],
    ) -> PersonModelWrite:
        old = held.profile.value(field)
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
                placement=score,
                say=said[0],
                level=said[1],
            )
            changed = profile.with_value(field, value)
            say, level = _fields_said(changed, (*held.changes, change), held=profile)
            written = (
                changed.model_copy(
                    update={
                        "placement": _met(profile.placement, score),
                        # ADR-0400 §2, §3:1: its fields' as they stand.
                        "say": say,
                        "level": level,
                    }
                ),
                change,
            )
        if value is not None:
            self._accept_equal(
                held, lambda one: one.field is field and one.value == value, at=at, score=score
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
        score: Placement,
    ) -> None:
        """Mark every pending suggestion ``matches`` holds accepted (ADR-0338 §8:9).

        Each takes the meet of its score and ``score``, the accepting write's (§4:5).
        """
        for index, one in enumerate(held.suggestions):
            if one.state is SuggestionState.PENDING and matches(one.proposed):
                held.suggestions[index] = one.model_copy(
                    update={
                        "state": SuggestionState.ACCEPTED,
                        "decided_at": at,
                        "placement": _met(one.placement, score),
                    }
                )

    # --- pins (§4) --------------------------------------------------------------------

    async def add_pin(
        self, person_id: str, memory_id: str, *, act: PersonModelAct, placement: Placement
    ) -> PersonModelWrite:
        """Pin a memory; a standing pin on it changes nothing (§4:1-§4:2)."""
        _checked(person_id, name="person_id")
        _checked(memory_id, name="memory_id")
        score = checked_score(placement)
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        if act.how not in _PIN_ACTS:
            return _refused(PersonModelRefusal.INVALID_ACT)
        return self._pin(held, memory_id, act, score)

    def _pin(
        self, held: _Held, memory_id: str, act: PersonModelAct, score: Placement
    ) -> PersonModelWrite:
        at = self._now()
        standing = next(
            (pin for pin in held.pins if pin.memory_id == memory_id and pin.removed_at is None),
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
            placement=score,
        )
        self._accept_equal(held, accepting, at=at, score=score)
        held.pins.append(pin)
        return PersonModelWrite(kind=_WRITTEN, record_id=pin.id)

    async def remove_pin(
        self, person_id: str, pin_id: str, *, placement: Placement | None = None
    ) -> PersonModelWrite:
        """Mark a pin removed, erasing nothing (§4:7), meeting ``placement`` in (§4:5)."""
        _checked(person_id, name="person_id")
        _checked(pin_id, name="pin_id")
        score = _rule_score(placement)
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        for index, pin in enumerate(held.pins):
            if pin.id == pin_id:
                if pin.removed_at is not None:
                    return PersonModelWrite(kind=_UNCHANGED, record_id=pin.id)
                held.pins[index] = pin.model_copy(
                    update={"removed_at": self._now(), "placement": _met(pin.placement, score)}
                )
                return PersonModelWrite(kind=_WRITTEN, record_id=pin.id)
        return _refused(PersonModelRefusal.UNKNOWN_RECORD)

    # --- style marks (§5:3) -----------------------------------------------------------

    async def add_style_mark(
        self, person_id: str, memory_id: str, *, placement: Placement
    ) -> PersonModelWrite:
        """Mark a memory, unless it is marked or its mark was removed (§5:3, §9:4)."""
        _checked(person_id, name="person_id")
        _checked(memory_id, name="memory_id")
        score = checked_score(placement)
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        existing = next((mark for mark in held.marks if mark.memory_id == memory_id), None)
        if existing is not None:
            return PersonModelWrite(kind=_UNCHANGED, record_id=existing.id)
        mark = StyleMark(
            id=self._mint("mark"),
            person_id=held.person.id,
            memory_id=memory_id,
            marked_at=self._now(),
            placement=score,
        )
        held.marks.append(mark)
        return PersonModelWrite(kind=_WRITTEN, record_id=mark.id)

    async def remove_style_mark(
        self, person_id: str, mark_id: str, *, placement: Placement | None = None
    ) -> PersonModelWrite:
        """Remove a mark, keeping it as removed (§5:3), meeting ``placement`` in (§4:5)."""
        _checked(person_id, name="person_id")
        _checked(mark_id, name="mark_id")
        score = _rule_score(placement)
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        for index, mark in enumerate(held.marks):
            if mark.id == mark_id:
                if mark.removed_at is not None:
                    return PersonModelWrite(kind=_UNCHANGED, record_id=mark.id)
                held.marks[index] = mark.model_copy(
                    update={"removed_at": self._now(), "placement": _met(mark.placement, score)}
                )
                return PersonModelWrite(kind=_WRITTEN, record_id=mark.id)
        return _refused(PersonModelRefusal.UNKNOWN_RECORD)

    # --- suggestions (§9:2, §9:5) -----------------------------------------------------

    async def record_suggestion(
        self,
        person_id: str,
        suggestion: ProposedSuggestion,
        *,
        placement: Placement,
        say: SayField,
        level: LevelField,
    ) -> PersonModelWrite:
        """Record a pending suggestion, unless held, pending or dismissed (§9:2, §9:5)."""
        said = checked_said(say, level)
        _checked(person_id, name="person_id")
        score = checked_score(placement)
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        if suggestion.kind is SuggestionKind.FIELD:
            assert suggestion.field is not None  # noqa: S101 — the type requires it
            fault = profile_value_fault(suggestion.field, suggestion.value, chars=self._chars)
            if fault is not None:
                return _refused(PersonModelRefusal.INVALID_VALUE, reason=fault)
            if held.profile.value(suggestion.field) == suggestion.value:
                return PersonModelWrite(kind=_UNCHANGED)
        elif any(
            pin.memory_id == suggestion.memory_id and pin.removed_at is None for pin in held.pins
        ):
            return PersonModelWrite(kind=_UNCHANGED)
        equal = next(
            (
                one
                for one in held.suggestions
                if one.state is not SuggestionState.ACCEPTED and one.proposed.equals(suggestion)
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
            placement=score,
            say=said[0],
            level=said[1],
        )
        held.suggestions.append(recorded)
        return PersonModelWrite(kind=_WRITTEN, record_id=recorded.id)

    def _pending(self, held: _Held, suggestion_id: str) -> PersonSuggestion | PersonModelWrite:
        found = next((one for one in held.suggestions if one.id == suggestion_id), None)
        if found is None:
            return _refused(PersonModelRefusal.UNKNOWN_RECORD)
        if found.state is not SuggestionState.PENDING:
            return _refused(PersonModelRefusal.ALREADY_DECIDED, record_id=found.id)
        return found

    async def accept_suggestion(
        self, person_id: str, suggestion_id: str, *, by: str, placement: Placement
    ) -> PersonModelWrite:
        """Take a suggestion's field to its value, or pin its memory, in one step."""
        _checked(person_id, name="person_id")
        _checked(suggestion_id, name="suggestion_id")
        _checked(by, name="by")
        score = checked_score(placement)
        self._fault()
        held = self._held(person_id)
        if held is None:
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        found = self._pending(held, suggestion_id)
        if isinstance(found, PersonModelWrite):
            return found
        proposed = found.proposed
        # The change a field's acceptance makes names the suggestion, so it takes the
        # suggestion's score as the acceptance leaves it (ADR-0390 §5:5, §3:2).
        named = Placement.narrowest_of((found.placement, score))
        if proposed.kind is SuggestionKind.FIELD:
            assert proposed.field is not None  # noqa: S101 — the type requires it
            # §3:2: validated again, as every field write is, against the bound held now.
            # This fake's bound is fixed for its lifetime and a suggestion is validated
            # when recorded, so it cannot fail here; the check keeps it the contract's.
            fault = profile_value_fault(proposed.field, proposed.value, chars=self._chars)
            if fault is not None:
                return _refused(PersonModelRefusal.INVALID_VALUE, reason=fault, record_id=found.id)
            act = PersonModelAct(how=PersonActHow.SUGGESTION, by=by, episode_id=proposed.episode_id)
            # ADR-0395 §3:6: the change carries the suggestion's say and level.
            self._write_field(
                held,
                proposed.field,
                proposed.value,
                act,
                suggestion_id=found.id,
                score=named,
                said=(found.say, found.level),
            )
        else:
            assert proposed.memory_id is not None  # noqa: S101 — the type requires it
            panel = PersonModelAct(how=PersonActHow.PANEL, by=by)
            self._pin(held, proposed.memory_id, panel, score)
        return PersonModelWrite(kind=_WRITTEN, record_id=found.id)

    async def dismiss_suggestion(
        self, person_id: str, suggestion_id: str, *, placement: Placement | None = None
    ) -> PersonModelWrite:
        """Dismiss a pending suggestion (§9:2), meeting ``placement`` in (§4:5)."""
        _checked(person_id, name="person_id")
        _checked(suggestion_id, name="suggestion_id")
        score = _rule_score(placement)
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
                "placement": _met(found.placement, score),
            }
        )
        return PersonModelWrite(kind=_WRITTEN, record_id=found.id)
