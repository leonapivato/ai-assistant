"""SqlitePersonModelStore: the shared conformance suite, plus what only it owes.

The suite holds the contract (ADR-0338 §10); this module holds what belongs to a
*persistent* store: that the file is owner-only (ADR-0004 §4); that the owner, and the
hub's seed of their zone, are written when the store is first created and never again
(§2:1, §3:7); that what it wrote survives a reopen; that a file of another schema is
refused before anything is written (ADR-0326 §5:3); that a broken backend or a corrupt
row surfaces as the seam's own error; that two handles on one file share one store, so
§10:2's one step holds across connections; that the change log is append-only on disk
(§3:5); and that a cancelled call keeps the connection until its worker is done
(ADR-0054).
"""

from __future__ import annotations

import asyncio
import contextlib
import errno
import sqlite3
import stat
import threading
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest
from person_model_store_contract import (
    FIELD_CHARS,
    MEMORY,
    OTHER_MEMORY,
    PANEL,
    PersonModelStoreContract,
    PersonModelStoreFactory,
    SightStoreFactory,
    field_suggestion,
    pin_suggestion,
    ticking,
)

from ai_assistant.core.errors import PersonModelStoreError
from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    PersonActHow,
    PersonModelAct,
    PersonModelRefusal,
    PersonModelWriteKind,
    PersonRole,
    ProfileField,
    ProfilePart,
    RecordHome,
    Say,
    Score,
    Sight,
    SightMode,
    Stamp,
    Sureness,
    Viewers,
    converted_score,
    derived_home,
    profile_score,
)
from ai_assistant.memory.person_model_store import (
    PERSON_MODEL_SCHEMA_VERSION,
    SqlitePersonModelStore,
)
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.scores import OWNERS_SAY, OWNERS_STAMPS

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from ai_assistant.core.protocols import PersonModelStore
    from ai_assistant.core.types import PersonModel

pytestmark = pytest.mark.anyio

#: The bound the binding builds with where a case names none: the fake's default.
_FIELD_CHARS_DEFAULT = 200

_CREATED = datetime(2026, 10, 21, 9, 0, tzinfo=UTC)


class TestSqlitePersonModelStoreContract(PersonModelStoreContract):
    """Runs SqlitePersonModelStore through the shared PersonModelStore suite."""

    @pytest.fixture
    def factory(self, tmp_path: Path) -> Iterator[PersonModelStoreFactory]:
        opened: list[SqlitePersonModelStore] = []

        def build(
            *,
            field_chars: int = _FIELD_CHARS_DEFAULT,
            now: Callable[[], datetime] | None = None,
        ) -> PersonModelStore:
            path = tmp_path / f"person_model-{len(opened)}.db"
            if now is None:
                store = SqlitePersonModelStore(path=path, field_chars=field_chars)
            else:
                store = SqlitePersonModelStore(path=path, field_chars=field_chars, now=now)
            opened.append(store)
            return store

        yield build
        for store in opened:
            store.close()

    @pytest.fixture
    def sight_store_factory(self, tmp_path: Path) -> Iterator[SightStoreFactory]:
        opened: list[SqlitePersonModelStore] = []

        def build(
            mode: SightMode, *, now: Callable[[], datetime], new_id: Callable[[str], str]
        ) -> PersonModelStore:
            store = SqlitePersonModelStore(
                path=tmp_path / f"person_model-sight-{len(opened)}.db",
                field_chars=FIELD_CHARS,
                now=now,
                new_id=new_id,
                sight_mode=mode,
            )
            opened.append(store)
            return store

        yield build
        for store in opened:
            store.close()


def _open(
    path: Path | str,
    *,
    seed_time_zone: str | None = None,
    now: Callable[[], datetime] | None = None,
    new_id: Callable[[str], str] | None = None,
) -> SqlitePersonModelStore:
    """The store at ``path``, on a ticking clock from ``_CREATED`` where none is named."""
    if new_id is None:
        return SqlitePersonModelStore(
            path=path,
            field_chars=_FIELD_CHARS_DEFAULT,
            seed_time_zone=seed_time_zone,
            now=now or ticking(_CREATED),
        )
    return SqlitePersonModelStore(
        path=path,
        field_chars=_FIELD_CHARS_DEFAULT,
        seed_time_zone=seed_time_zone,
        now=now or ticking(_CREATED),
        new_id=new_id,
    )


async def _owner(store: SqlitePersonModelStore) -> PersonModel:
    model = await store.read(OWNER_PERSON_ID)
    assert model is not None
    return model


# --- the owner and the seed (§2:1, §3:7) ------------------------------------------


async def test_the_owner_is_created_with_the_store(tmp_path: Path) -> None:
    store = _open(tmp_path / "person_model.db")
    try:
        model = await _owner(store)
    finally:
        store.close()

    assert (model.person.id, model.person.role, model.person.created_at) == (
        OWNER_PERSON_ID,
        PersonRole.OWNER,
        _CREATED,
    )
    assert model.changes == ()


