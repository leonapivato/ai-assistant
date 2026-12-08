"""A sight over the plan store's records (ADR-0383 §3, §7; ADR-0420 §6:7).

The plan store keeps an activation's effect records, the observation records, the
scheduled tasks and the approval requests each as a JSON blob holding the record's score
(ADR-0417 §9:1), and from ADR-0420's PI-a a sight sees each by that score's stamps
(ADR-0420 §6:7, ADR-0442 §10:1): a task and a request no longer by the domain of the
person each is for (ADR-0442 §14). A stop record carries none, and no bound store gives one
back or names it (ADR-0383 §3:3, ADR-0442 §9:5). This module is what a store bound to a
sight needs of them:

- :func:`stored_home` and :func:`person_home`, **the one reading** of a home and of a
  person a row or a blob names, which the upgrade steps and a write's judging read and
  nothing else may re-spell;
- :func:`stored_score`, **the one reading** of the score a blob stores;
- :func:`register_readers`, which gives the store's connection those readings, and the
  sight's own predicate, as SQL functions, so a statement asks them by the same code;
- :func:`seen_sql`, the sight expressed in the store's own query over a row's blob: **the
  one predicate itself**, :meth:`~ai_assistant.core.types.Sight.sees` over the score
  :func:`stored_score` reads, with the sight bound as its text, or the activation the store
  records as having made the row (§7:4).

**Why the reading is strict.** A home is stored exactly as the store wrote it: the kind's
text and the identifier's text, or ``NULL`` for the shared things' identifier; a person
as the text the record names. A row whose columns hold anything else was altered outside
the store, and its home is one the store cannot read: the home of no one, withheld from
every sight, its own activation's included, and never read as the owner's or anyone
else's (§5:3). Reading it strictly on both sides, in Python by type and exact value and
in SQL by ``typeof`` and exact comparison, is what makes the statement and the reading
agree by construction. For a row altered outside the store the columns are the store's
record of its home, and every statement decides by them (the coordinator's ruling on
#3742).

**A blob that holds no score a write may store**
(:func:`~ai_assistant.core.types.checked_stamps`) matches no sight, its own activation's
included, and is refused by the record decoder as corrupt (ADR-0383 §5:3).

The same small thing for the story and notification stores is
``ai_assistant.memory._home_columns``, which ``planning`` may not import (golden rule
1); the two are kept alike by hand. Nothing here decides what a sight sees: that is
:meth:`~ai_assistant.core.types.Sight.sees`'s alone.
"""

from __future__ import annotations

import functools
import json
from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from ai_assistant.core.types import (
    ApprovalRequest,
    RecordHome,
    Score,
    Sight,
    checked_stamps,
)

if TYPE_CHECKING:
    import sqlite3

#: The activation a stored approval request records as having asked it (ADR-0383 §7:4),
#: as an SQL expression over its row: the record decoded exactly as the store decodes it,
#: or ``NULL`` where it does not decode. The connection must carry
#: :func:`register_readers`'s functions.
REQUEST_ASKER: Final = "plan_request_asker(typeof(data), CAST(data AS BLOB))"

#: The SQL function :func:`register_readers` gives a connection: ``1`` where the sight a
#: statement binds sees a row by the score its blob stores, ``0`` otherwise.
SCORE_SEEN: Final = "plan_score_seen"

#: The SQL function :func:`register_readers` gives a connection: ``1`` where a row's blob
#: stores a score :func:`stored_score` reads, ``0`` otherwise.
SCORE_READS: Final = "plan_score_reads"

#: A row's ``data`` blob, as the functions over it take it.
_DATA: Final = "typeof(data), CAST(data AS BLOB)"

#: How many distinct sights a process keeps decoded for its statements.
_SIGHTS_KEPT: Final = 64


def stored_home(kind: object, home_id: object) -> RecordHome | None:
    """The home two stored columns hold, or ``None`` where they hold none it can read.

    **The one reading** of an effect's or an observation's two home columns (ADR-0383
    §2:2, §5:3): the kind is text naming a :class:`~ai_assistant.core.types.RecordHomeKind`,
    the identifier text, or ``NULL`` for the shared things, and the two make a valid home
    **exactly as stored**, with nothing coerced or normalised. Any other pair is a home
    the store cannot read.

    Args:
        kind: The ``home_kind`` column's value, as the driver gave it.
        home_id: The ``home_id`` column's value, as the driver gave it.

    Returns:
        The home, or ``None`` where the columns hold no home this reading accepts.
    """
    if type(kind) is not str or (home_id is not None and type(home_id) is not str):
        return None
    try:
        home = RecordHome.model_validate({"kind": kind, "id": home_id})
    except ValidationError:
        return None
    if home.kind.value != kind or home.id != home_id:
        return None
    return home


def person_home(person: object) -> RecordHome | None:
    """The home a scheduled task's or an approval request's stored person names (§3, §5:2).

    **The one reading**: that person's domain, exactly as stored, where the column holds
    text that names a person; ``None`` otherwise, a home the store cannot read (§5:3).

    Args:
        person: The ``person`` column's value, as the driver gave it, or the record's.

    Returns:
        The home, or ``None`` where it names none this reading accepts.
    """
    if type(person) is not str:
        return None
    try:
        home = RecordHome.person(person)
    except ValidationError:
        return None
    return home if home.id == person else None


#: What :func:`stored_value` gives for a column that holds no text it can read: not a
#: ``str``, so the readings refuse it.
_UNREADABLE: Final = object()


