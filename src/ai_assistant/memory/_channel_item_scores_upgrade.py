"""The memory store's step for a channel item's score: label 38 to 39.

ADR-0417 §6:2 has every element of an episode's processing record that holds a text the
activation saw carry that text's score. An ``UnderstandingReferent`` of kind
``channel_item`` holding a text, a non-empty excerpt, now carries one, required: a
version stored before this step recorded none for a supplied item or a line's message
(issue #4081). Every record a file at 38 holds is carried whole (ADR-0326 §4:4); nothing is
dropped. Each such referent stored with no score takes what ADR-0446 §2 gives it, a fallback
for rows stored before the rule (§4:1):

* **One naming an item its episode's stored trigger supplied in its ``context``, the
  trigger's stored score** (§2:1): its text came with the trigger, whose score is what the
  construction gives it today (ADR-0438 §2:3). It is matched by its identifier, its source
  and its excerpt against each item of the trigger's stored context.
* **Every other, its version's score taken together with the episode's own stored score**
  (§2:2, §2:3): a line's message, scored by the conversion of a ``Recorded`` the store never
  kept; a message the input quoted, which a stored referent cannot be told from; and any
  item the match does not place. The version's score holds every speaker its run was shown,
  which the episode's can lack where a re-run replaced that version (ADR-0434 §2:1, §2:3);
  the episode's names the viewers its home or mark narrowed to, where the version's may name
  anyone (ADR-0436 §3:1). Taken together (``scores_together``) they hold every speaker of
  either, and viewers no wider than either's: a bound on the text's score, not that score
  (§3).

Neither moves a stored episode's score: the trigger's is a part the episode's score holds
already (``core.types.episode_part_scores``); the version's is a part too, taken in as the
episode takes that version (held as Unknown while the work stood at none, left out with a
version a re-run replaced, ``core.types.episode_taken_parts``), and the episode's is that
score itself (ADR-0446 §4:2, §4:3). So no derived say, level, home or placement moves.
Nothing else moves (§2:4): a
referent already carrying a score keeps it, and one holding no text, a deleted message's
marker or a supplied reference by its identifier alone, stays with none.

The rewrite is of the stored JSON, not through this build's model, inside the transaction
that opens the store, so it completes or leaves the file as it found it (ADR-0326 §4:3).
A row that is not an episode as the previous release wrote one is refused as damage
(ADR-0326 §5:1): every field the step reads is checked first, and a score is read as this build
reads one before it is copied, so nothing malformed is carried.
"""

from __future__ import annotations

import copy
import json
import sqlite3
from typing import TYPE_CHECKING

from pydantic import ValidationError

from ai_assistant.core.errors import MemoryStoreError
from ai_assistant.core.types import (
    UNDERSTANDING_REFERENT_EXCERPT_CHARS,
    Score,
    checked_stamps,
    scores_together,
)

if TYPE_CHECKING:
    from collections.abc import Callable

__all__ = ["channel_item_scores_record", "upgrade_channel_item_scores"]

type _Json = dict[str, object]


def _damaged(why: str) -> MemoryStoreError:
    """A stored episode this step cannot carry: damage, refused (ADR-0326 §5:1)."""
    return MemoryStoreError(f"a stored episode cannot be carried to its items' scores: {why}")


def _referents(version: object, scored: Callable[[_Json, _Json], _Json]) -> None:
    """Give each text-holding channel item of one stored version, stored with none, its score.

    ``scored`` gives the score ADR-0446 §2 gives a referent of a version, read only where an
    item needs it.
    """
    if not isinstance(version, dict):
        raise _damaged("an understanding version is no object")
    referents = version.get("meaning_referents", [])
    if not isinstance(referents, list):
        raise _damaged("a version's referents are no list")
    for referent in referents:
        if not isinstance(referent, dict):
            raise _damaged("a referent is no object")
        if referent.get("kind") != "channel_item" or referent.get("score") is not None:
            continue
        excerpt = referent.get("excerpt")
        if not isinstance(excerpt, str):
            raise _damaged("a channel item's excerpt is no text")
        if excerpt:
            referent["score"] = copy.deepcopy(scored(version, referent))


def _readable(score: object, whose: str) -> Score:
    """A stored score this build would read back, refused as damage before it is copied.

    Read as this build's ``Score`` and judged as a write would judge it
    (:func:`~ai_assistant.core.types.checked_stamps`), so a malformed score is never copied
    into a referent of an episode the step would leave unreadable.
    """
    if not isinstance(score, dict):
        raise _damaged(f"{whose} score is missing")
    try:
        return checked_stamps(Score.model_validate(score))
    except (ValidationError, TypeError, ValueError) as exc:
        raise _damaged(f"{whose} score is no score this build reads") from exc


type _Named = tuple[str | None, str | None, str]


def _text_or_none(value: object, what: str) -> str | None:
    """``value``, an identifier or a source, where it is a text or absent.

    As the previous release stored one; anything else is damage, refused before it is
    compared, so no unhashable value escapes the open's handlers (ADR-0326 §4:3, §5:1).
    """
    if value is not None and not isinstance(value, str):
        raise _damaged(f"{what} is neither a text nor absent")
    return value


