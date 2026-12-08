"""A canonical :class:`~ai_assistant.core.protocols.IdentityStore` fake (ADR-0366 §2, §3).

The shared test double for the hub's identities, their links, groups and trust marks
(ADR-0417 §5), so the lanes that decide who sent an input from a link, and those that
list and lower links, can exercise links, lowerings and a store that fails without a
file. It keeps everything in memory and follows the contract's every rule, so a
consumer's test sees what the store would do.

**It holds the owner, the hub and the common providers from the start** (§2:5; ADR-0417
§5:2, §5:4): built, it holds :data:`~ai_assistant.core.types.OWNER_PERSON_ID`,
:data:`~ai_assistant.core.types.HUB_ENTITY_ID` and
:data:`~ai_assistant.core.types.COMMON_PROVIDERS_GROUP_ID`, with no member, all created at
its clock's first reading, and links each configured account to the owner by the owner's
``configured`` act, in the order given, as the store does when it opens.
:meth:`FakeIdentityStore.reopen` follows a new configuration as the store does when it is
opened again: it ends each configured link whose account is no longer named, and links
each one newly named.

**It mints each record's id once**: an id ``new_id`` mints that an identity, a link or a
lowering the store holds already carries is a store fault, raised before anything
changes.

**What only a test can ask of it.** :meth:`FakeIdentityStore.fail_next` makes the next
member called raise :class:`~ai_assistant.core.errors.IdentityStoreError` before it
reads or writes anything, as a store fault would. :meth:`FakeIdentityStore.hold_identity`
gives it a second identity with no link and no maker, which no member of the contract adds:
``create_person`` makes a person with no access only with their accounts linked and lowered
(ADR-0429 §3:1). So a test can reach the rules that name someone other than the owner: who
may lower a link and who may withdraw a lowering (§5:5).

Every member runs to its end without awaiting, so on one event loop each is one
indivisible step, which is the exclusion the contract asks of it.
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import UTC, datetime
from itertools import count
from typing import TYPE_CHECKING, Final, final

from pydantic import BaseModel, ValidationError

from ai_assistant.core.channel_validation import most_sureness
from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.errors import IdentityStoreError
from ai_assistant.core.types import (
    ANYONE_GROUP_ID,
    COMMON_PROVIDERS_GROUP_ID,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    Account,
    Group,
    GroupChange,
    Identity,
    IdentityExport,
    IdentityKind,
    Link,
    LinkAct,
    LinkActHow,
    LinkRefusal,
    LinkWrite,
    LinkWriteKind,
    Lowering,
    Sureness,
    TrustMark,
    Unknown,
    describe_untrusted,
    encodable_text,
    identity_kind,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

__all__ = ["FakeIdentityStore"]

#: The act every configured account is linked by: the owner's own configuration.
_CONFIGURED: Final = LinkAct(how=LinkActHow.CONFIGURED, by=OWNER_PERSON_ID)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _refused(refusal: LinkRefusal) -> LinkWrite:
    return LinkWrite(kind=LinkWriteKind.REFUSED, refusal=refusal)


def _checked(value: object, *, name: str) -> str:
    """A non-blank ``str`` with a UTF-8 encoding, or a ``ValueError`` before anything is read."""
    if not isinstance(value, str) or not value.strip():
        msg = f"{name} must be a non-blank str, got {describe_untrusted(value)}"
        raise ValueError(msg)
    try:
        return encodable_text(value)
    except ValueError as exc:
        msg = f"{name} must be text with a UTF-8 encoding"
        raise ValueError(msg) from exc


def _validated[M: BaseModel](value: object, kind: type[M], *, name: str) -> M:
    """``value`` as a ``kind`` whose every field passes validation, or a ``ValueError``.

    An instance is not proof of its own validity: ``model_copy(update=…)`` and
    ``model_construct`` skip validation, so the instance's contents are validated again.
    """
    if not isinstance(value, kind):
        msg = f"{name} must be a {kind.__name__}, got {describe_untrusted(value)}"
        raise ValueError(msg)
    try:
        return kind.model_validate(value.model_dump())
    except ValidationError as exc:
        msg = f"{name} is not a valid {kind.__name__}"
        raise ValueError(msg) from exc


def _lowered_to(value: object) -> Sureness | Unknown:
    """``weak`` or Unknown, or a ``ValueError`` before anything is read (ADR-0417 §5:5)."""
    if value is Sureness.WEAK or value is UNKNOWN:
        return value
    msg = f"level must be Sureness.WEAK or UNKNOWN (ADR-0417 §5:5), got {describe_untrusted(value)}"
    raise ValueError(msg)


def _identifier(value: object, *, name: str, kinds: Collection[IdentityKind]) -> str:
    """A non-blank identifier of one of ``kinds``, or a ``ValueError`` (ADR-0417 §3:1)."""
    checked = _checked(value, name=name)
    try:
        kind = identity_kind(checked)
    except ValueError as exc:
        msg = f"{name} must be an identifier <kind>:<name> (ADR-0417 §3:1)"
        raise ValueError(msg) from exc
    if kind not in kinds:
        allowed = " or ".join(sorted(one.value for one in kinds))
        msg = f"{name} must be a {allowed}'s identifier, not a {kind.value}'s"
        raise ValueError(msg)
    return checked


def _person(value: object, *, name: str) -> str:
    return _identifier(value, name=name, kinds=(IdentityKind.PERSON,))


def _speaker(value: object, *, name: str) -> str:
    return _identifier(value, name=name, kinds=(IdentityKind.PERSON, IdentityKind.ENTITY))


def _stored_group(value: object) -> str:
    group_id = _identifier(value, name="group_id", kinds=(IdentityKind.GROUP,))
    if group_id == ANYONE_GROUP_ID:
        msg = "group_id must not be group:anyone, which is not stored (ADR-0417 §5:8)"
        raise ValueError(msg)
    return group_id


def _trusted_entity(value: object) -> str:
    entity_id = _identifier(value, name="entity_id", kinds=(IdentityKind.ENTITY,))
    if entity_id == HUB_ENTITY_ID:
        msg = "entity_id must not be the hub's, which every requester trusts (ADR-0417 §5:7)"
        raise ValueError(msg)
    return entity_id


def _members(value: object) -> tuple[str, ...]:
    """A group's members, each once in code-point order (ADR-0417 §5:3), or a ``ValueError``."""
    if isinstance(value, str | bytes) or not isinstance(value, Collection):
        msg = f"members must be a collection of identifiers, got {describe_untrusted(value)}"
        raise ValueError(msg)
    return tuple(sorted({_speaker(one, name="members") for one in value}))


