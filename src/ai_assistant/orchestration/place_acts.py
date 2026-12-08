"""The owner's two acts on a place: the listing and a start level (ADR-0393 §3:6, §3:7).

``AssistantEngine.places`` and ``AssistantEngine.set_start_level``, answered here over the
store of place settings (:class:`~ai_assistant.core.protocols.PlaceSettingsStore`), the
conversations the hub holds and the connections it holds as it starts, so the engine and
the canonical fake answer them alike. Neither decides any of it itself. The two calls are
the owner's own acts (ADR-0385 §7): nothing here is offered to a work, and no tool sets a
level (§3:7).

**A place's audience is what its kind declares** (§3:2, :func:`audience_of`), and nothing
derives it: the kinds declared in code, the line, the schedule and the approvals, say it on
their :class:`~ai_assistant.orchestration.channel_kinds.ChannelKind`, which this reads; the
hub chat and every account, which no ``ChannelKind`` declares, are the owner's, as §3's
table gives them; and a channel no kind declares, such as an informational event's, is
anyone.

**A place's start level is its record's, or its audience where it has none** (ADR-0372
§2:2). A record whose level does not take in the place's audience is read as the people of
both (§2:2): no write of :func:`set_level`'s makes one, but the store accepts no one and
any writable set, so this reads what it holds as the decision does rather than trusting it.

**Which places** (§3:6): each place the store holds a record of, each conversation the hub
holds and each connection it holds as it starts that is a place (:func:`held_places`): the
line's chat, the schedule, the approvals and each account connection. The system's own
chat is one connection, never a place: its places are its conversations.

**A message's audience label** (ADR-0393 §5:1, §5:2) is its place's start level when the
hub first takes it in, read here once (:func:`start_level_now`), and an input no person sent
records its place's start level when it arrived. A fault reading the store, or a store not
wired, reads as the place having no record, its audience, which is the narrowest level a
place can be set to (ADR-0372 §2:1): a label is never wider than the level could have been.

**A person's own place** (ADR-0411 §2:2, :func:`whose_own`) is one whose audience names
that person alone and whose start level is that audience, read when a text into it is
authorized; unlike a label, a fault reading the level reads the place as no person's own.

**A place the hub has** is one of those last two: a conversation the store holds, seen
through the store bound to the owner's sight, or a held connection. A place listed only
because the store holds a record of it is not one, so its level cannot be set.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import structlog
from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.errors import (
    IdentityStoreError,
    PlaceSettingsStoreError,
    StartLevelRefusedError,
)
from ai_assistant.core.types import (
    PeopleSet,
    PlaceString,
    PlaceView,
    ThingKind,
    Viewers,
    converted_viewers,
    derived_people,
    describe_untrusted,
)
from ai_assistant.orchestration.approvals import APPROVALS_KIND
from ai_assistant.orchestration.channel_kinds import (
    ACCOUNT_PREFIX,
    Audience,
    place_channel,
    place_of,
)
from ai_assistant.orchestration.conversations import conversation_channel
from ai_assistant.orchestration.task_scheduler import TASK_SCHEDULER_KIND
from ai_assistant.orchestration.telegram import TELEGRAM

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from ai_assistant.core.protocols import (
        ConversationStore,
        IdentityStore,
        PlaceSettingsStore,
    )
    from ai_assistant.core.types import ThingKey
    from ai_assistant.orchestration.bound_stores import Bound
    from ai_assistant.orchestration.channel_kinds import ChannelKind

__all__ = [
    "audience_of",
    "conversation_places",
    "held_places",
    "kind_audience",
    "kind_of",
    "listing",
    "set_level",
    "start_level_now",
    "viewers_resolved",
    "whose_own",
]

_log = structlog.get_logger(__name__)

#: The kinds declared in code, by channel type: what each declares is what §3:2 reads.
_DECLARED: Final[Mapping[str, ChannelKind]] = {
    one.channel_type: one for one in (TELEGRAM, TASK_SCHEDULER_KIND, APPROVALS_KIND)
}

#: The hub chat's channel type, which no ``ChannelKind`` declares and §3's table gives the
#: owner as its audience.
_HUB_CHAT: Final = "conversation"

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


def _people_of_both(first: PeopleSet, second: PeopleSet) -> PeopleSet:
    """The people of both sets (ADR-0372 §2:2): anyone where either is, else each named."""
    if first.is_anyone or second.is_anyone:
        return PeopleSet.anyone()
    return PeopleSet.named(
        people=(*first.people, *second.people), groups=(*first.groups, *second.groups)
    )


def _view(place: str, level: PeopleSet | None) -> PlaceView:
    """One place as the listing shows it, from its record's level or its having none."""
    audience = audience_of(place)
    start_level = audience if level is None else _people_of_both(audience, level)
    return PlaceView(place=place, kind=kind_of(place), audience=audience, start_level=start_level)


async def start_level_now(store: PlaceSettingsStore | None, place: str) -> PeopleSet:
    """``place``'s start level as it stands now: a message's label there (ADR-0393 §5:1).

    Its record's, read as :func:`listing` reads it, or its audience where it has none
    (ADR-0372 §2:2). Read once, when the hub first takes a message in, and recorded: every
    later reader reads the recorded label, never this again (§5:1). A store not wired, a
    place string the store refuses, or a fault reading it, reads as no record, so as its
    audience, the narrowest a place's level can be (ADR-0372 §2:1); the fault is logged.

    Args:
        store: The store of place settings, or ``None`` where none is wired.
        place: The place, by its place string.

    Returns:
        Its start level now.
    """
    if store is None:
        return audience_of(place)
    try:
        settings = await store.settings(place)
    except PlaceSettingsStoreError, ValueError:
        _log.warning("start_level_unread", stage="intake", reason="store_failed")
        return audience_of(place)
    return _view(place, None if settings is None else settings.start_level).start_level


