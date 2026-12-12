"""The sight a read is bounded by: its bounds, its predicate and its constructors.

ADR-0420 §6:7 (``SightBound`` sees by stamps, the ``entity`` kind and the ``covers`` kind
holding a ``Viewers``), §6:8 (``Sight.of_work``'s bounds by requester and by sender), §6:9
(``Sight.of_owners_act``) and §6:10, as ADR-0442 §3:2, §8 and §9 cut and read them for
PI-a: no sight in this lane makes a ``covers`` bound (§3:2), the tidy-up reads by its work's
sight (§8:1), a producer by its episode's requesters and senders (§8:2), a run by its person
bound alone (§8:3), and a record with no stamp is held as §9 places it. ADR-0383 §6 (the
value, made from recorded facts alone), §6:6 (the meet never widens) and §7:3, §7:4 (the
one predicate, and a work's own records).
"""

from __future__ import annotations

from typing import Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    InputSender,
    RecordHome,
    Score,
    Sight,
    SightBound,
    SightBoundKind,
    SightReader,
    Speaker,
    Stamp,
    Sureness,
    Viewers,
    viewers_cover,
)

_OTHER: Final = "person:other"
_ENTITY: Final = "entity:a-provider"

_OWNER_SENDS: Final = InputSender(speaker=OWNER_PERSON_ID)
_NO_ONE_SENDS: Final = InputSender(speaker=UNKNOWN)
_ENTITY_SENDS: Final = InputSender(speaker=_ENTITY)

#: A person the hub could name, not the owner (``create_person``).
_ANOTHER_PERSON: Final = "person:another"
_ANYONE: Final = Viewers.anyone()
_NO_ONE: Final = Viewers.no_one()
_THE_OWNER: Final = Viewers.named((OWNER_PERSON_ID,))
_THE_OWNER_AND_THE_ENTITY: Final = Viewers.named((OWNER_PERSON_ID, _ENTITY))
_THE_ENTITY: Final = Viewers.named((_ENTITY,))
_THE_OTHER: Final = Viewers.named((_OTHER,))

#: Every privacy a case reads a bound against.
_PRIVACIES: Final = (
    _ANYONE,
    _NO_ONE,
    _THE_OWNER,
    _THE_OWNER_AND_THE_ENTITY,
    _THE_ENTITY,
    _THE_OTHER,
)


def _stamped(speaker: str, viewers: Viewers) -> Score:
    """A score of one stamp, ``speaker``'s, at ``viewers``."""
    return Score.of(Stamp(speaker=speaker, viewers=viewers, sureness=Sureness.NORMAL))


#: A record whose privacy is anyone: the hub's stamp alone.
_ANYONES: Final = _stamped(HUB_ENTITY_ID, _ANYONE)
#: A record whose privacy is the owner alone.
_OWNERS_ALONE: Final = _stamped(OWNER_PERSON_ID, _THE_OWNER)
#: A record whose privacy is the owner and the entity: an owner's default chat's.
_OWNERS_DEFAULT: Final = _stamped(OWNER_PERSON_ID, _THE_OWNER_AND_THE_ENTITY)
#: A record whose privacy names the entity alone.
_ENTITYS: Final = _stamped(_ENTITY, _THE_ENTITY)
#: A record whose privacy names neither the owner nor anyone (ADR-0442 §14's row A4).
_NEITHERS: Final = _stamped(_OTHER, _THE_OTHER)


# --- the bounds (ADR-0420 §6:7) --------------------------------------------------


@pytest.mark.parametrize("privacy", _PRIVACIES)
def test_a_person_bound_sees_a_privacy_of_anyone_or_naming_that_person(privacy: Viewers) -> None:
    """§6:7: a ``person`` bound sees a record whose privacy is anyone or names it."""
    bound = SightBound.person(OWNER_PERSON_ID)
    assert bound.sees_privacy(privacy) is (privacy.is_anyone or OWNER_PERSON_ID in privacy.names)


