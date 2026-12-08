"""ADR-0326 §4:2's test, for ADR-0418 §7:5: the plan store's step from 28 to 29.

At 28 an approval request stored whom it is for as ``person``, and its answer, an
``ApprovalTap``, the tapper's ``person`` and ``level`` (ADR-0377 §4:1); from 29 a request
stores its ``addressees`` (§7:1), its ``person`` derived from them and stored by no record
(ADR-0441 §3:1), and a tap its ``speaker`` and ``sureness`` (§7:2). The open rewrites each
request's stored JSON (``_record_addressees`` and ``_addressed_request`` in
``ai_assistant.planning.sqlite_store``): its person becomes that person as its addressees,
and its answer's person and level a speaker and a sureness by ADR-0417 §2:3, a tap naming no
one, or a person at none or at no recorded level, becoming Unknown, and ``strong`` read as
``normal``; the promoted ``person`` column is the derived person, which it already held;
every other byte's value is kept (ADR-0326 §4:4).

**The file the previous release wrote.** ``tests/planning/legacy/plans-before-addressees.db``
was written by the build at ``c619311b8``, this step's base, at its label 28, through its own
``SqlitePlanStore`` and never by hand-built SQL; beside it, ``plans-before-addressees.json``
is that build's export of it, written by that code too. It holds seventeen requests, each with
its ``request_approval`` effect record, a ticket's spending call and a stop record: requests
pending, approved, denied, expired, with a ticket used, with a ticket void, with its outcome
pushed, with a card and its token, and one for a person other than the owner, each answered
one as the base's two tap surfaces write an answer, by the request's person at normal; and
eight more answered by every other tapper the base's ``ApprovalTap`` admits, which no surface
of the base writes: the owner at weak, at strong, at none and at no recorded level, no one at
no recorded level and at none, another person at normal, and an entity at weak.

**What the base's surfaces write converts to no Unknown.** Both tap surfaces of the base, the
line's card (``TelegramCards.tap``) and the panel (``tap_on_approval_panel``), write an answer
only from a tapper identified as the request's person (ADR-0377 §3:5) and, on a request a tap
can still answer, at ``normal`` or above (§3:1 as ADR-0413 §4:8 replaces it); a link reads at
most ``normal`` (``_MOST_SURENESS``). So every answer they write names the request's person at
``normal``, which the step carries as that person at ``normal``; only a tap the store was
handed in another form, by no surface, becomes Unknown.

A request or an answer not as the previous release wrote it is refused as damage, and the open
rolled back, the label and every row as they were (§4:3, §5:1).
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
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    ApprovalRequestState,
    Speaker,
    Sureness,
)
from ai_assistant.planning import SqlitePlanStore

pytestmark = pytest.mark.integration

_NOW: Final = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)

_LEGACY: Final = Path(__file__).parent / "legacy"
_FIXTURE: Final = _LEGACY / "plans-before-addressees.db"
_READ_BACK: Final = _LEGACY / "plans-before-addressees.json"

#: The labels, restated rather than imported: a step taken without this test noticing is
#: the drift worth failing on.
_BEFORE: Final = "28"
# The label the open leaves: 29 is this step's, and ADR-0420 §6:12's step, which changes no
# request, takes the file on to 30.
_AFTER: Final = "30"

#: The commit whose code wrote the file, as its export records it.
_WRITTEN_BY: Final = "c619311b8"

_GUEST: Final = "person:guest"

#: Each request the base file holds: whom it is for, and its answer's speaker and sureness
#: as the step carries them, or ``None`` for a request no tap answered.
_CARRIED: Final[dict[str, tuple[str, tuple[Speaker, Sureness | None] | None]]] = {
    "q-pending": (OWNER_PERSON_ID, None),
    "q-approved": (OWNER_PERSON_ID, (OWNER_PERSON_ID, Sureness.NORMAL)),
    "q-denied": (OWNER_PERSON_ID, (OWNER_PERSON_ID, Sureness.NORMAL)),
    "q-expired": (OWNER_PERSON_ID, None),
    "q-used": (OWNER_PERSON_ID, (OWNER_PERSON_ID, Sureness.NORMAL)),
    "q-void": (OWNER_PERSON_ID, (OWNER_PERSON_ID, Sureness.NORMAL)),
    "q-pushed": (OWNER_PERSON_ID, (OWNER_PERSON_ID, Sureness.NORMAL)),
    "q-carded": (OWNER_PERSON_ID, None),
    "q-guest": (_GUEST, (_GUEST, Sureness.NORMAL)),
    "q-tap-weak": (OWNER_PERSON_ID, (OWNER_PERSON_ID, Sureness.WEAK)),
    "q-tap-strong": (OWNER_PERSON_ID, (OWNER_PERSON_ID, Sureness.NORMAL)),
    "q-tap-none": (OWNER_PERSON_ID, (UNKNOWN, None)),
    "q-tap-unrecorded": (OWNER_PERSON_ID, (UNKNOWN, None)),
    "q-tap-no-one": (OWNER_PERSON_ID, (UNKNOWN, None)),
    "q-tap-no-one-none": (OWNER_PERSON_ID, (UNKNOWN, None)),
    "q-tap-other": (OWNER_PERSON_ID, (_GUEST, Sureness.NORMAL)),
    "q-tap-entity": (OWNER_PERSON_ID, ("entity:courier", Sureness.WEAK)),
}

#: The requests answered as the base's two surfaces write an answer: by the request's
#: person, at normal.
_AS_THE_SURFACES_WRITE: Final = (
    "q-approved",
    "q-denied",
    "q-used",
    "q-void",
    "q-pushed",
    "q-guest",
)


def _label(path: Path) -> str:
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (value,) = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return str(value)


def _dump(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every table's rows, read out of band and in a fixed order."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        tables = [
            str(name)
            for (name,) in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
            )
        ]
        return {
            table: sorted(conn.execute(f"SELECT * FROM {table}").fetchall(), key=repr)  # noqa: S608 — names read from the file's own catalogue
            for table in tables
        }


def _requests(path: Path) -> dict[str, tuple[str, dict[str, Any]]]:
    """Each request's ``person`` column and its stored JSON, decoded, by id."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        return {
            str(request_id): (str(person), json.loads(data))
            for request_id, person, data in conn.execute(
                "SELECT id, person, data FROM approval_requests"
            )
        }


