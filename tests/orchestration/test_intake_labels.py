"""ADR-0393 §5:1 to §5:3 at intake: a message's label fixed once, an input's, a work's floor.

A hub chat message's label is its place's start level at the transcript write, and stays
so whatever the level is when the chat's reader takes it in (§5:1); an input records its
messages' labels and an input no person sent its place's start level when it arrived
(§5:2); the work's floor is their meet, written at admission and met again at each join,
so it only falls at a join (§5:3). The start level is read as the owner's listing reads it,
a place with no record reading its audience. Nothing reads a label or a floor to decide
anything yet, so what these cases pin is what is recorded.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final, cast

from phases_support import hold_start_waits
from test_chat_reader import _answered, _conversation, _episodes, _harness, _said

from ai_assistant.core.errors import PlaceSettingsStoreError
from ai_assistant.core.types import (
    ChannelIdentity,
    ChannelInput,
    JoinedInput,
    PeopleSet,
    Placement,
    PlacementSetter,
    PlaceSettings,
    RecordedInputMessage,
    RecordHome,
    TextChannelPayload,
    WholeTextReply,
    home_people,
)
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.orchestration.place_acts import audience_of, start_level_now
from ai_assistant.testing import FakePlaceSettingsStore

if TYPE_CHECKING:
    import pytest

    from ai_assistant.core.protocols import PlaceSettingsStore

_AT: Final = datetime(2026, 11, 29, 9, 0, tzinfo=UTC)
_ANYONE: Final = PeopleSet.anyone()
_OWNER: Final = PeopleSet.owner()
_CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="chat-1")
_ACTIVATION: Final = "3f2c1a9e-8b4d-4c6e-9f1a-2b3c4d5e6f70"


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
    await store.set_start_level("conversation:chat-1", _ANYONE)
    assert await start_level_now(store, "conversation:chat-1") == _ANYONE


async def test_no_store_and_a_failing_store_read_as_the_audience() -> None:
    """The narrowest a place's level can be (ADR-0372 §2:1): a label is never wider."""
    assert await start_level_now(None, "conversation:chat-1") == _OWNER
    assert await start_level_now(_failing(), "conversation:chat-1") == _OWNER
    assert await start_level_now(_failing(), "informational_event:feed") == _ANYONE


# --- the floor, written at admission and met at each join ----------------------------


def _joined(label: PeopleSet) -> JoinedInput:
    return JoinedInput(
        joined_at=_AT + timedelta(seconds=5),
        channel=_CHAT,
        messages=(RecordedInputMessage(text="for four", sent_at=_AT),),
        taken_over_from="act-0",
        labels=(label,),
    )


def test_the_trigger_records_its_labels_and_the_floor_is_their_meet() -> None:
    state = admit_channel(
        ChannelInput(target=_CHAT, payload=TextChannelPayload(text="Book Riverside")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ACTIVATION,
        labels=(_ANYONE, _OWNER),
    )
    assert state.trigger.labels == (_ANYONE, _OWNER)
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
    assert record.mark is None, "no write of this build keeps the mark"


def test_an_input_with_no_label_records_no_floor() -> None:
    state = admit_channel(
        ChannelInput(target=_CHAT, payload=TextChannelPayload(text="Book Riverside")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ACTIVATION,
    )
    assert state.floor is None
    assert state.open_processing().floor is None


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

    await settings.set_start_level(place, _ANYONE)
    await harness.engine.write_message(conversation, message=_said("m-1", "first"))
    await settings.set_start_level(place, _OWNER)
    await harness.engine.write_message(conversation, message=_said("m-2", "second"))
    await settings.set_start_level(place, _ANYONE)
    over.set()
    await _answered(harness, conversation, 1)

    (episode,) = await _episodes(harness.memory)
    processing = episode.processing_record
    assert processing is not None
    assert processing.trigger.labels == (_ANYONE, _OWNER)
    assert processing.floor == _OWNER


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
    await settings.set_start_level(f"conversation:{conversation}", _ANYONE)

    await harness.engine.write_message(conversation, message=_said("m-1", "hi"))
    await _answered(harness, conversation, 1)

    (episode,) = await _episodes(harness.memory)
    assert episode.placement.reach == home_people(episode.home) == _OWNER
    assert episode.placement.set_by is PlacementSetter.DERIVED
    assert episode.placement.set_at is not None
    assert episode.placement != Placement()
    assert episode.home == RecordHome.owners()
