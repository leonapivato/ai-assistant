"""The starting rows of every kind: one table of values, in no tool's declaration.

ADR-0418 §3:14 to §3:16, as ADR-0423 §3:5 amends §3's table. **The values are here, in
``permissions/``, and in no tool's declaration** (§3:14): a declaration names its kinds
(§4:1), and what each kind's table holds when the hub first writes it is this table's.
Each value is ADR-0415 §5's, as ADR-0418 §3's table gives it, written in its words:
"anyone" is the default row at ``weak`` and Unknown's row standing; ``weak``, ``normal``
and ``confirmed`` are the default row at that threshold and no row for Unknown.

**No starting table is written for a catch-all** (ADR-0423 §3:5): no tool has one, and
§3's ``any`` entries with no rows are gone. **A kind no value covers is written with no
rows** (§3:16), which nobody may call (ADR-0415 §3:5). **A kind of a tool whose
declaration's cost basis is** ``unknown`` **when its table is first written starts at**
``confirmed`` **with Unknown may not, whatever the value gives it** (§3:15): a search or a
forecast with no cost entered among them. The store writes a kind's table once (§3:2), so
a cost entered later, or a value changed here, changes no row a hub already holds; a row
changes only by a hub command (ADR-0415 §6:7).

:func:`starting_tables` is what the composition root hands the engine, which hands its
result to ``PermissionTableStore.write_starting_tables`` each time the hub starts, for
every kind a declaration it registers names and no other (§3:16). ``remember_fact`` and
``note_reliance`` are registered by no hub while ADR-0416 keeps them off, so no table is
written for their kinds, whose values stand here for when they are.

**Every kind's starting stated audience is no one** (ADR-0420 §3:2, ADR-0444 §12:1): every
part of a call that someone will see is a provider or a target, which the privacy check
adds, so no kind is given another value here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from ai_assistant.core.types import (
    SOLE_KIND,
    CallKind,
    CostBasis,
    StartingTable,
    Sureness,
    Viewers,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from ai_assistant.core.types import ToolDefinition

__all__ = ["STARTING_ROWS", "StartingRows", "starting_tables"]

#: A kind's starting rows: the default row's threshold or none, and whether Unknown may.
type StartingRows = tuple[Sureness | None, bool]

#: The default row at ``weak`` and Unknown's row standing: "anyone" (ADR-0418 §3).
_ANYONE: Final[StartingRows] = (Sureness.WEAK, True)
_WEAK: Final[StartingRows] = (Sureness.WEAK, False)
_NORMAL: Final[StartingRows] = (Sureness.NORMAL, False)
_CONFIRMED: Final[StartingRows] = (Sureness.CONFIRMED, False)

#: What §3:15 gives a kind of a tool whose cost basis is unknown when its table is first
#: written: its default row at ``confirmed``, and Unknown may not.
_UNKNOWN_COST: Final[StartingRows] = _CONFIRMED

#: The nine matter calls (ADR-0418 §3's table).
_MATTER_CALLS: Final = (
    "start_matter",
    "note_matter",
    "add_to_matter",
    "remove_from_matter",
    "tidy_matter",
    "move_to_matter",
    "merge_matters",
    "split_matter",
    "group_matters",
)

#: The look-ups whose one kind starts as anyone (ADR-0418 §3's table, ADR-0415 §5:11).
_LOOK_UPS: Final = (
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
)

#: Every kind's starting rows, by capability and name: ADR-0418 §3's table, as ADR-0423
#: §3:5 leaves it, each row's ADR-0415 §5 clause beside it.
STARTING_ROWS: Final[Mapping[tuple[str, str], StartingRows]] = {
    # §5:7, §5:8: a reply, a text to oneself and a text to the household, anyone; a text
    # to a contact, normal.
    ("send_text", "reply"): _ANYONE,
    ("send_text", "to_self"): _ANYONE,
    ("send_text", "to_household"): _ANYONE,
    ("send_text", "to_contact"): _NORMAL,
    # §5:1, §5:9.
    ("send_email", SOLE_KIND): _CONFIRMED,
    # §5:4, §5:11: anyone, and confirmed under §3:15 where no cost is entered.
    ("search_web", SOLE_KIND): _ANYONE,
    ("read_forecast", SOLE_KIND): _ANYONE,
    # §5:11.
    ("booking_availability", SOLE_KIND): _NORMAL,
    # §5:1.
    ("book_stay", SOLE_KIND): _CONFIRMED,
    # §5:3, §5:11.
    ("remember_fact", "without_confirm"): _WEAK,
    ("remember_fact", "with_confirm"): _CONFIRMED,
    # §5:1.
    ("set_profile_field", SOLE_KIND): _CONFIRMED,
    ("pin_memory", SOLE_KIND): _CONFIRMED,
    ("unpin_memory", SOLE_KIND): _CONFIRMED,
    # §5:11.
    **dict.fromkeys(
        ((one, SOLE_KIND) for one in (*_MATTER_CALLS, "stop_work", "answer_offer", "cancel_task")),
        _WEAK,
    ),
    # §5:12.
    ("spawn_task", "one_off"): _WEAK,
    ("spawn_task", "with_rule"): _WEAK,
    # §5:11.
    **dict.fromkeys(((one, SOLE_KIND) for one in _LOOK_UPS), _ANYONE),
}


def _rows(declaration: ToolDefinition, name: str) -> StartingRows:
    """The starting rows of one kind a declaration names (§3:14 to §3:16)."""
    if declaration.cost.basis is CostBasis.UNKNOWN:
        return _UNKNOWN_COST
    return STARTING_ROWS.get((str(declaration.capability), name), (None, False))


def starting_tables(declarations: Iterable[ToolDefinition]) -> tuple[StartingTable, ...]:
    """The starting table of every kind the declarations name, and of no other kind (§3:16).

    One table per kind, in the order the declarations first name it. Where several
    declarations of one capability name a kind, as one per connected account does, the
    kind takes the strictest rows any of them gives it: so one whose cost basis is
    ``unknown`` gives every kind of its capability §3:15's rows. A declaration that names no
    kind, ``request_approval``'s, gives none (ADR-0418 §4:3). Every kind's starting stated
    audience is no one, and no kind is given another (ADR-0420 §3:2, ADR-0444 §12:1).

    Args:
        declarations: Every declaration the running hub registers.

    Returns:
        The starting tables, each kind once.
    """
    held: dict[CallKind, StartingRows] = {}
    for declaration in declarations:
        for name in declaration.kinds or ():
            kind = CallKind(capability=declaration.capability, name=name)
            rows = _rows(declaration, name)
            seen = held.get(kind)
            held[kind] = rows if seen is None else _stricter(seen, rows)
    return tuple(
        StartingTable(
            kind=kind, default_threshold=default, unknown_may=may, audience=Viewers.no_one()
        )
        for kind, (default, may) in held.items()
    )


def _stricter(first: StartingRows, second: StartingRows) -> StartingRows:
    """The stricter of two starting rows: fewer may, and at no lower threshold.

    Unknown may only where both let it; the default row stands only where both have one,
    at the higher threshold of the two. Each input is a pair a table holds, so the result
    is one too: it lets Unknown in only where both did, each then at ``weak``.
    """
    default_first, may_first = first
    default_second, may_second = second
    default = (
        None
        if default_first is None or default_second is None
        else max(default_first, default_second, key=lambda one: one.rank)
    )
    return default, may_first and may_second
