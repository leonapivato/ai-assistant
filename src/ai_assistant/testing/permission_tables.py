"""A canonical :class:`~ai_assistant.core.protocols.PermissionTableStore` fake (ADR-0418 §3).

The shared test double for every kind's table of rows, so the lanes that write starting
tables, run the row commands and read a kind's rows in the check (ADR-0418 §3:16, §9, §6)
can exercise held kinds, standing and removed rows and a store that fails, without a file.
It keeps everything in memory and follows the contract's every rule, so a consumer's test
sees what the store would do.

**It starts empty**, as the store does: no kind is held. **It mints each row's identifier
once**: an identifier ``new_id`` mints that a row already carries, a removed one's
included, is a store fault, raised before anything changes.

**What only a test can ask of it.** :meth:`FakePermissionTableStore.fail_next` makes the
next member called raise :class:`~ai_assistant.core.errors.PermissionTableStoreError`
before it reads or writes anything, as a store fault would.

Every member runs to its end without awaiting, so on one event loop each is one
indivisible step, which is the exclusion the contract asks of it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import count
from typing import TYPE_CHECKING, final

from pydantic import ValidationError

from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.errors import PermissionTableStoreError
from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    HUB_ENTITY_ID,
    UNKNOWN,
    AnyKnownSpeaker,
    CallKind,
    IdentityKind,
    KindAudience,
    KindTable,
    Row,
    RowChange,
    RowChangeKind,
    RowRefusal,
    StartingTable,
    Sureness,
    Unknown,
    Viewers,
    describe_untrusted,
    encodable_text,
    identity_kind,
)

if TYPE_CHECKING:
    from collections.abc import Callable

__all__ = ["FakePermissionTableStore"]

#: A threshold a row may hold (ADR-0418 §2:6).
_THRESHOLDS = frozenset({Sureness.WEAK, Sureness.NORMAL, Sureness.CONFIRMED})


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _text(value: object, *, name: str) -> str:
    """A non-blank ``str`` with a UTF-8 encoding, or a ``ValueError`` before anything is read."""
    if not isinstance(value, str) or not value.strip():
        msg = f"{name} must be a non-blank str, got {describe_untrusted(value)}"
        raise ValueError(msg)
    try:
        return encodable_text(value)
    except ValueError as exc:
        msg = f"{name} must be text with a UTF-8 encoding"
        raise ValueError(msg) from exc


def _identifier(value: object, *, name: str) -> tuple[str, IdentityKind]:
    """An identifier of ADR-0417 §3:1's scheme and its kind, or a ``ValueError``."""
    held = _text(value, name=name)
    try:
        return held, identity_kind(held)
    except (TypeError, ValueError) as exc:
        msg = f"{name} must be a person's, an entity's or a group's identifier"
        raise ValueError(msg) from exc


def _by(value: object) -> str:
    """Whoever makes a change: a person's or an entity's identifier, or a ``ValueError``."""
    held, kind = _identifier(value, name="by")
    if kind is IdentityKind.GROUP:
        msg = "by must be a person's or an entity's identifier, not a group's"
        raise ValueError(msg)
    return held


def _speaker(value: object) -> str | Unknown:
    """A speaker as a writing member takes it: an identifier of the scheme, or Unknown."""
    if value is UNKNOWN:
        return UNKNOWN
    return _identifier(value, name="speaker")[0]


def _kind(value: object) -> CallKind:
    """``value`` as a ``CallKind`` whose every field passes validation, or a ``ValueError``.

    An instance is not proof of its own validity: ``model_copy(update=…)`` and
    ``model_construct`` skip validation, so the instance's contents are validated again.
    """
    if not isinstance(value, CallKind):
        msg = f"kind must be a CallKind, got {describe_untrusted(value)}"
        raise ValueError(msg)
    try:
        return CallKind.model_validate(value.model_dump())
    except ValidationError as exc:
        msg = "kind is not a valid CallKind"
        raise ValueError(msg) from exc


