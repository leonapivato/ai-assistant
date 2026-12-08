"""The levels, each kind's declared most, and the identity and link types (ADR-0366 §5).

Four levels, closed and ordered from least to most (§5:1); each kind's declared most,
beside how it establishes authors, with none for a kind that declares nothing (§5:2); a
link's level, its kind's most or its lowest standing lowering, whichever is lower, and
Unknown where a lowering to Unknown stands (§5:3, §5:5; ADR-0417 §5:5); and the shapes an
identity, a link, a lowering, a group, a trust mark, an export and a write take (ADR-0417
§5).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.channel_validation import (
    link_level,
    most_sureness,
    sent_by_a_person,
)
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
    LinkedAccount,
    LinkRefusal,
    LinkWrite,
    LinkWriteKind,
    Lowering,
    StandingLowering,
    Sureness,
    TrustMark,
    Unknown,
    lowering_level,
)

_AT: Final = datetime(2026, 11, 23, 9, 0, tzinfo=UTC)
_ACT: Final = LinkAct(how=LinkActHow.DEVICE, by=OWNER_PERSON_ID)


def _lowering(level: Sureness | Unknown, *, withdrawn: bool = False, number: int = 1) -> Lowering:
    return Lowering(
        id=f"lowering:{number}",
        level=level,
        by=OWNER_PERSON_ID,
        made_at=_AT,
        withdrawn_at=_AT + timedelta(minutes=1) if withdrawn else None,
    )


def _link(kind: str, *lowerings: Lowering) -> Link:
    return Link(
        id="link:1",
        person_id=OWNER_PERSON_ID,
        account=Account(kind=kind, identifier="424242"),
        act=_ACT,
        made_at=_AT,
        lowerings=lowerings,
    )


# --- the four levels (§5:1) -----------------------------------------------------------


def test_the_levels_are_five_from_least_to_most_confirmed_last() -> None:
    """ADR-0417 §2:5, §2:6: ``confirmed`` added after ``strong``, ``none`` and ``strong`` kept."""
    assert list(Sureness) == [
        Sureness.NONE,
        Sureness.WEAK,
        Sureness.NORMAL,
        Sureness.STRONG,
        Sureness.CONFIRMED,
    ]
    assert [one.value for one in Sureness] == ["none", "weak", "normal", "strong", "confirmed"]
    assert [one.rank for one in Sureness] == [0, 1, 2, 3, 4]


def test_levels_compare_by_their_order_and_not_their_spelling() -> None:
    # Alphabetically "none" < "normal" < "strong" < "weak"; the order is the levels'.
    assert Sureness.WEAK < Sureness.NORMAL < Sureness.STRONG
    assert Sureness.NONE < Sureness.WEAK
    assert Sureness.NORMAL <= Sureness.NORMAL
    assert Sureness.STRONG > Sureness.WEAK
    assert Sureness.WEAK >= Sureness.NONE
    assert not Sureness.WEAK > Sureness.NORMAL
    assert min(Sureness.STRONG, Sureness.WEAK, Sureness.NORMAL) is Sureness.WEAK
    assert max(Sureness.NONE, Sureness.WEAK) is Sureness.WEAK
    assert sorted([Sureness.WEAK, Sureness.STRONG, Sureness.NONE]) == [
        Sureness.NONE,
        Sureness.WEAK,
        Sureness.STRONG,
    ]


@pytest.mark.parametrize("other", ["normal", "zzz", 1, None])
def test_a_level_compares_only_with_a_level(other: object) -> None:
    # Either way round: a level is a ``str``, so ``"normal" > level`` asks the level first.
    with pytest.raises(TypeError, match="only with a level"):
        _ = other > Sureness.WEAK
    with pytest.raises(TypeError, match="only with a level"):
        _ = other <= Sureness.WEAK
    with pytest.raises(TypeError, match="only with a level"):
        _ = Sureness.WEAK.__lt__(other)


def test_a_level_is_still_its_value_for_equality_and_storage() -> None:
    stored: str = "normal"
    assert stored == Sureness.NORMAL
    assert Sureness("weak") is Sureness.WEAK
    assert hash(Sureness.NONE) == hash("none")


# --- each kind's declared most (§5:2) -------------------------------------------------


@pytest.mark.parametrize("kind", ["conversation", "telegram"])
def test_the_hub_chat_and_the_line_give_normal(kind: str) -> None:
    assert most_sureness(kind) is Sureness.NORMAL


@pytest.mark.parametrize(
    "kind", ["email", "informational_event", "task_scheduler", "approvals", "unheard-of"]
)
def test_a_kind_that_declares_no_most_gives_none(kind: str) -> None:
    assert most_sureness(kind) is Sureness.NONE


@pytest.mark.parametrize(
    "kind", ["conversation", "telegram", "email", "informational_event", "task_scheduler"]
)
def test_a_kind_gives_more_than_none_exactly_where_a_person_sends_on_it(kind: str) -> None:
    """ADR-0368 §9:4: only a kind a person sends on by an account gives weak or above."""
    assert (most_sureness(kind) > Sureness.NONE) is sent_by_a_person(kind)


def test_no_kind_gives_strong_yet() -> None:
    """ADR-0366 §5:4: strong waits on combining several signals, which nothing builds."""
    kinds = ["conversation", "telegram", "email", "informational_event"]
    assert all(most_sureness(kind) < Sureness.STRONG for kind in kinds)


# --- a link's level (§5:3, §5:5) ------------------------------------------------------


def test_a_link_with_no_lowering_is_at_its_kinds_most() -> None:
    assert link_level(_link("telegram")) is Sureness.NORMAL
    assert link_level(_link("email")) is Sureness.NONE


def test_a_standing_lowering_lowers_a_link_and_a_withdrawn_one_does_not() -> None:
    assert link_level(_link("telegram", _lowering(Sureness.WEAK))) is Sureness.WEAK
    withdrawn = _link("telegram", _lowering(UNKNOWN, withdrawn=True))
    assert link_level(withdrawn) is Sureness.NORMAL
    assert withdrawn.standing_lowerings == ()


def test_the_lowest_standing_lowering_sets_the_level() -> None:
    link = _link(
        "telegram",
        _lowering(Sureness.WEAK, number=1),
        _lowering(UNKNOWN, withdrawn=True, number=2),
        _lowering(Sureness.WEAK, number=3),
    )

    assert link_level(link) is Sureness.WEAK
    assert [one.id for one in link.standing_lowerings] == ["lowering:1", "lowering:3"]


def test_a_standing_lowering_to_unknown_puts_a_link_at_unknown() -> None:
    """ADR-0417 §5:5: a link lowered to Unknown establishes no speaker, below every level."""
    link = _link("telegram", _lowering(Sureness.WEAK, number=1), _lowering(UNKNOWN, number=2))

    assert link_level(link) is UNKNOWN
    assert link.level(Sureness.STRONG) is UNKNOWN


def test_nothing_raises_a_link_above_its_kinds_most() -> None:
    assert link_level(_link("email", _lowering(Sureness.WEAK))) is Sureness.NONE
    assert _link("telegram").level(Sureness.STRONG) is Sureness.STRONG


# --- what a link is lowered to (ADR-0417 §5:5) ----------------------------------------


@pytest.mark.parametrize(
    "level", [Sureness.NONE, Sureness.NORMAL, Sureness.STRONG, Sureness.CONFIRMED, "none"]
)
def test_a_lowering_lowers_to_weak_or_unknown_and_never_to_none(level: object) -> None:
    with pytest.raises(ValidationError, match="weak or to Unknown"):
        _lowering(level)  # type: ignore[arg-type]  # the level under test
    with pytest.raises(ValidationError, match="weak or to Unknown"):
        StandingLowering(id="lowering:1", level=level, by=OWNER_PERSON_ID)  # type: ignore[arg-type]  # the level under test


def test_a_lowering_reads_unknown_and_weak_from_their_text() -> None:
    read = Lowering.model_validate_json(_lowering(UNKNOWN).model_dump_json())
    assert read.level is UNKNOWN
    assert _lowering(UNKNOWN).model_dump(mode="json")["level"] == "unknown"
    assert Lowering.model_validate_json(_lowering(Sureness.WEAK).model_dump_json()).level is (
        Sureness.WEAK
    )


@pytest.mark.parametrize(
    ("given", "taken"),
    [
        (Sureness.WEAK, Sureness.WEAK),
        ("weak", Sureness.WEAK),
        (UNKNOWN, UNKNOWN),
        ("unknown", UNKNOWN),
    ],
)
def test_lower_links_level_is_weak_or_unknown(given: object, taken: object) -> None:
    assert lowering_level(given) is taken


@pytest.mark.parametrize(
    "given", [Sureness.NONE, "none", Sureness.NORMAL, "strong", Sureness.CONFIRMED, None, 1, "Weak"]
)
def test_lower_links_level_refuses_every_other(given: object) -> None:
    with pytest.raises(ValueError, match="weak or unknown"):
        lowering_level(given)


def _entry(level: object) -> LinkedAccount:
    return LinkedAccount.model_validate(
        {
            "link_id": "link:1",
            "person_id": OWNER_PERSON_ID,
            "account": Account(kind="telegram", identifier="424242"),
            "most": Sureness.NORMAL,
            "level": level,
        }
    )


def test_a_listed_links_level_may_be_unknown_and_never_confirmed() -> None:
    assert _entry(UNKNOWN).level is UNKNOWN
    assert LinkedAccount.model_validate_json(_entry(UNKNOWN).model_dump_json()).level is UNKNOWN
    with pytest.raises(ValidationError, match="never confirmed"):
        _entry(Sureness.CONFIRMED)


# --- the shapes -----------------------------------------------------------------------


def test_an_identity_holds_only_the_links_tied_to_it() -> None:
    link = _link("telegram")
    person = IdentityKind.PERSON

    assert Identity(id=OWNER_PERSON_ID, kind=person, created_at=_AT, links=(link,)).links == (link,)
    with pytest.raises(ValidationError, match="only the links tied to it"):
        Identity(id="person:someone-else", kind=person, created_at=_AT, links=(link,))


@pytest.mark.parametrize(
    ("identifier", "kind"),
    [
        (OWNER_PERSON_ID, IdentityKind.ENTITY),
        (HUB_ENTITY_ID, IdentityKind.PERSON),
        (COMMON_PROVIDERS_GROUP_ID, IdentityKind.ENTITY),
    ],
)
def test_an_identitys_kind_is_the_one_its_identifier_names(
    identifier: str, kind: IdentityKind
) -> None:
    """ADR-0417 §3:1, §5:1."""
    with pytest.raises(ValidationError, match="kind"):
        Identity(id=identifier, kind=kind, created_at=_AT)
    with pytest.raises(ValidationError):
        Identity(id="owner", kind=IdentityKind.PERSON, created_at=_AT)


def test_an_entity_holds_its_links_and_a_group_none() -> None:
    """ADR-0417 §5:1, §3:2: an entity's accounts are linked to it; no group is a speaker."""
    tied = _link("telegram").model_copy(update={"person_id": HUB_ENTITY_ID})
    hub = Identity(id=HUB_ENTITY_ID, kind=IdentityKind.ENTITY, created_at=_AT, links=(tied,))
    assert hub.standing_links == (tied,)
    providers = _link("telegram").model_copy(update={"person_id": COMMON_PROVIDERS_GROUP_ID})
    with pytest.raises(ValidationError, match="no account is linked"):
        Identity(
            id=COMMON_PROVIDERS_GROUP_ID,
            kind=IdentityKind.GROUP,
            created_at=_AT,
            links=(providers,),
        )


