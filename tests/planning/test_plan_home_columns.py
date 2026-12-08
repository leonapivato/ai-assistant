"""The plan store's reading of a stored home and score, and its sight in SQL.

ADR-0383 §5:3, §7:3; ADR-0420 §6:7: the SQL condition must answer as
:meth:`~ai_assistant.core.types.Sight.sees` does over the one reading of the score a row's
blob stores, on every row: a row the store wrote, and a row altered outside it, whose score
does not read and which is withheld from every sight, its own activation's included (§5:3).
"""

from __future__ import annotations

import json
import sqlite3
from typing import TYPE_CHECKING, Final

import pytest

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    RecordHome,
    Score,
    Stamp,
    Sureness,
    Viewers,
)
from ai_assistant.planning._home_columns import (
    person_home,
    register_readers,
    seen_sql,
    stored_home,
    stored_score,
)
from sight_equivalence import AN_ENTITY, OWN_ACTIVATION, SIGHTS

if TYPE_CHECKING:
    from collections.abc import Iterator

#: Each pair of ``(home_kind, home_id)``: the homes a build writes, a home no write in this
#: milestone carries, and columns altered outside the store, which the upgrade steps read.
_HOMES: Final[list[tuple[object, object]]] = [
    ("person", OWNER_PERSON_ID),
    ("shared", None),
    ("person", "person:bob"),
    ("group", "group:house"),
    (None, None),
    ("person", None),
    ("shared", OWNER_PERSON_ID),
    ("PERSON", OWNER_PERSON_ID),
    ("house", OWNER_PERSON_ID),
    ("person", OWNER_PERSON_ID.encode()),
    (b"person", OWNER_PERSON_ID),
    ("person", 7),
    (1, None),
    ("person", ""),
    ("person", "   "),
]

#: Each row's activation: the sight's own, another, and values altered outside.
_MADE_BY: Final[list[object]] = [OWN_ACTIVATION, "other", None, 7, OWN_ACTIVATION.encode()]


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(":memory:")
    register_readers(connection)
    try:
        yield connection
    finally:
        connection.close()


def test_stored_home_reads_exactly_what_a_store_writes() -> None:
    """§2:2: a valid pair as stored; anything coerced or malformed is no home (§5:3)."""
    assert stored_home("person", OWNER_PERSON_ID) == RecordHome.owners()
    assert stored_home("shared", None) == RecordHome.shared()
    for kind, home_id in _HOMES[4:]:
        assert stored_home(kind, home_id) is None, (kind, home_id)


def test_person_home_reads_a_person_exactly() -> None:
    """§3, §5:2: a task's or a request's person is its home, read without coercion."""
    assert person_home(OWNER_PERSON_ID) == RecordHome.owners()
    assert person_home("person:bob") == RecordHome.person("person:bob")
    for value in (None, "", 7, OWNER_PERSON_ID.encode()):
        assert person_home(value) is None, value


def _python_made_by(value: object) -> str | None:
    """The activation the store records as having made a row, read strictly."""
    return value if type(value) is str else None


def _stamped(speaker: str, viewers: Viewers) -> str:
    """A blob holding a score of one stamp, as the store writes one."""
    score = Score.of(Stamp(speaker=speaker, viewers=viewers, sureness=Sureness.NORMAL))
    return json.dumps({"score": score.model_dump(mode="json")})


#: Each row's ``data``: a score of each privacy a sight reads, and blobs altered outside the
#: store, which hold no score a write may store.
_BLOBS: Final[list[object]] = [
    _stamped(OWNER_PERSON_ID, Viewers.named((OWNER_PERSON_ID,))),
    _stamped(HUB_ENTITY_ID, Viewers.anyone()),
    json.dumps(
        {
            "score": Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone())).model_dump(
                mode="json"
            )
        }
    ),
    _stamped(AN_ENTITY, Viewers.named((AN_ENTITY,))),
    _stamped("person:bob", Viewers.named(("person:bob",))),
    json.dumps({"score": {"stamps": []}}),
    json.dumps({"no": "score"}),
    "{not json",
    None,
    7,
]


def _python_score(blob: object) -> Score | None:
    """The score a blob stores, read as the store reads it, or ``None``."""
    if type(blob) is not str:
        return None
    try:
        return stored_score(json.loads(blob))
    except ValueError:
        return None


@pytest.mark.parametrize("sight_name", list(SIGHTS))
def test_seen_sql_answers_as_the_predicate_on_every_row(
    conn: sqlite3.Connection, sight_name: str
) -> None:
    """§7:3, §7:4, §5:3: the condition over a row's blob is the predicate's answer.

    A row is seen where the sight sees its score's stamps, or, for a work's sight, where
    it is the activation's own and its score reads; the condition is ``0`` or ``1`` on
    every row, never ``NULL``, so its negation selects the rest.
    """
    sight = SIGHTS[sight_name]
    conn.execute("CREATE TABLE rows(n INTEGER, data TEXT, activation_id TEXT)")
    rows = [
        (number, data, made_by)
        for number, (data, made_by) in enumerate(
            (data, made_by) for data in _BLOBS for made_by in _MADE_BY
        )
    ]
    conn.executemany("INSERT INTO rows VALUES (?, ?, ?)", rows)
    where, params = seen_sql(sight, made_by="activation_id")
    answered = conn.execute(
        f"SELECT n, data, activation_id, {where} FROM rows",  # noqa: S608 — the module's own text
        params,
    ).fetchall()
    for number, data, made_by, seen in answered:
        expected = sight.sees(_python_score(data), made_by=_python_made_by(made_by))
        assert seen == int(expected), (number, data, made_by)
    held = {n for (n,) in conn.execute(f"SELECT n FROM rows WHERE {where}", params)}  # noqa: S608
    unheld = {n for (n,) in conn.execute(f"SELECT n FROM rows WHERE NOT ({where})", params)}  # noqa: S608
    assert held | unheld == {row[0] for row in rows}
    assert not held & unheld


def test_the_condition_bites_on_every_privacy() -> None:
    """The rows above reach each privacy: the owner's work sees the owner's alone, an
    unidentified sender's work does not, and the entity's sees the entity's alone."""
    owners, anyones, _unknowns, entitys = (_python_score(one) for one in _BLOBS[:4])
    assert SIGHTS["owners-work"].sees(owners)
    assert not SIGHTS["unidentified-senders-work"].sees(owners)
    assert SIGHTS["unidentified-senders-work"].sees(anyones)
    assert SIGHTS["entitys-work"].sees(entitys)
    assert not SIGHTS["owners-work"].sees(entitys)
    assert _python_score(_BLOBS[4]) is None


@pytest.mark.parametrize("sight_name", list(SIGHTS))
def test_text_that_is_not_utf8_is_no_score_and_no_error(
    conn: sqlite3.Connection, sight_name: str
) -> None:
    """§5:3: a blob holding text that is not UTF-8 holds no score, beside the own activation too.

    The readers take the column's bytes and decode them strictly, so such a row matches
    nothing and the statement never raises.
    """
    sight = SIGHTS[sight_name]
    conn.execute("CREATE TABLE rows(data TEXT, activation_id TEXT)")
    malformed = "CAST(x'80' AS TEXT)"
    conn.execute(f"INSERT INTO rows VALUES ({malformed}, ?)", (OWN_ACTIVATION,))  # noqa: S608 — the test's own text
    where, params = seen_sql(sight, made_by="activation_id")
    assert conn.execute(f"SELECT {where} FROM rows", params).fetchall() == [(0,)]  # noqa: S608
