"""Every tool the system declares carries its default grant (ADR-0367 §4:3, ADR-0380 §4).

Two ways of finding the declarations, so that neither passes vacuously:

- **The sweep** imports every module under ``ai_assistant`` and collects each declaration
  held at module level, alone or in a tuple, which is how every tool is declared: the
  registry's integrations, the assistant's own records' calls, ``send_text``,
  ``note_reliance``, and the canonical fakes' search and forecast.
- **The composed hub** is built over an empty data directory and asked for every tool its
  phases offer, the registry's and the own records' alike, so a declaration made other
  than at module level is still found.

The table pins each declaration's how and bar, as the owner chose them on 2026-11-24
(#3678, "The default grants"): normal for what leaves the hub, weak for the rest; how
``allowed`` on every one. A change to one is a visible diff here, and a declaration the
table does not name fails the sweep. One is declared since at a bar of none: the model's
narrowing of a score, which is free (ADR-0393 §4:7, ADR-0390 §4:2). Two look-ups that leave
the hub were lowered to weak at the owner's word of 2026-12-01 ("yes lower those bars"): the
web search and the forecast read, each with its canonical fake. They and the clock are at none
since, as anyone's voice may use them with no card (ADR-0407 §8:2), and so are the look-ups of
the hub's own records and ``request_approval``, which stay in the hub (§8:1, §8:2).
"""

from __future__ import annotations

import importlib
import pkgutil
from typing import TYPE_CHECKING, Final

import pytest

import ai_assistant
from ai_assistant.app import build_engine
from ai_assistant.core.config import EmbedderKind, Settings
from ai_assistant.core.types import CapabilityEffect, GrantHow, Sureness, ToolDefinition
from ai_assistant.orchestration.message_tools import TEXT_CALL

if TYPE_CHECKING:
    from pathlib import Path

_WEAK: Final = (GrantHow.ALLOWED, Sureness.WEAK)
_NORMAL: Final = (GrantHow.ALLOWED, Sureness.NORMAL)
_NONE: Final = (GrantHow.ALLOWED, Sureness.NONE)

#: The declarations at a bar of none that leave nothing, apart from the owner's rule: the
#: narrowing (ADR-0393 §4:7) and the clock (ADR-0407 §8:2).
_FREE: Final = frozenset({"keep_private", "current_time"})

#: The look-ups that leave the hub at a bar of none (ADR-0407 §8:2), apart from the owner's rule
#: of 2026-11-24.
_LOWERED: Final = frozenset(
    {"web_search", "fake_web_search", "forecast_read", "fake_forecast_read"}
)

#: What stays in the hub at a bar of none, as anyone's voice may do it with no card (ADR-0407
#: §8:1, §8:2): the look-ups of the hub's own records, and asking the work's person for a yes.
_ANYONES_IN_THE_HUB: Final = frozenset(
    {
        "read_episode",
        "read_story",
        "read_older_history",
        "follow_up",
        "search_connections",
        "search_episodes",
        "search_memory",
        "list_tasks",
        "request_approval",
        # ADR-0410 §4: joins ADR-0407 §8:2's list.
        "note_reliance",
    }
)