async def test_the_seed_sets_the_owners_zone_and_is_logged_as_the_hubs(tmp_path: Path) -> None:
    store = _open(tmp_path / "person_model.db", seed_time_zone="Europe/Lisbon")
    try:
        model = await _owner(store)
    finally:
        store.close()

    assert model.profile.time_zone == "Europe/Lisbon"
    [change] = model.changes
    assert (change.field, change.old, change.new, change.at) == (
        ProfileField.TIME_ZONE,
        None,
        "Europe/Lisbon",
        _CREATED,
    )
    assert change.act == PersonModelAct(how=PersonActHow.SEED)
    assert change.act.by is None
    # ADR-0395 §3, a value code sets: the seed and the first profile add no one and lower
    # nothing.
    assert (change.say, change.level) == (ADDS_NO_ONE, LOWERS_NOTHING)
    assert (model.profile.say, model.profile.level) == (ADDS_NO_ONE, LOWERS_NOTHING)


async def test_the_seeded_zone_s_part_is_in_the_owners_export_alone(tmp_path: Path) -> None:
    """ADR-0456 §2:1's limb for a part, from PI-b2: the part the hub's seed writes when the
    store is first created, at the hub's stamp alone (its derived home the shared things),
    goes with its person under ``export_domain``'s domain bound, so it is in the owner's
    domain's export and not the shared things', and the two miss no part."""
    store = _open(tmp_path / "person_model.db", seed_time_zone="Europe/Lisbon")
    try:
        owners = await store.bound(Sight.of_owners_act(RecordHome.owners())).export()
        shared = await store.bound(Sight.of_owners_act(RecordHome.shared())).export()
        everything = await store.export()
    finally:
        store.close()

    ((_, whole),) = everything.profiles
    part = whole.part(ProfileField.TIME_ZONE)
    assert part is not None
    assert derived_home(part.score) == RecordHome.shared(), "the premise"
    ((_, held),) = owners.profiles
    assert held.time_zone == "Europe/Lisbon"
    assert held == whole
    assert shared.profiles == ()


async def test_a_bound_clear_leaves_whole_a_person_keeping_a_part_it_does_not_hold(
    tmp_path: Path,
) -> None:
    """ADR-0456 §7:1, its "any record of them" reaching a part from PI-b2 (ADR-0454 §2:1):
    a person every change of whom the bound store holds, but one of whose parts it does not
    hold by its score, is left whole and uncounted. A part's score is its change's as
    written, so only a row written otherwise tells the part's limb from the change's: here
    the part's score is moved in place to the entity's alone, the person's stored score
    with it, so the row still reads."""
    path = tmp_path / "person_model.db"
    store = _open(path)
    entitys = Score.of(
        Stamp(
            speaker="entity:a-provider",
            viewers=Viewers.named(("entity:a-provider",)),
            sureness=Sureness.NORMAL,
        )
    )
    try:
        written = await store.set_field(
            OWNER_PERSON_ID, ProfileField.NAME, "Sam", act=PANEL, score=OWNERS_STAMPS
        )
        assert written.kind is PersonModelWriteKind.WRITTEN
        with contextlib.closing(sqlite3.connect(path)) as raw, raw:
            raw.execute(
                "UPDATE fields SET score = ? WHERE person_id = ? AND field = ?",
                (entitys.model_dump_json(), OWNER_PERSON_ID, ProfileField.NAME.value),
            )
            moved = profile_score((ProfilePart(field=ProfileField.NAME, score=entitys),))
            raw.execute(
                "UPDATE persons SET score = ? WHERE id = ?",
                (moved.model_dump_json(), OWNER_PERSON_ID),
            )
        bound = store.bound(Sight.of_owners_act(None))
        model = await bound.read(OWNER_PERSON_ID)
        assert model is not None
        assert model.profile.name is None, "the premise: the part is not held"
        assert [one.new for one in model.changes] == ["Sam"], "the premise: its change is"
        before = await store.export()

        assert await bound.clear() == 0
        assert await store.export() == before
    finally:
        store.close()


async def test_no_seed_leaves_the_zone_empty_and_logs_nothing(tmp_path: Path) -> None:
    store = _open(tmp_path / "person_model.db", seed_time_zone=None)
    try:
        model = await _owner(store)
    finally:
        store.close()

    assert all(model.profile.value(field) is None for field in ProfileField)
    assert model.changes == ()