def stored_value(storage: object, raw: object) -> object:
    """A column's value as the readings take it, from its storage class and its bytes.

    The statement hands the storage class (``typeof``) and the value cast to a blob, so no
    text reaches Python's own decoding of a callback's argument, which raises on bytes
    that are not UTF-8. Text is decoded strictly here, and text that is not UTF-8 is
    :data:`_UNREADABLE`; ``NULL`` is ``None``; anything else is :data:`_UNREADABLE` too,
    since no reading accepts a value that is not text.
    """
    if storage == "null":
        return None
    if storage != "text" or not isinstance(raw, bytes):
        return _UNREADABLE
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return _UNREADABLE


def _request_asker(storage: object, raw: object) -> str | None:
    """The asking activation a stored request's record names, decoded as the store decodes it.

    By :meth:`~ai_assistant.core.types.ApprovalRequest.model_validate_json`, the reading
    every read of a request makes, so the statement and the decoder agree on a record
    altered outside the store too: one naming its asker twice names the one the decoder
    keeps. A record that does not decode names none.
    """
    text = stored_value(storage, raw)
    if not isinstance(text, str):
        return None
    try:
        return ApprovalRequest.model_validate_json(text).activation_id
    except ValidationError:
        return None


def stored_score(record: object) -> Score | None:
    """The score a stored record holds, or ``None`` where it holds none a write may store.

    **The one reading** of the score an effect or an observation record stores in its blob
    (ADR-0417 §9:1, §10:1): its ``score``, read as a score and one
    :func:`~ai_assistant.core.types.checked_stamps` admits, so a score altered outside
    the store is read as none, never as anyone's.

    Args:
        record: The record's stored blob, decoded from its JSON.

    Returns:
        The score, or ``None``.
    """
    if not isinstance(record, dict):
        return None
    try:
        return checked_stamps(Score.model_validate(record.get("score")))
    except ValueError:  # a ValidationError among them
        return None


def sight_key(sight: Sight) -> str:
    """The text a statement binds for ``sight``: its JSON, which the functions read back."""
    return sight.model_dump_json()


@functools.lru_cache(maxsize=_SIGHTS_KEPT)
def _sight_of(key: str) -> Sight | None:
    """The sight :func:`sight_key` wrote, decoded once per distinct text; else ``None``."""
    try:
        return Sight.model_validate_json(key)
    except ValueError:  # a ValidationError among them
        return None


@functools.lru_cache(maxsize=4096)
def _score_of(text: str) -> Score | None:
    """The score a stored blob's text holds, or ``None``."""
    try:
        return stored_score(json.loads(text))
    except ValueError, RecursionError:
        return None


@functools.lru_cache(maxsize=8192)
def _seen_text(key: str, text: str) -> bool:
    """Whether the sight ``key`` binds sees a row whose blob is ``text``."""
    sight = _sight_of(key)
    return sight is not None and sight.sees(_score_of(text))


def _score_seen(key: object, storage: object, raw: object) -> int:
    """``plan_score_seen``: :meth:`~ai_assistant.core.types.Sight.sees` over a blob's score."""
    text = stored_value(storage, raw)
    if type(key) is not str or not isinstance(text, str):
        return 0
    return int(_seen_text(key, text))


def _score_reads(storage: object, raw: object) -> int:
    """``plan_score_reads``: whether a row's blob stores a score that reads, ``0`` or ``1``."""
    text = stored_value(storage, raw)
    return int(isinstance(text, str) and _score_of(text) is not None)


def register_readers(conn: sqlite3.Connection) -> None:
    """Give ``conn`` the sight's predicate and the readings it needs, as SQL functions.

    :data:`SCORE_SEEN`, :meth:`~ai_assistant.core.types.Sight.sees` over a blob's score;
    :data:`SCORE_READS`, whether a blob's score reads, which a row of a sight's own
    activation is held only where it does (§5:3, §7:4); and the asker of a stored request
    (:data:`REQUEST_ASKER`). Each function takes a column as its storage class and its
    value cast to a blob (:func:`stored_value`), so a value no reading accepts, text that
    is not UTF-8 included, answers ``0`` or ``NULL`` and never raises. Each is
    deterministic and reads nothing but its arguments.

    Raises:
        sqlite3.Error: If the connection refuses a function.
    """
    conn.create_function("plan_request_asker", 2, _request_asker, deterministic=True)
    conn.create_function(SCORE_SEEN, 3, _score_seen, deterministic=True)
    conn.create_function(SCORE_READS, 2, _score_reads, deterministic=True)


def seen_sql(sight: Sight, *, made_by: str | None = None) -> tuple[str, list[object]]:
    """The store's expression of ``sight`` over a row's ``data`` blob (ADR-0383 §7:3).

    A row is seen where :meth:`~ai_assistant.core.types.Sight.sees` sees the score its
    blob stores, by that score's stamps (ADR-0420 §6:7, :data:`SCORE_SEEN`); or, where
    ``made_by`` is given and the sight is a work's, where the row is that work's own
    (§7:4) and its blob stores a score that reads (:data:`SCORE_READS`). A row whose
    score does not read matches nothing (§5:3). The connection must carry
    :func:`register_readers`'s functions.

    The condition is ``0`` or ``1`` on every row and never ``NULL``, so its negation
    selects exactly the rows it does not. Only placeholders and the column expressions
    given are written into the text; every value is bound.

    Args:
        sight: The sight the store is bound to.
        made_by: An expression giving the activation the store records as having made
            the row, ``NULL`` where it cannot be read, or ``None`` where it records none.

    Returns:
        The SQL condition and its parameters, in order.
    """
    seen = f"{SCORE_SEEN}(?, {_DATA})"
    params: list[object] = [sight_key(sight)]
    if made_by is None or sight.activation is None:
        return seen, params
    own = f"(typeof({made_by}) = 'text' AND {made_by} = ? AND {SCORE_READS}({_DATA}))"
    return f"coalesce(({seen}) OR {own}, 0)", [*params, sight.activation]
