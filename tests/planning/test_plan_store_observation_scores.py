"""ADR-0393 §4:1 at the plan store's edge: an observation record's bytes do not move.

``tests/planning/legacy/plans-before-adr-0393.db`` was written by the previous release's
own ``SqlitePlanStore`` (the build at ``2db70e693``, through its public
``write_observation``), never by hand-built SQL: one observation record whose two findings
carry a supply each, ``owner`` set by derivation and anyone, an annotation's narrowing,
and four framed memories placed as that build placed them.

A score's reach is a people set from ADR-0393; the plan store's own format step for it is
a later lane's (§8:1, §8:2). Until then, by the coordinator's ruling under the owner's
delegation, what the store writes for an observation record keeps the shape the previous
release wrote, a reach as ``anyone`` or ``owner`` and a narrowing as ``owner``, and what it
reads is translated to the people set on the way in. Its version does not move. A reach
the two words cannot spell is refused with nothing written, never dropped.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.errors import PlanningError
from ai_assistant.core.types import (
    ObservationRecord,
    PeopleSet,
    Placement,
    PlacementSetter,
)
from ai_assistant.planning import SqlitePlanStore

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "plans-before-adr-0393.db"
_EPISODE: Final = "activation:act-before-0393"
_WHEN: Final = datetime(2026, 11, 28, 9, 0, tzinfo=UTC)


def _now() -> datetime:
    return datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
    target = tmp_path / "plans.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _row(path: Path) -> str:
    with sqlite3.connect(path) as conn:
        (data,) = conn.execute(
            "SELECT data FROM observations WHERE episode_id = ?", (_EPISODE,)
        ).fetchone()
    return str(data)


def _label(path: Path) -> str:
    with sqlite3.connect(path) as conn:
        (version,) = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return str(version)


def _scores(data: dict[str, Any]) -> list[object]:
    """Every stored reach an observation record carries, in order, and each narrowing's."""
    held: list[object] = []
    for finding in data["findings"]:
        held.append(None if finding["supply"] is None else finding["supply"]["reach"])
        annotations = finding.get("annotations")
        if annotations and annotations.get("narrowing"):
            held.append(annotations["narrowing"]["reach"])
        held.extend(one["memory"]["placement"]["reach"] for one in finding["framed"])
    return held


async def _read(path: Path) -> ObservationRecord:
    store = SqlitePlanStore(path=path, now=_now)
    try:
        (record,) = await store.observations([_EPISODE])
    finally:
        store.close()
    return record


def test_the_fixture_is_what_the_previous_release_wrote() -> None:
    assert _label(_FIXTURE) == "22"
    assert _scores(json.loads(_row(_FIXTURE))) == [
        "owner",
        "owner",
        "owner",
        "anyone",
        "anyone",
        "anyone",
        "owner",
    ]


async def test_a_row_the_previous_release_wrote_reads_back_as_people_sets(legacy: Path) -> None:
    record = await _read(legacy)

    first, second = record.findings
    assert first.supply == Placement(
        reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=_WHEN
    )
    assert second.supply == Placement()
    assert first.annotations is not None
    assert first.annotations.narrowing is not None
    assert first.annotations.narrowing.reach == "owner"
    assert [one.memory.placement for one in (*first.framed, *second.framed)] == [
        Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.PROPOSED, set_at=_WHEN),
        Placement(),
        Placement(reach=PeopleSet.anyone(), set_by=PlacementSetter.OWNER_ACT, set_at=_WHEN),
        Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED),
    ]
    assert _label(legacy) == "22", "the plan store's version does not move"


async def test_a_record_written_back_keeps_the_previous_releases_bytes(legacy: Path) -> None:
    """The head writes the record the base wrote in the base's own shape, byte for byte
    but for the revision it stamps."""
    before = json.loads(_row(legacy))
    record = await _read(legacy)
    store = SqlitePlanStore(path=legacy, now=_now)
    try:
        written = await store.write_observation(record, expected_revision=record.revision)
    finally:
        store.close()

    after = json.loads(_row(legacy))
    assert after.pop("revision") == written.revision != before.pop("revision")
    assert after == before
    assert _row(legacy) == json.dumps(
        {**json.loads(_row(_FIXTURE)), "revision": written.revision},
        ensure_ascii=False,
        separators=(",", ":"),
    )


async def test_a_new_record_is_stored_in_the_previous_releases_words(tmp_path: Path) -> None:
    record = await _read(_copy(tmp_path))
    store = SqlitePlanStore(path=tmp_path / "fresh.db", now=_now)
    try:
        await store.write_observation(record, expected_revision=0)
    finally:
        store.close()

    assert _scores(json.loads(_row(tmp_path / "fresh.db"))) == _scores(json.loads(_row(_FIXTURE)))


def _copy(tmp_path: Path) -> Path:
    target = tmp_path / "copy.db"
    shutil.copyfile(_FIXTURE, target)
    return target


@pytest.mark.parametrize(
    "reach",
    [PeopleSet.no_one(), PeopleSet.named(people=("person:ada",))],
    ids=["no one", "another person"],
)
async def test_a_score_the_stored_words_cannot_spell_is_refused_with_nothing_written(
    tmp_path: Path, reach: PeopleSet
) -> None:
    record = await _read(_copy(tmp_path))
    first, *rest = record.findings
    unspellable = record.model_copy(
        update={
            "findings": (
                first.model_copy(
                    update={
                        "supply": Placement(
                            reach=reach, set_by=PlacementSetter.DERIVED, set_at=_WHEN
                        )
                    }
                ),
                *rest,
            )
        }
    )
    path = tmp_path / "fresh.db"
    store = SqlitePlanStore(path=path, now=_now)
    try:
        with pytest.raises(PlanningError, match="keeps no word for"):
            await store.write_observation(unspellable, expected_revision=0)
        assert await store.observations([_EPISODE]) == ()
    finally:
        store.close()


@pytest.mark.parametrize(
    "payload",
    ["json_set(data, '$.findings', 1)", "json_set(data, '$.findings[0].framed', 1)"],
    ids=["findings-not-a-list", "framed-not-a-list"],
)
async def test_a_stored_record_of_a_shape_no_build_wrote_is_refused_as_the_stores_error(
    legacy: Path, payload: str
) -> None:
    """The translation walks only what has the shape a build wrote; validation refuses the
    rest, as the store's own error."""
    with sqlite3.connect(legacy) as conn:
        conn.execute(f"UPDATE observations SET data = {payload}")  # noqa: S608 — module literals

    store = SqlitePlanStore(path=legacy, now=_now)
    try:
        with pytest.raises(PlanningError, match="no longer validates"):
            await store.observations([_EPISODE])
    finally:
        store.close()
