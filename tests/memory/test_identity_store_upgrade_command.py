"""ADR-0326 §4:2's test, for ADR-0420 §8:8: an identity store file the build before it wrote.

``tests/memory/legacy/identities-before-adr-0420.db`` was written by the build at
``6ca5f295d``, at schema version 2, through :class:`SqliteIdentityStore`'s public members
alone and never by hand-built SQL, on a clock reading 2026-12-08 09:00 UTC and one minute
later at each reading. It holds the owner's identity with the line's account, configured,
and a laptop's, by a device's admission, with a lowering to weak withdrawn and one to
Unknown standing; two entities, one with an account linked; the common providers' group
set to both and then to one; and the owner's trust marks on both, one withdrawn.
``identities-before-adr-0420.json`` beside it is that build's export of it, as it read it.

The head opens a copy and steps it to version 3, which converts nothing (ADR-0420 §8's
note, ADR-0326 §4's note): every record is read back exactly as the build before read it.
It then records a link from the owner's command, which stands across a reopen that follows
a configuration naming other accounts (§8:8).
"""

from __future__ import annotations

import contextlib
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import pytest

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    Account,
    IdentityExport,
    IdentityKind,
    LinkAct,
    LinkActHow,
    LinkWriteKind,
)
from ai_assistant.memory import SqliteIdentityStore
from ai_assistant.memory.identity_store import IDENTITY_SCHEMA_VERSION

pytestmark = [pytest.mark.anyio, pytest.mark.integration]

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "identities-before-adr-0420.db"
_WRITTEN: Final = _LEGACY / "identities-before-adr-0420.json"
_NOW: Final = datetime(2026, 12, 9, 9, tzinfo=UTC)
_LINE: Final = Account(kind="telegram", identifier="5550001")
_SEARCH: Final = Account(kind="connection", identifier="account:search-primary")


def _copy(tmp_path: Path) -> Path:
    path = tmp_path / "identities.db"
    shutil.copyfile(_FIXTURE, path)
    return path


def _open(path: Path, configured: tuple[Account, ...] | None = None) -> SqliteIdentityStore:
    return SqliteIdentityStore(path=path, configured=configured, now=lambda: _NOW)


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return int(conn.execute("PRAGMA user_version").fetchone()[0])


def _as_written() -> IdentityExport:
    return IdentityExport.model_validate_json(_WRITTEN.read_text())


def test_the_file_is_the_one_the_build_before_wrote() -> None:
    """The fixture is at version 2 and holds entities, a group's changes and trust marks."""
    assert _label(_FIXTURE) == 2
    written = _as_written()
    kinds = {one.kind for one in written.identities}
    assert kinds == {IdentityKind.PERSON, IdentityKind.ENTITY, IdentityKind.GROUP}
    assert any(group.changes for group in written.groups)
    assert any(mark.withdrawn_at is not None for mark in written.trust_marks)


async def test_every_record_is_read_back_as_the_build_before_read_it(tmp_path: Path) -> None:
    """§8's note: the step converts nothing; only the label moves (ADR-0326 §4:4)."""
    path = _copy(tmp_path)

    store = _open(path)
    try:
        exported = await store.export()
    finally:
        store.close()

    assert _label(path) == IDENTITY_SCHEMA_VERSION == 3
    assert exported == _as_written()


async def test_a_second_opening_steps_nothing(tmp_path: Path) -> None:
    path = _copy(tmp_path)
    _open(path).close()
    stepped = path.read_bytes()

    _open(path).close()

    assert path.read_bytes() == stepped


async def test_a_link_from_a_command_is_recorded_and_stands_across_the_configuration(
    tmp_path: Path,
) -> None:
    """§8:8: a ``command`` link stands until a command ends it, not by the configuration."""
    path = _copy(tmp_path)
    store = _open(path)
    try:
        (entity, *_) = [
            one.id for one in (await store.export()).identities if one.kind is IdentityKind.ENTITY
        ]
        made = await store.link(
            entity, _SEARCH, act=LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID)
        )
    finally:
        store.close()
    assert made.kind is LinkWriteKind.WRITTEN

    # A start whose configuration names neither the line nor the command's account.
    again = _open(path, configured=(Account(kind="telegram", identifier="5550002"),))
    try:
        held = await again.find_link(_SEARCH)
        line = await again.find_link(_LINE)
    finally:
        again.close()
    assert held is not None
    assert held.id == made.record_id
    assert held.act == LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID)
    assert held.ended_at is None
    assert line is None  # the configured link the configuration no longer names is ended
