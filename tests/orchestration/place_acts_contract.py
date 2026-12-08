"""Shared obligations of the owner's acts on places, providers and trust (ADR-0420 §8).

``AssistantEngine.places``, ``set_starting_viewers`` and ``set_place_audience`` (§8:1 to
§8:6, §8:10, §8:11, ADR-0424 §3), ``create_entity``, ``link_entity``,
``set_group_members``, ``mark_trusted`` and ``withdraw_trust`` (§8:8, §8:12), and
``create_person`` with the place commands' refusal of a person no identity is held for
(ADR-0429 §3:4, §5:3). Every
implementation lists the same places with the same kinds, audiences, carriers and
starting viewers, refuses the same values with ``ValueError`` before any I/O and the same
acts with ``StartLevelRefusedError`` having written nothing, and answers the identity
store's writes alike. A subject is handed to the suite holding :data:`HELD`, as a hub with
the line and one email account configured starts, an empty store of place settings, a
conversation store holding no conversation, and an identity store holding the owner.

A mixin, as ``permission_lines_contract`` is, so the engine, the canonical fake and the wire
client each bind it in the file that binds the rest of the suite. What the production
engine does with no store of place settings, and the composition root's wiring, are
``test_place_acts.py``'s.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import pytest

from ai_assistant.core.errors import IdentityStoreError, StartLevelRefusedError
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    HUB_ENTITY_ID,
    OWN_CHAT_CONNECTION,
    OWNER_PERSON_ID,
    UNKNOWN,
    Account,
    Group,
    LinkAct,
    LinkActHow,
    LinkRefusal,
    LinkWriteKind,
    PeopleSet,
    PlaceCarrier,
    PlaceSettings,
    PlaceView,
    ThingKey,
    ThingKind,
    Viewers,
)
from ai_assistant.testing import (
    FakeAssistantEngine,
    FakeConversationStore,
    FakeIdentityStore,
    FakePlaceSettingsStore,
)
from ai_assistant.testing.scores import OWNERS_STAMPS

if TYPE_CHECKING:
    from ai_assistant.core.protocols import AssistantEngine

#: The contract limit each subject is built at: room for a listing of a few places.
PLACES_LIMIT: Final = 64 * 1024

#: The line's place, the hub's one Telegram chat.
LINE: Final = "telegram:places-line"

#: The one email account the hub registers.
MAIL: Final = "account:conn-mail-places"

#: The schedule and the approvals, each as its one place.
SCHEDULE: Final = "task_scheduler:schedule"
APPROVALS: Final = "approvals:approvals"

#: What the hub holds as it starts (ADR-0381 §2:1): the system's own chat as one
#: connection, which is no place, the line's chat, the schedule, the approvals, one
#: email account, and a source, which is no connection.
HELD: Final = (
    ThingKey(kind=ThingKind.CONNECTION, identifier=OWN_CHAT_CONNECTION),
    ThingKey(kind=ThingKind.CONNECTION, identifier=LINE),
    ThingKey(kind=ThingKind.CONNECTION, identifier=SCHEDULE),
    ThingKey(kind=ThingKind.CONNECTION, identifier=APPROVALS),
    ThingKey(kind=ThingKind.CONNECTION, identifier=MAIL),
    ThingKey(kind=ThingKind.SOURCE, identifier="calendar"),
)

_ANYONE: Final = Viewers.anyone()
_OWNER: Final = Viewers.named((OWNER_PERSON_ID,))
_NO_ONE: Final = Viewers.no_one()
_DEFAULT: Final = Viewers.named((OWNER_PERSON_ID, COMMON_PROVIDERS_GROUP_ID))

#: A channel no kind declares, such as an informational event's (§3's table: anyone).
_SENSOR: Final = "door_sensor:front"

#: The account a connection is linked by (the coordinator's ruling R3 on PR #4085).
_CONNECTION_KIND: Final = "connection"

#: A person with no access's addresses (ADR-0429 §3:2): an email address, a Telegram id.
_ROBINS_MAIL: Final = Account(kind="email", identifier="robin@example.invalid")
_ROBINS_LINE: Final = Account(kind="telegram", identifier="777001")


@dataclass(frozen=True, slots=True)
class PlaceActsSubject:
    """An engine, and the stores its acts on places and providers read and write.

    Attributes:
        engine: The subject under test.
        settings: The store of place settings its place acts read and write.
        chat: The conversation store it reads its conversations from.
        identities: The identity store it reads carriers and groups from and writes to.
    """

    engine: AssistantEngine
    settings: FakePlaceSettingsStore
    chat: FakeConversationStore
    identities: FakeIdentityStore


def fake_place_acts() -> PlaceActsSubject:
    """The canonical fake holding :data:`HELD`, over its own empty stores.

    The canonical fake's own subject, and the backing engine of the wire client's.
    """
    built = FakeAssistantEngine(max_payload_bytes=PLACES_LIMIT)
    built.held_things = HELD
    # The fake's own chat space mints only for a conversation joining through it; the
    # suite starts conversations in the store directly.
    built.chat = FakeConversationStore()
    settings = FakePlaceSettingsStore()
    built.place_settings = settings
    identities = FakeIdentityStore()
    built.identities = identities
    return PlaceActsSubject(engine=built, settings=settings, chat=built.chat, identities=identities)


def _view(
    place: str,
    kind: str,
    audience: Viewers,
    starting: Viewers,
    carrier: PlaceCarrier | None = None,
) -> PlaceView:
    """One place as the listing shows it; a place the hub carries unless said."""
    return PlaceView(
        place=place,
        kind=kind,
        audience=audience,
        carrier=PlaceCarrier.hub() if carrier is None else carrier,
        starting_viewers=starting,
    )


def _held_views() -> list[PlaceView]:
    """Each held connection that is a place, with no record: a default chat (ADR-0424 §3)."""
    outside = PlaceCarrier.unidentified()
    return [
        _view(MAIL, "account", _OWNER, _DEFAULT, outside),
        _view(APPROVALS, "approvals", _OWNER, _DEFAULT),
        _view(SCHEDULE, "task_scheduler", _OWNER, _DEFAULT),
        _view(LINE, "telegram", _OWNER, _DEFAULT, outside),
    ]


async def _conversation(subject: PlaceActsSubject) -> str:
    """Start one conversation in the owner's domain, and give back its place."""
    started = await subject.chat.start(score=OWNERS_STAMPS)
    return f"conversation:{started.id}"


