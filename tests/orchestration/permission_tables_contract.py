"""Shared obligations of the owner's permission tables on ``AssistantEngine`` (ADR-0418 §9).

Every implementation answers ``permission_tables``, ``add_row``, ``set_row_threshold``,
``remove_row`` and ``set_default_rows`` from the same table store, against the same
declared tools and the same identity store, refusing first with ``unknown_kind`` and then
``unknown_speaker`` (§9:3), then answering the store's ``RowChange``, the owner as ``by``
(§9:3), and refusing a malformed argument with ``ValueError`` before any I/O. A subject is
handed to the suite with an empty :class:`~ai_assistant.testing.FakePermissionTableStore`,
the tools :data:`DECLARED` names, and a :class:`~ai_assistant.testing.FakeIdentityStore`
holding the owner, the hub and :data:`GUEST`.

A mixin, as ``linked_accounts_contract`` is, so the engine, the canonical fake and the wire
client each bind it in the file that binds the rest of the suite.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import pytest

from ai_assistant.core.errors import OversizedValueError, PermissionTableStoreError
from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    COMMON_PROVIDERS_GROUP_ID,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    SOLE_KIND,
    UNKNOWN,
    CallKind,
    KindTable,
    RowChangeKind,
    RowRefusal,
    StartingTable,
    Sureness,
    Viewers,
)
from ai_assistant.orchestration.matter_calls import MATTER_CALLS
from ai_assistant.orchestration.message_tools import TEXT_CALL

if TYPE_CHECKING:
    from ai_assistant.core.protocols import AssistantEngine
    from ai_assistant.testing import FakeIdentityStore, FakePermissionTableStore

#: The contract limit each subject is built at: room for the listing of a few kinds, and
#: small enough that a few dozen rows are past it.
TABLES_LIMIT: Final = 4096

#: The tools each subject declares: the calls on running work the engine always attaches,
#: each one kind, and ``text``, whose kinds are a target place's sorts (ADR-0418 §4:8).
DECLARED: Final = (*MATTER_CALLS, TEXT_CALL)

#: A second person the identity store holds, so a row may name someone but the owner.
GUEST: Final = "person:guest"

#: Two kinds :data:`DECLARED` names, and one no declaration names.
REPLY: Final = CallKind(capability="send_text", name="reply")
TO_CONTACT: Final = CallKind(capability="send_text", name="to_contact")
UNDECLARED: Final = CallKind(capability="send_email", name=SOLE_KIND)

#: The starting tables the suite writes into the store: anyone, and normal.
STARTING: Final = (
    StartingTable(
        kind=REPLY, default_threshold=Sureness.WEAK, unknown_may=True, audience=Viewers.no_one()
    ),
    StartingTable(
        kind=TO_CONTACT,
        default_threshold=Sureness.NORMAL,
        unknown_may=False,
        audience=Viewers.no_one(),
    ),
)


@dataclass(frozen=True, slots=True)
class PermissionTablesSubject:
    """An engine and the stores it answers from, seeded from the test process.

    Attributes:
        engine: The subject under test.
        tables: The store its five members read and write.
        identities: The identity store the speakers are read from, holding :data:`GUEST`.
    """

    engine: AssistantEngine
    tables: FakePermissionTableStore
    identities: FakeIdentityStore


async def _started(subject: PermissionTablesSubject) -> None:
    """Write :data:`STARTING` into the subject's store, as a hub's start would."""
    await subject.tables.write_starting_tables(STARTING)


class PermissionTablesContract:
    """The five members through the engine, the fake and the wire client alike."""

    @pytest.fixture
    def permission_tables_subject(self) -> PermissionTablesSubject:
        """Override with an implementation over an empty store, :data:`DECLARED` and an
        identity store holding :data:`GUEST`, built at :data:`TABLES_LIMIT`."""
        raise NotImplementedError

    @pytest.fixture
    def permission_tables_storeless(self) -> AssistantEngine:
        """Override with an implementation handed no table store, but :data:`DECLARED`."""
        raise NotImplementedError

    # --- the listing (§9:2) ----------------------------------------------------

    async def test_a_hub_holding_no_kind_lists_none(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        assert await permission_tables_subject.engine.permission_tables() == ()

    async def test_every_held_kinds_table_is_listed_as_the_store_holds_it(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        subject = permission_tables_subject
        await _started(subject)

        listed = await subject.engine.permission_tables()

        assert listed == await subject.tables.tables()
        assert [one.kind for one in listed] == [REPLY, TO_CONTACT]
        reply = listed[0]
        assert isinstance(reply, KindTable)
        assert {one.subject for one in reply.rows} == {ANY_KNOWN_SPEAKER, UNKNOWN}

    async def test_a_tables_listing_past_the_limit_is_refused_whole(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        """§9:2: never truncated; refused with ``OversizedValueError``."""
        subject = permission_tables_subject
        await subject.tables.write_starting_tables(
            [
                StartingTable(
                    kind=CallKind(capability=f"capability_{number}", name=SOLE_KIND),
                    default_threshold=Sureness.WEAK,
                    unknown_may=True,
                    audience=Viewers.no_one(),
                )
                for number in range(40)
            ]
        )

        with pytest.raises(OversizedValueError):
            await subject.engine.permission_tables()

    async def test_a_store_fault_on_the_listing_is_raised(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        subject = permission_tables_subject
        subject.tables.fail_next()

        with pytest.raises(PermissionTableStoreError):
            await subject.engine.permission_tables()

    async def test_a_storeless_hub_raises_the_stores_error(
        self, permission_tables_storeless: AssistantEngine
    ) -> None:
        with pytest.raises(PermissionTableStoreError):
            await permission_tables_storeless.permission_tables()
        with pytest.raises(PermissionTableStoreError):
            await permission_tables_storeless.add_row(kind=REPLY, speaker=OWNER_PERSON_ID)

    # --- the four changes (§9:3) ---------------------------------------------------

    async def test_a_row_is_added_by_the_owner_at_the_default_rows_threshold(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        subject = permission_tables_subject
        await _started(subject)

        change = await subject.engine.add_row(kind=TO_CONTACT, speaker=GUEST)

        assert change.kind is RowChangeKind.CHANGED
        (row,) = change.made
        assert (row.kind, row.subject, row.threshold, row.made_by) == (
            TO_CONTACT,
            GUEST,
            Sureness.NORMAL,
            OWNER_PERSON_ID,
        )
        assert await subject.tables.row(row.id) == row

    async def test_a_row_that_stands_is_not_added_again(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        subject = permission_tables_subject
        await _started(subject)
        await subject.engine.add_row(kind=REPLY, speaker=OWNER_PERSON_ID)

        again = await subject.engine.add_row(kind=REPLY, speaker=OWNER_PERSON_ID)

        assert again.kind is RowChangeKind.UNCHANGED

    async def test_a_rows_threshold_is_set_by_replacing_it(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        """§9:3, §3:5, §2:7: the standing row removed and a new one made, by the owner."""
        subject = permission_tables_subject
        await _started(subject)
        added = await subject.engine.add_row(kind=REPLY, speaker=OWNER_PERSON_ID)

        change = await subject.engine.set_row_threshold(
            kind=REPLY, speaker=OWNER_PERSON_ID, threshold=Sureness.CONFIRMED
        )

        assert change.kind is RowChangeKind.CHANGED
        (removed,) = change.removed
        (made,) = change.made
        assert removed.id == added.made[0].id
        assert (removed.removed_by, made.threshold, made.made_by) == (
            OWNER_PERSON_ID,
            Sureness.CONFIRMED,
            OWNER_PERSON_ID,
        )

    async def test_a_row_is_removed_by_the_owner_and_kept(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        subject = permission_tables_subject
        await _started(subject)
        added = await subject.engine.add_row(kind=REPLY, speaker=GUEST)

        change = await subject.engine.remove_row(kind=REPLY, speaker=GUEST)

        assert change.kind is RowChangeKind.CHANGED
        (removed,) = change.removed
        assert removed.removed_by == OWNER_PERSON_ID
        kept = await subject.tables.row(added.made[0].id)
        assert kept is not None
        assert not kept.standing

    async def test_a_removal_of_no_row_is_the_stores_refusal(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        subject = permission_tables_subject
        await _started(subject)

        change = await subject.engine.remove_row(kind=REPLY, speaker=GUEST)

        assert (change.kind, change.refusal) == (RowChangeKind.REFUSED, RowRefusal.NO_SUCH_ROW)

    async def test_a_kinds_default_rows_are_set_together(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        subject = permission_tables_subject
        await _started(subject)

        change = await subject.engine.set_default_rows(
            kind=REPLY, default_threshold=Sureness.NORMAL, unknown_may=False
        )

        assert change.kind is RowChangeKind.CHANGED
        table = await subject.tables.table(REPLY)
        assert table is not None
        assert {(one.subject, one.threshold) for one in table.rows} == {
            (ANY_KNOWN_SPEAKER, Sureness.NORMAL)
        }

    async def test_a_default_row_stricter_than_unknowns_is_refused(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        subject = permission_tables_subject
        await _started(subject)

        change = await subject.engine.set_default_rows(
            kind=REPLY, default_threshold=Sureness.NORMAL, unknown_may=True
        )

        assert (change.kind, change.refusal) == (
            RowChangeKind.REFUSED,
            RowRefusal.STRICTER_THAN_UNKNOWNS,
        )

    # --- the refusals, in §9:3's order ---------------------------------------------

    async def test_a_kind_no_declaration_names_is_refused_first(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        """§9:3: ``unknown_kind`` before ``unknown_speaker``, writing nothing."""
        subject = permission_tables_subject
        await subject.tables.write_starting_tables(
            [
                StartingTable(
                    kind=UNDECLARED,
                    default_threshold=Sureness.WEAK,
                    unknown_may=True,
                    audience=Viewers.no_one(),
                )
            ]
        )
        before = await subject.tables.history(UNDECLARED)

        for change in (
            await subject.engine.add_row(kind=UNDECLARED, speaker="person:nobody"),
            await subject.engine.set_row_threshold(
                kind=UNDECLARED, speaker="person:nobody", threshold=Sureness.NORMAL
            ),
            await subject.engine.remove_row(kind=UNDECLARED, speaker="person:nobody"),
            await subject.engine.set_default_rows(
                kind=UNDECLARED, default_threshold=None, unknown_may=False
            ),
        ):
            assert (change.kind, change.refusal) == (
                RowChangeKind.REFUSED,
                RowRefusal.UNKNOWN_KIND,
            )
        assert await subject.tables.history(UNDECLARED) == before

    async def test_a_speaker_the_identity_store_holds_no_identity_for_is_refused(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        subject = permission_tables_subject
        await _started(subject)

        for change in (
            await subject.engine.add_row(kind=REPLY, speaker="person:nobody"),
            await subject.engine.set_row_threshold(
                kind=REPLY, speaker="entity:nothing", threshold=Sureness.NORMAL
            ),
            await subject.engine.remove_row(kind=REPLY, speaker="person:nobody"),
        ):
            assert (change.kind, change.refusal) == (
                RowChangeKind.REFUSED,
                RowRefusal.UNKNOWN_SPEAKER,
            )
        table = await subject.tables.table(REPLY)
        assert table is not None
        assert {one.subject for one in table.rows} == {ANY_KNOWN_SPEAKER, UNKNOWN}

    async def test_a_held_kind_the_store_does_not_hold_is_the_stores_refusal(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        """A declared kind the hub has not yet written: the store's ``kind_not_held``."""
        subject = permission_tables_subject

        change = await subject.engine.add_row(kind=REPLY, speaker=OWNER_PERSON_ID)

        assert (change.kind, change.refusal) == (RowChangeKind.REFUSED, RowRefusal.KIND_NOT_HELD)

    @pytest.mark.parametrize("speaker", [HUB_ENTITY_ID, COMMON_PROVIDERS_GROUP_ID])
    async def test_the_hub_or_a_group_is_no_rows_speaker(
        self, permission_tables_subject: PermissionTablesSubject, speaker: str
    ) -> None:
        """§2:4: held identities, refused by the store as no row's speaker."""
        subject = permission_tables_subject
        await _started(subject)

        change = await subject.engine.add_row(kind=REPLY, speaker=speaker)

        assert (change.kind, change.refusal) == (
            RowChangeKind.REFUSED,
            RowRefusal.NOT_A_ROWS_SPEAKER,
        )

    async def test_a_padded_speaker_names_the_speaker(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        subject = permission_tables_subject
        await _started(subject)

        change = await subject.engine.add_row(kind=REPLY, speaker=f"  {GUEST} ")

        assert change.made[0].subject == GUEST

    # --- arguments refused before any I/O ------------------------------------------

    @pytest.mark.parametrize("speaker", ["", "   ", "guest", "nobody:x"])
    async def test_a_speaker_not_of_the_scheme_is_refused(
        self, permission_tables_subject: PermissionTablesSubject, speaker: str
    ) -> None:
        subject = permission_tables_subject
        subject.tables.fail_next()  # any read would raise the store's error instead

        with pytest.raises(ValueError, match="speaker"):
            await subject.engine.add_row(kind=REPLY, speaker=speaker)

    @pytest.mark.parametrize("threshold", [Sureness.NONE, Sureness.STRONG, "high"])
    async def test_a_threshold_a_row_cannot_hold_is_refused(
        self, permission_tables_subject: PermissionTablesSubject, threshold: object
    ) -> None:
        subject = permission_tables_subject
        subject.tables.fail_next()

        with pytest.raises(ValueError, match="threshold"):
            await subject.engine.set_row_threshold(
                kind=REPLY,
                speaker=OWNER_PERSON_ID,
                threshold=threshold,  # type: ignore[arg-type]  # the refusal is the subject
            )
        with pytest.raises(ValueError, match="default_threshold"):
            await subject.engine.set_default_rows(
                kind=REPLY,
                default_threshold=threshold,  # type: ignore[arg-type]  # the refusal is the subject
                unknown_may=False,
            )

    async def test_a_kind_that_is_not_one_is_refused(
        self, permission_tables_subject: PermissionTablesSubject
    ) -> None:
        subject = permission_tables_subject
        subject.tables.fail_next()

        with pytest.raises(ValueError, match="kind"):
            await subject.engine.add_row(
                kind="send_text/reply",  # type: ignore[arg-type]  # the refusal is the subject
                speaker=OWNER_PERSON_ID,
            )
