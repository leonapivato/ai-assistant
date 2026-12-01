"""The count a canonical fake writes of what sight by score would add (ADR-0393 §7:2, §7:3).

For the conversation fake, the one whose records a bound sees by score
(:func:`~ai_assistant.core.types.seen_by_score`), as
``ai_assistant.memory._score_sight`` and the conversation store have it for the durable
store: the ``sight_score_counted`` event, and the messages and conversations an answer
holds, which a read is compared with the same read made adding. Duplicated rather than
shared for the reason every shared piece of a fake is: ``ai_assistant.testing`` may not
import a subsystem (golden rule 1). ``ConversationStoreContract`` runs the same count
cases against the fake and the durable store, so the copies cannot drift unseen.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.core.types import (
    ConversationStartedChange,
    MessageAddedChange,
    MessageDeletedChange,
    SightScoreCount,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ai_assistant.core.types import (
        ChatChanges,
        Conversation,
        ConversationExport,
        DeletedMessage,
        ExportedMessage,
        Sight,
        TranscriptMessage,
        TranscriptPage,
    )

_log = structlog.get_logger(__name__)

#: The event a read writes where a store only counts what sight by score would add.
SIGHT_SCORE_COUNTED: Final = "sight_score_counted"

#: The key the event carries its message count under, as the durable store writes it: a
#: code the log's redaction does not mask, as ``message`` is among its key parts.
COUNTED_MESSAGES: Final = "chat_entries"

#: The two kinds the count counts, as a held record's key names them.
MESSAGE: Final = "message"
CONVERSATION: Final = "conversation"

#: The messages and conversations an answer holds: kind, conversation, position.
type Held = frozenset[tuple[str, str, int]]


def of_conversations(found: Iterable[Conversation | str | None]) -> Held:
    """The conversations an answer listing them, or their ids, holds."""
    return frozenset(
        (CONVERSATION, one if isinstance(one, str) else one.id, 0)
        for one in found
        if one is not None
    )


def of_messages(found: Iterable[TranscriptMessage | DeletedMessage | ExportedMessage]) -> Held:
    """The messages, and markers, an answer listing them holds."""
    return frozenset((MESSAGE, one.conversation_id, one.position) for one in found)


def of_positions(conversation_id: str, positions: Iterable[int]) -> Held:
    """The messages of ``conversation_id`` at ``positions``."""
    return frozenset((MESSAGE, conversation_id, one) for one in positions)


def of_page(page: TranscriptPage | None) -> Held:
    """What a transcript's page holds: its conversation, and each entry on it."""
    if page is None:
        return frozenset()
    return of_conversations([page.conversation_id]) | of_messages(page.entries)


def of_export(export: ConversationExport) -> Held:
    """What an export holds: each conversation and each message."""
    return of_conversations(export.conversations) | of_messages(export.messages)


def of_changes(page: ChatChanges) -> Held:
    """What a page of the change stream holds of the two kinds: starts, and messages' changes."""
    held: set[tuple[str, str, int]] = set()
    for one in page.changes:
        if isinstance(one, ConversationStartedChange):
            held.add((CONVERSATION, one.conversation_id, 0))
        elif isinstance(one, MessageAddedChange):
            held.add((MESSAGE, one.message.conversation_id, one.message.position))
        elif isinstance(one, MessageDeletedChange):
            held.add((MESSAGE, one.marker.conversation_id, one.marker.position))
    return frozenset(held)


def count_additions(sight: Sight, *, store: str, member: str, added: Held) -> None:
    """Write §7:2's event for one read whose adding answer held ``added`` beside its own.

    Nothing is written where ``added`` is empty; otherwise one event of numbers and codes
    alone (§7:3), as the durable store writes it.
    """
    messages = sum(1 for one in added if one[0] == MESSAGE)
    conversations = sum(1 for one in added if one[0] == CONVERSATION)
    if not messages and not conversations:
        return
    count = SightScoreCount(
        store=store,
        member=member,
        messages=messages,
        conversations=conversations,
        reader=sight.reader,
        bounds=sight.codes,
    )
    fields = count.model_dump(mode="json", exclude={"messages"})
    _log.info(SIGHT_SCORE_COUNTED, **fields, **{COUNTED_MESSAGES: count.messages})
