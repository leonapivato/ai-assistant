"""Shared conformance suite for the PlaceSettingsStore Protocol (ADR-0393 §3:1).

Every ``PlaceSettingsStore`` implementation must pass this suite (CONTRIBUTING, "Protocol
conformance suites"). A concrete test subclasses :class:`PlaceSettingsStoreContract` and
supplies one fixture, ``factory``, which builds an empty subject.

The cases follow the contract: a store that starts empty, in which a place with no record
reads as none (§3:2); a record holding its place and its start level alone, for each kind
of place and each level a write may carry (§2:3, §3:1); a second write replacing the
level and keeping one record per place; a place matched exactly; every record carried by
the export, each once, ordered by place string; concurrent writes for one place leaving
one record; and a level §2:3 refuses, one built round validation, or a place string that
is not one, refused before anything is read, a standing record untouched. What only one
implementation owes — a persistent store's file, what survives its reopening, its schema
label, a backend fault; the fake's arranged fault — is that implementation's own test.

Named ``*_contract`` (not ``test_*``) so pytest collects it only via a ``Test``-prefixed
subclass.
"""

from __future__ import annotations

import asyncio
from typing import Final, Protocol

import pytest

from ai_assistant.core.protocols import PlaceSettingsStore
from ai_assistant.core.types import (
    ANYONE_GROUP_ID,
    OWNER_PERSON_ID,
    PeopleSet,
    PeopleSetKind,
    PlaceSettings,
)

pytestmark = pytest.mark.anyio

#: A conversation of the hub chat, by its id.
CHAT: Final = "conversation:chat-1"
#: The line's chat.
LINE: Final = "telegram:conn-bot/424242"
#: The schedule and the approvals, each as its one place.
SCHEDULE: Final = "task_scheduler:schedule"
APPROVALS: Final = "approvals:approvals"
#: An account connection, by its reference.
MAIL: Final = "account:conn-mail"
#: A channel no kind declares, such as an informational event's.
EVENT: Final = "informational_event:doorbell"

#: One place of each kind ADR-0393 §3's table names.
EVERY_PLACE: Final = (CHAT, LINE, SCHEDULE, APPROVALS, MAIL, EVENT)

#: The three levels a write may carry in this milestone (ADR-0393 §2:3).
WRITABLE: Final = (PeopleSet.anyone(), PeopleSet.owner(), PeopleSet.no_one())

#: Levels §2:3 refuses: a group, another person, the owner beside another.
REFUSED: Final = (
    PeopleSet.named(groups=("group:household",)),
    PeopleSet.named(people=("person:sam",)),
    PeopleSet.named(people=(OWNER_PERSON_ID, "person:sam")),
    PeopleSet.named(people=(OWNER_PERSON_ID,), groups=("group:household",)),
)

#: Strings that are not place strings.
NOT_PLACES: Final = (
    "",
    "   ",
    "conversation",
    ":chat-1",
    "conversation:",
    "conversation:  ",
    " conversation:chat-1",
    "conversation:chat-1 ",
    "conversation : chat-1",
)


class PlaceSettingsStoreFactory(Protocol):
    """Builds an empty subject."""

    def __call__(self) -> PlaceSettingsStore: ...


def _level_name(level: PeopleSet) -> str:
    if level.is_anyone:
        return "anyone"
    return "no-one" if level.is_no_one else "owner"


