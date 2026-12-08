"""The owner's acts on a place, a place's carrier and whose own a place is (ADR-0420 §8).

``AssistantEngine.places``, ``set_starting_viewers`` and ``set_place_audience`` (§8:1),
answered here over the store of place settings
(:class:`~ai_assistant.core.protocols.PlaceSettingsStore`), the identity store, the
conversations the hub holds and the connections it holds as it starts, so the engine and
the canonical fake answer them alike. Neither decides any of it itself. They are the
owner's own acts (ADR-0385 §7): nothing here is offered to a work, and no tool sets a
place's starting viewers or audience (§8:1).

**A place's audience** is its record's where one is set, and otherwise what its kind
declares (§8:2, :func:`audience_of`): the kinds declared in code, the line, the schedule
and the approvals, say it on their
:class:`~ai_assistant.orchestration.channel_kinds.ChannelKind`, which this reads; the hub
chat and every account, which no ``ChannelKind`` declares, are the owner's; and a channel
no kind declares, such as an informational event's, is anyone. The check of a send reads
the declared audience alone, as built, until the way out's lane (ADR-0420 §12:2).

**A place's carrier** (§8:3, :func:`carrier_of`): none for a place the hub carries itself,
a hub chat conversation, the schedule and the approvals; for any other, the entity the
identity store links to its connection's account (:func:`connection_account`), or
unidentified where no entity is linked. An unidentified carrier names no one, so it adds
no one to a place's starting viewers; as a send's target the place is unidentified (§3:5),
which is the way out's to read.

**A place's starting viewers** (:func:`starting_viewers_of`): its record's together with
its audience and its carrier (§8:11, ADR-0372 §2:2's second sentence), or, where it has no
record, its audience with its carrier and ``group:common-providers``, a default chat
(ADR-0424 §3:1, §3:2), save anyone where its audience is anyone (§3:4). Groups are named
here, and resolved to their present members by the code that reads them
(:func:`viewers_resolved`, §2:2): a stamp's viewers, the refusals of §8:4.

**A message's label and stamp** (ADR-0393 §5:1, §5:2; ADR-0424 §6:1): a message's and a
line update's stamps are fixed from the place's starting viewers as they stand when the
hub first takes it in (:func:`starting_viewers_now`), every group resolved; an event's
label is the start level they give (:func:`start_level_now`), the persons they name. A
fault reading the store reads the place at no one: once an audience can be set narrower
than its kind declares, the declared audience is no longer the narrowest it can be.

**A person's own place** (ADR-0427 §3, :func:`whose_own`) is read from the record of the
place's connection (ADR-0381 §3:3), never from its audience or its starting viewers: the
person that record names, or no one where it names no one person; and a connection with
no record, a record that cannot be read and a place that names no connection are told
apart from both (:data:`HOLDER_UNREAD`), a text into such a chat that is no reply being a
broken call (§3:4).

**A place the hub has** is a conversation the store holds, seen through the store bound to
the owner's sight, or a held connection that is a place. A place listed only because the
store holds a record of it is not one, so nothing of it can be set.
"""

from __future__ import annotations

from collections.abc import Collection
from enum import Enum
from typing import TYPE_CHECKING, Final

import structlog
from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.errors import (
    ConfigurationError,
    IdentityStoreError,
    PlaceSettingsStoreError,
    StartLevelRefusedError,
    ThingRecordStoreError,
)
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    OWNER_PERSON_ID,
    Account,
    IdentityKind,
    LinkAct,
    LinkActHow,
    PeopleSet,
    PlaceCarrier,
    PlaceSettings,
    PlaceString,
    PlaceView,
    ThingKey,
    ThingKind,
    Viewers,
    converted_viewers,
    derived_people,
    describe_untrusted,
    identity_kind,
    viewers_cover,
)
from ai_assistant.orchestration.approvals import APPROVALS_KIND
from ai_assistant.orchestration.channel_kinds import (
    ACCOUNT_PREFIX,
    Audience,
    place_channel,
    place_of,
)
from ai_assistant.orchestration.conversations import conversation_channel
from ai_assistant.orchestration.permission_check import place_connection
from ai_assistant.orchestration.task_scheduler import TASK_SCHEDULER_KIND
from ai_assistant.orchestration.telegram import TELEGRAM

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from ai_assistant.core.protocols import (
        ConversationStore,
        IdentityStore,
        PlaceSettingsStore,
        ThingRecordStore,
    )
    from ai_assistant.core.types import LinkWrite
    from ai_assistant.orchestration.bound_stores import Bound
    from ai_assistant.orchestration.channel_kinds import ChannelKind