def test_the_common_providers_are_a_group() -> None:
    """ADR-0417 §5:4, §3:1."""
    assert COMMON_PROVIDERS_GROUP_ID == "group:common-providers"
    Identity(id=COMMON_PROVIDERS_GROUP_ID, kind=IdentityKind.GROUP, created_at=_AT)


# --- groups, trust marks and the export (ADR-0417 §5) ---------------------------------


def test_a_groups_members_are_persons_and_entities_each_once_in_one_order() -> None:
    change = GroupChange(members=(OWNER_PERSON_ID, HUB_ENTITY_ID), by=OWNER_PERSON_ID, made_at=_AT)

    assert change.members == (HUB_ENTITY_ID, OWNER_PERSON_ID)
    with pytest.raises(ValidationError, match="never a group"):
        GroupChange(members=(COMMON_PROVIDERS_GROUP_ID,), by=OWNER_PERSON_ID, made_at=_AT)
    with pytest.raises(ValidationError, match="each member once"):
        GroupChange(members=(OWNER_PERSON_ID, OWNER_PERSON_ID), by=OWNER_PERSON_ID, made_at=_AT)


def test_a_groups_members_are_its_last_changes() -> None:
    first = GroupChange(members=(OWNER_PERSON_ID,), by=OWNER_PERSON_ID, made_at=_AT)
    second = GroupChange(members=(HUB_ENTITY_ID,), by=OWNER_PERSON_ID, made_at=_AT)

    assert Group(id=COMMON_PROVIDERS_GROUP_ID).members == ()
    assert Group(
        id=COMMON_PROVIDERS_GROUP_ID, members=(HUB_ENTITY_ID,), changes=(first, second)
    ).changes == (first, second)
    with pytest.raises(ValidationError, match="last change"):
        Group(id=COMMON_PROVIDERS_GROUP_ID, members=(OWNER_PERSON_ID,), changes=(first, second))
    with pytest.raises(ValidationError, match="last change"):
        Group(id=COMMON_PROVIDERS_GROUP_ID, members=(OWNER_PERSON_ID,))


