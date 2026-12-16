"""A chat's own stamp, and the chat's classification (ADR-0459 §2:2).

Two functions of their arguments alone, with no store, clock or model of their own, that
nothing in ``src`` reads yet: they attach, keep, offer and show nothing, and no outcome moves
(ADR-0459 §2:2, §6's *Changes that move nothing shown*). PT-b2 reads them when it builds
tools shown's swap, forming a chat's stamp in the phase from the values ADR-0459 §3:1 hands
it (ADR-0459 §2:3).

**A chat** is each hub chat conversation and the line's chat (ADR-0424 §2:2).

**Its own stamp** (:func:`chat_own_stamp`; ADR-0453 §5:1, ADR-0420 §10:2, ADR-0424 §2:4): its
speaker is the person the chat's connection's thing record names; its viewers are the
starting viewers of the chat's own place (a hub chat conversation's own place, the line's
place for the line's chat), each group they name already resolved to its present members by
the caller; its sureness is ``normal``. A group resolved to no member adds no one, and is no
fault.

**Not formed** (:class:`NotFormed`; ADR-0453 §5:2, ADR-0445 §7:1): where a read the stamp
needs failed, of the place's settings, of a group its starting viewers name, of its
carrier's link, or of its thing record, a record that is missing being one case with one
that cannot be read; or where the viewers do not name the person the record names, viewers
that are anyone among them, since "Viewers that are anyone name no one" (ADR-0417 §3:5). That
last is the coordinator's reading of the two marked clauses together, ruled on this change's
pre-review, and PT-b2's brief carries it. The caller hands a failed read as a value
(:class:`Unread`): one for the three reads of the viewers, which the reader ADR-0459 §3:1 has
the engine attach raises on without saying which failed, and one for the record's; and a
fault is never read as viewers, so never as viewers that cover.

**The classification** (:func:`chat_classified`, :class:`ChatShown`): ADR-0453's Words, "whether
it is kept at its own stamp, shown by the entry, or not shown (ADR-0445 §7:2)".

- A stamp formed is **kept at its own stamp** where ADR-0420 §10:4's test holds for it
  (ADR-0445 §4:1), read through the person block's :class:`StartTest`, which tests against the
  work's start and against its trigger's score both. That is ADR-0453 §3:1 for a chat: a
  chat's stamp is at ``normal`` and a stored stamp holds none higher, so it passes against the
  trigger's score wherever that score holds a stamp of its speaker, and passes against the
  start alone only by a requester's live stamp where it holds none, which §3:1 does not keep
  ("The effect of the two rules is the test read against the start without the live stamps",
  ADR-0453 §3's note). Where the test fails, the owner's own chat is **shown by the entry**
  (ADR-0445 §3:1, §4:2); any other chat is **not shown** (ADR-0420 §10:4), which no chat
  reaches in this build, a thing record naming the owner alone (ADR-0381 §3:3). For such a
  chat this is narrower than ADR-0453 §3:1's words, which show by the entry a chat whose stamp
  passes only by a live stamp, whoever's it is; PT-b2 must revisit it before any record can
  name another person.
- A stamp not formed is **shown by the entry** where the chat is the work's own origin, a place
  on the list of a work that keeps one, or a place where an approval's request was asked; any
  other is shown by the entry only where it is the owner's own by a record that can be read,
  and is otherwise **not shown** (ADR-0445 §7:2).

The test is the person block's (ADR-0459 §2:2), so no module here but the person block imports
the start test's own; this module reads no value of the work's state, but the
:class:`StartTest` its caller hands it.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Literal

from ai_assistant.core.types import OWNER_PERSON_ID, Score, Stamp, Sureness

if TYPE_CHECKING:
    from ai_assistant.core.types import ThingRecord, Viewers
    from ai_assistant.orchestration.person_block import StartTest

__all__ = [
    "ChatShown",
    "NotFormed",
    "RecordUnread",
    "Unread",
    "ViewersUnread",
    "chat_classified",
    "chat_own_stamp",
]


class Unread(StrEnum):
    """A read a chat's own stamp needs, that failed (ADR-0453 §5:2). Closed."""

    VIEWERS = "viewers"
    """Its place's starting viewers could not be read: its settings, a group they name or its
    carrier's link, which the caller's reader does not tell apart (ADR-0459 §3:1)."""
    RECORD = "record"
    """Its connection's thing record is missing or could not be read (ADR-0445 §7:1)."""


#: A failed read of the chat's starting viewers, as its caller hands it in their place.
type ViewersUnread = Literal[Unread.VIEWERS]

#: A failed read of the chat's thing record, as its caller hands it in the record's place.
type RecordUnread = Literal[Unread.RECORD]