__all__ = [
    "CONNECTION_ACCOUNT_KIND",
    "HOLDER_UNREAD",
    "PERSON_ACCOUNT_KINDS",
    "HolderUnread",
    "audience_of",
    "carrier_of",
    "connection_account",
    "conversation_places",
    "create_entity",
    "create_person",
    "declared_audience",
    "held_connections",
    "held_places",
    "kind_audience",
    "kind_of",
    "link_entity",
    "listing",
    "mark_trusted",
    "person_accounts",
    "refuse_persons_not_held",
    "resolved_strictly",
    "set_audience",
    "set_group",
    "set_starting_viewers",
    "start_level_now",
    "starting_viewers_now",
    "starting_viewers_of",
    "viewers_resolved",
    "whose_own",
    "withdraw_trust",
]

_log = structlog.get_logger(__name__)

#: The kinds declared in code, by channel type: what each declares is what §3:2 reads.
_DECLARED: Final[Mapping[str, ChannelKind]] = {
    one.channel_type: one for one in (TELEGRAM, TASK_SCHEDULER_KIND, APPROVALS_KIND)
}

#: The hub chat's channel type, which no ``ChannelKind`` declares and §3's table gives the
#: owner as its audience.
_HUB_CHAT: Final = "conversation"

#: The kinds of place the hub carries itself (ADR-0420 §8:3): a hub chat conversation, the
#: schedule and the approvals. Each has no carrier, whatever is linked to its connection.
_CARRIED_BY_THE_HUB: Final = frozenset(
    {_HUB_CHAT, TASK_SCHEDULER_KIND.channel_type, APPROVALS_KIND.channel_type}
)

#: The kind of the account a connection is linked by (ADR-0420 §8:8, §8:3, §3:3): one
#: account per connection, its identifier the connection as ADR-0376 §2:4 spells one, so a
#: connection has one name in thing records and in links, and is never a sender's account
#: on a channel kind (the coordinator's reading of §8:8, ruling R3 on PR #4085). An account
#: of this kind declares no most sureness (ADR-0366 §5:2), so a link of it reads at none
#: and is lowered by nothing, as the code reads any such kind; what sureness such a link
#: gives is #4086's.
CONNECTION_ACCOUNT_KIND: Final = "connection"


class HolderUnread(Enum):
    """Whose own a place is could not be read (ADR-0427 §3:3, §3:4, §6:1).

    Its connection has no record, its record cannot be read, no store of them is wired, or
    the place names no connection: no person's own, and a text into it that is no reply a
    broken call.
    """

    UNREAD = "unread"


#: The one value of :class:`HolderUnread`.
HOLDER_UNREAD: Final = HolderUnread.UNREAD

#: What a place string's kind is parted from its name by.
_SEPARATOR: Final = ":"

#: An account's kind, as a listing names it (§3's table: an email account, the search
#: account and the forecast alike).
_ACCOUNT: Final = ACCOUNT_PREFIX.removesuffix(_SEPARATOR)

#: The page that takes in every conversation in one read: the most ``recent`` admits
#: (``[0, 2**63)``). One read, not offset pages, because the order is by last activity,
#: which moves while a listing pages through it: a conversation made active between two
#: pages moves onto one already read, and offset paging would then miss it.
_EVERY: Final = 2**63 - 1

_PLACE: Final = TypeAdapter[str](PlaceString)


def kind_of(place: str) -> str:
    """What kind of place ``place`` is, as the listing names it (ADR-0393 §3:6).

    Its channel type, or ``account`` for an account (ADR-0364 §3:6).

    Args:
        place: The place, by its place string.

    Returns:
        Its kind.
    """
    if place.startswith(ACCOUNT_PREFIX):
        return _ACCOUNT
    return place.partition(_SEPARATOR)[0]


def audience_of(place: str) -> PeopleSet:
    """The audience of the place ``place`` names, as its kind declares it (ADR-0393 §3:2).

    A kind declared in code says it on its ``ChannelKind``: private is the owner, and a
    kind declaring none is anyone. A kind no ``ChannelKind`` declares reads as §3's table
    gives it: the hub chat and every account are the owner's; any other channel, such as
    an informational event's, is anyone.

    Args:
        place: The place, by its place string.

    Returns:
        Its audience.
    """
    return kind_audience(kind_of(place))


def kind_audience(kind: str) -> PeopleSet:
    """The audience every place of ``kind`` has, as :func:`audience_of` reads it (§3:2).

    What the check of a send reads for the line's chat a card is posted into (ADR-0396
    §3:3), which is the line's kind's whichever chat the line names.

    Args:
        kind: The place's kind, as :func:`kind_of` names it.

    Returns:
        Its audience.
    """
    declared = _DECLARED.get(kind)
    if declared is not None:
        private = declared.audience is Audience.PRIVATE
    else:
        private = kind in {_HUB_CHAT, _ACCOUNT}
    return PeopleSet.owner() if private else PeopleSet.anyone()