@pytest.mark.parametrize("identifier", [ANYONE_GROUP_ID, OWNER_PERSON_ID, HUB_ENTITY_ID])
def test_a_stored_group_is_a_group_and_never_anyone(identifier: str) -> None:
    """ADR-0417 §5:8: anyone is a form of viewers, never a stored group."""
    with pytest.raises(ValidationError):
        Group(id=identifier)


def test_a_trust_mark_is_a_persons_on_an_entity_never_the_hub() -> None:
    """ADR-0417 §5:6, §5:7."""
    mark = TrustMark(person=OWNER_PERSON_ID, entity="entity:weather", made_at=_AT)

    assert mark.standing
    assert not mark.model_copy(update={"withdrawn_at": _AT}).standing
    with pytest.raises(ValidationError, match="no trust mark is stored for the hub"):
        TrustMark(person=OWNER_PERSON_ID, entity=HUB_ENTITY_ID, made_at=_AT)
    with pytest.raises(ValidationError, match="person"):
        TrustMark(person=HUB_ENTITY_ID, entity="entity:weather", made_at=_AT)
    with pytest.raises(ValidationError, match="entity"):
        TrustMark(person=OWNER_PERSON_ID, entity=OWNER_PERSON_ID, made_at=_AT)


def test_an_export_holds_one_group_record_for_each_groups_identity() -> None:
    owner = Identity(id=OWNER_PERSON_ID, kind=IdentityKind.PERSON, created_at=_AT)
    providers = Identity(id=COMMON_PROVIDERS_GROUP_ID, kind=IdentityKind.GROUP, created_at=_AT)

    IdentityExport(identities=(owner, providers), groups=(Group(id=COMMON_PROVIDERS_GROUP_ID),))
    with pytest.raises(ValidationError, match="one group record"):
        IdentityExport(identities=(owner, providers))
    with pytest.raises(ValidationError, match="one group record"):
        IdentityExport(identities=(owner,), groups=(Group(id=COMMON_PROVIDERS_GROUP_ID),))
    with pytest.raises(ValidationError, match="each identity once"):
        IdentityExport(identities=(owner, owner))


