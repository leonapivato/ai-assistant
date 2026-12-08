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
(§5:1): every field the step reads is checked first, its type, its allowed values and the
fields that go with it, as that release's ``InputSender``, ``WorkAuthority`` and
``WorkFacts`` would have held them, so nothing malformed is converted.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.errors import MemoryStoreError
from ai_assistant.core.types import SpeakerIdentifier

if TYPE_CHECKING:
    import sqlite3

__all__ = ["requesters_record", "upgrade_requesters"]

#: Unknown, as a speaker is stored (``core.types.Unknown``'s value).
_UNKNOWN: Final = "unknown"

#: The levels the previous release stored, restated as it stored them (``BuiltSureness``).
_LEVELS: Final = frozenset({"none", "weak", "normal", "strong"})

#: A level that establishes no one: a person at it is Unknown (ADR-0417 §2:3).
_AT_NONE: Final = "none"

#: The fields the previous release stored on a sender (``InputSender``).
_SENDER_FIELDS: Final = frozenset({"person", "level", "links_unread"})

#: The kinds of authority the previous release stored (``AuthorityKind``).
_KINDS: Final = frozenset({"senders", "in_advance", "none"})

#: The fields the previous release stored on an authority (``WorkAuthority``).
_AUTHORITY_FIELDS: Final = frozenset({"kind", "persons", "unidentified"})

#: The owner's identity, as the previous release stored it (``OWNER_PERSON_ID``).
_OWNER: Final = "person:owner"

type _Json = dict[str, object]


def _damaged(why: str) -> MemoryStoreError:
    """A stored episode this step cannot convert: damage, refused (ADR-0326 §5:1)."""
    return MemoryStoreError(f"a stored episode cannot be carried to its requesters: {why}")


#: A speaker's identifier as this build reads one (ADR-0417 §3:2): what a converted
#: speaker or requester must be, or the record it lands in is unreadable.
_IDENTIFIER: Final[TypeAdapter[str]] = TypeAdapter(SpeakerIdentifier)


def _text(value: object) -> bool:
    """Whether ``value`` is a speaker's identifier this build reads.

    A person's or an entity's, of the scheme, encodable, and no group's (ADR-0417 §3:2).
    """
    if not isinstance(value, str):
        return False
    try:
        _IDENTIFIER.validate_python(value)
    except ValidationError:
        return False
    return True


def _speaker(sender: _Json) -> _Json:
    """One stored ``InputSender`` as a speaker and its mark (ADR-0418 §5:6, §5:9).

    Checked as that release's ``InputSender`` held one before anything is converted: its
    fields and no other, a person by text or none, a level it stored, a mark that is
    true or false; no person only at none, and a mark set only on no one or the owner
    (ADR-0366 §5:6, ADR-0374 §1:2).
    """
    if not set(sender) <= _SENDER_FIELDS or "level" not in sender:
        raise _damaged("a sender holds other fields than that release stored")
    person = sender.get("person")
    level = sender["level"]
    unread = sender.get("links_unread", False)
    if person is not None and not _text(person):
        raise _damaged("a sender names no speaker this build reads")
    if not isinstance(level, str) or level not in _LEVELS:
        raise _damaged("a sender's level is no level that release stored")
    if not isinstance(unread, bool):
        raise _damaged("a sender's links-unread mark is neither true nor false")
    if person is None and level != _AT_NONE:
        raise _damaged("a sender naming no person is above none")
    if unread and person not in {None, _OWNER}:
        raise _damaged("a sender whose links were unread names someone but the owner")
    speaker = _UNKNOWN if person is None or level == _AT_NONE else person
    return {"speaker": speaker, "links_unread": unread}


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


def _authority(facts: object) -> tuple[str, list[str], bool]:
    """A stored record's facts' authority: its kind, its persons and its unidentified mark.

    Checked as that release's ``WorkFacts`` and ``WorkAuthority`` held them: an object
    holding an authority and a level it stored; a kind it stored; each person by text,
    once and in order; a mark that is true or false; the fields its kind names, and the
    level its senders' authority fits (ADR-0368 §2:2, §4:1, §9:4).
    """
    if not isinstance(facts, dict) or not isinstance(facts.get("authority"), dict):
        raise _damaged("its facts are no object holding an authority")
    authority = facts["authority"]
    assert isinstance(authority, dict)  # noqa: S101 — checked above, for the type checker
    kind = authority.get("kind")
    persons = authority.get("persons", [])
    unidentified = authority.get("unidentified", False)
    level = facts.get("level")
    if not set(authority) <= _AUTHORITY_FIELDS:
        raise _damaged("its authority holds other fields than that release stored")
    if not isinstance(kind, str) or kind not in _KINDS:
        raise _damaged("its authority is of no kind that release stored")
    if not isinstance(persons, list) or not all(_text(one) for one in persons):
        raise _damaged("its authority names a person who is no speaker this build reads")
    if persons != sorted(set(persons)):
        raise _damaged("its authority names a person twice or out of order")
    if not isinstance(unidentified, bool):
        raise _damaged("its authority's unidentified mark is neither true nor false")
    if not isinstance(level, str) or level not in _LEVELS:
        raise _damaged("its facts' level is no level that release stored")
    fits = {
        "none": not persons and not unidentified,
        "in_advance": len(persons) == 1 and not unidentified,
        "senders": bool(persons or unidentified) and unidentified == (level == _AT_NONE),
    }[kind]
    if not fits:
        raise _damaged("its authority names other than its kind names, or another level")
    return kind, [str(one) for one in persons], unidentified


def _requesters(facts: object) -> list[str]:
    """The requesters a stored record's facts name (ADR-0418 §5:9)."""
    if facts is None:
        return [_UNKNOWN]
    kind, persons, unidentified = _authority(facts)
    if kind == "none":
        return [_UNKNOWN]
    named = set(persons)
    if unidentified:
        named.add(_UNKNOWN)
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
        # Its facts go with no successor (§5's note), checked all the same, as damage is.
        held = one.pop("facts", None)
        if held is not None:
            _authority(held)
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