def held_places(held: Iterable[ThingKey]) -> frozenset[str]:
    """The places among the connections the hub holds as it starts (ADR-0381 §2:1).

    Each connection that is a place string: the line's chat, the schedule, the approvals
    and each account connection. The system's own chat is one connection, spelled as no
    place is, and its places are its conversations; a source is no connection.

    Args:
        held: The things the hub holds, as their records are keyed.

    Returns:
        Their place strings.
    """
    places: set[str] = set()
    for one in held:
        if one.kind is not ThingKind.CONNECTION:
            continue
        try:
            places.add(_PLACE.validate_python(one.identifier))
        except ValidationError:
            continue
    return frozenset(places)


async def conversation_places(conversations: Bound[ConversationStore]) -> tuple[str, ...]:
    """Each conversation the store holds, as its place string, in one read.

    ``conversations`` is the conversation store bound to the owner's sight (ADR-0385
    §3:1), so a conversation that sight does not see, or one stamped deleted, is not one.
    One read of the whole ordered sequence, so no conversation made active while the
    listing is read can be skipped, as one between two offset pages could (:data:`_EVERY`).

    Args:
        conversations: The conversation store, bound to the owner's sight.

    Returns:
        Each conversation's place, once.

    Raises:
        ConversationStoreError: If the store cannot be read.
    """
    every = await conversations.recent(limit=_EVERY, offset=0)
    return tuple(dict.fromkeys(place_of(conversation_channel(one.id)) for one in every))


def held_connections(held: Iterable[ThingKey]) -> frozenset[str]:
    """The connections among the things the hub holds as it starts (ADR-0381 §2:1).

    The system's own chat, the line's chat, the schedule, the approvals and each account
    connection, each as ADR-0376 §2:4 spells it: what ``link_entity`` may tie to an entity
    (ADR-0420 §8:8), and what the deploy links the providers' entities to (§14's step 5).

    Args:
        held: The things the hub holds, as their records are keyed.

    Returns:
        Their connections' spellings.
    """
    return frozenset(one.identifier for one in held if one.kind is ThingKind.CONNECTION)


def connection_account(connection: str) -> Account:
    """The account a connection is linked to its carrier or provider by (ADR-0420 §8:8).

    ``Account(kind="connection", identifier=connection)``: one per connection, named as
    a thing record names it, and never a sender's account on any channel kind. What
    ``link_entity`` links and what a place's carrier is looked up by (§8:3), and what the
    way out's provider look-up (§3:3) is to read.

    Args:
        connection: The connection, as ADR-0376 §2:4 spells one.

    Returns:
        Its account.
    """
    return Account(kind=CONNECTION_ACCOUNT_KIND, identifier=connection)


def declared_audience(place: str) -> Viewers:
    """The audience ``place``'s kind declares (ADR-0420 §8:2), as viewers.

    :func:`audience_of`'s people set, converted: the owner, or anyone.

    Args:
        place: The place, by its place string.

    Returns:
        Its declared audience.
    """
    return converted_viewers(audience_of(place))


async def carrier_of(identities: IdentityStore | None, place: str) -> PlaceCarrier:
    """``place``'s carrier (ADR-0420 §8:3).

    The hub, for a place the hub carries itself, whatever is linked; for any other, the
    entity a standing link ties the account of the place's connection to
    (:func:`connection_account`), or unidentified where none is, where the place names no
    connection, where the link ties it to an identity that is no entity, or where no
    identity store is wired.

    Args:
        identities: The identity store, or ``None`` where none is wired.
        place: The place, by its place string.

    Returns:
        Its carrier.

    Raises:
        IdentityStoreError: If the identity store cannot be read.
    """
    if kind_of(place) in _CARRIED_BY_THE_HUB:
        return PlaceCarrier.hub()
    connection = place_connection(place)
    if connection is None or identities is None:
        return PlaceCarrier.unidentified()
    link = await identities.find_link(connection_account(connection))
    if link is None or identity_kind(link.person_id) is not IdentityKind.ENTITY:
        return PlaceCarrier.unidentified()
    return PlaceCarrier.of(link.person_id)


def _viewers_of_both(first: Viewers, second: Viewers) -> Viewers:
    """The viewers of both (ADR-0372 §2:2): anyone where either is, else each named."""
    if first.is_anyone or second.is_anyone:
        return Viewers.anyone()
    return Viewers.named((*first.names, *second.names))


def _audience(place: str, settings: PlaceSettings | None) -> Viewers:
    """``place``'s audience: its record's where one is set, else its kind's (§8:2)."""
    if settings is not None and settings.audience is not None:
        return settings.audience
    return declared_audience(place)