def test_an_account_is_held_verbatim_and_refuses_blank_parts() -> None:
    assert Account(kind="conversation", identifier=" phone ").identifier == " phone "
    with pytest.raises(ValidationError):
        Account(kind=" ", identifier="phone")
    with pytest.raises(ValidationError):
        Account(kind="conversation", identifier="")


def test_a_write_names_its_refusal_exactly_when_it_was_refused() -> None:
    LinkWrite(kind=LinkWriteKind.REFUSED, refusal=LinkRefusal.NOT_ALLOWED)
    LinkWrite(kind=LinkWriteKind.WRITTEN, record_id="link:1")
    with pytest.raises(ValidationError, match="exactly when"):
        LinkWrite(kind=LinkWriteKind.REFUSED)
    with pytest.raises(ValidationError, match="exactly when"):
        LinkWrite(kind=LinkWriteKind.UNCHANGED, refusal=LinkRefusal.UNKNOWN_RECORD)


def test_the_closed_enumerations_name_what_they_name() -> None:
    assert [one.value for one in LinkActHow] == ["configured", "device", "command"]
    assert [one.value for one in LinkWriteKind] == ["written", "unchanged", "refused"]
    assert [one.value for one in LinkRefusal] == [
        "unknown_person",
        "unknown_record",
        "already_linked",
        "not_allowed",
        "not_a_lowering",
    ]


def test_a_link_ties_an_account_to_a_person_or_an_entity_never_a_group() -> None:
    """ADR-0417 §3:2, §5:1."""
    held = _link("telegram").model_dump()
    assert Link.model_validate({**held, "person_id": HUB_ENTITY_ID}).person_id == HUB_ENTITY_ID
    with pytest.raises(ValidationError, match="never a group"):
        Link.model_validate({**held, "person_id": COMMON_PROVIDERS_GROUP_ID})


def test_every_maker_is_a_persons_identifier() -> None:
    """ADR-0417 §5's note: every writing member records who made the act, a person."""
    with pytest.raises(ValidationError, match="person"):
        GroupChange(members=(), by=HUB_ENTITY_ID, made_at=_AT)
    with pytest.raises(ValidationError, match="person"):
        Identity(
            id="entity:weather",
            kind=IdentityKind.ENTITY,
            created_at=_AT,
            created_by=ANYONE_GROUP_ID,
        )
    made = Identity(
        id="entity:weather", kind=IdentityKind.ENTITY, created_at=_AT, created_by=OWNER_PERSON_ID
    )
    assert made.created_by == OWNER_PERSON_ID
