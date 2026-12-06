"""Shared obligations of ``AssistantEngine.places`` and ``set_start_level`` (ADR-0393 §3:6).

Every implementation lists the same places with the same kinds, audiences and start levels,
and sets a start level by the same rules: the place's own audience or anyone and nothing
else (ADR-0372 §2:1), a place the hub has, ``ValueError`` for a malformed argument before
any I/O, and ``StartLevelRefusedError`` for a refused act, having written nothing. A
subject is handed to the suite holding :data:`HELD`, as a hub with the line and one email
account configured starts, an empty store of place settings and a conversation store
holding no conversation.

A mixin, as ``permission_lines_contract`` is, so the engine, the canonical fake and the wire
client each bind it in the file that binds the rest of the suite. What the production
engine does with no store of place settings, and the composition root's wiring, are
``test_place_acts.py``'s.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import pytest

from ai_assistant.core.errors import StartLevelRefusedError
from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWN_CHAT_CONNECTION,
    OWNER_PERSON_ID,
    PeopleSet,
    PlaceView,
    RecordHome,
    ThingKey,
    ThingKind,
    Viewers,
    converted_viewers,
)
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeAssistantEngine,
    FakeConversationStore,
    FakePlaceSettingsStore,
)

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

_ANYONE: Final = PeopleSet.anyone()
_OWNER: Final = PeopleSet.owner()
_NO_ONE: Final = PeopleSet.no_one()

#: A channel no kind declares, such as an informational event's (§3's table: anyone).
_SENSOR: Final = "door_sensor:front"


@dataclass(frozen=True, slots=True)
class PlaceActsSubject:
    """An engine, the store of place settings it answers from, and its conversations.

    Attributes:
        engine: The subject under test.
        settings: The store of place settings its two acts read and write.
        chat: The conversation store it reads its conversations from.
    """

    engine: AssistantEngine
    settings: FakePlaceSettingsStore
    chat: FakeConversationStore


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
    return PlaceActsSubject(engine=built, settings=settings, chat=built.chat)


def _view(place: str, kind: str, audience: PeopleSet, level: PeopleSet | None = None) -> PlaceView:
    """One place as the listing shows it; its level is its audience where none is given."""
    return PlaceView(
        place=place,
        kind=kind,
        audience=audience,
        start_level=audience if level is None else level,
    )


def _held_views() -> list[PlaceView]:
    """Each held connection that is a place, at its audience, with no record."""
    return [
        _view(MAIL, "account", _OWNER),
        _view(APPROVALS, "approvals", _OWNER),
        _view(SCHEDULE, "task_scheduler", _OWNER),
        _view(LINE, "telegram", _OWNER),
    ]


async def _conversation(subject: PlaceActsSubject) -> str:
    """Start one conversation in the owner's domain, and give back its place."""
    started = await subject.chat.start(home=RecordHome.owners(), placement=OWNERS_SCORE)
    return f"conversation:{started.id}"


