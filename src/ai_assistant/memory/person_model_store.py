"""A persistent :class:`~ai_assistant.core.protocols.PersonModelStore` on SQLite (ADR-0338 §10).

The person model's own store: the people the hub serves (§2:1), each one's profile of
five set fields and its append-only change log (§3:1, §3:5), the pins and style marks
that point at memories (§4:1, §5:3), and the observer's suggestions (§9:2, §9:5), on a
file of its own in the hub's data directory and outside ``MemoryStore``'s contract
(§10:1).

**Why it lives in ``memory/``.** ADR-0338 §10:1 puts it there, beside the other stores
whose contracts are their own Protocols. Nothing here imports another store, and it
holds no memory wording, no episode text and no copy of any record of another store:
only the people, the fields, the change log, and the ids of the memories and episodes
the pins, marks and suggestions point at (§10:3). Every id is held verbatim and
compared as given, since SQLite's text comparison is exact.

**The owner, from the start** (§2:1). The transaction that first creates the file's
tables also creates the one person :data:`~ai_assistant.core.types.OWNER_PERSON_ID`,
with the role ``owner``, and writes the hub's seed of their profile in that same step
(§3:7): the time zone the composition root hands over, where ``ASSISTANT_TIMEZONE`` is
set, logged as the hub's (``seed``) change; and nothing where it is not. A file that
already holds the tables is never seeded again, so the seed is written once, when the
store is first created, and a crash before that transaction commits leaves no store
behind at all. A store emptied by :meth:`SqlitePersonModelStore.clear` holds no one
afterwards, as the contract says, and is not refilled on a later open.

**The house style** of the stores beside this one: one owned connection, an
:class:`asyncio.Lock` around SQL run in a worker thread that the lock outlives
(ADR-0054), every member that writes one ``BEGIN IMMEDIATE`` transaction — which is
how §10:2's one step holds across processes as well as coroutines — and an owner-only
database file, restricted before the first write (ADR-0004 §4).

**What binds a new file under the data directory, and how each is met.**

* *Mode* (ADR-0004 §4): the file and any sidecar beside it are ``0600``.
* *Backup* (ADR-0123): the artifact carries every file in the data directory but the
  exclusions ADR-0123 §3 lists; nothing excludes this one, so it is backed up with the
  rest, and nothing is registered.
* *Purge* (ADR-0126 §1, ADR-0338 §10:5): the unit is the directory, with no per-store
  list, so deleting the owner's data destroys this file with everything else, and
  nothing is registered.
* *Upgrades* (ADR-0326, ADR-0338 §10:6): the schema is version 5
  (:data:`PERSON_MODEL_SCHEMA_VERSION`), written as ``PRAGMA user_version`` when the
  tables are created. A file at version 1, 2, 3 or 4, every earlier release's, is
  upgraded in place when the store opens, in the transaction that prepares it (ADR-0326
  §4:1, §4:3): 1 to 2 as ADR-0393's scores had it, then 2 to 3 as ADR-0395's says and
  levels had it, then 3 to 4 by ADR-0401's step under ADR-0407 §11's rule, then 4 to 5 by
  ADR-0417's format step (§8:3), which drops every record and leaves the store as this
  code first creates it, the owner kept with a profile that sets no field, so the
  upgrades chain and none is removed (§8:8). A file carrying tables under any other
  version is refused before anything is written: a later version is one this code does
  not understand (ADR-0326 §5:3), and no release wrote an earlier one. Every later
  schema change ships its upgrade from the version it replaces (§4:1).

**Scores** (ADR-0417 §6, ADR-0419 §2). The profile, each change, pin, style mark and
suggestion carries one :class:`~ai_assistant.core.types.Score`, held as JSON text in a
``score`` column of its own row, and stores no placement, say or level, each derived from
the score on read (ADR-0417 §9:1, §9:2). The profile, which has no row of its own, holds
its score in its person's ``score``, and each field it sets holds its part's score beside
its value, in the field's row (ADR-0419 §2:3): the score of the change that set it,
written in the same step as that change. Each member that mints a record writes the score
it is handed; each that changes one gives it its score and the one handed taken together
(:func:`~ai_assistant.core.types.scores_together`, ADR-0417 §4:5), save a suggestion a
write decides, which narrows to the privacy of the score handed and takes in no stamp of
it (:func:`~ai_assistant.core.types.narrowed_to_the_meet`, ADR-0436 §2:1, §2:2; ADR-0443
§4:1, §8:1), so its persons, Unknown and their sureness stay as they were; a field's
write sets the profile's score to its parts' as they then stand with the hub's stamp
(ADR-0419 §2:4); and the change an accepted field suggestion makes names it, and so
carries its score as recorded (ADR-0417 §4:14), accepting being no review (ADR-0395
§3:6), narrowed the same way, so it narrows with the suggestion in the same step
(ADR-0390 §5:5; ADR-0443 §4:2). The owner's first profile sets no
field and carries the hub's stamp alone, and the hub's seed's change, which code writes
from the hub's configuration, carries the hub's stamp (ADR-0414 §3:6). A score
:func:`~ai_assistant.core.types.checked_stamps` refuses is a ``ValueError``, and one that
is no score a ``TypeError``, before any I/O. A row whose score is missing or does not read
as one, or a profile whose score is not its parts' with the hub's stamp, is corrupt,
never anyone's.

**A store bound to a sight** (ADR-0383 §7:1). Every record here is keyed by
``person_id``. :meth:`SqlitePersonModelStore.bound` returns this store over the same
connection, bound to a sight; it withholds, whatever mode it was built in (ADR-0420
§6:10). A ``Person``, which carries no stamp, is held where every bound of the sight by
requester and by sender is a ``person`` bound for that person (ADR-0442 §9:3,
:meth:`~ai_assistant.core.types.Sight.holds_person`); its profile is held with it, and
each of its parts, each field's row, also by its own score, as each change, pin, mark and
suggestion is held with its person and also by its own stamps (§9:4, ADR-0454 §2:1;
:meth:`~ai_assistant.core.types.Sight.sees`). Every statement keeps a change, pin, mark
or suggestion row only where so held, before anything is ordered or counted, and a read
of the profile checks every field's row against the stored profile's score and then
leaves out each part not held, the score then the parts held and the hub's stamp
(:meth:`~ai_assistant.core.types.Profile.without`), so the bound store answers as this
store would holding only those records; a write naming a person it does not hold is
refused ``unknown_person``, and one naming a pin, a mark or a suggestion it does not hold
``unknown_record``, as for one never held (§7:5, §8:2). A write naming a field whose part
it does not hold is decided as for a field holding no value (ADR-0454 §5:1, §5:2): no
value is read from that part, a set replaces the field's value and part, and a clear
changes nothing. A write's other checks, a minted id's uniqueness above all, are decided
over every row (§7:11), and the person's stored score is always every field's.

Where the file goes, and the bound on a field's length, are the composition root's.
"""

from __future__ import annotations

import asyncio
import contextlib
import copy
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import structlog
from pydantic import BaseModel, TypeAdapter, ValidationError

