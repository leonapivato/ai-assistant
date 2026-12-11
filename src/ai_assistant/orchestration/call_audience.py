"""ADR-0420 §3's look-up: a call's audience, its provider and its target's audience.

What :func:`~ai_assistant.orchestration.privacy_check.check_privacy` is handed as a call's
audience (ADR-0420 §3:8, §4:1), looked up here and kept apart from the pure check, since
it reads the store of place settings and the identity store (ADR-0444 §2:4). **Built by
lane PO-c and called by nothing**: PO-d2's authorizer is its first caller (ADR-0444 §2:7,
ADR-0451 §2:6).

**What a call reaches** (:class:`CallReach`, :func:`reach_of`; ADR-0420 §3's note). This
module names, for each declared tool, the connection outside the hub its values travel to
and the target it sends to, in fixed code that no caller's argument can leave out:
``search_web`` and ``read_forecast`` each reach the account connection registered for their
account kind (:data:`PROVIDER_ACCOUNT_KINDS`), the caller supplying only which connection
is registered for each kind, and a kind with none supplied leaving the provider
**unresolved**; ``send_email`` reaches the email account it acts through and sends to its
recipients' addresses; ``send_text`` sends into its place and adds no provider (§3:7); every
other tool reaches neither, so its call's audience is its stated audience alone (§3:2).

**The stated audience** (§3:1; ADR-0444 §4:3, §6:3) is the kind's table's, as the table
store holds it when the call is checked, which the caller reads and hands in, every group
it names resolved to its present members before any covering is read (ADR-0420 §2:2).

**The provider** (§3:3, §3:7; ADR-0444 §12:4) is the entity a standing link ties the
connection's account to (``connection_account``), its level unread: **unresolved** where
none does, where it ties no entity, where no connection is registered for the call's
account kind, or where no identity store is wired; none for a connection the hub carries
itself.

**A place's audience as a target** (:func:`place_target_audience`; §3:4, §8:2, §8:3; ADR-0444
§5:2, §5:3) is its record's where one sets it, else its kind's declared audience, every
group resolved, with its carrier. It is **unidentified** where it "cannot be read":
reading its settings fails, reading the link of its carrier fails, or reading the members
of a group it names fails; and where it is carried from outside with no entity linked to
its connection, which is no fault. A group the identity store does not hold has no
members; an unread group is never read as having none, so a group read with no identity
store wired is unread. ``viewers_resolved`` in
:mod:`~ai_assistant.orchestration.place_acts` reads an unread group as no members, which
for a stamp narrows and on the way out would widen what a privacy covers, so it is not
used here (ADR-0444 §5's note).

**An email's target** (ADR-0429 §6:1, §6:2) is the persons its recipients' addresses name
where a standing link ties each address, of the account kind ``email`` exactly as the call
names it, to a person, and **unidentified** where any is not: an address linked to no one
or to an entity, written otherwise than as linked, or read with no identity store wired;
and a recipient value that is not a non-blank text, a number, a mapping or a blank among
them, is one the look-up cannot read, so unidentified too (§3:5). An email naming no
recipient at all names no one (ADR-0429 §6:2 read as written).

**A fault outside ADR-0444 §5:2's limbs.** Where a read this look-up needs fails outside
them, the members of a group the stated audience names, the link of a provider's
connection or the link of an email address, the look-up answers :data:`AUDIENCE_UNREAD`
and decides no verdict, folding no fault into unresolved, unidentified, no one or anyone.
It is no ``CallAudience`` and cannot be checked as one: **a caller must not run the call
on it**. ADR-0451 §3:1 rules what the caller does: the call is not run and not done,
neither the privacy check nor the authority check runs for it or is kept, and its reason
says that who would see the call could not be read; it is no broken call (§3's note).
Which ``send_text``
calls are sorted before any audience is read is ADR-0418 §4:8's sorting's: a call sorted
``reply`` or ``to_self`` reaches the check whatever its target's audience (ADR-0444 §5:1),
and this look-up answers such a target's audience as for any place, unidentified where it
cannot be read.

**Two reads of a place's audience beside the look-up, built by lane PO-d1 and read by
nothing** (ADR-0451 §2:2), which PO-d2's swap is to read:

- **The sorting's read** (:func:`sorting_audience`; ADR-0451 §6:1, §6:2; ADR-0420 §3:6,
  §2:2; ADR-0444 §5:3): a read of its own of the place's settings, its kind's declared
  audience where they set none, each group it names resolved to its present members,
  adding no carrier, answering the persons that audience names. It does not read
  :func:`place_target_audience`, which folds a place carried from outside with no carrier
  into unidentified: such a place is sorted by its audience so read, and is no fault.
  Where reading the settings or a group's members fails, it answers
  :data:`SORTING_UNREAD`, which the swap makes a broken call (ADR-0423 §3:2; ADR-0451 §6's
  note, row V10).
- **A card's surfaces** (:func:`card_surfaces`; ADR-0444 §8:1): the panel's audience is
  the approvals place's, with no carrier, and the line's chat's is the line's audience with
  its carrier, unidentified while no entity is linked to the line's connection, each read
  as :func:`place_target_audience` reads a place's audience as a target, unidentified
  where it cannot be read (ADR-0444 §5:2, §5:3; ADR-0420 §4:9: a card is a send onto each
  surface).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, Literal

import structlog
from pydantic import ValidationError

from ai_assistant.core.errors import IdentityStoreError, PlaceSettingsStoreError
from ai_assistant.core.types import (
    Account,
    CallAudience,
    IdentityKind,
    PeopleSet,
    PlaceCarrierKind,
    Viewers,
    derived_people,
    identity_kind,
)
from ai_assistant.orchestration.approvals import THE_APPROVALS
from ai_assistant.orchestration.channel_kinds import (
    FORECAST_ACCOUNT_KIND,
    SEARCH_ACCOUNT_KIND,
    place_of,
)
from ai_assistant.orchestration.message_tools import (
    BCC_ARGUMENT,
    CC_ARGUMENT,
    EMAIL_CAPABILITY,
    TEXT_CAPABILITY,
    TO_ARGUMENT,
)
from ai_assistant.orchestration.place_acts import (
    carrier_of,
    connection_account,
    declared_audience,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ai_assistant.core.protocols import IdentityStore, PlaceSettingsStore
    from ai_assistant.core.types import FrozenJson, KindTable

__all__ = [
    "AUDIENCE_UNREAD",
    "PROVIDER_ACCOUNT_KINDS",
    "SORTING_UNREAD",
    "AudienceUnread",
    "CallReach",
    "CardSurfaces",
    "SortingUnread",
    "call_audience",
    "card_surfaces",
    "place_target_audience",
    "reach_of",
    "sorting_audience",
]

_log = structlog.get_logger(__name__)


class AudienceUnread(Enum):
    """A call's audience could not be looked up (ADR-0444 §5; ADR-0451 §3:1).

    A read the look-up needs failed outside ADR-0444 §5:2's limbs: the members of a group
    the kind's stated audience names, the link of the provider's connection, or the link of
    an email address. No verdict is decided of it here. It is no ``CallAudience``, so
    ``check_privacy`` refuses it, and a caller must not run the call on it: ADR-0451 §3:1
    has the call not run and not done, with neither check run or kept for it.
    """

    UNREAD = "unread"


#: The one value of :class:`AudienceUnread`.
AUDIENCE_UNREAD: Final = AudienceUnread.UNREAD


class SortingUnread(Enum):
    """The sorting's read of a place's audience failed (ADR-0451 §6's note, row V10).

    Reading the place's settings, or the members of a group its audience names, failed.
    It is no audience, so it is never read as one: the swap makes a text that is no reply
    and into no requester's own place, sorted by it, a broken call (ADR-0423 §3:2).
    """

    UNREAD = "unread"


#: The one value of :class:`SortingUnread`.
SORTING_UNREAD: Final = SortingUnread.UNREAD

#: The approvals panel's place, a card's first surface (ADR-0444 §8:1, ADR-0361 §3:1).
_APPROVALS: Final = place_of(THE_APPROVALS)

#: A target's audience that is unidentified (ADR-0420 §3:5), as ``CallAudience`` holds it.
_UNIDENTIFIED: Final = "unidentified"

#: A provider that is unresolved (ADR-0420 §3:3), as ``CallAudience`` holds it.
_UNRESOLVED: Final = "unresolved"

#: The account kind an address is linked by (ADR-0429 §6:1).
_ADDRESS_KIND: Final = "email"

#: The arguments naming an email's recipients, as the built check of a send reads them.
_RECIPIENTS: Final = (TO_ARGUMENT, CC_ARGUMENT, BCC_ARGUMENT)

#: Each declared tool whose values travel to the account connection registered for an
#: account kind, with that kind (ADR-0420 §3:3): the search and the forecast. Fixed here,
#: as ``PhasePath`` pairs them, so a caller's mapping cannot leave a provider out.
PROVIDER_ACCOUNT_KINDS: Final[Mapping[str, str]] = MappingProxyType(
    {"search_web": SEARCH_ACCOUNT_KIND, "read_forecast": FORECAST_ACCOUNT_KIND}
)

type _Target = Viewers | Literal["unidentified"]
type _Provider = str | Literal["unresolved"] | None


@dataclass(frozen=True, slots=True)
class CallReach:
    """What a call reaches beside its kind's stated audience (ADR-0420 §3:3, §3:4).

    Attributes:
        provider: Whether its values travel to a connection outside the hub, whose linked
            entity is its provider (§3:3).
        through: That connection, as ADR-0376 §2:4 spells one; ``None`` where the call
            reaches no provider, or where no connection is registered for it, which leaves
            its provider unresolved.
        place: The place it sends into, by its place string, for a call whose target is a
            place.
        addresses: The addresses it sends to, exactly as it names them, for a call whose
            target is addresses.
        unreadable: Whether it names a recipient the look-up cannot read, which makes its
            target unidentified (§3:5); only beside addresses.

    Raises:
        ValueError: If it names a connection without a provider, both a place and
            addresses, or an unreadable recipient without addresses.
    """

    provider: bool = False
    through: str | None = None
    place: str | None = None
    addresses: tuple[str, ...] | None = None
    unreadable: bool = False

    def __post_init__(self) -> None:
        """Refuse a reach §3 does not give a call."""
        if self.through is not None and not self.provider:
            msg = "a call reaches a connection only for its provider (ADR-0420 §3:3)"
            raise ValueError(msg)
        if self.place is not None and self.addresses is not None:
            msg = "a call sends to one target: a place or addresses (ADR-0420 §3:4)"
            raise ValueError(msg)
        if self.unreadable and self.addresses is None:
            msg = "an unreadable recipient is an email's, beside its addresses (ADR-0429 §6:2)"
            raise ValueError(msg)


def _recipients(values: Mapping[str, FrozenJson]) -> tuple[tuple[str, ...], bool]:
    """An email's addresses, each as named, and whether it names a recipient it cannot read.

    Read from ``to``, ``cc`` and ``bcc``. An argument left out, or ``None``, names no
    recipient; a text, or each item of a list,
    that is a non-blank text is an address; anything else, a blank, a number or a mapping
    among them, is a recipient the look-up cannot read.
    """
    named: list[str] = []
    unreadable = False
    for argument in _RECIPIENTS:
        value = values.get(argument)
        if value is None:
            continue
        listed = value if isinstance(value, list | tuple) else (value,)
        for one in listed:
            if isinstance(one, str) and one.strip():
                named.append(one)
            else:
                unreadable = True
    return tuple(named), unreadable


def reach_of(
    capability: str,
    values: Mapping[str, FrozenJson],
    *,
    place: str | None,
    thing: str | None,
    connections: Mapping[str, str],
) -> CallReach:
    """What a call of ``capability`` reaches, by its declared tool (ADR-0420 §3's note).

    ``send_text`` sends into its place and adds no provider (§3:7); ``send_email`` reaches
    the email account it acts through, its provider (§3:3), and sends to its recipients'
    addresses (ADR-0429 §6:2); ``search_web`` and ``read_forecast`` reach the account
    connection registered for their account kind (:data:`PROVIDER_ACCOUNT_KINDS`, §3:3),
    their provider unresolved where ``connections`` supplies none for it; every other
    reaches neither.

    Args:
        capability: The call's capability.
        values: The call's arguments, as ruled.
        place: For a ``send_text`` call, the place it goes into; ``None`` otherwise.
        thing: For a ``send_email`` call, the account connection it acts through
            (``call_thing``); ``None`` otherwise.
        connections: The connection registered for each account kind, by kind, as
            ``AccountConnection.place`` spells it; a kind left out has none registered.

    Returns:
        What it reaches.

    Raises:
        ValueError: If a ``send_text`` call names no place: its target cannot be read, so
            its sorting breaks it before any check (ADR-0423 §3:2), and it has no audience
            to look up.
    """
    if capability == TEXT_CAPABILITY:
        if place is None:
            msg = "a send_text call naming no place is broken before any check (ADR-0423 §3:2)"
            raise ValueError(msg)
        return CallReach(place=place)
    if capability == EMAIL_CAPABILITY:
        addresses, unreadable = _recipients(values)
        return CallReach(provider=True, through=thing, addresses=addresses, unreadable=unreadable)
    kind = PROVIDER_ACCOUNT_KINDS.get(capability)
    if kind is not None:
        return CallReach(provider=True, through=connections.get(kind))
    return CallReach()


async def _members(
    identities: IdentityStore | None, viewers: Viewers, *, stage: str
) -> Viewers | None:
    """``viewers`` with each group replaced by its present members; ``None`` if unread.

    A group the identity store holds none of has no members; a group whose read fails, or
    read with no identity store wired, is unread, and never read as having none (ADR-0444
    §5:2, ADR-0420 §2:2). A fault is logged.
    """
    if viewers.is_anyone or not viewers.groups:
        return viewers
    if identities is None:
        return None
    names = [one for one in viewers.names if one not in viewers.groups]
    for group_id in viewers.groups:
        try:
            group = await identities.group(group_id)
        except IdentityStoreError, ValueError:
            _log.warning("group_members_unread", stage=stage, reason="store_failed")
            return None
        if group is not None:
            names.extend(group.members)
    return Viewers.named(dict.fromkeys(names))


def _with(audience: Viewers, carrier: tuple[str, ...]) -> Viewers:
    """An audience with its carrier (ADR-0420 §8:3): anyone stays anyone."""
    if audience.is_anyone:
        return audience
    return Viewers.named((*audience.names, *carrier))


async def place_target_audience(
    places: PlaceSettingsStore | None, identities: IdentityStore | None, place: str
) -> _Target:
    """A place's audience as a call's target (ADR-0420 §3:4, §8:2, §8:3; ADR-0444 §5:2).

    Its record's audience where one is set, else its kind's declared one; every group it
    names resolved to its present members; with its carrier, none for a place the hub
    carries itself. Unidentified where it cannot be read, reading its settings, the link
    of its carrier or a group's members failing, and where it is carried from outside with
    no entity linked to its connection, which is no fault (ADR-0444 §5:3). A store of
    place settings not wired reads as a place with no record, as the hub reads it at
    intake. Each fault is logged.

    Args:
        places: The store of place settings, or ``None`` where none is wired.
        identities: The identity store, or ``None`` where none is wired.
        place: The place, by its place string.

    Returns:
        Its audience with its carrier, naming no group, or ``"unidentified"``.
    """
    try:
        settings = None if places is None else await places.settings(place)
    except PlaceSettingsStoreError, ValueError:
        _log.warning("target_audience_unread", stage="authorizing", reason="settings_failed")
        return _UNIDENTIFIED
    if settings is not None and settings.audience is not None:
        audience = settings.audience
    else:
        audience = declared_audience(place)
    resolved = await _members(identities, audience, stage="authorizing")
    if resolved is None:
        return _UNIDENTIFIED
    try:
        carrier = await carrier_of(identities, place)
    except IdentityStoreError, ValueError:
        _log.warning("target_audience_unread", stage="authorizing", reason="carrier_failed")
        return _UNIDENTIFIED
    if carrier.kind is PlaceCarrierKind.UNIDENTIFIED:
        return _UNIDENTIFIED
    return _with(resolved, carrier.named)


async def sorting_audience(
    places: PlaceSettingsStore | None, identities: IdentityStore | None, place: str
) -> PeopleSet | SortingUnread:
    """A place's audience as ADR-0420 §3:6's sorting reads it (ADR-0451 §6:1, §6:2).

    A read of its own: the place's record's audience where one is set, else its kind's
    declared one; every group it names resolved to its present members (ADR-0420 §2:2), a
    group the identity store holds none of having none; and **no carrier added**, so a
    place carried from outside with no entity linked to its connection is read so and is
    no fault (ADR-0444 §5:3). It answers the persons that audience names, an entity it
    names being no one (ADR-0420 §3:6): anyone where it is anyone. A store of place
    settings not wired reads as a place with no record, as the hub reads it at intake.

    Args:
        places: The store of place settings, or ``None`` where none is wired.
        identities: The identity store, or ``None`` where none is wired.
        place: The place, by its place string.

    Returns:
        The persons its audience names, naming no group; or :data:`SORTING_UNREAD` where
        reading its settings or a group's members fails, or a group is named with no
        identity store wired, an unread group never being read as having none.
    """
    try:
        settings = None if places is None else await places.settings(place)
    except PlaceSettingsStoreError, ValueError:
        _log.warning("sorting_audience_unread", stage="authorizing", reason="settings_failed")
        return SORTING_UNREAD
    if settings is not None and settings.audience is not None:
        audience = settings.audience
    else:
        audience = declared_audience(place)
    resolved = await _members(identities, audience, stage="authorizing")
    if resolved is None:
        return SORTING_UNREAD
    return derived_people(resolved)


@dataclass(frozen=True, slots=True)
class CardSurfaces:
    """The audience of each surface a card would be shown on (ADR-0444 §8:1).

    Each is a place's audience as a target: viewers naming no group, or
    ``"unidentified"`` (ADR-0420 §3:5).

    Attributes:
        panel: The approvals panel's: the approvals place's audience, with no carrier.
        line: The line's chat's: the line's audience with its carrier, unidentified while
            no entity is linked to the line's connection; ``None`` where no line's chat is
            named.
    """

    panel: _Target
    line: _Target | None


async def card_surfaces(
    places: PlaceSettingsStore | None, identities: IdentityStore | None, *, line: str | None
) -> CardSurfaces:
    """The audiences of a card's surfaces (ADR-0444 §8:1, ADR-0420 §4:9).

    Each read by :func:`place_target_audience`, as a card is a send onto each surface it
    would be shown on: the approvals place, which the hub carries itself, so with no
    carrier; and the line's chat with its carrier, unidentified while no entity is linked
    to its connection (ADR-0444 §5:3). A surface whose audience cannot be read, its
    settings, its carrier's link or a group's members failing, is unidentified (§5:2).

    Args:
        places: The store of place settings, or ``None`` where none is wired.
        identities: The identity store, or ``None`` where none is wired.
        line: The line's chat a card is posted into, by its place string; ``None`` where
            there is none.

    Returns:
        Each surface's audience.
    """
    panel = await place_target_audience(places, identities, _APPROVALS)
    shown = None if line is None else await place_target_audience(places, identities, line)
    return CardSurfaces(panel=panel, line=shown)


async def _provider(
    identities: IdentityStore | None, through: str | None
) -> _Provider | AudienceUnread:
    """The entity a call's values travel to (ADR-0420 §3:3, §3:7; ADR-0444 §12:4)."""
    if through is None:
        return _UNRESOLVED
    # §3:7: no provider through a connection the hub carries itself, which ``carrier_of``
    # answers before it reads any store.
    if (await carrier_of(None, through)).kind is PlaceCarrierKind.HUB:
        return None
    if identities is None:
        return _UNRESOLVED
    try:
        link = await identities.find_link(connection_account(through))
    except IdentityStoreError, ValueError:
        _log.warning("call_audience_unread", stage="authorizing", reason="provider_failed")
        return AUDIENCE_UNREAD
    if link is None or identity_kind(link.person_id) is not IdentityKind.ENTITY:
        return _UNRESOLVED
    return str(link.person_id)


async def _addressees(
    identities: IdentityStore | None, addresses: tuple[str, ...]
) -> _Target | AudienceUnread:
    """The persons an email's addresses name, or unidentified (ADR-0429 §6:1, §6:2)."""
    persons: list[str] = []
    for address in addresses:
        if identities is None:
            return _UNIDENTIFIED
        try:
            account = Account(kind=_ADDRESS_KIND, identifier=address)
        except ValidationError:
            return _UNIDENTIFIED
        try:
            link = await identities.find_link(account)
        except IdentityStoreError, ValueError:
            _log.warning("call_audience_unread", stage="authorizing", reason="address_failed")
            return AUDIENCE_UNREAD
        if link is None or identity_kind(link.person_id) is not IdentityKind.PERSON:
            return _UNIDENTIFIED
        persons.append(str(link.person_id))
    return Viewers.named(persons)


async def _target(
    places: PlaceSettingsStore | None, identities: IdentityStore | None, reach: CallReach
) -> _Target | AudienceUnread | None:
    """A call's target's audience, or ``None`` where it sends to no target (§3:4)."""
    if reach.addresses is not None:
        if reach.unreadable:
            return _UNIDENTIFIED
        return await _addressees(identities, reach.addresses)
    if reach.place is not None:
        return await place_target_audience(places, identities, reach.place)
    return None


async def call_audience(
    table: KindTable,
    reach: CallReach,
    *,
    places: PlaceSettingsStore | None,
    identities: IdentityStore | None,
) -> CallAudience | AudienceUnread:
    """Look up a call's audience (ADR-0420 §3:3 to §3:8; ADR-0444 §4:3, §5, §6:3).

    Its kind's stated audience, as ``table`` holds it, every group resolved; its
    provider, where it reaches one; and its target's audience, where it sends to one.
    :data:`AUDIENCE_UNREAD` where a read it needs fails outside ADR-0444 §5:2's limbs.

    Args:
        table: The call's kind's table, as the table store holds it when the call is
            checked.
        reach: What the call reaches (:func:`reach_of`).
        places: The store of place settings, or ``None`` where none is wired.
        identities: The identity store, or ``None`` where none is wired.

    Returns:
        The call's audience, or :data:`AUDIENCE_UNREAD`, which is no audience: a caller
        must not run the call on it.
    """
    stated = await _members(identities, table.audience, stage="authorizing")
    if stated is None:
        return AUDIENCE_UNREAD
    provider: _Provider | AudienceUnread = None
    if reach.provider:
        provider = await _provider(identities, reach.through)
    if isinstance(provider, AudienceUnread):
        return provider
    target = await _target(places, identities, reach)
    if isinstance(target, AudienceUnread):
        return target
    return CallAudience(stated_audience=stated, provider=provider, target_audience=target)
