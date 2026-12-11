"""ADR-0420 §3:3 to §3:5's look-up of a call's audience, with ADR-0444 §5 whole.

What each declared tool reaches (ADR-0420 §3's note); the stated audience with its groups
resolved (§2:2, ADR-0444 §4:3); the provider (§3:3, §3:7); a place's audience as a target,
with its carrier and unidentified where it cannot be read (§3:4, §3:5, §8:2, §8:3; ADR-0444
§5:2, §5:3); an email's addresses (ADR-0429 §6:1, §6:2); and the faults no clause reads,
which answer ``AUDIENCE_UNREAD`` and decide no verdict. Against the canonical fakes of the
place settings and identity stores.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

import pytest

from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    OWNER_PERSON_ID,
    SOLE_KIND,
    Account,
    CallAudience,
    CallKind,
    FrozenJson,
    KindTable,
    LinkAct,
    LinkActHow,
    PrivacyVerdict,
    Score,
    Stamp,
    Sureness,
    Viewers,
)
from ai_assistant.orchestration.call_audience import (
    AUDIENCE_UNREAD,
    PROVIDER_ACCOUNT_KINDS,
    CallReach,
    call_audience,
    place_target_audience,
    reach_of,
)
from ai_assistant.orchestration.place_acts import connection_account
from ai_assistant.orchestration.privacy_check import check_privacy
from ai_assistant.testing.identities import FakeIdentityStore
from ai_assistant.testing.place_settings import FakePlaceSettingsStore

_AT: Final = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)

_LINE: Final = "telegram:poc-line"
_CHAT: Final = "conversation:c-1"
_SEARCH_ACCOUNT: Final = "account:poc-search"
_MAIL_ACCOUNT: Final = "account:poc-mail"
_ADDRESS: Final = "pat@example.test"
_OTHER_ADDRESS: Final = "lee@example.test"

_ANYONE: Final = Viewers.anyone()
_NO_ONE: Final = Viewers.no_one()
_OWNER: Final = Viewers.named((OWNER_PERSON_ID,))
_GROUP: Final = COMMON_PROVIDERS_GROUP_ID
_NOT_HELD: Final = "group:not-held"

_SEARCH: Final = CallKind(capability="search_web", name=SOLE_KIND)
_REPLY: Final = CallKind(capability="send_text", name="reply")


def _table(audience: Viewers = _NO_ONE, kind: CallKind = _SEARCH) -> KindTable:
    return KindTable(kind=kind, rows=(), audience=audience)


async def _entity(identities: FakeIdentityStore, connection: str) -> str:
    made = await identities.create_entity(by=OWNER_PERSON_ID)
    assert made.record_id is not None
    await identities.link(
        made.record_id,
        connection_account(connection),
        act=LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID),
    )
    return made.record_id


async def _person(identities: FakeIdentityStore, address: str) -> str:
    made = await identities.create_person(
        (Account(kind="email", identifier=address),), by=OWNER_PERSON_ID
    )
    assert made.record_id is not None
    return made.record_id


async def _audience(
    reach: CallReach,
    *,
    table: KindTable | None = None,
    places: FakePlaceSettingsStore | None = None,
    identities: FakeIdentityStore | None = None,
) -> object:
    return await call_audience(
        _table() if table is None else table,
        reach,
        places=FakePlaceSettingsStore() if places is None else places,
        identities=identities,
    )


# --- what each declared tool reaches (ADR-0420 §3's note) ----------------------------

#: Each account kind's registered connection, as the caller supplies them: the search's,
#: and none for the forecast.
_CONNECTIONS: Final = {"search": _SEARCH_ACCOUNT}


def test_a_text_sends_into_its_place_and_reaches_no_provider() -> None:
    """§3:4, §3:7: a ``send_text`` call's target is its place; it adds no provider."""
    reach = reach_of("send_text", {}, place=_LINE, thing=None, connections=_CONNECTIONS)
    assert reach == CallReach(place=_LINE)


