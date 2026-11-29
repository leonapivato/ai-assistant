"""The send rule, a send's audience and its outcome, and the count (ADR-0396 §2 to §5, §9).

Pure functions over the people set (ADR-0393 §2), and the one log event a send writes while
the check only counts, which carries codes alone (§9:3).
"""

from __future__ import annotations

from typing import Any, Final

import pytest
from structlog.testing import capture_logs

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    CapabilityEffect,
    PeopleSet,
    ToolDefinition,
)
from ai_assistant.orchestration import place_acts
from ai_assistant.orchestration.send_check import (
    SEND_CHECK_COUNTED,
    SendCheckMode,
    SendCheckOutcome,
    SendKind,
    card_outcome,
    counted,
    email_audience,
    inside_the_mark,
    reaches_named_addresses,
    send_outcome,
)
from ai_assistant.tools.send_email import EMAIL

_OWNER: Final = PeopleSet.owner()
_ANYONE: Final = PeopleSet.anyone()
_NO_ONE: Final = PeopleSet.no_one()
_SOMEONE: Final = "person:someone"


def _world(capability: str = "book") -> ToolDefinition:
    """A call in the world under another name, declared as ``send_email`` is."""
    return EMAIL.model_copy(update={"id": capability, "capability": capability})


def test_the_mode_has_two_values_and_counting_is_the_first() -> None:
    """§9:1: one value, counting or deciding."""
    assert [one.value for one in SendCheckMode] == ["count", "decide"]


# --- §2: which calls are sends -------------------------------------------------------------


def test_an_email_through_an_account_that_reaches_named_addresses_is_a_send() -> None:
    """§2:1: in the world, through a connection whose kind reaches named addresses."""
    assert EMAIL.effect is CapabilityEffect.WORLD
    assert reaches_named_addresses(
        EMAIL, thing="account:conn-a", reaching_named=frozenset({"account:conn-a"})
    )


def test_a_call_through_a_connection_that_reaches_no_named_address_is_no_send() -> None:
    """§2:1, §2:3: the connection's kind decides, not the tool's name."""
    assert not reaches_named_addresses(
        EMAIL, thing="account:conn-b", reaching_named=frozenset({"account:conn-a"})
    )


def test_a_call_in_the_world_through_no_connection_is_no_send() -> None:
    """§2:3: ``book_stay`` names no thing, so it is no send."""
    assert not reaches_named_addresses(_world(), thing=None, reaching_named=None)
    assert not reaches_named_addresses(_world(), thing=None, reaching_named=frozenset())


def test_a_call_that_changes_nothing_is_no_send_whatever_it_names() -> None:
    """§2:3: one that changes nothing, wherever its values travel."""
    looking = _world().model_copy(update={"effect": CapabilityEffect.NONE})
    assert not reaches_named_addresses(
        looking, thing="account:conn-a", reaching_named=frozenset({"account:conn-a"})
    )


def test_an_account_whose_kind_the_round_does_not_know_is_read_as_reaching_named() -> None:
    """Failing closed: where no connection's kind is known, an account is read as one that
    reaches named addresses, never as one that does not."""
    assert reaches_named_addresses(EMAIL, thing="account:conn-a", reaching_named=None)
    assert not reaches_named_addresses(EMAIL, thing="conversation:c1", reaching_named=None)


# --- §3: a send's audience -----------------------------------------------------------------


@pytest.mark.parametrize(
    "values",
    [
        pytest.param({"to": ["anna@example.invalid"]}, id="to"),
        pytest.param({"to": "anna@example.invalid"}, id="to-one"),
        pytest.param({"cc": ["anna@example.invalid"]}, id="cc"),
        pytest.param({"bcc": ["me@example.invalid"]}, id="the-owners-own"),
    ],
)
def test_an_emails_audience_is_anyone(values: dict[str, Any]) -> None:
    """§3:2: each address counts as a member of anyone, the owner's own included."""
    assert email_audience(values) == _ANYONE


def test_an_email_naming_no_recipient_reaches_no_one() -> None:
    """§3:2: its audience is read from ``to``, ``cc`` and ``bcc``, and none names one."""
    assert email_audience({"subject": "Lunch", "to": []}) == _NO_ONE


@pytest.mark.parametrize(
    ("place", "audience"),
    [
        pytest.param("conversation:c1", _OWNER, id="the-hub-chat"),
        pytest.param("telegram:line", _OWNER, id="the-line"),
        pytest.param("account:conn-a", _OWNER, id="an-account"),
        pytest.param("event:doorbell", _ANYONE, id="a-kind-none-declares"),
    ],
)
def test_a_messages_audience_is_its_places_as_its_kind_declares(
    place: str, audience: PeopleSet
) -> None:
    """§3:1: the place's audience (ADR-0393 §3:2), never its start level; the line's
    chat's, which a card is posted into, is the line's kind's (§3:3)."""
    assert place_acts.audience_of(place) == audience
    assert place_acts.kind_audience(place_acts.kind_of(place)) == audience