#: The kinds of account a person with no access is linked by (ADR-0429 §3:2).
_PERSON_ACCOUNT_KINDS: Final = frozenset({"email", "telegram"})


def _person_accounts(value: object) -> tuple[Account, ...]:
    """``create_person``'s accounts, each once in the order first named (ADR-0429 §3:2).

    Raises:
        ValueError: Before anything is read, if ``value`` is a ``str``, no collection or
            empty, or an account in it is no valid ``Account`` or of a kind but ``email``
            and ``telegram``.
    """
    if isinstance(value, str | bytes) or not isinstance(value, Collection):
        msg = f"accounts must be a collection of accounts, got {describe_untrusted(value)}"
        raise ValueError(msg)
    # Each once, in the order first named: a dict, so a long collection is read in one pass.
    held: dict[Account, None] = {}
    for one in value:
        account = _validated(one, Account, name="an account")
        if account.kind not in _PERSON_ACCOUNT_KINDS:
            msg = (
                "a person with no access is linked by an email address or a Telegram "
                f"account (ADR-0429 §3:2), not by a {describe_untrusted(account.kind)} one"
            )
            raise ValueError(msg)
        held.setdefault(account, None)
    if not held:
        msg = "accounts must name one account at least (ADR-0429 §3:2)"
        raise ValueError(msg)
    return tuple(held)


def _configured(configured: Sequence[Account]) -> tuple[Account, ...]:
    return tuple(_validated(one, Account, name="a configured account") for one in configured)


