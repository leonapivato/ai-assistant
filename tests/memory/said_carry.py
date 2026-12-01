"""What ADR-0395 §4:5's upgrade carries into a story or conversation file, for older tests.

The story and conversation stores' upgrade tests from before ADR-0395 open a file an
earlier release wrote and compare what the head reads back, and what it leaves in the
file, with what that release read back and wrote. The head now chains ADR-0395's step
after theirs, which writes §3's last row into every note, summary version and message:
its home's people's say, the owner's, never a stranger's, and a level that is weak where
the record is marked ``outside`` and lowers nothing otherwise. These helpers take that say
and level back out, holding each to be the upgrade's, so each older test still pins what
it pinned and nothing of this step.

**ADR-0401's step chains after it** (§2:5, §3:1): a note, a summary version and a message
the assistant sent are read again as sure, and a user's message keeps what it arrived
with, which the earlier step wrote as lowering nothing. So every record these files hold
ends sure, whatever its mark.
"""

from __future__ import annotations

import json
from typing import Any, Final

from ai_assistant.core.types import LOWERS_NOTHING, Say

_SAY: Final = "say"
_LEVEL: Final = "level"

#: The say the upgrade writes into every record of an owner's file (ADR-0395 §3's last row).
UPGRADED_SAY_JSON: Final = Say.owner().model_dump(mode="json")

type Tables = dict[str, tuple[tuple[str, ...], list[tuple[Any, ...]]]]


def upgraded_level(outside: object) -> str:
    """The level the chained steps leave on a record marked ``outside`` or not, as stored.

    ADR-0395's step gives a marked record weak, and ADR-0401's then reads every note,
    summary version and message these files hold as sure (``outside`` is the mark alone).
    """
    del outside
    return LOWERS_NOTHING.value


def unsaid(value: Any) -> Any:
    """``value`` with every say and level taken out, each held to be the upgrade's."""
    if isinstance(value, dict):
        if _SAY in value or _LEVEL in value:
            assert value.get(_SAY) == UPGRADED_SAY_JSON, value
            assert value.get(_LEVEL) == upgraded_level(value.get("outside", False)), value
        return {key: unsaid(one) for key, one in value.items() if key not in {_SAY, _LEVEL}}
    if isinstance(value, list):
        return [unsaid(one) for one in value]
    return value


def unsaid_tables(tables: Tables, *, records: tuple[str, ...] = ()) -> Tables:
    """``tables`` with the say's and the level's columns taken out, each the upgrade's.

    Args:
        tables: Every table's columns and rows, read out of band.
        records: The tables whose ``record`` column holds a JSON record carrying the say
            and the level beside its other keys, as a story's summary version does; the
            keys are taken out of each.

    Returns:
        The tables as the file held them before this step.
    """
    held: Tables = {}
    say = json.dumps(UPGRADED_SAY_JSON, separators=(",", ":"))
    for name, (columns, rows) in tables.items():
        kept = list(rows)
        names = list(columns)
        if _SAY in names and _LEVEL in names:
            said, level = names.index(_SAY), names.index(_LEVEL)
            outside = names.index("outside") if "outside" in names else None
            for row in kept:
                assert row[said] == say, (name, row)
                expected = upgraded_level(False if outside is None else row[outside])
                assert row[level] == json.dumps(expected), (name, row)
            dropped = {said, level}
            names = [one for at, one in enumerate(names) if at not in dropped]
            kept = [tuple(v for at, v in enumerate(row) if at not in dropped) for row in kept]
        if name in records:
            at = names.index("record")
            unsaid_rows = []
            for row in kept:
                record = json.loads(row[at])
                assert record.pop(_SAY) == UPGRADED_SAY_JSON, name
                assert record.pop(_LEVEL) == upgraded_level(record.get("outside")), name
                unsaid_rows.append((*row[:at], json.dumps(record), *row[at + 1 :]))
            kept = unsaid_rows
        held[name] = (tuple(names), kept)
    return held