# --- §4, §5:3: the outcome -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("audience", "mark", "inside"),
    [
        pytest.param(_OWNER, _OWNER, True, id="the-owner-in-the-owners"),
        pytest.param(_OWNER, _ANYONE, True, id="the-owner-in-anyone"),
        pytest.param(_ANYONE, _ANYONE, True, id="anyone-in-anyone"),
        pytest.param(_NO_ONE, _NO_ONE, True, id="no-one-in-no-one"),
        pytest.param(_ANYONE, _OWNER, False, id="anyone-beyond-the-owners"),
        pytest.param(_OWNER, _NO_ONE, False, id="the-owner-beyond-no-one"),
        pytest.param(
            PeopleSet.named(people=(_SOMEONE,)), _OWNER, False, id="someone-beyond-the-owners"
        ),
    ],
)
def test_inside_the_mark_is_read_through_the_meet(
    audience: PeopleSet, mark: PeopleSet, inside: bool
) -> None:
    """§4:3, ADR-0370 §5:2: inside where every member of the audience is in the mark."""
    assert inside_the_mark(audience, mark) is inside


def test_a_send_inside_the_mark_passes() -> None:
    """§4:3."""
    assert send_outcome(_OWNER, _OWNER, person=OWNER_PERSON_ID) is SendCheckOutcome.PASSES
    assert send_outcome(_ANYONE, _ANYONE, person=None) is SendCheckOutcome.PASSES


def test_a_send_beyond_the_mark_whose_person_is_in_it_needs_their_yes() -> None:
    """§4:4: every email is beyond a mark that is not anyone (§4's note)."""
    assert send_outcome(_ANYONE, _OWNER, person=OWNER_PERSON_ID) is SendCheckOutcome.BEYOND_THE_MARK


def test_a_send_beyond_the_mark_whose_person_is_outside_it_is_not_done() -> None:
    """§4:5: whom the work is for is not in its mark."""
    assert (
        send_outcome(_ANYONE, _NO_ONE, person=OWNER_PERSON_ID)
        is SendCheckOutcome.FOR_OUTSIDE_THE_MARK
    )
    assert (
        send_outcome(_ANYONE, PeopleSet.named(people=(_SOMEONE,)), person=OWNER_PERSON_ID)
        is SendCheckOutcome.FOR_OUTSIDE_THE_MARK
    )


def test_a_send_beyond_the_mark_in_a_work_that_is_no_persons_is_not_done() -> None:
    """§4:5, ADR-0368 §9:5."""
    assert send_outcome(_ANYONE, _OWNER, person=None) is SendCheckOutcome.NO_PERSONS_WORK


def test_a_card_asking_for_the_marks_yes_passes_wherever_it_goes() -> None:
    """§5:3."""
    assert (
        card_outcome(line=_ANYONE, panel=_OWNER, mark=_OWNER, asks_the_marks_yes=True)
        is SendCheckOutcome.PASSES
    )


def test_any_other_card_goes_onto_the_line_only_inside_the_mark() -> None:
    """§5:3: one the line's chat would show beyond the mark is held off the line."""
    assert (
        card_outcome(line=_OWNER, panel=_OWNER, mark=_OWNER, asks_the_marks_yes=False)
        is SendCheckOutcome.PASSES
    )
    assert (
        card_outcome(line=_ANYONE, panel=_OWNER, mark=_OWNER, asks_the_marks_yes=False)
        is SendCheckOutcome.OFF_THE_LINE
    )


def test_a_card_the_panel_would_show_beyond_the_mark_goes_nowhere() -> None:
    """§3:3, §5:3: each surface is checked, the panel's, the request's person's, among them;
    one the panel would show beyond the mark is shown on no surface, so it is not asked."""
    for line in (_OWNER, _ANYONE):
        assert (
            card_outcome(line=line, panel=_OWNER, mark=_NO_ONE, asks_the_marks_yes=False)
            is SendCheckOutcome.FOR_OUTSIDE_THE_MARK
        )
    assert (
        card_outcome(line=_OWNER, panel=None, mark=_OWNER, asks_the_marks_yes=False)
        is SendCheckOutcome.PASSES
    )


# --- §9: the count -------------------------------------------------------------------------


def test_the_count_is_one_event_of_codes_alone() -> None:
    """§9:2, §9:3: its kind, its tool, its outcome and whether another check already
    needs a yes of it; no text, no words, no address and no identifier."""
    with capture_logs() as logs:
        counted(
            SendKind.EMAIL,
            tool="send_email",
            outcome=SendCheckOutcome.BEYOND_THE_MARK,
            another_needs_yes=True,
        )

    assert logs == [
        {
            "event": SEND_CHECK_COUNTED,
            "log_level": "info",
            "stage": "authorizing",
            "send": "email",
            "tool": "send_email",
            "outcome": "beyond_the_mark",
            "another_needs_yes": True,
        }
    ]