class PlaceSettingsStoreContract:
    """Behaviour every PlaceSettingsStore implementation must exhibit."""

    @pytest.fixture
    def factory(self) -> PlaceSettingsStoreFactory:
        """Build an empty subject. Overridden per implementation."""
        raise NotImplementedError

    @pytest.fixture
    def store(self, factory: PlaceSettingsStoreFactory) -> PlaceSettingsStore:
        """An empty subject."""
        return factory()

    def test_it_satisfies_the_protocol(self, store: PlaceSettingsStore) -> None:
        assert isinstance(store, PlaceSettingsStore)

    # --- a place with no record (ADR-0393 §3:2) ----------------------------------------

    async def test_it_starts_empty_and_a_place_with_no_record_reads_as_none(
        self, store: PlaceSettingsStore
    ) -> None:
        for place in EVERY_PLACE:
            assert await store.settings(place) is None
        assert await store.export() == ()

    # --- a write (§3:1) ----------------------------------------------------------------

    @pytest.mark.parametrize("level", WRITABLE, ids=_level_name)
    @pytest.mark.parametrize("place", EVERY_PLACE)
    async def test_a_record_holds_its_place_and_its_start_level(
        self, store: PlaceSettingsStore, place: str, level: PeopleSet
    ) -> None:
        written = await store.set_start_level(place, level)

        assert written == PlaceSettings(place=place, start_level=level)
        assert await store.settings(place) == written
        assert await store.export() == (written,)

    async def test_a_second_write_replaces_the_level_and_keeps_one_record(
        self, store: PlaceSettingsStore
    ) -> None:
        await store.set_start_level(CHAT, PeopleSet.anyone())

        again = await store.set_start_level(CHAT, PeopleSet.owner())

        assert again == PlaceSettings(place=CHAT, start_level=PeopleSet.owner())
        assert await store.settings(CHAT) == again
        assert await store.export() == (again,)

    async def test_a_repeated_write_of_one_level_keeps_one_record(
        self, store: PlaceSettingsStore
    ) -> None:
        first = await store.set_start_level(LINE, PeopleSet.anyone())
        again = await store.set_start_level(LINE, PeopleSet.anyone())

        assert again == first
        assert await store.export() == (first,)

    async def test_a_record_names_only_its_own_place(self, store: PlaceSettingsStore) -> None:
        await store.set_start_level(MAIL, PeopleSet.anyone())

        for place in EVERY_PLACE:
            if place != MAIL:
                assert await store.settings(place) is None

    async def test_a_place_is_matched_exactly(self, store: PlaceSettingsStore) -> None:
        await store.set_start_level(CHAT, PeopleSet.anyone())

        for other in ("conversation:Chat-1", "conversation:chat-10", "conversation:chat-"):
            assert await store.settings(other) is None

    async def test_the_export_carries_every_record_once_ordered_by_place(
        self, store: PlaceSettingsStore
    ) -> None:
        for place in reversed(EVERY_PLACE):
            await store.set_start_level(place, PeopleSet.anyone())
        await store.set_start_level(LINE, PeopleSet.owner())

        exported = await store.export()

        assert [one.place for one in exported] == sorted(EVERY_PLACE)
        assert {one.place: one.start_level for one in exported} == {
            place: PeopleSet.owner() if place == LINE else PeopleSet.anyone()
            for place in EVERY_PLACE
        }

    async def test_the_export_orders_places_by_code_point(self, store: PlaceSettingsStore) -> None:
        places = ("conversation:b", "conversation:B", "conversation:é", "conversation:a-1")
        for place in places:
            await store.set_start_level(place, PeopleSet.owner())

        assert [one.place for one in await store.export()] == sorted(places)

    async def test_concurrent_writes_for_one_place_leave_one_record(
        self, store: PlaceSettingsStore
    ) -> None:
        levels = [WRITABLE[number % len(WRITABLE)] for number in range(9)]

        written = await asyncio.gather(*(store.set_start_level(CHAT, one) for one in levels))

        exported = await store.export()
        assert len(exported) == 1
        assert exported[0] in written
        assert await store.settings(CHAT) == exported[0]

    # --- what is refused before anything is read (§2:3, §3:1) --------------------------

    @pytest.mark.parametrize(
        "level", REFUSED, ids=["group", "person", "owner-and-person", "owner-and-group"]
    )
    async def test_a_level_section_2_3_refuses_is_a_value_error_and_writes_nothing(
        self, store: PlaceSettingsStore, level: PeopleSet
    ) -> None:
        standing = await store.set_start_level(CHAT, PeopleSet.owner())

        with pytest.raises(ValueError, match="ADR-0393 §2:3"):
            await store.set_start_level(CHAT, level)
        with pytest.raises(ValueError, match="ADR-0393 §2:3"):
            await store.set_start_level(LINE, level)

        assert await store.export() == (standing,)

    @pytest.mark.parametrize(
        "level",
        [
            PeopleSet.model_construct(kind=PeopleSetKind.ANYONE, people=("person:sam",), groups=()),
            PeopleSet.model_construct(
                kind=PeopleSetKind.NAMED, people=[OWNER_PERSON_ID], groups=()
            ),
            PeopleSet.model_construct(kind="anyone", people=(), groups=()),
            PeopleSet.model_construct(kind=PeopleSetKind.NAMED, groups=(ANYONE_GROUP_ID,)),
            PeopleSet.owner().model_copy(update={"people": ("person:sam",)}),
        ],
        ids=["anyone-naming", "list", "bare-kind", "anyone-group", "copied"],
    )
    async def test_a_level_built_round_validation_is_a_value_error(
        self, store: PlaceSettingsStore, level: PeopleSet
    ) -> None:
        with pytest.raises(ValueError, match="ADR-0393 §2:3"):
            await store.set_start_level(CHAT, level)

        assert await store.export() == ()

    @pytest.mark.parametrize(
        "level", ["anyone", None, 7, OWNER_PERSON_ID, ("person:owner",)], ids=repr
    )
    async def test_a_level_that_is_not_a_people_set_is_a_value_error(
        self, store: PlaceSettingsStore, level: object
    ) -> None:
        with pytest.raises(ValueError, match="ADR-0393 §2:3"):
            await store.set_start_level(CHAT, level)  # type: ignore[arg-type]  # the malformed level under test

        assert await store.export() == ()

    @pytest.mark.parametrize("place", [*NOT_PLACES, None, 7, ("conversation", "chat-1")], ids=repr)
    async def test_a_place_that_is_not_a_place_string_is_a_value_error(
        self, store: PlaceSettingsStore, place: object
    ) -> None:
        with pytest.raises(ValueError, match="place"):
            await store.settings(place)  # type: ignore[arg-type]  # the malformed place under test
        with pytest.raises(ValueError, match="place"):
            await store.set_start_level(place, PeopleSet.anyone())  # type: ignore[arg-type]  # the malformed place under test

        assert await store.export() == ()

    async def test_a_str_subclass_is_not_a_place_string(self, store: PlaceSettingsStore) -> None:
        class Place(str):
            __slots__ = ()

        with pytest.raises(ValueError, match="place"):
            await store.set_start_level(Place(CHAT), PeopleSet.anyone())

        assert await store.export() == ()