@pytest.mark.parametrize("privacy", _PRIVACIES)
def test_an_entity_bound_sees_a_privacy_of_anyone_or_naming_that_entity(privacy: Viewers) -> None:
    """§6:7: an ``entity`` bound, the new kind, reads as a ``person`` bound does."""
    bound = SightBound.entity(_ENTITY)
    assert bound.kind is SightBoundKind.ENTITY
    assert bound.sees_privacy(privacy) is (privacy.is_anyone or _ENTITY in privacy.names)


@pytest.mark.parametrize("privacy", _PRIVACIES)
def test_an_anyone_bound_sees_a_privacy_of_anyone_alone(privacy: Viewers) -> None:
    """§6:7: an ``anyone`` bound sees a record whose privacy is anyone, and no other."""
    assert SightBound.anyone().sees_privacy(privacy) is privacy.is_anyone


@pytest.mark.parametrize("held", _PRIVACIES)
@pytest.mark.parametrize("privacy", _PRIVACIES)
def test_a_covers_bound_sees_a_privacy_that_covers_the_viewers_it_holds(
    held: Viewers, privacy: Viewers
) -> None:
    """§6:7: a ``covers`` bound, holding a ``Viewers``, sees a privacy that covers it."""
    bound = SightBound.covers(held)
    assert bound.kind is SightBoundKind.COVERS
    assert bound.viewers == held
    assert bound.sees_privacy(privacy) is viewers_cover(privacy, held)


def test_a_covers_bound_sees_more_as_the_viewers_it_holds_narrow() -> None:
    """§6:7 with ADR-0442 §5's note: a narrower privacy is covered more often.

    A ``covers`` bound of anyone sees a record of anyone alone; one of the owner every
    record anyone or the owner may see; one of no one every record. So its laws are a
    monotone family, never seeing less as what it holds narrows.
    """
    widest = SightBound.covers(_ANYONE)
    owners = SightBound.covers(_THE_OWNER)
    narrowest = SightBound.covers(_NO_ONE)
    assert {one for one in _PRIVACIES if widest.sees_privacy(one)} == {_ANYONE}
    assert {one for one in _PRIVACIES if owners.sees_privacy(one)} == {
        _ANYONE,
        _THE_OWNER,
        _THE_OWNER_AND_THE_ENTITY,
    }
    assert {one for one in _PRIVACIES if narrowest.sees_privacy(one)} == set(_PRIVACIES)


@pytest.mark.parametrize("privacy", _PRIVACIES)
def test_the_kinds_no_sight_makes_see_no_more_than_anyone_may(privacy: Viewers) -> None:
    """§6:10: ``no_one`` and ``group`` are made by no sight, and read as ``anyone`` is.

    A privacy names no group (ADR-0417 §3:7), so neither ever sees more than anyone may.
    """
    assert SightBound.no_one().sees_privacy(privacy) is privacy.is_anyone
    assert SightBound.group("group:house").sees_privacy(privacy) is privacy.is_anyone


def test_a_domain_bound_sees_by_the_home_a_score_derives_and_never_by_a_privacy() -> None:
    """ADR-0442 §8:4: ``export_domain``'s one-domain bound reads a record's derived home."""
    owners = SightBound.one_domain(RecordHome.owners())
    shared = SightBound.one_domain(RecordHome.shared())
    assert not owners.sees_privacy(_ANYONE)
    assert owners.sees_record(_OWNERS_ALONE)
    assert not owners.sees_record(_ANYONES)
    assert shared.sees_record(_ANYONES)
    assert not shared.sees_record(_OWNERS_ALONE)


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "person"},
        {"kind": "entity"},
        {"kind": "covers"},
        {"kind": "anyone", "id": OWNER_PERSON_ID},
        {"kind": "anyone", "viewers": {"kind": "anyone"}},
        {"kind": "person", "id": OWNER_PERSON_ID, "viewers": {"kind": "anyone"}},
        {"kind": "covers", "viewers": {"kind": "anyone"}, "id": OWNER_PERSON_ID},
        {"kind": "domain"},
        {"kind": "entity", "id": OWNER_PERSON_ID},
    ],
)
def test_a_bound_holds_what_its_kind_holds_and_nothing_else(fields: dict[str, object]) -> None:
    """Each kind holds its own field alone; an entity bound an entity's identifier.

    A person, entity or group bound its id, a domain bound its domain, a covers bound its
    viewers.
    """
    with pytest.raises(ValidationError):
        SightBound.model_validate(fields)