class PlaceActsContract:
    """The two acts through the engine, the fake and the wire client alike."""

    @pytest.fixture
    def place_acts_subject(self) -> PlaceActsSubject:
        """Override with an implementation holding :data:`HELD` and empty stores.

        Built at :data:`PLACES_LIMIT`.
        """
        raise NotImplementedError

    # --- the listing (§3:6, §3:2) ----------------------------------------------

    async def test_each_held_connection_and_each_conversation_is_listed_at_its_audience(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§3:6, §3:2, ADR-0372 §2:2: each with its kind, and its audience as its level.

        The system's own chat is no place, so it is listed by its conversations alone;
        a source is no connection. The order is by place string.
        """
        subject = place_acts_subject
        first = await _conversation(subject)
        second = await _conversation(subject)

        listed = await subject.engine.places()

        expected = [
            *_held_views(),
            _view(first, "conversation", _OWNER),
            _view(second, "conversation", _OWNER),
        ]
        assert isinstance(listed, tuple)
        assert list(listed) == sorted(expected, key=lambda one: one.place)

    async def test_listing_writes_no_record(self, place_acts_subject: PlaceActsSubject) -> None:
        """§3:6: a place with no record is listed at its audience and still has none."""
        subject = place_acts_subject
        await _conversation(subject)

        await subject.engine.places()

        assert await subject.settings.export() == ()

    async def test_a_deleted_conversation_is_not_listed(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§3:6: a conversation stamped deleted is not one the hub holds."""
        subject = place_acts_subject
        kept = await _conversation(subject)
        gone = await _conversation(subject)
        assert await subject.chat.stamp_deleted(gone.removeprefix("conversation:"))

        listed = {one.place for one in await subject.engine.places()}

        assert kept in listed
        assert gone not in listed

    async def test_each_place_the_store_holds_is_listed_with_its_kinds_audience(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§3:6, §3:2: a record the hub has no place for is listed, its audience its kind's.

        A channel no kind declares is anyone's; a conversation the hub does not hold is
        still of the hub chat's kind, whose audience is the owner.
        """
        subject = place_acts_subject
        await subject.settings.set_start_level(_SENSOR, converted_viewers(_ANYONE))
        await subject.settings.set_start_level("conversation:gone", converted_viewers(_ANYONE))

        listed = {one.place: one for one in await subject.engine.places()}

        assert listed[_SENSOR] == _view(_SENSOR, "door_sensor", _ANYONE)
        assert listed["conversation:gone"] == _view(
            "conversation:gone", "conversation", _OWNER, _ANYONE
        )

    async def test_a_level_short_of_the_audience_reads_as_the_people_of_both(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """ADR-0372 §2:2: a stored level that does not take in the audience is widened.

        No act of the engine's writes one, but the store accepts no one and the owner
        alike, so the listing reads what it holds as the decision does.
        """
        subject = place_acts_subject
        await subject.settings.set_start_level(LINE, converted_viewers(_NO_ONE))
        await subject.settings.set_start_level(_SENSOR, converted_viewers(_OWNER))

        listed = {one.place: one for one in await subject.engine.places()}

        assert listed[LINE].start_level == _OWNER
        assert listed[_SENSOR].start_level == _ANYONE

    # --- setting a start level (§3:6, ADR-0372 §2:1) -----------------------------

    async def test_a_level_set_to_anyone_is_listed_and_stored(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§3:6: set, then list; the answer is the place as now held."""
        subject = place_acts_subject
        place = await _conversation(subject)

        answered = await subject.engine.set_start_level(place, viewers=converted_viewers(_ANYONE))

        expected = _view(place, "conversation", _OWNER, _ANYONE)
        assert answered == expected
        listed = {one.place: one for one in await subject.engine.places()}
        assert listed[place] == expected
        stored = await subject.settings.settings(place)
        assert stored is not None
        assert stored.start_level == _ANYONE

    async def test_own_after_anyone_returns_the_level_to_the_audience(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§3:6: the place's own audience is the other level it takes."""
        subject = place_acts_subject
        await subject.engine.set_start_level(LINE, viewers=converted_viewers(_ANYONE))

        answered = await subject.engine.set_start_level(LINE, viewers=converted_viewers(_OWNER))

        assert answered == _view(LINE, "telegram", _OWNER)
        listed = {one.place: one for one in await subject.engine.places()}
        assert listed[LINE].start_level == _OWNER

    async def test_a_held_connection_of_each_kind_takes_a_level(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§3:6: every connection the hub holds that is a place is one the hub has."""
        subject = place_acts_subject
        for place in (LINE, SCHEDULE, APPROVALS, MAIL):
            answered = await subject.engine.set_start_level(
                place, viewers=converted_viewers(_ANYONE)
            )
            assert answered.start_level == _ANYONE

    async def test_setting_one_place_sets_nothing_else(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§3:6, §3:5: the level alone; no other place, no audience, no lapse."""
        subject = place_acts_subject
        place = await _conversation(subject)
        before = {one.place: one for one in await subject.engine.places()}

        await subject.engine.set_start_level(place, viewers=converted_viewers(_ANYONE))

        after = {one.place: one for one in await subject.engine.places()}
        assert after.keys() == before.keys()
        assert {key: one for key, one in after.items() if key != place} == {
            key: one for key, one in before.items() if key != place
        }
        assert after[place].audience == before[place].audience
        assert [one.place for one in await subject.settings.export()] == [place]

    @pytest.mark.parametrize(
        ("place", "level"),
        [
            pytest.param(LINE, _NO_ONE, id="no-one-on-a-private-place"),
            pytest.param(_SENSOR, _OWNER, id="the-owner-on-an-anyone-place"),
            pytest.param(_SENSOR, _NO_ONE, id="no-one-on-an-anyone-place"),
        ],
    )
    async def test_a_level_neither_the_audience_nor_anyone_is_refused(
        self, place_acts_subject: PlaceActsSubject, place: str, level: PeopleSet
    ) -> None:
        """ADR-0372 §2:1, §3:6: exactly two levels; any other is refused, writing nothing."""
        subject = place_acts_subject

        with pytest.raises(StartLevelRefusedError):
            await subject.engine.set_start_level(place, viewers=converted_viewers(level))

        assert await subject.settings.export() == ()

    async def test_a_place_the_hub_has_not_is_refused(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§3:6: a place string naming no place the hub has, writing nothing.

        A conversation never started, one stamped deleted, a line chat the hub is not
        configured with, and a place listed only because the store holds its record.
        """
        subject = place_acts_subject
        gone = await _conversation(subject)
        assert await subject.chat.stamp_deleted(gone.removeprefix("conversation:"))
        await subject.settings.set_start_level(
            "conversation:stored-only", converted_viewers(_OWNER)
        )
        held = await subject.settings.export()

        for place in (
            "conversation:never",
            gone,
            "telegram:another-line",
            "conversation:stored-only",
        ):
            with pytest.raises(StartLevelRefusedError):
                await subject.engine.set_start_level(place, viewers=converted_viewers(_ANYONE))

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
        """§3:6, ADR-0085 §9: not a place string, refused before anything is read."""
        subject = place_acts_subject

        with pytest.raises(ValueError, match="place"):
            await subject.engine.set_start_level(place, viewers=converted_viewers(_ANYONE))

        assert await subject.settings.export() == ()

    async def test_a_level_no_write_may_carry_is_a_value_error(
        self, place_acts_subject: PlaceActsSubject
    ) -> None:
        """§2:3: viewers naming another person, a group or an entity, or not viewers.

        Refused before anything is read: the act takes the three values it took before
        the format step (:func:`~ai_assistant.core.types.start_level_arguments`).
        """
        subject = place_acts_subject
        for level in (
            Viewers.named(("person:someone-else",)),
            Viewers.named((OWNER_PERSON_ID, "group:household")),
            Viewers.named((OWNER_PERSON_ID, HUB_ENTITY_ID)),
            PeopleSet.owner(),
        ):
            with pytest.raises(ValueError, match="starting viewers"):
                await subject.engine.set_start_level(LINE, viewers=level)  # type: ignore[arg-type]  # a people set among the refused

        assert await subject.settings.export() == ()
