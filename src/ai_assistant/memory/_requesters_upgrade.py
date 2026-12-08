"""The memory store's step for ADR-0418 §5's requesters: label 35 to 36.

ADR-0418 §5:4, §5:6 and §5:7 reshape what an episode's processing record stores, and §5:9
says how a stored one converts, "each with ADR-0326 §4:2's test exercising its
conversion". Every episode a file at 35 holds is carried whole (ADR-0326 §4:4); nothing is
dropped:

* **The processing record's facts become its requesters** (§5:4, §5:9): the requesters its
  authority names, each person it names, with Unknown for an unidentified sender's; an
  authority of none, or no facts recorded, Unknown. Each joined input's facts go with no
  successor (§5's note: "``JoinedInput.facts`` so has no successor field"), the record's
  requesters carrying them.
* **Each stored sender becomes its speaker** (§5:6, ADR-0417 §2:3): an ``InputSender``'s
  ``person`` and ``level`` become one ``speaker``, the person where the level is above
  none, and Unknown where it is none or no person is named; ``links_unread`` is kept. A
  trigger's senders are held again in the one order, each speaker once, so two senders
  that were a person at none and no person become one Unknown, marked unread where either
  was. A message's sender is converted as it stands.

Nothing else moves. In particular no score is rewritten: a forward stored before this
step holds no stamp of its sender, so its sender's sureness cannot be read from it, and
the record's derived facts read that sender as unidentified at none (``core.types.
derived_work_facts``), which an upgraded record shows and no live check reads.

The rewrite is of the stored JSON, not through this build's model, inside the transaction
that opens the store, so it completes or leaves the file as it found it (ADR-0326 §4:3).
A row that is not an episode as the previous release wrote one is refused as damage
(§5:1).
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

from ai_assistant.core.errors import MemoryStoreError

if TYPE_CHECKING:
    import sqlite3

__all__ = ["requesters_record", "upgrade_requesters"]

#: Unknown, as a speaker is stored (``core.types.Unknown``'s value).
_UNKNOWN: Final = "unknown"

#: A level that establishes no one: a person at it is Unknown (ADR-0417 §2:3).
_AT_NONE: Final = frozenset({"none", None})

type _Json = dict[str, object]


def _damaged(why: str) -> MemoryStoreError:
    """A stored episode this step cannot convert: damage, refused (ADR-0326 §5:1)."""
    return MemoryStoreError(f"a stored episode cannot be carried to its requesters: {why}")


def _speaker(sender: _Json) -> _Json:
    """One stored ``InputSender`` as a speaker and its mark (ADR-0418 §5:6, §5:9)."""
    person = sender.get("person")
    level = sender.get("level")
    if person is not None and not isinstance(person, str):
        raise _damaged("a sender names no person by text")
    speaker = _UNKNOWN if person is None or level in _AT_NONE else person
    return {"speaker": speaker, "links_unread": sender.get("links_unread", False) is True}


def _order(speaker: str) -> tuple[bool, str]:
    """A speaker's place in the one order: by identifier, Unknown last (ADR-0417 §7:3)."""
    return (speaker == _UNKNOWN, "" if speaker == _UNKNOWN else speaker)


def _senders(held: object) -> list[_Json]:
    """A trigger's stored senders, each a speaker once, in the one order."""
    if not isinstance(held, list):
        raise _damaged("a trigger's senders are no list")
    unread: dict[str, bool] = {}
    for one in held:
        if not isinstance(one, dict):
            raise _damaged("a sender is no object")
        converted = _speaker(one)
        speaker = str(converted["speaker"])
        unread[speaker] = unread.get(speaker, False) or bool(converted["links_unread"])
    return [
        {"speaker": speaker, "links_unread": unread[speaker]}
        for speaker in sorted(unread, key=_order)
    ]


def _requesters(facts: object) -> list[str]:
    """The requesters a stored record's facts name (ADR-0418 §5:9)."""
    if facts is None:
        return [_UNKNOWN]
    if not isinstance(facts, dict) or not isinstance(facts.get("authority"), dict):
        raise _damaged("its facts are no object holding an authority")
    authority = facts["authority"]
    assert isinstance(authority, dict)  # noqa: S101 — checked above, for the type checker
    persons = authority.get("persons", [])
    if not isinstance(persons, list) or not all(isinstance(one, str) for one in persons):
        raise _damaged("its authority names no persons by text")
    if authority.get("kind") == "none":
        return [_UNKNOWN]
    named = {str(one) for one in persons}
    if authority.get("unidentified") is True:
        named.add(_UNKNOWN)
    if not named:
        return [_UNKNOWN]
    return sorted(named, key=_order)


def _messages(holder: _Json) -> None:
    """Convert the sender each of ``holder``'s stored messages records, in place."""
    messages = holder.get("messages", [])
    if not isinstance(messages, list):
        raise _damaged("an input's messages are no list")
    for message in messages:
        if not isinstance(message, dict):
            raise _damaged("a message is no object")
        sender = message.get("sender")
        if sender is None:
            continue
        if not isinstance(sender, dict):
            raise _damaged("a message's sender is no object")
        message["sender"] = _speaker(sender)


def requesters_record(record: _Json) -> _Json:
    """One stored record as this step leaves it: an episode converted, any other kept.

    Args:
        record: The record's stored JSON, as the previous release wrote it.

    Returns:
        The record, converted in place and returned.

    Raises:
        MemoryStoreError: If an episode's processing record is not as that release wrote
            one.
    """
    processing = record.get("processing_record")
    if processing is None:
        return record
    if not isinstance(processing, dict) or not isinstance(processing.get("trigger"), dict):
        raise _damaged("its processing record holds no trigger")
    processing["requesters"] = _requesters(processing.pop("facts", None))
    trigger = processing["trigger"]
    assert isinstance(trigger, dict)  # noqa: S101 — checked above, for the type checker
    trigger["senders"] = _senders(trigger.get("senders", []))
    _messages(trigger)
    joined = processing.get("joined", [])
    if not isinstance(joined, list):
        raise _damaged("its joined inputs are no list")
    for one in joined:
        if not isinstance(one, dict):
            raise _damaged("a joined input is no object")
        one.pop("facts", None)
        _messages(one)
    return record


def upgrade_requesters(conn: sqlite3.Connection) -> int:
    """Carry every record a file at label 35 holds to ADR-0418 §5's shape, in place.

    Run in the open's transaction. Each row's stored JSON is converted
    (:func:`requesters_record`) and written back where it changed.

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
        converted = json.dumps(requesters_record(record), separators=(",", ":"))
        if converted != data:
            conn.execute("UPDATE records SET data = ? WHERE rowid = ?", (converted, rowid))
            rewritten += 1
    return rewritten