def test_a_bound_codes_its_kind_and_whether_a_person_is_the_owner() -> None:
    """ADR-0383 §11:2's codes, carrying no identifier; the new kinds by their kind."""
    assert SightBound.person(OWNER_PERSON_ID).code == "person_owner"
    assert SightBound.person(_OTHER).code == "person_other"
    assert SightBound.entity(_ENTITY).code == "entity"
    assert SightBound.covers(_THE_OWNER).code == "covers"
    assert SightBound.anyone().code == "anyone"


def test_the_bound_kinds_are_added_to_and_none_renamed() -> None:
    """``SightBoundKind`` is added to, never renamed: ``entity`` and ``covers`` join."""
    assert {kind.value for kind in SightBoundKind} == {
        "person",
        "no_one",
        "anyone",
        "group",
        "domain",
        "entity",
        "covers",
    }


# --- the sight and its predicate (ADR-0383 §6:1, §7:3, §7:4) ------------------------


def test_a_sight_with_no_bound_is_refused_where_it_is_made() -> None:
    """§6:1: a sight is a non-empty set of bounds."""
    with pytest.raises(ValidationError):
        Sight(reader=SightReader.PRODUCER, bounds=())


def test_a_works_sight_names_its_activation_and_no_other_sight_does() -> None:
    """§7:4: a work's sight carries its activation; no other sight carries one."""
    with pytest.raises(ValidationError, match="activation"):
        Sight(reader=SightReader.WORK, bounds=(SightBound.anyone(),))
    with pytest.raises(ValidationError, match="activation"):
        Sight(reader=SightReader.RUN, bounds=(SightBound.anyone(),), activation="a")


def test_a_sight_holds_each_bound_once_in_one_order() -> None:
    """Two sights of the same bounds are one value, however they were listed."""
    one = Sight(
        reader=SightReader.PRODUCER,
        bounds=(SightBound.anyone(), SightBound.entity(_ENTITY), SightBound.anyone()),
    )
    other = Sight(
        reader=SightReader.PRODUCER, bounds=(SightBound.entity(_ENTITY), SightBound.anyone())
    )
    assert one == other
    assert len(one.bounds) == 2


@pytest.mark.parametrize("score", [_ANYONES, _OWNERS_ALONE, _OWNERS_DEFAULT, _ENTITYS, _NEITHERS])
def test_a_sight_sees_a_record_exactly_where_every_bound_does(score: Score) -> None:
    """§6:1 by stamps: seen where every bound sees the record's privacy."""
    bounds = (SightBound.person(OWNER_PERSON_ID), SightBound.entity(_ENTITY))
    sight = Sight(reader=SightReader.PRODUCER, bounds=bounds)
    assert sight.sees(score) is all(bound.sees_record(score) for bound in bounds)


def test_a_record_whose_score_does_not_read_is_seen_by_no_sight() -> None:
    """§5:3: a score the store cannot read is withheld, its own activation's included."""
    sight = Sight.of_work(
        (OWNER_PERSON_ID,), (_OWNER_SENDS,), activation="a", privacy=None, ask_answered=False
    )
    assert not sight.sees(None)
    assert not sight.sees(None, made_by="a")


def test_a_works_own_records_are_seen_whatever_their_stamps() -> None:
    """§7:4: a record the store records as made by the work's activation is its own."""
    sight = Sight.of_work(
        (UNKNOWN,), (_NO_ONE_SENDS,), activation="a", privacy=None, ask_answered=False
    )
    assert not sight.sees(_OWNERS_ALONE)
    assert sight.sees(_OWNERS_ALONE, made_by="a")
    assert not sight.sees(_OWNERS_ALONE, made_by="b")


# --- a record with no stamp (ADR-0442 §9) --------------------------------------------


