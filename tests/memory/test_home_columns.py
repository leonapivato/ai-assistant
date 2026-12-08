"""The sight over the memory stores' rows (``memory/_home_columns.py``, ADR-0383 §7:3).

A conversation keeps its home in two columns and carries no stamp (ADR-0417 §9:7): the
statement :func:`held_conversation_sql` writes must answer as
:meth:`~ai_assistant.core.types.Sight.holds_conversation` does over the home
:func:`stored_home` reads, on every row (ADR-0442 §9:2): a match on exactly what the store
writes, and every other pair, a ``NULL``, a value stored as bytes, a kind no build writes,
a blank or padded identifier, the home of no one, held by no sight (§5:3). A stamped
record's score column must answer as :meth:`~ai_assistant.core.types.Sight.sees` does over
the score :func:`stored_score` reads (:func:`seen_by_score_sql`, ADR-0420 §6:7). Proved here
over tables of odd rows, in a file of each text encoding SQLite keeps.
"""

from __future__ import annotations

import sqlite3
from typing import Final

import pytest

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    RecordHome,
    Score,
    Sight,
    Stamp,
    Sureness,
    Viewers,
)
from ai_assistant.memory._home_columns import (
    held_conversation_sql,
    held_person_sql,
    register_score_home,
    seen_by_score_sql,
    stored_home,
    stored_score,
)
from sight_equivalence import AN_ENTITY, SIGHTS

#: Every sight a case proves: the shared ones and the owner's acts, ``export_domain``'s
#: among them (ADR-0442 §8:4).
_EVERY_SIGHT: Final[dict[str, Sight]] = {
    **SIGHTS,
    "owners-act": Sight.of_owners_act(None),
    "export-of-the-owners-domain": Sight.of_owners_act(RecordHome.owners()),
    "export-of-the-shared-things": Sight.of_owners_act(RecordHome.shared()),
}

#: Homes a build writes, and homes the reading accepts that no sight here sees: an
#: identifier is never normalised, so a padded or re-cased one names someone else.
_READABLE: Final[list[tuple[object, object]]] = [
    ("person", OWNER_PERSON_ID),
    ("shared", None),
    ("person", "person:someone-else"),
    ("group", "group:one"),
    ("person", f" {OWNER_PERSON_ID}"),
    ("person", f"{OWNER_PERSON_ID} "),
    ("person", OWNER_PERSON_ID.upper()),
]

#: Pairs a file altered outside the store could hold, which the reading accepts as no
#: home: the home of no one (§5:3).
_UNREADABLE: Final[list[tuple[object, object]]] = [
    (None, None),
    ("person", None),
    (None, OWNER_PERSON_ID),
    ("shared", ""),
    ("shared", "shared"),
    ("shared", OWNER_PERSON_ID),
    ("PERSON", OWNER_PERSON_ID),
    ("person ", OWNER_PERSON_ID),
    ("person", "   "),
    ("", None),
    ("domain", None),
    (b"person", OWNER_PERSON_ID.encode()),
    ("person", OWNER_PERSON_ID.encode()),
    (b"shared", None),
    ("person", 5),
    (5, None),
]

#: Every pair the cases store.
_ROWS: Final = [*_READABLE, *_UNREADABLE]


def _table(encoding: str) -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", isolation_level=None)
    register_score_home(conn)
    conn.execute(f"PRAGMA encoding = '{encoding}'")
    conn.execute("CREATE TABLE rows(n INTEGER PRIMARY KEY, home_kind TEXT, home_id TEXT)")
    conn.executemany(
        "INSERT INTO rows(n, home_kind, home_id) VALUES(?, ?, ?)",
        [(n, kind, home_id) for n, (kind, home_id) in enumerate(_ROWS)],
    )
    return conn


@pytest.mark.parametrize("encoding", ["UTF-8", "UTF-16le", "UTF-16be"])
@pytest.mark.parametrize("sight_name", list(_EVERY_SIGHT))
def test_the_statement_holds_a_conversation_as_the_predicate_does(
    encoding: str, sight_name: str
) -> None:
    """§7:3, ADR-0442 §9:2: selected where, and only where, the sight holds the home read."""
    sight = _EVERY_SIGHT[sight_name]
    conn = _table(encoding)
    where, params = held_conversation_sql(sight)
    selected = {n for (n,) in conn.execute(f"SELECT n FROM rows WHERE {where}", params)}  # noqa: S608 — module text; values bound
    unselected = {n for (n,) in conn.execute(f"SELECT n FROM rows WHERE NOT {where}", params)}  # noqa: S608 — module text; values bound
    stored = conn.execute("SELECT n, home_kind, home_id FROM rows").fetchall()
    expected = {
        n for n, kind, home_id in stored if sight.holds_conversation(stored_home(kind, home_id))
    }
    assert selected == expected
    # Never NULL, so the negation selects exactly the rest (§7:5's refusals read it).
    assert selected | unselected == set(range(len(_ROWS)))
    assert not selected & unselected


def test_the_one_reading_accepts_only_what_a_store_writes() -> None:
    """§2:2, §5:3: exactly the kind's text and the identifier's, nothing coerced."""
    assert stored_home("person", OWNER_PERSON_ID) == RecordHome.owners()
    assert stored_home("shared", None) == RecordHome.shared()
    assert stored_home("group", "group:one") == RecordHome.group("group:one")
    assert stored_home("person", f" {OWNER_PERSON_ID}") == RecordHome.person(f" {OWNER_PERSON_ID}")
    for kind, home_id in _UNREADABLE:
        assert stored_home(kind, home_id) is None, (kind, home_id)