from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.errors import PersonModelStoreError
from ai_assistant.core.types import (
    HUB_STAMP,
    OWNER_PERSON_ID,
    LevelField,
    Person,
    PersonActHow,
    PersonModel,
    PersonModelAct,
    PersonModelExport,
    PersonModelRefusal,
    PersonModelWrite,
    PersonModelWriteKind,
    PersonRole,
    PersonSuggestion,
    Pin,
    Profile,
    ProfileChange,
    ProfileField,
    ProfilePart,
    ProposedSuggestion,
    RecordHome,
    RecordHomeKind,
    SayField,
    Score,
    SightBoundKind,
    SightMode,
    StyleMark,
    SuggestionKind,
    SuggestionState,
    checked_stamps,
    describe_untrusted,
    encodable_text,
    home_say,
    home_score,
    narrowed_to_the_meet,
    privacy_of,
    profile_score,
    said_taken_together,
    scores_together,
)
from ai_assistant.memory._home_columns import (
    carried_by_score_sql,
    held_person_sql,
    register_score_home,
    seen_by_score_sql,
    stored_home,
    stored_score,
)
from ai_assistant.memory._says_upgrade import SaidCounts, log_said, weak_where
from ai_assistant.memory._transactions import transaction
from ai_assistant.memory._voices_upgrade import (
    VoicesCounts,
    homes_said,
    log_voices,
    read_said,
    said_text,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from contextlib import AbstractContextManager

    from ai_assistant.core.types import Sight

__all__ = [
    "PERSON_MODEL_SCHEMA_VERSION",
    "SAID_PERSON_MODEL_SCHEMA_VERSION",
    "SCORED_PERSON_MODEL_SCHEMA_VERSION",
    "UNSCORED_PERSON_MODEL_SCHEMA_VERSION",
    "VOICED_PERSON_MODEL_SCHEMA_VERSION",
    "SqlitePersonModelStore",
]

_log = structlog.get_logger(__name__)


def _home_of(person_id: object) -> RecordHome | None:
    """The home of a record keyed by ``person_id``: that person's domain (ADR-0383 §3, §5:2).

    Read by ``stored_home``, the one reading of a stored home, so a stored id that is
    not, exactly, a person's has no home a bound store reads (§5:3).
    """
    return stored_home(RecordHomeKind.PERSON.value, person_id)


#: This store's code in the events its upgrade steps write.
_STORE_CODE: Final = "person_model"

_OWNER_ONLY: Final = 0o600

#: The sidecars SQLite may keep beside a database file, each holding the same pages
#: the database does, so ADR-0004 §4 reaches them too (#490).
_SIDECARS: Final = ("-journal", "-wal", "-shm")

#: The schema every release before ADR-0393's scores wrote, and the one version this code
#: upgrades from (ADR-0326 §4:1). No release wrote an earlier one. ``PersonModelAct``'s
#: request form (ADR-0362 §2:1-§2:2) is left out of a stored act where unset, so a file of
#: this version from before it read unchanged: that upgrade was the empty one ADR-0326 §4's
#: note names, and ``tests/memory/test_person_model_store_upgrade_request_form.py`` is its
#: test.
UNSCORED_PERSON_MODEL_SCHEMA_VERSION: Final = 1

#: The schema ADR-0393's scores wrote (ADR-0393 §8:1, §8:2): every record carries its score,
#: and none its say or level. A file at :data:`UNSCORED_PERSON_MODEL_SCHEMA_VERSION` is
#: upgraded through it.
SCORED_PERSON_MODEL_SCHEMA_VERSION: Final = 2

#: The schema ADR-0395's say and level wrote (ADR-0395 §4:1, §4:5): the profile, each change
#: and each suggestion carry their say and level. A file at either earlier version is
#: upgraded through it.
SAID_PERSON_MODEL_SCHEMA_VERSION: Final = 3

#: The schema ADR-0401's step (§3:1) wrote under ADR-0407 §11's rule, which changes no
#: shape: every change and suggestion a file at 3 holds is given its home's people's say
#: at normal (ADR-0407 §11:1), and the profile its fields' as they stand at those changes
#: (ADR-0400 §2:2). A file at any earlier version is upgraded through it.
VOICED_PERSON_MODEL_SCHEMA_VERSION: Final = 4

#: The schema this code writes: ADR-0417's format step (§8:2), every record carrying one
#: score and its built fields derived (§6, §9), the profile its parts (ADR-0419 §2). A
#: file at any earlier version is upgraded to it when the store opens, dropping every
#: record (§8:3); an earlier build, which opens version 4 and upgrades 1 to 3, refuses it
#: (ADR-0326 §5:3).
PERSON_MODEL_SCHEMA_VERSION: Final = 5

#: How many times a write re-mints an id that a held record already carries before it
#: fails as a store fault.
_MINT_BUDGET: Final = 8

#: The acts that may make a pin (ADR-0338 §4:1).
_PIN_ACTS: Final = frozenset({PersonActHow.PANEL, PersonActHow.APPROVAL})

#: The change log's guard against an update (§3:5), which the upgrade to version 2 lifts
#: for its one write and puts back, as this text, in the same transaction.
_CHANGES_APPEND_ONLY_UPDATE: Final = (
    "CREATE TRIGGER changes_append_only_update BEFORE UPDATE ON changes "
    "BEGIN SELECT RAISE(ABORT, 'the change log is append-only'); END"
)

_SCHEMA: Final = (
    # One row per person, in the order created. `seq` orders; `id` is the person's.
    # `score` is their profile's score, the profile having no row of its own.
    "CREATE TABLE persons(seq INTEGER PRIMARY KEY AUTOINCREMENT, "
    "id TEXT NOT NULL UNIQUE, role TEXT NOT NULL, created_at TEXT NOT NULL, "
    "score TEXT NOT NULL)",
    # One row per field that is set; a field with no row is not set (§3:1). `score` is
    # its part's, the score of the change that set its value (ADR-0419 §2:3).
    "CREATE TABLE fields(person_id TEXT NOT NULL, field TEXT NOT NULL, "
    "value TEXT NOT NULL, score TEXT NOT NULL, PRIMARY KEY(person_id, field))",
    # The change log, append-only (§3:5): written by a field's write, never changed.
    "CREATE TABLE changes(seq INTEGER PRIMARY KEY AUTOINCREMENT, person_id TEXT NOT NULL, "
    "field TEXT NOT NULL, old TEXT, new TEXT, at TEXT NOT NULL, act TEXT NOT NULL, "
    "suggestion_id TEXT, score TEXT NOT NULL)",
    _CHANGES_APPEND_ONLY_UPDATE,
    "CREATE TRIGGER changes_append_only_delete BEFORE DELETE ON changes "
    "WHEN (SELECT count(*) FROM persons WHERE id = OLD.person_id) > 0 "
    "BEGIN SELECT RAISE(ABORT, 'the change log is append-only'); END",
    # Pins and style marks: pointers, kept when removed (§4:7, §5:3).
    "CREATE TABLE pins(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE, "
    "person_id TEXT NOT NULL, memory_id TEXT NOT NULL, pinned_at TEXT NOT NULL, "
    "act TEXT NOT NULL, removed_at TEXT, score TEXT NOT NULL)",
    "CREATE INDEX pins_by_memory ON pins(person_id, memory_id)",
    "CREATE TABLE marks(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE, "
    "person_id TEXT NOT NULL, memory_id TEXT NOT NULL, marked_at TEXT NOT NULL, "
    "removed_at TEXT, score TEXT NOT NULL)",
    "CREATE INDEX marks_by_memory ON marks(person_id, memory_id)",
    # Suggestions: what each proposes, whole, as JSON in `proposed`, and the four
    # columns its equality reads (`ProposedSuggestion.equals`) beside it, written once.
    "CREATE TABLE suggestions(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE, "
    "person_id TEXT NOT NULL, kind TEXT NOT NULL, field TEXT, value TEXT, memory_id TEXT, "
    "proposed TEXT NOT NULL, recorded_at TEXT NOT NULL, state TEXT NOT NULL, decided_at TEXT, "
    "score TEXT NOT NULL)",
    "CREATE INDEX suggestions_by_proposal ON suggestions(person_id, kind, field, value, memory_id)",
)

#: Each table's score column, as the upgrade from version 1 adds it (ADR-0393 §8:1). Each
#: is nullable, so a file upgraded in place and one made at version 2 hold the same tables;
#: every write sets it, and a row holding none is corrupt (§4:2).
_SCORE_COLUMNS: Final = (
    ("persons", "profile_placement", "id"),
    ("changes", "placement", "person_id"),
    ("pins", "placement", "person_id"),
    ("marks", "placement", "person_id"),
    ("suggestions", "placement", "person_id"),
)

#: Each table's say and level columns, as the upgrade from version 2 adds them (ADR-0395
#: §4:1). Each is nullable, so a file upgraded in place and one made at version 3 hold the
#: same tables; every write sets them, and a row holding neither is corrupt.
_SAID_COLUMNS: Final = (
    ("persons", "profile_say", "profile_level"),
    ("changes", "say", "level"),
    ("suggestions", "say", "level"),
)

_PERSON_COLUMNS: Final = "id, role, created_at, score"
_CHANGE_COLUMNS: Final = "person_id, field, old, new, at, act, suggestion_id, score"
_PIN_COLUMNS: Final = "id, person_id, memory_id, pinned_at, act, removed_at, score"
_MARK_COLUMNS: Final = "id, person_id, memory_id, marked_at, removed_at, score"
_SUGGESTION_COLUMNS: Final = "id, person_id, proposed, recorded_at, state, decided_at, score"

_WRITTEN: Final = PersonModelWriteKind.WRITTEN
_UNCHANGED: Final = PersonModelWriteKind.UNCHANGED


async def _run_to_completion[T](fn: Callable[..., T], /, *args: object) -> T:
    """Run ``fn`` in a worker thread, holding on until it *physically* finishes (ADR-0054).

    Duplicated from :mod:`ai_assistant.planning.sqlite_store`, whose docstring carries
    the whole argument, rather than shared, for the reason recorded there and in
    :mod:`ai_assistant.memory.notification_outbox`: subsystems depend on ADR-0060's
    obligation and not on one way of meeting it. In short: a cancelled caller keeps
    the lock until the thread using the connection has returned, every failure the
    worker sees is relayed, and the completion wait is submitted at most once (#697).
    """
    done = threading.Event()
    outcome: list[T] = []
    failure: list[BaseException] = []

    def worker() -> None:
        try:
            outcome.append(fn(*args))
        except BaseException as exc:  # relayed to the caller once the thread has finished
            failure.append(exc)
        finally:
            done.set()

    loop = asyncio.get_running_loop()
    pending: asyncio.Future[Any] = loop.run_in_executor(None, worker)
    waiting: asyncio.Future[Any] | None = None
    cancellation: asyncio.CancelledError | None = None
    while not done.is_set():
        try:
            await asyncio.shield(pending)
        except asyncio.CancelledError as exc:
            cancellation = exc
            if waiting is None:
                waiting = loop.run_in_executor(None, done.wait)
            pending = waiting
    if cancellation is not None:
        raise cancellation
    if failure:
        raise failure[0]
    return outcome[0]


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _random_id(kind: str) -> str:
    """A fresh record id of ``kind``: the kind, then 128 random bits as lowercase hex."""
    return f"{kind}:{uuid4().hex}"


def _value_fault(field: ProfileField, value: str | None, *, chars: int) -> str | None:
    """Why ``value`` is no valid value of ``field``, or ``None`` where it is (ADR-0338 §3:2).

    The contract's rule, as ``PersonModelStore.set_field`` states it, and the canonical
    fake's: ``None`` clears the field; any other value is text, not blank, within
    ``chars`` characters, with a UTF-8 encoding; and a time zone is a name ``zoneinfo``
    resolves.

    Args:
        field: The field written.
        value: The value written, or ``None`` to clear it.
        chars: The bound on a text field's length.

    Returns:
        A code-owned reason, or ``None``.
    """
    if value is None:
        return None
    if not value.strip():
        return "a field is cleared, never set to blank text"
    if len(value) > chars:
        return f"a field's value is at most {chars} characters"
    try:
        encodable_text(value)
    except ValueError:
        return "a field's value is text with a UTF-8 encoding"
    if field is ProfileField.TIME_ZONE:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError, ValueError, OSError:
            # `OSError` too: a long name reaches the file system as a path, and a name
            # it refuses there (ENAMETOOLONG) is no zone either.
            return "a time zone is a name zoneinfo resolves"
    return None


def _checked(value: object, *, name: str) -> str:
    """A non-blank ``str`` with a UTF-8 encoding, or a ``ValueError`` before any I/O."""
    if not isinstance(value, str) or not value.strip():
        msg = f"{name} must be a non-blank str, got {describe_untrusted(value)}"
        raise ValueError(msg)
    try:
        return encodable_text(value)
    except ValueError as exc:
        msg = f"{name} must be text with a UTF-8 encoding"
        raise ValueError(msg) from exc


def _checked_instance[T](value: object, kind: type[T], *, name: str) -> T:
    """``value`` where it is a ``kind``, or a ``ValueError`` before any I/O."""
    if not isinstance(value, kind):
        msg = f"{name} must be a {kind.__name__}, got {describe_untrusted(value)}"
        raise ValueError(msg)
    return value


def _validated[M: BaseModel](value: object, kind: type[M], *, name: str) -> M:
    """``value`` as a ``kind`` whose every field passes validation, or a ``ValueError``.

    An instance is not proof of its own validity: ``model_copy(update=…)`` and
    ``model_construct`` skip validation, and a record the store committed from one would
    fail to read back, which would leave the person model unreadable (§10:5). So the
    instance's contents are validated again, nested models included, before any I/O.
    """
    held = _checked_instance(value, kind, name=name)
    try:
        return kind.model_validate(held.model_dump())
    except ValidationError as exc:
        msg = f"{name} is not a valid {kind.__name__}"
        raise ValueError(msg) from exc


def _checked_value(value: object) -> str | None:
    """A field's new value: ``None``, or a ``str``; anything else before any I/O."""
    if value is not None and not isinstance(value, str):
        msg = f"value must be a str or None, got {describe_untrusted(value)}"
        raise ValueError(msg)
    return value


def _checked_rule_score(score: object) -> Score | None:
    """A changing write's score: ``None``, or one :func:`checked_stamps` admits, before I/O."""
    return None if score is None else checked_stamps(score)


def _refused(
    refusal: PersonModelRefusal, *, reason: str | None = None, record_id: str | None = None
) -> PersonModelWrite:
    return PersonModelWrite(
        kind=PersonModelWriteKind.REFUSED, refusal=refusal, reason=reason, record_id=record_id
    )


def _instant(value: datetime) -> str:
    """An instant as the file holds it: ISO 8601 text, in UTC."""
    return value.astimezone(UTC).isoformat()


def _corrupt(what: str) -> PersonModelStoreError:
    """The store fault a row that does not make its record is (§10:2's reads)."""
    return PersonModelStoreError(f"a stored {what} row is corrupt")


def _person_from(row: Sequence[Any]) -> Person:
    try:
        return Person.model_validate({"id": row[0], "role": row[1], "created_at": row[2]})
    except ValidationError as exc:
        raise _corrupt("person") from exc


def _score_from(value: object) -> Score:
    """A stored score, read strictly: JSON text a :class:`Score` validates from.

    Its stamps are judged as a write's are (:func:`checked_stamps`, ADR-0417 §10:1,
    §10:2), so a stored score naming a person other than the owner, as a speaker or among
    a stamp's viewers, is read as a corrupt row, and no later write commits it again.

    Raises:
        ValueError: If it is missing, is no score (a ``ValidationError``), or holds a
            stamp :func:`checked_stamps` refuses, which every caller reads as a corrupt
            row, never as anyone's.
        TypeError: If it is not text.
    """
    if not isinstance(value, str):
        msg = f"a stored score is JSON text, got {describe_untrusted(value)}"
        raise TypeError(msg)
    return checked_stamps(Score.model_validate_json(value))


def _score_text(score: Score) -> str:
    """A score as its column holds it: its JSON text."""
    return score.model_dump_json()


#: The hub's score: its stamp alone (ADR-0417 §4:11), what code alone writes.
_HUB_SCORE: Final = Score.of(HUB_STAMP)


#: How a say and a level are stored and read: each as its JSON text (ADR-0395 §4:1).
_SAY: Final[TypeAdapter[SayField]] = TypeAdapter(SayField)
_LEVEL: Final[TypeAdapter[LevelField]] = TypeAdapter(LevelField)


def _say_from(value: object) -> SayField:
    """A stored say, read strictly: JSON text a say field validates from.

    Raises:
        ValidationError: If it is no say, which every caller reads as a corrupt row.
        TypeError: If it is missing or not text, read the same way, never as anyone's.
    """
    if not isinstance(value, str):
        msg = f"a stored say is JSON text, got {describe_untrusted(value)}"
        raise TypeError(msg)
    return _SAY.validate_json(value)


def _level_from(value: object) -> LevelField:
    """A stored level, read strictly: JSON text a level field validates from.

    Raises:
        ValidationError: If it is no level, which every caller reads as a corrupt row.
        TypeError: If it is missing or not text, read the same way.
    """
    if not isinstance(value, str):
        msg = f"a stored level is JSON text, got {describe_untrusted(value)}"
        raise TypeError(msg)
    return _LEVEL.validate_json(value)


def _said_text(say: SayField, level: LevelField) -> tuple[str, str]:
    """A say and a level as their columns hold them."""
    return _SAY.dump_json(say).decode(), _LEVEL.dump_json(level).decode()


def _change_from(row: Sequence[Any]) -> ProfileChange:
    try:
        return ProfileChange(
            person_id=row[0],
            field=row[1],
            old=row[2],
            new=row[3],
            at=row[4],
            act=PersonModelAct.model_validate_json(row[5]),
            suggestion_id=row[6],
            score=_score_from(row[7]),
        )
    except (ValueError, TypeError) as exc:
        raise _corrupt("change-log") from exc


def _pin_from(row: Sequence[Any]) -> Pin:
    try:
        return Pin(
            id=row[0],
            person_id=row[1],
            memory_id=row[2],
            pinned_at=row[3],
            act=PersonModelAct.model_validate_json(row[4]),
            removed_at=row[5],
            score=_score_from(row[6]),
        )
    except (ValueError, TypeError) as exc:
        raise _corrupt("pin") from exc


def _mark_from(row: Sequence[Any]) -> StyleMark:
    try:
        return StyleMark.model_validate(
            {
                "id": row[0],
                "person_id": row[1],
                "memory_id": row[2],
                "marked_at": row[3],
                "removed_at": row[4],
                "score": _score_from(row[5]),
            }
        )
    except (ValueError, TypeError) as exc:
        raise _corrupt("style mark") from exc


def _suggestion_from(row: Sequence[Any]) -> PersonSuggestion:
    try:
        return PersonSuggestion(
            id=row[0],
            person_id=row[1],
            proposed=ProposedSuggestion.model_validate_json(row[2]),
            recorded_at=row[3],
            state=row[4],
            decided_at=row[5],
            score=_score_from(row[6]),
        )
    except (ValueError, TypeError) as exc:
        raise _corrupt("suggestion") from exc


def _profile_from(rows: Sequence[Sequence[Any]], person: Sequence[Any]) -> Profile:
    """A person's profile: their set fields' rows, and their person's row's score.

    Each field's row is its field, its value and its part's score (ADR-0419 §2:3); the
    person's row is read as :data:`_PERSON_COLUMNS` gives it, its score last. A profile
    whose score is not its parts' with the hub's stamp is corrupt (§2:4).
    """
    try:
        fields: dict[str, object] = {ProfileField(row[0]).value: row[1] for row in rows}
        parts = tuple(
            ProfilePart(field=ProfileField(row[0]), score=_score_from(row[2])) for row in rows
        )
        return Profile.model_validate({**fields, "parts": parts, "score": _score_from(person[3])})
    except (ValidationError, ValueError, TypeError) as exc:
        raise _corrupt("field") from exc


def _upgraded_score(person_id: object) -> str | None:
    """The score version 1's upgrade writes on a record keyed by ``person_id`` (§4:6).

    Its home's people, set by derivation with no instant, so no record from before the
    upgrade is anyone's; ``None`` where the id reads as no person's home, left for the read
    to refuse as corrupt rather than read as anyone's (ADR-0383 §5:3).
    """
    home = _home_of(person_id)
    return None if home is None else home_score(home, at=None).model_dump_json()


def _upgraded_said(person_id: object, *, outside: bool) -> tuple[str, str] | None:
    """The say and level version 2's upgrade writes on a record keyed by ``person_id``.

    ADR-0395 §3's last row: its home's people's say, never a stranger's, and weak where
    ``outside`` says it rests on outside content, lowering nothing otherwise; as their
    columns hold them. ``None`` where the id reads as no person's home, or one with no say
    of its people, left for the read to refuse as corrupt rather than read as anyone's.
    """
    home = _home_of(person_id)
    if home is None:
        return None
    try:
        say = home_say(home)
    except ValueError:
        return None
    return _said_text(say, weak_where(outside))


def _fields_said(conn: sqlite3.Connection, person_id: object) -> tuple[SayField, LevelField] | None:
    """The profile's say and level from its fields as they stand (ADR-0400 §2).

    Each field holding a value counts at its latest logged change's say and level, as the
    change log holds them in the order written; one holding none adds no one and lowers
    nothing. They are taken together by ADR-0407 §5:2's one fold
    (:func:`~ai_assistant.core.types.said_taken_together`): their people together, a
    stranger where any holds one, and the lowest of the levels of the changes that name a
    person, so a change holding anyone's voice alone lowers no level beside one that names
    a person.

    Returns:
        The two, or ``None`` where a field holds a value no change with a readable say
        and level logged, which no release writes.
    """
    texts: list[tuple[SayField, LevelField]] = []
    for (field,) in conn.execute(
        "SELECT field FROM fields WHERE person_id = ?", (person_id,)
    ).fetchall():
        row = conn.execute(
            "SELECT say, level FROM changes WHERE person_id = ? AND field = ? "
            "ORDER BY seq DESC LIMIT 1",
            (person_id, field),
        ).fetchone()
        if row is None:
            return None
        try:
            texts.append((_say_from(row[0]), _level_from(row[1])))
        except ValidationError, TypeError:
            return None
    return said_taken_together(texts)


def _stored_mark(proposed: object) -> bool | None:
    """Whether a stored suggestion rests on outside content (ADR-0338 §7:9).

    ``None`` where its stored proposal does not decode: no release wrote such a row, and
    the read refuses it as corrupt.
    """
    if not isinstance(proposed, str):
        return None
    try:
        return ProposedSuggestion.model_validate_json(proposed).rests_on_outside_content
    except ValidationError:
        return None


#: What a suggestion proposes, as the four columns its equality reads: its kind, field,
#: value and memory (``ProposedSuggestion.equals``).
type _Proposal = tuple[str, str | None, str | None, str | None]


def _proposal(proposed: ProposedSuggestion) -> _Proposal:
    field = None if proposed.field is None else proposed.field.value
    return (proposed.kind.value, field, proposed.value, proposed.memory_id)


def _field_proposal(field: ProfileField, value: str) -> _Proposal:
    return (SuggestionKind.FIELD.value, field.value, value, None)


def _pin_proposal(memory_id: str) -> _Proposal:
    return (SuggestionKind.PIN.value, None, None, memory_id)


class SqlitePersonModelStore:
    """The person model, on SQLite (ADR-0338 §10), holding the owner from the start."""

    def __init__(  # noqa: PLR0913 — one keyword per injected seam, the mode with them
        self,
        *,
        path: Path | str,
        field_chars: int,
        seed_time_zone: str | None = None,
        now: Callable[[], datetime] = _utcnow,
        new_id: Callable[[str], str] = _random_id,
        sight_mode: SightMode = SightMode.COUNT,  # noqa: ARG002 — read by nothing (ADR-0420 §6:10)
    ) -> None:
        """Open the store at ``path``, creating it, the owner and the seed if it is new.

        Args:
            path: Database file path, or ``":memory:"`` for an ephemeral store.
            field_chars: The bound on a text field's length (ADR-0338 §3:2), which a
                composition-root constant holds; at least 1.
            seed_time_zone: The owner's zone for the hub's seed (§3:7): the value of
                ``ASSISTANT_TIMEZONE`` where that variable is set, and ``None`` where it
                is not. Written only when the store is first created.
            now: The clock every instant the store records is read from.
            new_id: Mints a record's id from its kind (``pin``, ``mark`` or
                ``suggestion``). An id a held record already carries is minted again.
            sight_mode: Read by nothing from ADR-0420's PI-a (§6:10): a store bound to
                a sight withholds, whatever it is; the last lane removes it.

        Raises:
            ValueError: If ``field_chars`` is not an ``int`` of at least 1, or
                ``seed_time_zone`` is not a valid time zone (§3:2).
            PersonModelStoreError: If the database cannot be opened or prepared, it
                carries tables under another schema version, or the clock's reading
                for the owner's creation is not an aware instant.
        """
        if type(field_chars) is not int or field_chars < 1:
            msg = f"field_chars must be an int of at least 1, got {describe_untrusted(field_chars)}"
            raise ValueError(msg)
        if seed_time_zone is not None:
            fault = _value_fault(ProfileField.TIME_ZONE, seed_time_zone, chars=field_chars)
            if fault is not None:
                msg = f"the seed's time zone is not a valid value: {fault}"
                raise ValueError(msg)
        self._chars = field_chars
        self._seed = seed_time_zone
        # ADR-0026 §2: every reading aware and converted to UTC, checked where it is read.
        self._clock = checked_clock(now, owner="SqlitePersonModelStore")
        self._new_id = new_id
        self._sight: Sight | None = None
        self._path = path if path == ":memory:" else str(Path(path))
        self._lock = asyncio.Lock()
        self._conn = self._setup()

    # --- opening -------------------------------------------------------------------

    def _setup(self) -> sqlite3.Connection:
        """Open the connection, and create the schema, the owner and the seed if new.

        Raises:
            PersonModelStoreError: If the database cannot be opened or prepared, or it
                carries tables under another schema version.
        """
        try:
            # Autocommit, so every transaction is an explicit BEGIN this module
            # controls: the driver's implicit ones are deferred, which would open a
            # read-decide-write member to the interleaving §10:2 forbids.
            conn = sqlite3.connect(self._path, check_same_thread=False, isolation_level=None)
        except (sqlite3.Error, OSError, ValueError) as exc:
            # ``ValueError`` for a path carrying a NUL, which the driver raises
            # rather than a ``sqlite3.Error`` (#1933).
            msg = f"failed to open the person-model store at {self._path!r}: {exc}"
            raise PersonModelStoreError(msg) from exc
        try:
            # Restricted before the first write: SQLite copies the file's mode onto
            # every journal it creates (ADR-0004 §4).
            self._restrict_permissions()
            # The sight's predicates, called from the statements (ADR-0383 §7:3).
            register_score_home(conn)
            with self._transaction("prepare the person-model store", conn=conn) as held:
                self._prepare(held)
        except OSError as exc:
            conn.close()  # never leak the connection when opening fails
            msg = f"failed to open the person-model store at {self._path!r}: {exc}"
            raise PersonModelStoreError(msg) from exc
        except BaseException:
            conn.close()
            raise
        return conn

    def _prepare(self, conn: sqlite3.Connection) -> None:
        """Check the file's version; upgrade it, or create the tables, the owner and the seed.

        Raises:
            PersonModelStoreError: If the file carries tables under another version, or
                the clock's reading for the owner's creation is not an aware instant.
        """
        tables = conn.execute("SELECT count(*) FROM sqlite_master WHERE type = 'table'").fetchone()
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        # A file is created only where it holds no table and no label. A file at an earlier
        # version is upgraded in place, in this transaction (ADR-0326 §4:1, §4:3). Every other
        # label is refused before anything is written, a table-free file's included: a
        # newer one is a label this code does not understand (ADR-0326 §5:3), and a file
        # that holds tables under any other version, or a label with no tables, is not
        # one any release wrote.
        if tables[0] or version != 0:
            known = {
                UNSCORED_PERSON_MODEL_SCHEMA_VERSION,
                SCORED_PERSON_MODEL_SCHEMA_VERSION,
                SAID_PERSON_MODEL_SCHEMA_VERSION,
                VOICED_PERSON_MODEL_SCHEMA_VERSION,
                PERSON_MODEL_SCHEMA_VERSION,
            }
            if not tables[0] or version not in known:
                msg = (
                    f"the person-model store at {self._path!r} has schema version "
                    f"{version}; this build opens version {PERSON_MODEL_SCHEMA_VERSION} and "
                    f"upgrades versions {UNSCORED_PERSON_MODEL_SCHEMA_VERSION}, "
                    f"{SCORED_PERSON_MODEL_SCHEMA_VERSION}, {SAID_PERSON_MODEL_SCHEMA_VERSION} "
                    f"and {VOICED_PERSON_MODEL_SCHEMA_VERSION}"
                )
                raise PersonModelStoreError(msg)
            if version == UNSCORED_PERSON_MODEL_SCHEMA_VERSION:
                self._upgrade_to_scores(conn)
            if version in {
                UNSCORED_PERSON_MODEL_SCHEMA_VERSION,
                SCORED_PERSON_MODEL_SCHEMA_VERSION,
            }:
                self._upgrade_to_said(conn)
            if version in {
                UNSCORED_PERSON_MODEL_SCHEMA_VERSION,
                SCORED_PERSON_MODEL_SCHEMA_VERSION,
                SAID_PERSON_MODEL_SCHEMA_VERSION,
            }:
                self._upgrade_to_voices(conn)
            if version != PERSON_MODEL_SCHEMA_VERSION:
                self._upgrade_to_stamps(conn)
            return
        created = self._now()
        seed = None if self._seed is None else (created, self._seed)
        self._create(conn, created=_instant(created), seed=seed)
        # No value is logged: a seeded field is the owner's, and the change log holds it.
        _log.info("person_model_created", seeded=self._seed is not None)

    @classmethod
    def _create(
        cls, conn: sqlite3.Connection, *, created: str, seed: tuple[datetime, str] | None
    ) -> None:
        """Create the tables, the owner and, where ``seed`` is given, the hub's seed (§2:1).

        The owner's first profile sets no field and carries the hub's stamp alone
        (ADR-0417 §8:3, ADR-0419 §2:4). The seed's zone is the hub's configuration, which
        code writes, so its change, and the part it sets, carry the hub's stamp (ADR-0414
        §3:6), and the profile's score stays the hub's stamp alone.

        Args:
            conn: The connection, in the preparing transaction.
            created: The owner's creation instant, as the file holds it.
            seed: The seed's instant and zone, or ``None`` for no seed.
        """
        for statement in _SCHEMA:
            conn.execute(statement)
        conn.execute(f"PRAGMA user_version = {PERSON_MODEL_SCHEMA_VERSION}")
        conn.execute(
            f"INSERT INTO persons({_PERSON_COLUMNS}) VALUES (?, ?, ?, ?)",  # noqa: S608 — only constants are interpolated
            (OWNER_PERSON_ID, PersonRole.OWNER.value, created, _score_text(Profile.unset().score)),
        )
        if seed is None:
            return
        at, zone = seed
        cls._insert_change(
            conn,
            ProfileChange(
                person_id=OWNER_PERSON_ID,
                field=ProfileField.TIME_ZONE,
                old=None,
                new=zone,
                at=at,
                act=PersonModelAct(how=PersonActHow.SEED),
                score=_HUB_SCORE,
            ),
        )
        conn.execute(
            "INSERT INTO fields(person_id, field, value, score) VALUES (?, ?, ?, ?)",
            (OWNER_PERSON_ID, ProfileField.TIME_ZONE.value, zone, _score_text(_HUB_SCORE)),
        )
        cls._profile_score_now(conn, OWNER_PERSON_ID)

    @staticmethod
    def _upgrade_to_scores(conn: sqlite3.Connection) -> None:
        """Version 1 to 2, in the caller's transaction (ADR-0393 §4:6, §8:1).

        Each table gains its score column, and every record the file holds, removed and
        decided ones included, is written its home's people, set by derivation with no
        instant (:func:`_upgraded_score`). The change log's guard against an update is
        lifted for this one write and put back as it was, in the same transaction. No
        other byte moves, and nothing is written into the say or the level, which the
        next step, :meth:`_upgrade_to_said`, adds.
        """
        conn.execute("DROP TRIGGER changes_append_only_update")
        for table, column, keyed_by in _SCORE_COLUMNS:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
            rows = conn.execute(f"SELECT seq, {keyed_by} FROM {table}").fetchall()  # noqa: S608 — only constants are interpolated
            conn.executemany(
                f"UPDATE {table} SET {column} = ? WHERE seq = ?",  # noqa: S608 — only constants are interpolated
                [(_upgraded_score(keyed), seq) for seq, keyed in rows],
            )
        conn.execute(_CHANGES_APPEND_ONLY_UPDATE)
        conn.execute(f"PRAGMA user_version = {SCORED_PERSON_MODEL_SCHEMA_VERSION}")
        _log.info("person_model_upgraded", version=SCORED_PERSON_MODEL_SCHEMA_VERSION)

    @staticmethod
    def _upgrade_to_said(conn: sqlite3.Connection) -> None:
        """Version 2 to 3, in the caller's transaction (ADR-0395 §4:5, ADR-0400 §3:2).

        ADR-0395 §4:5's one step for this store, a step of its own, run after
        :meth:`_upgrade_to_scores` where the file was at 1, so the upgrades chain. The
        profile, each change and each suggestion gain their say and level columns
        (:data:`_SAID_COLUMNS`), and every one the file holds, decided and removed ones
        included, is written §3's last row (:func:`_upgraded_said`): its home's people's
        say, never a stranger's (ADR-0391 §2:4), and weak where it rests on outside
        content, lowering nothing otherwise (:func:`~ai_assistant.memory._says_upgrade.
        weak_where`, the memory store's rule):

        - a **suggestion** by its own mark, ADR-0338 §7:9's
          :attr:`~ai_assistant.core.types.ProposedSuggestion.rests_on_outside_content`;
        - a **change** made by accepting a suggestion by that suggestion's mark, as the
          change carries the suggestion's say and level (ADR-0395 §3:6); one naming a
          suggestion whose mark cannot be read is read the lower way, never raised; every
          other change lowers nothing;
        - the **profile** not by §3's last row but as ADR-0400 §3:2 has it: from its fields
          as they stand, each at its latest change as this step labels it
          (:func:`_fields_said`, ADR-0407 §5:2's fold): as every change this step labels
          names its person, weak where a field's present value came from such a change,
          and adding no one and lowering nothing where it holds no value.

        A pin and a style mark carry neither and do not move. A row whose person's id reads
        as no person's home, and a suggestion whose stored proposal does not decode, are left
        with neither, for the read to refuse as the corrupt rows they are, never given
        anyone's say. The change log's guard against an update is lifted for this one write
        and put back as it was, in the same transaction. No other byte moves (ADR-0326
        §4:4). The label then advances, so an older build, which opens 2 and upgrades 1,
        refuses the file (§5:3), and one log event gives the counts (ADR-0395 §6:3).
        """
        conn.execute("DROP TRIGGER changes_append_only_update")
        for table, say_column, level_column in _SAID_COLUMNS:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {say_column} TEXT")
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {level_column} TEXT")
        counts = SaidCounts()
        outside: dict[str, bool | None] = {}
        for seq, person_id, suggestion_id, proposed in conn.execute(
            "SELECT seq, person_id, id, proposed FROM suggestions"
        ).fetchall():
            outside[str(suggestion_id)] = mark = _stored_mark(proposed)
            if mark is None:
                continue
            said = _upgraded_said(person_id, outside=mark)
            if said is not None:
                conn.execute(
                    "UPDATE suggestions SET say = ?, level = ? WHERE seq = ?", (*said, seq)
                )
                counts.count("suggestion", weak_where(mark))
        for seq, person_id, suggestion_id in conn.execute(
            "SELECT seq, person_id, suggestion_id FROM changes"
        ).fetchall():
            # A change an accepted suggestion made carries that suggestion's (§3:6): weak
            # by its mark, and by a mark that cannot be read, since a level is never raised.
            weak = suggestion_id is not None and outside.get(str(suggestion_id)) is not False
            said = _upgraded_said(person_id, outside=weak)
            if said is not None:
                conn.execute("UPDATE changes SET say = ?, level = ? WHERE seq = ?", (*said, seq))
                counts.count("change", weak_where(weak))
        # ADR-0400 §3:2: the profile from its fields as they stand, each at its latest
        # change as this step labelled it, in place of §3's last row.
        for seq, person_id in conn.execute("SELECT seq, id FROM persons").fetchall():
            fields = None if _home_of(person_id) is None else _fields_said(conn, person_id)
            if fields is not None:
                conn.execute(
                    "UPDATE persons SET profile_say = ?, profile_level = ? WHERE seq = ?",
                    (*_said_text(*fields), seq),
                )
                counts.count("profile", fields[1])
        conn.execute(_CHANGES_APPEND_ONLY_UPDATE)
        conn.execute(f"PRAGMA user_version = {SAID_PERSON_MODEL_SCHEMA_VERSION}")
        _log.info("person_model_upgraded", version=SAID_PERSON_MODEL_SCHEMA_VERSION)
        log_said(counts, store=_STORE_CODE)

    @staticmethod
    def _upgrade_to_voices(conn: sqlite3.Connection) -> None:
        """Version 3 to 4, in the caller's transaction (ADR-0407 §11:1, ADR-0401 §3:1).

        ADR-0401's one step for this store, under ADR-0407 §11's rule, run after
        :meth:`_upgrade_to_said` where the file was at 1 or 2, so the upgrades chain. A
        suggestion and a change are records a work, a producer or a person's act wrote,
        never what arrived, so each one the file holds, decided and removed ones included,
        is given its home's people's say at normal, its person's domain's
        (:func:`~ai_assistant.memory._voices_upgrade.homes_said`). The **profile** then
        takes its fields' as ADR-0400 §2:2 gives them, which ADR-0407 §10:2 leaves standing:
        each field holding a value at its latest change as this step leaves it
        (:func:`_fields_said`), so its home's people's at normal where a field holds a
        value, and adding no one and lowering nothing where none does. **Only the say and
        level columns move**, and only where they change: no mark a suggestion's proposal
        carries. A row :meth:`_upgrade_to_said` left with neither, one either of whose does
        not read as one, and one whose person's id gives no say a write may carry, stay as
        they are, for the read to judge as before, and so does a profile whose fields
        :func:`_fields_said` cannot read. The change log's guard against an update is lifted
        for this one write and put back as it was, in the same transaction. The label then
        advances, so an older build, which opens 3 and upgrades 1 and 2, refuses the file
        (ADR-0326 §5:3), and one log event gives the counts (ADR-0407 §11:4).
        """
        counts = VoicesCounts()
        conn.execute("DROP TRIGGER changes_append_only_update")
        for table, kind in (("suggestions", "suggestion"), ("changes", "change")):
            for seq, person_id, say, level in conn.execute(
                f"SELECT seq, person_id, say, level FROM {table} ORDER BY seq"  # noqa: S608 — only constants are interpolated
            ).fetchall():
                held = read_said(say, level, column=True)
                home = homes_said(_home_of(person_id))
                if held is None or home is None:
                    continue
                if counts.count(kind, before=held, after=home):
                    conn.execute(
                        f"UPDATE {table} SET say = ?, level = ? WHERE seq = ?",  # noqa: S608 — only constants are interpolated
                        (*said_text(home), seq),
                    )
        for seq, person_id, say, level in conn.execute(
            "SELECT seq, id, profile_say, profile_level FROM persons ORDER BY seq"
        ).fetchall():
            fields = None if _home_of(person_id) is None else _fields_said(conn, person_id)
            held = read_said(say, level, column=True)
            if fields is None or held is None:
                continue
            if counts.count("profile", before=held, after=fields):
                conn.execute(
                    "UPDATE persons SET profile_say = ?, profile_level = ? WHERE seq = ?",
                    (*said_text(fields), seq),
                )
        conn.execute(_CHANGES_APPEND_ONLY_UPDATE)
        conn.execute(f"PRAGMA user_version = {VOICED_PERSON_MODEL_SCHEMA_VERSION}")
        _log.info("person_model_upgraded", version=VOICED_PERSON_MODEL_SCHEMA_VERSION)
        log_voices(counts, store=_STORE_CODE)

    @classmethod
    def _upgrade_to_stamps(cls, conn: sqlite3.Connection) -> None:
        """Version 4 to 5, in the caller's transaction: ADR-0417's format step (§8:3).

        Run after every earlier step, in order (§8:8), and decoding no record. Under the
        owner's ruling recorded on issue #3998 (§8:6), every record the file holds is
        dropped, and the store is left at its new label as :meth:`_create` first creates
        it: every table the file holds dropped, any no build of this store made among them,
        the store's made again, and the owner kept, as created, with a profile that sets no
        field and carries the hub's stamp alone. The hub's seed is not written again: it is
        written once, when a store is first created (ADR-0338 §3:7).
        A file that holds no owner, one :meth:`clear` emptied, holds no one after it, as
        before. The label then advances, so an older build, which opens 4, refuses the file
        (ADR-0326 §5:3), and one log event gives how many records went.
        """
        owner = conn.execute(
            "SELECT created_at FROM persons WHERE id = ?", (OWNER_PERSON_ID,)
        ).fetchone()
        dropped = 0
        # Every table and virtual table the file lists, a virtual table's shadow tables
        # left out: dropping the virtual table drops them with it, and they hold its rows.
        names = [
            str(row[1])
            for row in conn.execute("PRAGMA main.table_list").fetchall()
            if row[2] in {"table", "virtual"} and not str(row[1]).startswith("sqlite_")
        ]
        for name in names:
            # A quoted identifier, its own quotes doubled, so any name SQLite holds drops.
            table = '"' + name.replace('"', '""') + '"'
            dropped += conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # noqa: S608 — a name the file itself lists, quoted
            conn.execute(f"DROP TABLE {table}")
        if owner is None:
            for statement in _SCHEMA:
                conn.execute(statement)
            conn.execute(f"PRAGMA user_version = {PERSON_MODEL_SCHEMA_VERSION}")
        else:
            cls._create(conn, created=str(owner[0]), seed=None)
        _log.info(
            "person_model_upgraded",
            version=PERSON_MODEL_SCHEMA_VERSION,
            dropped=dropped,
            owner_kept=owner is not None,
        )

    def _restrict_permissions(self) -> None:
        """Make the database file and any sidecar beside it owner-only (ADR-0004 §4).

        A missing sidecar is the ordinary case, and a *symlink* under a sidecar's
        name is skipped rather than followed, since ``chmod`` follows links.
        """
        if self._path == ":memory:":
            return
        database = Path(self._path)
        database.chmod(_OWNER_ONLY)
        for suffix in _SIDECARS:
            sidecar = database.with_name(database.name + suffix)
            if sidecar.is_symlink():
                continue
            with contextlib.suppress(FileNotFoundError):
                sidecar.chmod(_OWNER_ONLY)

    def close(self) -> None:
        """Close the underlying database connection."""
        self._conn.close()

    # --- a store bound to a sight (ADR-0383 §7, §11) --------------------------------

    def bound(self, sight: Sight) -> SqlitePersonModelStore:
        """This store, bound to ``sight`` (ADR-0383 §7:1); the Protocol states the rest.

        A shallow copy sharing this store's connection and lock by reference, with the
        sight set: the meet of the one it was already bound to, where it was (§6:6). It
        opens nothing, and closing either closes both. It withholds, whatever mode it was
        built in (ADR-0420 §6:10).

        Raises:
            ValueError: If this store is already bound to a sight of another reader or
                activation.
        """
        view = copy.copy(self)
        view._sight = sight if self._sight is None else self._sight.meet(sight)
        return view

    def _withholding(self) -> Sight | None:
        """The sight this store withholds by, where it is bound."""
        return self._sight

    def _seen(self, column: str) -> tuple[str, list[object]]:
        """Whether the sight holds ``column``'s person; ``1`` where nothing is held back.

        ADR-0442 §9:3 (:meth:`~ai_assistant.core.types.Sight.holds_person`): a person,
        and their profile with them until PI-b (§9:4).
        """
        sight = self._withholding()
        if sight is None:
            return "1", []
        return held_person_sql(sight, column=column)

    def _seen_own(self) -> tuple[str, list[object]]:
        """Whether the sight holds a part's, change's, pin's, mark's or suggestion's row.

        ADR-0442 §9:4, ADR-0454 §2:1: a profile's part, a ``fields`` row, among them.

        Held with its person (:meth:`_seen` over ``person_id``) and also by its own
        stamps, its ``score`` column's
        (:func:`~ai_assistant.memory._home_columns.seen_by_score_sql`); under
        ``export_domain``'s domain bound it goes with its person, tested against that
        bound by the person's domain (ADR-0456 §2:1,
        :meth:`~ai_assistant.core.types.Sight.sees_carried`). ``1`` where nothing is held
        back.
        """
        sight = self._withholding()
        if sight is None:
            return "1", []
        person, person_params = held_person_sql(sight, column="person_id")
        if any(bound.kind is SightBoundKind.DOMAIN for bound in sight.bounds):
            stamps, stamps_params = carried_by_score_sql(
                sight, column="score", kind=f"'{RecordHomeKind.PERSON.value}'", home_id="person_id"
            )
        else:
            stamps, stamps_params = seen_by_score_sql(sight, column="score")
        return f"({person} AND {stamps})", [*person_params, *stamps_params]

    def _sees_own(self, score: object, person_id: str) -> bool:
        """Whether this store, as bound, sees a part, change, pin, mark or suggestion's stamps.

        Its person being held is the caller's (:meth:`_holds`). Unbound, every one. As
        :meth:`_seen_own`, by ``Sight.sees_carried`` with the person's domain (ADR-0456
        §2:1).
        """
        sight = self._withholding()
        return sight is None or sight.sees_carried(
            stored_score(score), RecordHome.person(person_id)
        )

    # --- internals -----------------------------------------------------------------

    def _transaction(
        self, what: str, *, immediate: bool = True, conn: sqlite3.Connection | None = None
    ) -> AbstractContextManager[sqlite3.Connection]:
        """Run the block inside one transaction, translating backend failures.

        ``IMMEDIATE`` takes the write lock up front, so the read each write decides on
        cannot be interleaved by another writer, in this process or another: that is
        §10:2's one step.

        Raises:
            PersonModelStoreError: If the backend fails at any point.
        """
        return transaction(
            conn or self._conn, what, error=PersonModelStoreError, immediate=immediate
        )

    async def _run[T](self, fn: Callable[..., T], /, *args: object) -> T:
        """Run one member's SQL under the lock, in a worker thread the lock outlives."""
        async with self._lock:
            return await _run_to_completion(fn, *args)

    def _now(self) -> datetime:
        """One reading of the clock, taken before the write it dates changes anything.

        Raises:
            PersonModelStoreError: If the reading is not an aware instant (ADR-0026 §4).
        """
        try:
            return self._clock()
        except ClockReadingError as exc:
            msg = f"the person-model store cannot record its clock's reading: {exc}"
            raise PersonModelStoreError(msg) from exc

    def _mint(self, conn: sqlite3.Connection, kind: str) -> str:
        """A new record's id that no pin, mark or suggestion carries, removed ones included.

        Raises:
            PersonModelStoreError: If the factory kept minting a held id, or minted
                something that is not a non-blank encodable id.
        """
        for _ in range(_MINT_BUDGET):
            try:
                minted = _checked(self._new_id(kind), name="a minted id")
            except ValueError as exc:
                msg = f"the person-model store minted an id that is not one: {kind}"
                raise PersonModelStoreError(msg) from exc
            held = conn.execute(
                "SELECT 1 FROM pins WHERE id = ?1 UNION ALL SELECT 1 FROM marks WHERE id = ?1 "
                "UNION ALL SELECT 1 FROM suggestions WHERE id = ?1 LIMIT 1",
                (minted,),
            ).fetchone()
            if held is None:
                return minted
        msg = f"the person-model store minted a held {kind} id {_MINT_BUDGET} times running"
        raise PersonModelStoreError(msg)

    def _holds(self, conn: sqlite3.Connection, person_id: str) -> bool:
        """Whether this store holds ``person_id``: a bound one withholding, only where seen.

        A write naming a person it does not hold is refused as for one never held
        (ADR-0383 §7:5, §8:2).
        """
        sight = self._withholding()
        if sight is not None and (_home_of(person_id) is None or not sight.holds_person(person_id)):
            return False
        return (
            conn.execute("SELECT 1 FROM persons WHERE id = ?", (person_id,)).fetchone() is not None
        )

    def _held_value(
        self, conn: sqlite3.Connection, person_id: str, field: ProfileField
    ) -> str | None:
        """The value ``field`` holds, where this store, as bound, holds its part.

        ADR-0454 §5:1, §5:2: a field whose part the sight does not hold is, to a write's
        check and its change's ``old``, a field holding no value, so no value of that part
        is read into either.
        """
        row = conn.execute(
            "SELECT value, score FROM fields WHERE person_id = ? AND field = ?",
            (person_id, field.value),
        ).fetchone()
        if row is None or not self._sees_own(row[1], person_id):
            return None
        return str(row[0])

    def _held_profile(self, rows: Sequence[Sequence[Any]], person: Sequence[Any]) -> Profile:
        """A person's profile as this store, as bound, holds it (ADR-0454 §2:1).

        Every field's row is read and checked against the person's stored score, which is
        every row's (:func:`_profile_from`, :meth:`_profile_score_now`); each part the sight
        does not hold by its score is then left out, the profile's score with it
        (:meth:`~ai_assistant.core.types.Profile.without`). Under ``export_domain``'s domain
        bound a part goes with its person, tested against that bound by the person's domain
        and against every other bound by its own score (ADR-0456 §2:1, as :meth:`_sees_own`
        tests a change, pin, mark or suggestion). Unbound, every part.
        """
        profile = _profile_from(rows, person)
        sight = self._withholding()
        if sight is None:
            return profile
        home = RecordHome.person(str(person[0]))
        return profile.without(
            one.field for one in profile.parts if not sight.sees_carried(one.score, home)
        )

    @staticmethod
    def _insert_change(conn: sqlite3.Connection, change: ProfileChange) -> None:
        conn.execute(
            f"INSERT INTO changes({_CHANGE_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",  # noqa: S608 — only constants are interpolated
            (
                change.person_id,
                change.field.value,
                change.old,
                change.new,
                _instant(change.at),
                change.act.model_dump_json(),
                change.suggestion_id,
                _score_text(change.score),
            ),
        )

    @staticmethod
    def _held_score(conn: sqlite3.Connection, table: str, where: str, key: str) -> Score:
        """The score one held row carries, read strictly.

        Raises:
            PersonModelStoreError: If the row holds none that reads as a score.
        """
        row = conn.execute(
            f"SELECT score FROM {table} WHERE {where} = ?",  # noqa: S608 — only constants are interpolated
            (key,),
        ).fetchone()
        try:
            return _score_from(None if row is None else row[0])
        except (ValueError, TypeError) as exc:
            raise _corrupt(table) from exc

    def _together_into(
        self, conn: sqlite3.Connection, table: str, key: str, score: Score | None
    ) -> None:
        """Give one held row, by id, its score and ``score`` together (ADR-0417 §4:5).

        ``None`` adds nothing, and writes nothing.

        Raises:
            PersonModelStoreError: If the row holds no score that reads as one.
        """
        if score is None:
            return
        held = scores_together(self._held_score(conn, table, "id", key), score)
        conn.execute(
            f"UPDATE {table} SET score = ? WHERE id = ?",  # noqa: S608 — only constants are interpolated
            (_score_text(held), key),
        )

    @staticmethod
    def _profile_score_now(conn: sqlite3.Connection, person_id: str) -> None:
        """Set the profile's score from its parts as they stand (ADR-0419 §2:4).

        Its parts' scores, each field's beside its value, and the hub's stamp taken
        together, run in the same step as the write that changed a field.

        Raises:
            PersonModelStoreError: If a field holds a part's score that does not read as one.
        """
        try:
            parts = tuple(
                ProfilePart(field=ProfileField(field), score=_score_from(score))
                for field, score in conn.execute(
                    "SELECT field, score FROM fields WHERE person_id = ?", (person_id,)
                ).fetchall()
            )
        except (ValidationError, ValueError, TypeError) as exc:
            raise _corrupt("field") from exc
        conn.execute(
            "UPDATE persons SET score = ? WHERE id = ?",
            (_score_text(profile_score(parts)), person_id),
        )

    def _decided_narrowed(self, conn: sqlite3.Connection, key: str, score: Score | None) -> None:
        """Narrow one suggestion a write decides, by id, to the privacy of ``score``.

        ADR-0443 §4:1 and §8:1: the decision narrows the suggestion as ADR-0436 §2:1 and
        §2:2 have it (:func:`~ai_assistant.core.types.narrowed_to_the_meet`), a stamp under
        each of its own speakers with that privacy and the hub's hold where those cannot
        carry it, and takes in no stamp of ``score``: its persons, Unknown and their
        sureness stay what they were, and no stored stamp is dropped (ADR-0417 §4:5).
        ``None`` narrows nothing, and writes nothing.

        Raises:
            PersonModelStoreError: If the row holds no score that reads as one.
        """
        if score is None:
            return
        held = self._held_score(conn, "suggestions", "id", key)
        conn.execute(
            "UPDATE suggestions SET score = ? WHERE id = ?",
            (_score_text(narrowed_to_the_meet(held, privacy_of(score))), key),
        )

    def _accept_equal(
        self,
        conn: sqlite3.Connection,
        person_id: str,
        at: datetime,
        proposal: _Proposal,
        score: Score,
    ) -> None:
        """Mark every pending suggestion equal to ``proposal`` accepted (§8:9).

        Each narrows to the privacy of ``score``, the accepting write's, and takes in no
        stamp of it (ADR-0443 §4:1, §8:1; :meth:`_decided_narrowed`). Only one this store,
        as bound, holds by its stamps is taken up (ADR-0442 §9:4, ADR-0383 §7:5).

        Raises:
            PersonModelStoreError: If such a suggestion holds no score that reads as one.
        """
        own, own_params = self._seen_own()
        accepted = conn.execute(
            "SELECT id FROM suggestions WHERE person_id = ? AND state = ? "  # noqa: S608 — module text; values bound
            f"AND kind = ? AND field IS ? AND value IS ? AND memory_id IS ? AND {own} "
            "ORDER BY seq",
            (person_id, SuggestionState.PENDING.value, *proposal, *own_params),
        ).fetchall()
        for (suggestion_id,) in accepted:
            self._decided_narrowed(conn, suggestion_id, score)
            conn.execute(
                "UPDATE suggestions SET state = ?, decided_at = ? WHERE id = ?",
                (SuggestionState.ACCEPTED.value, _instant(at), suggestion_id),
            )

    # --- reads ---------------------------------------------------------------------

    async def read(self, person_id: str) -> PersonModel | None:
        """Read one person's model: their profile, change log, pins, marks and suggestions.

        Raises:
            ValueError: If ``person_id`` is blank.
            PersonModelStoreError: If the store cannot be read, or a row is corrupt.
        """
        person = _checked(person_id, name="person_id")
        return await self._run(self._read_sync, person)

    def _read_sync(self, person_id: str) -> PersonModel | None:
        with self._transaction("read a person's model", immediate=False) as conn:
            if not self._holds(conn, person_id):
                return None
            row = conn.execute(
                f"SELECT {_PERSON_COLUMNS} FROM persons WHERE id = ?",  # noqa: S608 — only constants are interpolated
                (person_id,),
            ).fetchone()
            if row is None:  # pragma: no cover — held a statement ago, in this transaction
                return None
            where = (person_id,)
            fields = conn.execute(
                "SELECT field, value, score FROM fields WHERE person_id = ?", where
            ).fetchall()
            # ADR-0442 §9:4: each change, pin, mark and suggestion also by its own stamps.
            own, own_params = self._seen_own()
            changes = conn.execute(
                f"SELECT {_CHANGE_COLUMNS} FROM changes WHERE person_id = ? AND {own} "  # noqa: S608 — module text; values bound
                "ORDER BY seq",
                (*where, *own_params),
            ).fetchall()
            pins = conn.execute(
                f"SELECT {_PIN_COLUMNS} FROM pins WHERE person_id = ? AND {own} ORDER BY seq",  # noqa: S608 — module text; values bound
                (*where, *own_params),
            ).fetchall()
            marks = conn.execute(
                f"SELECT {_MARK_COLUMNS} FROM marks WHERE person_id = ? AND {own} ORDER BY seq",  # noqa: S608 — module text; values bound
                (*where, *own_params),
            ).fetchall()
            pending = conn.execute(
                f"SELECT {_SUGGESTION_COLUMNS} FROM suggestions "  # noqa: S608 — module text; values bound
                f"WHERE person_id = ? AND state = ? AND {own} ORDER BY seq",
                (person_id, SuggestionState.PENDING.value, *own_params),
            ).fetchall()
        return PersonModel(
            person=_person_from(row),
            profile=self._held_profile(fields, row),
            changes=tuple(_change_from(one) for one in changes),
            pins=tuple(_pin_from(one) for one in pins),
            style_marks=tuple(_mark_from(one) for one in marks),
            suggestions=tuple(_suggestion_from(one) for one in pending),
        )

    async def export(self) -> PersonModelExport:
        """Return every record the store holds, from one consistent reading (§10:5).

        Raises:
            PersonModelStoreError: If the store cannot be read, or a row is corrupt.
        """
        return await self._run(self._export_sync)

    def _export_sync(self) -> PersonModelExport:
        fields_own, fields_params = self._seen("person_id")
        own, own_params = self._seen_own()
        person, person_params = self._seen("id")
        with self._transaction("export the person model", immediate=False) as conn:
            persons = conn.execute(
                f"SELECT {_PERSON_COLUMNS} FROM persons WHERE {person} "  # noqa: S608 — module text; values bound
                "ORDER BY seq",
                person_params,
            ).fetchall()
            fields = conn.execute(
                f"SELECT person_id, field, value, score FROM fields WHERE {fields_own}",  # noqa: S608 — module text; values bound
                fields_params,
            ).fetchall()
            changes = conn.execute(
                f"SELECT {_CHANGE_COLUMNS} FROM changes WHERE {own} ORDER BY seq",  # noqa: S608 — module text; values bound
                own_params,
            ).fetchall()
            pins = conn.execute(
                f"SELECT {_PIN_COLUMNS} FROM pins WHERE {own} ORDER BY seq",  # noqa: S608 — module text; values bound
                own_params,
            ).fetchall()
            marks = conn.execute(
                f"SELECT {_MARK_COLUMNS} FROM marks WHERE {own} ORDER BY seq",  # noqa: S608 — module text; values bound
                own_params,
            ).fetchall()
            suggestions = conn.execute(
                f"SELECT {_SUGGESTION_COLUMNS} FROM suggestions WHERE {own} ORDER BY seq",  # noqa: S608 — module text; values bound
                own_params,
            ).fetchall()
        people = [(_person_from(row), row) for row in persons]
        return PersonModelExport(
            persons=tuple(one for one, _ in people),
            profiles=tuple(
                (one.id, self._held_profile([row[1:] for row in fields if row[0] == one.id], held))
                for one, held in people
            ),
            changes=tuple(_change_from(row) for row in changes),
            pins=tuple(_pin_from(row) for row in pins),
            style_marks=tuple(_mark_from(row) for row in marks),
            suggestions=tuple(_suggestion_from(row) for row in suggestions),
        )

    async def clear(self) -> int:
        """Erase every record the store holds, the owner included (§10:5).

        Person by person, each with every record of them. Bound, a person who keeps a
        part of their profile, a change, pin, mark or suggestion its sight does not hold is
        left whole and not counted (ADR-0456 §7:1, a part reached from PI-b2). A change,
        pin, mark or suggestion whose person row is missing, which only a file breaking the
        store's invariant holds, is not erased.

        Returns:
            How many records went: each person and their profile, and every change-log
            entry, pin, mark and suggestion.

        Raises:
            PersonModelStoreError: If the store cannot be written.
        """
        return await self._run(self._clear_sync)

    def _clear_sync(self) -> int:
        # ADR-0442 §9:3, §9:4: a person it holds is erased whole, with every record of
        # them; a record of a person never outlives them (the change log's trigger). Bound,
        # a person who keeps a part, change, pin, mark or suggestion its sight does not hold
        # is left whole, uncounted, as one never written (ADR-0456 §7:1, a part reached from
        # PI-b2; ADR-0383 §7:2, §7:5, §8:1), as the owner's delete leaves a conversation
        # keeping a message it does not hold (ADR-0452 §3:2).
        person, person_params = self._seen("id")
        own, own_params = self._seen_own()
        with self._transaction("clear the person model") as conn:
            held = [
                str(row[0])
                for row in conn.execute(
                    f"SELECT id FROM persons WHERE {person}",  # noqa: S608 — module text; values bound
                    person_params,
                ).fetchall()
            ]
            whole = [
                person_id
                for person_id in held
                if not any(
                    conn.execute(
                        f"SELECT 1 FROM {table} WHERE person_id = ? AND NOT {own} LIMIT 1",  # noqa: S608 — module text; values bound
                        (person_id, *own_params),
                    ).fetchone()
                    for table in ("fields", "changes", "pins", "marks", "suggestions")
                )
            ]
            erased = 0
            for person_id in whole:
                # The person first: the change log's trigger lets a person's entries go
                # only once the person has.
                conn.execute("DELETE FROM persons WHERE id = ?", (person_id,))
                conn.execute("DELETE FROM fields WHERE person_id = ?", (person_id,))
                erased += 2
                for table in ("changes", "pins", "marks", "suggestions"):
                    erased += conn.execute(
                        f"DELETE FROM {table} WHERE person_id = ?",  # noqa: S608 — only constants are interpolated
                        (person_id,),
                    ).rowcount
            return erased

    # --- the profile (§3) ----------------------------------------------------------

    async def set_field(
        self,
        person_id: str,
        field: ProfileField,
        value: str | None,
        *,
        act: PersonModelAct,
        score: Score,
    ) -> PersonModelWrite:
        """Set or clear one field, logging its change in the same step (§3:2-§3:5).

        Raises:
            TypeError: If ``score`` is no score.
            ValueError: If an argument is malformed, or ``score`` holds a stamp
                :func:`~ai_assistant.core.types.stamp_may_be_stored` refuses.
            PersonModelStoreError: If the store cannot be read or written.
        """
        # ADR-0417 §10:1: judged as handed, before anything is validated again or read.
        held = checked_stamps(score)
        person = _checked(person_id, name="person_id")
        named = _checked_instance(field, ProfileField, name="field")
        written = _checked_value(value)
        made = _validated(act, PersonModelAct, name="act")
        return await self._run(self._set_field_sync, person, named, written, made, held)

    def _set_field_sync(
        self,
        person_id: str,
        field: ProfileField,
        value: str | None,
        act: PersonModelAct,
        score: Score,
    ) -> PersonModelWrite:
        with self._transaction("write a field") as conn:
            if not self._holds(conn, person_id):
                return _refused(PersonModelRefusal.UNKNOWN_PERSON)
            if act.how is PersonActHow.SUGGESTION:
                return _refused(PersonModelRefusal.INVALID_ACT)
            if (fault := _value_fault(field, value, chars=self._chars)) is not None:
                return _refused(PersonModelRefusal.INVALID_VALUE, reason=fault)
            return self._write_field(
                conn, person_id, field, value, act, suggestion_id=None, score=score
            )

    def _write_field(  # noqa: PLR0913 — one write's every part, each named for the log
        self,
        conn: sqlite3.Connection,
        person_id: str,
        field: ProfileField,
        value: str | None,
        act: PersonModelAct,
        *,
        suggestion_id: str | None,
        score: Score,
        accepting: Score | None = None,
    ) -> PersonModelWrite:
        """Write the field and its change-log entry, and accept what it takes up (§8:9).

        The change carries ``score``, and so does the field's part, written beside its
        value in the same step, or unset with it where the field is cleared (ADR-0419
        §2:2, §2:3); the profile's score is then its parts' as they stand with the hub's
        stamp (§2:4, :meth:`_profile_score_now`). Each suggestion the write takes up
        narrows to the privacy of ``accepting`` and takes in no stamp of it (ADR-0443 §4:1,
        :meth:`_accept_equal`): the accepting write's score, ``score`` where none is given.

        ``old`` is the value this store, as bound, holds (ADR-0454 §5:1): where its sight
        does not hold the field's part, none, so a set answers ``written``, logs a change
        holding no ``old`` and writes the row over, value and part, and a clear changes
        nothing; the changes that wrote the part stay in the log under their own stamps.
        """
        old = self._held_value(conn, person_id, field)
        at = self._now()
        if value is not None:
            taken_up = score if accepting is None else accepting
            self._accept_equal(conn, person_id, at, _field_proposal(field, value), taken_up)
        if old == value:
            return PersonModelWrite(kind=_UNCHANGED)
        self._insert_change(
            conn,
            ProfileChange(
                person_id=person_id,
                field=field,
                old=old,
                new=value,
                at=at,
                act=act,
                suggestion_id=suggestion_id,
                score=score,
            ),
        )
        if value is None:
            conn.execute(
                "DELETE FROM fields WHERE person_id = ? AND field = ?", (person_id, field.value)
            )
        else:
            conn.execute(
                "INSERT INTO fields(person_id, field, value, score) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(person_id, field) DO UPDATE SET value = excluded.value, "
                "score = excluded.score",
                (person_id, field.value, value, _score_text(score)),
            )
        self._profile_score_now(conn, person_id)
        return PersonModelWrite(kind=_WRITTEN)

    # --- pins (§4) -----------------------------------------------------------------

    async def add_pin(
        self, person_id: str, memory_id: str, *, act: PersonModelAct, score: Score
    ) -> PersonModelWrite:
        """Pin a memory; a standing pin on it changes nothing (§4:1-§4:2).

        Raises:
            TypeError: If ``score`` is no score.
            ValueError: If an argument is malformed, or ``score`` holds a stamp
                :func:`~ai_assistant.core.types.stamp_may_be_stored` refuses.
            PersonModelStoreError: If the store cannot be read or written.
        """
        held = checked_stamps(score)
        person = _checked(person_id, name="person_id")
        memory = _checked(memory_id, name="memory_id")
        made = _validated(act, PersonModelAct, name="act")
        return await self._run(self._add_pin_sync, person, memory, made, held)

    def _add_pin_sync(
        self, person_id: str, memory_id: str, act: PersonModelAct, score: Score
    ) -> PersonModelWrite:
        with self._transaction("pin a memory") as conn:
            if not self._holds(conn, person_id):
                return _refused(PersonModelRefusal.UNKNOWN_PERSON)
            if act.how not in _PIN_ACTS:
                return _refused(PersonModelRefusal.INVALID_ACT)
            return self._pin(conn, person_id, memory_id, act, score)

    def _pin(
        self,
        conn: sqlite3.Connection,
        person_id: str,
        memory_id: str,
        act: PersonModelAct,
        score: Score,
    ) -> PersonModelWrite:
        at = self._now()
        # ADR-0442 §9:4: a standing pin this store, as bound, does not hold by its stamps
        # is not held, so it neither stops the write nor is named (ADR-0383 §7:5).
        own, own_params = self._seen_own()
        standing = conn.execute(
            "SELECT id FROM pins WHERE person_id = ? AND memory_id = ? "  # noqa: S608 — module text; values bound
            f"AND removed_at IS NULL AND {own}",
            (person_id, memory_id, *own_params),
        ).fetchone()
        if standing is not None:
            self._accept_equal(conn, person_id, at, _pin_proposal(memory_id), score)
            return PersonModelWrite(kind=_UNCHANGED, record_id=str(standing[0]))
        # Built, and so validated, before anything is written; the transaction makes the
        # pin and the acceptance it takes up one step either way (§10:2).
        pin = Pin(
            id=self._mint(conn, "pin"),
            person_id=person_id,
            memory_id=memory_id,
            pinned_at=at,
            act=act,
            score=score,
        )
        conn.execute(
            f"INSERT INTO pins({_PIN_COLUMNS}) VALUES (?, ?, ?, ?, ?, NULL, ?)",  # noqa: S608 — only constants are interpolated
            (
                pin.id,
                person_id,
                memory_id,
                _instant(at),
                act.model_dump_json(),
                _score_text(score),
            ),
        )
        self._accept_equal(conn, person_id, at, _pin_proposal(memory_id), score)
        return PersonModelWrite(kind=_WRITTEN, record_id=pin.id)

    async def remove_pin(
        self, person_id: str, pin_id: str, *, score: Score | None = None
    ) -> PersonModelWrite:
        """Unpin: mark the pin removed, erasing nothing (§4:7).

        Raises:
            TypeError: If ``score`` is neither a score nor ``None``.
            ValueError: If an argument is malformed, or ``score`` holds a stamp
                :func:`~ai_assistant.core.types.stamp_may_be_stored` refuses.
            PersonModelStoreError: If the store cannot be read or written.
        """
        held = _checked_rule_score(score)
        person = _checked(person_id, name="person_id")
        pin = _checked(pin_id, name="pin_id")
        return await self._run(self._remove_sync, "pins", person, pin, held)

    def _remove_sync(
        self, table: str, person_id: str, record_id: str, score: Score | None
    ) -> PersonModelWrite:
        """Mark a pin or a mark removed, keeping it, its score taken with ``score`` (§4:7)."""
        with self._transaction(f"remove from {table}") as conn:
            if not self._holds(conn, person_id):
                return _refused(PersonModelRefusal.UNKNOWN_PERSON)
            row = conn.execute(
                f"SELECT removed_at, score FROM {table} WHERE id = ? AND person_id = ?",  # noqa: S608 — only constants are interpolated
                (record_id, person_id),
            ).fetchone()
            if row is None or not self._sees_own(row[1], person_id):
                # ADR-0442 §9:4: one the sight does not see by its stamps is not held.
                return _refused(PersonModelRefusal.UNKNOWN_RECORD)
            if row[0] is not None:
                return PersonModelWrite(kind=_UNCHANGED, record_id=record_id)
            self._together_into(conn, table, record_id, score)
            conn.execute(
                f"UPDATE {table} SET removed_at = ? WHERE id = ?",  # noqa: S608 — only constants are interpolated
                (_instant(self._now()), record_id),
            )
            return PersonModelWrite(kind=_WRITTEN, record_id=record_id)

    # --- style marks (§5:3) --------------------------------------------------------

    async def add_style_mark(
        self, person_id: str, memory_id: str, *, score: Score
    ) -> PersonModelWrite:
        """Mark a memory, unless it is marked or its mark was removed (§5:3, §9:4).

        Raises:
            TypeError: If ``score`` is no score.
            ValueError: If an argument is malformed, or ``score`` holds a stamp
                :func:`~ai_assistant.core.types.stamp_may_be_stored` refuses.
            PersonModelStoreError: If the store cannot be read or written.
        """
        held = checked_stamps(score)
        person = _checked(person_id, name="person_id")
        memory = _checked(memory_id, name="memory_id")
        return await self._run(self._add_mark_sync, person, memory, held)

    def _add_mark_sync(self, person_id: str, memory_id: str, score: Score) -> PersonModelWrite:
        with self._transaction("mark a memory") as conn:
            if not self._holds(conn, person_id):
                return _refused(PersonModelRefusal.UNKNOWN_PERSON)
            # ADR-0442 §9:4: only a mark this store, as bound, holds by its stamps.
            own, own_params = self._seen_own()
            existing = conn.execute(
                f"SELECT id FROM marks WHERE person_id = ? AND memory_id = ? AND {own} "  # noqa: S608 — module text; values bound
                "ORDER BY seq LIMIT 1",
                (person_id, memory_id, *own_params),
            ).fetchone()
            if existing is not None:
                return PersonModelWrite(kind=_UNCHANGED, record_id=str(existing[0]))
            minted = self._mint(conn, "mark")
            conn.execute(
                f"INSERT INTO marks({_MARK_COLUMNS}) VALUES (?, ?, ?, ?, NULL, ?)",  # noqa: S608 — only constants are interpolated
                (minted, person_id, memory_id, _instant(self._now()), _score_text(score)),
            )
            return PersonModelWrite(kind=_WRITTEN, record_id=minted)

    async def remove_style_mark(
        self, person_id: str, mark_id: str, *, score: Score | None = None
    ) -> PersonModelWrite:
        """Remove a style mark, keeping it as removed so it is never made again (§5:3).

        Raises:
            TypeError: If ``score`` is neither a score nor ``None``.
            ValueError: If an argument is malformed, or ``score`` holds a stamp
                :func:`~ai_assistant.core.types.stamp_may_be_stored` refuses.
            PersonModelStoreError: If the store cannot be read or written.
        """
        held = _checked_rule_score(score)
        person = _checked(person_id, name="person_id")
        mark = _checked(mark_id, name="mark_id")
        return await self._run(self._remove_sync, "marks", person, mark, held)

    # --- suggestions (§9:2, §9:5) --------------------------------------------------

    async def record_suggestion(
        self,
        person_id: str,
        suggestion: ProposedSuggestion,
        *,
        score: Score,
    ) -> PersonModelWrite:
        """Record a suggestion as pending, unless held, pending or dismissed (§9:2, §9:5).

        Raises:
            TypeError: If ``score`` is no score.
            ValueError: If an argument is malformed, or ``score`` holds a stamp
                :func:`~ai_assistant.core.types.stamp_may_be_stored` refuses.
            PersonModelStoreError: If the store cannot be read or written.
        """
        # ADR-0417 §10:1: judged as handed, before anything is validated again or read.
        held = checked_stamps(score)
        person = _checked(person_id, name="person_id")
        proposed = _validated(suggestion, ProposedSuggestion, name="suggestion")
        return await self._run(self._record_sync, person, proposed, held)

    def _record_sync(
        self, person_id: str, proposed: ProposedSuggestion, score: Score
    ) -> PersonModelWrite:
        with self._transaction("record a suggestion") as conn:
            if not self._holds(conn, person_id):
                return _refused(PersonModelRefusal.UNKNOWN_PERSON)
            stopped = self._already_held(conn, person_id, proposed)
            if stopped is not None:
                return stopped
            # ADR-0442 §9:4: only a suggestion this store, as bound, holds by its stamps.
            own, own_params = self._seen_own()
            equal = conn.execute(
                "SELECT id FROM suggestions WHERE person_id = ? AND state != ? AND kind = ? "  # noqa: S608 — module text; values bound
                f"AND field IS ? AND value IS ? AND memory_id IS ? AND {own} "
                "ORDER BY seq LIMIT 1",
                (person_id, SuggestionState.ACCEPTED.value, *_proposal(proposed), *own_params),
            ).fetchone()
            if equal is not None:
                return PersonModelWrite(kind=_UNCHANGED, record_id=str(equal[0]))
            minted = self._mint(conn, "suggestion")
            conn.execute(
                "INSERT INTO suggestions(id, person_id, kind, field, value, memory_id, proposed, "
                "recorded_at, state, decided_at, score) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)",
                (
                    minted,
                    person_id,
                    *_proposal(proposed),
                    proposed.model_dump_json(),
                    _instant(self._now()),
                    SuggestionState.PENDING.value,
                    _score_text(score),
                ),
            )
            return PersonModelWrite(kind=_WRITTEN, record_id=minted)

    def _already_held(
        self, conn: sqlite3.Connection, person_id: str, proposed: ProposedSuggestion
    ) -> PersonModelWrite | None:
        """A refusal or ``unchanged`` where the profile or a pin already holds the proposal."""
        if proposed.kind is SuggestionKind.FIELD:
            field = proposed.field
            assert field is not None  # noqa: S101 — the type requires it
            fault = _value_fault(field, proposed.value, chars=self._chars)
            if fault is not None:
                return _refused(PersonModelRefusal.INVALID_VALUE, reason=fault)
            # ADR-0454 §5:2: only a part this store, as bound, holds.
            if self._held_value(conn, person_id, field) == proposed.value:
                return PersonModelWrite(kind=_UNCHANGED)
            return None
        # ADR-0442 §9:4: only a standing pin this store, as bound, holds by its stamps.
        own, own_params = self._seen_own()
        standing = conn.execute(
            "SELECT 1 FROM pins WHERE person_id = ? AND memory_id = ? "  # noqa: S608 — module text; values bound
            f"AND removed_at IS NULL AND {own}",
            (person_id, proposed.memory_id, *own_params),
        ).fetchone()
        return None if standing is None else PersonModelWrite(kind=_UNCHANGED)

    def _pending(
        self, conn: sqlite3.Connection, person_id: str, suggestion_id: str
    ) -> PersonSuggestion | PersonModelWrite:
        """The pending suggestion named, or the refusal deciding it would meet."""
        if not self._holds(conn, person_id):
            return _refused(PersonModelRefusal.UNKNOWN_PERSON)
        row = conn.execute(
            f"SELECT {_SUGGESTION_COLUMNS} FROM suggestions WHERE id = ? AND person_id = ?",  # noqa: S608 — only constants are interpolated
            (suggestion_id, person_id),
        ).fetchone()
        if row is None or not self._sees_own(row[-1], person_id):
            # ADR-0442 §9:4: one the sight does not see by its stamps is not held.
            return _refused(PersonModelRefusal.UNKNOWN_RECORD)
        found = _suggestion_from(row)
        if found.state is not SuggestionState.PENDING:
            return _refused(PersonModelRefusal.ALREADY_DECIDED, record_id=found.id)
        return found

    async def accept_suggestion(
        self, person_id: str, suggestion_id: str, *, by: str, score: Score
    ) -> PersonModelWrite:
        """Take a suggestion's field to its value, or pin its memory, in one step.

        Raises:
            TypeError: If ``score`` is no score.
            ValueError: If an argument is malformed, or ``score`` holds a stamp
                :func:`~ai_assistant.core.types.stamp_may_be_stored` refuses.
            PersonModelStoreError: If the store cannot be read or written.
        """
        held = checked_stamps(score)
        person = _checked(person_id, name="person_id")
        suggestion = _checked(suggestion_id, name="suggestion_id")
        accepting = _checked(by, name="by")
        return await self._run(self._accept_sync, person, suggestion, accepting, held)

    def _accept_sync(
        self, person_id: str, suggestion_id: str, by: str, score: Score
    ) -> PersonModelWrite:
        with self._transaction("accept a suggestion") as conn:
            found = self._pending(conn, person_id, suggestion_id)
            if isinstance(found, PersonModelWrite):
                return found
            proposed = found.proposed
            # The change a field's acceptance makes names the suggestion, so it carries the
            # suggestion's score as it was recorded (ADR-0417 §4:14), narrowed to the
            # acceptance's privacy exactly (`narrowed_to_the_meet`, ADR-0436 §2): a stamp under its
            # own speakers and the hub's
            # where those alone would not reach the meet. The suggestion narrows in this
            # step the same way, taking in no stamp of the acceptance's (ADR-0443 §4:1), so
            # the change and its part narrow with it (ADR-0390 §5:5, ADR-0443 §4:2).
            # Accepting is no review (ADR-0395 §3:6): the hub adds no speaker to the say and
            # level the person block chooses fields by (ADR-0410 §3:1). The pin a pin
            # suggestion makes is a pin `add_pin` makes, taking ``score`` (ADR-0443 §4:3).
            named = narrowed_to_the_meet(found.score, privacy_of(score))
            if proposed.kind is SuggestionKind.FIELD:
                assert proposed.field is not None  # noqa: S101 — the type requires it
                # §3:2: every write is validated, an accepted suggestion's included, against
                # the bound this store holds now, which may be tighter than the one it was
                # recorded under. A refusal leaves the suggestion pending.
                fault = _value_fault(proposed.field, proposed.value, chars=self._chars)
                if fault is not None:
                    return _refused(
                        PersonModelRefusal.INVALID_VALUE, reason=fault, record_id=found.id
                    )
                act = PersonModelAct(
                    how=PersonActHow.SUGGESTION, by=by, episode_id=proposed.episode_id
                )
                self._write_field(
                    conn,
                    person_id,
                    proposed.field,
                    proposed.value,
                    act,
                    suggestion_id=found.id,
                    score=named,
                    accepting=score,
                )
            else:
                assert proposed.memory_id is not None  # noqa: S101 — the type requires it
                panel = PersonModelAct(how=PersonActHow.PANEL, by=by)
                self._pin(conn, person_id, proposed.memory_id, panel, score)
            return PersonModelWrite(kind=_WRITTEN, record_id=found.id)

    async def dismiss_suggestion(
        self, person_id: str, suggestion_id: str, *, score: Score | None = None
    ) -> PersonModelWrite:
        """Dismiss a pending suggestion, so an equal one is never recorded again (§9:2).

        Raises:
            TypeError: If ``score`` is neither a score nor ``None``.
            ValueError: If an argument is malformed, or ``score`` holds a stamp
                :func:`~ai_assistant.core.types.stamp_may_be_stored` refuses.
            PersonModelStoreError: If the store cannot be read or written.
        """
        held = _checked_rule_score(score)
        person = _checked(person_id, name="person_id")
        suggestion = _checked(suggestion_id, name="suggestion_id")
        return await self._run(self._dismiss_sync, person, suggestion, held)

    def _dismiss_sync(
        self, person_id: str, suggestion_id: str, score: Score | None
    ) -> PersonModelWrite:
        with self._transaction("dismiss a suggestion") as conn:
            found = self._pending(conn, person_id, suggestion_id)
            if isinstance(found, PersonModelWrite):
                return found
            self._decided_narrowed(conn, found.id, score)
            conn.execute(
                "UPDATE suggestions SET state = ?, decided_at = ? WHERE id = ?",
                (SuggestionState.DISMISSED.value, _instant(self._now()), found.id),
            )
            return PersonModelWrite(kind=_WRITTEN, record_id=found.id)
