"""The owner's two acts on a place, beyond the shared suite (ADR-0393 §3:6, §3:7).

``place_acts_contract`` holds the engine, the canonical fake and the wire client to the same
listing and the same setting. This file holds what is the production engine's or the
module's own:

- each kind's audience as §3:2 reads it, the declared kinds' from their ``ChannelKind`` and
  the rest from §3's table, and what a place's kind is named;
- the places among the connections the hub holds, the system's own chat and a source not
  among them;
- an engine handed no store of place settings refuses both acts as a wiring defect;
- the engine over the SQLite store and the SQLite conversation store, as the composition
  root wires them, sets a level that survives in the store and lists it back.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from test_engine import RETENTION, TRACE_RETENTION, _connection_operations, _grant_operations

from ai_assistant.core.errors import ConfigurationError, StartLevelRefusedError
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    OWN_CHAT_CONNECTION,
    OWNER_PERSON_ID,
    PeopleSet,
    PlaceCarrier,
    PlaceView,
    ThingKey,
    ThingKind,
    Viewers,
    converted_viewers,
)
from ai_assistant.memory.conversation_store import SqliteConversationStore
from ai_assistant.orchestration import place_acts
from ai_assistant.orchestration.approvals import APPROVALS_KIND
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.channel_kinds import Audience
from ai_assistant.orchestration.conversations import ConversationLifecycle
from ai_assistant.orchestration.engine import Engine
from ai_assistant.orchestration.task_scheduler import TASK_SCHEDULER_KIND
from ai_assistant.orchestration.telegram import TELEGRAM
from ai_assistant.permissions import SqlitePlaceSettingsStore
from ai_assistant.testing import (
    FakeAuditTrail,
    FakeConversationStore,
    FakeMemoryStore,
    FakePlanStore,
    FakeSourceReadTrail,
    FakeTraceRetention,
    FakeTraceSink,
)
from ai_assistant.testing.scores import OWNERS_STAMPS

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from ai_assistant.core.protocols import ConversationStore, PlaceSettingsStore
    from ai_assistant.core.types import Conversation

_OWNER: Final = PeopleSet.owner()
_ANYONE: Final = PeopleSet.anyone()

#: The line's place this file's engine holds.
_LINE: Final = "telegram:acts-line"


# --- each kind's audience (§3:2, §3's table) --------------------------------------------


@pytest.mark.parametrize(
    ("place", "kind", "audience"),
    [
        pytest.param("conversation:c-1", "conversation", _OWNER, id="the-hub-chat"),
        pytest.param("telegram:line", "telegram", _OWNER, id="the-line"),
        pytest.param("task_scheduler:schedule", "task_scheduler", _OWNER, id="the-schedule"),
        pytest.param("approvals:approvals", "approvals", _OWNER, id="the-approvals"),
        pytest.param("account:conn-mail", "account", _OWNER, id="an-account"),
        pytest.param("account:conn:with:colons", "account", _OWNER, id="an-account-with-colons"),
        pytest.param("door_sensor:front", "door_sensor", _ANYONE, id="a-channel-no-kind-declares"),
    ],
)
def test_each_kinds_audience_is_what_it_declares_or_the_table_gives(
    place: str, kind: str, audience: PeopleSet
) -> None:
    """§3:2: the declared kinds by their ``ChannelKind``, the rest by §3's table."""
    assert place_acts.kind_of(place) == kind
    assert place_acts.audience_of(place) == audience


def test_the_declared_kinds_are_read_from_their_channel_kind() -> None:
    """§3:2: ``ChannelKind.audience`` is what the listing reads for a declared kind."""
    for declared in (TELEGRAM, TASK_SCHEDULER_KIND, APPROVALS_KIND):
        assert declared.audience is Audience.PRIVATE
        assert place_acts.audience_of(f"{declared.channel_type}:x") == _OWNER


def test_the_held_places_are_the_connections_that_are_places() -> None:
    """§3:6, ADR-0381 §2:1: not the system's own chat, which is one connection, nor a source."""
    held = (
        ThingKey(kind=ThingKind.CONNECTION, identifier=OWN_CHAT_CONNECTION),
        ThingKey(kind=ThingKind.CONNECTION, identifier=_LINE),
        ThingKey(kind=ThingKind.CONNECTION, identifier="account:conn-mail"),
        ThingKey(kind=ThingKind.SOURCE, identifier="calendar"),
    )

    assert place_acts.held_places(held) == frozenset({_LINE, "account:conn-mail"})


# --- the production engine ----------------------------------------------------------------


