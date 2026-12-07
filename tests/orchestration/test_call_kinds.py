"""Every call falls into one of its tool's kinds, or is a broken call (ADR-0418 §4, ADR-0423 §3).

:func:`~ai_assistant.orchestration.call_kinds.sorted_kind` sorts a call by the code beside
its declaration: ``remember_fact`` by its ``confirm`` argument (§4:6), ``spawn_task`` by
whether it states a ``rule`` (§4:7), ``send_text`` by its target place (§4:8), and a
one-kind tool into ``any`` (ADR-0423 §3:4). A call the sorting cannot read, or that it
sorts into a kind the declaration does not name, is :data:`BROKEN` (§3:2, §3:3); a
declaration that names no kind sorts into none (ADR-0418 §4:3).

``send_text``'s sorting takes whether the place is a requester's own as a fact handed it,
read by the tree's one reader of a person's own place
(:func:`~ai_assistant.orchestration.place_acts.whose_own`), so these tests make that fact
yes or no rather than pinning how a place comes to be someone's own.
"""

from __future__ import annotations

from typing import Final

import pytest

from ai_assistant.core.types import SOLE_KIND, CallKind, PeopleSet
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL
from ai_assistant.orchestration.call_kinds import BROKEN, TextTarget, sorted_kind
from ai_assistant.orchestration.message_tools import TEXT_CALL, TEXT_KINDS
from ai_assistant.orchestration.remembering import (
    CONFIRM_ARGUMENT,
    REMEMBER_CANDIDATE,
)
from ai_assistant.orchestration.task_scheduler import (
    LIST_TASKS,
    RULE_ARGUMENT,
    SPAWN,
    SPAWN_KINDS,
)

_OWNER: Final = PeopleSet.owner()
_GUEST_TOO: Final = PeopleSet.named(people=("person:owner", "person:guest"))


def _text(*, reply: bool = False, own: bool = False, audience: PeopleSet | None = _OWNER) -> object:
    return sorted_kind(
        TEXT_CALL, {}, text=TextTarget(reply=reply, own_requester=own, audience=audience)
    )


def _send(name: str) -> CallKind:
    return CallKind(capability="send_text", name=name)


def test_a_one_kind_tools_call_is_sorted_into_any() -> None:
    assert sorted_kind(LIST_TASKS, {}) == CallKind(capability="list_tasks", name=SOLE_KIND)


@pytest.mark.parametrize(
    ("arguments", "name"),
    [({CONFIRM_ARGUMENT: True}, "with_confirm"), ({CONFIRM_ARGUMENT: False}, "without_confirm")],
)
def test_a_remember_is_sorted_by_its_confirm(arguments: dict[str, object], name: str) -> None:
    """§4:6."""
    assert sorted_kind(REMEMBER_CANDIDATE, arguments) == CallKind(  # type: ignore[arg-type]
        capability="remember_fact", name=name
    )


def test_a_remember_whose_confirm_is_no_flag_is_broken() -> None:
    """ADR-0423 §3:2: a call its sorting cannot read."""
    assert sorted_kind(REMEMBER_CANDIDATE, {CONFIRM_ARGUMENT: "yes"}) is BROKEN


def test_a_spawn_is_sorted_by_whether_it_states_a_rule() -> None:
    """§4:7."""
    assert SPAWN.kinds == SPAWN_KINDS
    assert sorted_kind(SPAWN, {RULE_ARGUMENT: {"repeats": "daily"}}) == CallKind(
        capability="spawn_task", name="with_rule"
    )
    assert sorted_kind(SPAWN, {}) == CallKind(capability="spawn_task", name="one_off")
    assert sorted_kind(SPAWN, {RULE_ARGUMENT: None}) == CallKind(
        capability="spawn_task", name="one_off"
    )


def test_a_text_is_sorted_by_its_target_the_first_that_holds_deciding() -> None:
    """§4:8: reply, then a requester's own place, then the household, then a contact."""
    assert TEXT_CALL.kinds == TEXT_KINDS
    assert _text(reply=True, own=True, audience=None) == _send("reply")
    assert _text(own=True, audience=PeopleSet.anyone()) == _send("to_self")
    assert _text(audience=_OWNER) == _send("to_household")
    assert _text(audience=PeopleSet.anyone()) == _send("to_contact")
    assert _text(audience=_GUEST_TOO) == _send("to_contact")


def test_a_text_whose_audience_could_not_be_looked_up_is_broken() -> None:
    """ADR-0423 §3:2: an audience it cannot look up, neither a reply nor one's own."""
    assert _text(audience=None) is BROKEN


def test_a_text_whose_target_could_not_be_read_is_broken() -> None:
    assert sorted_kind(TEXT_CALL, {}) is BROKEN


def test_a_sorting_into_a_kind_the_declaration_does_not_name_is_broken() -> None:
    """ADR-0423 §3:3: no table is read for a kind the declaration does not name."""
    narrowed = REMEMBER_CANDIDATE.model_copy(update={"kinds": ("without_confirm",)})

    assert sorted_kind(narrowed, {CONFIRM_ARGUMENT: True}) is BROKEN


def test_a_tool_of_several_kinds_with_no_sorting_beside_it_is_broken() -> None:
    """ADR-0418 §4's note: a tool someone adds with several kinds needs a seam."""
    several = LIST_TASKS.model_copy(update={"kinds": ("one", "two")})

    assert sorted_kind(several, {}) is BROKEN


def test_a_declaration_naming_no_kind_sorts_into_none() -> None:
    """§4:3: no table, so nobody may make it; ``request_approval`` names none (§4:2)."""
    assert REQUEST_APPROVAL.kinds is None
    assert sorted_kind(REQUEST_APPROVAL, {}) is None
