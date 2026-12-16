"""ADR-0455 §3:1 and §3:2: the two constructors that make a ``covers`` bound.

``Sight.of_work`` takes two required inputs, the privacy ADR-0449 §4:1 names or none and
whether understanding's ask has answered, and ``Sight.of_unminted_work`` takes what
``Sight.of_producer`` takes, the sight the work had and the same two. Each makes one
``covers`` bound holding the privacy where one is given and the ask has not answered, and
meets the sight it had in its bounds by requester and by sender alone, so a ``covers``
bound the sight had is never kept (§4's note). ``Sight.of_producer`` is unchanged and
carries none (ADR-0442 §8:2, ADR-0449 §7:1). No caller in ``src`` hands either a privacy
until PI-b3b (§2:2); these cases hand one directly.
"""

from __future__ import annotations

import inspect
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
    Stamp,
    Sureness,
    Viewers,
)

_ENTITY: Final = "entity:a-provider"
_OWNER_SENDS: Final = InputSender(speaker=OWNER_PERSON_ID)
_NO_ONE_SENDS: Final = InputSender(speaker=UNKNOWN)

_THE_OWNER: Final = Viewers.named((OWNER_PERSON_ID,))
#: An owner's default chat with providers: the owner and the providers (ADR-0449 §4:1).
_THE_OWNER_AND_THE_ENTITY: Final = Viewers.named((OWNER_PERSON_ID, _ENTITY))


def _stamped(speaker: str, viewers: Viewers) -> Score:
    return Score.of(Stamp(speaker=speaker, viewers=viewers, sureness=Sureness.NORMAL))


_ANYONES: Final = _stamped(HUB_ENTITY_ID, Viewers.anyone())
_OWNERS_ALONE: Final = _stamped(OWNER_PERSON_ID, _THE_OWNER)
_OWNERS_DEFAULT: Final = _stamped(OWNER_PERSON_ID, _THE_OWNER_AND_THE_ENTITY)

#: The four combinations of §3:2's two inputs, and whether each makes the bound.
_INPUTS: Final = [
    pytest.param(None, False, False, id="no-privacy-ask-unanswered"),
    pytest.param(None, True, False, id="no-privacy-ask-answered"),
    pytest.param(_THE_OWNER_AND_THE_ENTITY, False, True, id="privacy-ask-unanswered"),
    pytest.param(_THE_OWNER_AND_THE_ENTITY, True, False, id="privacy-ask-answered"),
]


def _covers(sight: Sight) -> tuple[SightBound, ...]:
    return tuple(one for one in sight.bounds if one.kind is SightBoundKind.COVERS)


def _by_whom(sight: Sight) -> tuple[SightBound, ...]:
    return tuple(one for one in sight.bounds if one.kind is not SightBoundKind.COVERS)


# --- §3:2: ``Sight.of_work`` --------------------------------------------------------


@pytest.mark.parametrize(("privacy", "ask_answered", "made"), _INPUTS)
def test_a_works_sight_makes_the_bound_where_a_privacy_is_given_and_the_ask_has_not_answered(
    privacy: Viewers | None, *, ask_answered: bool, made: bool
) -> None:
    sight = Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER_SENDS,),
        activation="a",
        covers=privacy,
        ask_answered=ask_answered,
    )
    assert sight.reader is SightReader.WORK
    assert sight.activation == "a"
    assert _by_whom(sight) == (SightBound.person(OWNER_PERSON_ID),)
    expected = (SightBound.covers(_THE_OWNER_AND_THE_ENTITY),) if made else ()
    assert _covers(sight) == expected
    # The bound narrows what the sight sees, beside every other bound (ADR-0420 §6:7).
    assert sight.sees(_OWNERS_DEFAULT)
    assert sight.sees(_ANYONES)
    assert sight.sees(_OWNERS_ALONE) is not made
    # A record the work made is its own whatever the bound (ADR-0383 §7:4).
    assert sight.sees(_OWNERS_ALONE, made_by="a")


@pytest.mark.parametrize(("privacy", "ask_answered", "made"), _INPUTS)
def test_a_work_with_no_facts_takes_the_bound_beside_its_anyone_bound(
    privacy: Viewers | None, *, ask_answered: bool, made: bool
) -> None:
    sight = Sight.of_work(
        None, (_OWNER_SENDS,), activation="a", covers=privacy, ask_answered=ask_answered
    )
    assert _by_whom(sight) == (SightBound.anyone(),)
    assert bool(_covers(sight)) is made


