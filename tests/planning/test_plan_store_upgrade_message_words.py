"""ADR-0326 §4:2's test, for ADR-0420 §6:12: the plan store's step from 29 to 30.

A message's effect record gains ``text``, the words it is to send, optional and absent by
default, in a schema change of the plan store's own (ADR-0417 §8:9, ADR-0420 §15). No record
stored before it holds words, and a dump leaves the field out where it is unset, so a file
at 29 is upgraded in place **by the label alone**: every row it holds is kept byte for byte,
and every record reads back as the base exported it, each message holding no words.

**The file the previous release wrote.** ``tests/planning/legacy/plans-before-message-words.db``
was written by the build at ``6eece1639``, this step's base, at its label 29, through its
own ``SqlitePlanStore`` and never by hand-built SQL, by a script kept outside the tree;
beside it, ``plans-before-message-words.json`` is that build's export of it, written by that
code too. It holds every form of message record the base's claiming code writes: into the
line's chat, a round's two messages done at their positions, a *couldn't finish* message,
naming no round, done, a message not done, one unknown and one claimed and never finished,
and a ticket's text done under its approved request's ticket; into a hub conversation, a
message done; and beside them a call's record done, the request the ticket spends with its
``request_approval`` record, and a stop record.

**What the window then shows of them** (ADR-0442 §14's row C2): none of the line's, since
none holds words; :meth:`~ai_assistant.core.protocols.PlanStore.place_messages` still returns
each message done, as it returns any record, and the window leaves it out.
"""

from __future__ import annotations

import contextlib
import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.errors import PlanningError
from ai_assistant.planning import SqlitePlanStore

pytestmark = pytest.mark.integration

_NOW: Final = datetime(2026, 12, 8, 19, 0, tzinfo=UTC)

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "plans-before-message-words.db"
_READ_BACK: Final = _LEGACY / "plans-before-message-words.json"

#: The labels, restated rather than imported: a step taken without this test noticing is
#: the drift worth failing on.
_BEFORE: Final = "29"
_AFTER: Final = "30"

#: The commit whose code wrote the file, as its export records it.
_WRITTEN_BY: Final = "6eece1639"

_LINE: Final = "telegram:line"


def _label(path: Path) -> str:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (value,) = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return str(value)


def _dump(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every table's rows but the label's, read out of band and in a fixed order."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        tables = [
            str(name)
            for (name,) in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
            )
        ]
        dumped = {
            table: sorted(conn.execute(f"SELECT * FROM {table}").fetchall(), key=repr)  # noqa: S608 — names read from the file's own catalogue
            for table in tables
        }
    dumped["meta"] = [row for row in dumped["meta"] if row[0] != "schema_version"]
    return dumped


def _read_back() -> dict[str, Any]:
    document = json.loads(_READ_BACK.read_text())
    assert isinstance(document, dict)
    return document


@pytest.fixture
def copied(tmp_path: Path) -> Path:
    """A copy of the base's file, opened by this build and never in place (§4:2)."""
    path = tmp_path / "plans.db"
    shutil.copyfile(_FIXTURE, path)
    path.chmod(0o600)
    return path


def test_the_file_holds_the_previous_releases_shape() -> None:
    """At 29, written by the base: every message record holds no words."""
    document = _read_back()
    assert document["written_by"] == _WRITTEN_BY
    assert document["export"]["schema_version"] == 38
    assert _label(_FIXTURE) == _BEFORE
    effects = document["export"]["activation_effects"]
    messages = [one for one in effects if one.get("capability") is None]
    assert {one["id"] for one in messages} == {
        "m-reply",
        "m-second",
        "m-couldnt",
        "m-failed",
        "m-unknown",
        "m-pending",
        "m-hub",
        "m-ticket",
    }
    assert all("text" not in one for one in effects)
    assert document["export"]["stopped_activations"] == ["act-stopped"]


def test_the_step_moves_the_label_and_keeps_every_row(copied: Path) -> None:
    """§4:4: a file at 29 is carried by the label alone; no row changes."""
    before = _dump(copied)

    SqlitePlanStore(path=copied, now=lambda: _NOW).close()

    assert _label(copied) == _AFTER
    assert _dump(copied) == before


async def test_the_base_file_reads_back_as_the_base_exported_it(copied: Path) -> None:
    """§4:2: every record the base wrote reads back through this build's model, each
    message holding no words (ADR-0420 §6:12), the label of the export moved alone."""
    base = _read_back()["export"]
    store = SqlitePlanStore(path=copied, now=lambda: _NOW)
    try:
        exported = (await store.export()).model_dump(mode="json")
    finally:
        store.close()

    assert exported["schema_version"] == 39
    for member in set(base) - {"schema_version", "exported_at"}:
        assert exported[member] == base[member], member


async def test_each_message_done_into_the_line_reads_back_holding_no_words(copied: Path) -> None:
    """The newest messages done into the line, in position order: those the base finished
    done at a position, each holding no words, so the window shows none of them (row C2)."""
    store = SqlitePlanStore(path=copied, now=lambda: _NOW)
    try:
        lines = await store.place_messages(_LINE, limit=10)
        hub = await store.place_messages("conversation:c-1", limit=10)
    finally:
        store.close()

    assert [(one.id, one.position) for one in lines] == [
        ("m-reply", 21),
        ("m-second", 22),
        ("m-couldnt", 31),
        ("m-ticket", 41),
    ]
    assert all(one.text is None for one in lines)
    assert [one.id for one in hub] == ["m-hub"]


def test_the_step_is_taken_once(copied: Path) -> None:
    """A second open at 30 rewrites nothing."""
    SqlitePlanStore(path=copied, now=lambda: _NOW).close()
    first = _dump(copied)

    SqlitePlanStore(path=copied, now=lambda: _NOW).close()

    assert _label(copied) == _AFTER
    assert _dump(copied) == first


def test_a_file_past_this_builds_label_is_refused(copied: Path) -> None:
    """ADR-0326 §5:3: no build opens a file whose label is newer than its own."""
    with contextlib.closing(sqlite3.connect(copied)) as conn, conn:
        conn.execute("UPDATE meta SET value = ? WHERE key = 'schema_version'", ("31",))
    before = copied.read_bytes()

    with pytest.raises(PlanningError, match="newer than"):
        SqlitePlanStore(path=copied, now=lambda: _NOW)

    assert copied.read_bytes() == before
