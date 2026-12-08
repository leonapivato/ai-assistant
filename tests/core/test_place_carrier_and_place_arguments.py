"""ADR-0420 §8's ``core`` values: a place's carrier and the place commands' argument checks.

``PlaceCarrier`` (§8:3) names an entity exactly where an entity carries the place; the hub
and an unidentified carrier name no one. ``place_viewers_arguments``, ``provider_entity``,
``connection_spelling`` and ``group_members`` are the one check each command's arguments
take in the engine, the canonical fake and the wire client alike (ADR-0085 §9).
"""

from __future__ import annotations

from typing import Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    HUB_ENTITY_ID,
    OWN_CHAT_CONNECTION,
    OWNER_PERSON_ID,
    PeopleSet,
    PlaceCarrier,
    PlaceCarrierKind,
    Viewers,
    connection_spelling,
    group_members,
    place_viewers_arguments,
    provider_entity,
)

_ENTITY: Final = "entity:" + "a" * 32


def test_a_carrier_names_an_entity_exactly_where_one_carries_the_place() -> None:
    """§8:3: the hub and an unidentified carrier add no one to an audience."""
    assert PlaceCarrier.of(_ENTITY).named == (_ENTITY,)
    assert PlaceCarrier.hub().named == ()
    assert PlaceCarrier.unidentified().named == ()
    with pytest.raises(ValidationError):
        PlaceCarrier(kind=PlaceCarrierKind.HUB, entity=_ENTITY)
    with pytest.raises(ValidationError):
        PlaceCarrier(kind=PlaceCarrierKind.ENTITY)


@pytest.mark.parametrize("named", [OWNER_PERSON_ID, COMMON_PROVIDERS_GROUP_ID, "no-scheme"])
def test_a_carrier_is_an_entity_never_a_person_or_a_group(named: str) -> None:
    with pytest.raises(ValidationError):
        PlaceCarrier.of(named)


@pytest.mark.parametrize(
    "viewers",
    [
        Viewers.anyone(),
        Viewers.no_one(),
        Viewers.named((OWNER_PERSON_ID, COMMON_PROVIDERS_GROUP_ID)),
        Viewers.named((OWNER_PERSON_ID, _ENTITY, HUB_ENTITY_ID)),
    ],
)
def test_a_place_takes_any_viewers_a_write_may_store(viewers: Viewers) -> None:
    """§8:1, ADR-0417 §10:2: the owner, entities and groups, or anyone."""
    assert place_viewers_arguments("telegram:line", viewers) == ("telegram:line", viewers)


@pytest.mark.parametrize(
    "viewers",
    [
        PeopleSet.owner(),
        "anyone",
        Viewers.named((OWNER_PERSON_ID,)).model_copy(
            update={"names": (OWNER_PERSON_ID, "person:" + "b" * 32)}
        ),
    ],
)
def test_a_place_refuses_what_is_not_viewers_a_write_may_store(viewers: object) -> None:
    with pytest.raises(ValueError, match="viewers"):
        place_viewers_arguments("telegram:line", viewers)


def test_a_place_takes_viewers_naming_another_person() -> None:
    """ADR-0429 §5:1: well formed; whether the person is held is the engine's (§5:3)."""
    viewers = Viewers.named(("person:" + "b" * 32, OWNER_PERSON_ID))

    assert place_viewers_arguments("telegram:line", viewers) == ("telegram:line", viewers)


@pytest.mark.parametrize("place", ["no-separator", " telegram:line", 7])
def test_a_place_refuses_what_is_not_a_place_string(place: object) -> None:
    with pytest.raises(ValueError, match="place"):
        place_viewers_arguments(place, Viewers.anyone())


def test_a_provider_command_takes_an_entity_but_the_hubs() -> None:
    """§8:8, §8:12, ADR-0414 §6:5."""
    assert provider_entity(_ENTITY) == _ENTITY
    for refused in (HUB_ENTITY_ID, OWNER_PERSON_ID, COMMON_PROVIDERS_GROUP_ID, "x", 7):
        with pytest.raises(ValueError):  # noqa: PT011 — each refused value has its own words
            provider_entity(refused)


def test_a_connection_is_spelled_as_a_thing_record_spells_one() -> None:
    """§8:8, ADR-0381 §3:2: a conversation is no connection; the system's own chat is."""
    for one in ("telegram:ref/42", "account:conn-search", OWN_CHAT_CONNECTION):
        assert connection_spelling(one) == one
    for refused in ("conversation:c-1", " account:padded", "", 7):
        with pytest.raises(ValueError):  # noqa: PT011 — each refused value has its own words
            connection_spelling(refused)


def test_a_groups_members_are_persons_and_entities_each_once() -> None:
    """§8:8: a group, and its members in the order first named."""
    assert group_members(COMMON_PROVIDERS_GROUP_ID, [_ENTITY, OWNER_PERSON_ID, _ENTITY]) == (
        COMMON_PROVIDERS_GROUP_ID,
        (_ENTITY, OWNER_PERSON_ID),
    )
    for group, members in (
        (OWNER_PERSON_ID, []),
        (COMMON_PROVIDERS_GROUP_ID, [COMMON_PROVIDERS_GROUP_ID]),
        (COMMON_PROVIDERS_GROUP_ID, "entity:one"),
        (COMMON_PROVIDERS_GROUP_ID, [7]),
    ):
        with pytest.raises(ValueError):  # noqa: PT011 — each refused value has its own words
            group_members(group, members)