def _with_carrier(audience: Viewers, carrier: PlaceCarrier) -> Viewers:
    """An audience with its carrier (§8:3): an unidentified carrier names no one."""
    return _viewers_of_both(audience, Viewers.named(carrier.named))


def starting_viewers_of(
    place: str, settings: PlaceSettings | None, carrier: PlaceCarrier
) -> Viewers:
    """``place``'s starting viewers, as the hub reads them, groups named (ADR-0420 §8).

    With a record, its starting viewers together with the place's audience and carrier,
    which is how a record whose starting viewers leave either out is read (§8:11, ADR-0372
    §2:2's second sentence). With none, its audience with its carrier and
    ``group:common-providers`` (ADR-0424 §3:1), or anyone where its audience is anyone
    (§3:4).

    Args:
        place: The place, by its place string.
        settings: Its record, or ``None`` where it has none.
        carrier: Its carrier.

    Returns:
        Its starting viewers.
    """
    audience = _with_carrier(_audience(place, settings), carrier)
    if settings is not None:
        return _viewers_of_both(settings.starting_viewers, audience)
    if audience.is_anyone:
        return audience
    return Viewers.named((*audience.names, COMMON_PROVIDERS_GROUP_ID))


def _view(place: str, settings: PlaceSettings | None, carrier: PlaceCarrier) -> PlaceView:
    """One place as the listing shows it."""
    return PlaceView(
        place=place,
        kind=kind_of(place),
        audience=_audience(place, settings),
        carrier=carrier,
        starting_viewers=starting_viewers_of(place, settings, carrier),
    )


async def _settings_or_fault(
    store: PlaceSettingsStore | None, place: str, *, stage: str
) -> tuple[PlaceSettings | None, bool]:
    """``place``'s record, and whether it was read; a fault or a refusal is logged."""
    if store is None:
        return None, True
    try:
        return await store.settings(place), True
    except PlaceSettingsStoreError, ValueError:
        _log.warning("start_level_unread", stage=stage, reason="store_failed")
        return None, False


async def starting_viewers_now(
    store: PlaceSettingsStore | None, identities: IdentityStore | None, place: str
) -> Viewers:
    """``place``'s starting viewers as they stand now, groups named (ADR-0424 §6:1).

    What a hub chat message's and a line update's stamps are fixed from when the hub first
    takes each in (ADR-0393 §5:1, ADR-0417 §6), the fixing code naming each group's
    members in its place (:func:`viewers_resolved`). As :func:`starting_viewers_of` reads
    them; a store not wired reads as a place with no record. A fault reading the store, or
    a place string it refuses, reads the place at no one, and a fault reading its carrier
    reads it as naming no one: never wider than the place could be, since its audience may
    have been set narrower than its kind declares (§8:1). Each fault is logged.

    Args:
        store: The store of place settings, or ``None`` where none is wired.
        identities: The identity store, or ``None`` where none is wired.
        place: The place, by its place string.

    Returns:
        Its starting viewers now.
    """
    settings, read = await _settings_or_fault(store, place, stage="intake")
    if not read:
        return Viewers.no_one()
    try:
        carrier = await carrier_of(identities, place)
    except IdentityStoreError:
        _log.warning("carrier_unread", stage="intake", reason="store_failed")
        carrier = PlaceCarrier.unidentified()
    return starting_viewers_of(place, settings, carrier)


async def start_level_now(store: PlaceSettingsStore | None, place: str) -> PeopleSet:
    """``place``'s start level as it stands now: an event's label (ADR-0393 §5:2).

    The persons its starting viewers name, as :func:`starting_viewers_now` reads them
    (:func:`~ai_assistant.core.types.derived_people`): entities, a carrier among them, and
    groups left out, so a place with no record reads at its audience's persons, as it did
    before ADR-0424 §3:1 gave it the common providers. Read once, when the hub first takes
    an input in, and recorded. A fault reading the store, or a place string the store
    refuses, reads as no one, never wider than the place could be (its audience may have
    been set narrower than its kind declares); the fault is logged.

    Args:
        store: The store of place settings, or ``None`` where none is wired.
        place: The place, by its place string.

    Returns:
        Its start level now.
    """
    settings, read = await _settings_or_fault(store, place, stage="intake")
    if not read:
        return PeopleSet.no_one()
    return derived_people(starting_viewers_of(place, settings, PlaceCarrier.unidentified()))


