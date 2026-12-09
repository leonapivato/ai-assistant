"""The memory store's step for a channel item's score: label 38 to 39.

ADR-0417 §6:2 has every element of an episode's processing record that holds a text the
activation saw carry that text's score. An ``UnderstandingReferent`` of kind
``channel_item`` holding a text, a non-empty excerpt, now carries one, required: a
version stored before this step recorded none for a supplied item or a line's message
(issue #4081). Every record a file at 38 holds is carried whole (ADR-0326 §4:4); nothing is
dropped:

* **Each such referent takes its own understanding version's score.** That version's
  score was the activation's say and level when its run ended, every block the run was
  handed taken in, the referent's text among them (ADR-0417 §6's row, ADR-0438 §2), and it
  is already a part the episode's score takes in (§4:13, ``core.types.episode_part_scores``),
  so giving it to the referent moves no stored episode's score, nor anything derived from
  it.

Nothing else moves: a referent already carrying a score keeps it, and one holding no text,
a deleted message's marker or a supplied reference by its identifier alone, stays with
none.

The rewrite is of the stored JSON, not through this build's model, inside the transaction
that opens the store, so it completes or leaves the file as it found it (ADR-0326 §4:3).
A row that is not an episode as the previous release wrote one is refused as damage
(§5:1): every field the step reads is checked first, so nothing malformed is carried.
"""

from __future__ import annotations

import copy
import json
from typing import TYPE_CHECKING

from pydantic import ValidationError

from ai_assistant.core.errors import MemoryStoreError
from ai_assistant.core.types import Score, checked_stamps

if TYPE_CHECKING:
    import sqlite3

__all__ = ["channel_item_scores_record", "upgrade_channel_item_scores"]

type _Json = dict[str, object]


def _damaged(why: str) -> MemoryStoreError:
    """A stored episode this step cannot carry: damage, refused (ADR-0326 §5:1)."""
    return MemoryStoreError(f"a stored episode cannot be carried to its items' scores: {why}")


def _referents(version: object) -> None:
    """Give each text-holding channel item of one stored version that version's score."""
    if not isinstance(version, dict):
        raise _damaged("an understanding version is no object")
    score = version.get("score")
    if not isinstance(score, dict):
        raise _damaged("an understanding version carries no score")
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
            _readable(score)
            referent["score"] = copy.deepcopy(score)


def _readable(score: _Json) -> None:
    """Refuse a version's stored score this build would not read back, before it is copied.

    Read as this build's ``Score`` and judged as a write would judge it
    (:func:`~ai_assistant.core.types.checked_stamps`), so a malformed score is refused as
    damage and never copied into a referent of an episode the step would leave unreadable.
    """
    try:
        checked_stamps(Score.model_validate(score))
    except (ValidationError, TypeError, ValueError) as exc:
        raise _damaged("an understanding version's score is no score this build reads") from exc


def channel_item_scores_record(record: _Json) -> _Json:
    """One stored record as this step leaves it: an episode carried, any other kept.

    Args:
        record: The record's stored JSON, as the previous release wrote it.

    Returns:
        The record, carried in place and returned.

    Raises:
        MemoryStoreError: If an episode's understanding is not as that release wrote it.
    """
    processing = record.get("processing_record")
    if processing is None:
        return record
    if not isinstance(processing, dict):
        raise _damaged("its processing record is no object")
    versions = processing.get("understanding", [])
    if not isinstance(versions, list):
        raise _damaged("its understanding is no list")
    for version in versions:
        _referents(version)
    return record


def upgrade_channel_item_scores(conn: sqlite3.Connection) -> int:
    """Carry every record a file at label 38 holds to the channel items' scores, in place.

    Run in the open's transaction. Each row's stored JSON is carried
    (:func:`channel_item_scores_record`) and written back only where it changed; the record's
    ``score`` column does not move, the episode's score holding each version's already.

    Args:
        conn: The store's connection, inside the open's transaction.

    Returns:
        How many records were rewritten.

    Raises:
        MemoryStoreError: If a stored record is not JSON, or an episode is damaged.
    """
    rewritten = 0
    for rowid, data in conn.execute("SELECT rowid, data FROM records").fetchall():
        try:
            record = json.loads(data)
        except (TypeError, ValueError) as exc:
            msg = "a stored record is not JSON; refusing to carry it (ADR-0326 §5:1)"
            raise MemoryStoreError(msg) from exc
        if not isinstance(record, dict) or "processing_record" not in record:
            continue
        before = copy.deepcopy(record)
        if channel_item_scores_record(record) == before:
            continue
        # Compact UTF-8, as the store's own writer stores a record; a row with nothing to
        # carry is left byte for byte.
        converted = json.dumps(record, separators=(",", ":"), ensure_ascii=False)
        conn.execute("UPDATE records SET data = ? WHERE rowid = ?", (converted, rowid))
        rewritten += 1
    return rewritten