async def test_the_seed_is_written_once_when_the_store_is_first_created(tmp_path: Path) -> None:
    """A reopen with another seed, or after the owner changed the zone, changes nothing."""
    path = tmp_path / "person_model.db"
    first = _open(path, seed_time_zone="Europe/Lisbon")
    try:
        await first.set_field(
            OWNER_PERSON_ID,
            ProfileField.TIME_ZONE,
            None,
            act=PANEL,
            score=OWNERS_STAMPS,
        )
        before = await first.export()
    finally:
        first.close()

    again = _open(path, seed_time_zone="America/New_York")
    try:
        assert await again.export() == before
        assert (await _owner(again)).profile.time_zone is None
    finally:
        again.close()


@pytest.mark.parametrize("zone", ["Mars/Olympus_Mons", "../etc/passwd", "  "])
def test_a_seed_that_is_no_time_zone_is_refused_before_any_file(tmp_path: Path, zone: str) -> None:
    path = tmp_path / "person_model.db"

    with pytest.raises(ValueError, match="seed"):
        _open(path, seed_time_zone=zone)

    assert not path.exists()


async def test_a_creation_whose_clock_reading_fails_leaves_no_store(tmp_path: Path) -> None:
    """The owner and the schema are one step: a refused reading rolls both back."""
    path = tmp_path / "person_model.db"

    with pytest.raises(PersonModelStoreError, match="clock"):
        _open(path, now=lambda: datetime(2026, 10, 21, 9, 0))  # noqa: DTZ001 — the naive reading under test

    with contextlib.closing(sqlite3.connect(path)) as conn:
        assert conn.execute("SELECT count(*) FROM sqlite_master").fetchone()[0] == 0
    store = _open(path, seed_time_zone="Europe/Lisbon")
    try:
        assert (await _owner(store)).profile.time_zone == "Europe/Lisbon"
    finally:
        store.close()


async def test_a_cleared_store_holds_no_one_after_a_reopen(tmp_path: Path) -> None:
    """§10:5's clear erases the owner, and the seed is the store's first creation alone."""
    path = tmp_path / "person_model.db"
    first = _open(path, seed_time_zone="Europe/Lisbon")
    try:
        await first.clear()
    finally:
        first.close()

    again = _open(path, seed_time_zone="Europe/Lisbon")
    try:
        assert await again.read(OWNER_PERSON_ID) is None
        assert (await again.export()).model_dump() == type(await again.export())().model_dump()
    finally:
        again.close()


# --- persistence -------------------------------------------------------------------


async def test_the_file_is_owner_only(tmp_path: Path) -> None:
    path = tmp_path / "person_model.db"
    journal = tmp_path / "person_model.db-journal"
    journal.write_bytes(b"")
    journal.chmod(0o644)

    store = _open(path)
    try:
        await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
    finally:
        store.close()

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    with contextlib.suppress(FileNotFoundError):
        assert stat.S_IMODE(journal.stat().st_mode) == 0o600


async def test_everything_survives_a_reopen(tmp_path: Path) -> None:
    path = tmp_path / "person_model.db"
    first = _open(path, seed_time_zone="Europe/Lisbon")
    try:
        await first.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            "Robin Vale",
            act=PANEL,
            score=OWNERS_STAMPS,
        )
        pinned = await first.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        assert pinned.record_id is not None
        await first.remove_pin(OWNER_PERSON_ID, pinned.record_id)
        await first.add_style_mark(OWNER_PERSON_ID, OTHER_MEMORY, score=OWNERS_STAMPS)
        dismissed = await first.record_suggestion(
            OWNER_PERSON_ID,
            pin_suggestion(OTHER_MEMORY),
            score=OWNERS_STAMPS,
        )
        assert dismissed.record_id is not None
        await first.dismiss_suggestion(OWNER_PERSON_ID, dismissed.record_id)
        await first.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.ADDRESS, "Robin"),
            score=OWNERS_STAMPS,
        )
        before = await first.export()
        model = await _owner(first)
    finally:
        first.close()

    again = _open(path)
    try:
        assert await again.export() == before
        assert await _owner(again) == model
        # What the reopened store holds still decides: the dismissed one stops another.
        stopped = await again.record_suggestion(
            OWNER_PERSON_ID,
            pin_suggestion(OTHER_MEMORY),
            score=OWNERS_STAMPS,
        )
        assert stopped.kind is PersonModelWriteKind.UNCHANGED
    finally:
        again.close()


async def test_two_handles_on_one_file_share_one_store(tmp_path: Path) -> None:
    path = tmp_path / "person_model.db"
    one = _open(path)
    other = _open(path)
    try:
        first = await one.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        again = await other.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        recorded = await other.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.ADDRESS, "Robin"),
            score=OWNERS_STAMPS,
        )
        await one.set_field(
            OWNER_PERSON_ID,
            ProfileField.ADDRESS,
            "Robin",
            act=PANEL,
            score=OWNERS_STAMPS,
        )

        assert first.kind is PersonModelWriteKind.WRITTEN
        assert (again.kind, again.record_id) == (PersonModelWriteKind.UNCHANGED, first.record_id)
        assert recorded.record_id is not None
        assert (await _owner(other)).suggestions == ()
    finally:
        one.close()
        other.close()


