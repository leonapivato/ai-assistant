"""Shared conformance suite for the PermissionTableStore Protocol (ADR-0418 §3).

Every ``PermissionTableStore`` implementation must pass this suite (CONTRIBUTING, "Protocol
conformance suites"). A concrete test subclasses :class:`PermissionTableStoreContract` and
supplies one fixture, ``factory``, which builds an empty subject on a chosen clock.

The cases follow the contract: a store that holds no kind until its starting tables are
written, and writes each kind's once (§3:2); a row added at the default row's threshold or
at ``weak`` (§3:4); a threshold set by removing the standing row and making a new one, so
an identifier names one threshold for as long as the store keeps it (§2:7, §3:5); a row
removed and kept (§3:6); the default row and Unknown's row set together, a default above
``weak`` while Unknown may refused (§2:9, §3:7); every change recorded with its maker and
the store's clock, and answered as a ``RowChange`` (§3:8); the refusals in their order
(§3:9); each write one step, concurrent ones included (§3:10); malformed arguments refused
before anything is read; **§2:10's and §2:11's laws checked on the tables the store
returns** (§3:11); and **each kind's stated audience** (ADR-0420 §3:1, §3:2, §3:10;
ADR-0444 §3:1, §3:2, §4:3): the starting table's, made by the hub, kept as the first value
of its history; ``set_audience`` answering ``changed`` with the audience as left,
``unchanged`` or ``kind_not_held``, keeping every earlier value with its maker and instant,
in one step, a group kept as named; and no row member's answer changed by it. What only
one implementation owes — a persistent store's file, what survives its reopening, its
schema label, what it does with a file an earlier label wrote, a backend fault; the fake's
arranged fault — is that implementation's own test.

Named ``*_contract`` (not ``test_*``) so pytest collects it only via a ``Test``-prefixed
subclass.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from itertools import count, product
from typing import TYPE_CHECKING, Final, Protocol

import pytest

from ai_assistant.core.protocols import PermissionTableStore
from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    SOLE_KIND,
    UNKNOWN,
    CallKind,
    KindAudience,
    KindTable,
    Row,
    RowChange,
    RowChangeKind,
    RowRefusal,
    StartingTable,
    Sureness,
    Viewers,
    ViewersKind,
    read_row,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from ai_assistant.core.types import Speaker

pytestmark = pytest.mark.anyio

#: The first reading of the clock :func:`ticking` hands out, and its step.
START: Final = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)
STEP: Final = timedelta(seconds=1)

#: A second person, an entity and a group, each a speaker or not as the scheme says.
SOMEONE: Final = "person:someone-else"
WEATHER: Final = "entity:weather"
HOUSEHOLD: Final = "group:household"

EMAIL: Final = CallKind(capability="send_email", name=SOLE_KIND)
SEARCH: Final = CallKind(capability="search_web", name=SOLE_KIND)
TO_CONTACT: Final = CallKind(capability="send_text", name="to_contact")
REPLY: Final = CallKind(capability="send_text", name="reply")
NOT_HELD: Final = CallKind(capability="book_stay", name=SOLE_KIND)

#: ADR-0418 §3's starting rows for three kinds: confirmed; anyone; normal; and a kind with none.
EMAIL_START: Final = StartingTable(
    kind=EMAIL, default_threshold=Sureness.CONFIRMED, unknown_may=False, audience=Viewers.no_one()
)
SEARCH_START: Final = StartingTable(
    kind=SEARCH, default_threshold=Sureness.WEAK, unknown_may=True, audience=Viewers.no_one()
)
CONTACT_START: Final = StartingTable(
    kind=TO_CONTACT, default_threshold=Sureness.NORMAL, unknown_may=False, audience=Viewers.no_one()
)
#: A kind written with no rows, which nobody may call (ADR-0415 §3:5): no starting table is
#: written with none (ADR-0423 §3:5), and a kind is left with none by the row commands.
NOBODYS: Final = CallKind(capability="send_text", name="to_household")
NONE_START: Final = StartingTable(
    kind=NOBODYS, default_threshold=None, unknown_may=False, audience=Viewers.no_one()
)

#: The stated audience every kind starts at (ADR-0420 §3:2), and one naming a group and a
#: person, kept as named (ADR-0444 §4:3).
NO_ONE: Final = Viewers.no_one()
HOUSEHOLDS: Final = Viewers.named([HOUSEHOLD, OWNER_PERSON_ID])
#: A starting table giving its kind an audience other than no one, as no hub's does.
GROUPS_START: Final = StartingTable(
    kind=REPLY, default_threshold=Sureness.WEAK, unknown_may=True, audience=HOUSEHOLDS
)

#: Every valid pair of a default row's threshold and whether Unknown may (§2:9).
PAIRS: Final = tuple(
    (default, may)
    for default, may in product(
        (None, Sureness.WEAK, Sureness.NORMAL, Sureness.CONFIRMED), (False, True)
    )
    if not (may and default is not None and default > Sureness.WEAK)
)

#: The thresholds a row may hold, least to most.
THRESHOLDS: Final = (Sureness.WEAK, Sureness.NORMAL, Sureness.CONFIRMED)


def ticking() -> Callable[[], datetime]:
    """A clock that reads :data:`START`, then one :data:`STEP` later on each reading.

    Returns:
        The clock.
    """
    seconds = count()
    return lambda: START + next(seconds) * STEP


class PermissionTableStoreFactory(Protocol):
    """Builds an empty subject on the clock given."""

    def __call__(self, *, now: Callable[[], datetime]) -> PermissionTableStore: ...


def changed(change: RowChange) -> RowChange:
    """``change``, asserting that it changed something."""
    assert change.kind is RowChangeKind.CHANGED, change
    return change


def refused(change: RowChange) -> RowRefusal:
    """The refusal ``change`` names, asserting that it nothing was written."""
    assert change.kind is RowChangeKind.REFUSED, change
    assert change.refusal is not None
    assert change.made == change.removed == ()
    return change.refusal


def meets(row: Row, sureness: Sureness | None) -> bool:
    """Whether a voice at ``sureness`` meets ``row``, as ADR-0418 §2:11 states it.

    A voice meets the row it reads where that row is Unknown's, or its threshold is at or
    below the voice's sureness. Unknown's voice carries no sureness.
    """
    if row.threshold is None:
        return True
    return sureness is not None and row.threshold <= sureness


def subject_row(table: KindTable, subject: object) -> Row | None:
    """The row of ``table`` naming ``subject``, read from its rows directly."""
    return next((one for one in table.rows if one.subject == subject), None)


class PermissionTableStoreContract:
    """Behaviour every PermissionTableStore implementation must exhibit."""

    @pytest.fixture
    def factory(self) -> PermissionTableStoreFactory:
        """Build an empty subject. Overridden per implementation."""
        raise NotImplementedError

    @pytest.fixture
    def store(self, factory: PermissionTableStoreFactory) -> PermissionTableStore:
        """An empty subject on a ticking clock from :data:`START`."""
        return factory(now=ticking())

    @pytest.fixture
    async def held(self, store: PermissionTableStore) -> PermissionTableStore:
        """The subject with four kinds' starting tables written."""
        await store.write_starting_tables([EMAIL_START, SEARCH_START, CONTACT_START, NONE_START])
        return store

    def test_it_satisfies_the_protocol(self, store: PermissionTableStore) -> None:
        assert isinstance(store, PermissionTableStore)

    # --- empty from the start --------------------------------------------------------

    async def test_it_holds_no_kind_until_a_starting_table_is_written(
        self, store: PermissionTableStore
    ) -> None:
        assert await store.tables() == ()
        assert await store.table(EMAIL) is None
        assert await store.history(EMAIL) == ()
        assert await store.row("row:1") is None

    # --- the starting tables (§3:2, §3:3) --------------------------------------------

    async def test_starting_tables_write_each_kinds_rows_made_by_the_hub(
        self, store: PermissionTableStore
    ) -> None:
        written = await store.write_starting_tables([SEARCH_START, EMAIL_START])

        assert written == (SEARCH, EMAIL)
        search = await store.table(SEARCH)
        assert search is not None
        default = subject_row(search, ANY_KNOWN_SPEAKER)
        unknowns = subject_row(search, UNKNOWN)
        assert default is not None
        assert unknowns is not None
        assert default.threshold is Sureness.WEAK
        assert unknowns.threshold is None
        email = await store.table(EMAIL)
        assert email is not None
        assert [(one.subject, one.threshold) for one in email.rows] == [
            (ANY_KNOWN_SPEAKER, Sureness.CONFIRMED)
        ]
        made = (*search.rows, *email.rows)
        assert {one.made_by for one in made} == {HUB_ENTITY_ID}
        assert {one.made_at for one in made} == {START}
        assert all(one.standing for one in made)
        assert len({one.id for one in made}) == len(made)

    async def test_a_kind_written_with_no_rows_is_held_with_none(
        self, store: PermissionTableStore
    ) -> None:
        assert await store.write_starting_tables([NONE_START]) == (NOBODYS,)

        assert await store.table(NOBODYS) == KindTable(
            kind=NOBODYS, rows=(), audience=Viewers.no_one()
        )
        assert await store.history(NOBODYS) == ()
        assert await store.tables() == (
            KindTable(kind=NOBODYS, rows=(), audience=Viewers.no_one()),
        )

    async def test_no_kinds_table_is_written_twice(self, held: PermissionTableStore) -> None:
        changed(await held.set_default_rows(EMAIL, None, unknown_may=False, by=OWNER_PERSON_ID))
        before = await held.tables()
        history = await held.history(EMAIL)

        again = StartingTable(
            kind=EMAIL, default_threshold=Sureness.WEAK, unknown_may=True, audience=Viewers.no_one()
        )
        written = await held.write_starting_tables([again, NONE_START, CONTACT_START])

        assert written == ()
        assert await held.tables() == before
        assert await held.history(EMAIL) == history

    async def test_a_step_writes_only_the_kinds_never_held(
        self, held: PermissionTableStore
    ) -> None:
        reply = StartingTable(
            kind=REPLY, default_threshold=Sureness.WEAK, unknown_may=True, audience=Viewers.no_one()
        )

        written = await held.write_starting_tables([EMAIL_START, reply, SEARCH_START])

        assert written == (REPLY,)
        assert await held.table(REPLY) is not None

    async def test_a_kind_named_twice_alike_is_written_once(
        self, store: PermissionTableStore
    ) -> None:
        written = await store.write_starting_tables([EMAIL_START, EMAIL_START])

        assert written == (EMAIL,)
        assert len(await store.history(EMAIL)) == 1

    async def test_a_kind_named_twice_unalike_is_refused_and_writes_nothing(
        self, store: PermissionTableStore
    ) -> None:
        other = StartingTable(
            kind=EMAIL,
            default_threshold=Sureness.NORMAL,
            unknown_may=False,
            audience=Viewers.no_one(),
        )

        with pytest.raises(ValueError, match="different starting rows"):
            await store.write_starting_tables([SEARCH_START, EMAIL_START, other])

        assert await store.tables() == ()

    async def test_tables_are_listed_by_kind(self, held: PermissionTableStore) -> None:
        kinds = [one.kind for one in await held.tables()]

        assert kinds == [SEARCH, EMAIL, TO_CONTACT, NOBODYS]

    async def test_an_empty_step_writes_nothing(self, store: PermissionTableStore) -> None:
        assert await store.write_starting_tables([]) == ()
        assert await store.tables() == ()

    # --- adding a row (§3:4) ---------------------------------------------------------

    async def test_a_row_is_added_at_the_default_rows_threshold(
        self, held: PermissionTableStore
    ) -> None:
        change = changed(await held.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID))

        assert change.removed == ()
        (row,) = change.made
        assert (row.kind, row.subject, row.threshold) == (EMAIL, SOMEONE, Sureness.CONFIRMED)
        assert (row.made_by, row.made_at) == (OWNER_PERSON_ID, START + STEP)
        assert await held.row(row.id) == row
        table = await held.table(EMAIL)
        assert table is not None
        assert row in table.rows

    @pytest.mark.parametrize("kind", [NOBODYS, CallKind(capability="x", name="y")])
    async def test_a_row_is_added_at_weak_where_the_kind_has_no_default_row(
        self, store: PermissionTableStore, kind: CallKind
    ) -> None:
        await store.write_starting_tables(
            [
                NONE_START,
                StartingTable(
                    kind=CallKind(capability="x", name="y"),
                    default_threshold=None,
                    unknown_may=True,
                    audience=Viewers.no_one(),
                ),
            ]
        )

        (row,) = changed(await store.add_row(kind, WEATHER, by=HUB_ENTITY_ID)).made

        assert (row.subject, row.threshold, row.made_by) == (WEATHER, Sureness.WEAK, HUB_ENTITY_ID)

    async def test_adding_a_row_that_stands_writes_nothing(
        self, held: PermissionTableStore
    ) -> None:
        changed(await held.add_row(SEARCH, SOMEONE, by=OWNER_PERSON_ID))
        history = await held.history(SEARCH)

        change = await held.add_row(SEARCH, SOMEONE, by=OWNER_PERSON_ID)

        assert change == RowChange(kind=RowChangeKind.UNCHANGED)
        assert await held.history(SEARCH) == history

    async def test_a_row_added_after_one_was_removed_is_a_new_row(
        self, held: PermissionTableStore
    ) -> None:
        (first,) = changed(await held.add_row(SEARCH, SOMEONE, by=OWNER_PERSON_ID)).made
        changed(await held.remove_row(SEARCH, SOMEONE, by=OWNER_PERSON_ID))

        (second,) = changed(await held.add_row(SEARCH, SOMEONE, by=OWNER_PERSON_ID)).made

        assert second.id != first.id
        assert [one.id for one in await held.history(SEARCH)][-2:] == [first.id, second.id]

    # --- setting a threshold (§2:7, §3:5) --------------------------------------------

    async def test_a_new_threshold_removes_the_row_and_makes_another(
        self, held: PermissionTableStore
    ) -> None:
        (old,) = changed(await held.add_row(SEARCH, OWNER_PERSON_ID, by=OWNER_PERSON_ID)).made

        change = changed(
            await held.set_threshold(SEARCH, OWNER_PERSON_ID, Sureness.CONFIRMED, by=SOMEONE)
        )

        (gone,) = change.removed
        (new,) = change.made
        assert gone.id == old.id
        assert gone.threshold is Sureness.WEAK
        assert (gone.removed_by, gone.removed_at) == (SOMEONE, START + 2 * STEP)
        assert (new.subject, new.threshold) == (OWNER_PERSON_ID, Sureness.CONFIRMED)
        assert (new.made_by, new.made_at) == (SOMEONE, START + 2 * STEP)
        assert new.id != old.id
        # The identifier still names the one threshold it was made with (§2:7).
        assert await held.row(old.id) == gone
        assert await held.row(new.id) == new
        table = await held.table(SEARCH)
        assert table is not None
        assert subject_row(table, OWNER_PERSON_ID) == new

    async def test_setting_the_threshold_a_row_holds_writes_nothing(
        self, held: PermissionTableStore
    ) -> None:
        changed(await held.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID))
        history = await held.history(EMAIL)

        change = await held.set_threshold(EMAIL, SOMEONE, Sureness.CONFIRMED, by=OWNER_PERSON_ID)

        assert change == RowChange(kind=RowChangeKind.UNCHANGED)
        assert await held.history(EMAIL) == history

    async def test_a_threshold_is_set_only_on_a_standing_row(
        self, held: PermissionTableStore
    ) -> None:
        change = await held.set_threshold(EMAIL, SOMEONE, Sureness.WEAK, by=OWNER_PERSON_ID)

        assert refused(change) is RowRefusal.NO_SUCH_ROW

    async def test_a_speakers_row_may_be_below_the_default_row(
        self, held: PermissionTableStore
    ) -> None:
        changed(await held.add_row(EMAIL, OWNER_PERSON_ID, by=OWNER_PERSON_ID))

        (row,) = changed(
            await held.set_threshold(EMAIL, OWNER_PERSON_ID, Sureness.WEAK, by=OWNER_PERSON_ID)
        ).made

        table = await held.table(EMAIL)
        assert read_row(table, OWNER_PERSON_ID) == row
        assert meets(row, Sureness.WEAK)

    @pytest.mark.parametrize("level", [Sureness.NONE, Sureness.STRONG, "weak", None])
    async def test_a_threshold_outside_the_three_is_malformed(
        self, held: PermissionTableStore, level: object
    ) -> None:
        changed(await held.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID))
        history = await held.history(EMAIL)

        with pytest.raises(ValueError, match="threshold"):
            await held.set_threshold(EMAIL, SOMEONE, level, by=OWNER_PERSON_ID)  # type: ignore[arg-type]  # the malformed argument under test

        assert await held.history(EMAIL) == history

    # --- removing a row (§3:6) -------------------------------------------------------

    async def test_a_removed_row_is_kept_and_stands_no_more(
        self, held: PermissionTableStore
    ) -> None:
        (row,) = changed(await held.add_row(TO_CONTACT, SOMEONE, by=OWNER_PERSON_ID)).made

        change = changed(await held.remove_row(TO_CONTACT, SOMEONE, by=HUB_ENTITY_ID))

        (gone,) = change.removed
        assert change.made == ()
        assert gone == row.model_copy(
            update={"removed_by": HUB_ENTITY_ID, "removed_at": START + 2 * STEP}
        )
        assert await held.row(row.id) == gone
        table = await held.table(TO_CONTACT)
        assert table is not None
        assert subject_row(table, SOMEONE) is None
        assert gone in await held.history(TO_CONTACT)

    async def test_removing_no_standing_row_is_refused(self, held: PermissionTableStore) -> None:
        changed(await held.add_row(TO_CONTACT, SOMEONE, by=OWNER_PERSON_ID))
        changed(await held.remove_row(TO_CONTACT, SOMEONE, by=OWNER_PERSON_ID))

        change = await held.remove_row(TO_CONTACT, SOMEONE, by=OWNER_PERSON_ID)

        assert refused(change) is RowRefusal.NO_SUCH_ROW

    # --- the default row and Unknown's (§2:8, §2:9, §3:7) ----------------------------

    async def test_the_default_row_and_unknowns_row_are_set_together(
        self, held: PermissionTableStore
    ) -> None:
        email = await held.table(EMAIL)
        assert email is not None
        (old,) = email.rows

        change = changed(
            await held.set_default_rows(EMAIL, Sureness.WEAK, unknown_may=True, by=OWNER_PERSON_ID)
        )

        assert change.removed == (
            old.model_copy(update={"removed_by": OWNER_PERSON_ID, "removed_at": START + STEP}),
        )
        assert [(one.subject, one.threshold) for one in change.made] == [
            (ANY_KNOWN_SPEAKER, Sureness.WEAK),
            (UNKNOWN, None),
        ]
        assert {(one.made_by, one.made_at) for one in change.made} == {
            (OWNER_PERSON_ID, START + STEP)
        }
        table = await held.table(EMAIL)
        assert table is not None
        assert set(table.rows) == set(change.made)

    async def test_unknown_may_not_is_the_absence_of_its_row(
        self, held: PermissionTableStore
    ) -> None:
        search = await held.table(SEARCH)
        assert search is not None
        unknowns = subject_row(search, UNKNOWN)

        change = changed(
            await held.set_default_rows(
                SEARCH, Sureness.WEAK, unknown_may=False, by=OWNER_PERSON_ID
            )
        )

        assert change.made == ()
        assert [one.id for one in change.removed] == [unknowns.id if unknowns else None]
        table = await held.table(SEARCH)
        assert table is not None
        assert subject_row(table, UNKNOWN) is None
        assert read_row(table, UNKNOWN) is None

    async def test_setting_the_default_rows_a_table_holds_writes_nothing(
        self, held: PermissionTableStore
    ) -> None:
        before = await held.tables()

        for start in (EMAIL_START, SEARCH_START, CONTACT_START, NONE_START):
            change = await held.set_default_rows(
                start.kind,
                start.default_threshold,
                unknown_may=start.unknown_may,
                by=OWNER_PERSON_ID,
            )
            assert change == RowChange(kind=RowChangeKind.UNCHANGED)

        assert await held.tables() == before

    @pytest.mark.parametrize("level", [Sureness.NORMAL, Sureness.CONFIRMED])
    async def test_a_default_row_above_weak_while_unknown_may_is_refused(
        self, held: PermissionTableStore, level: Sureness
    ) -> None:
        before = await held.tables()

        change = await held.set_default_rows(SEARCH, level, unknown_may=True, by=OWNER_PERSON_ID)

        assert refused(change) is RowRefusal.STRICTER_THAN_UNKNOWNS
        assert await held.tables() == before

    async def test_unknown_may_with_no_default_row(self, held: PermissionTableStore) -> None:
        change = changed(
            await held.set_default_rows(EMAIL, None, unknown_may=True, by=OWNER_PERSON_ID)
        )

        assert [one.subject for one in change.made] == [UNKNOWN]
        assert [one.subject for one in change.removed] == [ANY_KNOWN_SPEAKER]

    # --- refusals and their order (§3:9) ---------------------------------------------

    @pytest.mark.parametrize("speaker", [UNKNOWN, HUB_ENTITY_ID, HOUSEHOLD])
    async def test_a_speaker_no_row_names_is_refused_by_every_speakers_write(
        self, held: PermissionTableStore, speaker: str
    ) -> None:
        before = await held.tables()

        for change in (
            await held.add_row(SEARCH, speaker, by=OWNER_PERSON_ID),
            await held.set_threshold(SEARCH, speaker, Sureness.NORMAL, by=OWNER_PERSON_ID),
            await held.remove_row(SEARCH, speaker, by=OWNER_PERSON_ID),
        ):
            assert refused(change) is RowRefusal.NOT_A_ROWS_SPEAKER

        assert await held.tables() == before

    @pytest.mark.parametrize("speaker", [SOMEONE, UNKNOWN, HOUSEHOLD])
    async def test_a_kind_not_held_is_refused_first(
        self, held: PermissionTableStore, speaker: str
    ) -> None:
        for change in (
            await held.add_row(NOT_HELD, speaker, by=OWNER_PERSON_ID),
            await held.set_threshold(NOT_HELD, speaker, Sureness.NORMAL, by=OWNER_PERSON_ID),
            await held.remove_row(NOT_HELD, speaker, by=OWNER_PERSON_ID),
            await held.set_default_rows(
                NOT_HELD, Sureness.CONFIRMED, unknown_may=True, by=OWNER_PERSON_ID
            ),
        ):
            assert refused(change) is RowRefusal.KIND_NOT_HELD

        assert await held.table(NOT_HELD) is None
        assert await held.history(NOT_HELD) == ()

    # --- malformed arguments, refused before anything is read ------------------------

    @pytest.mark.parametrize(
        "kind",
        [
            "send_email/any",
            CallKind.model_construct(capability=" ", name=SOLE_KIND),
            None,
        ],
    )
    async def test_a_kind_that_is_not_one_is_malformed(
        self, held: PermissionTableStore, kind: object
    ) -> None:
        before = await held.tables()
        bad: CallKind = kind  # type: ignore[assignment]  # the malformed argument under test

        for member in (
            lambda: held.table(bad),
            lambda: held.history(bad),
            lambda: held.add_row(bad, SOMEONE, by=OWNER_PERSON_ID),
            lambda: held.set_threshold(bad, SOMEONE, Sureness.WEAK, by=OWNER_PERSON_ID),
            lambda: held.remove_row(bad, SOMEONE, by=OWNER_PERSON_ID),
            lambda: held.set_default_rows(bad, None, unknown_may=False, by=OWNER_PERSON_ID),
        ):
            with pytest.raises(ValueError, match="kind"):
                await member()

        assert await held.tables() == before

    @pytest.mark.parametrize("speaker", ["", "  ", "someone", "nobody:x", 7, ANY_KNOWN_SPEAKER])
    async def test_a_speaker_that_is_no_identifier_is_malformed(
        self, held: PermissionTableStore, speaker: object
    ) -> None:
        bad: str = speaker  # type: ignore[assignment]  # the malformed argument under test
        members: tuple[Callable[[], Awaitable[RowChange]], ...] = (
            lambda: held.add_row(SEARCH, bad, by=OWNER_PERSON_ID),
            lambda: held.set_threshold(SEARCH, bad, Sureness.WEAK, by=OWNER_PERSON_ID),
            lambda: held.remove_row(SEARCH, bad, by=OWNER_PERSON_ID),
        )

        for member in members:
            with pytest.raises(ValueError, match="speaker"):
                await member()

    @pytest.mark.parametrize("by", ["", "owner", HOUSEHOLD, UNKNOWN, None])
    async def test_a_maker_that_is_no_person_or_entity_is_malformed(
        self, held: PermissionTableStore, by: object
    ) -> None:
        before = await held.tables()
        bad: str = by  # type: ignore[assignment]  # the malformed argument under test
        members: tuple[Callable[[], Awaitable[RowChange]], ...] = (
            lambda: held.add_row(SEARCH, SOMEONE, by=bad),
            lambda: held.set_threshold(SEARCH, SOMEONE, Sureness.WEAK, by=bad),
            lambda: held.remove_row(SEARCH, SOMEONE, by=bad),
            lambda: held.set_default_rows(SEARCH, None, unknown_may=False, by=bad),
        )

        for member in members:
            with pytest.raises(ValueError, match="by"):
                await member()

        assert await held.tables() == before

    @pytest.mark.parametrize("level", [Sureness.NONE, Sureness.STRONG, "weak"])
    async def test_a_default_threshold_outside_the_three_is_malformed(
        self, held: PermissionTableStore, level: object
    ) -> None:
        with pytest.raises(ValueError, match="default_threshold"):
            await held.set_default_rows(
                EMAIL,
                level,  # type: ignore[arg-type]  # the malformed argument under test
                unknown_may=False,
                by=OWNER_PERSON_ID,
            )

    async def test_unknown_may_that_is_no_bool_is_malformed(
        self, held: PermissionTableStore
    ) -> None:
        with pytest.raises(ValueError, match="unknown_may"):
            await held.set_default_rows(
                EMAIL,
                None,
                unknown_may="yes",  # type: ignore[arg-type]  # the malformed argument under test
                by=OWNER_PERSON_ID,
            )

    @pytest.mark.parametrize("row_id", ["", " ", None, 7])
    async def test_a_row_identifier_that_is_not_one_is_malformed(
        self, store: PermissionTableStore, row_id: object
    ) -> None:
        with pytest.raises(ValueError, match="row_id"):
            await store.row(row_id)  # type: ignore[arg-type]  # the malformed argument under test

    @pytest.mark.parametrize(
        "tables",
        [
            "send_email",
            [EMAIL],
            [EMAIL_START, None],
            [
                StartingTable.model_construct(
                    kind=EMAIL, default_threshold=Sureness.NONE, unknown_may=False
                )
            ],
        ],
    )
    async def test_starting_tables_that_are_not_ones_are_malformed(
        self, store: PermissionTableStore, tables: object
    ) -> None:
        with pytest.raises(ValueError, match=r"tables|starting table"):
            await store.write_starting_tables(tables)  # type: ignore[arg-type]  # the malformed argument under test

        assert await store.tables() == ()

    # --- one step against every other writer (§3:10) ---------------------------------

    async def test_concurrent_additions_of_one_row_make_one(
        self, held: PermissionTableStore
    ) -> None:
        changes = await asyncio.gather(
            *(held.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID) for _ in range(5))
        )

        assert (
            sorted(one.kind for one in changes)
            == [RowChangeKind.CHANGED] + [RowChangeKind.UNCHANGED] * 4
        )
        assert len(await held.history(EMAIL)) == 2

    async def test_concurrent_starting_steps_write_a_kind_once(
        self, store: PermissionTableStore
    ) -> None:
        written = await asyncio.gather(
            *(store.write_starting_tables([SEARCH_START]) for _ in range(5))
        )

        assert sorted(written, key=len) == [(), (), (), (), (SEARCH,)]
        assert len(await store.history(SEARCH)) == 2

    async def test_a_snapshot_read_earlier_is_not_changed_by_a_later_write(
        self, held: PermissionTableStore
    ) -> None:
        before = await held.table(EMAIL)
        copy = before.model_copy(deep=True) if before is not None else None

        changed(await held.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID))

        assert before == copy

    # --- history, in the order made --------------------------------------------------

    async def test_history_keeps_every_row_of_a_kind_in_the_order_made(
        self, held: PermissionTableStore
    ) -> None:
        (start,) = await held.history(EMAIL)
        (one,) = changed(await held.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID)).made
        change = changed(
            await held.set_threshold(EMAIL, SOMEONE, Sureness.NORMAL, by=OWNER_PERSON_ID)
        )
        (two,) = change.made
        changed(await held.add_row(SEARCH, SOMEONE, by=OWNER_PERSON_ID))

        assert await held.history(EMAIL) == (start, *change.removed, two)
        assert change.removed[0].id == one.id

    # --- §2:10's and §2:11's laws, on the tables the store returns -------------------

    @pytest.fixture
    async def every_table(self, store: PermissionTableStore) -> tuple[KindTable, ...]:
        """One table per valid pair, bare and with an own row for the owner at each level."""
        starts = [
            StartingTable(
                kind=CallKind(capability=f"cap_{index}", name=f"own_{own}"),
                default_threshold=default,
                unknown_may=may,
                audience=Viewers.no_one(),
            )
            for index, (default, may) in enumerate(PAIRS)
            for own in ("none", *THRESHOLDS)
        ]
        await store.write_starting_tables(starts)
        for start in starts:
            own = start.kind.name.removeprefix("own_")
            if own != "none":
                changed(await store.add_row(start.kind, OWNER_PERSON_ID, by=OWNER_PERSON_ID))
                await store.set_threshold(
                    start.kind, OWNER_PERSON_ID, Sureness(own), by=OWNER_PERSON_ID
                )
        tables = await store.tables()
        assert len(tables) == len(starts)
        return tables

    #: The known speakers the laws read: a person with an own row on some tables, a
    #: second person, an entity and the hub, none of the last three with one.
    KNOWN: Final = (OWNER_PERSON_ID, SOMEONE, WEATHER, HUB_ENTITY_ID)

    async def test_read_row_is_a_function_of_its_two_arguments_alone(
        self, every_table: tuple[KindTable, ...], store: PermissionTableStore
    ) -> None:
        speakers: tuple[Speaker, ...] = (*self.KNOWN, UNKNOWN)
        for table in every_table:
            rebuilt = KindTable.model_validate(table.model_dump())
            again = await store.table(table.kind)
            for speaker in speakers:
                assert read_row(table, speaker) == read_row(rebuilt, speaker)
                assert read_row(table, speaker) == read_row(again, speaker)
        assert all(read_row(None, speaker) is None for speaker in speakers)

    async def test_unknown_reads_unknowns_row_or_none(
        self, every_table: tuple[KindTable, ...]
    ) -> None:
        for table in every_table:
            read = read_row(table, UNKNOWN)
            assert read == subject_row(table, UNKNOWN)
            assert read is None or read.subject is UNKNOWN

    async def test_a_known_speaker_reads_its_own_row_whatever_the_others_say(
        self, every_table: tuple[KindTable, ...]
    ) -> None:
        owned = [one for one in every_table if subject_row(one, OWNER_PERSON_ID) is not None]
        assert len(owned) == len(PAIRS) * len(THRESHOLDS)

        for table in owned:
            assert read_row(table, OWNER_PERSON_ID) == subject_row(table, OWNER_PERSON_ID)

    async def test_a_known_speaker_without_one_reads_the_default_then_unknowns_then_none(
        self, every_table: tuple[KindTable, ...]
    ) -> None:
        for table in every_table:
            fallback = subject_row(table, ANY_KNOWN_SPEAKER) or subject_row(table, UNKNOWN)
            for speaker in self.KNOWN:
                if subject_row(table, speaker) is None:
                    assert read_row(table, speaker) == fallback

    async def test_where_unknown_reads_a_row_every_speaker_without_one_meets_its_at_weak(
        self, every_table: tuple[KindTable, ...]
    ) -> None:
        for table in every_table:
            if read_row(table, UNKNOWN) is None:
                continue
            for speaker in self.KNOWN:
                if subject_row(table, speaker) is None:
                    read = read_row(table, speaker)
                    assert read is not None
                    assert meets(read, Sureness.WEAK)

    async def test_only_a_speakers_own_row_holds_it_above_what_the_others_give(
        self, every_table: tuple[KindTable, ...]
    ) -> None:
        for table in every_table:
            without = {read_row(table, speaker) for speaker in self.KNOWN[1:]}
            # Every known speaker without an own row reads one same row, or none.
            assert len(without) == 1
            (shared,) = without
            own = subject_row(table, OWNER_PERSON_ID)
            if own is None:
                assert read_row(table, OWNER_PERSON_ID) == shared
                continue
            for level in THRESHOLDS:
                if shared is not None and meets(shared, level) and not meets(own, level):
                    # Held above what the default row or Unknown's gives: its own row did it.
                    assert read_row(table, OWNER_PERSON_ID) == own

    async def test_every_voice_meets_a_row_at_its_threshold_and_above_and_no_lower(
        self, every_table: tuple[KindTable, ...]
    ) -> None:
        for table in every_table:
            for speaker in self.KNOWN:
                read = read_row(table, speaker)
                if read is None or read.threshold is None:
                    continue
                for level in THRESHOLDS:
                    assert meets(read, level) == (level >= read.threshold)

    async def test_confirmed_meets_every_row_read(self, every_table: tuple[KindTable, ...]) -> None:
        for table in every_table:
            for speaker in (*self.KNOWN, UNKNOWN):
                read = read_row(table, speaker)
                if read is not None:
                    assert meets(read, Sureness.CONFIRMED)

    async def test_no_row_read_is_falling_short_by_speaker(
        self, every_table: tuple[KindTable, ...]
    ) -> None:
        bare = [
            one
            for one in every_table
            if subject_row(one, ANY_KNOWN_SPEAKER) is None and subject_row(one, UNKNOWN) is None
        ]
        assert bare

        for table in bare:
            assert read_row(table, SOMEONE) is None
            assert read_row(table, UNKNOWN) is None

    # --- a kind's stated audience (ADR-0420 §3:10; ADR-0444 §3:1, §3:2, §4:3) ---------

    async def test_starting_tables_give_each_kind_its_audience_made_by_the_hub(
        self, store: PermissionTableStore
    ) -> None:
        """The starting table's audience is the kind's, and the first value of its
        history, made by the hub at the step's one reading of the clock; a group is kept
        as named."""
        await store.write_starting_tables([EMAIL_START, GROUPS_START])

        email, reply = await store.table(EMAIL), await store.table(REPLY)
        assert email is not None
        assert reply is not None
        assert email.audience == NO_ONE
        assert reply.audience == HOUSEHOLDS
        assert await store.audience_history(EMAIL) == (
            KindAudience(kind=EMAIL, audience=NO_ONE, made_by=HUB_ENTITY_ID, made_at=START),
        )
        assert await store.audience_history(REPLY) == (
            KindAudience(kind=REPLY, audience=HOUSEHOLDS, made_by=HUB_ENTITY_ID, made_at=START),
        )
        assert [one.audience for one in await store.tables()] == [NO_ONE, HOUSEHOLDS]

    async def test_a_kind_not_held_has_no_audience_history(
        self, held: PermissionTableStore
    ) -> None:
        assert await held.audience_history(NOT_HELD) == ()

    async def test_a_kind_already_held_keeps_its_audience_when_its_start_comes_again(
        self, held: PermissionTableStore
    ) -> None:
        """§3:2: no kind's table is written twice, its audience included."""
        before = await held.audience_history(EMAIL)
        again = StartingTable(
            kind=EMAIL,
            default_threshold=Sureness.CONFIRMED,
            unknown_may=False,
            audience=Viewers.anyone(),
        )

        assert await held.write_starting_tables([again]) == ()
        assert await held.audience_history(EMAIL) == before

    async def test_a_kind_named_twice_with_two_audiences_is_refused_and_writes_nothing(
        self, store: PermissionTableStore
    ) -> None:
        other = EMAIL_START.model_copy(update={"audience": Viewers.anyone()})

        with pytest.raises(ValueError, match="different starting rows or audiences"):
            await store.write_starting_tables([EMAIL_START, other])

        assert await store.tables() == ()

    @pytest.mark.parametrize(
        "audience",
        [
            Viewers.anyone(),
            Viewers.named([OWNER_PERSON_ID]),
            Viewers.named([HOUSEHOLD, SOMEONE, WEATHER]),
        ],
        ids=["anyone", "a-person", "a-group-a-person-an-entity"],
    )
    async def test_setting_an_audience_changes_it_and_keeps_the_one_before(
        self, held: PermissionTableStore, audience: Viewers
    ) -> None:
        """§3:10: ``changed`` with the audience as left and no row, recorded with its
        maker and the store's clock; the value before is kept; a group is kept as named."""
        rows = await held.history(EMAIL)
        (start,) = await held.audience_history(EMAIL)

        change = await held.set_audience(EMAIL, audience, by=OWNER_PERSON_ID)

        assert change == RowChange(kind=RowChangeKind.CHANGED, audience=audience)
        table = await held.table(EMAIL)
        assert table is not None
        assert table.audience == audience
        assert await held.audience_history(EMAIL) == (
            start,
            KindAudience(
                kind=EMAIL, audience=audience, made_by=OWNER_PERSON_ID, made_at=START + STEP
            ),
        )
        assert await held.history(EMAIL) == rows

    async def test_setting_the_audience_a_kind_holds_writes_nothing(
        self, held: PermissionTableStore
    ) -> None:
        changed(await held.set_audience(EMAIL, HOUSEHOLDS, by=OWNER_PERSON_ID))
        before = await held.audience_history(EMAIL)
        same = Viewers.named(reversed(HOUSEHOLDS.names))

        assert await held.set_audience(EMAIL, same, by=WEATHER) == RowChange(
            kind=RowChangeKind.UNCHANGED
        )
        assert await held.set_audience(NOBODYS, NO_ONE, by=OWNER_PERSON_ID) == RowChange(
            kind=RowChangeKind.UNCHANGED
        )
        assert await held.audience_history(EMAIL) == before

    async def test_every_value_is_kept_in_the_order_made_with_its_maker_and_instant(
        self, store: PermissionTableStore
    ) -> None:
        """Setting a kind back to an earlier value is a new value, not a return to the old."""
        await store.write_starting_tables([EMAIL_START, SEARCH_START])
        changed(await store.set_audience(EMAIL, Viewers.anyone(), by=OWNER_PERSON_ID))
        changed(await store.set_audience(SEARCH, HOUSEHOLDS, by=OWNER_PERSON_ID))
        changed(await store.set_audience(EMAIL, NO_ONE, by=WEATHER))

        history = await store.audience_history(EMAIL)

        assert [(one.audience, one.made_by, one.made_at) for one in history] == [
            (NO_ONE, HUB_ENTITY_ID, START),
            (Viewers.anyone(), OWNER_PERSON_ID, START + STEP),
            (NO_ONE, WEATHER, START + 3 * STEP),
        ]
        assert {one.kind for one in history} == {EMAIL}
        table = await store.table(EMAIL)
        assert table is not None
        assert table.audience == NO_ONE

    async def test_setting_an_audience_on_a_kind_not_held_is_refused(
        self, held: PermissionTableStore
    ) -> None:
        before = await held.tables()

        change = await held.set_audience(NOT_HELD, Viewers.anyone(), by=OWNER_PERSON_ID)

        assert refused(change) is RowRefusal.KIND_NOT_HELD
        assert change.audience is None
        assert await held.tables() == before
        assert await held.audience_history(NOT_HELD) == ()

    async def test_an_audience_naming_anyone_the_store_does_not_know_is_kept_as_named(
        self, held: PermissionTableStore
    ) -> None:
        """The store checks no identity and resolves no group (ADR-0444 §4:2, §4:3)."""
        named = Viewers.named(["person:nobody-known", "group:nobody-defined"])

        assert changed(await held.set_audience(SEARCH, named, by=OWNER_PERSON_ID)).audience == (
            named
        )

    async def test_setting_an_audience_changes_no_row_members_answer(
        self, held: PermissionTableStore
    ) -> None:
        """Each row member answers as before, with no audience, on a kind whose audience
        was set (ADR-0418 §3:8 stays true)."""
        changed(await held.set_audience(EMAIL, Viewers.anyone(), by=OWNER_PERSON_ID))

        added = changed(await held.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID))
        raised = changed(
            await held.set_threshold(EMAIL, SOMEONE, Sureness.NORMAL, by=OWNER_PERSON_ID)
        )
        gone = changed(await held.remove_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID))
        defaults = changed(
            await held.set_default_rows(EMAIL, None, unknown_may=True, by=OWNER_PERSON_ID)
        )

        for one in (added, raised, gone, defaults):
            assert one.audience is None
        table = await held.table(EMAIL)
        assert table is not None
        assert table.audience == Viewers.anyone()
        assert len(await held.audience_history(EMAIL)) == 2

    @pytest.mark.parametrize(
        "kind",
        ["send_email/any", CallKind.model_construct(capability=" ", name=SOLE_KIND), None],
    )
    async def test_a_kind_that_is_not_one_is_malformed_for_the_audience(
        self, held: PermissionTableStore, kind: object
    ) -> None:
        bad: CallKind = kind  # type: ignore[assignment]  # the malformed argument under test

        with pytest.raises(ValueError, match="kind"):
            await held.audience_history(bad)
        with pytest.raises(ValueError, match="kind"):
            await held.set_audience(bad, NO_ONE, by=OWNER_PERSON_ID)

    @pytest.mark.parametrize(
        "audience",
        [
            None,
            "anyone",
            (HOUSEHOLD,),
            Viewers.model_construct(kind=ViewersKind.ANYONE, names=(SOMEONE,)),
            Viewers.model_construct(kind=ViewersKind.NAMED, names=("group:anyone",)),
            Viewers.model_construct(kind=ViewersKind.NAMED, names=("someone",)),
        ],
        ids=["none", "text", "a-tuple", "anyone-naming", "anyone-group", "no-identifier"],
    )
    async def test_an_audience_that_is_not_one_is_malformed(
        self, held: PermissionTableStore, audience: object
    ) -> None:
        before = await held.audience_history(EMAIL)

        with pytest.raises(ValueError, match="audience"):
            await held.set_audience(EMAIL, audience, by=OWNER_PERSON_ID)  # type: ignore[arg-type]  # the malformed argument under test

        assert await held.audience_history(EMAIL) == before

    @pytest.mark.parametrize("by", ["", "owner", HOUSEHOLD, UNKNOWN, None])
    async def test_a_maker_of_an_audience_that_is_no_person_or_entity_is_malformed(
        self, held: PermissionTableStore, by: object
    ) -> None:
        before = await held.audience_history(EMAIL)

        with pytest.raises(ValueError, match="by"):
            await held.set_audience(EMAIL, Viewers.anyone(), by=by)  # type: ignore[arg-type]  # the malformed argument under test

        assert await held.audience_history(EMAIL) == before

    async def test_concurrent_settings_of_one_audience_make_one_value(
        self, held: PermissionTableStore
    ) -> None:
        """One step against every other writer: one ``changed``, the rest ``unchanged``."""
        changes = await asyncio.gather(
            *(held.set_audience(EMAIL, HOUSEHOLDS, by=OWNER_PERSON_ID) for _ in range(5))
        )

        assert (
            sorted(one.kind for one in changes)
            == [RowChangeKind.CHANGED] + [RowChangeKind.UNCHANGED] * 4
        )
        assert len(await held.audience_history(EMAIL)) == 2

    async def test_an_audience_history_read_earlier_is_not_changed_by_a_later_write(
        self, held: PermissionTableStore
    ) -> None:
        before = await held.audience_history(EMAIL)
        table = await held.table(EMAIL)

        changed(await held.set_audience(EMAIL, Viewers.anyone(), by=OWNER_PERSON_ID))

        assert len(before) == 1
        assert table is not None
        assert table.audience == NO_ONE
