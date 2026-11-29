"""What ADR-0393 §4:6's upgrade carries into a story or conversation file, for the older tests.

The story and conversation stores' upgrade tests from before ADR-0393 open a file an
earlier release wrote and compare what the head reads back, and what it leaves in the
file, with what that release read back and wrote. The head now chains ADR-0393's step after
theirs, which adds a score to every story, note, summary version, conversation and
message, each its home's people set by derivation with no instant. These helpers take
that score back out, holding each to be the upgrade's, so each older test still pins what
it pinned and nothing of the score's step.
"""

from __future__ import annotations

import json
from typing import Any, Final

from ai_assistant.core.types import PeopleSet, Placement, PlacementSetter

#: The score the upgrade writes into every record of the file (ADR-0393 §4:6).
UPGRADED_SCORE: Final = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED)

_SCORE: Final = "placement"
_UPGRADED_JSON: Final = UPGRADED_SCORE.model_dump(mode="json")

type Tables = dict[str, tuple[tuple[str, ...], list[tuple[Any, ...]]]]


def unscored(value: Any) -> Any:
    """``value`` with every score taken out, each held to be the upgrade's."""
    if isinstance(value, dict):
        if _SCORE in value:
            assert value[_SCORE] == _UPGRADED_JSON, value
        return {key: unscored(one) for key, one in value.items() if key != _SCORE}
    if isinstance(value, list):
        return [unscored(one) for one in value]
    return value


def unscored_tables(tables: Tables, *, records: tuple[str, ...] = ()) -> Tables:
    """``tables`` with the score's column taken out, each value held to be the upgrade's.

    Args:
        tables: Every table's columns and rows, read out of band.
        records: The tables whose ``record`` column holds a JSON record carrying the
            score beside its other keys, as a story's summary version does; the key is
            taken out of each.

    Returns:
        The tables as the file held them before the score's step.
    """
    held: Tables = {}
    upgraded = UPGRADED_SCORE.model_dump_json()
    for name, (columns, rows) in tables.items():
        kept = list(rows)
        names = list(columns)
        if _SCORE in names:
            at = names.index(_SCORE)
            assert all(row[at] == upgraded for row in kept), name
            names.pop(at)
            kept = [(*row[:at], *row[at + 1 :]) for row in kept]
        if name in records:
            at = names.index("record")
            unscored_rows = []
            for row in kept:
                record = json.loads(row[at])
                assert record.pop(_SCORE) == _UPGRADED_JSON, name
                unscored_rows.append((*row[:at], json.dumps(record), *row[at + 1 :]))
            kept = unscored_rows
        held[name] = (tuple(names), kept)
    return held
