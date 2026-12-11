"""The sorting's read of a place's audience and a card's surfaces, read by nothing.

PO-d1's two reads of a place (ADR-0451 §2:2): the sorting's own read (§6:1, §6:2;
ADR-0420 §3:6, §2:2; ADR-0444 §5:3), which reads the place's settings or its kind's
declared audience, resolves each group, adds no carrier and answers the persons it
names, ``SORTING_UNREAD`` on a fault (§6's note, row V10); and a card's surfaces
(ADR-0444 §8:1), the panel's and the line's chat's audiences as a target's. Against the
canonical fakes of the place settings and identity stores, with a fixture whose common
providers' group has members and whose line's carrier is linked (ADR-0451 §12).
"""

from __future__ import annotations

from typing import Final

import pytest

from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    OWNER_PERSON_ID,
    Account,
    LinkAct,
    LinkActHow,
    PeopleSet,
    Viewers,
)
from ai_assistant.orchestration.call_audience import (
    SORTING_UNREAD,
    CardSurfaces,
    SortingUnread,
    card_surfaces,
    sorting_audience,
)
from ai_assistant.orchestration.message_tools import text_kind
from ai_assistant.orchestration.place_acts import connection_account
from ai_assistant.testing.identities import FakeIdentityStore
from ai_assistant.testing.place_settings import FakePlaceSettingsStore

_LINE: Final = "telegram:pod1-line"
_CHAT: Final = "conversation:c-1"
_APPROVALS: Final = "approvals:approvals"
_SEARCH: Final = "account:pod1-search"
_GROUP: Final = COMMON_PROVIDERS_GROUP_ID
_EMPTY_GROUP: Final = "group:not-held"

_ANYONE: Final = Viewers.anyone()
_OWNER: Final = Viewers.named((OWNER_PERSON_ID,))
_OWNERS: Final = PeopleSet.owner()


class _Household:
    """The owner's identities as the deploy leaves them: the common providers' group with
    the search provider's entity and the line's carrier among its members, and the line's
    carrier linked to the line's connection (ADR-0420 §8:9, §14's step 5)."""

    def __init__(self) -> None:
        self.identities = FakeIdentityStore()
        self.places = FakePlaceSettingsStore()
        self.search = ""
        self.carrier = ""
        self.contact = ""

    async def seed(self, *, linked: bool = True) -> _Household:
        act = LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID)
        search = await self.identities.create_entity(by=OWNER_PERSON_ID)
        carrier = await self.identities.create_entity(by=OWNER_PERSON_ID)
        assert search.record_id is not None
        assert carrier.record_id is not None
        self.search, self.carrier = search.record_id, carrier.record_id
        await self.identities.link(self.search, connection_account(_SEARCH), act=act)
        if linked:
            await self.identities.link(self.carrier, connection_account(_LINE), act=act)
        await self.identities.set_group_members(
            _GROUP, (self.search, self.carrier), by=OWNER_PERSON_ID
        )
        contact = await self.identities.create_person(
            (Account(kind="email", identifier="contact@example.test"),), by=OWNER_PERSON_ID
        )
        assert contact.record_id is not None
        self.contact = contact.record_id
        return self


async def _household(*, linked: bool = True) -> _Household:
    return await _Household().seed(linked=linked)


def _sorted(audience: PeopleSet) -> str | None:
    """The kind ``text_kind`` sorts a text that is no reply and into no own place into."""
    return text_kind(reply=False, own_requester=False, audience=audience, household=_OWNERS)


# --- the sorting's read (ADR-0451 §6:1, §6:2; ADR-0420 §3:6, §2:2) ------------------


async def test_a_place_with_no_settings_is_read_at_its_kinds_declared_audience() -> None:
    household = await _household()
    chat = await sorting_audience(household.places, household.identities, _CHAT)
    line = await sorting_audience(household.places, household.identities, _LINE)

    assert chat == _OWNERS
    # No carrier is added: the line's chat is its declared audience alone, the owner.
    assert line == _OWNERS
    assert _sorted(line) == "to_household"


async def test_settings_naming_a_person_are_read_as_that_person() -> None:
    """ADR-0429 §6:3: a person with no access the place's audience names is someone
    outside the household for the sorting."""
    household = await _household()
    await household.places.set_audience(
        _CHAT, Viewers.named((household.contact,)), starting_viewers=_ANYONE
    )

    found = await sorting_audience(household.places, household.identities, _CHAT)

    assert found == PeopleSet.named(people=(household.contact,))
    assert _sorted(found) == "to_contact"


async def test_settings_of_anyone_are_read_as_anyone() -> None:
    household = await _household()
    await household.places.set_audience(_CHAT, _ANYONE, starting_viewers=_ANYONE)

    found = await sorting_audience(household.places, household.identities, _CHAT)

    assert found == PeopleSet.anyone()
    assert _sorted(found) == "to_contact"


async def test_a_group_with_members_is_resolved_and_its_entities_name_no_one() -> None:
    """ADR-0420 §2:2, §3:6: the common providers' group resolves to its entities, which are
    no one outside the household, so the text still sorts ``to_household`` (ADR-0451 §6's
    note)."""
    household = await _household()
    await household.places.set_audience(
        _CHAT, Viewers.named((OWNER_PERSON_ID, _GROUP)), starting_viewers=_ANYONE
    )

    found = await sorting_audience(household.places, household.identities, _CHAT)

    assert found == _OWNERS
    assert not isinstance(found, SortingUnread)
    assert not found.groups
    assert _sorted(found) == "to_household"