async def viewers_resolved(identities: IdentityStore | None, viewers: Viewers) -> Viewers:
    """``viewers`` with each group they name replaced by its members now (ADR-0417 §3:7).

    A stamp's viewers name no group: the code that fixes a stamp names the group's members
    then, and resolving them needs the identity store, so it is the fixing code's and never
    ``core``'s (the review's architecture 11 on tree ``15fa636afaf0``; the PR's reading 98
    gives way). Each group is read through ``identities``
    (:meth:`~ai_assistant.core.protocols.IdentityStore.group`), its present members, persons
    and entities, taking its place. A group the store holds none of, a store not wired, or
    a fault reading it, gives no members: narrower than who the group denotes, never wider;
    the fault is logged.

    Args:
        identities: The identity store, or ``None`` where none is wired.
        viewers: Viewers that may name groups.

    Returns:
        Viewers naming no group.
    """
    if viewers.is_anyone or not viewers.groups:
        return viewers
    names = [one for one in viewers.names if one not in viewers.groups]
    for group_id in viewers.groups:
        if identities is None:
            continue
        try:
            group = await identities.group(group_id)
        except IdentityStoreError, ValueError:
            _log.warning("group_members_unread", stage="intake", reason="store_failed")
            continue
        if group is not None:
            names.extend(group.members)
    return Viewers.named(dict.fromkeys(names))


async def _members_strictly(
    identities: IdentityStore | None, *viewers: Viewers
) -> dict[str, tuple[str, ...]]:
    """Each group ``viewers`` name, read once, with its present members (§2:2).

    For the refusals of §8:4, which a narrower reading would let through: a group the store
    holds none of gives no members, a store not wired holds no group, and a fault is raised.
    Each group is read once for one decision, so both sides of a covering see one
    membership, whatever a concurrent change of it does.

    Raises:
        IdentityStoreError: If the identity store cannot be read.
    """
    members: dict[str, tuple[str, ...]] = {}
    for one in viewers:
        for group_id in one.groups:
            if group_id in members:
                continue
            group = None if identities is None else await identities.group(group_id)
            members[group_id] = () if group is None else tuple(group.members)
    return members


def _resolved_by(members: dict[str, tuple[str, ...]], viewers: Viewers) -> Viewers:
    """``viewers`` with each group replaced by the members read for it."""
    if viewers.is_anyone or not viewers.groups:
        return viewers
    names = [one for one in viewers.names if one not in viewers.groups]
    for group_id in viewers.groups:
        names.extend(members[group_id])
    return Viewers.named(dict.fromkeys(names))


async def resolved_strictly(identities: IdentityStore | None, viewers: Viewers) -> Viewers:
    """``viewers`` with each group replaced by its present members, read strictly (§2:2).

    The reading the refusals of a command's viewers take (ADR-0443 §5:1, §5:2), as
    :func:`_covers` takes it for §8:4's: a group the store holds none of gives no members,
    a store not wired holds no group, and a fault is raised rather than read as no
    members, so a fault never narrows the viewers a person named into a refusal of them,
    or into a stamp narrower than they named.

    Args:
        identities: The identity store, or ``None`` where none is wired.
        viewers: Viewers that may name groups.

    Returns:
        Viewers naming no group.

    Raises:
        IdentityStoreError: If the identity store cannot be read.
    """
    return _resolved_by(await _members_strictly(identities, viewers), viewers)


async def _covers(identities: IdentityStore | None, outer: Viewers, inner: Viewers) -> bool:
    """Whether ``outer`` covers ``inner`` once each group is resolved (§2:1, §2:2).

    Each group either names is read once, and both sides are resolved by that one reading.
    """
    members = await _members_strictly(identities, outer, inner)
    return viewers_cover(_resolved_by(members, outer), _resolved_by(members, inner))


async def whose_own(records: ThingRecordStore | None, place: str) -> str | HolderUnread | None:
    """The person whose own place ``place`` is, no one, or :data:`HOLDER_UNREAD`.

    ADR-0427 §3, §6:1: a place is a person's own because they hold it, read from the
    record of its connection (``place_connection``, then
    :meth:`~ai_assistant.core.protocols.ThingRecordStore.whose` under
    ``ThingKind.CONNECTION``), never from its audience, its start level or its starting
    viewers. Where that record names one person, that person; where it names no one
    person, ``None``. Where the place names no connection, no store is wired, its
    connection has no record, or the record cannot be read, :data:`HOLDER_UNREAD`, which
    the sorting of a ``send_text`` call reads as §3:4 has it; a fault is logged. Read when
    a text into the place is authorized.

    Args:
        records: The store of thing records, or ``None`` where none is wired.
        place: The place, by its place string.

    Returns:
        The person's id, ``None``, or :data:`HOLDER_UNREAD`.
    """
    connection = place_connection(place)
    if connection is None or records is None:
        return HOLDER_UNREAD
    try:
        record = await records.whose(ThingKey(kind=ThingKind.CONNECTION, identifier=connection))
    except ThingRecordStoreError, ValueError:
        _log.warning("holder_unread", stage="authorizing", reason="store_failed")
        return HOLDER_UNREAD
    if record is None:
        return HOLDER_UNREAD
    person = str(record.person)
    return person if identity_kind(person) is IdentityKind.PERSON else None


