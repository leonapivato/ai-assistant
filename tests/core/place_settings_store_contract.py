"""Shared conformance suite for the PlaceSettingsStore Protocol (ADR-0393 §3:1).

Every ``PlaceSettingsStore`` implementation must pass this suite (CONTRIBUTING, "Protocol
conformance suites"). A concrete test subclasses :class:`PlaceSettingsStoreContract` and
supplies one fixture, ``factory``, which builds an empty subject.

The cases follow the contract: a store that starts empty, in which a place with no record
reads as none (§3:2); a record holding its place and its starting viewers alone, for each
kind of place and each value a write may carry (ADR-0417 §10); a second write replacing
the value and keeping one record per place; an audience set beside the starting viewers,
inside them, and each write leaving the other's value as it stood (ADR-0420 §8:1,
ADR-0414 §7:2); a place matched exactly; every record carried by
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
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    PeopleSet,
    PlaceSettings,
    Viewers,
    ViewersKind,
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

ANYONE: Final = Viewers.anyone()
OWNER: Final = Viewers.named((OWNER_PERSON_ID,))

#: The three starting viewers the built start levels convert to (ADR-0417 §8:4).
WRITABLE: Final = (ANYONE, OWNER, Viewers.no_one())

#: Viewers ADR-0417 §10:2 refuses: another person, the owner beside another.
REFUSED: Final = (
    Viewers.named(("person:sam",)),
    Viewers.named((OWNER_PERSON_ID, "person:sam")),
    Viewers.named(("person:sam", "group:household")),
)

#: Viewers ADR-0417 §10:1 admits beyond the built three: an entity, a group.
ADMITTED: Final = (
    Viewers.named((OWNER_PERSON_ID, HUB_ENTITY_ID)),
    Viewers.named((OWNER_PERSON_ID, "group:household")),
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


def _level_name(level: Viewers) -> str:
    if level.is_anyone:
        return "anyone"
    return "owner" if level.names else "no-one"


def _settings(place: str, viewers: Viewers) -> PlaceSettings:
    """A place's settings as a write of ``viewers`` leaves them: no audience set."""
    return PlaceSettings(place=place, starting_viewers=viewers, audience=None)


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
        self, store: PlaceSettingsStore, place: str, level: Viewers
    ) -> None:
        written = await store.set_starting_viewers(place, level)

        assert written == _settings(place, level)
        assert written.audience is None, "no write of this build sets an audience (§8:4)"
        assert await store.settings(place) == written
        assert await store.export() == (written,)

    async def test_a_second_write_replaces_the_level_and_keeps_one_record(
        self, store: PlaceSettingsStore
    ) -> None:
        await store.set_starting_viewers(CHAT, ANYONE)

        again = await store.set_starting_viewers(CHAT, OWNER)

        assert again == _settings(CHAT, OWNER)
        assert again.start_level == PeopleSet.owner(), "the built level derives (§9:2)"
        assert await store.settings(CHAT) == again
        assert await store.export() == (again,)

    async def test_a_repeated_write_of_one_level_keeps_one_record(
        self, store: PlaceSettingsStore
    ) -> None:
        first = await store.set_starting_viewers(LINE, ANYONE)
        again = await store.set_starting_viewers(LINE, ANYONE)

        assert again == first
        assert await store.export() == (first,)

    async def test_a_record_names_only_its_own_place(self, store: PlaceSettingsStore) -> None:
        await store.set_starting_viewers(MAIL, ANYONE)

        for place in EVERY_PLACE:
            if place != MAIL:
                assert await store.settings(place) is None

    async def test_a_place_is_matched_exactly(self, store: PlaceSettingsStore) -> None:
        await store.set_starting_viewers(CHAT, ANYONE)

        for other in ("conversation:Chat-1", "conversation:chat-10", "conversation:chat-"):
            assert await store.settings(other) is None

    async def test_the_export_carries_every_record_once_ordered_by_place(
        self, store: PlaceSettingsStore
    ) -> None:
        for place in reversed(EVERY_PLACE):
            await store.set_starting_viewers(place, ANYONE)
        await store.set_starting_viewers(LINE, OWNER)

        exported = await store.export()

        assert [one.place for one in exported] == sorted(EVERY_PLACE)
        assert {one.place: one.start_level for one in exported} == {
            place: PeopleSet.owner() if place == LINE else PeopleSet.anyone()
            for place in EVERY_PLACE
        }

    async def test_the_export_orders_places_by_code_point(self, store: PlaceSettingsStore) -> None:
        places = ("conversation:b", "conversation:B", "conversation:é", "conversation:a-1")
        for place in places:
            await store.set_starting_viewers(place, OWNER)

        assert [one.place for one in await store.export()] == sorted(places)

    async def test_concurrent_writes_for_one_place_leave_one_record(
        self, store: PlaceSettingsStore
    ) -> None:
        levels = [WRITABLE[number % len(WRITABLE)] for number in range(9)]

        written = await asyncio.gather(*(store.set_starting_viewers(CHAT, one) for one in levels))

        exported = await store.export()
        assert len(exported) == 1
        assert exported[0] in written
        assert await store.settings(CHAT) == exported[0]

    # --- what is refused before anything is read (§2:3, §3:1) --------------------------

    @pytest.mark.parametrize("level", REFUSED, ids=["person", "owner-and-person", "person-group"])
    async def test_viewers_section_10_2_refuses_are_a_value_error_and_write_nothing(
        self, store: PlaceSettingsStore, level: Viewers
    ) -> None:
        standing = await store.set_starting_viewers(CHAT, OWNER)

        with pytest.raises(ValueError, match="ADR-0417 §10:2"):
            await store.set_starting_viewers(CHAT, level)
        with pytest.raises(ValueError, match="ADR-0417 §10:2"):
            await store.set_starting_viewers(LINE, level)

        assert await store.export() == (standing,)

    @pytest.mark.parametrize("level", ADMITTED, ids=["entity", "group"])
    async def test_viewers_naming_an_entity_or_a_group_are_stored(
        self, store: PlaceSettingsStore, level: Viewers
    ) -> None:
        """ADR-0417 §10:1: a writer of viewers admits any entity and any group."""
        written = await store.set_starting_viewers(CHAT, level)

        assert written == _settings(CHAT, level)
        assert await store.settings(CHAT) == written
        assert written.start_level == PeopleSet.owner(), "the built level leaves both out"

    @pytest.mark.parametrize(
        "level",
        [
            Viewers.model_construct(kind=ViewersKind.ANYONE, names=("person:sam",)),
            Viewers.model_construct(kind=ViewersKind.NAMED, names=[OWNER_PERSON_ID]),
            Viewers.model_construct(kind="anyone", names=()),
            Viewers.model_construct(kind=ViewersKind.NAMED, names=(ANYONE_GROUP_ID,)),
            OWNER.model_copy(update={"names": ("person:sam",)}),
        ],
        ids=["anyone-naming", "list", "bare-kind", "anyone-group", "copied"],
    )
    async def test_viewers_built_round_validation_are_a_value_error(
        self, store: PlaceSettingsStore, level: Viewers
    ) -> None:
        with pytest.raises(ValueError, match="ADR-0417 §10:2"):
            await store.set_starting_viewers(CHAT, level)

        assert await store.export() == ()

    @pytest.mark.parametrize(
        "level",
        ["anyone", None, 7, OWNER_PERSON_ID, ("person:owner",), PeopleSet.owner()],
        ids=repr,
    )
    async def test_a_value_that_is_not_viewers_is_a_value_error(
        self, store: PlaceSettingsStore, level: object
    ) -> None:
        with pytest.raises(ValueError, match="ADR-0417 §10:2"):
            await store.set_starting_viewers(CHAT, level)  # type: ignore[arg-type]  # the malformed value under test

        assert await store.export() == ()

    @pytest.mark.parametrize("place", [*NOT_PLACES, None, 7, ("conversation", "chat-1")], ids=repr)
    async def test_a_place_that_is_not_a_place_string_is_a_value_error(
        self, store: PlaceSettingsStore, place: object
    ) -> None:
        with pytest.raises(ValueError, match="place"):
            await store.settings(place)  # type: ignore[arg-type]  # the malformed place under test
        with pytest.raises(ValueError, match="place"):
            await store.set_starting_viewers(place, ANYONE)  # type: ignore[arg-type]  # the malformed place under test

        assert await store.export() == ()

    async def test_a_str_subclass_is_not_a_place_string(self, store: PlaceSettingsStore) -> None:
        class Place(str):
            __slots__ = ()

        with pytest.raises(ValueError, match="place"):
            await store.set_starting_viewers(Place(CHAT), ANYONE)

        assert await store.export() == ()

    # --- the audience (ADR-0420 §8:1, ADR-0414 §7:2) ----------------------------

    async def test_an_audience_on_a_place_with_no_record_writes_the_starting_viewers_given(
        self, store: PlaceSettingsStore
    ) -> None:
        """ADR-0420 §8:1: the record written holds ``starting_viewers`` and the audience."""
        starting = Viewers.named((OWNER_PERSON_ID, "group:common-providers"))

        written = await store.set_audience(CHAT, OWNER, starting_viewers=starting)

        expected = PlaceSettings(place=CHAT, starting_viewers=starting, audience=OWNER)
        assert written == expected
        assert await store.settings(CHAT) == expected
        assert await store.export() == (expected,)

    async def test_an_audience_on_a_place_with_a_record_keeps_its_starting_viewers(
        self, store: PlaceSettingsStore
    ) -> None:
        """ADR-0420 §8:1: ``starting_viewers`` is not read where a record stands."""
        await store.set_starting_viewers(LINE, ANYONE)

        written = await store.set_audience(LINE, OWNER, starting_viewers=OWNER)

        assert written == PlaceSettings(place=LINE, starting_viewers=ANYONE, audience=OWNER)
        assert await store.settings(LINE) == written

    async def test_starting_viewers_keep_a_set_audience_and_may_not_leave_it_out(
        self, store: PlaceSettingsStore
    ) -> None:
        """ADR-0414 §7:2: a write of either leaves the other; none puts it outside."""
        await store.set_audience(MAIL, OWNER, starting_viewers=ANYONE)

        kept = await store.set_starting_viewers(
            MAIL, Viewers.named((OWNER_PERSON_ID, HUB_ENTITY_ID))
        )
        assert kept.audience == OWNER
        standing = await store.export()

        with pytest.raises(ValueError, match="audience"):
            await store.set_starting_viewers(MAIL, Viewers.no_one())
        with pytest.raises(ValueError, match="audience"):
            await store.set_audience(MAIL, ANYONE, starting_viewers=ANYONE)
        assert await store.export() == standing

    async def test_an_audience_outside_the_starting_viewers_given_writes_nothing(
        self, store: PlaceSettingsStore
    ) -> None:
        """ADR-0414 §7:2: on a place with no record too."""
        with pytest.raises(ValueError, match="audience"):
            await store.set_audience(CHAT, ANYONE, starting_viewers=OWNER)

        assert await store.export() == ()

    @pytest.mark.parametrize("viewers", REFUSED)
    async def test_an_audience_or_starting_viewers_section_10_2_refuses_write_nothing(
        self, store: PlaceSettingsStore, viewers: Viewers
    ) -> None:
        """ADR-0417 §10:2: either value naming another person, refused before any I/O."""
        with pytest.raises(ValueError, match="person"):
            await store.set_audience(CHAT, viewers, starting_viewers=ANYONE)
        with pytest.raises(ValueError, match="person"):
            await store.set_audience(CHAT, OWNER, starting_viewers=viewers)

        assert await store.export() == ()

    async def test_a_group_and_its_member_are_kept_apart_and_left_to_the_writer(
        self, store: PlaceSettingsStore
    ) -> None:
        """ADR-0420 §2:2: where either value names a group, the record does not judge the
        audience by identifier; its writer resolves the group (§8:4)."""
        grouped = Viewers.named((OWNER_PERSON_ID, "group:common-providers"))
        member = Viewers.named((OWNER_PERSON_ID, HUB_ENTITY_ID))
        await store.set_starting_viewers(LINE, grouped)

        written = await store.set_audience(LINE, member, starting_viewers=ANYONE)

        assert written == PlaceSettings(place=LINE, starting_viewers=grouped, audience=member)