def test_an_email_reaches_its_account_and_its_recipients() -> None:
    """§3:3, ADR-0429 §6:2: the email account it acts through, and every recipient named in
    ``to``, ``cc`` and ``bcc``, each as named; an empty list names no one."""
    reach = reach_of(
        "send_email",
        {"to": _ADDRESS, "cc": [_OTHER_ADDRESS], "bcc": [], "subject": "hello"},
        place=None,
        thing=_MAIL_ACCOUNT,
        connections=_CONNECTIONS,
    )
    assert reach == CallReach(
        provider=True, through=_MAIL_ACCOUNT, addresses=(_ADDRESS, _OTHER_ADDRESS)
    )


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("", id="blank"),
        pytest.param(" ", id="whitespace"),
        pytest.param(5, id="a-number"),
        pytest.param({"a": _ADDRESS}, id="a-mapping"),
        pytest.param([_ADDRESS, ""], id="a-blank-item"),
        pytest.param([_ADDRESS, 7], id="a-number-item"),
        pytest.param(True, id="a-flag"),
    ],
)
async def test_a_recipient_the_look_up_cannot_read_makes_the_target_unidentified(
    value: FrozenJson,
) -> None:
    """§3:5: a recipient value that is not a non-blank text is no address the look-up can
    read, so the email's target is unidentified, never no one."""
    identities = FakeIdentityStore()
    await _person(identities, _ADDRESS)
    reach = reach_of(
        "send_email",
        {"to": value},
        place=None,
        thing=_MAIL_ACCOUNT,
        connections=_CONNECTIONS,
    )

    found = await _audience(reach, identities=identities)

    assert reach.unreadable
    assert isinstance(found, CallAudience)
    assert found.target_audience == "unidentified"


async def test_an_email_naming_no_recipient_at_all_names_no_one() -> None:
    """ADR-0429 §6:2 read as written: an email naming no recipient, in no argument or in
    empty lists, names no one."""
    cases: tuple[dict[str, FrozenJson], ...] = ({}, {"to": [], "cc": None})
    for values in cases:
        reach = reach_of(
            "send_email", values, place=None, thing=_MAIL_ACCOUNT, connections=_CONNECTIONS
        )
        found = await _audience(reach, identities=FakeIdentityStore())
        assert isinstance(found, CallAudience)
        assert found.target_audience == _NO_ONE


def test_a_search_or_a_forecast_reaches_its_registered_account() -> None:
    """§3:3: the account connection registered for its account kind, or none registered."""
    search = reach_of(
        "search_web", {"query": "x"}, place=None, thing=None, connections=_CONNECTIONS
    )
    forecast = reach_of("read_forecast", {}, place=None, thing=None, connections=_CONNECTIONS)
    assert search == CallReach(provider=True, through=_SEARCH_ACCOUNT)
    assert forecast == CallReach(provider=True, through=None)


@pytest.mark.parametrize(
    "connections",
    [
        pytest.param({}, id="empty"),
        pytest.param({"email": _MAIL_ACCOUNT}, id="another-kind-alone"),
        pytest.param({"forecast": "account:poc-forecast"}, id="partial"),
    ],
)
async def test_a_search_reaches_a_provider_whatever_the_caller_supplies(
    connections: dict[str, str],
) -> None:
    """§3:3, ADR-0444 §15's row 1: the search and the forecast always reach a provider, by
    the module's fixed table, so a caller's mapping that leaves one out can only leave it
    unresolved: short wherever the privacy is not anyone, never covered by default."""
    reach = reach_of("search_web", {"query": "x"}, place=None, thing=None, connections=connections)
    found = await _audience(reach, identities=FakeIdentityStore())
    assert isinstance(found, CallAudience)
    owners = Score.of(Stamp(speaker=OWNER_PERSON_ID, viewers=_OWNER, sureness=Sureness.NORMAL))

    checked = check_privacy(_SEARCH, found, owners, named=(), under_a_ticket=False)

    assert reach.provider
    assert found.provider == "unresolved"
    assert checked.verdict is PrivacyVerdict.SHORT