@pytest.mark.parametrize("version", [0, PERSON_MODEL_SCHEMA_VERSION + 1, 7])
async def test_a_file_of_another_schema_is_refused_untouched(tmp_path: Path, version: int) -> None:
    path = tmp_path / "person_model.db"
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute("CREATE TABLE persons(id TEXT PRIMARY KEY)")
        conn.execute(f"PRAGMA user_version = {version}")
        conn.commit()

    with pytest.raises(PersonModelStoreError, match=f"schema version {version}"):
        _open(path)

    with contextlib.closing(sqlite3.connect(path)) as conn:
        tables = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert tables == {"persons"}
        assert conn.execute("SELECT count(*) FROM persons").fetchone()[0] == 0
        assert conn.execute("PRAGMA user_version").fetchone()[0] == version


@pytest.mark.parametrize("version", [1, PERSON_MODEL_SCHEMA_VERSION + 1, 7])
def test_a_labelled_file_with_no_tables_is_refused_untouched(tmp_path: Path, version: int) -> None:
    """ADR-0326 §5:3: a newer label is refused whether or not the file holds a table."""
    path = tmp_path / "person_model.db"
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute(f"PRAGMA user_version = {version}")
        conn.commit()

    with pytest.raises(PersonModelStoreError, match=f"schema version {version}"):
        _open(path)

    with contextlib.closing(sqlite3.connect(path)) as conn:
        assert conn.execute("SELECT count(*) FROM sqlite_master").fetchone()[0] == 0
        assert conn.execute("PRAGMA user_version").fetchone()[0] == version


async def test_accepting_a_suggestion_validates_it_against_the_bound_held_now(
    tmp_path: Path,
) -> None:
    """§3:2: a value recorded under a wider bound is refused at acceptance, nothing written."""
    path = tmp_path / "person_model.db"
    first = _open(path)
    try:
        recorded = await first.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.NAME, "Robin Vale"),
            score=OWNERS_STAMPS,
        )
        assert recorded.record_id is not None
    finally:
        first.close()

    tighter = SqlitePersonModelStore(path=path, field_chars=5, now=ticking(_CREATED))
    try:
        before = await tighter.export()

        refused = await tighter.accept_suggestion(
            OWNER_PERSON_ID, recorded.record_id, by=OWNER_PERSON_ID, score=OWNERS_STAMPS
        )

        assert refused.kind is PersonModelWriteKind.REFUSED
        assert refused.refusal is PersonModelRefusal.INVALID_VALUE
        assert refused.reason
        assert await tighter.export() == before
        assert [one.id for one in (await _owner(tighter)).suggestions] == [recorded.record_id]
    finally:
        tighter.close()


def test_a_new_store_writes_its_schema_version(tmp_path: Path) -> None:
    path = tmp_path / "person_model.db"
    _open(path).close()

    with contextlib.closing(sqlite3.connect(path)) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == PERSON_MODEL_SCHEMA_VERSION == 5


def test_a_path_that_cannot_be_opened_is_the_seams_error(tmp_path: Path) -> None:
    with pytest.raises(PersonModelStoreError):
        _open(str(tmp_path / "bad\0name.db"))
    with pytest.raises(PersonModelStoreError):
        _open(tmp_path / "missing" / "person_model.db")


@pytest.mark.parametrize("field_chars", [0, -1, True, 1.5, "200"], ids=repr)
def test_a_bound_below_one_is_refused(tmp_path: Path, field_chars: object) -> None:
    with pytest.raises(ValueError, match="field_chars"):
        SqlitePersonModelStore(path=tmp_path / "person_model.db", field_chars=field_chars)  # type: ignore[arg-type]


async def test_a_closed_backend_is_the_seams_error() -> None:
    store = SqlitePersonModelStore(path=":memory:", field_chars=_FIELD_CHARS_DEFAULT)
    store.close()

    with pytest.raises(PersonModelStoreError):
        await store.read(OWNER_PERSON_ID)
    with pytest.raises(PersonModelStoreError):
        await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
    with pytest.raises(PersonModelStoreError):
        await store.export()


