"""PA's two readings that touch what is stored and checked (ADR-0424 §6:1, ADR-0420 §8:8).

**A hub chat message's stamps** are fixed from its place's starting viewers when it is
written (ADR-0424 §6:1, §3's table: "Every message's stamp there"), each group resolved to
its present members (ADR-0417 §3:7): with the common providers holding no member, as on
``main`` before the deploy's step 5, a message's score is exactly what it was; with one, the
stamp names it; and no derived placement moves, so no check reading one changes.

**A link of a connection's account** (``Account(kind="connection", ...)``, the coordinator's
ruling R3 on PR #4085) is read as the code reads any kind that declares no most sureness
(ADR-0366 §5:2): its level is none, ``lower_link`` refuses it as it refuses any link not
the owner's, and the owner's listing of links does not show it. Each is pinned here so a
later lane that changes it does so knowingly: what sureness such a link gives is #4086's.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from test_chat_reader import _conversation, _harness, _messages, _said

from ai_assistant.core.channel_validation import link_level, most_sureness
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    LowerLinkOutcome,
    LowerLinkRefusal,
    MessageAuthor,
    PeopleSet,
    Sureness,
    ThingKey,
    ThingKind,
    Viewers,
    derived_reach,
)
from ai_assistant.orchestration import place_acts
from ai_assistant.testing import FakeAssistantEngine, FakeIdentityStore, FakePlaceSettingsStore

if TYPE_CHECKING:
    from ai_assistant.core.types import Score

pytestmark = pytest.mark.anyio

_OWNER_ONLY: Final = Viewers.named((OWNER_PERSON_ID,))


def _viewers_of(score: Score) -> set[Viewers]:
    return {one.viewers for one in score.stamps}


async def _written_score(identities: FakeIdentityStore) -> Score:
    """The score of one hub chat message written over ``identities``, its place unset."""
    harness = _harness(place_settings=FakePlaceSettingsStore(), identities=identities)
    conversation = await _conversation(harness)
    await harness.engine.write_message(conversation, message=_said("m-1", "hi"))
    (message,) = [
        one
        for one in await _messages(harness.conversation_store, conversation)
        if one.author is MessageAuthor.USER
    ]
    return message.score


async def test_a_message_in_a_default_chat_with_no_provider_is_scored_as_before() -> None:
    """ADR-0424 §3's note "Before the group has members": the stamp names the owner alone,
    as the owner's label gave it, and its derived placement is the owner's."""
    score = await _written_score(FakeIdentityStore())

    assert _viewers_of(score) == {_OWNER_ONLY}
    assert {one.speaker for one in score.stamps} <= {OWNER_PERSON_ID, UNKNOWN}


async def test_a_message_in_a_default_chat_names_each_common_provider_in_its_stamp() -> None:
    """ADR-0424 §6:1, ADR-0417 §3:7: the group's present member named, the group not."""
    identities = FakeIdentityStore()
    made = await identities.create_entity(by=OWNER_PERSON_ID)
    assert made.record_id is not None
    await identities.set_group_members(
        COMMON_PROVIDERS_GROUP_ID, (made.record_id,), by=OWNER_PERSON_ID
    )

    score = await _written_score(identities)

    assert _viewers_of(score) == {Viewers.named((OWNER_PERSON_ID, made.record_id))}


async def test_no_derived_placement_moves_when_a_provider_is_named() -> None:
    """Deliverable 8: what the built checks read, the placement derived from the score,
    names the persons alone, so it is the owner's with or without the provider."""
    plain = await _written_score(FakeIdentityStore())
    identities = FakeIdentityStore()
    made = await identities.create_entity(by=OWNER_PERSON_ID)
    assert made.record_id is not None
    await identities.set_group_members(
        COMMON_PROVIDERS_GROUP_ID, (made.record_id,), by=OWNER_PERSON_ID
    )
    with_provider = await _written_score(identities)

    assert derived_reach(plain) == derived_reach(with_provider) == PeopleSet.owner()


async def test_the_start_level_an_event_records_is_its_audiences_persons() -> None:
    """ADR-0424 §3:4, the coordinator's answer (ii): an event's label is
    ``start_level_now``'s, the persons the starting viewers name, so a place of a channel
    no kind declares records anyone, and a declared private place the owner, as before."""
    store = FakePlaceSettingsStore()

    assert await place_acts.start_level_now(store, "informational_event:feed") == (
        PeopleSet.anyone()
    )
    assert await place_acts.start_level_now(store, "task_scheduler:schedule") == (PeopleSet.owner())


# --- a link of a connection's account, as the code reads it (#4086 open) ----------------


async def _connection_link(engine: FakeAssistantEngine) -> str:
    made = await engine.create_entity()
    assert made.record_id is not None
    linked = await engine.link_entity(made.record_id, "account:conn-search")
    assert linked.record_id is not None
    return linked.record_id


def _engine() -> FakeAssistantEngine:
    engine = FakeAssistantEngine()
    engine.identities = FakeIdentityStore()
    engine.held_things = (ThingKey(kind=ThingKind.CONNECTION, identifier="account:conn-search"),)
    return engine


async def test_a_connection_links_level_is_none_as_any_undeclared_kinds_is() -> None:
    """ADR-0366 §5:2 as the code reads it today: the kind declares no most, so none.

    Pinned so a lane that gives a connection a sureness (#4086) changes it knowingly.
    """
    engine = _engine()
    link_id = await _connection_link(engine)
    assert engine.identities is not None
    held = await engine.identities.find_link(place_acts.connection_account("account:conn-search"))

    assert held is not None
    assert held.id == link_id
    assert most_sureness(place_acts.CONNECTION_ACCOUNT_KIND) is Sureness.NONE
    assert link_level(held) is Sureness.NONE


async def test_lower_link_refuses_a_connection_link_as_it_refuses_any_not_the_owners() -> None:
    """ADR-0373 §2:3 as built: ``lower_link`` reaches the owner's links alone (#4086)."""
    engine = _engine()
    link_id = await _connection_link(engine)

    for level in (Sureness.WEAK, UNKNOWN):
        lowered = await engine.lower_link(link_id, level=level)
        assert lowered.outcome is LowerLinkOutcome.REFUSED
        assert lowered.refusal is LowerLinkRefusal.UNKNOWN_LINK


async def test_the_owners_listing_of_links_does_not_show_a_connection_link() -> None:
    """ADR-0373 §3:1 as built: the listing is of the owner's links alone (#4086)."""
    engine = _engine()
    link_id = await _connection_link(engine)

    listed = await engine.linked_accounts()

    assert link_id not in {one.link_id for one in listed}