@pytest.mark.parametrize(
    "sight",
    [
        Sight.of_owners_act(None),
        Sight.of_work(
            (OWNER_PERSON_ID,), (_OWNER_SENDS,), activation="a", privacy=None, ask_answered=False
        ),
        Sight.of_run(RecordHome.shared()),
    ],
    ids=["owners-act", "owners-work", "run"],
)
def test_the_owners_sights_hold_every_conversation_an_empty_one_among_them(sight: Sight) -> None:
    """§9:2: where every bound by requester and by sender is the owner's ``person`` bound."""
    assert sight.holds_conversation(RecordHome.owners())
    assert sight.holds_conversation(RecordHome.shared())
    assert sight.holds_by_its_messages


@pytest.mark.parametrize(
    "sight",
    [
        Sight.of_work(
            (UNKNOWN,), (_NO_ONE_SENDS,), activation="a", privacy=None, ask_answered=False
        ),
        Sight.of_work((UNKNOWN,), (), activation="a", privacy=None, ask_answered=False),
        Sight.of_work(
            (_ENTITY,), (_ENTITY_SENDS,), activation="a", privacy=None, ask_answered=False
        ),
        Sight.of_work(
            (OWNER_PERSON_ID,),
            (_OWNER_SENDS, _NO_ONE_SENDS),
            activation="a",
            privacy=None,
            ask_answered=False,
        ),
        Sight.of_producer(None, ()),
        # A person bound for anyone but the owner: §9:2's limb is the owner's alone.
        Sight.of_work(
            (_ANOTHER_PERSON,),
            (InputSender(speaker=_ANOTHER_PERSON),),
            activation="a",
            privacy=None,
            ask_answered=False,
        ),
    ],
    ids=[
        "unidentified",
        "unknowns-event",
        "entitys",
        "owner-and-unidentified",
        "producer",
        "another-persons",
    ],
)
def test_any_other_sight_holds_a_conversation_through_a_message_alone(sight: Sight) -> None:
    """§9:2: a work whose bounds are not all the owner's holds one only through a message."""
    assert not sight.holds_conversation(RecordHome.owners())
    assert sight.holds_by_its_messages


def test_a_conversation_whose_home_does_not_read_is_held_by_no_sight() -> None:
    """ADR-0383 §5:3, as built."""
    assert not Sight.of_owners_act(None).holds_conversation(None)


def test_export_domain_holds_a_conversation_by_its_stored_home_alone() -> None:
    """§9:1's last limb, §8:4: the one-domain bound by the conversation's stored home."""
    shared = Sight.of_owners_act(RecordHome.shared())
    assert shared.holds_conversation(RecordHome.shared())
    assert not shared.holds_conversation(RecordHome.owners())
    assert not shared.holds_by_its_messages


def test_a_person_is_held_where_every_bound_is_that_persons_own() -> None:
    """§9:3: a ``Person`` where every bound by requester and by sender is its person's."""
    owners_work = Sight.of_work(
        (OWNER_PERSON_ID,), (_OWNER_SENDS,), activation="a", privacy=None, ask_answered=False
    )
    assert owners_work.holds_person(OWNER_PERSON_ID)
    assert not owners_work.holds_person(_OTHER)
    assert Sight.of_owners_act(None).holds_person(OWNER_PERSON_ID)
    for other in (
        Sight.of_work(
            (UNKNOWN,), (_NO_ONE_SENDS,), activation="a", privacy=None, ask_answered=False
        ),
        Sight.of_work(
            (_ENTITY,), (_ENTITY_SENDS,), activation="a", privacy=None, ask_answered=False
        ),
        Sight.of_work(
            (OWNER_PERSON_ID,),
            (_OWNER_SENDS, _NO_ONE_SENDS),
            activation="a",
            privacy=None,
            ask_answered=False,
        ),
    ):
        assert not other.holds_person(OWNER_PERSON_ID)


def test_export_domain_holds_a_person_by_that_persons_domain() -> None:
    """§9:1's last limb: the owner's ``Person`` in the owner's domain's export alone."""
    assert Sight.of_owners_act(RecordHome.owners()).holds_person(OWNER_PERSON_ID)
    assert not Sight.of_owners_act(RecordHome.shared()).holds_person(OWNER_PERSON_ID)