def test_a_work_remade_never_keeps_the_covers_bound_it_had() -> None:
    """§3:2, §4's note: the bound is the one made then, never met with an earlier one."""
    had = Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER_SENDS, _NO_ONE_SENDS),
        activation="a",
        covers=_THE_OWNER_AND_THE_ENTITY,
        ask_answered=False,
    )
    narrower = Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER_SENDS,),
        activation="a",
        had=had,
        covers=_THE_OWNER,
        ask_answered=False,
    )
    assert _covers(narrower) == (SightBound.covers(_THE_OWNER),)
    # Its bounds by requester and by sender never widen: the anyone bound is kept.
    assert set(_by_whom(narrower)) == {SightBound.person(OWNER_PERSON_ID), SightBound.anyone()}
    answered = Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER_SENDS,),
        activation="a",
        had=narrower,
        covers=_THE_OWNER,
        ask_answered=True,
    )
    assert _covers(answered) == ()
    assert set(_by_whom(answered)) == set(_by_whom(narrower))
    none_handed = Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER_SENDS,),
        activation="a",
        had=had,
        covers=None,
        ask_answered=False,
    )
    assert _covers(none_handed) == ()


def test_a_narrower_privacy_remade_sees_what_the_earlier_bound_left_out() -> None:
    """§4's note: met, both bounds would be kept and a narrowing join would show nothing."""
    had = Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER_SENDS,),
        activation="a",
        covers=_THE_OWNER_AND_THE_ENTITY,
        ask_answered=False,
    )
    assert not had.sees(_OWNERS_ALONE)
    remade = Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER_SENDS,),
        activation="a",
        had=had,
        covers=_THE_OWNER,
        ask_answered=False,
    )
    assert remade.sees(_OWNERS_ALONE)


def test_the_meet_itself_keeps_both_covers_bounds() -> None:
    """``Sight.meet`` is unchanged: binding a bound store keeps every bound of both."""
    wider = Sight.of_work(
        (OWNER_PERSON_ID,), (), activation="a", covers=_THE_OWNER, ask_answered=False
    )
    narrower = Sight.of_work(
        (OWNER_PERSON_ID,),
        (),
        activation="a",
        covers=_THE_OWNER_AND_THE_ENTITY,
        ask_answered=False,
    )
    assert set(_covers(wider.meet(narrower))) == {
        SightBound.covers(_THE_OWNER),
        SightBound.covers(_THE_OWNER_AND_THE_ENTITY),
    }


def test_a_works_sight_is_refused_a_sight_it_did_not_have() -> None:
    """The validator's refusal: ``had`` is of this work's reader and activation."""
    other_work = Sight.of_work(
        (OWNER_PERSON_ID,), (), activation="b", covers=None, ask_answered=False
    )
    for had in (other_work, Sight.of_producer((OWNER_PERSON_ID,), ()), Sight.of_owners_act(None)):
        with pytest.raises(ValueError, match="meet"):
            Sight.of_work(
                (OWNER_PERSON_ID,), (), activation="a", had=had, covers=None, ask_answered=False
            )


@pytest.mark.parametrize("constructor", [Sight.of_work, Sight.of_unminted_work])
def test_the_two_inputs_are_required_with_no_default(constructor: object) -> None:
    """§3:2: every caller states both; neither has a default."""
    parameters = inspect.signature(constructor).parameters  # type: ignore[arg-type]
    for name in ("covers", "ask_answered"):
        assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
        assert parameters[name].default is inspect.Parameter.empty


# --- §3:1: ``Sight.of_unminted_work`` -----------------------------------------------


@pytest.mark.parametrize(("privacy", "ask_answered", "made"), _INPUTS)
def test_an_unminted_works_sight_is_the_producers_with_the_bound(
    privacy: Viewers | None, *, ask_answered: bool, made: bool
) -> None:
    sight = Sight.of_unminted_work(
        (OWNER_PERSON_ID,), (_OWNER_SENDS,), covers=privacy, ask_answered=ask_answered
    )
    assert sight.reader is SightReader.PRODUCER
    assert sight.activation is None
    producers = Sight.of_producer((OWNER_PERSON_ID,), (_OWNER_SENDS,))
    assert _by_whom(sight) == producers.bounds
    expected = (SightBound.covers(_THE_OWNER_AND_THE_ENTITY),) if made else ()
    assert _covers(sight) == expected
    # Nothing is its own: no activation, so no maker passes (ADR-0442 §8:2).
    assert sight.sees(_OWNERS_ALONE, made_by="a") is not made


@pytest.mark.parametrize(("privacy", "ask_answered", "made"), _INPUTS)
def test_an_unminted_work_with_no_facts_is_an_anyone_bound_and_the_bound(
    privacy: Viewers | None, *, ask_answered: bool, made: bool
) -> None:
    sight = Sight.of_unminted_work(None, (_OWNER_SENDS,), covers=privacy, ask_answered=ask_answered)
    assert _by_whom(sight) == (SightBound.anyone(),)
    assert bool(_covers(sight)) is made


