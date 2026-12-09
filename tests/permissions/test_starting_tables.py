"""The starting rows of every kind (ADR-0418 §3:14 to §3:16, as ADR-0423 §3:5 amends §3).

One table of values in ``permissions/`` gives each kind's starting rows as §3's table
gives them; :func:`starting_tables` gives the starting table of every kind the
declarations name and no other; a kind of a tool whose cost basis is ``unknown`` starts
at ``confirmed`` with Unknown may not (§3:15); a kind no value covers is written with no
rows (§3:16); no catch-all is written (ADR-0423 §3:5); and every kind's starting stated
audience is no one (ADR-0420 §3:2, ADR-0444 §12:1).
"""

from __future__ import annotations

from typing import Final

from ai_assistant.core.types import (
    SOLE_KIND,
    CallKind,
    CostBasis,
    StartingTable,
    Sureness,
    ToolCost,
    Viewers,
)
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.task_scheduler import LIST_TASKS, SPAWN
from ai_assistant.permissions.starting_tables import STARTING_ROWS, starting_tables
from ai_assistant.testing.searching import FAKE_WEB_SEARCH
from ai_assistant.tools.send_email import EMAIL

_ANYONE: Final = (Sureness.WEAK, True)


def _table(capability: str, name: str, default: Sureness | None, may: bool) -> StartingTable:
    return StartingTable(
        kind=CallKind(capability=capability, name=name),
        default_threshold=default,
        unknown_may=may,
        audience=Viewers.no_one(),
    )


def test_the_values_are_section_3s_table() -> None:
    """ADR-0418 §3's table, as ADR-0423 §3:5 leaves it: each row's value, no catch-all."""
    assert STARTING_ROWS[("send_text", "reply")] == _ANYONE
    assert STARTING_ROWS[("send_text", "to_self")] == _ANYONE
    assert STARTING_ROWS[("send_text", "to_household")] == _ANYONE
    assert STARTING_ROWS[("send_text", "to_contact")] == (Sureness.NORMAL, False)
    assert STARTING_ROWS[("send_email", SOLE_KIND)] == (Sureness.CONFIRMED, False)
    assert STARTING_ROWS[("search_web", SOLE_KIND)] == _ANYONE
    assert STARTING_ROWS[("read_forecast", SOLE_KIND)] == _ANYONE
    assert STARTING_ROWS[("booking_availability", SOLE_KIND)] == (Sureness.NORMAL, False)
    assert STARTING_ROWS[("book_stay", SOLE_KIND)] == (Sureness.CONFIRMED, False)
    assert STARTING_ROWS[("remember_fact", "without_confirm")] == (Sureness.WEAK, False)
    assert STARTING_ROWS[("remember_fact", "with_confirm")] == (Sureness.CONFIRMED, False)
    for capability in ("set_profile_field", "pin_memory", "unpin_memory"):
        assert STARTING_ROWS[(capability, SOLE_KIND)] == (Sureness.CONFIRMED, False)
    for capability in (
        "start_matter",
        "note_matter",
        "add_to_matter",
        "remove_from_matter",
        "tidy_matter",
        "move_to_matter",
        "merge_matters",
        "split_matter",
        "group_matters",
        "stop_work",
        "answer_offer",
        "cancel_task",
    ):
        assert STARTING_ROWS[(capability, SOLE_KIND)] == (Sureness.WEAK, False)
    assert STARTING_ROWS[("spawn_task", "one_off")] == (Sureness.WEAK, False)
    assert STARTING_ROWS[("spawn_task", "with_rule")] == (Sureness.WEAK, False)
    for capability in (
        "read_episode",
        "read_matter",
        "read_origin_history",
        "reread_result",
        "search_connections",
        "search_episodes",
        "search_memories",
        "list_tasks",
        "note_reliance",
        "report_current_time",
    ):
        assert STARTING_ROWS[(capability, SOLE_KIND)] == _ANYONE
    assert ("send_text", SOLE_KIND) not in STARTING_ROWS
    assert ("remember_fact", SOLE_KIND) not in STARTING_ROWS
    assert ("spawn_task", SOLE_KIND) not in STARTING_ROWS
    assert len(STARTING_ROWS) == 4 + 1 + 2 + 2 + 2 + 3 + 12 + 2 + 10