async def _entity(subject: PlaceActsSubject) -> str:
    """Mint one entity through the subject, and give back its identifier."""
    made = await subject.engine.create_entity()
    assert made.kind is LinkWriteKind.WRITTEN
    assert made.record_id is not None
    return made.record_id


async def _person(subject: PlaceActsSubject) -> str:
    """Make one person with no access through the subject, and give back their identifier."""
    made = await subject.engine.create_person([_ROBINS_MAIL])
    assert made.kind is LinkWriteKind.WRITTEN
    assert made.record_id is not None
    return made.record_id


async def _carried(subject: PlaceActsSubject, place: str) -> str:
    """Mint an entity and link it to ``place``'s connection: its carrier."""
    entity = await _entity(subject)
    linked = await subject.engine.link_entity(entity, place)
    assert linked.kind is LinkWriteKind.WRITTEN
    return entity


class PlaceActsContract:
    """The owner's acts on places, providers and trust through every implementation."""

    @pytest.fixture
    def place_acts_subject(self) -> PlaceActsSubject:
        """Override with an implementation holding :data:`HELD` and empty stores.

        Built at :data:`PLACES_LIMIT`.
        """
        raise NotImplementedError

    # --- the listing (§8:2, §8:3, ADR-0424 §3) ----------------------------------

    async def test_each_place_with_no_record_is_a_default_chat_at_its_audience(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """ADR-0424 §3:1: its audience with its carrier and the common providers.

        The system's own chat is no place, so it is listed by its conversations alone; a
        source is no connection. The hub carries a conversation, the schedule and the
        approvals; the line and an account are carried from outside, by no entity yet.
        The order is by place string.
        """
        subject = place_acts_subject
        first = await _conversation(subject)
        second = await _conversation(subject)

        listed = await subject.engine.places()

        expected = [
            *_held_views(),
            _view(first, "conversation", _OWNER, _DEFAULT),
            _view(second, "conversation", _OWNER, _DEFAULT),
        ]
        assert isinstance(listed, tuple)
        assert list(listed) == sorted(expected, key=lambda one: one.place)

    async def test_listing_writes_no_record(self, place_acts_subject: PlaceActsSubject) -> None:
        """§8: a place with no record is listed as one and still has none."""
        subject = place_acts_subject
        await _conversation(subject)

        await subject.engine.places()

        assert await subject.settings.export() == ()

    async def test_a_deleted_conversation_is_not_listed(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """A conversation stamped deleted is not one the hub holds."""
        subject = place_acts_subject
        kept = await _conversation(subject)
        gone = await _conversation(subject)
        assert await subject.chat.stamp_deleted(gone.removeprefix("conversation:"))

        listed = {one.place for one in await subject.engine.places()}

        assert kept in listed
        assert gone not in listed

    async def test_a_place_whose_audience_is_anyone_starts_at_anyone(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """ADR-0424 §3:4: a record the store holds of a channel no kind declares.

        Its audience is anyone, so it is no default chat. A conversation the hub does not
        hold is still of the hub chat's kind.
        """
        subject = place_acts_subject
        await subject.settings.set_starting_viewers(_SENSOR, _ANYONE)
        await subject.settings.set_starting_viewers("conversation:gone", _OWNER)

        listed = {one.place: one for one in await subject.engine.places()}

        unidentified = PlaceCarrier.unidentified()
        assert listed[_SENSOR] == _view(_SENSOR, "door_sensor", _ANYONE, _ANYONE, unidentified)
        assert listed["conversation:gone"] == _view(
            "conversation:gone", "conversation", _OWNER, _OWNER
        )

    async def test_a_converted_record_keeps_its_viewers_a_sensitive_chat(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """ADR-0424 §3's note: a record at the place's audience keeps it, with no group."""
        subject = place_acts_subject
        await subject.settings.set_starting_viewers(LINE, _OWNER)

        listed = {one.place: one for one in await subject.engine.places()}

        assert listed[LINE].starting_viewers == _OWNER
        assert COMMON_PROVIDERS_GROUP_ID not in listed[LINE].starting_viewers.names

    async def test_a_record_short_of_its_audience_and_carrier_reads_as_all_together(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:11, ADR-0372 §2:2: a stored record leaving either out is read with them."""
        subject = place_acts_subject
        await subject.settings.set_starting_viewers(LINE, _NO_ONE)
        await subject.settings.set_starting_viewers(_SENSOR, _OWNER)
        carrier = await _carried(subject, LINE)

        listed = {one.place: one for one in await subject.engine.places()}

        assert listed[LINE].starting_viewers == Viewers.named((OWNER_PERSON_ID, carrier))
        assert listed[_SENSOR].starting_viewers == _ANYONE

    async def test_a_linked_carrier_is_named_and_joins_the_starting_viewers(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:3: the entity linked to the line's connection; the audience stays its own."""
        subject = place_acts_subject
        carrier = await _carried(subject, LINE)
        provider = await _carried(subject, MAIL)

        listed = {one.place: one for one in await subject.engine.places()}

        assert listed[LINE] == _view(
            LINE,
            "telegram",
            _OWNER,
            Viewers.named((OWNER_PERSON_ID, carrier, COMMON_PROVIDERS_GROUP_ID)),
            PlaceCarrier.of(carrier),
        )
        assert listed[MAIL].carrier == PlaceCarrier.of(provider)

    async def test_a_place_the_hub_carries_has_no_carrier_whatever_is_linked(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:3: the schedule's and the approvals' connections linked; still the hub."""
        subject = place_acts_subject
        await _carried(subject, SCHEDULE)
        await _carried(subject, OWN_CHAT_CONNECTION)
        place = await _conversation(subject)

        listed = {one.place: one for one in await subject.engine.places()}

        for held in (SCHEDULE, place):
            assert listed[held].carrier == PlaceCarrier.hub()
            assert listed[held].starting_viewers == _DEFAULT

    # --- setting a place's starting viewers (§8:1, §8:4, §8:6, §8:10) -------------

    @pytest.mark.parametrize(
        "viewers",
        [
            pytest.param(_OWNER, id="sensitive"),
            pytest.param(_DEFAULT, id="default-chat"),
            pytest.param(_ANYONE, id="anyone"),
        ],
    )
    async def test_starting_viewers_are_set_listed_and_stored(
        self, place_acts_subject: PlaceActsSubject, viewers: Viewers
    ) -> None:
        """§8:1: set, then list; the answer is the place as now held."""
        subject = place_acts_subject
        place = await _conversation(subject)

        answered = await subject.engine.set_starting_viewers(place, viewers=viewers)

        expected = _view(place, "conversation", _OWNER, viewers)
        assert answered == expected
        listed = {one.place: one for one in await subject.engine.places()}
        assert listed[place] == expected
        stored = await subject.settings.settings(place)
        assert stored is not None
        assert stored.starting_viewers == viewers
        assert stored.audience is None

    async def test_every_held_connection_that_is_a_place_takes_starting_viewers(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:10: the line's chat, the schedule, the approvals and each account."""
        subject = place_acts_subject
        for place in (LINE, SCHEDULE, APPROVALS, MAIL):
            answered = await subject.engine.set_starting_viewers(place, viewers=_DEFAULT)
            assert answered.starting_viewers == _DEFAULT

    async def test_setting_one_place_sets_nothing_else(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:1: the starting viewers alone; no other place, no audience."""
        subject = place_acts_subject
        place = await _conversation(subject)
        before = {one.place: one for one in await subject.engine.places()}

        await subject.engine.set_starting_viewers(place, viewers=_ANYONE)

        after = {one.place: one for one in await subject.engine.places()}
        assert after.keys() == before.keys()
        assert {key: one for key, one in after.items() if key != place} == {
            key: one for key, one in before.items() if key != place
        }
        assert after[place].audience == before[place].audience
        assert [one.place for one in await subject.settings.export()] == [place]

    @pytest.mark.parametrize(
        ("place", "viewers"),
        [
            pytest.param(LINE, _NO_ONE, id="no-one-on-a-private-place"),
            pytest.param(LINE, Viewers.named((COMMON_PROVIDERS_GROUP_ID,)), id="group-alone"),
        ],
    )
    async def test_viewers_not_covering_the_audience_are_refused(
        self, place_acts_subject: PlaceActsSubject, place: str, viewers: Viewers
    ) -> None:
        """§8:4: they cover the place's audience with its carrier, or nothing is written."""
        subject = place_acts_subject
        held = await subject.settings.export()

        with pytest.raises(StartLevelRefusedError):
            await subject.engine.set_starting_viewers(place, viewers=viewers)

        assert await subject.settings.export() == held

    async def test_viewers_must_cover_the_carrier_each_group_resolved(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:4, §2:2: the carrier named, or a member of a group the viewers name."""
        subject = place_acts_subject
        carrier = await _carried(subject, LINE)

        with pytest.raises(StartLevelRefusedError):
            await subject.engine.set_starting_viewers(LINE, viewers=_OWNER)
        with pytest.raises(StartLevelRefusedError):
            await subject.engine.set_starting_viewers(LINE, viewers=_DEFAULT)
        assert await subject.settings.export() == ()

        named = Viewers.named((OWNER_PERSON_ID, carrier))
        assert (
            await subject.engine.set_starting_viewers(LINE, viewers=named)
        ).starting_viewers == named

        grouped = await subject.engine.set_group_members(COMMON_PROVIDERS_GROUP_ID, [carrier])
        assert grouped.kind is LinkWriteKind.WRITTEN
        answered = await subject.engine.set_starting_viewers(LINE, viewers=_DEFAULT)
        assert answered.starting_viewers == Viewers.named(
            (OWNER_PERSON_ID, carrier, COMMON_PROVIDERS_GROUP_ID)
        )

    @pytest.mark.parametrize("viewers", [_OWNER, _DEFAULT], ids=["owner", "default-chat"])
    async def test_viewers_narrower_than_an_audience_of_anyone_are_refused(
        self, place_acts_subject: PlaceActsSubject, viewers: Viewers
    ) -> None:
        """§8:4: a held conversation whose audience is set to anyone takes anyone alone."""
        subject = place_acts_subject
        place = await _conversation(subject)
        await subject.engine.set_starting_viewers(place, viewers=_ANYONE)
        await subject.engine.set_place_audience(place, audience=_ANYONE)
        held = await subject.settings.export()

        with pytest.raises(StartLevelRefusedError):
            await subject.engine.set_starting_viewers(place, viewers=viewers)

        assert await subject.settings.export() == held

    async def test_a_group_that_cannot_be_read_refuses_both_commands_writing_nothing(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:4, §2:2: a group's members read for a refusal are never read narrower; a fault
        reading them is raised, and nothing is written."""
        subject = place_acts_subject
        place = await _conversation(subject)
        entity = await _entity(subject)
        await subject.engine.set_group_members(COMMON_PROVIDERS_GROUP_ID, [entity])
        await subject.engine.set_place_audience(place, audience=_DEFAULT)
        held = await subject.settings.export()

        subject.identities.fail_next()
        with pytest.raises(IdentityStoreError):
            await subject.engine.set_starting_viewers(place, viewers=_OWNER)
        subject.identities.fail_next()
        with pytest.raises(IdentityStoreError):
            await subject.engine.set_place_audience(place, audience=_DEFAULT)

        assert await subject.settings.export() == held

    async def test_a_group_changed_mid_judgement_is_read_once_on_both_sides(
        self, place_acts_subject: PlaceActsSubject, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """§8:4, §2:2: viewers and an audience naming one group are judged on one reading of
        its members, so a member added between two readings refuses neither command (the
        review's finding on tree ``f65dfa3a551d``)."""
        subject = place_acts_subject
        place = await _conversation(subject)
        first, second = await _entity(subject), await _entity(subject)
        await subject.engine.set_group_members(COMMON_PROVIDERS_GROUP_ID, [first])
        await subject.engine.set_place_audience(place, audience=_DEFAULT)
        read = subject.identities.group
        reads: list[str] = []

        async def growing(group_id: str) -> Group | None:
            held = await read(group_id)
            reads.append(group_id)
            if len(reads) == 1:  # a member added between this reading and any next
                await subject.identities.set_group_members(
                    COMMON_PROVIDERS_GROUP_ID, (first, second), by=OWNER_PERSON_ID
                )
            return held

        monkeypatch.setattr(subject.identities, "group", growing)
        assert (await subject.engine.set_starting_viewers(place, viewers=_DEFAULT)).audience == (
            _DEFAULT
        )
        reads.clear()
        await subject.identities.set_group_members(
            COMMON_PROVIDERS_GROUP_ID, (first,), by=OWNER_PERSON_ID
        )
        assert (await subject.engine.set_place_audience(place, audience=_DEFAULT)).audience == (
            _DEFAULT
        )

    async def test_the_two_place_commands_are_judged_and_written_one_at_a_time(
        self, place_acts_subject: PlaceActsSubject, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """§8:4: an audience judged against viewers a narrowing then replaces would widen
        them again; the narrowing waits, and is judged against the audience written."""
        subject = place_acts_subject
        place = await _conversation(subject)
        entity = await _entity(subject)
        await subject.engine.set_group_members(COMMON_PROVIDERS_GROUP_ID, [entity])
        await subject.engine.set_starting_viewers(place, viewers=_ANYONE)
        entered, release = asyncio.Event(), asyncio.Event()
        write = subject.settings.set_audience

        async def paused(*args: object, **kwargs: object) -> PlaceSettings:
            entered.set()
            await release.wait()
            return await write(*args, **kwargs)  # type: ignore[arg-type]  # passed through

        monkeypatch.setattr(subject.settings, "set_audience", paused)
        widening = asyncio.create_task(subject.engine.set_place_audience(place, audience=_DEFAULT))
        await asyncio.wait_for(entered.wait(), timeout=5)
        narrowing = asyncio.create_task(subject.engine.set_starting_viewers(place, viewers=_OWNER))
        for _ in range(20):
            await asyncio.sleep(0)
        assert not narrowing.done()

        release.set()
        assert (await widening).audience == _DEFAULT
        with pytest.raises(StartLevelRefusedError):
            await narrowing
        stored = await subject.settings.settings(place)
        assert stored is not None
        assert (stored.starting_viewers, stored.audience) == (_ANYONE, _DEFAULT)

    async def test_a_place_the_hub_has_not_is_refused(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:1: a place string naming no place the hub has, writing nothing.

        A conversation never started, one stamped deleted, a line chat the hub is not
        configured with, and a place listed only because the store holds its record.
        """
        subject = place_acts_subject
        gone = await _conversation(subject)
        assert await subject.chat.stamp_deleted(gone.removeprefix("conversation:"))
        await subject.settings.set_starting_viewers("conversation:stored-only", _OWNER)
        held = await subject.settings.export()

        for place in (
            "conversation:never",
            gone,
            "telegram:another-line",
            "conversation:stored-only",
        ):
            with pytest.raises(StartLevelRefusedError):
                await subject.engine.set_starting_viewers(place, viewers=_ANYONE)
            with pytest.raises(StartLevelRefusedError):
                await subject.engine.set_place_audience(place, audience=_OWNER)

        assert await subject.settings.export() == held

    @pytest.mark.parametrize(
        "place",
        [
            pytest.param("no-separator", id="no-separator"),
            pytest.param(":no-kind", id="no-kind"),
            pytest.param("conversation:", id="no-name"),
            pytest.param(" conversation:padded", id="surrounding-whitespace"),
        ],
    )
    async def test_a_malformed_place_is_a_value_error(
        self, place_acts_subject: PlaceActsSubject, place: str
    ) -> None:
        """ADR-0085 §9: not a place string, refused before anything is read."""
        subject = place_acts_subject

        with pytest.raises(ValueError, match="place"):
            await subject.engine.set_starting_viewers(place, viewers=_ANYONE)
        with pytest.raises(ValueError, match="place"):
            await subject.engine.set_place_audience(place, audience=_ANYONE)

        assert await subject.settings.export() == ()

    async def test_viewers_no_write_may_store_are_a_value_error(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """ADR-0417 §10:2: what is not viewers at all, or viewers built round validation."""
        subject = place_acts_subject
        for viewers in (
            PeopleSet.owner(),
            _OWNER.model_copy(update={"names": ("person:someone-else", OWNER_PERSON_ID)}),
        ):
            with pytest.raises(ValueError, match="viewers"):
                await subject.engine.set_starting_viewers(LINE, viewers=viewers)  # type: ignore[arg-type]  # a people set among the refused
            with pytest.raises(ValueError, match="viewers"):
                await subject.engine.set_place_audience(LINE, audience=viewers)  # type: ignore[arg-type]  # a people set among the refused

        assert await subject.settings.export() == ()

    @pytest.mark.parametrize(
        "named",
        [
            pytest.param(("person:someone-else",), id="another-person"),
            pytest.param((OWNER_PERSON_ID, "person:someone-else"), id="the-owner-and-another"),
            pytest.param(
                (OWNER_PERSON_ID, COMMON_PROVIDERS_GROUP_ID, "person:someone-else"),
                id="beside-a-group",
            ),
        ],
    )
    async def test_viewers_naming_a_person_the_store_holds_none_of_are_refused(
        self, place_acts_subject: PlaceActsSubject, named: tuple[str, ...]
    ) -> None:
        """ADR-0429 §5:3: refused before anything is written, by either command."""
        subject = place_acts_subject
        place = await _conversation(subject)

        for one in (place, LINE):
            with pytest.raises(StartLevelRefusedError, match="no person"):
                await subject.engine.set_starting_viewers(one, viewers=Viewers.named(named))
            with pytest.raises(StartLevelRefusedError, match="no person"):
                await subject.engine.set_place_audience(one, audience=Viewers.named(named))

        assert await subject.settings.export() == ()

    async def test_a_person_with_no_access_may_be_named_by_both_commands(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """ADR-0429 §5:1, §6:3: viewers and an audience naming them are set and listed."""
        subject = place_acts_subject
        place = await _conversation(subject)
        person = await _person(subject)
        starting = Viewers.named((OWNER_PERSON_ID, COMMON_PROVIDERS_GROUP_ID, person))
        audience = Viewers.named((OWNER_PERSON_ID, person))

        set_viewers = await subject.engine.set_starting_viewers(place, viewers=starting)
        set_audience = await subject.engine.set_place_audience(place, audience=audience)

        assert set_viewers.starting_viewers == starting
        assert (set_audience.audience, set_audience.starting_viewers) == (audience, starting)
        listed = {one.place: one for one in await subject.engine.places()}
        assert (listed[place].audience, listed[place].starting_viewers) == (audience, starting)
        assert await subject.settings.settings(place) == PlaceSettings(
            place=place, starting_viewers=starting, audience=audience
        )

    # --- setting a place's audience (§8:1, §8:2, §8:4) ----------------------------

    async def test_an_audience_inside_the_starting_viewers_is_set_and_nothing_else(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:1, ADR-0424 §3:1: a place with no record keeps what it was read at."""
        subject = place_acts_subject
        place = await _conversation(subject)
        entity = await _entity(subject)
        await subject.engine.set_group_members(COMMON_PROVIDERS_GROUP_ID, [entity])
        audience = Viewers.named((OWNER_PERSON_ID, entity))

        answered = await subject.engine.set_place_audience(place, audience=audience)

        assert answered.audience == audience
        assert answered.carrier == PlaceCarrier.hub()
        assert answered.starting_viewers == Viewers.named(
            (OWNER_PERSON_ID, entity, COMMON_PROVIDERS_GROUP_ID)
        )
        listed = {one.place: one for one in await subject.engine.places()}
        assert listed[place] == answered
        stored = await subject.settings.settings(place)
        assert stored is not None
        assert stored.audience == audience

    async def test_an_audience_covered_through_a_group_is_set_on_a_place_with_a_record(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:4, §2:2: covered once the group is resolved; the record keeps the group and
        the explicit member apart (the review's finding on tree ``259716040ea0``)."""
        subject = place_acts_subject
        entity = await _entity(subject)
        await subject.engine.set_group_members(COMMON_PROVIDERS_GROUP_ID, [entity])
        await subject.engine.set_starting_viewers(LINE, viewers=_DEFAULT)
        audience = Viewers.named((OWNER_PERSON_ID, entity))

        answered = await subject.engine.set_place_audience(LINE, audience=audience)

        assert answered.audience == audience
        stored = await subject.settings.settings(LINE)
        assert stored is not None
        assert stored.starting_viewers == _DEFAULT
        assert stored.audience == audience

        # The same viewers set again keep the audience; ones leaving its member out do not.
        assert (await subject.engine.set_starting_viewers(LINE, viewers=_DEFAULT)).audience == (
            audience
        )
        await subject.engine.set_group_members(COMMON_PROVIDERS_GROUP_ID, [])
        with pytest.raises(StartLevelRefusedError):
            await subject.engine.set_starting_viewers(LINE, viewers=_DEFAULT)

    async def test_an_audience_outside_the_starting_viewers_is_refused(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:4, ADR-0414 §7:2: on a sensitive chat, an entity it leaves out."""
        subject = place_acts_subject
        place = await _conversation(subject)
        entity = await _entity(subject)
        await subject.engine.set_starting_viewers(place, viewers=_OWNER)
        held = await subject.settings.export()

        with pytest.raises(StartLevelRefusedError):
            await subject.engine.set_place_audience(
                place, audience=Viewers.named((OWNER_PERSON_ID, entity))
            )
        with pytest.raises(StartLevelRefusedError):
            await subject.engine.set_place_audience(place, audience=_ANYONE)

        assert await subject.settings.export() == held

    async def test_a_carrier_linked_after_the_viewers_were_set_is_read_with_them(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:11: ``link_entity`` checks nothing of §8:4; the carrier is read in after it.

        So the audience the place's starting viewers then cover takes the carrier in, and
        an audience with an entity outside them is still refused.
        """
        subject = place_acts_subject
        await subject.engine.set_starting_viewers(LINE, viewers=_OWNER)
        carrier = await _carried(subject, LINE)
        other = await _entity(subject)

        answered = await subject.engine.set_place_audience(LINE, audience=_OWNER)

        assert answered.starting_viewers == Viewers.named((OWNER_PERSON_ID, carrier))
        # The carrier named in the audience is inside the viewers as read (the review's
        # finding on tree ``313475879153``), though the record's own name only the owner.
        named = Viewers.named((OWNER_PERSON_ID, carrier))
        assert (await subject.engine.set_place_audience(LINE, audience=named)).audience == named
        stored = await subject.settings.settings(LINE)
        assert stored is not None
        assert stored.starting_viewers == _OWNER
        with pytest.raises(StartLevelRefusedError):
            await subject.engine.set_place_audience(
                LINE, audience=Viewers.named((OWNER_PERSON_ID, other))
            )

    async def test_starting_viewers_keep_a_set_audience_inside_them(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:4: viewers that leave a set audience out are refused."""
        subject = place_acts_subject
        place = await _conversation(subject)
        await subject.engine.set_starting_viewers(place, viewers=_ANYONE)
        await subject.engine.set_place_audience(place, audience=_ANYONE)

        with pytest.raises(StartLevelRefusedError):
            await subject.engine.set_starting_viewers(place, viewers=_DEFAULT)

    # --- providers and trust marks (§8:8, §8:9, §8:12) ----------------------------

    async def test_an_entity_is_made_by_the_owner(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:8: by ``IdentityStore.create_entity``, its maker the owner."""
        subject = place_acts_subject

        entity = await _entity(subject)

        held = await subject.identities.identity(entity)
        assert held is not None
        assert held.created_by == OWNER_PERSON_ID

    async def test_a_person_with_no_access_is_made_by_the_owner(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """ADR-0429 §3:1, §3:4, §4:1: ``by`` the owner; each address linked and lowered."""
        subject = place_acts_subject

        made = await subject.engine.create_person([_ROBINS_MAIL, _ROBINS_LINE, _ROBINS_MAIL])

        assert made.kind is LinkWriteKind.WRITTEN
        assert made.record_id is not None
        held = await subject.identities.identity(made.record_id)
        assert held is not None
        assert held.created_by == OWNER_PERSON_ID
        assert [one.account for one in held.links] == [_ROBINS_MAIL, _ROBINS_LINE]
        for link in held.links:
            assert link.act == LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID)
            assert [(one.level, one.by) for one in link.standing_lowerings] == [
                (UNKNOWN, OWNER_PERSON_ID)
            ]

    async def test_a_person_whose_address_is_linked_is_the_stores_refusal(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """ADR-0429 §3:3: ``already_linked``, writing nothing."""
        subject = place_acts_subject
        await _person(subject)
        before = await subject.identities.export()

        again = await subject.engine.create_person([_ROBINS_LINE, _ROBINS_MAIL])

        assert again.kind is LinkWriteKind.REFUSED
        assert again.refusal is LinkRefusal.ALREADY_LINKED
        assert await subject.identities.export() == before

    @pytest.mark.parametrize(
        "accounts",
        [
            pytest.param([], id="none"),
            pytest.param("robin@example.invalid", id="a-str"),
            pytest.param(_ROBINS_MAIL, id="one-account-bare"),
            pytest.param(["robin@example.invalid"], id="text-for-an-account"),
            pytest.param(
                [Account(kind="conversation", identifier="phone.tailnet.example")], id="a-device"
            ),
            pytest.param(
                [_ROBINS_MAIL, Account(kind="connection", identifier=LINE)], id="a-connection"
            ),
            pytest.param([Account.model_construct(kind="email", identifier="")], id="built-round"),
        ],
    )
    async def test_malformed_accounts_are_a_value_error(
        self, place_acts_subject: PlaceActsSubject, accounts: object
    ) -> None:
        """ADR-0429 §3:2, ADR-0085 §9: refused before the store is called."""
        subject = place_acts_subject
        before = await subject.identities.export()

        with pytest.raises(ValueError, match="account"):
            await subject.engine.create_person(accounts)  # type: ignore[arg-type]  # the malformed argument under test

        assert await subject.identities.export() == before

    async def test_a_held_connection_is_linked_by_the_owners_command(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:8: the connection's own account, from an act of ``command`` by the owner."""
        subject = place_acts_subject
        entity = await _entity(subject)

        for connection in (LINE, MAIL, OWN_CHAT_CONNECTION):
            linked = await subject.engine.link_entity(entity, connection)
            assert linked.kind is LinkWriteKind.WRITTEN
            held = await subject.identities.find_link(
                Account(kind=_CONNECTION_KIND, identifier=connection)
            )
            assert held is not None
            assert held.person_id == entity
            assert held.act == LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID)

    async def test_a_link_to_another_entity_is_the_stores_refusal(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:8, ADR-0430 §3: no command changes the identity a link ties to."""
        subject = place_acts_subject
        first = await _carried(subject, LINE)
        other = await _entity(subject)

        again = await subject.engine.link_entity(other, LINE)

        assert again.kind is LinkWriteKind.REFUSED
        assert again.refusal is LinkRefusal.ALREADY_LINKED
        listed = {one.place: one for one in await subject.engine.places()}
        assert listed[LINE].carrier == PlaceCarrier.of(first)

    async def test_a_connection_the_hub_does_not_hold_is_refused(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:8: a connection the hub holds; a well-spelled other one is refused."""
        subject = place_acts_subject
        entity = await _entity(subject)

        for connection in ("telegram:another-line", "account:conn-not-held", _SENSOR):
            with pytest.raises(StartLevelRefusedError):
                await subject.engine.link_entity(entity, connection)
            assert (
                await subject.identities.find_link(
                    Account(kind=_CONNECTION_KIND, identifier=connection)
                )
                is None
            )

    @pytest.mark.parametrize(
        ("entity", "connection"),
        [
            pytest.param(OWNER_PERSON_ID, LINE, id="a-person"),
            pytest.param(HUB_ENTITY_ID, LINE, id="the-hub"),
            pytest.param(COMMON_PROVIDERS_GROUP_ID, LINE, id="a-group"),
            pytest.param("not-an-identifier", LINE, id="no-scheme"),
            pytest.param(
                "entity:" + "a" * 32, "conversation:one-conversation", id="a-conversation"
            ),
            pytest.param("entity:" + "a" * 32, " account:padded", id="padded"),
        ],
    )
    async def test_a_malformed_link_is_a_value_error(
        self, place_acts_subject: PlaceActsSubject, entity: str, connection: str
    ) -> None:
        """§8:8, ADR-0414 §6:5, ADR-0085 §9: refused before the store is called."""
        subject = place_acts_subject
        before = await subject.identities.export()

        with pytest.raises(ValueError):  # noqa: PT011 — each malformed value has its own words
            await subject.engine.link_entity(entity, connection)

        assert await subject.identities.export() == before

    async def test_the_common_providers_are_set_by_the_owner(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:8, §8:9: by ``IdentityStore.set_group_members``, its maker the owner."""
        subject = place_acts_subject
        search = await _entity(subject)
        forecast = await _entity(subject)

        written = await subject.engine.set_group_members(
            COMMON_PROVIDERS_GROUP_ID, [search, forecast]
        )
        again = await subject.engine.set_group_members(
            COMMON_PROVIDERS_GROUP_ID, [search, forecast]
        )

        assert written.kind is LinkWriteKind.WRITTEN
        assert again.kind is LinkWriteKind.UNCHANGED
        group = await subject.identities.group(COMMON_PROVIDERS_GROUP_ID)
        assert group is not None
        assert set(group.members) == {search, forecast}
        assert group.changes[-1].by == OWNER_PERSON_ID

    @pytest.mark.parametrize(
        ("group", "members"),
        [
            pytest.param(OWNER_PERSON_ID, [], id="not-a-group"),
            pytest.param(COMMON_PROVIDERS_GROUP_ID, ["group:" + "b" * 32], id="a-group-member"),
            pytest.param(COMMON_PROVIDERS_GROUP_ID, ["no-scheme"], id="no-scheme"),
        ],
    )
    async def test_a_malformed_group_change_is_a_value_error(
        self, place_acts_subject: PlaceActsSubject, group: str, members: list[str]
    ) -> None:
        """§8:8, ADR-0085 §9: refused before the store is called."""
        subject = place_acts_subject
        before = await subject.identities.export()

        with pytest.raises(ValueError):  # noqa: PT011 — each malformed value has its own words
            await subject.engine.set_group_members(group, members)

        assert await subject.identities.export() == before

    async def test_a_trust_mark_is_the_owners_own_made_and_withdrawn(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:12: by ``mark_trusted`` and ``withdraw_trust``, ``by`` the owner."""
        subject = place_acts_subject
        entity = await _entity(subject)

        marked = await subject.engine.mark_trusted(entity)
        assert marked.kind is LinkWriteKind.WRITTEN
        assert await subject.identities.trusted_by(OWNER_PERSON_ID) == (entity,)

        withdrawn = await subject.engine.withdraw_trust(entity)
        assert withdrawn.kind is LinkWriteKind.WRITTEN
        assert await subject.identities.trusted_by(OWNER_PERSON_ID) == ()

    async def test_a_trust_mark_on_an_entity_the_store_holds_none_of_is_its_refusal(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§8:12: otherwise it answers as the store's member answers."""
        subject = place_acts_subject

        marked = await subject.engine.mark_trusted("entity:" + "c" * 32)

        assert marked.kind is LinkWriteKind.REFUSED

    @pytest.mark.parametrize(
        "entity",
        [
            pytest.param(HUB_ENTITY_ID, id="the-hub"),
            pytest.param(OWNER_PERSON_ID, id="a-person"),
            pytest.param(COMMON_PROVIDERS_GROUP_ID, id="a-group"),
        ],
    )
    async def test_a_trust_mark_on_no_entity_or_the_hub_is_refused_first(
        self, place_acts_subject: PlaceActsSubject, entity: str
    ) -> None:
        """§8:12: refused before the store is called, writing nothing."""
        subject = place_acts_subject
        before = await subject.identities.export()

        with pytest.raises(ValueError):  # noqa: PT011 — each refused value has its own words
            await subject.engine.mark_trusted(entity)
        with pytest.raises(ValueError):  # noqa: PT011 — each refused value has its own words
            await subject.engine.withdraw_trust(entity)

        assert await subject.identities.export() == before