def _engine(
    *, chat: ConversationStore, settings: PlaceSettingsStore | None, held: tuple[ThingKey, ...]
) -> Engine:
    """An engine over ``chat`` and ``settings``, holding ``held``, the rest fakes."""
    memory = FakeMemoryStore()
    plans = FakePlanStore()
    trail = FakeAuditTrail()
    return Engine(
        chat_reader=False,
        grant_operations=_grant_operations(),
        connection_operations=_connection_operations(),
        plans=plans,
        trail=trail,
        spend=trail,
        reads=FakeSourceReadTrail(),
        memory=memory,
        traces=FakeTraceRetention(),
        trace_sink=FakeTraceSink(),
        trace_retention=TRACE_RETENTION,
        conversations=ConversationLifecycle(conversations=chat, memory=memory, retention=RETENTION),
        stores=BoundStores(memory=memory, conversations=chat, plans=plans),
        held_things=held,
        place_settings=settings,
    )


@pytest.fixture
def sqlite_chat() -> Iterator[SqliteConversationStore]:
    """The SQLite conversation store, in memory, built to withhold as the root builds it."""
    chat = SqliteConversationStore(path=":memory:")
    try:
        yield chat
    finally:
        chat.close()


async def test_an_engine_with_no_store_of_place_settings_refuses_both_acts(
    sqlite_chat: SqliteConversationStore,
) -> None:
    """A wiring defect, raised rather than answered as though no place had a record."""
    engine = _engine(chat=sqlite_chat, settings=None, held=())

    with pytest.raises(ConfigurationError):
        await engine.places()
    with pytest.raises(ConfigurationError):
        await engine.set_starting_viewers(_LINE, viewers=converted_viewers(_ANYONE))


async def test_the_engine_sets_and_lists_over_the_sqlite_stores(
    sqlite_chat: SqliteConversationStore, tmp_path: Path
) -> None:
    """§3:6 over the stores the composition root opens: a level set survives a reopening.

    The conversation is read through the SQLite conversation store bound to the owner's
    sight, and the level written to the SQLite store of place settings on its own file.
    """
    path = tmp_path / "place_settings.db"
    settings = SqlitePlaceSettingsStore(path=path)
    held = (ThingKey(kind=ThingKind.CONNECTION, identifier=_LINE),)
    try:
        engine = _engine(chat=sqlite_chat, settings=settings, held=held)
        conversation = await sqlite_chat.start(score=OWNERS_STAMPS)
        place = f"conversation:{conversation.id}"

        answered = await engine.set_starting_viewers(place, viewers=converted_viewers(_ANYONE))
        with pytest.raises(StartLevelRefusedError):
            await engine.set_starting_viewers(
                "conversation:never", viewers=converted_viewers(_ANYONE)
            )
        listed = await engine.places()
    finally:
        settings.close()

    owner = Viewers.named((OWNER_PERSON_ID,))
    assert answered == PlaceView(
        place=place,
        kind="conversation",
        audience=owner,
        carrier=PlaceCarrier.hub(),
        starting_viewers=Viewers.anyone(),
    )
    assert listed == tuple(
        sorted(
            (
                answered,
                PlaceView(
                    place=_LINE,
                    kind="telegram",
                    audience=owner,
                    carrier=PlaceCarrier.unidentified(),
                    starting_viewers=Viewers.named((OWNER_PERSON_ID, COMMON_PROVIDERS_GROUP_ID)),
                ),
            ),
            key=lambda one: one.place,
        )
    )
    reopened = SqlitePlaceSettingsStore(path=path)
    try:
        assert [(one.place, one.starting_viewers) for one in await reopened.export()] == [
            (place, Viewers.anyone())
        ]
    finally:
        reopened.close()


class _Moving(FakeConversationStore):
    """A conversation store that makes its least recent conversation active after each read.

    So a listing paging by offset through activity order, which a conversation made active
    between two pages moves through, would miss one; a listing in one read misses none.
    """

    def __init__(self) -> None:
        super().__init__()
        self.reads = 0

    async def recent(self, *, limit: int = 50, offset: int = 0) -> list[Conversation]:
        self.reads += 1
        page = await super().recent(limit=limit, offset=offset)
        every = await super().recent(limit=2**63 - 1)
        if every:
            await self.mark_active(every[-1].id)
        return page


async def test_every_conversation_is_listed_while_activity_moves() -> None:
    """§3:6: each conversation, past any page size, read once so none is skipped."""
    chat = _Moving()
    started = [await chat.start(score=OWNERS_STAMPS) for _ in range(250)]

    # Unbound, so the read this case moves is the one the listing makes; the engine and
    # the fake hand it the store bound to the owner's sight.
    places = await place_acts.conversation_places(chat)

    assert sorted(places) == sorted(f"conversation:{one.id}" for one in started)
    assert chat.reads == 1