#: A valid score, as JSON text, bound as ``:score`` into the rows below that are corrupt in
#: another column.
_SCORE_JSON: Final = OWNERS_STAMPS.model_dump_json()


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE persons SET role = 'stranger'",
        "INSERT INTO fields(person_id, field, value, score) "
        "VALUES ('person:owner', 'pronouns', 'x', :score)",
        "INSERT INTO pins(id, person_id, memory_id, pinned_at, act, score) "
        "VALUES ('pin:x', 'person:owner', 'm', 'not-an-instant', '{\"how\": \"panel\"}', "
        ":score)",
        "INSERT INTO marks(id, person_id, memory_id, marked_at, score) "
        "VALUES ('mark:x', 'person:owner', 'm', '2026-10-21T09:00:00', :score)",
        "INSERT INTO suggestions(id, person_id, kind, proposed, recorded_at, state, score) "
        "VALUES ('suggestion:x', 'person:owner', 'pin', 'not json', "
        "'2026-10-21T09:00:00+00:00', 'pending', :score)",
        # ADR-0417 §6:1: a score that does not read as one is corrupt, never anyone's.
        "INSERT INTO marks(id, person_id, memory_id, marked_at, score) "
        "VALUES ('mark:x', 'person:owner', 'm', '2026-10-21T09:00:00+00:00', '\"owner\"')",
        "INSERT INTO changes(person_id, field, old, new, at, act, suggestion_id, score) "
        "VALUES ('person:owner', 'name', NULL, 'x', '2026-10-21T09:00:00+00:00', "
        '\'{"how": "panel", "by": "person:owner"}\', NULL, \'{"stamps": []}\')',
        "INSERT INTO fields(person_id, field, value, score) "
        "VALUES ('person:owner', 'name', 'x', '\"owner\"')",
        # ADR-0419 §2:4: a profile whose score is not its parts' with the hub's stamp.
        "UPDATE persons SET score = :score",
    ],
    ids=[
        "unknown-role",
        "unknown-field",
        "pin-instant",
        "naive-mark",
        "suggestion-json",
        "mark-with-no-score-it-reads",
        "change-with-an-empty-score",
        "part-with-no-score-it-reads",
        "profile-whose-score-is-not-its-parts",
    ],
)
async def test_a_corrupt_row_is_the_seams_error(tmp_path: Path, statement: str) -> None:
    path = tmp_path / "person_model.db"
    _open(path).close()
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute(statement, {"score": _SCORE_JSON})
        conn.commit()

    store = _open(path)
    try:
        with pytest.raises(PersonModelStoreError, match="corrupt"):
            await store.export()
    finally:
        store.close()


#: A person other than the owner, whom ADR-0417 §10:1 and §10:2 keep out of a stored stamp.
_SAM: Final = "person:sam"