def test_the_fixed_table_pairs_each_provider_tool_with_its_account_kind() -> None:
    """§3:3: ``search_web`` and ``read_forecast`` reach the connection registered for their
    account kinds, as ``PhasePath`` pairs them; no other tool is in the table."""
    assert dict(PROVIDER_ACCOUNT_KINDS) == {"search_web": "search", "read_forecast": "forecast"}


@pytest.mark.parametrize(
    "capability",
    [
        "read_episode",
        "spawn_task",
        "pin_memory",
        "book_stay",
        "booking_availability",
        "remember_fact",
    ],
)
def test_every_other_tool_reaches_neither(capability: str) -> None:
    """§3's note: every other kind adds no provider and no target; ``book_stay`` reaches
    no system outside the deployment."""
    assert reach_of(capability, {}, place=None, thing=None, connections=_CONNECTIONS) == CallReach()


def test_a_text_naming_no_place_has_no_audience_to_look_up() -> None:
    """ADR-0423 §3:2: a text whose target cannot be read is broken by its sorting before
    any check, so the look-up refuses one rather than read it as sending to no target."""
    with pytest.raises(ValueError, match="broken"):
        reach_of("send_text", {}, place=None, thing=None, connections=_CONNECTIONS)


def test_a_reach_section_3_does_not_give_is_refused() -> None:
    """A connection only for a provider; one target, a place or addresses."""
    with pytest.raises(ValueError, match="provider"):
        CallReach(through=_SEARCH_ACCOUNT)
    with pytest.raises(ValueError, match="one target"):
        CallReach(place=_LINE, addresses=(_ADDRESS,))
    with pytest.raises(ValueError, match="unreadable"):
        CallReach(place=_LINE, unreadable=True)


async def test_a_failed_look_up_cannot_be_checked_as_an_audience() -> None:
    """The coordinator's ruling of 2026-12-11: ``AUDIENCE_UNREAD`` is no audience, and the
    check refuses it, so no caller can check, and run, a call on it."""
    owners = Score.of(Stamp(speaker=OWNER_PERSON_ID, viewers=_OWNER, sureness=Sureness.NORMAL))
    with pytest.raises(TypeError):
        check_privacy(_SEARCH, AUDIENCE_UNREAD, owners, named=(), under_a_ticket=False)  # type: ignore[arg-type]  # the refusal under test


# --- the stated audience (ADR-0420 §3:1, §2:2; ADR-0444 §4:3, §6:3) ------------------


async def test_the_stated_audience_is_the_tables_alone_for_a_call_reaching_nothing() -> None:
    """§3:2: a kind that reaches no provider and no target has its stated audience alone."""
    found = await _audience(CallReach(), table=_table(_OWNER), identities=FakeIdentityStore())
    assert found == CallAudience(stated_audience=_OWNER)


async def test_a_group_the_stated_audience_names_is_resolved_to_its_members() -> None:
    """§2:2, ADR-0444 §4:3, §11:3: resolved before any covering is read; a group the
    identity store does not hold has no members."""
    identities = FakeIdentityStore()
    provider = await _entity(identities, _SEARCH_ACCOUNT)
    await identities.set_group_members(_GROUP, (provider,), by=OWNER_PERSON_ID)

    found = await _audience(
        CallReach(),
        table=_table(Viewers.named((OWNER_PERSON_ID, _GROUP, _NOT_HELD))),
        identities=identities,
    )

    assert found == CallAudience(stated_audience=Viewers.named((OWNER_PERSON_ID, provider)))


async def test_a_stated_group_that_cannot_be_read_is_unread_never_no_members() -> None:
    """ADR-0444 §5:2's rule for a group, read for the stated audience: an unread group is
    never read as having none. No clause says what the call's audience then is, so the
    look-up answers ``AUDIENCE_UNREAD`` and decides no verdict."""
    identities = FakeIdentityStore()
    identities.fail_next()
    failed = await _audience(
        CallReach(), table=_table(Viewers.named((_GROUP,))), identities=identities
    )
    unwired = await _audience(CallReach(), table=_table(Viewers.named((_GROUP,))), identities=None)
    assert failed is AUDIENCE_UNREAD
    assert unwired is AUDIENCE_UNREAD


