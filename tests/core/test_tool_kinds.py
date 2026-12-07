"""Every tool the system declares names its kinds, and none carries a default grant.

ADR-0418 §4:1, §4:2 as ADR-0423 §3 amends them: every declaration the running hub makes
names the kinds its calls are sorted into, and no other, no catch-all among them, a
one-kind tool's one kind being ``any``; none carries a default grant, which is decoded only
(§4:4); and ``request_approval``'s alone names none, its nested call being checked as its
own kind (§4:2, §4:3). Each kind's starting rows are ``permissions``' (§3:14).

Two ways of finding the declarations, so that neither passes vacuously:

- **The sweep** imports every module under ``ai_assistant`` and collects each declaration
  held at module level, alone or in a tuple, which is how every tool is declared: the
  registry's integrations, the assistant's own records' calls, ``send_text``, and the
  canonical fakes' search and forecast. ``remember``'s declaration is swept though not
  offered (ADR-0416 §6:1).
- **The composed hub** is built over an empty data directory and asked for every tool its
  phases offer, so a declaration made other than at module level is still found.

The table pins each declaration's kinds, so a change to one is a visible diff here, and a
declaration the table does not name fails the sweep.
"""

from __future__ import annotations

import importlib
import pkgutil
from typing import TYPE_CHECKING, Final

import pytest

import ai_assistant
from ai_assistant.app import build_engine
from ai_assistant.core.config import EmbedderKind, Settings
from ai_assistant.core.types import SOLE_KIND, ToolDefinition
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.permissions.starting_tables import STARTING_ROWS

if TYPE_CHECKING:
    from pathlib import Path

_ANY: Final = (SOLE_KIND,)

#: Each declaration by its id, with its capability and its kinds.
KINDS: Final[dict[str, tuple[str, tuple[str, ...] | None]]] = {
    "email": ("send_email", _ANY),
    "simulated_booking_availability": ("booking_availability", _ANY),
    "simulated_booking": ("book_stay", _ANY),
    "web_search": ("search_web", _ANY),
    "fake_web_search": ("search_web", _ANY),
    "forecast_read": ("read_forecast", _ANY),
    "fake_forecast_read": ("read_forecast", _ANY),
    "text": ("send_text", ("reply", "to_self", "to_household", "to_contact")),
    "current_time": ("report_current_time", _ANY),
    "read_episode": ("read_episode", _ANY),
    "read_story": ("read_matter", _ANY),
    "read_older_history": ("read_origin_history", _ANY),
    "follow_up": ("reread_result", _ANY),
    "search_connections": ("search_connections", _ANY),
    "search_episodes": ("search_episodes", _ANY),
    "search_memory": ("search_memories", _ANY),
    "spawn": ("spawn_task", ("one_off", "with_rule")),
    "list_tasks": ("list_tasks", _ANY),
    "cancel_task": ("cancel_task", _ANY),
    "remember": ("remember_fact", ("without_confirm", "with_confirm")),
    "pin": ("pin_memory", _ANY),
    "unpin": ("unpin_memory", _ANY),
    "set_profile": ("set_profile_field", _ANY),
    "start_story": ("start_matter", _ANY),
    "note_story": ("note_matter", _ANY),
    "link_story": ("add_to_matter", _ANY),
    "unlink_story": ("remove_from_matter", _ANY),
    "move_story": ("move_to_matter", _ANY),
    "merge_stories": ("merge_matters", _ANY),
    "split_story": ("split_matter", _ANY),
    "group_stories": ("group_matters", _ANY),
    "tidy_story": ("tidy_matter", _ANY),
    "stop_activation": ("stop_work", _ANY),
    "answer_offer": ("answer_offer", _ANY),
    # §4:2: the one declaration naming no kind.
    "request_approval": ("request_approval", None),
}


def _declared_in(value: object) -> list[ToolDefinition]:
    if isinstance(value, ToolDefinition):
        return [value]
    if isinstance(value, tuple | list) and value:
        held = list(value)
        if all(isinstance(one, ToolDefinition) for one in held):
            return held
    return []