async def test_a_group_holding_a_person_is_resolved_to_that_person() -> None:
    """Resolution, not dropping the group: a group whose members include a person with no
    access sorts ``to_contact`` (ADR-0429 §6:3), where a group dropped unresolved would
    leave the owner alone and sort ``to_household``."""
    household = await _household()
    await household.identities.set_group_members(
        _GROUP, (household.search, household.contact), by=OWNER_PERSON_ID
    )
    await household.places.set_audience(
        _CHAT, Viewers.named((OWNER_PERSON_ID, _GROUP)), starting_viewers=_ANYONE
    )

    found = await sorting_audience(household.places, household.identities, _CHAT)

    assert found == PeopleSet.named(people=(OWNER_PERSON_ID, household.contact))
    assert _sorted(found) == "to_contact"


async def test_a_group_the_store_does_not_hold_names_no_one() -> None:
    household = await _household()
    await household.places.set_audience(
        _CHAT, Viewers.named((_EMPTY_GROUP,)), starting_viewers=_ANYONE
    )

    found = await sorting_audience(household.places, household.identities, _CHAT)

    assert found == PeopleSet.no_one()


async def test_a_held_group_with_no_members_names_no_one() -> None:
    """The common providers' group as the store first holds it, before the deploy gives it
    members: held, and naming no one."""
    identities = FakeIdentityStore()
    held = await identities.group(_GROUP)
    assert held is not None
    assert not held.members
    places = FakePlaceSettingsStore()
    await places.set_audience(
        _CHAT, Viewers.named((OWNER_PERSON_ID, _GROUP)), starting_viewers=_ANYONE
    )

    assert await sorting_audience(places, identities, _CHAT) == _OWNERS


async def test_a_group_whose_read_fails_is_unread_never_no_members() -> None:
    """ADR-0451 §6's note, row V10: the swap makes such a text a broken call."""
    household = await _household()
    await household.places.set_audience(_CHAT, Viewers.named((_GROUP,)), starting_viewers=_ANYONE)
    household.identities.fail_next()

    assert await sorting_audience(household.places, household.identities, _CHAT) is (SORTING_UNREAD)
    assert await sorting_audience(household.places, None, _CHAT) is SORTING_UNREAD


async def test_settings_that_cannot_be_read_are_unread() -> None:
    household = await _household()
    household.places.fail_next()

    assert await sorting_audience(household.places, household.identities, _CHAT) is (SORTING_UNREAD)


@pytest.mark.parametrize("linked", [True, False], ids=["carrier linked", "no entity linked"])
async def test_a_place_carried_from_outside_is_read_by_its_audience_alone(linked: bool) -> None:
    """ADR-0451 §6:2, ADR-0444 §5:3: with no entity linked to its connection it is sorted
    by its audience so read, and is no fault; linked, its carrier is not added."""
    household = await _household(linked=linked)
    await household.places.set_audience(
        _LINE, Viewers.named((household.contact,)), starting_viewers=_ANYONE
    )

    found = await sorting_audience(household.places, household.identities, _LINE)

    assert found == PeopleSet.named(people=(household.contact,))


async def test_a_carried_place_reads_no_link() -> None:
    """The sorting's read adds no carrier, so a fault reading the carrier's link touches it
    not: it is not ``place_target_audience``, which folds that fault into unidentified."""
    household = await _household()
    household.identities.fail_reads_of(connection_account(_LINE))

    assert await sorting_audience(household.places, household.identities, _LINE) == _OWNERS


async def test_a_store_of_place_settings_not_wired_reads_the_declared_audience() -> None:
    assert await sorting_audience(None, None, _CHAT) == _OWNERS


# --- a card's surfaces (ADR-0444 §8:1) ----------------------------------------------


async def test_with_the_carrier_linked_the_line_is_its_audience_with_its_carrier() -> None:
    household = await _household()

    found = await card_surfaces(household.places, household.identities, line=_LINE)

    assert found == CardSurfaces(
        panel=_OWNER, line=Viewers.named((OWNER_PERSON_ID, household.carrier))
    )


async def test_with_no_entity_linked_the_line_is_unidentified() -> None:
    household = await _household(linked=False)

    found = await card_surfaces(household.places, household.identities, line=_LINE)

    assert found == CardSurfaces(panel=_OWNER, line="unidentified")


async def test_the_panel_is_the_approvals_places_audience_with_no_carrier() -> None:
    """ADR-0420 §8:2, §8:3: as set, every group resolved, the hub carrying it itself."""
    household = await _household()
    await household.places.set_audience(
        _APPROVALS, Viewers.named((OWNER_PERSON_ID, _GROUP)), starting_viewers=_ANYONE
    )

    found = await card_surfaces(household.places, household.identities, line=None)

    assert found == CardSurfaces(
        panel=Viewers.named((OWNER_PERSON_ID, household.search, household.carrier)),
        line=None,
    )


async def test_a_surface_whose_audience_cannot_be_read_is_unidentified() -> None:
    """ADR-0444 §5:2: a place on the way out whose settings, carrier's link or group's
    members cannot be read is an unidentified target, as a card is a send onto it."""
    household = await _household()
    household.identities.fail_reads_of(connection_account(_LINE))
    found = await card_surfaces(household.places, household.identities, line=_LINE)
    assert found == CardSurfaces(panel=_OWNER, line="unidentified")

    household.places.fail_next()
    found = await card_surfaces(household.places, household.identities, line=None)
    assert found == CardSurfaces(panel="unidentified", line=None)