def test_a_record_with_no_stamp_is_never_tested_against_a_covers_bound() -> None:
    """§9:1: a ``covers`` bound has no privacy of an unstamped record to read.

    Covering still bounds every stamped record held within it.
    """
    sight = Sight(
        reader=SightReader.WORK,
        bounds=(SightBound.person(OWNER_PERSON_ID), SightBound.covers(_THE_OWNER_AND_THE_ENTITY)),
        activation="a",
    )
    assert sight.holds_person(OWNER_PERSON_ID)
    assert sight.holds_conversation(RecordHome.owners())
    assert not sight.sees(_OWNERS_ALONE)
    assert sight.sees(_OWNERS_DEFAULT)


def test_a_sight_with_no_bound_by_whom_holds_no_record_without_a_stamp() -> None:
    """§9:2, §9:3 fail closed where no bound is by requester or by sender.

    No constructor makes such a sight; one built by hand of a ``covers`` bound alone holds
    no conversation and no person, though it still sees a stamped record it covers.
    """
    sight = Sight(
        reader=SightReader.PRODUCER, bounds=(SightBound.covers(_THE_OWNER_AND_THE_ENTITY),)
    )
    assert not sight.holds_conversation(RecordHome.owners())
    assert not sight.holds_conversation(RecordHome.shared())
    assert not sight.holds_person(OWNER_PERSON_ID)
    assert sight.holds_by_its_messages
    assert sight.sees(_OWNERS_DEFAULT)


# --- a work's sight (ADR-0420 §6:8; ADR-0442 §3:2, §3:5) ----------------------------


def test_the_owners_message_reads_what_the_owner_may_see() -> None:
    """§6:8: the owner's ``person`` bound, by requester and by sender."""
    sight = Sight.of_work(
        (OWNER_PERSON_ID,), (_OWNER_SENDS,), activation="a", privacy=None, ask_answered=False
    )
    assert sight.reader is SightReader.WORK
    assert sight.bounds == (SightBound.person(OWNER_PERSON_ID),)
    assert sight.sees(_ANYONES)
    assert sight.sees(_OWNERS_ALONE)
    assert sight.sees(_OWNERS_DEFAULT)
    assert not sight.sees(_NEITHERS)


@pytest.mark.parametrize("requester", [UNKNOWN, HUB_ENTITY_ID], ids=["unknown", "the-hub"])
def test_unknown_or_the_hub_as_requester_is_an_anyone_bound(requester: Speaker) -> None:
    """§6:8: "one bound per requester, ``anyone`` for Unknown or the hub" (§14's row A2)."""
    sight = Sight.of_work((requester,), (), activation="a", privacy=None, ask_answered=False)
    assert sight.bounds == (SightBound.anyone(),)
    assert sight.sees(_ANYONES)
    assert not sight.sees(_OWNERS_ALONE)


def test_an_unidentified_sender_is_an_anyone_bound() -> None:
    """§6:8: an ``anyone`` bound for a sender not identified (§14's row A1)."""
    sight = Sight.of_work(
        (UNKNOWN,), (_NO_ONE_SENDS,), activation="a", privacy=None, ask_answered=False
    )
    assert sight.bounds == (SightBound.anyone(),)
    assert sight.sees(_ANYONES)
    assert not sight.sees(_OWNERS_DEFAULT)


def test_a_sender_or_requester_identified_as_an_entity_is_an_entity_bound() -> None:
    """§6:8: an ``entity`` bound for a sender or a requester identified as one (row A3)."""
    sight = Sight.of_work(
        (_ENTITY,), (_ENTITY_SENDS,), activation="a", privacy=None, ask_answered=False
    )
    assert sight.bounds == (SightBound.entity(_ENTITY),)
    assert sight.sees(_ANYONES)
    assert sight.sees(_ENTITYS)
    assert sight.sees(_OWNERS_DEFAULT)
    assert not sight.sees(_OWNERS_ALONE)


def test_every_sender_bounds_the_work_a_joined_ones_among_them() -> None:
    """§6:8: one bound per sender of every input it holds, met with the requesters'."""
    sight = Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER_SENDS, _ENTITY_SENDS, _NO_ONE_SENDS),
        activation="a",
        privacy=None,
        ask_answered=False,
    )
    assert set(sight.bounds) == {
        SightBound.person(OWNER_PERSON_ID),
        SightBound.entity(_ENTITY),
        SightBound.anyone(),
    }
    assert sight.sees(_ANYONES)
    assert not sight.sees(_OWNERS_DEFAULT)