def _swept() -> dict[str, list[tuple[str, ToolDefinition]]]:
    """Every module-level declaration under ``ai_assistant``, by id, with where it is held."""
    found: dict[str, list[tuple[str, ToolDefinition]]] = {}
    for module_info in pkgutil.walk_packages(ai_assistant.__path__, "ai_assistant."):
        module = importlib.import_module(module_info.name)
        for name, value in vars(module).items():
            for tool in _declared_in(value):
                found.setdefault(str(tool.id), []).append((f"{module_info.name}.{name}", tool))
    return found


@pytest.fixture(scope="module")
def swept() -> dict[str, list[tuple[str, ToolDefinition]]]:
    return _swept()


def test_the_sweep_finds_the_declarations_it_must(
    swept: dict[str, list[tuple[str, ToolDefinition]]],
) -> None:
    """Not vacuous: ``send_text`` and the registry's email are among what it found."""
    assert "text" in swept
    assert "email" in swept
    assert len(swept) >= len(KINDS)


def test_no_declaration_carries_a_default_grant(
    swept: dict[str, list[tuple[str, ToolDefinition]]],
) -> None:
    """ADR-0418 §4:2, §4:4: decoded only, set by no declaration."""
    carrying = sorted(
        where for held in swept.values() for where, tool in held if tool.default_grant is not None
    )
    assert not carrying, f"declared with a default grant (ADR-0418 §4:4): {carrying}"


def test_each_declarations_kinds_are_the_ones_the_table_pins(
    swept: dict[str, list[tuple[str, ToolDefinition]]],
) -> None:
    """§4:1, ADR-0423 §3:1: a declaration the table does not name fails here."""
    read = {
        tool_id: {(str(tool.capability), tool.kinds) for _, tool in held}
        for tool_id, held in swept.items()
    }
    assert read == {tool_id: {pinned} for tool_id, pinned in KINDS.items()}


def test_a_declaration_names_kinds_exactly_where_it_is_no_request_approval(
    swept: dict[str, list[tuple[str, ToolDefinition]]],
) -> None:
    """§4:2: every declaration names its kinds, save ``request_approval``'s, which names none."""
    for tool_id, held in swept.items():
        for where, tool in held:
            assert (tool.kinds is None) == (tool_id == "request_approval"), where


def test_every_kind_a_declaration_names_has_its_starting_rows(
    swept: dict[str, list[tuple[str, ToolDefinition]]],
) -> None:
    """§3:14: every declared kind has a value in the one table of starting values, so none
    is written with no rows by omission (§3:16)."""
    missing = sorted(
        (str(tool.capability), name)
        for held in swept.values()
        for _, tool in held
        for name in tool.kinds or ()
        if (str(tool.capability), name) not in STARTING_ROWS
    )
    assert not missing


@pytest.mark.integration
async def test_every_tool_the_composed_hub_offers_names_its_kinds(tmp_path: Path) -> None:
    """§4:2 on the running hub: its registry's tools and its own records' calls."""
    engine = build_engine(Settings(embedder=EmbedderKind.HASHING), data_dir=tmp_path)
    try:
        phases = engine._phases
        assert phases is not None
        offered = await phases._tools.all_tools()
    finally:
        await engine.aclose()

    ids = {str(tool.id) for tool in offered}
    assert {"current_time", "spawn", "stop_activation", "request_approval"} <= ids
    # ADR-0416 §6:1-§6:2: neither is offered while the observer is out.
    assert ids.isdisjoint({"remember", "note_reliance"})
    unnamed = sorted(
        str(tool.id)
        for tool in offered
        if tool.kinds is None and str(tool.id) != "request_approval"
    )
    assert not unnamed, f"offered naming no kind (ADR-0418 §4:2): {unnamed}"
    assert all(tool.default_grant is None for tool in offered)
    assert ids <= set(KINDS), "the table pins every tool the hub offers"
    assert TEXT_CALL.default_grant is None
