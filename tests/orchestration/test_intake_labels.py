"""ADR-0393 §5:1 to §5:3 at intake: a message's label fixed once, an input's, a work's floor.

A hub chat message's label is its place's start level at the transcript write, stored as
the message's score where the conversation store keeps it (§4:2, §5:1), and stays so
whatever the level is when the chat's reader takes it in; an input records its
messages' labels and an input no person sent its place's start level when it arrived
(§5:2); the work's floor is their meet, written at admission and met again at each join,
so it only falls at a join (§5:3). The start level is read as the owner's listing reads it,
a place with no record reading its audience. Nothing reads a label or a floor to decide
anything yet, so what these cases pin is what is recorded.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final, cast

from channel_receiver_contract import event_input
from phases_support import event, hold_start_waits, phases_harness
from test_chat_reader import _answered, _conversation, _episodes, _harness, _messages, _said
from test_engine import AT

from ai_assistant.core.errors import PlaceSettingsStoreError
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    HUB_ENTITY_ID,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationEnding,
    ChannelIdentity,
    ChannelInput,
    EpisodicMemory,
    InformationalEventResult,
    JoinedInput,
    MessageAuthor,
    PeopleSet,
    Placement,
    PlacementSetter,
    PlaceSettings,
    RecordedInputMessage,
    RecordHome,
    TextChannelPayload,
    Viewers,
    WholeTextReply,
    converted_viewers,
    home_people,
    said_score,
)
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.orchestration.matters import held_inputs
from ai_assistant.orchestration.place_acts import (
    audience_of,
    start_level_now,
    starting_viewers_now,
    viewers_resolved,
)
from ai_assistant.testing import (
    FakeConversationStore,
    FakeIdentityStore,
    FakeMemoryStore,
    FakePlaceSettingsStore,
)
from ai_assistant.testing.scores import OWNERS_SAY

if TYPE_CHECKING:
    import pytest

    from ai_assistant.core.protocols import PlaceSettingsStore

_AT: Final = datetime(2026, 11, 29, 9, 0, tzinfo=UTC)
_ANYONE: Final = PeopleSet.anyone()
_OWNER: Final = PeopleSet.owner()
_CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="chat-1")
_ACTIVATION: Final = "3f2c1a9e-8b4d-4c6e-9f1a-2b3c4d5e6f70"
_OLDER: Final = "7a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"


# --- the start level as intake reads it -----------------------------------------------


class _FailingStore:
    """A store of place settings whose read fails, as a store fault does."""

    async def settings(self, place: str) -> PlaceSettings | None:
        del place
        msg = "the store of place settings could not be read"
        raise PlaceSettingsStoreError(msg)


def _failing() -> PlaceSettingsStore:
    return cast("PlaceSettingsStore", _FailingStore())


async def test_a_place_with_no_record_reads_its_audience() -> None:
    store = FakePlaceSettingsStore()
    for place in ("conversation:chat-1", "telegram:line-1", "informational_event:feed"):
        assert await start_level_now(store, place) == audience_of(place)
    assert await start_level_now(store, "conversation:chat-1") == _OWNER
    assert await start_level_now(store, "informational_event:feed") == _ANYONE


async def test_a_place_set_to_anyone_reads_anyone() -> None:
    store = FakePlaceSettingsStore()
    await store.set_starting_viewers("conversation:chat-1", converted_viewers(_ANYONE))
    assert await start_level_now(store, "conversation:chat-1") == _ANYONE


async def test_no_store_reads_as_no_record_and_a_failing_store_as_no_one() -> None:
    """A label is never wider than the place could be: a store that fails reads no one,
    since an audience may have been set narrower than its kind declares (ADR-0420 §8:1)."""
    assert await start_level_now(None, "conversation:chat-1") == _OWNER
    assert await start_level_now(_failing(), "conversation:chat-1") == PeopleSet.no_one()
    assert await start_level_now(_failing(), "informational_event:feed") == PeopleSet.no_one()


async def test_a_failing_store_never_widens_a_place_whose_audience_was_set_narrower() -> None:
    """The review's finding on tree ``259716040ea0``: a place set to the owner alone, its
    kind declaring anyone, reads no one when its store fails, never anyone."""
    store = FakePlaceSettingsStore()
    owner = Viewers.named((OWNER_PERSON_ID,))
    await store.set_audience("door_sensor:front", owner, starting_viewers=owner)
    assert await start_level_now(store, "door_sensor:front") == _OWNER
    assert await starting_viewers_now(store, None, "door_sensor:front") == owner

    store.fail_next()
    assert await start_level_now(store, "door_sensor:front") == PeopleSet.no_one()
    store.fail_next()
    assert await starting_viewers_now(store, None, "door_sensor:front") == Viewers.no_one()


async def test_a_group_among_viewers_is_replaced_by_its_members_as_the_store_holds_them() -> None:
    """ADR-0417 §3:7 (the review's architecture 11 on tree ``15fa636afaf0``; the PR's
    reading 98 gives way): the code that fixes a stamp names a group's members, read from
    the identity store, in place of the group. A group with no member, a store not wired
    and a store that fails each give no member in its place, narrower and never wider;
    viewers naming no group, anyone among them, are as they were."""
    store = FakeIdentityStore()
    minted = await store.create_entity(by=OWNER_PERSON_ID)
    assert minted.record_id is not None
    held = Viewers.named((OWNER_PERSON_ID, HUB_ENTITY_ID, COMMON_PROVIDERS_GROUP_ID))
    without = Viewers.named((OWNER_PERSON_ID, HUB_ENTITY_ID))

    assert await viewers_resolved(store, held) == without
    await store.set_group_members(COMMON_PROVIDERS_GROUP_ID, [minted.record_id], by=OWNER_PERSON_ID)
    assert await viewers_resolved(store, held) == Viewers.named(
        (OWNER_PERSON_ID, HUB_ENTITY_ID, minted.record_id)
    )
    assert await viewers_resolved(None, held) == without
    store.fail_next()
    assert await viewers_resolved(store, held) == without
    assert await viewers_resolved(store, without) == without
    assert await viewers_resolved(store, Viewers.anyone()) == Viewers.anyone()


# --- the floor, written at admission and met at each join ----------------------------


async def test_the_starting_viewers_now_keep_what_the_record_holds() -> None:
    """ADR-0417 §6, ADR-0424 §3:1: an update's viewers are the place's starting viewers
    themselves, an entity and a group kept, with its audience (ADR-0372 §2:2); with no
    record, or no store wired, its audience with the common providers; no one where the
    store fails, never wider than the place could be."""
    store = FakePlaceSettingsStore()
    held = Viewers.named((OWNER_PERSON_ID, HUB_ENTITY_ID, COMMON_PROVIDERS_GROUP_ID))
    await store.set_starting_viewers("telegram:line-1", held)
    default = Viewers.named((OWNER_PERSON_ID, COMMON_PROVIDERS_GROUP_ID))

    assert await starting_viewers_now(store, None, "telegram:line-1") == held
    assert await starting_viewers_now(store, None, "conversation:chat-1") == default
    assert await starting_viewers_now(None, None, "conversation:chat-1") == default
    assert await starting_viewers_now(None, None, "informational_event:feed") == Viewers.anyone()
    assert await starting_viewers_now(_failing(), None, "conversation:chat-1") == (Viewers.no_one())


def _joined(label: PeopleSet) -> JoinedInput:
    return JoinedInput(
        joined_at=_AT + timedelta(seconds=5),
        channel=_CHAT,
        messages=(
            RecordedInputMessage(
                text="for four",
                sent_at=_AT,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING, (label,)),
            ),
        ),
        taken_over_from="act-0",
        score=said_score(OWNERS_SAY, LOWERS_NOTHING, (label,)),
    )


def test_the_trigger_records_its_labels_and_the_floor_is_their_meet() -> None:
    state = admit_channel(
        ChannelInput(target=_CHAT, payload=TextChannelPayload(text="Book Riverside")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ACTIVATION,
        labels=(_ANYONE, _OWNER),
    )
    # ADR-0417 §9: an input's labels come back as their one meet.
    assert state.trigger.labels == (_OWNER,)
    assert state.floor == _OWNER
    assert state.open_processing().floor == _OWNER


def test_the_floor_only_falls_at_a_join() -> None:
    state = admit_channel(
        ChannelInput(target=_CHAT, payload=TextChannelPayload(text="Book Riverside")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ACTIVATION,
        labels=(_ANYONE,),
    )
    assert state.open_processing().floor == _ANYONE

    state.take_inputs([_joined(_ANYONE)], merged=["act-0"])
    assert state.open_processing().floor == _ANYONE

    state.take_inputs([_joined(_OWNER)], merged=["act-0"])
    assert state.open_processing().floor == _OWNER

    state.take_inputs([_joined(_ANYONE)], merged=["act-0"])
    record = state.processing(_AT + timedelta(minutes=1), None)
    assert record.floor == _OWNER, "a later wider input never raises it"
    assert state.frozen_mark is None, "no write of this build keeps the mark"


def test_an_input_with_no_label_records_the_floor_anyone() -> None:
    """ADR-0431 §3:1, §3:2: an input's label is the one reach its score derives, so one
    recorded with no label derives anyone, and the work's floor is anyone, never none."""
    state = admit_channel(
        ChannelInput(target=_CHAT, payload=TextChannelPayload(text="Book Riverside")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ACTIVATION,
    )
    assert state.floor == _ANYONE
    assert state.open_processing().floor == _ANYONE


# --- the hub chat: fixed at the transcript write -------------------------------------


async def test_a_label_fixed_at_the_transcript_write_does_not_move(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§5:1: each message keeps the level its place had when it was written, though the
    owner sets the level again before the reader takes either in."""
    settings = FakePlaceSettingsStore()
    harness = _harness(place_settings=settings, chat_start_wait=timedelta(milliseconds=200))
    conversation = await _conversation(harness)
    place = f"conversation:{conversation}"
    over = hold_start_waits(harness, monkeypatch)

    await settings.set_starting_viewers(place, converted_viewers(_ANYONE))
    await harness.engine.write_message(conversation, message=_said("m-1", "first"))
    await settings.set_starting_viewers(place, converted_viewers(_OWNER))
    await harness.engine.write_message(conversation, message=_said("m-2", "second"))
    await settings.set_starting_viewers(place, converted_viewers(_ANYONE))
    over.set()
    await _answered(harness, conversation, 1)

    (episode,) = await _episodes(harness.memory)
    processing = episode.processing_record
    assert processing is not None
    # ADR-0417 §9: an input's labels come back as their one meet.
    assert processing.trigger.labels == (_OWNER,)
    assert processing.floor == _OWNER
    said = [
        one
        for one in await _messages(harness.conversation_store, conversation)
        if one.author is MessageAuthor.USER
    ]
    assert [one.placement.reach for one in said] == [_ANYONE, _OWNER], (
        "each message's stored score is the level at its write, not the level now"
    )
    assert said[0].placement == Placement(), "anyone is the score nothing narrowed"
    assert said[1].placement.set_by is PlacementSetter.DERIVED
    # ADR-0417 §9: a derived placement carries no instant.
    assert said[1].placement.set_at is None


async def test_a_message_the_work_sends_is_scored_for_its_home_s_people() -> None:
    """§4:4: the work's reply into a chat set to anyone is its home's people's, derived."""
    settings = FakePlaceSettingsStore()
    harness = _harness(place_settings=settings)
    conversation = await _conversation(harness)
    await settings.set_starting_viewers(f"conversation:{conversation}", converted_viewers(_ANYONE))

    await harness.engine.write_message(conversation, message=_said("m-1", "hi"))
    written = await _answered(harness, conversation, 1)

    (reply,) = [one for one in written if one.author is MessageAuthor.ASSISTANT]
    assert reply.placement.reach == home_people(reply.home) == _OWNER
    assert reply.placement.set_by is PlacementSetter.DERIVED
    # ADR-0417 §9: a derived placement carries no instant.
    assert reply.placement.set_at is None


async def test_a_message_written_at_the_owners_level_is_labelled_for_the_owner() -> None:
    harness = _harness(place_settings=FakePlaceSettingsStore())
    conversation = await _conversation(harness)

    await harness.engine.write_message(conversation, message=_said("m-1", "hi"))
    await _answered(harness, conversation, 1)

    (episode,) = await _episodes(harness.memory)
    processing = episode.processing_record
    assert processing is not None
    assert processing.trigger.labels == (_OWNER,)
    assert processing.floor == _OWNER


async def test_a_works_episode_is_scored_for_its_home_s_people() -> None:
    """§4:4: whatever the place's level, a work's record is its home's people's, derived."""
    settings = FakePlaceSettingsStore()
    harness = _harness(place_settings=settings)
    conversation = await _conversation(harness)
    await settings.set_starting_viewers(f"conversation:{conversation}", converted_viewers(_ANYONE))

    await harness.engine.write_message(conversation, message=_said("m-1", "hi"))
    await _answered(harness, conversation, 1)

    (episode,) = await _episodes(harness.memory)
    assert episode.placement.reach == home_people(episode.home) == _OWNER
    assert episode.placement.set_by is PlacementSetter.DERIVED
    assert episode.placement.set_at is None, "ADR-0417 §9's note: no instant comes back"
    assert episode.placement != Placement()
    assert episode.home == RecordHome.owners()


async def test_a_repeat_fixes_no_label_so_a_level_set_since_never_reaches_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§5:1, ADR-0372 §2:4: a repeated write names the message its first write recorded and
    records nothing, so the score that first write stored stands, and a level set since
    never reaches it."""
    settings = FakePlaceSettingsStore()
    harness = _harness(place_settings=settings, chat_start_wait=timedelta(milliseconds=200))
    conversation = await _conversation(harness)
    place = f"conversation:{conversation}"
    over = hold_start_waits(harness, monkeypatch)

    await harness.engine.write_message(conversation, message=_said("m-1", "first"))
    await settings.set_starting_viewers(place, converted_viewers(_ANYONE))
    again = await harness.engine.write_message(conversation, message=_said("m-1", "first"))
    assert again.position == 1
    (stored,) = await _messages(harness.conversation_store, conversation)
    assert stored.placement.reach == _OWNER
    over.set()
    await _answered(harness, conversation, 1)

    (episode,) = await _episodes(harness.memory)
    processing = episode.processing_record
    assert processing is not None
    assert processing.trigger.labels == (_OWNER,)


# --- an input no person sent: its place's start level when it arrived -----------------


class _StalledStore:
    """A store of place settings whose read never answers, as a contended store's may not."""

    async def settings(self, place: str) -> PlaceSettings | None:
        del place
        await asyncio.Event().wait()
        return None


async def test_an_event_records_its_places_start_level_when_it_arrived() -> None:
    """ADR-0372 §3:1: an informational event's place declares no audience, so it is anyone,
    and a record naming a narrower level reads as the people of both (ADR-0372 §2:2)."""
    settings = FakePlaceSettingsStore()
    await settings.set_starting_viewers(
        "informational_event:thermostat-1", converted_viewers(_OWNER)
    )
    harness = phases_harness(place_settings=settings)

    _, episode = await event(harness)

    processing = episode.processing_record
    assert processing is not None
    assert processing.trigger.labels == (_ANYONE,)
    assert processing.floor == _ANYONE


async def test_a_stalled_read_of_an_events_level_keeps_the_events_budget() -> None:
    """The read is bounded by the event's own deadline: a read that does not answer ends
    the event as one whose budget ran out, its label no one: never wider than the place
    could be, since its audience may have been set narrower than its kind declares."""
    harness = phases_harness(place_settings=cast("PlaceSettingsStore", _StalledStore()))

    result = await asyncio.wait_for(
        harness.engine.receive(event_input(), reply=None, timeout=timedelta(milliseconds=50)),
        timeout=5,
    )

    assert isinstance(result.result, InformationalEventResult)
    assert result.result.ended is ActivationEnding.COULDNT_FINISH
    assert result.capture.episode_id is not None
    episode = await harness.memory.get(result.capture.episode_id)
    assert isinstance(episode, EpisodicMemory)
    assert episode.processing_record is not None
    assert episode.processing_record.trigger.labels == (PeopleSet.no_one(),)


async def test_a_message_is_taken_in_at_the_label_its_write_stored(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§5:1: the reader reads the stored score, so a take-in after the level moved, a
    retried one or one after a restart alike, reads the label the write fixed."""
    settings = FakePlaceSettingsStore()
    harness = _harness(place_settings=settings)
    conversation = await _conversation(harness)
    place = f"conversation:{conversation}"
    await settings.set_starting_viewers(place, converted_viewers(_ANYONE))
    over = hold_start_waits(harness, monkeypatch)
    await harness.engine.write_message(conversation, message=_said("m-1", "first"))
    await settings.set_starting_viewers(place, converted_viewers(_OWNER))

    waiting = await harness.conversation_store.untaken_messages(conversation)
    assert [one.placement.reach for one in waiting] == [_ANYONE]
    over.set()
    await _answered(harness, conversation, 1)

    (episode,) = await _episodes(harness.memory)
    processing = episode.processing_record
    assert processing is not None
    assert processing.trigger.labels == (_ANYONE,)


async def test_a_restart_takes_a_message_in_at_the_label_its_write_stored() -> None:
    """§5:1: the label lives where the message is stored, so an engine built after the
    write, over the same stores, with the place's level set since, reads it as fixed."""
    conversations = FakeConversationStore(now=lambda: AT)
    memory = FakeMemoryStore(now=lambda: AT)
    settings = FakePlaceSettingsStore()
    before = _harness(
        store=conversations, memory=memory, place_settings=settings, chat_reader=False
    )
    conversation = await _conversation(before)
    place = f"conversation:{conversation}"
    await settings.set_starting_viewers(place, converted_viewers(_ANYONE))
    await before.engine.write_message(conversation, message=_said("m-1", "written open"))
    await before.engine.aclose()
    await settings.set_starting_viewers(place, converted_viewers(_OWNER))

    after = _harness(store=conversations, memory=memory, place_settings=settings)
    await after.engine.start()
    await _answered(after, conversation, 1)

    (episode,) = await _episodes(memory)
    processing = episode.processing_record
    assert processing is not None
    assert processing.trigger.labels == (_ANYONE,)
    assert processing.floor == _ANYONE


def test_an_absorbed_work_brings_every_input_with_the_labels_it_recorded() -> None:
    """§5:2, §5:3: an absorption or a take brings each input the other work holds, its
    trigger's and each it took in, with the labels each recorded, and the floor of the
    work that takes them falls to their meet (``held_inputs``)."""
    older = admit_channel(
        ChannelInput(target=_CHAT, payload=TextChannelPayload(text="Book Riverside")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _OLDER,
        labels=(_OWNER,),
    )
    older.input_messages = (
        RecordedInputMessage(
            text="Book Riverside",
            sent_at=_AT,
            # Its input's label when it arrived, its stamp's viewers (ADR-0417 §6's row; the
            # coordinator's ruling A2 on PR #4021), which the input it joins as keeps (A3).
            score=said_score(OWNERS_SAY, LOWERS_NOTHING, (_OWNER,)),
        ),
    )
    older.take_inputs([_joined(_ANYONE)], merged=["act-0"])
    newer = admit_channel(
        ChannelInput(target=_CHAT, payload=TextChannelPayload(text="for four")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ACTIVATION,
        labels=(_ANYONE,),
    )
    assert newer.floor == _ANYONE

    brought = held_inputs(older, at=_AT + timedelta(seconds=10))
    newer.take_inputs(brought, merged=[_OLDER])

    assert [one.labels for one in newer.joined] == [(_OWNER,), (_ANYONE,)]
    assert all(one.taken_over_from == _OLDER for one in newer.joined)
    record = newer.processing(_AT + timedelta(minutes=1), None)
    assert record.floor == _OWNER