def test_the_owners_sights_hold_every_readable_conversation_and_no_other_sight_one() -> None:
    """ADR-0442 §9:2: the owner's work holds every conversation whose home reads, an empty
    one among them; an unidentified sender's work none by itself; ``export_domain``'s by
    its stored home alone (§9:1's last limb)."""
    conn = _table("UTF-8")

    def held(sight: Sight) -> list[tuple[object, object]]:
        where, params = held_conversation_sql(sight)
        return conn.execute(
            f"SELECT home_kind, home_id FROM rows WHERE {where} ORDER BY n",  # noqa: S608 — module text; values bound
            params,
        ).fetchall()

    readable = [
        (kind, home_id)
        for kind, home_id in conn.execute("SELECT home_kind, home_id FROM rows ORDER BY n")
        if stored_home(kind, home_id) is not None
    ]
    assert set(_READABLE) <= set(readable)
    assert held(SIGHTS["owners-work"]) == readable
    assert held(SIGHTS["unidentified-senders-work"]) == []
    assert held(SIGHTS["entitys-work"]) == []
    assert held(Sight.of_owners_act(RecordHome.shared())) == [("shared", None)]


#: Stored score texts a column may hold: each privacy a sight reads, and text that is no
#: score, or a score no write stores, which the one reading reads as none (§5:3).
_SCORES: Final[list[object]] = [
    Score.of(
        Stamp(speaker=HUB_ENTITY_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL)
    ).model_dump_json(),
    Score.of(
        Stamp(
            speaker=OWNER_PERSON_ID,
            viewers=Viewers.named((OWNER_PERSON_ID,)),
            sureness=Sureness.NORMAL,
        )
    ).model_dump_json(),
    Score.of(
        Stamp(speaker=UNKNOWN, viewers=Viewers.named((OWNER_PERSON_ID, AN_ENTITY)))
    ).model_dump_json(),
    Score.of(
        Stamp(speaker=AN_ENTITY, viewers=Viewers.named((AN_ENTITY,)), sureness=Sureness.NORMAL)
    ).model_dump_json(),
    Score.of(
        Stamp(
            speaker="person:sam", viewers=Viewers.named(("person:sam",)), sureness=Sureness.NORMAL
        )
    ).model_dump_json(),
    "not a score",
    "",
    None,
    b"bytes",
]


@pytest.mark.parametrize("sight_name", list(_EVERY_SIGHT))
def test_the_score_column_is_seen_as_the_predicate_sees_its_one_reading(sight_name: str) -> None:
    """ADR-0420 §6:7, ADR-0383 §7:3: ``score_seen`` answers as ``Sight.sees`` does."""
    sight = _EVERY_SIGHT[sight_name]
    conn = sqlite3.connect(":memory:", isolation_level=None)
    register_score_home(conn)
    conn.execute("CREATE TABLE rows(n INTEGER PRIMARY KEY, score)")
    conn.executemany("INSERT INTO rows(n, score) VALUES(?, ?)", list(enumerate(_SCORES)))
    where, params = seen_by_score_sql(sight)
    selected = {n for (n,) in conn.execute(f"SELECT n FROM rows WHERE {where}", params)}  # noqa: S608 — module text; values bound
    unselected = {n for (n,) in conn.execute(f"SELECT n FROM rows WHERE NOT {where}", params)}  # noqa: S608 — module text; values bound
    expected = {n for n, one in enumerate(_SCORES) if sight.sees(stored_score(one))}
    assert selected == expected
    assert selected | unselected == set(range(len(_SCORES)))
    assert not selected & unselected


def test_a_score_no_write_stores_is_seen_by_no_sight() -> None:
    """§5:3: text that is no score, and another person's own stamp (ADR-0417 §10:2)."""
    for one in _SCORES[4:]:
        assert stored_score(one) is None, one


@pytest.mark.parametrize("sight_name", list(_EVERY_SIGHT))
def test_the_person_column_is_held_as_the_predicate_holds_its_person(sight_name: str) -> None:
    """ADR-0442 §9:3: ``person_held`` answers as ``Sight.holds_person`` does."""
    sight = _EVERY_SIGHT[sight_name]
    persons: list[object] = [OWNER_PERSON_ID, "person:someone-else", f" {OWNER_PERSON_ID}", None, 5]
    conn = sqlite3.connect(":memory:", isolation_level=None)
    register_score_home(conn)
    conn.execute("CREATE TABLE rows(n INTEGER PRIMARY KEY, person_id)")
    conn.executemany("INSERT INTO rows(n, person_id) VALUES(?, ?)", list(enumerate(persons)))
    where, params = held_person_sql(sight, column="person_id")
    selected = {n for (n,) in conn.execute(f"SELECT n FROM rows WHERE {where}", params)}  # noqa: S608 — module text; values bound
    expected = {
        n
        for n, one in enumerate(persons)
        if isinstance(one, str)
        and stored_home("person", one) is not None
        and sight.holds_person(one)
    }
    assert selected == expected