def _threshold(value: object, *, name: str) -> Sureness:
    """``weak``, ``normal`` or ``confirmed``, or a ``ValueError`` (ADR-0418 §2:6)."""
    if isinstance(value, Sureness) and value in _THRESHOLDS:
        return value
    msg = f"{name} must be weak, normal or confirmed, got {describe_untrusted(value)}"
    raise ValueError(msg)


def _viewers(value: object) -> Viewers:
    """``value`` as a ``Viewers`` whose every field passes validation, or a ``ValueError``."""
    if not isinstance(value, Viewers):
        msg = f"audience must be a Viewers, got {describe_untrusted(value)}"
        raise ValueError(msg)
    try:
        return Viewers.model_validate(value.model_dump())
    except ValidationError as exc:
        msg = "audience is not a valid Viewers"
        raise ValueError(msg) from exc


def _starting(value: object) -> tuple[StartingTable, ...]:
    """The starting tables, each validated again and each kind once, or a ``ValueError``."""
    if not isinstance(value, Sequence) or isinstance(value, str | bytes):
        msg = f"tables must be a sequence of StartingTable, got {describe_untrusted(value)}"
        raise ValueError(msg)
    held: dict[CallKind, StartingTable] = {}
    for one in tuple(value):
        if not isinstance(one, StartingTable):
            msg = f"each starting table must be a StartingTable, got {describe_untrusted(one)}"
            raise ValueError(msg)
        try:
            table = StartingTable.model_validate(one.model_dump())
        except ValidationError as exc:
            msg = "a starting table is not a valid StartingTable"
            raise ValueError(msg) from exc
        if held.setdefault(table.kind, table) != table:
            msg = "two starting tables name one kind with different starting rows or audiences"
            raise ValueError(msg)
    return tuple(held.values())


def _not_a_rows_speaker(speaker: str) -> bool:
    """Whether no row names ``speaker`` as its own: a group or the hub (ADR-0418 §2:4)."""
    return speaker == HUB_ENTITY_ID or identity_kind(speaker) is IdentityKind.GROUP


@dataclass(frozen=True)
class _Plan:
    """What one write decided against a table: an outcome, or rows to remove and make."""

    refusal: RowRefusal | None = None
    remove: tuple[Row, ...] = ()
    make: tuple[tuple[str | AnyKnownSpeaker | Unknown, Sureness | None], ...] = ()


def _naming(table: KindTable, subject: str | AnyKnownSpeaker | Unknown) -> Row | None:
    return next((one for one in table.rows if one.subject == subject), None)


def _plan_add(table: KindTable, speaker: str) -> _Plan:
    if _naming(table, speaker) is not None:
        return _Plan()
    default = _naming(table, ANY_KNOWN_SPEAKER)
    threshold = Sureness.WEAK if default is None else default.threshold
    return _Plan(make=((speaker, threshold),))


def _plan_set(table: KindTable, speaker: str, threshold: Sureness) -> _Plan:
    standing = _naming(table, speaker)
    if standing is None:
        return _Plan(refusal=RowRefusal.NO_SUCH_ROW)
    if standing.threshold is threshold:
        return _Plan()
    return _Plan(remove=(standing,), make=((speaker, threshold),))


def _plan_remove(table: KindTable, speaker: str) -> _Plan:
    standing = _naming(table, speaker)
    if standing is None:
        return _Plan(refusal=RowRefusal.NO_SUCH_ROW)
    return _Plan(remove=(standing,))