@final
class FakeIdentityStore:
    """An in-memory identity store holding the owner (ADR-0366 §2:5, §3, §5:5)."""

    def __init__(
        self,
        *,
        configured: Sequence[Account] = (),
        now: Callable[[], datetime] = _utcnow,
        new_id: Callable[[str], str] | None = None,
    ) -> None:
        """Build the store as opened: the owner, with each configured account linked.

        Args:
            configured: The accounts the owner's configuration names, each linked to the
                owner by a ``configured`` act of the owner's, in the order given; one
                named twice is linked once.
            now: The clock every instant the store records is read from.
            new_id: Mints a record's id from its kind (``link``, ``lowering``,
                ``entity`` or ``person``); sequential per kind where ``None``. An id it
                mints that a held record carries, an entity's that is not
                ``entity:<name>`` or a person's that is not ``person:<name>``, is refused
                as a store fault.

        Raises:
            ValueError: If an entry of ``configured`` is not a valid ``Account``.
            IdentityStoreError: If a clock reading is not an aware instant, or an id is
                minted twice, as the store's opening would fail.
        """
        accounts = _configured(configured)
        # ADR-0026 §2: every reading aware and converted to UTC, checked where it is read.
        self._clock = checked_clock(now, owner="FakeIdentityStore")
        numbers: dict[str, count[int]] = {}
        self._new_id = new_id or (lambda kind: f"{kind}:{next(numbers.setdefault(kind, count(1)))}")
        created = self._now()
        # Each identity's instant and maker, in the order created: the three a store
        # first created holds, at one reading (ADR-0417 §5:2, §5:4).
        self._identities: dict[str, tuple[datetime, str | None]] = {
            OWNER_PERSON_ID: (created, None),
            HUB_ENTITY_ID: (created, None),
            COMMON_PROVIDERS_GROUP_ID: (created, None),
        }
        self._links: dict[str, Link] = {}
        self._changes: list[tuple[str, GroupChange]] = []
        self._marks: list[TrustMark] = []
        self._fail = False
        self._unreadable: Account | None = None
        self._follow(accounts)

    def _now(self) -> datetime:
        """One reading of the clock, taken before the write it dates changes anything.

        Raises:
            IdentityStoreError: If the reading is not an aware instant (ADR-0026 §4).
        """
        try:
            return self._clock()
        except ClockReadingError as exc:
            msg = f"the identity store cannot record its clock's reading: {exc}"
            raise IdentityStoreError(msg) from exc

    def fail_next(self) -> None:
        """Make the next member called raise ``IdentityStoreError``, touching nothing."""
        self._fail = True

    def fail_reads_of(self, account: Account | None) -> None:
        """Make every ``find_link`` of ``account`` raise ``IdentityStoreError`` until cleared.

        A message's links may be read more than once, as a hub chat message's are, at its
        transcript write for its say and level (ADR-0395 §3:1) and again when its reader
        takes it in: this fails each of them, and only them. ``None`` clears it.

        Args:
            account: The account whose reads fail; ``None`` for none.
        """
        self._unreadable = account

    def hold_identity(self, person_id: str) -> None:
        """Hold a second person's identity, for a test of a rule naming someone but the owner.

        No member of the contract adds a person with no link: ``create_person`` links and
        lowers each of their accounts in the same step (ADR-0429 §3:1). This holds one
        bare, so a test can reach §5:5's refusals with a link of its own choosing.

        Args:
            person_id: The identity's id, a person's; one already held is left as it is.

        Raises:
            ValueError: If ``person_id`` is not a person's identifier.
            IdentityStoreError: If the clock's reading is not an aware instant.
        """
        person = _person(person_id, name="person_id")
        if person not in self._identities:
            self._identities[person] = (self._now(), None)

    def reopen(self, *, configured: Sequence[Account] = ()) -> None:
        """Follow ``configured`` as the store does when it is opened again, in one step.

        Args:
            configured: The accounts the owner's configuration names now.

        Raises:
            ValueError: If an entry of ``configured`` is not a valid ``Account``.
            IdentityStoreError: If a clock reading is not an aware instant, or an id is
                minted twice; nothing is changed.
        """
        accounts = _configured(configured)
        before = dict(self._links)
        try:
            self._follow(accounts)
        except BaseException:
            self._links = before
            raise

    def _follow(self, accounts: tuple[Account, ...]) -> None:
        """End the configured links ``accounts`` no longer names; link those no link holds."""
        at: datetime | None = None
        for link in list(self._links.values()):
            ended = link.act.how is LinkActHow.CONFIGURED and link.account not in accounts
            if link.standing and ended:
                at = at or self._now()
                self._links[link.id] = link.model_copy(update={"ended_at": at})
        for account in accounts:
            if self._standing_link(account) is None:
                self._add_link(OWNER_PERSON_ID, account, _CONFIGURED)

    def _fault(self) -> None:
        if self._fail:
            self._fail = False
            msg = "the fake identity store was told to fail"
            raise IdentityStoreError(msg)

    def _mint(self, kind: str) -> str:
        """A new record's id, never one a held identity, link or lowering carries.

        Raises:
            IdentityStoreError: If the id minted is not a non-blank encodable id, or is one
                a held record already carries.
        """
        try:
            minted = _checked(self._new_id(kind), name="a minted id")
        except ValueError as exc:
            msg = f"the identity store minted an id that is not one: {kind}"
            raise IdentityStoreError(msg) from exc
        held = {
            *self._identities,
            *self._links,
            *(lowering.id for link in self._links.values() for lowering in link.lowerings),
        }
        if minted in held:
            msg = f"the identity store minted an id a record already carries: {kind}"
            raise IdentityStoreError(msg)
        return minted

    def _standing_link(self, account: Account) -> Link | None:
        return next(
            (one for one in self._links.values() if one.standing and one.account == account),
            None,
        )

    def _add_link(self, person_id: str, account: Account, act: LinkAct) -> str:
        # Minted and read before anything held changes, so a fault changes nothing.
        link_id = self._mint("link")
        made = Link(id=link_id, person_id=person_id, account=account, act=act, made_at=self._now())
        self._links[link_id] = made
        return link_id

    def _lowering(self, lowering_id: str) -> tuple[Link, Lowering] | None:
        for link in self._links.values():
            for lowering in link.lowerings:
                if lowering.id == lowering_id:
                    return link, lowering
        return None

    # --- reads ------------------------------------------------------------------------

    def _identity(self, identity_id: str) -> Identity:
        created, by = self._identities[identity_id]
        return Identity(
            id=identity_id,
            kind=identity_kind(identity_id),
            created_at=created,
            created_by=by,
            links=tuple(one for one in self._links.values() if one.person_id == identity_id),
        )

    def _group(self, group_id: str) -> Group:
        changes = tuple(change for held, change in self._changes if held == group_id)
        return Group(id=group_id, members=changes[-1].members if changes else (), changes=changes)

    async def identity(self, identity_id: str) -> Identity | None:
        """Read one identity of any kind, with every link and lowering (ADR-0417 §5)."""
        held = _identifier(
            identity_id,
            name="identity_id",
            kinds=(IdentityKind.PERSON, IdentityKind.ENTITY, IdentityKind.GROUP),
        )
        self._fault()
        return self._identity(held) if held in self._identities else None

    async def group(self, group_id: str) -> Group | None:
        """Read one group's members and every change of them (ADR-0417 §5:3)."""
        held = _identifier(group_id, name="group_id", kinds=(IdentityKind.GROUP,))
        self._fault()
        return self._group(held) if held in self._identities else None

    async def trusted_by(self, person_id: str) -> tuple[str, ...]:
        """The entities ``person_id`` has marked trusted and not withdrawn (ADR-0417 §5:6)."""
        person = _person(person_id, name="person_id")
        self._fault()
        return tuple(one.entity for one in self._marks if one.person == person and one.standing)

    async def find_link(self, account: Account) -> Link | None:
        """Find the standing link ``account`` is tied to (ADR-0366 §4:1)."""
        checked = _validated(account, Account, name="account")
        self._fault()
        if self._unreadable is not None and checked == self._unreadable:
            msg = "the fake identity store was told to fail this account's reads"
            raise IdentityStoreError(msg)
        return self._standing_link(checked)

    async def export(self) -> IdentityExport:
        """Every record held (ADR-0004 §6, ADR-0417 §5)."""
        self._fault()
        identities = tuple(self._identity(one) for one in self._identities)
        return IdentityExport(
            identities=identities,
            groups=tuple(
                self._group(one.id) for one in identities if one.kind is IdentityKind.GROUP
            ),
            trust_marks=tuple(self._marks),
        )

    # --- writes -----------------------------------------------------------------------

    async def link(self, identity_id: str, account: Account, *, act: LinkAct) -> LinkWrite:
        """Tie ``account`` to a person's or an entity's identity from ``act`` (ADR-0366 §3:1)."""
        person = _speaker(identity_id, name="identity_id")
        checked = _validated(account, Account, name="account")
        made_by = _validated(act, LinkAct, name="act")
        _person(made_by.by, name="act.by")
        self._fault()
        if person not in self._identities or made_by.by not in self._identities:
            return _refused(LinkRefusal.UNKNOWN_PERSON)
        held = self._standing_link(checked)
        if held is not None:
            if held.person_id != person:
                return _refused(LinkRefusal.ALREADY_LINKED)
            return LinkWrite(kind=LinkWriteKind.UNCHANGED, record_id=held.id)
        return LinkWrite(
            kind=LinkWriteKind.WRITTEN, record_id=self._add_link(person, checked, made_by)
        )

    async def end_link(self, link_id: str) -> LinkWrite:
        """End a link whose act no longer stands, keeping it (ADR-0366 §3)."""
        held_id = _checked(link_id, name="link_id")
        self._fault()
        link = self._links.get(held_id)
        if link is None:
            return _refused(LinkRefusal.UNKNOWN_RECORD)
        if not link.standing:
            return LinkWrite(kind=LinkWriteKind.UNCHANGED, record_id=held_id)
        self._links[held_id] = link.model_copy(update={"ended_at": self._now()})
        return LinkWrite(kind=LinkWriteKind.WRITTEN, record_id=held_id)

    async def lower(self, link_id: str, level: Sureness | Unknown, *, by: str) -> LinkWrite:
        """Lower a standing link to weak or Unknown, by the owner or its person (§5:5)."""
        held_id = _checked(link_id, name="link_id")
        lowered = _lowered_to(level)
        maker = _person(by, name="by")
        self._fault()
        link = self._links.get(held_id)
        if link is None or not link.standing:
            return _refused(LinkRefusal.UNKNOWN_RECORD)
        if maker not in self._identities:
            return _refused(LinkRefusal.UNKNOWN_PERSON)
        if maker not in {OWNER_PERSON_ID, link.person_id}:
            return _refused(LinkRefusal.NOT_ALLOWED)
        same = next(
            (one for one in link.standing_lowerings if (one.by, one.level) == (maker, lowered)),
            None,
        )
        if same is not None:
            return LinkWrite(kind=LinkWriteKind.UNCHANGED, record_id=same.id)
        # Unknown is below every level but none, at which a person is Unknown already
        # (ADR-0417 §2:3), so it lowers a link of a kind declaring none no further.
        below = Sureness.NONE if isinstance(lowered, Unknown) else lowered
        if below >= most_sureness(link.account.kind):
            return _refused(LinkRefusal.NOT_A_LOWERING)
        lowering = Lowering(id=self._mint("lowering"), level=lowered, by=maker, made_at=self._now())
        self._links[held_id] = link.model_copy(update={"lowerings": (*link.lowerings, lowering)})
        return LinkWrite(kind=LinkWriteKind.WRITTEN, record_id=lowering.id)

    async def withdraw_lowering(self, lowering_id: str, *, by: str) -> LinkWrite:
        """Withdraw a lowering, by its maker alone (ADR-0366 §5:5)."""
        held_id = _checked(lowering_id, name="lowering_id")
        maker = _person(by, name="by")
        self._fault()
        found = self._lowering(held_id)
        if found is None:
            return _refused(LinkRefusal.UNKNOWN_RECORD)
        if maker not in self._identities:
            return _refused(LinkRefusal.UNKNOWN_PERSON)
        link, lowering = found
        if maker != lowering.by:
            return _refused(LinkRefusal.NOT_ALLOWED)
        if not lowering.standing:
            return LinkWrite(kind=LinkWriteKind.UNCHANGED, record_id=held_id)
        withdrawn = lowering.model_copy(update={"withdrawn_at": self._now()})
        lowerings = tuple(withdrawn if one.id == held_id else one for one in link.lowerings)
        self._links[link.id] = link.model_copy(update={"lowerings": lowerings})
        return LinkWrite(kind=LinkWriteKind.WRITTEN, record_id=held_id)

    async def create_entity(self, *, by: str) -> LinkWrite:
        """Mint an entity's identity, by ``by``'s act (ADR-0417 §5:1)."""
        maker = _person(by, name="by")
        self._fault()
        if maker not in self._identities:
            return _refused(LinkRefusal.UNKNOWN_PERSON)
        entity_id = self._mint("entity")
        try:
            minted_kind = identity_kind(entity_id)
        except ValueError:
            minted_kind = None
        if minted_kind is not IdentityKind.ENTITY:
            msg = "the identity store minted an entity's id that is not one"
            raise IdentityStoreError(msg)
        # Read and built before anything held changes, so a fault changes nothing.
        created = self._now()
        written = LinkWrite(kind=LinkWriteKind.WRITTEN, record_id=entity_id)
        self._identities[entity_id] = (created, maker)
        return written

    async def create_person(self, accounts: Collection[Account], *, by: str) -> LinkWrite:
        """Make a person with no access, each account linked and lowered (ADR-0429 §3).

        One indivisible step: every id is minted and the clock read before anything held
        changes, so a fault changes nothing and no reading finds a link standing unlowered.
        """
        held = _person_accounts(accounts)
        maker = _person(by, name="by")
        self._fault()
        if maker not in self._identities:
            return _refused(LinkRefusal.UNKNOWN_PERSON)
        if any(self._standing_link(one) is not None for one in held):
            return _refused(LinkRefusal.ALREADY_LINKED)
        person_id = self._mint("person")
        try:
            minted_kind = identity_kind(person_id)
        except ValueError:
            minted_kind = None
        if minted_kind is not IdentityKind.PERSON:
            msg = "the identity store minted a person's id that is not one"
            raise IdentityStoreError(msg)
        at = self._now()
        act = LinkAct(how=LinkActHow.COMMAND, by=maker)
        minted: set[str] = {person_id}
        made: list[Link] = []
        for account in held:
            link_id = self._mint_beside("link", minted)
            lowering = Lowering(
                id=self._mint_beside("lowering", minted), level=UNKNOWN, by=maker, made_at=at
            )
            made.append(
                Link(
                    id=link_id,
                    person_id=person_id,
                    account=account,
                    act=act,
                    made_at=at,
                    lowerings=(lowering,),
                )
            )
        self._identities[person_id] = (at, maker)
        for link in made:
            self._links[link.id] = link
        return LinkWrite(kind=LinkWriteKind.WRITTEN, record_id=person_id)

    def _mint_beside(self, kind: str, minted: set[str]) -> str:
        """A new id, never a held record's nor one this step has minted already.

        Raises:
            IdentityStoreError: As :meth:`_mint` does, or where the id is one this step
                minted already.
        """
        one = self._mint(kind)
        if one in minted:
            msg = f"the identity store minted an id a record already carries: {kind}"
            raise IdentityStoreError(msg)
        minted.add(one)
        return one

    async def set_group_members(
        self, group_id: str, members: Collection[str], *, by: str
    ) -> LinkWrite:
        """Set a group's members, recording who changed them and when (ADR-0417 §5:3)."""
        group = _stored_group(group_id)
        named = _members(members)
        maker = _person(by, name="by")
        self._fault()
        if group not in self._identities:
            return _refused(LinkRefusal.UNKNOWN_RECORD)
        if not all(one in self._identities for one in (maker, *named)):
            return _refused(LinkRefusal.UNKNOWN_PERSON)
        if self._group(group).members == named:
            return LinkWrite(kind=LinkWriteKind.UNCHANGED, record_id=group)
        change = GroupChange(members=named, by=maker, made_at=self._now())
        self._changes.append((group, change))
        return LinkWrite(kind=LinkWriteKind.WRITTEN, record_id=group)

    async def mark_trusted(self, entity_id: str, *, by: str) -> LinkWrite:
        """Record ``by``'s trust mark on an entity (ADR-0417 §5:6)."""
        entity = _trusted_entity(entity_id)
        person = _person(by, name="by")
        self._fault()
        if person not in self._identities or entity not in self._identities:
            return _refused(LinkRefusal.UNKNOWN_PERSON)
        if any(
            one.standing and (one.person, one.entity) == (person, entity) for one in self._marks
        ):
            return LinkWrite(kind=LinkWriteKind.UNCHANGED)
        self._marks.append(TrustMark(person=person, entity=entity, made_at=self._now()))
        return LinkWrite(kind=LinkWriteKind.WRITTEN)

    async def withdraw_trust(self, entity_id: str, *, by: str) -> LinkWrite:
        """Withdraw ``by``'s standing trust mark on an entity (ADR-0417 §5:6)."""
        entity = _trusted_entity(entity_id)
        person = _person(by, name="by")
        self._fault()
        if person not in self._identities:
            return _refused(LinkRefusal.UNKNOWN_PERSON)
        made = [
            i for i, one in enumerate(self._marks) if (one.person, one.entity) == (person, entity)
        ]
        if not made:
            return _refused(LinkRefusal.UNKNOWN_RECORD)
        standing = [i for i in made if self._marks[i].standing]
        if not standing:
            return LinkWrite(kind=LinkWriteKind.UNCHANGED)
        at = self._now()
        for i in standing:
            self._marks[i] = self._marks[i].model_copy(update={"withdrawn_at": at})
        return LinkWrite(kind=LinkWriteKind.WRITTEN)