async def listing(
    store: PlaceSettingsStore,
    identities: IdentityStore | None,
    *,
    held: Iterable[str],
    conversations: Bound[ConversationStore],
) -> tuple[PlaceView, ...]:
    """Every place, each with its kind, audience, carrier and starting viewers (§8).

    Args:
        store: The store of place settings.
        identities: The identity store, or ``None`` where none is wired.
        held: The places among the connections the hub holds (:func:`held_places`).
        conversations: The conversation store, bound to the owner's sight.

    Returns:
        Each place the store holds a record of, each conversation and each held
        connection, once, ordered by place string.

    Raises:
        PlaceSettingsStoreError: If the store of place settings cannot be read.
        ConversationStoreError: If the conversation store cannot be read.
        IdentityStoreError: If the identity store cannot be read for a carrier.
    """
    recorded = {one.place: one for one in await store.export()}
    places = set(recorded) | set(held) | set(await conversation_places(conversations))
    return tuple(
        [
            _view(place, recorded.get(place), await carrier_of(identities, place))
            for place in sorted(places)
        ]
    )


async def _hub_has(
    place: str, *, held: Iterable[str], conversations: Bound[ConversationStore]
) -> bool:
    """Whether ``place`` names a place the hub has: a held connection or a conversation."""
    if place in set(held):
        return True
    channel = place_channel(place)
    if channel is None or channel.channel_type != _HUB_CHAT:
        return False
    return await conversations.get(channel.instance_id) is not None


async def _settable(
    store: PlaceSettingsStore,
    identities: IdentityStore | None,
    place: str,
    *,
    held: Iterable[str],
    conversations: Bound[ConversationStore],
) -> tuple[PlaceSettings | None, PlaceCarrier]:
    """``place``'s record and carrier, where it is a place the hub has.

    Raises:
        StartLevelRefusedError: If ``place`` names no place the hub has.
    """
    if not await _hub_has(place, held=held, conversations=conversations):
        msg = f"the assistant has no place {describe_untrusted(place)}"
        raise StartLevelRefusedError(msg)
    return await store.settings(place), await carrier_of(identities, place)


async def set_starting_viewers(  # noqa: PLR0913 — the act's two arguments and what it reads
    store: PlaceSettingsStore,
    identities: IdentityStore | None,
    place: str,
    viewers: Viewers,
    *,
    held: Iterable[str],
    conversations: Bound[ConversationStore],
) -> PlaceView:
    """Set ``place``'s starting viewers to ``viewers``, and nothing else (ADR-0420 §8:1).

    ``place`` and ``viewers`` are already checked well-formed
    (:func:`~ai_assistant.core.types.place_viewers_arguments`). The place is one the hub
    has, and each person the viewers name one the identity store holds (ADR-0429 §5:3), or
    it is refused having written nothing; the viewers cover its audience with its
    carrier, each group resolved to its present members, or they are refused (§8:4, §2:2).
    The store's one step then writes the record, changing no audience; a group and an
    explicit member are kept apart as named. **The caller serializes** this act and
    :func:`set_audience` on one store, so no write lands against settings other than those
    it was judged on: the record holds no rule of the covering, which needs the carrier and
    each group's members (§8:4).

    Args:
        store: The store of place settings.
        identities: The identity store, or ``None`` where none is wired.
        place: The place, by its place string.
        viewers: Its new starting viewers.
        held: The places among the connections the hub holds (:func:`held_places`).
        conversations: The conversation store, bound to the owner's sight.

    Returns:
        The place as now held.

    Raises:
        StartLevelRefusedError: If ``viewers`` name a person the identity store holds no
            identity for (ADR-0429 §5:3), or do not cover the place's audience with its
            carrier, or ``place`` names no place the hub has.
        PlaceSettingsStoreError: If the store of place settings cannot be read or written.
        ConversationStoreError: If the conversation store cannot be read.
        IdentityStoreError: If the identity store cannot be read.
    """
    settings, carrier = await _settable(
        store, identities, place, held=held, conversations=conversations
    )
    await refuse_persons_not_held(identities, viewers)
    audience = _with_carrier(_audience(place, settings), carrier)
    if not await _covers(identities, viewers, audience):
        msg = (
            f"the starting viewers of {describe_untrusted(place)} must cover its audience "
            "with its carrier (ADR-0420 §8:4)"
        )
        raise StartLevelRefusedError(msg)
    written = await store.set_starting_viewers(place, viewers)
    return _view(place, written, carrier)


