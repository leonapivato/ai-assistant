"""ADR-0326 §4:2's test, for ADR-0417 §8:5: an identity store file the build before it wrote.

``tests/memory/legacy/identities-before-adr-0417.db`` was written by the build at
``bbdf57fb8``, at schema version 1, through :class:`SqliteIdentityStore`'s public members
alone and never by hand-built SQL, on a clock reading 2026-12-06 09:00 UTC and one minute
later at each reading. It holds the owner's identity and four links to it: the line's
account, configured, with a lowering to weak standing; a laptop's, with a lowering to weak
withdrawn and then one to none standing; a phone's, with a lowering to none withdrawn,
then ended; and a tablet's, with a lowering to none and one to weak both standing.
``identities-before-adr-0417.json`` beside it is that build's export of it, as it read it.

The head opens a copy, steps it to version 2, and reads every record back. The expected
values are stated from ADR-0417 here, never read from the store's own upgrade: every
identity, link and lowering is carried whole (§8:5, ADR-0326 §4:4), a lowering to none as
a lowering to Unknown (§8:5, §2:3) and every other byte as it was; and the file gains what
a store first created holds, the hub's entity and the common providers' group with no
member (§5:2, §5:4), held from the store's creation, the owner's identity's instant. It
then takes a read and a write, after a reopen.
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

from ai_assistant.core.channel_validation import link_level
from ai_assistant.core.errors import IdentityStoreError
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    Account,
    Group,
    Identity,
    IdentityExport,
    IdentityKind,
    LinkWriteKind,
    Sureness,
)
from ai_assistant.memory import SqliteIdentityStore

pytestmark = [pytest.mark.anyio, pytest.mark.integration]

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "identities-before-adr-0417.db"
_WRITTEN: Final = _LEGACY / "identities-before-adr-0417.json"

#: When the build before wrote the owner's identity: the file's first clock reading.
_CREATED: Final = datetime(2026, 12, 6, 9, tzinfo=UTC)
_NOW: Final = datetime(2026, 12, 7, 9, tzinfo=UTC)

#: What a lowering to none is carried as, and what a lowering to weak stays (ADR-0417 §8:5).
_CARRIED: Final = {"none": "unknown", "weak": "weak"}


def _copy(tmp_path: Path) -> Path:
    path = tmp_path / "identities.db"
    shutil.copyfile(_FIXTURE, path)
    return path


def _open(path: Path) -> SqliteIdentityStore:
    return SqliteIdentityStore(path=path, now=lambda: _NOW)


def _label(path: Path) -> int:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return int(conn.execute("PRAGMA user_version").fetchone()[0])


def _as_written() -> dict[str, Any]:
    written: dict[str, Any] = json.loads(_WRITTEN.read_text())
    return written


def _carried_owner() -> Identity:
    """The owner's identity as the head must read it: the base's, each lowering carried."""
    (owner,) = _as_written()["identities"]
    for link in owner["links"]:
        for lowering in link["lowerings"]:
            lowering["level"] = _CARRIED[lowering["level"]]
    return Identity.model_validate({**owner, "kind": "person", "created_by": None})


def test_the_file_is_the_one_the_build_before_wrote() -> None:
    """The fixture is at version 1 and holds lowerings to none and to weak."""
    assert _label(_FIXTURE) == 1
    levels = {
        lowering["level"]
        for link in _as_written()["identities"][0]["links"]
        for lowering in link["lowerings"]
    }
    assert levels == {"none", "weak"}


async def test_every_record_is_carried_and_the_first_identities_added(tmp_path: Path) -> None:
    path = _copy(tmp_path)

    store = _open(path)
    try:
        exported = await store.export()
    finally:
        store.close()

    assert _label(path) == 3  # through version 2, then ADR-0420 §8:8's empty step
    assert exported == IdentityExport(
        identities=(
            _carried_owner(),
            Identity(id=HUB_ENTITY_ID, kind=IdentityKind.ENTITY, created_at=_CREATED),
            Identity(id=COMMON_PROVIDERS_GROUP_ID, kind=IdentityKind.GROUP, created_at=_CREATED),
        ),
        groups=(Group(id=COMMON_PROVIDERS_GROUP_ID),),
        trust_marks=(),
    )


async def test_a_link_lowered_to_none_is_at_unknown_and_one_lowered_to_weak_at_weak(
    tmp_path: Path,
) -> None:
    """ADR-0417 §5:5: a link a lowering to Unknown stands on establishes no speaker."""
    store = _open(_copy(tmp_path))
    try:
        laptop = await store.find_link(Account(kind="conversation", identifier="laptop"))
        tablet = await store.find_link(Account(kind="conversation", identifier="tablet"))
        line = await store.find_link(Account(kind="telegram", identifier="424242"))
        phone = await store.find_link(Account(kind="conversation", identifier="phone"))
    finally:
        store.close()

    assert laptop is not None
    assert tablet is not None
    assert line is not None
    assert (link_level(laptop), link_level(tablet), link_level(line)) == (
        UNKNOWN,
        UNKNOWN,
        Sureness.WEAK,
    )
    assert phone is None  # ended, as the base left it


async def test_after_a_reopen_it_takes_a_read_and_a_write(tmp_path: Path) -> None:
    path = _copy(tmp_path)
    _open(path).close()

    store = _open(path)
    try:
        line = await store.find_link(Account(kind="telegram", identifier="424242"))
        assert line is not None
        lowered = await store.lower(line.id, UNKNOWN, by=OWNER_PERSON_ID)
        entity = await store.create_entity(by=OWNER_PERSON_ID)
        assert entity.record_id is not None
        marked = await store.mark_trusted(entity.record_id, by=OWNER_PERSON_ID)
        grouped = await store.set_group_members(
            COMMON_PROVIDERS_GROUP_ID, [entity.record_id], by=OWNER_PERSON_ID
        )
    finally:
        store.close()

    assert [one.kind for one in (lowered, entity, marked, grouped)] == [LinkWriteKind.WRITTEN] * 4
    again = _open(path)
    try:
        owner = await again.identity(OWNER_PERSON_ID)
        group = await again.group(COMMON_PROVIDERS_GROUP_ID)
        trusted = await again.trusted_by(OWNER_PERSON_ID)
    finally:
        again.close()
    assert owner is not None
    assert _label(path) == 3
    assert [one.level for one in owner.links[0].standing_lowerings] == [Sureness.WEAK, UNKNOWN]
    assert group is not None
    assert group.members == (entity.record_id,)
    assert trusted == (entity.record_id,)


async def test_a_second_opening_steps_nothing(tmp_path: Path) -> None:
    path = _copy(tmp_path)
    first = _open(path)
    try:
        once = await first.export()
    finally:
        first.close()

    second = _open(path)
    try:
        assert await second.export() == once
    finally:
        second.close()


def test_a_version_1_file_with_no_owner_is_refused_untouched(tmp_path: Path) -> None:
    """ADR-0326 §4:3: the step completes or leaves the file as it found it."""
    path = _copy(tmp_path)
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute("DELETE FROM identities WHERE id = ?", (OWNER_PERSON_ID,))
        conn.commit()

    with pytest.raises(IdentityStoreError, match="no owner"):
        _open(path)

    with contextlib.closing(sqlite3.connect(path)) as conn:
        tables = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        levels = {row[0] for row in conn.execute("SELECT level FROM lowerings")}
    assert _label(path) == 1
    assert tables == {"identities", "links", "lowerings", "sqlite_sequence"}
    assert levels == {"none", "weak"}