# --- the provider (ADR-0420 §3:3, §3:7; ADR-0444 §12:4) -------------------------------


async def test_a_provider_is_the_entity_linked_to_its_connection() -> None:
    """§3:3: the entity the identity store links to the connection, its level unread."""
    identities = FakeIdentityStore()
    entity = await _entity(identities, _SEARCH_ACCOUNT)

    found = await _audience(
        CallReach(provider=True, through=_SEARCH_ACCOUNT), identities=identities
    )

    assert found == CallAudience(stated_audience=_NO_ONE, provider=entity)


@pytest.mark.parametrize("through", [_SEARCH_ACCOUNT, None], ids=["unlinked", "unregistered"])
async def test_a_provider_with_no_entity_linked_is_unresolved(through: str | None) -> None:
    """§3:3: where no entity is linked to that connection, or no connection is registered
    for the call's account kind, the provider is unresolved."""
    found = await _audience(
        CallReach(provider=True, through=through), identities=FakeIdentityStore()
    )
    assert found == CallAudience(stated_audience=_NO_ONE, provider="unresolved")


async def test_a_provider_linked_to_a_person_is_unresolved() -> None:
    """§3:3: the provider is an entity; a link tying the connection to a person names none."""
    identities = FakeIdentityStore()
    await identities.link(
        OWNER_PERSON_ID,
        connection_account(_SEARCH_ACCOUNT),
        act=LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID),
    )
    found = await _audience(
        CallReach(provider=True, through=_SEARCH_ACCOUNT), identities=identities
    )
    assert found == CallAudience(stated_audience=_NO_ONE, provider="unresolved")


async def test_a_provider_read_with_no_identity_store_is_unresolved() -> None:
    """§3:3: with no identity store wired no entity is linked, as ``carrier_of`` reads it."""
    found = await _audience(CallReach(provider=True, through=_SEARCH_ACCOUNT), identities=None)
    assert found == CallAudience(stated_audience=_NO_ONE, provider="unresolved")


@pytest.mark.parametrize("through", ["conversation", "task_scheduler:schedule", "approvals:panel"])
async def test_no_provider_through_a_connection_the_hub_carries(through: str) -> None:
    """§3:7: a call adds no provider through a connection the hub carries itself."""
    found = await _audience(
        CallReach(provider=True, through=through), identities=FakeIdentityStore()
    )
    assert found == CallAudience(stated_audience=_NO_ONE)


async def test_a_providers_link_that_cannot_be_read_is_unread() -> None:
    """No clause says what a fault reading a provider's link makes the call's audience:
    ``AUDIENCE_UNREAD``, no verdict decided."""
    identities = FakeIdentityStore()
    identities.fail_reads_of(connection_account(_SEARCH_ACCOUNT))
    found = await _audience(
        CallReach(provider=True, through=_SEARCH_ACCOUNT), identities=identities
    )
    assert found is AUDIENCE_UNREAD


# --- a place as a target (ADR-0420 §3:4, §8:2, §8:3; ADR-0444 §5:2, §5:3) -------------


async def test_a_hub_chat_target_is_its_declared_audience_with_no_carrier() -> None:
    """§8:2, §8:3: the hub chat declares the owner, and the hub carries it."""
    found = await place_target_audience(FakePlaceSettingsStore(), FakeIdentityStore(), _CHAT)
    assert found == _OWNER


async def test_a_line_target_is_its_audience_with_its_carrier() -> None:
    """§8:3: to a place's audience the hub adds the entity linked to its connection."""
    identities = FakeIdentityStore()
    carrier = await _entity(identities, _LINE)
    found = await place_target_audience(FakePlaceSettingsStore(), identities, _LINE)
    assert found == Viewers.named((OWNER_PERSON_ID, carrier))


