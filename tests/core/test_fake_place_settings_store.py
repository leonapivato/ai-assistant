"""The canonical FakePlaceSettingsStore passes the shared conformance suite (ADR-0393 §3:1).

This is what lets the lanes that read and set a place's start level (ADR-0393 §3:6) trust
``ai_assistant.testing.FakePlaceSettingsStore`` as a stand-in for the store in
``permissions/``: it is held to the same contract. Below the binding, what only the fake
has: the fault it can be told to raise, which changes nothing (§3:5).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from place_settings_store_contract import (
    CHAT,
    LINE,
    PlaceSettingsStoreContract,
    PlaceSettingsStoreFactory,
)

from ai_assistant.core.errors import PlaceSettingsStoreError
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    PeopleSet,
    PlaceSettings,
    Viewers,
    converted_viewers,
)
from ai_assistant.testing import FakePlaceSettingsStore

if TYPE_CHECKING:
    from ai_assistant.core.protocols import PlaceSettingsStore

pytestmark = pytest.mark.anyio


class TestFakePlaceSettingsStoreContract(PlaceSettingsStoreContract):
    """Runs FakePlaceSettingsStore through the shared PlaceSettingsStore suite."""

    @pytest.fixture
    def store(self) -> PlaceSettingsStore:
        # Built here rather than through ``factory``: the triad check evaluates the
        # subject fixture with nothing but ``self``, so it sees the fake itself
        # (tests/core/test_protocol_triad.py, ``_fixture_value``).
        return FakePlaceSettingsStore()

    @pytest.fixture
    def factory(self) -> PlaceSettingsStoreFactory:
        return FakePlaceSettingsStore


async def test_an_arranged_fault_fails_the_next_member_and_changes_nothing() -> None:
    store = FakePlaceSettingsStore()
    standing = await store.set_starting_viewers(CHAT, converted_viewers(PeopleSet.anyone()))

    for call in (
        lambda: store.settings(CHAT),
        lambda: store.set_starting_viewers(CHAT, converted_viewers(PeopleSet.owner())),
        lambda: store.set_starting_viewers(LINE, converted_viewers(PeopleSet.owner())),
        store.export,
    ):
        store.fail_next()
        with pytest.raises(PlaceSettingsStoreError, match="told to fail"):
            await call()

    assert await store.export() == (standing,)


async def test_a_malformed_argument_is_refused_before_an_arranged_fault() -> None:
    """A ``ValueError`` comes first, and leaves the arranged fault for the next member."""
    store = FakePlaceSettingsStore()
    store.fail_next()

    with pytest.raises(ValueError, match="place"):
        await store.settings("no-separator")
    with pytest.raises(PlaceSettingsStoreError, match="told to fail"):
        await store.export()


async def test_a_standing_audience_stands_through_every_later_write() -> None:
    """ADR-0417 §6, ADR-0420 §8:1: starting viewers are written, the audience as it was.

    Whether they cover it is the writer's to judge, with the carrier and each group
    resolved (ADR-0420 §2:2, §8:4), which the record cannot know (the review's finding on
    tree ``313475879153``)."""
    store = FakePlaceSettingsStore()
    owner = Viewers.named((OWNER_PERSON_ID,))
    store._settings[CHAT] = PlaceSettings(place=CHAT, starting_viewers=owner, audience=owner)

    widened = await store.set_starting_viewers(CHAT, Viewers.anyone())
    narrowed = await store.set_starting_viewers(CHAT, Viewers.no_one())

    assert widened.audience == narrowed.audience == owner
    assert await store.settings(CHAT) == narrowed