#: Scores that read as scores but hold a stamp §10 refuses: Sam speaking. Sam among the
#: viewers of the owner's stamp is a score a write may carry from ADR-0429's lane PN (its
#: §5:1). Each is written as JSON text, round the write path.
_FORBIDDEN_SCORES: Final = {
    "a-forbidden-speaker": Score.of(
        Stamp(speaker=_SAM, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
    ),
}

_FORBIDDEN_PIN: Final = (
    "INSERT INTO pins(id, person_id, memory_id, pinned_at, act, score) "
    "VALUES ('pin:x', 'person:owner', 'm', '2026-10-21T09:00:00+00:00', "
    '\'{"how": "panel", "by": "person:owner"}\', :score)'
)


def _forbidden_pin(path: Path, score: Score) -> None:
    """Write a pin whose score holds a stamp §10 refuses, straight into the file."""
    _open(path).close()
    with contextlib.closing(sqlite3.connect(path)) as conn:
        conn.execute(_FORBIDDEN_PIN, {"score": score.model_dump_json()})
        conn.commit()


def _pin_row(path: Path) -> tuple[object, ...]:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        row = conn.execute("SELECT removed_at, score FROM pins WHERE id = 'pin:x'").fetchone()
    assert row is not None
    return tuple(row)


@pytest.mark.parametrize("score", _FORBIDDEN_SCORES.values(), ids=_FORBIDDEN_SCORES.keys())
async def test_a_stored_score_holding_a_forbidden_stamp_is_a_corrupt_row(
    tmp_path: Path, score: Score
) -> None:
    """ADR-0417 §10:1, §10:2: a stored score is judged on read as a write judges it.

    A score that reads as one but names a person other than the owner, as its speaker or
    among a stamp's viewers, is refused as a corrupt row, never read as anyone's.
    """
    path = tmp_path / "person_model.db"
    _forbidden_pin(path, score)

    store = _open(path)
    try:
        with pytest.raises(PersonModelStoreError, match="corrupt"):
            await store.export()
        with pytest.raises(PersonModelStoreError, match="corrupt"):
            await store.read(OWNER_PERSON_ID)
    finally:
        store.close()


@pytest.mark.parametrize("score", _FORBIDDEN_SCORES.values(), ids=_FORBIDDEN_SCORES.keys())
async def test_a_mutation_over_a_forbidden_stored_score_rolls_back(
    tmp_path: Path, score: Score
) -> None:
    """§10:2: removing such a pin with the owner's score is refused, nothing written.

    The removal takes the pin's score together with its own (ADR-0417 §4:5), so the row's
    score is read first and refused there; the transaction rolls back, and neither the
    removal nor the forbidden score is committed again.
    """
    path = tmp_path / "person_model.db"
    _forbidden_pin(path, score)
    before = _pin_row(path)

    store = _open(path)
    try:
        with pytest.raises(PersonModelStoreError, match="corrupt"):
            await store.remove_pin(OWNER_PERSON_ID, "pin:x", score=OWNERS_STAMPS)
    finally:
        store.close()

    assert before == (None, score.model_dump_json())
    assert _pin_row(path) == before


async def test_a_zone_lookup_that_raises_oserror_is_an_invalid_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§3:2, #3367: a lookup the file system refuses (ENAMETOOLONG) is no zone.

    The `OSError` is injected, since whether a given name raises it is the file
    system's to decide (its ``NAME_MAX``); the case below holds real names.
    """

    def refused_by_the_file_system(key: str) -> None:
        raise OSError(errno.ENAMETOOLONG, "File name too long", key)

    store = _open(tmp_path / "person_model.db")
    try:
        before = await store.export()
        monkeypatch.setattr(
            "ai_assistant.memory.person_model_store.ZoneInfo", refused_by_the_file_system
        )

        written = await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.TIME_ZONE,
            "Europe/Lisbon",
            act=PANEL,
            score=OWNERS_STAMPS,
        )
        suggested = await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.TIME_ZONE, "Europe/Lisbon"),
            score=OWNERS_STAMPS,
        )

        assert written.refusal is PersonModelRefusal.INVALID_VALUE
        assert suggested.refusal is PersonModelRefusal.INVALID_VALUE
        assert await store.export() == before
    finally:
        store.close()
    with pytest.raises(ValueError, match="seed"):
        _open(tmp_path / "seeded.db", seed_time_zone="Europe/Lisbon")


@pytest.mark.parametrize(
    "zone", ["é" * 200, "a" * 200], ids=["400-bytes-over-255", "200-bytes-under-255"]
)
async def test_a_long_zone_name_is_an_invalid_value(tmp_path: Path, zone: str) -> None:
    """§3:2: refused as a value whichever exception the platform's lookup raises for it.

    Both names are within the binding's 200-character bound, so both reach the lookup.
    Under a 255-byte ``NAME_MAX`` the 400-byte name is refused there as ENAMETOOLONG
    and the 200-byte one as an unknown zone; the `OSError` branch itself is held,
    on any file system, by the injected case above.
    """
    store = _open(tmp_path / "person_model.db")
    try:
        before = await store.export()

        written = await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.TIME_ZONE,
            zone,
            act=PANEL,
            score=OWNERS_STAMPS,
        )
        suggested = await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.TIME_ZONE, zone),
            score=OWNERS_STAMPS,
        )

        assert written.refusal is PersonModelRefusal.INVALID_VALUE
        assert suggested.refusal is PersonModelRefusal.INVALID_VALUE
        assert await store.export() == before
    finally:
        store.close()
    with pytest.raises(ValueError, match="seed"):
        _open(tmp_path / "seeded.db", seed_time_zone=zone)


async def test_a_write_that_fails_after_its_first_statements_leaves_nothing(
    tmp_path: Path,
) -> None:
    """§10:2's one step: the acceptance and the change-log entry roll back with the field."""
    path = tmp_path / "person_model.db"
    store = _open(path)
    try:
        await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.ADDRESS, "Robin"),
            score=OWNERS_STAMPS,
        )
        before = await store.export()
        with contextlib.closing(sqlite3.connect(path)) as conn:
            conn.execute(
                "CREATE TRIGGER refuse_fields BEFORE INSERT ON fields "
                "BEGIN SELECT RAISE(ABORT, 'the disk refused the field'); END"
            )
            conn.commit()

        with pytest.raises(PersonModelStoreError, match="refused the field"):
            await store.set_field(
                OWNER_PERSON_ID,
                ProfileField.ADDRESS,
                "Robin",
                act=PANEL,
                score=OWNERS_STAMPS,
            )

        assert await store.export() == before
        with contextlib.closing(sqlite3.connect(path)) as conn:
            conn.execute("DROP TRIGGER refuse_fields")
            conn.commit()
        retried = await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.ADDRESS,
            "Robin",
            act=PANEL,
            score=OWNERS_STAMPS,
        )
        assert retried.kind is PersonModelWriteKind.WRITTEN
        model = await _owner(store)
        assert model.profile.address == "Robin"
        assert len(model.changes) == 1
        assert model.suggestions == ()
    finally:
        store.close()


async def test_the_change_log_is_append_only_on_disk(tmp_path: Path) -> None:
    """§3:5: an entry is neither rewritten nor removed while its person is held."""
    path = tmp_path / "person_model.db"
    store = _open(path)
    try:
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            "Robin Vale",
            act=PANEL,
            score=OWNERS_STAMPS,
        )
    finally:
        store.close()

    with contextlib.closing(sqlite3.connect(path)) as conn:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("UPDATE changes SET new = 'someone else'")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("DELETE FROM changes")