def _viewers_of_both(first: Viewers, second: Viewers) -> Viewers:
    """The viewers of both (ADR-0372 §2:2, as :func:`_people_of_both` reads a people set)."""
    if first.is_anyone or second.is_anyone:
        return Viewers.anyone()
    return Viewers.named((*first.names, *second.names))


async def starting_viewers_now(store: PlaceSettingsStore | None, place: str) -> Viewers:
    """``place``'s starting viewers as they stand now: an update's (ADR-0417 §6).

    :func:`start_level_now` in viewers, so nothing its record holds is lost on the way:
    its record's starting viewers with its audience (ADR-0372 §2:2), or its audience where
    it has none, entities and groups kept as the record holds them (ADR-0417 §6's
    ``TelegramUpdateLabel`` row). A store not wired, a place string the store refuses, or a
    fault reading it, reads as no record, so as its audience; the fault is logged.

    Args:
        store: The store of place settings, or ``None`` where none is wired.
        place: The place, by its place string.

    Returns:
        Its starting viewers now.
    """
    audience = converted_viewers(audience_of(place))
    if store is None:
        return audience
    try:
        settings = await store.settings(place)
    except PlaceSettingsStoreError, ValueError:
        _log.warning("start_level_unread", stage="intake", reason="store_failed")
        return audience
    if settings is None:
        return audience
    return _viewers_of_both(audience, settings.starting_viewers)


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


def _the_one_person(people: PeopleSet) -> str | None:
    """The one person ``people`` names, where it names one and no other person and no group."""
    if people.is_anyone or people.groups or len(people.people) != 1:
        return None
    return people.people[0]


async def whose_own(store: PlaceSettingsStore | None, place: str) -> str | None:
    """The person whose own place ``place`` is, or ``None`` where it is no person's own.

    ADR-0411 §2:2: a place is a person's own where its audience (ADR-0393 §3:2,
    :func:`audience_of`) names that person and no other person and no group, and its start
    level (ADR-0372 §2:1) is that audience, not set wider. The start level is read as
    :func:`start_level_now` reads it, now, save that a fault reading it, or a place string
    the store refuses, reads the place as no person's own, failing closed where
    :func:`start_level_now` reads the narrowest level; a hub with no store of place
    settings holds every place at its audience (ADR-0372 §2:2). Nothing is read for a place
    whose audience names no one person.

    Args:
        store: The store of place settings, or ``None`` where none is wired.
        place: The place, by its place string.

    Returns:
        The person's id, or ``None``.
    """
    audience = audience_of(place)
    person = _the_one_person(audience)
    if person is None:
        return None
    if store is None:
        return person
    try:
        settings = await store.settings(place)
    except PlaceSettingsStoreError, ValueError:
        _log.warning("start_level_unread", stage="authorizing", reason="store_failed")
        return None
    level = _view(place, None if settings is None else settings.start_level).start_level
    return person if level == audience else None


async def listing(
    store: PlaceSettingsStore,
    *,
    held: Iterable[str],
    conversations: Bound[ConversationStore],
) -> tuple[PlaceView, ...]:
    """Every place, each with its kind, its audience and its start level (§3:6).

    Args:
        store: The store of place settings.
        held: The places among the connections the hub holds (:func:`held_places`).
        conversations: The conversation store, bound to the owner's sight.

    Returns:
        Each place the store holds a record of, each conversation and each held
        connection, once, ordered by place string.

    Raises:
        PlaceSettingsStoreError: If the store of place settings cannot be read.
        ConversationStoreError: If the conversation store cannot be read.
    """
    recorded = {one.place: one.start_level for one in await store.export()}
    places = set(recorded) | set(held) | set(await conversation_places(conversations))
    return tuple(_view(place, recorded.get(place)) for place in sorted(places))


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


async def set_level(
    store: PlaceSettingsStore,
    place: str,
    viewers: Viewers,
    *,
    held: Iterable[str],
    conversations: Bound[ConversationStore],
) -> PlaceView:
    """Set ``place``'s start level to ``viewers``, and nothing else (§3:6).

    ``place`` and ``viewers`` are already checked well-formed
    (:func:`~ai_assistant.core.types.start_level_arguments`). The record stores them as
    the place's starting viewers (ADR-0417 §6), and the level they give
    (:func:`~ai_assistant.core.types.derived_people`, §9:2) is judged as before: the place's
    own audience or anyone, or it is refused before anything is read (ADR-0372 §2:1);
    the place is one the hub has, or it is refused having written nothing. The store's
    one step then writes the record, changing no audience and writing no lapse (§3:5).

    Args:
        store: The store of place settings.
        place: The place, by its place string.
        viewers: Its new starting viewers.
        held: The places among the connections the hub holds (:func:`held_places`).
        conversations: The conversation store, bound to the owner's sight.

    Returns:
        The place as now held.

    Raises:
        StartLevelRefusedError: If ``viewers`` give neither the place's audience nor anyone,
            or ``place`` names no place the hub has.
        PlaceSettingsStoreError: If the store cannot be read or written.
        ConversationStoreError: If the conversation store cannot be read.
    """
    audience = audience_of(place)
    level = derived_people(viewers)
    if not (level.is_anyone or level == audience):
        msg = (
            f"the start level of {describe_untrusted(place)} can be only its own audience or anyone"
        )
        raise StartLevelRefusedError(msg)
    if not await _hub_has(place, held=held, conversations=conversations):
        msg = f"the assistant has no place {describe_untrusted(place)}"
        raise StartLevelRefusedError(msg)
    settings = await store.set_start_level(place, viewers)
    return _view(place, settings.start_level)