def test_the_kinds_the_declarations_name_are_written_and_no_other() -> None:
    """§3:16: request_approval, naming no kind, gives none."""
    tables = starting_tables((TEXT_CALL, SPAWN, LIST_TASKS, REQUEST_APPROVAL))

    assert tables == (
        _table("send_text", "reply", Sureness.WEAK, True),
        _table("send_text", "to_self", Sureness.WEAK, True),
        _table("send_text", "to_household", Sureness.WEAK, True),
        _table("send_text", "to_contact", Sureness.NORMAL, False),
        _table("spawn_task", "one_off", Sureness.WEAK, False),
        _table("spawn_task", "with_rule", Sureness.WEAK, False),
        _table("list_tasks", SOLE_KIND, Sureness.WEAK, True),
    )


def test_a_kind_of_a_tool_whose_cost_is_unknown_starts_at_confirmed() -> None:
    """§3:15: a search with no cost entered starts at confirmed, Unknown may not; with a
    cost entered, it starts as §3's table gives it."""
    unknown = FAKE_WEB_SEARCH.model_copy(update={"cost": ToolCost(basis=CostBasis.UNKNOWN)})
    free = FAKE_WEB_SEARCH.model_copy(update={"cost": ToolCost(basis=CostBasis.FREE)})

    assert starting_tables((unknown,)) == (
        _table("search_web", SOLE_KIND, Sureness.CONFIRMED, False),
    )
    assert starting_tables((free,)) == (_table("search_web", SOLE_KIND, Sureness.WEAK, True),)


def test_a_kind_no_value_covers_is_written_with_no_rows() -> None:
    """§3:16: a kind nobody may call until a hub command gives it rows (ADR-0415 §3:5)."""
    added = LIST_TASKS.model_copy(update={"capability": "something_new", "id": "new"})

    assert starting_tables((added,)) == (_table("something_new", SOLE_KIND, None, False),)


def test_one_kind_named_by_several_declarations_takes_the_strictest_rows() -> None:
    """One table per kind; the stricter of two declarations' rows, never the looser."""
    unknown = EMAIL.model_copy(
        update={"id": "other_email", "cost": ToolCost(basis=CostBasis.UNKNOWN)}
    )
    loose = LIST_TASKS.model_copy(update={"capability": "send_email", "id": "loose"})

    assert starting_tables((EMAIL, unknown)) == (
        _table("send_email", SOLE_KIND, Sureness.CONFIRMED, False),
    )
    assert starting_tables((loose, EMAIL)) == (
        _table("send_email", SOLE_KIND, Sureness.CONFIRMED, False),
    )


def test_the_strictest_rows_win_in_either_order() -> None:
    """Two declarations of one kind whose rows differ, a free search (anyone) and one whose
    cost is unknown (confirmed, Unknown may not), give the stricter whichever comes first."""
    unknown = FAKE_WEB_SEARCH.model_copy(
        update={"id": "unknown_search", "cost": ToolCost(basis=CostBasis.UNKNOWN)}
    )
    free = FAKE_WEB_SEARCH.model_copy(update={"cost": ToolCost(basis=CostBasis.FREE)})
    strictest = (_table("search_web", SOLE_KIND, Sureness.CONFIRMED, False),)

    assert starting_tables((free, unknown)) == strictest
    assert starting_tables((unknown, free)) == strictest


def test_every_kind_starts_with_no_one_as_its_stated_audience() -> None:
    """ADR-0444 §12:1: "the starting tables give no kind another value"."""
    written = starting_tables((TEXT_CALL, EMAIL, FAKE_WEB_SEARCH, SPAWN, LIST_TASKS))

    assert written
    assert {one.audience for one in written} == {Viewers.no_one()}