#: Each declaration by its id, with its capability, its how and its bar.
DEFAULT_GRANTS: Final[dict[str, tuple[str, tuple[GrantHow, Sureness]]]] = {
    # Anything that leaves the system: normal.
    "email": ("send_email", _NORMAL),
    "simulated_booking_availability": ("booking_availability", _NORMAL),
    "simulated_booking": ("book_stay", _NORMAL),
    # Look-ups that leave the system and change nothing: none, as anyone may (ADR-0407 §8:2).
    "web_search": ("search_web", _NONE),
    "fake_web_search": ("search_web", _NONE),
    "forecast_read": ("read_forecast", _NONE),
    "fake_forecast_read": ("read_forecast", _NONE),
    # Answering: weak, so a reminder set at weak can speak when it comes due.
    "text": ("send_text", _WEAK),
    # The clock: none, as anyone may (ADR-0407 §8:2).
    "current_time": ("report_current_time", _NONE),
    # Look-ups of the hub's own records: none, as anyone may (ADR-0407 §8:2).
    "read_episode": ("read_episode", _NONE),
    "read_story": ("read_matter", _NONE),
    "read_older_history": ("read_origin_history", _NONE),
    "follow_up": ("reread_result", _NONE),
    "search_connections": ("search_connections", _NONE),
    "search_episodes": ("search_episodes", _NONE),
    "search_memory": ("search_memories", _NONE),
    # The person's own reminders: weak, the list pull none, as anyone may (ADR-0407 §8:2).
    "spawn": ("spawn_task", _WEAK),
    "list_tasks": ("list_tasks", _NONE),
    "cancel_task": ("cancel_task", _WEAK),
    # The person's own memory and profile: weak.
    "remember": ("remember_fact", _WEAK),
    "pin": ("pin_memory", _WEAK),
    "unpin": ("unpin_memory", _WEAK),
    "set_profile": ("set_profile_field", _WEAK),
    # ADR-0410 §4: anyone's voice may note what planning relied on, with no card.
    "note_reliance": ("note_reliance", _NONE),
    # The person's own matters: weak.
    "start_story": ("start_matter", _WEAK),
    "note_story": ("note_matter", _WEAK),
    "link_story": ("add_to_matter", _WEAK),
    "unlink_story": ("remove_from_matter", _WEAK),
    "move_story": ("move_to_matter", _WEAK),
    "merge_stories": ("merge_matters", _WEAK),
    "split_story": ("split_matter", _WEAK),
    "group_stories": ("group_matters", _WEAK),
    "tidy_story": ("tidy_matter", _WEAK),
    # The work's own running: weak.
    "stop_activation": ("stop_work", _WEAK),
    "answer_offer": ("answer_offer", _WEAK),
    # Asking the work's person for a yes: none, as anyone may (ADR-0407 §8:2).
    "request_approval": ("request_approval", _NONE),
    # Narrowing a score: none, as narrowing is free (ADR-0393 §4:7).
    "keep_private": ("keep_private", _NONE),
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
    assert len(swept) >= len(DEFAULT_GRANTS)


def test_every_declaration_carries_a_default_grant(
    swept: dict[str, list[tuple[str, ToolDefinition]]],
) -> None:
    """ADR-0380 §4:1, §4:2: none without one, wherever it is held."""
    missing = sorted(
        where for held in swept.values() for where, tool in held if tool.default_grant is None
    )
    assert not missing, f"declared with no default grant (ADR-0380 §4:1): {missing}"


def test_each_declarations_default_grant_is_the_one_the_table_pins(
    swept: dict[str, list[tuple[str, ToolDefinition]]],
) -> None:
    """The owner's choice, per tool; a declaration the table does not name fails here."""
    read = {
        tool_id: {
            (
                str(tool.capability),
                (tool.default_grant.how, tool.default_grant.bar),
            )
            for _, tool in held
            if tool.default_grant is not None
        }
        for tool_id, held in swept.items()
    }
    assert read == {tool_id: {pinned} for tool_id, pinned in DEFAULT_GRANTS.items()}


def test_normal_is_what_leaves_the_hub_less_the_lowered_look_ups(
    swept: dict[str, list[tuple[str, ToolDefinition]]],
) -> None:
    """The owner's rule as declared: a bar of normal where a call leaves the hub; none for
    a narrowing, which leaves nothing (ADR-0393 §4:7), and for the clock; none for the
    search and the forecast, which leave the hub and change nothing, and for the look-ups
    of the hub's own records and ``request_approval``, which stay in it (ADR-0407 §8:2)."""
    for tool_id, held in swept.items():
        for where, tool in held:
            assert tool.default_grant is not None, where
            if tool_id in _FREE | _ANYONES_IN_THE_HUB:
                assert not tool.leaves_hub, where
                assert tool.default_grant.bar is Sureness.NONE, where
                continue
            if tool_id in _LOWERED:
                assert tool.leaves_hub, where
                assert tool.effect is CapabilityEffect.NONE, where
                assert tool.default_grant.bar is Sureness.NONE, where
                continue
            expected = Sureness.NORMAL if tool.leaves_hub else Sureness.WEAK
            assert tool.default_grant.bar is expected, where


def test_no_default_grant_says_with_approval(
    swept: dict[str, list[tuple[str, ToolDefinition]]],
) -> None:
    """What needs a yes today stays the approval rules' and the policy's (ADR-0367 §4:5)."""
    hows = {
        tool.default_grant.how
        for held in swept.values()
        for _, tool in held
        if tool.default_grant is not None
    }
    assert hows == {GrantHow.ALLOWED}


@pytest.mark.integration
async def test_every_tool_the_composed_hub_offers_carries_a_default_grant(
    tmp_path: Path,
) -> None:
    """ADR-0380 §4:1 on the running hub: its registry's tools and its own records' calls.

    ``send_text`` is offered beside them by the phases rather than held by the tools, so it
    is checked by itself.
    """
    engine = build_engine(Settings(embedder=EmbedderKind.HASHING), data_dir=tmp_path)
    try:
        phases = engine._phases
        assert phases is not None
        offered = await phases._tools.all_tools()
    finally:
        await engine.aclose()

    ids = {str(tool.id) for tool in offered}
    assert {"current_time", "remember", "spawn", "stop_activation", "request_approval"} <= ids
    missing = sorted(str(tool.id) for tool in offered if tool.default_grant is None)
    assert not missing, f"offered with no default grant (ADR-0380 §4:1): {missing}"
    assert ids <= set(DEFAULT_GRANTS), "the table pins every tool the hub offers"
    assert TEXT_CALL.default_grant is not None