def _supplied(trigger: _Json) -> frozenset[_Named]:
    """The items the stored trigger supplied in its ``context``, as a referent names one.

    Each by its identifier, its source and the excerpt construction cut from its text
    (``orchestration.understanding._supplied_item``): its history and the item it replies
    to. A context that is not as the previous release stored one is damage.
    """
    context = trigger.get("context")
    if context is None:
        return frozenset()
    if not isinstance(context, dict):
        raise _damaged("its trigger's context is no object")
    history = context.get("history", [])
    if not isinstance(history, list):
        raise _damaged("its trigger's context history is no list")
    reply = context.get("reply_to")
    items = [*history, *([] if reply is None else [reply])]
    named: set[_Named] = set()
    for item in items:
        if not isinstance(item, dict):
            raise _damaged("an item of its trigger's context is no object")
        text = item.get("text")
        if text is not None and not isinstance(text, str):
            raise _damaged("an item of its trigger's context holds a text that is no text")
        cut = (text or "")[:UNDERSTANDING_REFERENT_EXCERPT_CHARS]
        named.add(
            (
                _text_or_none(item.get("item_id"), "a context item's identifier"),
                _text_or_none(item.get("source"), "a context item's source"),
                cut,
            )
        )
    return frozenset(named)


def _scorer(record: _Json, processing: _Json) -> Callable[[_Json, _Json], _Json]:
    """The score ADR-0446 §2 gives a referent of one of this episode's versions.

    §2:1: one naming an item the stored trigger supplied in its ``context``, by its
    identifier, source and excerpt, takes the trigger's stored score, the stored form
    itself. §2:2, §2:3: every other, the version's score taken together with the episode's.
    """
    trigger = processing.get("trigger")
    if not isinstance(trigger, dict):
        raise _damaged("its processing record holds no trigger")
    supplied = _supplied(trigger)

    def scored(version: _Json, referent: _Json) -> _Json:
        excerpt = referent["excerpt"]
        assert isinstance(excerpt, str)  # noqa: S101 — checked by _referents, for the type checker
        named = (
            _text_or_none(referent.get("id"), "a channel item's identifier"),
            _text_or_none(referent.get("source"), "a channel item's source"),
            excerpt,
        )
        if named in supplied:
            _readable(trigger.get("score"), "its trigger's")
            held = trigger["score"]
            assert isinstance(held, dict)  # noqa: S101 — checked by _readable, for the type checker
            return held
        taken = scores_together(
            _readable(version.get("score"), "an understanding version's"),
            _readable(record.get("score"), "the episode's"),
        )
        return taken.model_dump(mode="json")

    return scored


def channel_item_scores_record(record: _Json) -> _Json:
    """One stored record as this step leaves it: an episode carried, any other kept.

    Args:
        record: The record's stored JSON, as the previous release wrote it.

    Returns:
        The record, carried in place and returned.

    Raises:
        MemoryStoreError: If an episode's understanding, trigger or score is not as that
            release wrote it.
    """
    processing = record.get("processing_record")
    if processing is None:
        return record
    if not isinstance(processing, dict):
        raise _damaged("its processing record is no object")
    versions = processing.get("understanding", [])
    if not isinstance(versions, list):
        raise _damaged("its understanding is no list")
    if not versions:
        return record
    scored = _scorer(record, processing)
    for version in versions:
        _referents(version, scored)
    return record


def upgrade_channel_item_scores(conn: sqlite3.Connection) -> int:
    """Carry every record a file at label 38 holds to the channel items' scores, in place.

    Run in the open's transaction. Each row's stored JSON is carried
    (:func:`channel_item_scores_record`) and written back only where it changed; the record's
    ``score`` column does not move, the episode's score holding what each item takes as
    the episode takes it in.

    Args:
        conn: The store's connection, inside the open's transaction.

    Returns:
        How many records were rewritten.

    Raises:
        MemoryStoreError: If a stored record is not JSON, an episode is damaged, or a
            carried record cannot be written back; any failure but the connection's own
            is refused as damage, so the open's handlers roll it back (ADR-0326 §4:3, §5:1).
    """
    rewritten = 0
    for rowid, data in conn.execute("SELECT rowid, data FROM records").fetchall():
        try:
            rewritten += _carry_row(conn, rowid, data)
        except MemoryStoreError, sqlite3.Error:
            raise
        except Exception as exc:
            # Every other failure of a row is damage the open's handlers roll back.
            msg = "a stored record cannot be carried to its items' scores (ADR-0326 §5:1)"
            raise MemoryStoreError(msg) from exc
    return rewritten


def _carry_row(conn: sqlite3.Connection, rowid: object, data: object) -> int:
    """Carry one stored row, written back where it changed: 1 where it was, 0 otherwise."""
    try:
        record = json.loads(data)  # type: ignore[arg-type]  # a stored row's text, checked by the decoder
    except (TypeError, ValueError) as exc:
        msg = "a stored record is not JSON; refusing to carry it (ADR-0326 §5:1)"
        raise MemoryStoreError(msg) from exc
    if not isinstance(record, dict) or "processing_record" not in record:
        return 0
    before = copy.deepcopy(record)
    if channel_item_scores_record(record) == before:
        return 0
    # Compact UTF-8, as the store's own writer stores a record; a row with nothing to carry
    # is left byte for byte. Encoded first, so a text SQLite cannot store (a lone surrogate
    # a JSON escape held) is refused as damage before the row is touched.
    converted = json.dumps(record, separators=(",", ":"), ensure_ascii=False)
    try:
        converted.encode("utf-8")
    except UnicodeEncodeError as exc:
        msg = "a stored record holds a text that is no Unicode (ADR-0326 §5:1)"
        raise MemoryStoreError(msg) from exc
    conn.execute("UPDATE records SET data = ? WHERE rowid = ?", (converted, rowid))
    return 1