def _others(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every table but the requests' and ``meta``, which the step rewrites."""
    return {
        table: rows
        for table, rows in _dump(path).items()
        if table not in {"approval_requests", "meta"}
    }


def _carried(old: dict[str, Any]) -> dict[str, Any]:
    """One stored request as §7:5's step leaves it, restated from its old JSON."""
    held = {key: value for key, value in old.items() if key != "person"}
    held["addressees"] = [old["person"]]
    answer = old.get("answer")
    if isinstance(answer, dict):
        tapper, level = answer.get("person"), answer.get("level")
        spoken = {key: value for key, value in answer.items() if key not in {"person", "level"}}
        if tapper is None or level in {None, "none"}:
            spoken |= {"speaker": "unknown", "sureness": None}
        else:
            spoken |= {"speaker": tapper, "sureness": "normal" if level == "strong" else level}
        held["answer"] = spoken
    return held


@pytest.fixture
def copied(tmp_path: Path) -> Path:
    """A copy of the base's file, opened by this build and never in place (§4:2)."""
    path = tmp_path / "plans.db"
    shutil.copyfile(_FIXTURE, path)
    path.chmod(0o600)
    return path


def test_the_file_holds_the_previous_releases_shape(copied: Path) -> None:
    """At 28, written by the base, each request holding its person and no addressees,
    each answer its tapper's person and level, as that release wrote them."""
    document = json.loads(_READ_BACK.read_text())

    assert document["written_by"] == _WRITTEN_BY
    assert document["export"]["schema_version"] == 37
    assert _label(copied) == _BEFORE
    requests = _requests(copied)
    assert set(requests) == set(_CARRIED)
    for request_id, (person, data) in requests.items():
        assert "addressees" not in data
        assert person == data["person"] == _CARRIED[request_id][0]
        answer = data["answer"]
        assert (answer is None) == (_CARRIED[request_id][1] is None)
        if answer is not None:
            assert {"person", "level"} <= set(answer)
            assert "speaker" not in answer
    for request_id in _AS_THE_SURFACES_WRITE:
        answer = requests[request_id][1]["answer"]
        assert (answer["person"], answer["level"]) == (requests[request_id][0], "normal")


def test_every_request_is_carried_to_its_addressees_and_kept_otherwise(copied: Path) -> None:
    """ADR-0418 §7:5, ADR-0326 §4:4: at 29, each request has its person as its addressees,
    each answer its tapper as a speaker and a sureness, and nothing else changes."""
    before_requests = _requests(copied)
    before_others = _others(copied)

    SqlitePlanStore(path=copied, now=lambda: _NOW).close()

    assert _label(copied) == _AFTER
    after = _requests(copied)
    assert set(after) == set(before_requests)
    for request_id, (person, data) in after.items():
        old_person, old = before_requests[request_id]
        assert data == _carried(old)
        assert data["addressees"] == [old["person"]]
        assert "person" not in data
        # The promoted column is the derived person, the one it held.
        assert person == old_person
    assert _others(copied) == before_others


async def test_each_request_reads_back_with_its_addressees_and_its_speaker(
    copied: Path,
) -> None:
    """Through the store: the derived person is the first addressee, and each answer's
    speaker and sureness are §7:5's, by every read (§7:1, §7:2; ADR-0441 §3:1)."""
    store = SqlitePlanStore(path=copied, now=lambda: _NOW)
    try:
        held = {one.id: one for one in await store.approval_requests(list(_CARRIED))}
        owners = await store.person_approval_requests(OWNER_PERSON_ID, list(ApprovalRequestState))
        guests = await store.person_approval_requests(_GUEST, list(ApprovalRequestState))
        by_token = await store.approval_request_by_token("tok-carded")
    finally:
        store.close()

    assert set(held) == set(_CARRIED)
    for request_id, (person, tapped) in _CARRIED.items():
        request = held[request_id]
        assert request.addressees == (person,)
        assert request.person == person
        if tapped is None:
            assert request.answer is None
        else:
            assert request.answer is not None
            assert (request.answer.speaker, request.answer.sureness) == tapped
    assert {one.id for one in owners} == {
        one for one, (person, _) in _CARRIED.items() if person == OWNER_PERSON_ID
    }
    assert [one.id for one in guests] == ["q-guest"]
    assert by_token is not None
    assert by_token.id == "q-carded"


def test_no_answer_the_bases_surfaces_write_becomes_unknown(copied: Path) -> None:
    """An answer by the request's person at normal, the one form both of the base's tap
    surfaces write, is carried as that person at normal: no such answer is Unknown's."""
    SqlitePlanStore(path=copied, now=lambda: _NOW).close()

    after = _requests(copied)
    for request_id in _AS_THE_SURFACES_WRITE:
        person, data = after[request_id]
        assert (data["answer"]["speaker"], data["answer"]["sureness"]) == (person, "normal")


async def test_the_export_is_the_bases_carried(copied: Path) -> None:
    """The base's export, carried as the step carries each request, at the label 39: every
    other member reads back as the base exported it."""
    base = json.loads(_READ_BACK.read_text())["export"]
    store = SqlitePlanStore(path=copied, now=lambda: _NOW)
    try:
        exported = (await store.export()).model_dump(mode="json")
    finally:
        store.close()

    assert exported["schema_version"] == 39
    assert exported["approval_requests"] == [_carried(one) for one in base["approval_requests"]]
    for member in set(base) - {"schema_version", "approval_requests", "exported_at"}:
        assert exported[member] == base[member], member


def test_the_step_is_taken_once(copied: Path) -> None:
    """A second open at 30 rewrites nothing."""
    SqlitePlanStore(path=copied, now=lambda: _NOW).close()
    first = _dump(copied)

    SqlitePlanStore(path=copied, now=lambda: _NOW).close()

    assert _dump(copied) == first


def _tampered(path: Path, request_id: str, change: dict[str, Any], *, column: str | None) -> None:
    """Rewrite one stored request out of band: its JSON updated by ``change``, where a value
    of ``...`` removes the key, and its answer by the ``answer.`` keys; and its column."""
    with contextlib.closing(sqlite3.connect(path)) as conn:
        (person, data) = conn.execute(
            "SELECT person, data FROM approval_requests WHERE id = ?", (request_id,)
        ).fetchone()
        held = json.loads(data)
        for key, value in change.items():
            target, name = (
                (held["answer"], key.removeprefix("answer."))
                if key.startswith("answer.")
                else (held, key)
            )
            if value is ...:
                target.pop(name, None)
            else:
                target[name] = value
        conn.execute(
            "UPDATE approval_requests SET data = ?, person = ? WHERE id = ?",
            (json.dumps(held), person if column is None else column, request_id),
        )
        conn.commit()


@pytest.mark.parametrize(
    ("request_id", "change", "column", "fault"),
    [
        ("q-pending", {"person": "owner"}, "owner", "no person it is for"),
        ("q-pending", {"person": "entity:courier"}, "entity:courier", "no person it is for"),
        ("q-pending", {"person": "group:household"}, "group:household", "no person it is for"),
        ("q-pending", {"person": 7}, None, "no person it is for"),
        ("q-pending", {"person": [OWNER_PERSON_ID]}, None, "no person it is for"),
        ("q-pending", {"person": ...}, None, "no person it is for"),
        ("q-pending", {}, _GUEST, "promoted column does not name"),
        ("q-pending", {"addressees": [OWNER_PERSON_ID]}, None, "addressees beside its person"),
        ("q-approved", {"answer": "yes"}, None, "an answer that is no object"),
        ("q-approved", {"answer.person": "owner"}, None, "a tapper this build cannot read"),
        ("q-approved", {"answer.person": "group:household"}, None, "a tapper this build"),
        ("q-approved", {"answer.person": 3}, None, "a tapper this build cannot read"),
        ("q-approved", {"answer.person": []}, None, "a tapper this build cannot read"),
        ("q-approved", {"answer.level": "confirmed"}, None, "no level that release stored"),
        ("q-approved", {"answer.level": "sure"}, None, "no level that release stored"),
        ("q-approved", {"answer.level": 2}, None, "no level that release stored"),
        ("q-approved", {"answer.level": []}, None, "no level that release stored"),
        (
            "q-approved",
            {"answer.person": None, "answer.level": {}},
            None,
            "no level that release stored",
        ),
        ("q-approved", {"answer.person": None}, None, "a level above none naming no one"),
        ("q-approved", {"answer.speaker": "unknown"}, None, "a speaker or a sureness already"),
        ("q-approved", {"answer.sureness": "normal"}, None, "a speaker or a sureness already"),
    ],
    ids=[
        "a-person-of-no-scheme",
        "an-entity-for-the-person",
        "a-group-for-the-person",
        "a-person-not-text",
        "a-person-a-list",
        "no-person",
        "a-column-naming-another",
        "addressees-already",
        "an-answer-not-an-object",
        "a-tapper-of-no-scheme",
        "a-group-tapping",
        "a-tapper-not-text",
        "a-tapper-a-list",
        "a-tap-at-confirmed",
        "a-tap-at-no-level",
        "a-level-not-text",
        "a-level-a-list",
        "no-one-at-a-level-an-object",
        "no-one-above-none",
        "a-speaker-already",
        "a-sureness-already",
    ],
)
def test_a_request_not_as_that_release_wrote_it_is_refused_and_nothing_moves(
    copied: Path, request_id: str, change: dict[str, Any], column: str | None, fault: str
) -> None:
    """ADR-0326 §5:1, §4:3: what the step converts is checked first, its types, its
    allowed values and the fields that go together; damage is refused and the open
    rolled back, the label and every row as they were."""
    _tampered(copied, request_id, change, column=column)
    before = _dump(copied)

    with pytest.raises(PlanningError, match=fault):
        SqlitePlanStore(path=copied, now=lambda: _NOW)

    assert _label(copied) == _BEFORE
    assert _dump(copied) == before


def test_a_request_that_is_no_json_object_is_refused(copied: Path) -> None:
    for data in ("not json", "[1, 2]"):
        with contextlib.closing(sqlite3.connect(copied)) as conn:
            conn.execute("UPDATE approval_requests SET data = ? WHERE id = 'q-pending'", (data,))
            conn.commit()
        before = _dump(copied)

        with pytest.raises(PlanningError, match="refusing to carry it"):
            SqlitePlanStore(path=copied, now=lambda: _NOW)

        assert _label(copied) == _BEFORE
        assert _dump(copied) == before


def test_an_answer_without_its_tapper_keys_reads_as_no_one_at_no_recorded_level(
    copied: Path,
) -> None:
    """That release's ``ApprovalTap`` defaulted each to ``None``, so an answer stored
    without them read as no one's at no recorded level: Unknown (§7:5)."""
    _tampered(copied, "q-approved", {"answer.person": ..., "answer.level": ...}, column=None)

    SqlitePlanStore(path=copied, now=lambda: _NOW).close()

    answer = _requests(copied)["q-approved"][1]["answer"]
    assert (answer["speaker"], answer["sureness"]) == ("unknown", None)