# --- arguments and ids ---------------------------------------------------------------


@pytest.mark.parametrize(
    "call",
    [
        lambda s: s.set_field(
            OWNER_PERSON_ID,
            "name",
            "Robin",
            act=PANEL,
            score=OWNERS_STAMPS,
        ),
        lambda s: s.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            7,
            act=PANEL,
            score=OWNERS_STAMPS,
        ),
        lambda s: s.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            "Robin",
            act="panel",
            score=OWNERS_STAMPS,
        ),
        lambda s: s.add_pin(OWNER_PERSON_ID, "memory:\ud800", act=PANEL, score=OWNERS_STAMPS),
        lambda s: s.record_suggestion(
            OWNER_PERSON_ID,
            "a suggestion",
            score=OWNERS_STAMPS,
        ),
        lambda s: s.accept_suggestion(OWNER_PERSON_ID, "suggestion:1", by=" ", score=OWNERS_STAMPS),
    ],
    ids=[
        "field-not-a-field",
        "value-not-text",
        "act-not-an-act",
        "surrogate-id",
        "not-a-proposal",
        "blank-by",
    ],
)
async def test_a_malformed_argument_is_a_value_error_before_any_read(
    tmp_path: Path, call: Callable[[SqlitePersonModelStore], object]
) -> None:
    store = _open(tmp_path / "person_model.db")
    try:
        before = await store.export()
        store.close()  # anything that reached the backend would now fail otherwise

        with pytest.raises(ValueError):  # noqa: PT011 — each argument's own message
            await call(store)  # type: ignore[misc]  # each call is a coroutine

    finally:
        store.close()
    assert before.persons


@pytest.mark.parametrize(
    "call",
    [
        lambda s: s.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            "Robin",
            act=PANEL.model_copy(update={"by": ""}),
            score=OWNERS_STAMPS,
        ),
        lambda s: s.add_pin(
            OWNER_PERSON_ID,
            MEMORY,
            act=PANEL.model_copy(update={"how": PersonActHow.SEED}),
            score=OWNERS_STAMPS,
        ),
        lambda s: s.record_suggestion(
            OWNER_PERSON_ID,
            pin_suggestion(MEMORY).model_copy(update={"episode_id": ""}),
            score=OWNERS_STAMPS,
        ),
        lambda s: s.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.NAME, "Robin").model_copy(update={"part": None}),
            score=OWNERS_STAMPS,
        ),
    ],
    ids=["blank-by", "seed-act-naming-a-person", "blank-episode", "field-without-its-part"],
)
async def test_a_model_that_skipped_its_validation_is_refused_before_any_write(
    tmp_path: Path, call: Callable[[SqlitePersonModelStore], object]
) -> None:
    """An instance copied past validation is a ``ValueError``; the model stays readable."""
    store = _open(tmp_path / "person_model.db")
    try:
        before = await store.export()

        with pytest.raises(ValueError, match="not a valid"):
            await call(store)  # type: ignore[misc]  # each call is a coroutine

        assert await store.export() == before
        assert await store.read(OWNER_PERSON_ID) is not None
    finally:
        store.close()


class _Minting:
    """A ``new_id`` that mints ``fixed`` first, then fresh ids."""

    def __init__(self, *fixed: str) -> None:
        self.fixed = list(fixed)
        self.minted = 0

    def __call__(self, kind: str) -> str:
        if self.fixed:
            return self.fixed.pop(0)
        self.minted += 1
        return f"{kind}:fresh-{self.minted}"


async def test_an_id_a_held_record_carries_is_minted_again(tmp_path: Path) -> None:
    """No two records answer to one id, across pins, marks and suggestions."""
    minting = _Minting("record:one", "record:one", "record:one")
    store = _open(tmp_path / "person_model.db", new_id=minting)
    try:
        pinned = await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        marked = await store.add_style_mark(OWNER_PERSON_ID, OTHER_MEMORY, score=OWNERS_STAMPS)
        suggested = await store.record_suggestion(
            OWNER_PERSON_ID,
            pin_suggestion(OTHER_MEMORY),
            score=OWNERS_STAMPS,
        )
    finally:
        store.close()

    assert pinned.record_id == "record:one"
    assert marked.record_id == "mark:fresh-1"
    assert suggested.record_id == "suggestion:fresh-2"


async def test_a_factory_that_keeps_minting_a_held_id_fails_the_write_untouched(
    tmp_path: Path,
) -> None:
    store = _open(tmp_path / "person_model.db", new_id=lambda _kind: "record:one")
    try:
        await store.add_pin(OWNER_PERSON_ID, MEMORY, act=PANEL, score=OWNERS_STAMPS)
        before = await store.export()

        with pytest.raises(PersonModelStoreError, match="minted"):
            await store.add_pin(OWNER_PERSON_ID, OTHER_MEMORY, act=PANEL, score=OWNERS_STAMPS)
        with pytest.raises(PersonModelStoreError, match="minted"):
            await store.add_style_mark(OWNER_PERSON_ID, MEMORY, score=OWNERS_STAMPS)

        assert await store.export() == before
    finally:
        store.close()


