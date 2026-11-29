"""What ADR-0393 §4:6's upgrade carries into a person-model file, for the older tests.

The person-model store's upgrade test from before ADR-0393 opens a file an earlier release
wrote and compares what the head leaves in it with what that release wrote. The head now
upgrades that file to the label ``2``, which adds a score column to every table holding a
record, each value its home's people set by derivation with no instant. This takes that
column back out, holding each value to be the upgrade's, so the older test still pins what
it pinned and nothing of the score's step.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING, Any, Final

from ai_assistant.core.types import PeopleSet, Placement, PlacementSetter

if TYPE_CHECKING:
    from pathlib import Path

#: The score the upgrade writes into every record of the file (ADR-0393 §4:6).
UPGRADED_SCORE: Final = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED)

#: Each score column the upgrade adds, the profile's on its person's row.
SCORE_COLUMNS: Final = frozenset({"placement", "profile_placement"})


def unscored(path: Path, dump: dict[str, list[tuple[Any, ...]]]) -> dict[str, list[Any]]:
    """``dump`` with each score column taken out, each value held to be the upgrade's.

    Args:
        path: The file ``dump`` was read from, whose catalogue names each table's columns.
        dump: Every table's rows, read out of band, in the column order the file holds.

    Returns:
        The rows as the file held them before the score's step, sorted as ``dump`` sorts.
    """
    upgraded = UPGRADED_SCORE.model_dump_json()
    held: dict[str, list[Any]] = {}
    with closing(sqlite3.connect(path)) as conn:
        for table, rows in dump.items():
            columns = [one[1] for one in conn.execute(f"PRAGMA table_info({table})")]
            scored = [at for at, name in enumerate(columns) if name in SCORE_COLUMNS]
            for row in rows:
                for at in scored:
                    assert row[at] == upgraded, (table, row)
            kept = [tuple(one for at, one in enumerate(row) if at not in scored) for row in rows]
            held[table] = sorted(kept, key=repr)
    return held