def test_handed_no_privacy_an_unminted_works_sight_equals_the_producers() -> None:
    """§3:1: ``of_producer`` is unchanged, and PI-b3a's caller hands no privacy.

    The pair differs in one value alone, by ADR-0458 §8:2: the unminted work's sight holds
    the persons among its requesters, and a producer's holds none. Each pair is compared
    with that value cleared on both sides, so every other field is still compared.
    """
    for requesters, senders, persons in (
        ((OWNER_PERSON_ID,), (_OWNER_SENDS, _NO_ONE_SENDS), (OWNER_PERSON_ID,)),
        ((UNKNOWN,), (), ()),
        (None, (_OWNER_SENDS,), ()),
    ):
        made = Sight.of_unminted_work(requesters, senders, covers=None, ask_answered=False)
        producers = Sight.of_producer(requesters, senders)
        assert _without_persons(made) == _without_persons(producers)
        assert (made.person_requesters, producers.person_requesters) == (persons, ())
        had = Sight.of_producer((OWNER_PERSON_ID,), (_NO_ONE_SENDS,))
        remade = Sight.of_unminted_work(
            requesters, senders, had=had, covers=None, ask_answered=False
        )
        met = had.meet(Sight.of_producer(requesters, senders))
        assert _without_persons(remade) == _without_persons(met)
        assert (remade.person_requesters, met.person_requesters) == (persons, ())


def _without_persons(sight: Sight) -> Sight:
    """``sight`` with its person requesters cleared (ADR-0458 §8:2)."""
    return sight.model_copy(update={"person_requesters": ()})


def test_a_producers_own_sight_carries_no_covers_bound() -> None:
    """ADR-0442 §8:2, ADR-0449 §7:1: ``of_producer`` takes no privacy at all."""
    assert "covers" not in inspect.signature(Sight.of_producer).parameters
    assert _covers(Sight.of_producer((OWNER_PERSON_ID,), (_OWNER_SENDS,))) == ()


def test_an_unminted_work_remade_never_keeps_the_covers_bound_it_had() -> None:
    had = Sight.of_unminted_work(
        (OWNER_PERSON_ID,),
        (_OWNER_SENDS, _NO_ONE_SENDS),
        covers=_THE_OWNER_AND_THE_ENTITY,
        ask_answered=False,
    )
    remade = Sight.of_unminted_work(
        (OWNER_PERSON_ID,), (_OWNER_SENDS,), had=had, covers=_THE_OWNER, ask_answered=False
    )
    assert _covers(remade) == (SightBound.covers(_THE_OWNER),)
    assert set(_by_whom(remade)) == {SightBound.person(OWNER_PERSON_ID), SightBound.anyone()}
    answered = Sight.of_unminted_work(
        (OWNER_PERSON_ID,), (_OWNER_SENDS,), had=remade, covers=_THE_OWNER, ask_answered=True
    )
    assert _covers(answered) == ()


def test_an_unminted_works_sight_is_refused_a_sight_of_another_reader() -> None:
    """The validator's refusal: ``had`` is a producer's reader's, naming no activation."""
    for had in (
        Sight.of_work((OWNER_PERSON_ID,), (), activation="a", covers=None, ask_answered=False),
        Sight.of_run(RecordHome.owners()),
        Sight.of_owners_act(None),
    ):
        with pytest.raises(ValueError, match="meet"):
            Sight.of_unminted_work((OWNER_PERSON_ID,), (), had=had, covers=None, ask_answered=False)


# --- the bound's own refusals and holdings (ADR-0420 §6:7, ADR-0442 §9:1) -----------


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": SightBoundKind.COVERS},
        {"kind": SightBoundKind.PERSON, "id": OWNER_PERSON_ID, "viewers": _THE_OWNER},
        {"kind": SightBoundKind.ANYONE, "viewers": _THE_OWNER},
        {"kind": SightBoundKind.COVERS, "viewers": _THE_OWNER, "id": OWNER_PERSON_ID},
    ],
    ids=["covers-without-viewers", "person-with-viewers", "anyone-with-viewers", "covers-with-id"],
)
def test_a_covers_bound_holds_its_viewers_and_no_other_kind_holds_any(
    fields: dict[str, object],
) -> None:
    with pytest.raises(ValidationError, match="covers bound its viewers"):
        SightBound.model_validate(fields)


def test_a_record_with_no_stamp_is_held_by_the_bounds_by_whom_alone() -> None:
    """ADR-0442 §9:1: the bound either constructor makes is never read for one."""
    work = Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER_SENDS,),
        activation="a",
        covers=_THE_OWNER_AND_THE_ENTITY,
        ask_answered=False,
    )
    assert work.holds_conversation(RecordHome.owners())
    assert work.holds_person(OWNER_PERSON_ID)
    unminted = Sight.of_unminted_work(
        (OWNER_PERSON_ID,), (_OWNER_SENDS,), covers=_THE_OWNER_AND_THE_ENTITY, ask_answered=False
    )
    assert unminted.holds_person(OWNER_PERSON_ID)
