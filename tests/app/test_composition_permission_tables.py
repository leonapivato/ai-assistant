"""The composition root's table store (ADR-0418 §3:12, §3:13, §3:16).

The table store is opened on every hub in the line store's file, owner-only (ADR-0004 §4).
Each time the hub starts, the engine writes the starting table of every kind a declaration
it registers names, from the one table of values in ``permissions/`` (§3:14), and no other
kind; a row the owner changed between two starts stays as changed (§3:2). A file the line
store wrote is stepped as the hub opens it, dropping every line (§3:13).

**Nothing here opens a socket.** Every case builds over the hashing embedder and closes
what it built.
"""

from __future__ import annotations

import stat
from typing import TYPE_CHECKING

import pytest

from ai_assistant.app import build_engine
from ai_assistant.app.composition import PERMISSION_LINES_FILENAME
from ai_assistant.core.config import EmbedderKind, Settings
from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    OWNER_PERSON_ID,
    UNKNOWN,
    CallKind,
    RowChangeKind,
    Sureness,
)
from ai_assistant.permissions import SqlitePermissionTableStore

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.anyio

_REPLY = CallKind(capability="send_text", name="reply")
_TO_CONTACT = CallKind(capability="send_text", name="to_contact")
_EMAIL = CallKind(capability="send_email", name="any")


def _settings() -> Settings:
    return Settings(embedder=EmbedderKind.HASHING)


async def _held(path: Path) -> dict[CallKind, set[tuple[object, Sureness | None]]]:
    store = SqlitePermissionTableStore(path=path)
    try:
        return {
            table.kind: {(one.subject, one.threshold) for one in table.rows}
            for table in await store.tables()
        }
    finally:
        store.close()


async def test_the_store_is_opened_on_every_hub_owner_only_and_holds_no_kind_unstarted(
    tmp_path: Path,
) -> None:
    engine = build_engine(_settings(), data_dir=tmp_path)
    await engine.aclose()

    path = tmp_path / PERMISSION_LINES_FILENAME
    assert path.is_file()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert await _held(path) == {}


async def test_a_start_writes_the_registered_kinds_starting_tables(tmp_path: Path) -> None:
    """§3:16: the kinds the running hub's declarations name, as §3's table gives them."""
    engine = build_engine(_settings(), data_dir=tmp_path)
    try:
        await engine.start()
    finally:
        await engine.aclose()

    held = await _held(tmp_path / PERMISSION_LINES_FILENAME)
    assert held[_REPLY] == {(ANY_KNOWN_SPEAKER, Sureness.WEAK), (UNKNOWN, None)}
    assert held[_TO_CONTACT] == {(ANY_KNOWN_SPEAKER, Sureness.NORMAL)}
    # No email account is configured, so no declaration names send_email's kind.
    assert _EMAIL not in held
    # ADR-0416: remember is registered by no hub, so no table is written for its kinds.
    assert all(one.capability != "remember_fact" for one in held)
    assert all(one.name != "any" or one.capability != "send_text" for one in held)


async def test_a_row_changed_between_starts_stays_as_changed(tmp_path: Path) -> None:
    """§3:2, ADR-0423 §8's note: a table is written once; a later start writes no row."""
    first = build_engine(_settings(), data_dir=tmp_path)
    try:
        await first.start()
    finally:
        await first.aclose()
    path = tmp_path / PERMISSION_LINES_FILENAME
    store = SqlitePermissionTableStore(path=path)
    try:
        change = await store.set_default_rows(
            _REPLY, Sureness.NORMAL, unknown_may=False, by=OWNER_PERSON_ID
        )
    finally:
        store.close()
    assert change.kind is RowChangeKind.CHANGED

    again = build_engine(_settings(), data_dir=tmp_path)
    try:
        await again.start()
    finally:
        await again.aclose()

    assert (await _held(path))[_REPLY] == {(ANY_KNOWN_SPEAKER, Sureness.NORMAL)}
