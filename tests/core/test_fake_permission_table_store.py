"""The canonical FakePermissionTableStore passes the shared conformance suite (ADR-0418 §3:11).

This is what lets the lanes that write starting tables, run the row commands and read a
kind's rows in the check trust ``ai_assistant.testing.FakePermissionTableStore`` as a
stand-in for the store in ``permissions/``: it is held to the same contract. Below the
binding, what only the fake has: the fault it can be told to raise, and the identifiers an
injected ``new_id`` mints.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

import pytest
from permission_table_store_contract import (
    EMAIL,
    EMAIL_START,
    SEARCH_START,
    SOMEONE,
    PermissionTableStoreContract,
    PermissionTableStoreFactory,
    changed,
    ticking,
)

from ai_assistant.core.errors import PermissionTableStoreError
from ai_assistant.core.types import OWNER_PERSON_ID, Sureness, Viewers
from ai_assistant.testing import FakePermissionTableStore

if TYPE_CHECKING:
    from collections.abc import Callable

    from ai_assistant.core.protocols import PermissionTableStore

pytestmark = pytest.mark.anyio


class TestFakePermissionTableStoreContract(PermissionTableStoreContract):
    """Runs FakePermissionTableStore through the shared PermissionTableStore suite."""

    @pytest.fixture
    def store(self) -> PermissionTableStore:
        # Built here rather than through ``factory``: the triad check evaluates the
        # subject fixture with nothing but ``self``, so it sees the fake itself
        # (tests/core/test_protocol_triad.py, ``_fixture_value``).
        return FakePermissionTableStore(now=ticking())

    @pytest.fixture
    def factory(self) -> PermissionTableStoreFactory:
        def build(*, now: Callable[[], datetime]) -> PermissionTableStore:
            return FakePermissionTableStore(now=now)

        return build


async def test_an_arranged_fault_fails_the_next_member_and_touches_nothing() -> None:
    store = FakePermissionTableStore(now=ticking())
    await store.write_starting_tables([EMAIL_START])
    (row,) = changed(await store.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID)).made
    before = await store.tables()

    for member in (
        store.tables,
        lambda: store.table(EMAIL),
        lambda: store.row(row.id),
        lambda: store.history(EMAIL),
        lambda: store.write_starting_tables([SEARCH_START]),
        lambda: store.add_row(EMAIL, OWNER_PERSON_ID, by=OWNER_PERSON_ID),
        lambda: store.set_threshold(EMAIL, SOMEONE, Sureness.WEAK, by=OWNER_PERSON_ID),
        lambda: store.remove_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID),
        lambda: store.set_default_rows(EMAIL, None, unknown_may=False, by=OWNER_PERSON_ID),
        lambda: store.audience_history(EMAIL),
        lambda: store.set_audience(EMAIL, Viewers.anyone(), by=OWNER_PERSON_ID),
    ):
        store.fail_next()
        with pytest.raises(PermissionTableStoreError, match="told to fail"):
            await member()

    assert await store.tables() == before
    assert len(await store.audience_history(EMAIL)) == 1


async def test_an_identifier_a_held_row_carries_is_never_minted_again() -> None:
    store = FakePermissionTableStore(now=ticking(), new_id=lambda: "row:one")
    await store.write_starting_tables([EMAIL_START])
    history = await store.history(EMAIL)

    with pytest.raises(PermissionTableStoreError, match="already carries"):
        await store.add_row(EMAIL, SOMEONE, by=OWNER_PERSON_ID)
    with pytest.raises(PermissionTableStoreError, match="already carries"):
        await store.write_starting_tables([SEARCH_START])

    assert await store.history(EMAIL) == history
    assert [one.kind for one in await store.tables()] == [EMAIL]


@pytest.mark.parametrize("minted", ["", "  ", 7])
async def test_a_minted_identifier_that_is_not_one_is_a_store_fault(minted: object) -> None:
    store = FakePermissionTableStore(now=ticking(), new_id=lambda: minted)  # type: ignore[arg-type, return-value]  # the malformed factory under test

    with pytest.raises(PermissionTableStoreError, match="not one"):
        await store.write_starting_tables([EMAIL_START])

    assert await store.tables() == ()


async def test_a_clock_reading_that_is_not_an_aware_instant_is_a_store_fault() -> None:
    store = FakePermissionTableStore(now=lambda: datetime(2026, 12, 6))  # noqa: DTZ001  # the naive reading under test

    with pytest.raises(PermissionTableStoreError, match="clock"):
        await store.write_starting_tables([EMAIL_START])

    assert await store.tables() == ()


async def test_an_audience_whose_clock_reading_is_not_an_aware_instant_writes_nothing() -> None:
    readings = iter([ticking()(), datetime(2026, 12, 6)])  # noqa: DTZ001  # the naive reading under test
    store = FakePermissionTableStore(now=lambda: next(readings))
    await store.write_starting_tables([EMAIL_START])
    before = await store.audience_history(EMAIL)

    with pytest.raises(PermissionTableStoreError, match="clock"):
        await store.set_audience(EMAIL, Viewers.anyone(), by=OWNER_PERSON_ID)

    assert await store.audience_history(EMAIL) == before