def _plan_defaults(table: KindTable, default: Sureness | None, *, unknown_may: bool) -> _Plan:
    if unknown_may and default is not None and default > Sureness.WEAK:
        return _Plan(refusal=RowRefusal.STRICTER_THAN_UNKNOWNS)
    remove: list[Row] = []
    make: list[tuple[str | AnyKnownSpeaker | Unknown, Sureness | None]] = []
    standing_default = _naming(table, ANY_KNOWN_SPEAKER)
    if (None if standing_default is None else standing_default.threshold) != default:
        if standing_default is not None:
            remove.append(standing_default)
        if default is not None:
            make.append((ANY_KNOWN_SPEAKER, default))
    unknowns = _naming(table, UNKNOWN)
    if (unknowns is not None) != unknown_may:
        if unknowns is not None:
            remove.append(unknowns)
        else:
            make.append((UNKNOWN, None))
    return _Plan(remove=tuple(remove), make=tuple(make))


@final
class FakePermissionTableStore:
    """An in-memory table store, holding no kind when built (ADR-0418 §3)."""

    def __init__(
        self,
        *,
        now: Callable[[], datetime] = _utcnow,
        new_id: Callable[[], str] | None = None,
    ) -> None:
        """Build the store, holding no kind.

        Args:
            now: The clock every instant the store records is read from.
            new_id: Mints a row's identifier; ``row:1``, ``row:2`` and so on where
                ``None``. An identifier it mints that a row carries is refused as a store
                fault.
        """
        # ADR-0026 §2: every reading aware and converted to UTC, checked where it is read.
        self._clock = checked_clock(now, owner="FakePermissionTableStore")
        numbers = count(1)
        self._new_id = new_id or (lambda: f"row:{next(numbers)}")
        #: Every held kind's rows, ever made, in the order made.
        self._held: dict[CallKind, list[Row]] = {}
        #: Every held kind's stated audience, every value it has held, in the order made.
        self._audiences: dict[CallKind, list[KindAudience]] = {}
        self._fail = False

    def fail_next(self) -> None:
        """Make the next member called raise ``PermissionTableStoreError``, touching nothing."""
        self._fail = True

    def _fault(self) -> None:
        if self._fail:
            self._fail = False
            msg = "the fake table store was told to fail"
            raise PermissionTableStoreError(msg)

    def _now(self) -> datetime:
        """One reading of the clock, taken before the write it dates changes anything.

        Raises:
            PermissionTableStoreError: If the reading is not an aware instant (ADR-0026 §4).
        """
        try:
            return self._clock()
        except ClockReadingError as exc:
            msg = f"the table store cannot record its clock's reading: {exc}"
            raise PermissionTableStoreError(msg) from exc

    def _mint(self, taken: set[str]) -> str:
        """A new row's identifier, never one a row carries, removed ones included.

        Raises:
            PermissionTableStoreError: If the identifier minted is not one, or one a row
                already carries.
        """
        try:
            minted = _text(self._new_id(), name="a minted identifier")
        except ValueError as exc:
            msg = "the table store minted an identifier that is not one"
            raise PermissionTableStoreError(msg) from exc
        held = {one.id for rows in self._held.values() for one in rows}
        if minted in held or minted in taken:
            msg = "the table store minted an identifier a row already carries"
            raise PermissionTableStoreError(msg)
        taken.add(minted)
        return minted

    def _table(self, kind: CallKind) -> KindTable:
        return KindTable(
            kind=kind,
            rows=tuple(one for one in self._held[kind] if one.standing),
            audience=self._audiences[kind][-1].audience,
        )

    def _apply(self, kind: CallKind, plan: _Plan, *, by: str) -> RowChange:
        """Write what ``plan`` decided, in one step, and answer what it did."""
        if plan.refusal is not None:
            return RowChange(kind=RowChangeKind.REFUSED, refusal=plan.refusal)
        if not plan.remove and not plan.make:
            return RowChange(kind=RowChangeKind.UNCHANGED)
        at = self._now()
        taken: set[str] = set()
        made = tuple(
            Row(
                id=self._mint(taken),
                kind=kind,
                subject=subject,
                threshold=threshold,
                made_by=by,
                made_at=at,
            )
            for subject, threshold in plan.make
        )
        removed = tuple(
            one.model_copy(update={"removed_by": by, "removed_at": at}) for one in plan.remove
        )
        rows = self._held[kind]
        for one in removed:
            rows[next(i for i, held in enumerate(rows) if held.id == one.id)] = one
        rows.extend(made)
        return RowChange(kind=RowChangeKind.CHANGED, made=made, removed=removed)

    def _speakers_write(
        self, kind: CallKind, speaker: str | Unknown, plan: Callable[[KindTable, str], _Plan]
    ) -> _Plan:
        """The plan of a write naming a speaker, after the refusals every such write has."""
        if kind not in self._held:
            return _Plan(refusal=RowRefusal.KIND_NOT_HELD)
        if isinstance(speaker, Unknown) or _not_a_rows_speaker(speaker):
            return _Plan(refusal=RowRefusal.NOT_A_ROWS_SPEAKER)
        return plan(self._table(kind), speaker)

    # --- reads -------------------------------------------------------------------------

    async def tables(self) -> tuple[KindTable, ...]:
        """Every held kind's table, by kind.

        Raises:
            PermissionTableStoreError: If told to fail.
        """
        self._fault()
        kinds = sorted(self._held, key=lambda one: (one.capability, one.name))
        return tuple(self._table(one) for one in kinds)

    async def table(self, kind: CallKind) -> KindTable | None:
        """One kind's table, or ``None`` where it is not held.

        Raises:
            ValueError: If ``kind`` is malformed.
            PermissionTableStoreError: If told to fail.
        """
        held = _kind(kind)
        self._fault()
        return self._table(held) if held in self._held else None

    async def row(self, row_id: str) -> Row | None:
        """One row by its identifier, standing or removed.

        Raises:
            ValueError: If ``row_id`` is not a non-blank ``str``.
            PermissionTableStoreError: If told to fail.
        """
        held = _text(row_id, name="row_id")
        self._fault()
        return next((one for rows in self._held.values() for one in rows if one.id == held), None)

    async def history(self, kind: CallKind) -> tuple[Row, ...]:
        """Every row ever made for one kind, in the order made.

        Raises:
            ValueError: If ``kind`` is malformed.
            PermissionTableStoreError: If told to fail.
        """
        held = _kind(kind)
        self._fault()
        return tuple(self._held.get(held, ()))

    async def audience_history(self, kind: CallKind) -> tuple[KindAudience, ...]:
        """Every value one kind's stated audience has held, in the order made.

        Raises:
            ValueError: If ``kind`` is malformed.
            PermissionTableStoreError: If told to fail.
        """
        held = _kind(kind)
        self._fault()
        return tuple(self._audiences.get(held, ()))

    # --- writes ------------------------------------------------------------------------

    async def write_starting_tables(self, tables: Sequence[StartingTable]) -> tuple[CallKind, ...]:
        """Write the starting rows of each kind never held, made by the hub, in one step.

        Raises:
            ValueError: If ``tables`` is malformed.
            PermissionTableStoreError: If told to fail, or a reading or a minting fails.
        """
        given = _starting(tables)
        self._fault()
        fresh = [one for one in given if one.kind not in self._held]
        if not fresh:
            return ()
        at = self._now()
        taken: set[str] = set()
        written: dict[CallKind, list[Row]] = {}
        for one in fresh:
            rows: list[Row] = []
            if one.default_threshold is not None:
                rows.append(self._starting_row(one.kind, ANY_KNOWN_SPEAKER, one, at, taken))
            if one.unknown_may:
                rows.append(self._starting_row(one.kind, UNKNOWN, one, at, taken))
            written[one.kind] = rows
        self._held.update(written)
        self._audiences.update(
            (
                one.kind,
                [
                    KindAudience(
                        kind=one.kind, audience=one.audience, made_by=HUB_ENTITY_ID, made_at=at
                    )
                ],
            )
            for one in fresh
        )
        return tuple(written)

    def _starting_row(
        self,
        kind: CallKind,
        subject: AnyKnownSpeaker | Unknown,
        table: StartingTable,
        at: datetime,
        taken: set[str],
    ) -> Row:
        threshold = None if isinstance(subject, Unknown) else table.default_threshold
        return Row(
            id=self._mint(taken),
            kind=kind,
            subject=subject,
            threshold=threshold,
            made_by=HUB_ENTITY_ID,
            made_at=at,
        )

    async def add_row(self, kind: CallKind, speaker: str | Unknown, *, by: str) -> RowChange:
        """Make a row naming ``speaker`` on a held kind, in one step.

        Raises:
            ValueError: If an argument is malformed.
            PermissionTableStoreError: If told to fail, or a reading or a minting fails.
        """
        held, who, maker = _kind(kind), _speaker(speaker), _by(by)
        self._fault()
        return self._apply(held, self._speakers_write(held, who, _plan_add), by=maker)

    async def set_threshold(
        self, kind: CallKind, speaker: str | Unknown, threshold: Sureness, *, by: str
    ) -> RowChange:
        """Replace the standing row naming ``speaker`` by one at ``threshold``, in one step.

        Raises:
            ValueError: If an argument is malformed.
            PermissionTableStoreError: If told to fail, or a reading or a minting fails.
        """
        held, who, maker = _kind(kind), _speaker(speaker), _by(by)
        level = _threshold(threshold, name="threshold")
        self._fault()
        plan = self._speakers_write(held, who, lambda table, one: _plan_set(table, one, level))
        return self._apply(held, plan, by=maker)

    async def remove_row(self, kind: CallKind, speaker: str | Unknown, *, by: str) -> RowChange:
        """Remove the standing row naming ``speaker``, keeping it, in one step.

        Raises:
            ValueError: If an argument is malformed.
            PermissionTableStoreError: If told to fail, or a reading fails.
        """
        held, who, maker = _kind(kind), _speaker(speaker), _by(by)
        self._fault()
        return self._apply(held, self._speakers_write(held, who, _plan_remove), by=maker)

    async def set_default_rows(
        self,
        kind: CallKind,
        default_threshold: Sureness | None,
        *,
        unknown_may: bool,
        by: str,
    ) -> RowChange:
        """Set a kind's default row and whether Unknown may, together, in one step.

        Raises:
            ValueError: If an argument is malformed.
            PermissionTableStoreError: If told to fail, or a reading or a minting fails.
        """
        held, maker = _kind(kind), _by(by)
        level = (
            None
            if default_threshold is None
            else _threshold(default_threshold, name="default_threshold")
        )
        may: object = unknown_may
        if not isinstance(may, bool):
            msg = f"unknown_may must be a bool, got {describe_untrusted(may)}"
            raise ValueError(msg)
        self._fault()
        if held not in self._held:
            plan = _Plan(refusal=RowRefusal.KIND_NOT_HELD)
        else:
            plan = _plan_defaults(self._table(held), level, unknown_may=unknown_may)
        return self._apply(held, plan, by=maker)

    async def set_audience(self, kind: CallKind, audience: Viewers, *, by: str) -> RowChange:
        """Set a held kind's stated audience, keeping every earlier value, in one step.

        Raises:
            ValueError: If an argument is malformed.
            PermissionTableStoreError: If told to fail, or a reading fails.
        """
        held, value, maker = _kind(kind), _viewers(audience), _by(by)
        self._fault()
        if held not in self._held:
            return RowChange(kind=RowChangeKind.REFUSED, refusal=RowRefusal.KIND_NOT_HELD)
        values = self._audiences[held]
        if values[-1].audience == value:
            return RowChange(kind=RowChangeKind.UNCHANGED)
        values.append(KindAudience(kind=held, audience=value, made_by=maker, made_at=self._now()))
        return RowChange(kind=RowChangeKind.CHANGED, audience=value)