async def test_a_cancelled_call_keeps_the_connection_until_its_worker_is_done(
    tmp_path: Path,
) -> None:
    entered = threading.Event()
    release = threading.Event()
    minted = iter(["mark:slow", "mark:second"])

    def slow_id(_kind: str) -> str:
        attempt = next(minted)
        if attempt == "mark:slow":
            entered.set()
            release.wait(timeout=5)
        return attempt

    store = _open(tmp_path / "person_model.db", new_id=slow_id)
    try:
        first = asyncio.create_task(
            store.add_style_mark(OWNER_PERSON_ID, MEMORY, score=OWNERS_STAMPS)
        )
        await asyncio.to_thread(entered.wait, 5)
        first.cancel()
        second = asyncio.create_task(
            store.add_style_mark(OWNER_PERSON_ID, OTHER_MEMORY, score=OWNERS_STAMPS)
        )
        await asyncio.sleep(0.05)
        assert not second.done()  # the lock is still held for the running worker

        release.set()
        with pytest.raises(asyncio.CancelledError):
            await first
        assert (await second).record_id == "mark:second"
        marks = [one.id for one in (await store.export()).style_marks]
        assert marks == ["mark:slow", "mark:second"]
    finally:
        release.set()
        store.close()


# --- the profile's fold (ADR-0407 §5:2, #3924) -------------------------------------

_OWNER_NORMAL: Final = (OWNERS_SAY, Sureness.NORMAL)
_ANYONE: Final = (Say.a_stranger(), Sureness.NONE)


@pytest.mark.parametrize(
    ("name", "language", "expected"),
    [
        pytest.param(
            _OWNER_NORMAL,
            _ANYONE,
            (Say.owner_with_a_stranger(), Sureness.NORMAL),
            id="owner-beside-anyone",
        ),
        pytest.param(
            _OWNER_NORMAL,
            (OWNERS_SAY, Sureness.WEAK),
            (OWNERS_SAY, Sureness.WEAK),
            id="owner-twice",
        ),
        pytest.param(_ANYONE, _ANYONE, _ANYONE, id="anyone-only"),
    ],
)
async def test_the_profile_takes_its_fields_by_the_one_fold(
    tmp_path: Path,
    name: tuple[Say, Sureness],
    language: tuple[Say, Sureness],
    expected: tuple[Say, Sureness],
) -> None:
    """ADR-0407 §5:2 through ADR-0400 §2:2: a field holding anyone's voice alone adds the
    stranger and lowers no level; between fields naming the owner the lower level holds;
    fields holding anyone's voice alone give a stranger at none."""
    store = _open(tmp_path / "person_model.db")
    try:
        for field, (say, level) in ((ProfileField.NAME, name), (ProfileField.LANGUAGE, language)):
            await store.set_field(
                OWNER_PERSON_ID,
                field,
                "Robin" if field is ProfileField.NAME else "English",
                act=PANEL,
                score=converted_score(say, level, OWNERS_SCORE),
            )
        profile = (await _owner(store)).profile
    finally:
        store.close()

    assert (profile.say, profile.level) == expected


async def test_an_accepted_suggestion_in_anyones_voice_leaves_the_owners_level(
    tmp_path: Path,
) -> None:
    """#3924's case: a suggestion a producer wrote from a source, in anyone's voice at none,
    accepted beside the owner's field at normal, gives the profile the owner and a stranger
    at normal, never none (ADR-0407 §5:2, ADR-0395 §3:6)."""
    store = _open(tmp_path / "person_model.db")
    try:
        await store.set_field(
            OWNER_PERSON_ID,
            ProfileField.NAME,
            "Robin",
            act=PANEL,
            score=converted_score(OWNERS_SAY, Sureness.NORMAL, OWNERS_SCORE),
        )
        recorded = await store.record_suggestion(
            OWNER_PERSON_ID,
            field_suggestion(ProfileField.LANGUAGE, "Português"),
            score=converted_score(Say.a_stranger(), Sureness.NONE, OWNERS_SCORE),
        )
        assert recorded.record_id is not None
        await store.accept_suggestion(
            OWNER_PERSON_ID, recorded.record_id, by=OWNER_PERSON_ID, score=OWNERS_STAMPS
        )
        model = await _owner(store)
    finally:
        store.close()

    assert [(one.say, one.level) for one in model.changes] == [
        (OWNERS_SAY, Sureness.NORMAL),
        (Say.a_stranger(), Sureness.NONE),
    ]
    assert (model.profile.say, model.profile.level) == (
        Say.owner_with_a_stranger(),
        Sureness.NORMAL,
    )