def test_a_work_with_no_requester_recorded_is_unknowns() -> None:
    """A state built without requesters is read as Unknown's, as the episode stores it."""
    assert Sight.of_work((), (), activation="a", privacy=None, ask_answered=False).bounds == (
        SightBound.anyone(),
    )


def test_a_works_sight_takes_no_covers_bound_in_pi_a() -> None:
    """ADR-0442 §3:2, §3:5: ``of_work`` makes no ``covers`` bound in this lane."""
    for sight in (
        Sight.of_work(
            (OWNER_PERSON_ID,), (_OWNER_SENDS,), activation="a", privacy=None, ask_answered=False
        ),
        Sight.of_work(
            (UNKNOWN,), (_NO_ONE_SENDS,), activation="a", privacy=None, ask_answered=False
        ),
        Sight.of_producer((OWNER_PERSON_ID,), (_OWNER_SENDS,)),
    ):
        assert all(bound.kind is not SightBoundKind.COVERS for bound in sight.bounds)


def test_a_work_remade_meets_the_sight_it_had_so_it_never_widens() -> None:
    """ADR-0383 §6:6: the bounds by requester and by sender are met, never dropped."""
    had = Sight.of_work(
        (OWNER_PERSON_ID,), (_OWNER_SENDS,), activation="a", privacy=None, ask_answered=False
    )
    joined = Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER_SENDS, _NO_ONE_SENDS),
        activation="a",
        had=had,
        privacy=None,
        ask_answered=False,
    )
    assert SightBound.anyone() in joined.bounds
    again = Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER_SENDS,),
        activation="a",
        had=joined,
        privacy=None,
        ask_answered=False,
    )
    assert again == joined


def test_a_work_with_no_facts_is_an_anyone_bound_alone_and_its_activation() -> None:
    """ADR-0388 §5:1: given none, an ``anyone`` bound and its activation, no sender read."""
    sight = Sight.of_work(None, (_OWNER_SENDS,), activation="a", privacy=None, ask_answered=False)
    assert sight.bounds == (SightBound.anyone(),)
    assert sight.activation == "a"
    assert sight.sees(_ANYONES)
    assert not sight.sees(_OWNERS_ALONE)
    assert sight.sees(_OWNERS_ALONE, made_by="a")
    later = Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER_SENDS,),
        activation="a",
        had=sight,
        privacy=None,
        ask_answered=False,
    )
    assert SightBound.anyone() in later.bounds


def test_two_sights_of_other_readers_or_activations_do_not_meet() -> None:
    """ADR-0383 §6:6: a meet is of one reader and one activation."""
    one = Sight.of_work(
        (OWNER_PERSON_ID,), (_OWNER_SENDS,), activation="a", privacy=None, ask_answered=False
    )
    with pytest.raises(ValueError, match="meet"):
        one.meet(
            Sight.of_work(
                (OWNER_PERSON_ID,),
                (_OWNER_SENDS,),
                activation="b",
                privacy=None,
                ask_answered=False,
            )
        )
    with pytest.raises(ValueError, match="meet"):
        one.meet(Sight.of_run(RecordHome.owners()))


# --- the sights ADR-0420 does not name (ADR-0442 §8) --------------------------------


def test_a_producer_reads_by_its_episodes_requesters_and_senders_with_nothing_its_own() -> None:
    """§8:2: the bounds by requester and by sender, no activation, no ``covers`` bound."""
    sight = Sight.of_producer((OWNER_PERSON_ID,), (_OWNER_SENDS, _ENTITY_SENDS))
    assert sight.reader is SightReader.PRODUCER
    assert sight.activation is None
    assert set(sight.bounds) == {SightBound.person(OWNER_PERSON_ID), SightBound.entity(_ENTITY)}