async def test_a_set_audience_replaces_the_declared_one_and_its_groups_are_resolved() -> None:
    """§8:2: a place whose record sets an audience has it; §2:2: its groups resolved, one
    the identity store does not hold having no members (ADR-0444 §5:2)."""
    places = FakePlaceSettingsStore()
    identities = FakeIdentityStore()
    carrier = await _entity(identities, _LINE)
    provider = await _entity(identities, _SEARCH_ACCOUNT)
    await identities.set_group_members(_GROUP, (provider,), by=OWNER_PERSON_ID)
    await places.set_audience(_LINE, Viewers.named((_GROUP, _NOT_HELD)), starting_viewers=_ANYONE)

    found = await place_target_audience(places, identities, _LINE)

    assert found == Viewers.named((provider, carrier))


async def test_a_place_whose_audience_is_anyone_stays_anyone_with_its_carrier() -> None:
    """§8:3: anyone with a carrier is anyone."""
    places = FakePlaceSettingsStore()
    identities = FakeIdentityStore()
    await _entity(identities, _LINE)
    await places.set_audience(_LINE, _ANYONE, starting_viewers=_ANYONE)
    assert await place_target_audience(places, identities, _LINE) == _ANYONE


async def test_a_place_carried_from_outside_with_no_entity_linked_is_unidentified() -> None:
    """ADR-0444 §5:3: no fault: its audience is read and its target's audience is
    unidentified (§8:3)."""
    found = await place_target_audience(FakePlaceSettingsStore(), FakeIdentityStore(), _LINE)
    unwired = await place_target_audience(FakePlaceSettingsStore(), None, _LINE)
    assert found == "unidentified"
    assert unwired == "unidentified"


async def test_a_place_whose_settings_cannot_be_read_is_unidentified() -> None:
    """ADR-0444 §5:2's first limb: reading the place's settings fails."""
    places = FakePlaceSettingsStore()
    places.fail_next()
    assert await place_target_audience(places, FakeIdentityStore(), _CHAT) == "unidentified"


async def test_a_place_whose_carriers_link_cannot_be_read_is_unidentified() -> None:
    """ADR-0444 §5:2's second limb: reading the link of its carrier fails."""
    identities = FakeIdentityStore()
    await _entity(identities, _LINE)
    identities.fail_reads_of(connection_account(_LINE))
    assert (
        await place_target_audience(FakePlaceSettingsStore(), identities, _LINE) == "unidentified"
    )


async def test_a_place_whose_groups_members_cannot_be_read_is_unidentified() -> None:
    """ADR-0444 §5:2's third limb: reading the members of a group the audience names fails;
    an unread group is never read as having none, so with no identity store wired it is
    unread too."""
    places = FakePlaceSettingsStore()
    await places.set_audience(_CHAT, Viewers.named((_GROUP,)), starting_viewers=_ANYONE)
    identities = FakeIdentityStore()
    identities.fail_next()

    assert await place_target_audience(places, identities, _CHAT) == "unidentified"
    assert await place_target_audience(places, None, _CHAT) == "unidentified"


async def test_a_store_of_place_settings_not_wired_reads_the_declared_audience() -> None:
    """A place with no record has its kind's declared audience (§8:2), as the hub reads a
    store not wired at intake."""
    assert await place_target_audience(None, FakeIdentityStore(), _CHAT) == _OWNER


async def test_a_reply_into_a_place_that_cannot_be_read_reaches_the_check() -> None:
    """ADR-0444 §5:1: a call sorted ``reply`` reads no target's audience, so it is sorted
    and reaches the check whatever its target's audience: the look-up answers its target
    unidentified, and the check finds it short unless the privacy is anyone (§3:5)."""
    places = FakePlaceSettingsStore()
    places.fail_next()

    found = await _audience(
        CallReach(place=_CHAT), table=_table(kind=_REPLY), places=places, identities=None
    )

    assert found == CallAudience(stated_audience=_NO_ONE, target_audience="unidentified")
    assert isinstance(found, CallAudience)
    owners = Score.of(Stamp(speaker=OWNER_PERSON_ID, viewers=_OWNER, sureness=Sureness.NORMAL))
    anyones = Score.of(Stamp(speaker=OWNER_PERSON_ID, viewers=_ANYONE, sureness=Sureness.NORMAL))
    short = check_privacy(_REPLY, found, owners, named=(), under_a_ticket=False)
    covered = check_privacy(_REPLY, found, anyones, named=(), under_a_ticket=False)
    assert short.verdict is PrivacyVerdict.SHORT
    assert covered.verdict is PrivacyVerdict.COVERED