async def set_audience(  # noqa: PLR0913 — the act's two arguments and what it reads
    store: PlaceSettingsStore,
    identities: IdentityStore | None,
    place: str,
    audience: Viewers,
    *,
    held: Iterable[str],
    conversations: Bound[ConversationStore],
) -> PlaceView:
    """Set ``place``'s audience to ``audience``, and nothing else (ADR-0420 §8:1).

    ``place`` and ``audience`` are already checked well-formed. The place is one the hub
    has, and each person the audience names one the identity store holds (ADR-0429 §5:3),
    or it is refused having written nothing; the audience with the carrier falls
    inside the place's starting viewers as they are read now, each group resolved to its
    present members, or it is refused (§8:4, §2:2, ADR-0414 §7:2). The store's one step
    then writes it; a place with no record gets one holding the starting viewers it was
    read at with none (ADR-0424 §3:1), so nothing else of it moves. **The caller
    serializes** this act and :func:`set_starting_viewers` on one store, as that function
    says.

    Args:
        store: The store of place settings.
        identities: The identity store, or ``None`` where none is wired.
        place: The place, by its place string.
        audience: Its new audience.
        held: The places among the connections the hub holds (:func:`held_places`).
        conversations: The conversation store, bound to the owner's sight.

    Returns:
        The place as now held.

    Raises:
        StartLevelRefusedError: If ``audience`` names a person the identity store holds
            no identity for (ADR-0429 §5:3), or with the carrier falls outside the place's
            starting viewers, or ``place`` names no place the hub has.
        PlaceSettingsStoreError: If the store of place settings cannot be read or written.
        ConversationStoreError: If the conversation store cannot be read.
        IdentityStoreError: If the identity store cannot be read.
    """
    settings, carrier = await _settable(
        store, identities, place, held=held, conversations=conversations
    )
    await refuse_persons_not_held(identities, audience)
    starting = starting_viewers_of(place, settings, carrier)
    if not await _covers(identities, starting, _with_carrier(audience, carrier)):
        msg = (
            f"the audience of {describe_untrusted(place)}, with its carrier, must fall inside "
            "its starting viewers (ADR-0420 §8:4)"
        )
        raise StartLevelRefusedError(msg)
    # A place with no record gets one holding the starting viewers it was read at, so
    # nothing else of it moves (ADR-0424 §3:1).
    written = await store.set_audience(place, audience, starting_viewers=starting)
    return _view(place, written, carrier)


# --- providers and trust marks (ADR-0420 §8:8, §8:12) -----------------------------------
#
# The owner's five commands on the identity store, each made with ``by`` the owner's
# identity and answering the store's member of the same intent, so the engine and the
# canonical fake answer them alike. Each argument is checked before the store is called.


def _wired(identities: IdentityStore | None) -> IdentityStore:
    """The identity store, or a wiring defect where none was handed in."""
    if identities is None:
        msg = "no identity store is wired"
        raise ConfigurationError(msg)
    return identities


async def create_entity(identities: IdentityStore | None) -> LinkWrite:
    """Mint an entity's identity, by the owner's command (§8:8).

    Raises:
        ConfigurationError: If no identity store is wired.
        IdentityStoreError: If the identity store cannot be written.
    """
    return await _wired(identities).create_entity(by=OWNER_PERSON_ID)


# --- a person with no access (ADR-0429 §3, §5:3) ----------------------------------------
#
# The owner's command that makes one, gated and recorded as ``create_entity`` is (§3:4),
# and §5:3's refusal of a person the identity store holds no identity for, wherever a
# command takes viewers: the two place commands above.

#: The kinds of account a person with no access is linked by (ADR-0429 §3:2): an email
#: address as the owner gives it, and a Telegram user id as the line reads one.
PERSON_ACCOUNT_KINDS: Final = frozenset({"email", "telegram"})


def person_accounts(accounts: object) -> tuple[Account, ...]:
    """``create_person``'s accounts, checked before any I/O (ADR-0429 §3:2, ADR-0085 §9).

    The one check the engine and the canonical fake each make, as the identity store makes
    it again: a collection, not a ``str``, of one valid ``Account`` at least, each of the
    kind ``email`` or ``telegram``, held verbatim, each once in the order first named. A
    model argument is validated again whole, since ``model_copy`` and ``model_construct``
    skip validation.

    Args:
        accounts: The value the command was handed.

    Returns:
        The accounts, each once.

    Raises:
        ValueError: If it is a ``str``, no collection or empty, or an account in it is no
            valid ``Account`` or of another kind.
    """
    if isinstance(accounts, str | bytes) or not isinstance(accounts, Collection):
        msg = f"accounts are a collection of accounts, got {describe_untrusted(accounts)}"
        raise ValueError(msg)
    # Each once, in the order first named: a dict, so a long collection is read in one pass.
    held: dict[Account, None] = {}
    for one in accounts:
        if not isinstance(one, Account):
            msg = f"an account is an Account, got {describe_untrusted(one)}"
            raise ValueError(msg)
        try:
            account = Account.model_validate(one.model_dump())
        except ValidationError as exc:
            msg = "an account is not a valid Account"
            raise ValueError(msg) from exc
        if account.kind not in PERSON_ACCOUNT_KINDS:
            msg = (
                "a person with no access is linked by an email address or a Telegram "
                f"account (ADR-0429 §3:2), not by a {describe_untrusted(account.kind)} one"
            )
            raise ValueError(msg)
        held.setdefault(account, None)
    if not held:
        msg = "accounts name one account at least (ADR-0429 §3:2)"
        raise ValueError(msg)
    return tuple(held)