@dataclass(frozen=True, slots=True)
class NotFormed:
    """A chat's own stamp, not formed (ADR-0453 §5:2, ADR-0445 §7:1).

    Attributes:
        holder: The person the chat's thing record names, where it could be read; ``None``
            exactly where it is missing or could not be read.
        unread: Which of the viewers' read and the record's failed: :attr:`Unread.RECORD`
            exactly where ``holder`` is ``None``. Empty where both reads held and the viewers
            do not name the person the record names.

    Raises:
        ValueError: If ``holder`` is ``None`` and ``unread`` holds no
            :attr:`Unread.RECORD`, or the other way round.
    """

    holder: str | None
    unread: frozenset[Unread]

    def __post_init__(self) -> None:
        """Refuse a holder where the record was not read, and none where it was."""
        if (self.holder is None) is not (Unread.RECORD in self.unread):
            msg = "a stamp not formed names no holder exactly where its record was not read"
            raise ValueError(msg)


class ChatShown(StrEnum):
    """A chat's classification (ADR-0453's Words; ADR-0445 §4, §7:2). Closed."""

    KEPT = "kept"
    """Kept at its own stamp: shown with it (ADR-0445 §4:1)."""
    BY_THE_ENTRY = "by_the_entry"
    """Shown by the entry, which hub code writes from nothing private, at ``HUB_STAMP``
    (ADR-0445 §4:2)."""
    NOT_SHOWN = "not_shown"
    """Not shown, a call through it answered as one through no such connection (ADR-0445
    §7:2, ADR-0420 §10:4)."""


def chat_own_stamp(
    viewers: Viewers | ViewersUnread, record: ThingRecord | RecordUnread | None
) -> Stamp | NotFormed:
    """A chat's own stamp, or why it is not formed (ADR-0453 §5:1, §5:2; ADR-0445 §7:1).

    A function of its arguments alone: it reads no store, and its caller hands it a failed
    read as a value.

    Args:
        viewers: The starting viewers of the chat's own place, each group they name resolved
            to its present members; or :attr:`Unread.VIEWERS` where its settings, a group
            they name or its carrier's link could not be read.
        record: The thing record of the chat's connection; ``None`` where there is none, or
            :attr:`Unread.RECORD` where it could not be read, the two one case.

    Returns:
        The stamp, the person the record names at the viewers and ``normal``; or
        :class:`NotFormed` where a read failed or the viewers do not name that person,
        viewers that are anyone naming no one (ADR-0445 §7:1, ADR-0417 §3:5).

    Raises:
        ValueError: If ``viewers`` still name a group: the caller resolves each group before
            the stamp is formed (ADR-0417 §3:7).
    """
    if not isinstance(viewers, Unread) and viewers.groups:
        msg = "a chat's stamp is formed from viewers each group of which is resolved (§3:7)"
        raise ValueError(msg)
    holder = None if record is None or isinstance(record, Unread) else str(record.person)
    if isinstance(viewers, Unread) or holder is None:
        unread = {Unread.RECORD} if holder is None else set()
        if isinstance(viewers, Unread):
            unread.add(viewers)
        return NotFormed(holder=holder, unread=frozenset(unread))
    if viewers.is_anyone or holder not in viewers.names:
        return NotFormed(holder=holder, unread=frozenset())
    return Stamp(speaker=holder, viewers=viewers, sureness=Sureness.NORMAL)


def chat_classified(
    own: Stamp | NotFormed, *, test: StartTest, origin_listed_or_asked: bool
) -> ChatShown:
    """The chat's classification (ADR-0445 §4:1, §4:2, §7:2; ADR-0453 §3:1).

    A function of its arguments alone. For a formed stamp that is not the owner's own it is
    narrower than ADR-0453 §3:1's words: such a stamp that passes only by a live stamp is not
    shown, where §3:1 says shown by the entry. No chat reaches it in this build, a thing record
    naming the owner alone (ADR-0381 §3:3); PT-b2 must revisit it before any record can name
    another person.

    Args:
        own: The chat's own stamp as :func:`chat_own_stamp` formed it, or why it was not.
        test: ADR-0420 §10:4's test at the work's start, as the person block gives it.
        origin_listed_or_asked: Whether the chat is the work's own origin, a place on the list
            of a work that keeps one, or a place where an approval's request was asked. Read
            only where its stamp is not formed (ADR-0445 §7:2).

    Returns:
        Kept at its own stamp, shown by the entry, or not shown.

    Raises:
        ValueError: As :meth:`StartTest.shows` raises.
    """
    if isinstance(own, NotFormed):
        if origin_listed_or_asked or own.holder == OWNER_PERSON_ID:
            return ChatShown.BY_THE_ENTRY
        return ChatShown.NOT_SHOWN
    if test.shows(Score.of(own)):
        return ChatShown.KEPT
    if own.speaker == OWNER_PERSON_ID:
        return ChatShown.BY_THE_ENTRY
    return ChatShown.NOT_SHOWN