# --- an email's target (ADR-0429 §6:1, §6:2) -----------------------------------------


async def test_an_email_whose_every_address_is_linked_names_those_persons() -> None:
    """ADR-0429 §6:1, §6:2: an address linked, of the kind ``email`` exactly as named, to a
    person is that person; every recipient so, the target is those persons."""
    identities = FakeIdentityStore()
    pat = await _person(identities, _ADDRESS)
    lee = await _person(identities, _OTHER_ADDRESS)
    provider = await _entity(identities, _MAIL_ACCOUNT)

    found = await _audience(
        CallReach(provider=True, through=_MAIL_ACCOUNT, addresses=(_ADDRESS, _OTHER_ADDRESS)),
        identities=identities,
    )

    assert found == CallAudience(
        stated_audience=_NO_ONE, provider=provider, target_audience=Viewers.named((pat, lee))
    )


@pytest.mark.parametrize(
    "addresses",
    [
        pytest.param((_ADDRESS, "nobody@example.test"), id="one-unlinked"),
        pytest.param(("PAT@example.test",), id="written-otherwise"),
    ],
)
async def test_an_email_with_any_address_not_identified_is_unidentified(
    addresses: tuple[str, ...],
) -> None:
    """ADR-0429 §6:1, §6:2: an address written otherwise than as linked stays unidentified,
    and any recipient unidentified makes the target unidentified."""
    identities = FakeIdentityStore()
    await _person(identities, _ADDRESS)
    found = await _audience(CallReach(addresses=addresses), identities=identities)
    assert found == CallAudience(stated_audience=_NO_ONE, target_audience="unidentified")


async def test_an_address_linked_to_an_entity_is_unidentified() -> None:
    """ADR-0429 §6:1: an address is identified where it is linked to a person."""
    identities = FakeIdentityStore()
    made = await identities.create_entity(by=OWNER_PERSON_ID)
    assert made.record_id is not None
    await identities.link(
        made.record_id,
        Account(kind="email", identifier=_ADDRESS),
        act=LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID),
    )
    found = await _audience(CallReach(addresses=(_ADDRESS,)), identities=identities)
    assert found == CallAudience(stated_audience=_NO_ONE, target_audience="unidentified")


async def test_an_email_read_with_no_identity_store_is_unidentified() -> None:
    """§3:4: an address the identity store holds no identity for is unidentified."""
    found = await _audience(CallReach(addresses=(_ADDRESS,)), identities=None)
    assert found == CallAudience(stated_audience=_NO_ONE, target_audience="unidentified")


async def test_an_email_with_no_recipient_names_no_one() -> None:
    """ADR-0429 §6:2 read as written: every recipient's address is identified where there
    is none, and the persons they name are no one."""
    found = await _audience(CallReach(addresses=()), identities=FakeIdentityStore())
    assert found == CallAudience(stated_audience=_NO_ONE, target_audience=_NO_ONE)


async def test_an_addresss_link_that_cannot_be_read_is_unread() -> None:
    """No clause says what a fault reading an address's link makes the call's audience:
    ``AUDIENCE_UNREAD``, no verdict decided."""
    identities = FakeIdentityStore()
    identities.fail_reads_of(Account(kind="email", identifier=_ADDRESS))
    found = await _audience(CallReach(addresses=(_ADDRESS,)), identities=identities)
    assert found is AUDIENCE_UNREAD