async def create_person(
    identities: IdentityStore | None, accounts: tuple[Account, ...]
) -> LinkWrite:
    """Make a person with no access, by the owner's command (ADR-0429 §3:4).

    The accounts are already checked (:func:`person_accounts`). By
    :meth:`~ai_assistant.core.protocols.IdentityStore.create_person`, ``by`` the owner's
    identity, which links each account and lowers it to Unknown in its one step (§3:1).

    Raises:
        ConfigurationError: If no identity store is wired.
        IdentityStoreError: If the identity store cannot be read or written.
    """
    return await _wired(identities).create_person(accounts, by=OWNER_PERSON_ID)


async def refuse_persons_not_held(identities: IdentityStore | None, viewers: Viewers) -> None:
    """Refuse viewers naming a person the identity store holds no identity for (§5:3).

    ADR-0429 §5:3: wherever viewers come from a command, the code that takes them refuses
    such a person before anything is written. The owner's identity is held by every store
    from its creation (ADR-0366 §2:5), so it is read for none but the others; where no
    identity store is wired, none is held.

    Raises:
        StartLevelRefusedError: If one is named.
        IdentityStoreError: If the identity store cannot be read.
    """
    for person in viewers.persons:
        if person == OWNER_PERSON_ID:
            continue
        held = None if identities is None else await identities.identity(person)
        if held is None:
            msg = (
                f"the assistant holds no person {describe_untrusted(person)}; make one first "
                "(ADR-0429 §5:3)"
            )
            raise StartLevelRefusedError(msg)


async def link_entity(
    identities: IdentityStore | None,
    entity_id: str,
    connection: str,
    *,
    held: Collection[str],
) -> LinkWrite:
    """Tie the account of a connection the hub holds to an entity, by the owner's command.

    §8:8: by :meth:`~ai_assistant.core.protocols.IdentityStore.link`, from an act of
    ``LinkActHow.command`` made by the owner, which stands until a command ends it. The
    arguments are already checked well-formed
    (:func:`~ai_assistant.core.types.provider_entity`,
    :func:`~ai_assistant.core.types.connection_spelling`). Checked against nothing of §8:4 (§8:11).

    Args:
        identities: The identity store, or ``None`` where none is wired.
        entity_id: The entity.
        connection: The connection, as ADR-0376 §2:4 spells one.
        held: The connections the hub holds (:func:`held_connections`).

    Returns:
        What the store did.

    Raises:
        StartLevelRefusedError: If the hub holds no such connection; nothing is written.
        ConfigurationError: If no identity store is wired.
        IdentityStoreError: If the identity store cannot be read or written.
    """
    store = _wired(identities)
    if connection not in held:
        msg = f"the assistant holds no connection {describe_untrusted(connection)}"
        raise StartLevelRefusedError(msg)
    return await store.link(
        entity_id,
        connection_account(connection),
        act=LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID),
    )


async def set_group(
    identities: IdentityStore | None, group_id: str, members: tuple[str, ...]
) -> LinkWrite:
    """Set a group's members, by the owner's command (§8:8, §8:9).

    Checked against nothing of §8:4 (§8:11).

    Raises:
        ConfigurationError: If no identity store is wired.
        IdentityStoreError: If the identity store cannot be read or written.
    """
    return await _wired(identities).set_group_members(group_id, members, by=OWNER_PERSON_ID)


async def mark_trusted(identities: IdentityStore | None, entity_id: str) -> LinkWrite:
    """Record the owner's trust mark on an entity, by the owner's command (§8:12).

    Raises:
        ConfigurationError: If no identity store is wired.
        IdentityStoreError: If the identity store cannot be read or written.
    """
    return await _wired(identities).mark_trusted(entity_id, by=OWNER_PERSON_ID)


async def withdraw_trust(identities: IdentityStore | None, entity_id: str) -> LinkWrite:
    """Withdraw the owner's trust mark on an entity, by the owner's command (§8:12).

    Raises:
        ConfigurationError: If no identity store is wired.
        IdentityStoreError: If the identity store cannot be read or written.
    """
    return await _wired(identities).withdraw_trust(entity_id, by=OWNER_PERSON_ID)