def test_a_producer_whose_episode_records_no_requesters_is_an_anyone_bound_alone() -> None:
    """§8:2: "where it records no requesters, an ``anyone`` bound alone"."""
    sight = Sight.of_producer(None, (_OWNER_SENDS,))
    assert sight.bounds == (SightBound.anyone(),)
    assert sight.sees(_ANYONES)
    assert not sight.sees(_OWNERS_ALONE)


@pytest.mark.parametrize(
    "domain", [RecordHome.shared(), RecordHome.owners()], ids=["shared", "owners"]
)
def test_a_run_reads_by_the_person_of_the_domain_it_tends_alone(domain: RecordHome) -> None:
    """§8:3: its ``person`` bound alone, the owner for the shared things (§14's row A6)."""
    sight = Sight.of_run(domain)
    assert sight.reader is SightReader.RUN
    assert sight.bounds == (SightBound.person(OWNER_PERSON_ID),)


def test_a_run_tends_no_groups_domain() -> None:
    """A group's domain has no person whose sight bounds it."""
    with pytest.raises(ValueError, match="run"):
        Sight.of_run(RecordHome.group("group:house"))


def test_a_tidy_up_reads_by_its_works_sight_whole() -> None:
    """§8:1 (ADR-0416 §4:5): no one-domain bound for its story's home (§14's row A5)."""
    work = Sight.of_work(
        (OWNER_PERSON_ID,), (_OWNER_SENDS,), activation="a", privacy=None, ask_answered=False
    )
    assert Sight.of_tidy_up(work) == work
    with pytest.raises(ValueError, match="tidy-up"):
        Sight.of_tidy_up(Sight.of_run(RecordHome.owners()))


def test_the_owners_act_reads_by_one_person_bound_for_the_owner() -> None:
    """ADR-0420 §6:9: an owner's own act sees what the owner may see."""
    sight = Sight.of_owners_act(None)
    assert sight.bounds == (SightBound.person(OWNER_PERSON_ID),)
    assert sight.sees(_OWNERS_ALONE)
    assert sight.sees(_ANYONES)
    assert not sight.sees(_NEITHERS)  # §14's row A4


def test_export_domain_reads_by_the_owner_and_the_domain_it_names() -> None:
    """ADR-0442 §8:4: the owner's ``person`` bound and the one-domain bound.

    Until the last lane, a record is seen where the owner may see it and its score derives
    that domain.
    """
    owners = Sight.of_owners_act(RecordHome.owners())
    shared = Sight.of_owners_act(RecordHome.shared())
    assert owners.sees(_OWNERS_ALONE)
    assert not owners.sees(_ANYONES)
    assert shared.sees(_ANYONES)
    assert not shared.sees(_OWNERS_ALONE)
    assert not shared.sees(_NEITHERS)


def test_a_carried_record_is_seen_by_its_containers_home_under_the_domain_bound() -> None:
    """ADR-0456 §1:3, §2:1: ``sees_carried`` reads a ``domain`` bound by the container's home
    and every other bound by the record's own stamps; with no ``domain`` bound it answers as
    ``sees``."""
    other_home = Score.of(
        Stamp(speaker=UNKNOWN, viewers=_ANYONE),
        Stamp(speaker=UNKNOWN, viewers=_THE_OWNER),
    )
    owners_export = Sight.of_owners_act(RecordHome.owners())
    shared_export = Sight.of_owners_act(RecordHome.shared())
    assert not owners_export.sees(other_home)
    assert owners_export.sees_carried(other_home, RecordHome.owners())
    assert not shared_export.sees_carried(other_home, RecordHome.owners())
    assert not owners_export.sees_carried(other_home, None)
    assert not owners_export.sees_carried(None, RecordHome.owners())
    # The person bound still reads the record's own stamps.
    assert not owners_export.sees_carried(
        Score.of(Stamp(speaker=UNKNOWN, viewers=_THE_ENTITY)), RecordHome.owners()
    )
    for sight in (
        Sight.of_owners_act(None),
        Sight.of_work((UNKNOWN,), (), activation="a", privacy=None, ask_answered=False),
    ):
        for home in (RecordHome.owners(), RecordHome.shared(), None):
            assert sight.sees_carried(other_home, home) == sight.sees(other_home)
