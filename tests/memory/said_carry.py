"""What ADR-0395 §4:5's upgrade carries into a story or conversation file, for older tests.

The story and conversation stores' upgrade tests from before ADR-0395 open a file an
earlier release wrote and compare what the head reads back, and what it leaves in the
file, with what that release read back and wrote. The head now chains ADR-0395's step
after theirs, which writes §3's last row into every note, summary version and message:
its home's people's say, the owner's, never a stranger's, and a level that is weak where
the record is marked ``outside`` and lowers nothing otherwise. These helpers take that say
and level back out, holding each to be the upgrade's, so each older test still pins what
it pinned and nothing of this step.

**ADR-0401's step chains after it**, under ADR-0407 §11's rule: a note, a summary version
and a message the assistant sent are their home's people's at normal (§11:1), and a user's
message keeps what it arrived with (§11:2), which the earlier step wrote as the owner's,
lowering nothing; a deleted message's marker is not stepped. So every record these files
hold ends the owner's, at normal or, for a user's message and a marker, lowering nothing,
whatever its mark.
"""

from __future__ import annotations

import json
from typing import Any, Final

from ai_assistant.core.types import LOWERS_NOTHING, MessageAuthor, Say, Sureness

_SAY: Final = "say"
_LEVEL: Final = "level"

#: The say the upgrade writes into every record of an owner's file (ADR-0395 §3's last row).
UPGRADED_SAY_JSON: Final = Say.owner().model_dump(mode="json")

type Tables = dict[str, tuple[tuple[str, ...], list[tuple[Any, ...]]]]


#: The authors whose records the chained steps leave lowering nothing: a user's message,
#: and a deleted message's marker, which has none.
_KEPT_AUTHORS: Final = frozenset({MessageAuthor.USER.value, None})


def upgraded_level(outside: object, *, author: object = "") -> str:
    """The level the chained steps leave on a record by ``author``, marked ``outside`` or not.

    ADR-0395's step gives a marked record weak, and ADR-0401's, under ADR-0407 §11, then
    gives every note, summary version and message the assistant sent normal, and leaves a
    user's message and a marker as ADR-0395's step wrote them, lowering nothing, no message
    carrying the mark (``outside`` is the mark alone).

    Args:
        outside: The record's ``outside`` mark, where it carries one.
        author: The record's author where it is a message, ``None`` for a marker's row;
            ``""``, the default, for a note's or a version's, which the step steps.

    Returns:
        The level, as stored.
    """
    del outside
    return LOWERS_NOTHING.value if author in _KEPT_AUTHORS else Sureness.NORMAL.value


def unsaid(value: Any) -> Any:
    """``value`` with every say and level taken out, each held to be the upgrade's."""
    if isinstance(value, dict):
        if _SAY in value or _LEVEL in value:
            assert value.get(_SAY) == UPGRADED_SAY_JSON, value
            author = value.get("author", "")
            level = upgraded_level(value.get("outside", False), author=author)
            assert value.get(_LEVEL) == level, value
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
            author = names.index("author") if name == "messages" else None
            for row in kept:
                assert row[said] == say, (name, row)
                expected = upgraded_level(
                    False if outside is None else row[outside],
                    author="" if author is None else row[author],
                )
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
