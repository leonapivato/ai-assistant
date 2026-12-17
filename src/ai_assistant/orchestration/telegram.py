"""The Telegram line's spoke in the hub: its reader and its writer (ADR-0323).

The line is a private Telegram chat between the owner's account and a bot the owner
connected (§2:1). Its spoke is in the hub (§2:2): a **reader**, its sensor, which polls
the bot for new messages and brings them in as a push, and a **writer**, its actuator,
which writes the assistant's messages into the one chat the settings name. Both reach
Telegram only through :class:`~ai_assistant.core.protocols.TelegramBotClient`, whose one
production implementation is in ``ai_assistant.tools.egress`` (§11:1), and keep the
line's bookkeeping on :class:`~ai_assistant.core.protocols.TelegramIntakeRecord`. They
copy the hub chat's :class:`~ai_assistant.orchestration.chat.ChatReader` and
:class:`~ai_assistant.orchestration.chat.ChatWriter` (ADR-0293), with what a medium
held by another party changes.

**What comes in** (§5). Each poll is claimed on the intake record first, which hands it
the offset it is to send (§13:2, §5:6). Of the updates it returns, a text message or a
forward from the configured account, in its private chat with the bot, is input
(§5:1); a non-text message from that account is answered by rule with
:data:`NON_TEXT_LINE` and starts nothing (§5:3); and anything else — another account,
another chat, an update carrying no message — is not input: it starts nothing, is
recorded nowhere and is not answered (§5:2). An update the intake record already holds
was dealt with and is passed over, so a duplicate fetch starts no second activation and
sends no second fixed line (§5:9).

**No place waits, and polling while work runs** (ADR-0349 §8:1-§8:2, ADR-0332 §5:3,
§8:7-§8:8). The reader is one loop: it polls and deals with what came back. The first
message not yet taken in starts the start wait (``telegram_start_wait``), whatever
runs, and once it has passed the reader takes in everything that has arrived
**together, as one input**, each message keeping the time Telegram gave it (§5:4), and
runs its activation beside the loop. So several activations may run from the line's
chat at once: no message waits for running work, and none joins it by code. What the
reader holds in its start wait it tells the engine of (``hold``), so an older
activation's act waits for it (ADR-0349 §7:12). While anything runs the loop keeps
polling, and the polls are paced (:data:`RUNNING_POLL_PACE`), so updates handed to an
activation and not yet marked never make the reader poll in a loop.

**The line's** ``/stop`` (ADR-0332 §8, ADR-0349 §4:3). A message from the configured
account in its chat, not forwarded, whose whole text is ``/stop`` and which Telegram
marked as that ``bot_command`` (:func:`is_stop_command`), is no input. Who sent it, and
at what level, are read through the link of the Telegram account that sent it, as a
message from it is read, when the reader deals with it (ADR-0377 §5:1). Where that
sender is identified, at weak or above (§5:2), the reader records it answered on the
intake record (``claim_reply``), then stops **each** activation running from the chat,
each by the one stop ``stop_activation`` runs, and answers by rule,
:data:`STOPPED_LINE` where it stopped any or :data:`NOTHING_RUNNING_LINE`. Otherwise it
stops nothing, is recorded nowhere and is not answered, as another account's update
(§5:4), and no record gains who sent it (§5:5). It acts on one as soon as a poll returns
it, which is only while it is within the page Telegram returns past the confirmed offset
(§8:4). An input still in its start wait is no running activation, so a stop leaves it to
start.

**The confirm rule** (§5:6). The reader tells the intake record which updates are dealt
with — input once its activation is admitted and has marked it taken in, a non-text
message once its fixed reply is claimed, an update that is not input once it is seen —
and the record hands the next poll the offset that confirms them. An update not dealt
with, as one whose activation could not mark it, is not confirmed, and Telegram hands
it back.

**Restarts** (§5:10, §6:10). The activation takes its updates in as its first step once
its episode is written, as the chat's does (ADR-0293 §6:8): so after a restart, updates
an interrupted activation took in are not taken in again, and updates never taken in
are taken in as usual. Before its first poll the reader looks at the chat's last
activation, by its newest episode, and where the restart cut it off — its episode
closed *interrupted*, and not by the user's stop — the writer sends
:data:`INTERRUPTED_LINE` once, by rule.

**The window** (§10). A bot cannot read its chat's history, so the kind declares an
episode window: the recent episodes on the line's channel and place, each linked to
the activation it records. The reader builds it as the chat's window is shaped
(:class:`~ai_assistant.orchestration.understanding.TranscriptWindow`): each episode's
messages, the user's from its recorded trigger and the assistant's from its message
effect records, at their Telegram message ids; and a reply brings in the message it
quotes, with its author (§4:12), linked to the activation that wrote it where the bot
did (§4:13). **It is read only once the work's sight is made** (ADR-0383 §7:9): the
reader admits the activation with its own inputs, and the engine asks it for the window
(:meth:`TelegramReader.windowed`) once the activation has marked them, by the sight its
admission made. Every read made for it, the line's episodes, the Task Scheduler's, the
effect records and the cards, is of a store
:class:`~ai_assistant.orchestration.bound_stores.BoundStores` binds to that sight
(§7:7). The read of the chat's last activation before the first poll is the engine's
start's, and stays unbound (§7:8).

**What goes out** (§6). The writer writes an activation's message only after it is
claimed on its effect record (§11:3), only to the configured chat (§6:1), as plain text
(§6:6), split into parts no longer than Telegram's limit at paragraph breaks, then line
breaks, then between words, and at the limit only where a run has no break
(:func:`split_message`). It retries a part only where Telegram did not get it or said
it was not sent and a retry can succeed (§6:3), never one whose outcome is unknown
(§6:4), and records every other refusal *not done* (§6:5). While an activation runs it
renews the typing indicator, each renewal claimed on the intake record (§6:7, §13:2).

**An approval request's card** (ADR-0361 §4, :class:`TelegramCards`). Where the line is
connected, ``request_approval`` has the line post its request's card into the line's chat
as the assistant's own message, with Approve and Deny buttons, whatever place asked
(§4:2), and records it with its opaque token (§4:10); a card too long for one message is
posted with no buttons, saying it is answered on the hub page (§4:4). The hub edits each
card in place as its request's state changes (§4:5), from the reader's own loop, which
reads the requests its cards are on after every poll. **A tap is a command** (§4:7): a
button's callback, told apart by its structure, never perceived, and dealt with as any
other account's update (§5:2) unless it is the configured account's, in its chat, the
line's gate, which stays in front of the link (ADR-0377 §2:3). **Who tapped, and at what
level**, are read through the link of the Telegram account the callback names as its
sender, exactly as a message from that account is read (ADR-0377 §2:1, §2:2, by
:func:`~ai_assistant.orchestration.work_facts.sender_of`). A tap whose token resolves to a
request whose person that is answers it only at or above ``normal`` (§3:1 as ADR-0413
§4:8 replaces it, :data:`~ai_assistant.orchestration.permission_check.TAP_LEVEL_NEEDED`),
and below it
changes nothing and is answered with :data:`TAP_NOT_ANSWERED_LINE` alone (§3:3, §3:4); a
tap read as anyone else's is dealt with as another account's update (§3:5). A tap
answered is recorded answered on the intake record as ``/stop`` is, which claims its
answer's call (§13:2), so a repeated fetch carries it out once, and the answer records who
tapped and the level (§4:1).

**It logs code-owned reasons only.** No line, record or error here carries a message's
text, and the bot's token never reaches this module: the client binds it (§11:8-§11:9).

Nothing concrete is imported: the client, the intake record, the memory store and the
holder arrive by injection and are seen only through their Protocols (CLAUDE.md golden
rule 1).
"""

from __future__ import annotations

import asyncio
import contextlib
import secrets
from dataclasses import dataclass, field, replace
from datetime import timedelta
from functools import partial
from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.core.channel_validation import arrived_message_score, message_party
from ai_assistant.core.errors import (
    ConfigurationError,
    MemoryStoreError,
    PlanningError,
    TelegramIntakeRecordError,
)
from ai_assistant.core.types import (
    TELEGRAM_MESSAGE_LIMIT,
    ApprovalCard,
    ApprovalGiver,
    ApprovalRequestState,
    ApprovalStepAnswer,
    ApprovalTap,
    ChannelIdentity,
    ClaimedAuthor,
    DeliveryStatus,
    EpisodicMemory,
    MessageAuthor,
    ProcessingReason,
    ProcessingStatus,
    RecordedDelivery,
    RecordedInputMessage,
    TelegramButton,
    TelegramFailure,
    TelegramOutcome,
    TelegramPollOutcome,
    TicketState,
    ToolOutcome,
    Viewers,
    derived_level,
    derived_say,
    labels_floor,
    telegram_length,
)
from ai_assistant.orchestration.approval_calls import (
    CardFacts,
    CardOutcome,
    CardPosted,
    card_state,
    card_text,
)
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL_CAPABILITY
from ai_assistant.orchestration.channel_kinds import (
    Audience,
    ChannelKind,
    Direction,
    Reach,
    WindowSource,
    place_of,
)
from ai_assistant.orchestration.chat import CHAT_WINDOW_SIZE
from ai_assistant.orchestration.defects import is_defect, log_defect
from ai_assistant.orchestration.permission_check import TAP_LEVEL_NEEDED
from ai_assistant.orchestration.phase_path import Delivery, Fitted
from ai_assistant.orchestration.said import Recorded, Said
from ai_assistant.orchestration.understanding import (
    LineMessage,
    TranscriptWindow,
    WrittenBy,
)
from ai_assistant.orchestration.work_facts import ReadSender, line_account, sender_of

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence
    from datetime import datetime

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.protocols import (
        IdentityStore,
        MemoryStore,
        PlanStore,
        TelegramBotClient,
        TelegramIntakeRecord,
    )
    from ai_assistant.core.types import (
        ActivationEffect,
        ApprovalRequest,
        ChannelEpisodePage,
        EpisodeProcessingRecord,
        Sight,
        TelegramCallback,
        TelegramMessage,
        TelegramSendOutcome,
        TelegramUpdate,
    )
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores
    from ai_assistant.orchestration.matters import HeldInput
    from ai_assistant.orchestration.phase_path import PlaceWriter

__all__ = [
    "APPROVE_LABEL",
    "CARD_TOO_LONG_LINE",
    "DEFAULT_TELEGRAM_START_WAIT",
    "DENY_LABEL",
    "INTERRUPTED_LINE",
    "LINE_GIVER",
    "NON_TEXT_LINE",
    "NOTHING_RUNNING_LINE",
    "RUNNING_POLL_PACE",
    "STOPPED_LINE",
    "STOP_COMMAND",
    "TAP_NOT_ANSWERED_LINE",
    "TELEGRAM",
    "TELEGRAM_CHANNEL_TYPE",
    "TELEGRAM_DESCRIPTION",
    "TelegramCards",
    "TelegramInput",
    "TelegramLineSeams",
    "TelegramReader",
    "TelegramWriter",
    "card_notice",
    "is_stop_command",
    "line_channel",
    "split_message",
]

_log = structlog.get_logger(__name__)

#: The line's channel type (ADR-0323 §2, §15's first row).
TELEGRAM_CHANNEL_TYPE: Final = "telegram"

#: The fixed line a non-text message from the owner is answered with (§5:3).
NON_TEXT_LINE: Final = "I can only read text here for now."

#: The line's one stop command, as its whole text and its ``bot_command`` (ADR-0332 §8:1).
STOP_COMMAND: Final = "/stop"

#: The fixed line a stop command is answered with where it stopped an activation (§8:5).
STOPPED_LINE: Final = "Stopped."

#: The fixed line a stop command is answered with where nothing was running (§8:5).
NOTHING_RUNNING_LINE: Final = "Nothing was running."

#: ``Settings.telegram_start_wait``'s default (ADR-0332 §6:4), which the line's seams
#: take where the composition root passes none.
DEFAULT_TELEGRAM_START_WAIT: Final = timedelta(seconds=2)

#: The rest between two polls while an activation runs and an update is left waiting, as
#: one handed to an activation and not yet marked: those come back in every poll at once,
#: so the rest is what keeps the reader from polling in a loop (ADR-0332 §8:8). It ends
#: early when an activation does.
RUNNING_POLL_PACE: Final = timedelta(seconds=1)

#: The words on a card's two buttons (ADR-0361 §4:2).
APPROVE_LABEL: Final = "Approve"
DENY_LABEL: Final = "Deny"

#: What a card too long for one Telegram message says in its place (ADR-0361 §4:4).
CARD_TOO_LONG_LINE: Final = (
    "This request is too long to show here. Answer it on the hub page, where the "
    "approvals panel shows it whole."
)

#: What a tap is answered with, by what came of it (ADR-0361 §4:9).
_TAP_APPROVED: Final = "Approved."
_TAP_DENIED: Final = "Denied."
_TAP_ALREADY: Final = {
    ApprovalRequestState.APPROVED: "This request was already approved.",
    ApprovalRequestState.DENIED: "This request was already denied.",
    ApprovalRequestState.EXPIRED: "This request has expired.",
}
_TAP_EXPIRED: Final = "This request has expired."
#: What a tap from the request's person below the level its call needs is answered with,
#: and all it says (ADR-0377 §3:4): no level, no line and no bar.
TAP_NOT_ANSWERED_LINE: Final = "This tap did not answer the request."
_TAP_UNRECORDED: Final = "Your answer could not be recorded. Try again, or answer on the hub page."

#: A card's callback data: its token, then the button's verb (ADR-0361 §4:10).
_APPROVE_VERB: Final = "y"
_DENY_VERB: Final = "n"
_VERB_SEPARATOR: Final = ":"

#: How many card edits one read makes at most (ADR-0361 §4:5), retries and a start's
#: checks included: the rest wait for a later read, in turn, so the reader's loop is
#: never held on a long run of edits.
_EDITS_PER_READ: Final = 8

#: The fixed message sent after a restart cut the chat's last activation off (§6:10).
INTERRUPTED_LINE: Final = (
    "I was interrupted before I could answer. Send it again if you still need it."
)

#: The kind's description, which planning is shown with the place (§9's description
#: row, ADR-0292 §8:1). It tells planning the chat shows plain text (§6:6).
TELEGRAM_DESCRIPTION: Final = (
    "The user's private Telegram chat with their assistant, on their phone and any "
    "Telegram app signed into their account. It shows plain text only: formatting such "
    "as Markdown is not rendered. The user's own messages here carry their authority, "
    "and a forward is someone else's words. A message you write is sent into this chat "
    "for the user to read, and a reply, a question or a notice is expected."
)

#: Who a yes on the line is given by: the user, through it (§4:9).
LINE_GIVER: Final = ApprovalGiver.USER_THROUGH_TELEGRAM

#: ADR-0323 §9: what the Telegram kind declares, each row in the ADR-0292 clause its
#: table's first column names. The first kind declared in code, so its shape is
#: :class:`~ai_assistant.orchestration.channel_kinds.ChannelKind`'s.
TELEGRAM: Final = ChannelKind(
    channel_type=TELEGRAM_CHANNEL_TYPE,
    channels=(
        "one for each connected bot the line's settings name, created by connecting it "
        "and naming it"
    ),
    direction=Direction.IN_AND_OUT,
    reach=Reach.PUSHES,
    input=(
        "text messages and forwards from the configured account, in its private chat with the bot"
    ),
    push_filter=None,
    authors=(
        "each message's sender is the person the link its Telegram account holds names, "
        "at that link's level, and no identified person where no link does; a forward's "
        "original sender is claimed"
    ),
    places="each private chat with the bot, keyed by its chat id",
    window=WindowSource.EPISODES,
    window_items=CHAT_WINDOW_SIZE,
    sent="Telegram accepted it and returned its message id",
    description=TELEGRAM_DESCRIPTION,
    text_only=True,
    message_limit=TELEGRAM_MESSAGE_LIMIT,
    audience=Audience.PRIVATE,
    approval_giver=LINE_GIVER,
)

#: How often the typing indicator is renewed while an activation runs. Telegram shows
#: it for about five seconds, so a renewal comes before it lapses (§6:7).
TYPING_RENEWAL: Final = timedelta(seconds=4)

#: How many times one message part, or one fixed line, is sent at most, the first time
#: included, where every failure was one §6:3 lets the writer retry.
SEND_ATTEMPTS: Final = 3

#: The longest wait before a retry, whatever Telegram asked: a longer rate limit is not
#: waited out inside an activation, and the part is recorded *not done*.
RETRY_WAIT_CAP: Final = timedelta(seconds=10)

#: The wait before retrying a request that was never written (§6:3).
NOT_WRITTEN_WAIT: Final = timedelta(seconds=1)

#: How long the reader rests after a poll or a batch that failed, before it polls again.
POLL_BACKOFF: Final = timedelta(seconds=5)

#: How long the reader rests while the line is unavailable — its connection not active,
#: or its token gone — before it polls again (§3:3, §3:7).
UNAVAILABLE_BACKOFF: Final = timedelta(seconds=60)

#: The episodes the window reads, newest, before its messages are cut to its size
#: (§10, §9's window row).
_WINDOW_EPISODES: Final = CHAT_WINDOW_SIZE

#: What separates two waiting messages taken in as one input (§5:5), as the chat's.
_INPUT_SEPARATOR: Final = "\n\n"

#: The breaks a message is split at, coarsest first (§6:6).
_BREAKS: Final = ("\n\n", "\n", " ")

#: A *not done* message's reason, as its effect record names it (§6:5).
_NOT_SENT: Final = "telegram_did_not_send"

#: A message for a chat other than the line's, refused before any byte (§6:1).
_OTHER_CHAT: Final = "telegram_other_chat"


def line_channel(reference: str, chat_id: int) -> ChannelIdentity:
    """The line's channel identity: its connection's reference, with its chat (§2:3).

    Read as (that bot's channel, that chat), so every read of the place, its window
    and its message positions included, is keyed by both: a changed account, or a new
    bot connected for the same account, is a new place.
    """
    return ChannelIdentity(channel_type=TELEGRAM_CHANNEL_TYPE, instance_id=f"{reference}/{chat_id}")


def split_message(text: str, *, limit: int = TELEGRAM_MESSAGE_LIMIT) -> tuple[str, ...]:
    """``text`` as consecutive parts, none longer than ``limit``, holding it in order (§6:6).

    Split at paragraph breaks; a paragraph longer than a part at line breaks, then
    between words; and at the limit only where a run of text has no break. Length is
    :func:`~ai_assistant.core.types.telegram_length`'s, UTF-16 code units, which is
    never fewer than the characters a part holds.

    The one break a split falls at is not carried into either part, and a cut at the
    limit drops nothing. Every other character is sent, in order: a run of spaces,
    line breaks or blank lines inside a part arrives as written. Where a split falls
    in a run of breaks, the run's other breaks go with the text either side of it, as
    far as they fit there; only those that would make a part of their own are not
    sent, because a part that would be blank is not sent. So, wherever no part would
    be blank, the parts with the break each split fell at put back between them give
    back the message exactly.

    Args:
        text: The message.
        limit: The longest part, in UTF-16 code units; Telegram's by default.

    Returns:
        The parts, in order: ``(text,)`` where it fits whole.

    Raises:
        ValueError: If ``limit`` is below 2, which no character outside the Basic
            Multilingual Plane fits.
    """
    if limit < 2:  # noqa: PLR2004 — one character outside the Basic Multilingual Plane
        msg = "a part holds at least one character of any plane"
        raise ValueError(msg)
    return tuple(part for part in _split(text, limit, 0) if part.strip())


def _split(text: str, limit: int, level: int) -> list[str]:
    """``text`` split at ``_BREAKS[level]`` and finer, packed into parts within ``limit``.

    The parts, blank ones included, give back ``text`` exactly with one break put back
    at each split and nothing at a cut; only a blank part, never sent, may run past
    ``limit``. An empty chunk, between two breaks of a run, is packed like any other,
    so the run stays whole inside a part.
    """
    if telegram_length(text) <= limit:
        return [text]
    if level == len(_BREAKS):
        return _cut(text, limit)
    separator = _BREAKS[level]
    parts: list[str] = []
    current: str | None = None
    for chunk in text.split(separator):
        joined = chunk if current is None else current + separator + chunk
        if telegram_length(joined) <= limit:
            current = joined
            continue
        if current is not None and current.strip():
            parts.append(current)  # a split at this break
            current = None
        # What is left of ``current`` is blank, whitespace alone, and leads ``chunk``.
        if telegram_length(chunk) > limit:
            parts.extend(_split(chunk if current is None else joined, limit, level + 1))
            current = None
        elif current is None:
            current = chunk
        else:
            current = _led(parts, current + separator, chunk, limit)
    if current is not None:
        parts.append(current)
    return parts


def _led(parts: list[str], lead: str, chunk: str, limit: int) -> str:
    """``chunk`` led by as much of ``lead``, whitespace alone, as fits beside it in a part.

    ``lead`` does not fit whole beside ``chunk``. What does not fit, its start, is
    appended to ``parts`` as a blank part, which is not sent; the stretch is cut
    there, as a run with no break is, so nothing more is dropped.
    """
    # Every whitespace character is in the Basic Multilingual Plane: one UTF-16 unit.
    dropped = len(lead) - (limit - telegram_length(chunk))
    parts.append(lead[:dropped])
    return lead[dropped:] + chunk


def _cut(text: str, limit: int) -> list[str]:
    """A run with no break, cut at the limit, never inside a character."""
    parts: list[str] = []
    current: list[str] = []
    used = 0
    for character in text:
        width = telegram_length(character)
        if used + width > limit:
            parts.append("".join(current))
            current, used = [], 0
        current.append(character)
        used += width
    if current:
        parts.append("".join(current))
    return parts


@dataclass(frozen=True, slots=True)
class TelegramLineSeams:
    """What the composition root hands the engine for the line, where it is configured.

    Built only while both of the line's settings are set (§3:2-§3:3); the client then
    refuses every call while the connection they name is not active (§3:7).

    Attributes:
        client: The bot, through its contract.
        intake: The line's intake record and its own call records.
        reference: ``Settings.telegram_connection``, which keys the line's channel.
        poll_wait: ``Settings.telegram_poll_wait``.
        poll_bound: ``Settings.telegram_poll_bound``, strictly above the wait.
        send_bound: ``Settings.telegram_send_bound``, one send's or indicator's bound.
        start_wait: ``Settings.telegram_start_wait`` (ADR-0332 §5:3), strictly
            positive: how long after the first message not yet taken in, whatever runs
            (ADR-0349 §8:2), the reader waits before it takes in what has arrived.
        cards: The line's approval cards (ADR-0361 §4), or ``None``, and then a tap is
            dealt with as an update that is not input, and no card is edited.

    Raises:
        ValueError: If ``start_wait`` is not strictly positive.
    """

    client: TelegramBotClient
    intake: TelegramIntakeRecord
    reference: str
    poll_wait: timedelta
    poll_bound: timedelta
    send_bound: timedelta
    start_wait: timedelta = DEFAULT_TELEGRAM_START_WAIT
    cards: TelegramCards | None = None

    def __post_init__(self) -> None:
        """The start wait is strictly positive (ADR-0332 §6:4)."""
        if self.start_wait <= timedelta(0):
            msg = "telegram_start_wait is strictly positive (ADR-0332 §6:4)"
            raise ValueError(msg)

    @property
    def channel(self) -> ChannelIdentity:
        """The line's channel, keyed by its connection and its one chat (§2:3)."""
        return line_channel(self.reference, self.client.chat_id)


@dataclass(frozen=True, slots=True)
class TelegramInput:
    """What the reader brings in for one activation (§5).

    Attributes:
        channel: The line's channel, whose place the reply is written into (§6:1).
        activation_id: The id the activation is admitted with, which the updates are
            marked taken in by (§5:8).
        updates: The updates taken in, ascending: each a text message or a forward
            from the configured account.
        window: The line's episode window (§10), read for the activation once its sight
            is made (:meth:`TelegramReader.windowed`, ADR-0383 §7:9); ``None`` until then.
        senders: Who sent each message, by its id, as the engine found it from the
            Telegram account that sent it before admitting the input (ADR-0366 §4:1,
            ADR-0368 §2:6); empty until then. A forward's is who forwarded it.
        labels: Each update's label, by its id: the chat's starting viewers its line's
            intake record fixed for it at its first intake (ADR-0393 §5:1, ADR-0417 §6's
            ``TelegramUpdateLabel`` row), as the engine read them before admitting the
            input; empty until then, each message then taking anyone.
    """

    channel: ChannelIdentity
    activation_id: str
    updates: tuple[TelegramUpdate, ...]
    window: TranscriptWindow | None = None
    senders: Mapping[int, ReadSender] = field(default_factory=dict)
    labels: Mapping[int, Viewers] = field(default_factory=dict)

    @property
    def messages(self) -> tuple[TelegramMessage, ...]:
        """The input's messages, in the order Telegram gave them."""
        return tuple(one.message for one in self.updates if one.message is not None)

    @property
    def message_viewers(self) -> tuple[Viewers, ...]:
        """Each message's viewers when it arrived: its update's label, or anyone (A2).

        In the order of :attr:`messages`: the viewers its update's label holds
        (:attr:`labels`), the coordinator's ruling A2 on PR #4021, ADR-0417 §6's
        ``RecordedInputMessage`` row; anyone where none is held.
        """
        return tuple(
            self.labels.get(one.update_id, Viewers.anyone())
            for one in self.updates
            if one.message is not None
        )

    @property
    def text(self) -> str:
        """The input: the messages' text, in the order they were sent (§5:5)."""
        return _INPUT_SEPARATOR.join(one.text or "" for one in self.messages)

    @property
    def update_ids(self) -> tuple[int, ...]:
        """The updates' ids, which the intake record marks."""
        return tuple(one.update_id for one in self.updates)

    @property
    def recorded(self) -> tuple[RecordedInputMessage, ...]:
        """Each message as the trigger records it: dated, a forward with its sender (§5:4).

        Each records who sent it where the engine found that (ADR-0368 §2:6), and its
        update's label when it arrived as its stamps' viewers (:attr:`message_viewers`).
        """
        return _recorded(self.messages, self.senders, self.message_viewers)

    def narrowed(self, update_ids: Sequence[int]) -> TelegramInput:
        """The input as its activation took it in: only the updates ``update_ids`` name."""
        kept = frozenset(update_ids)
        updates = tuple(one for one in self.updates if one.update_id in kept)
        positions = {one.message.message_id for one in updates if one.message is not None}
        window = (
            None
            if self.window is None
            else replace(
                self.window,
                input_messages=tuple(
                    one for one in self.window.input_messages if one.position in positions
                ),
            )
        )
        return replace(self, updates=updates, window=window)


def _recorded(
    messages: Sequence[TelegramMessage],
    senders: Mapping[int, ReadSender],
    viewers: Sequence[Viewers],
) -> tuple[RecordedInputMessage, ...]:
    """Each message as an episode records it: dated, a forward with its sender (§5:4).

    Each carries the party the line's kind declares for it (ADR-0351 §2:6, §3:1): its
    sender's words for a message its sender wrote, the person the link its Telegram
    account holds names, or unknown where no identified person is (§3:2), and a forward's
    original sender, claimed, for a forward (§2:7), so an absorption or a take that brings
    these messages brings their parties. Each carries the score code sets from its sender
    and any forward mark (ADR-0395 §3:1, §3:2) under its update's label when it arrived,
    ``viewers`` in the order of ``messages`` (ADR-0417 §6's row), which it keeps wherever
    it joins.
    """
    return tuple(
        _one_recorded(one, senders.get(one.message_id), held)
        for one, held in zip(messages, viewers, strict=True)
    )


def _one_recorded(
    message: TelegramMessage, read: ReadSender | None, viewers: Viewers
) -> RecordedInputMessage:
    """One message as an episode records it (:func:`_recorded`).

    Its score takes its sender's sureness as its reader found it, beside its sender, which
    holds none (ADR-0418 §5:6); a forward's holds its sender's stamp beside the forwarded
    words' (ADR-0417 §6's row).
    """
    forwarded = _sender(message)
    sender = None if read is None else read.sender
    return RecordedInputMessage(
        text=message.text or "",
        sent_at=message.sent_at,
        position=message.message_id,
        forwarded_from=forwarded,
        party=message_party(TELEGRAM_CHANNEL_TYPE, forwarded, sender),
        sender=sender,
        score=arrived_message_score(
            sender, None if read is None else read.sureness, forwarded, viewers
        ),
    )


def _sender(message: TelegramMessage) -> ClaimedAuthor | None:
    """A forward's original sender, claimed, as Telegram reported it; ``None`` otherwise."""
    origin = message.forward_origin
    if origin is None:
        return None
    return ClaimedAuthor(name=origin.name, account_id=origin.account_id)


def is_stop_command(message: TelegramMessage) -> bool:
    """Whether a message from the configured account in its chat is a stop (ADR-0332 §8:1).

    Not forwarded, its whole text :data:`STOP_COMMAND`, and its ``command`` that too:
    Telegram marked the text as a ``bot_command`` entity at its first character. Nothing
    else is one (§8:2): a forward, ``/stop@`` followed by a name, ``/stop`` without the
    entity, and text that only mentions it. That the message is the configured
    account's, in its private chat, is the reader's to have checked first (§5:1).
    """
    return (
        message.forward_origin is None
        and message.text == STOP_COMMAND
        and message.command == STOP_COMMAND
    )


async def _finished[O: TelegramOutcome](
    intake: TelegramIntakeRecord,
    attempt: str,
    call: Callable[[], Awaitable[O]],
) -> O:
    """Make one claimed call and finish its record with what came of it (§13:2).

    A call cancelled from outside may have reached Telegram, so its record is finished
    *unknown* before the cancellation goes on, so it is never left open by a shutdown
    (T2's ordering note). **The finish is awaited to its end whatever else is
    cancelled meanwhile**: a shutdown's drain cancels what is left after its budget,
    and a finish abandoned then would still be writing when the store is closed
    (ADR-0042 §2), so a further cancellation is held until the write has returned and
    the cancellation then goes on. A record that cannot be finished stays claimed with
    no outcome, which is never resolved by guessing; the call's outcome is still
    returned.

    Raises:
        CancelledError: Re-raised once the record is finished.
    """
    try:
        outcome = await call()
    except asyncio.CancelledError:
        finishing = asyncio.ensure_future(
            intake.finish(attempt, TelegramOutcome(failure=TelegramFailure.UNKNOWN))
        )
        while not finishing.done():
            with contextlib.suppress(asyncio.CancelledError):
                await asyncio.shield(finishing)
        if not finishing.cancelled() and finishing.exception() is not None:
            _log.warning("telegram_call_unfinished", stage="line", reason="store_failed")
        raise
    try:
        await intake.finish(attempt, outcome)
    except TelegramIntakeRecordError:
        _log.warning("telegram_call_unfinished", stage="line", reason="store_failed")
    return outcome


def _wait_before_retry(outcome: TelegramOutcome) -> float | None:
    """How long to wait before §6:3's retry, or ``None`` where there is none."""
    if outcome.failure is None or not outcome.failure.retryable:
        return None
    if outcome.failure is TelegramFailure.RATE_LIMITED:
        asked = outcome.retry_after_seconds
        if asked is not None and asked > RETRY_WAIT_CAP.total_seconds():
            return None
        return float(asked or NOT_WRITTEN_WAIT.total_seconds())
    return NOT_WRITTEN_WAIT.total_seconds()


class TelegramWriter:
    """The line's writer, its actuator: *send a message* into the one chat (§6, §9:2).

    It writes an activation's messages (:meth:`for_place`), the fixed lines the line
    sends by rule (:meth:`fixed`), and the typing indicator (:meth:`typing`). Every call
    goes to the client's one chat, which is the settings' (§6:1), and the channel's
    rules — text only, and only that chat — hold here whatever a model produced (§9:2).
    """

    def __init__(
        self,
        *,
        client: TelegramBotClient,
        intake: TelegramIntakeRecord,
        channel: ChannelIdentity,
        send_bound: timedelta,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        """Wire the writer to the bot, the line's records and its one place.

        Args:
            client: The bot.
            intake: Where a fixed line's and a typing indicator's calls are claimed.
            channel: The line's channel, whose place is the one chat (§2:3).
            send_bound: The bound on one send or indicator (§11:12).
            sleep: How the writer waits before a retry and between renewals.
        """
        self._client = client
        self._intake = intake
        self._channel = channel
        self._send_bound = send_bound
        self._sleep = sleep

    def for_place(self, channel: ChannelIdentity) -> PlaceWriter:
        """The writer of an activation's messages into ``channel``'s place (§6:1).

        A place other than the line's is refused at :meth:`deliver` time, before any
        byte is sent: the activation's place is its input's (ADR-0306 §4:7), and the
        line writes to the chat its settings name and nowhere else.
        """
        return _PlaceWriter(self, channel)

    async def deliver(self, channel: ChannelIdentity, text: str, *, effect_id: str) -> Delivery:
        """Send one activation message, claimed under ``effect_id``, in parts (§6:2-§6:6).

        A message is *sent* when Telegram accepted every part and returned its id: the
        effect record's position is the last part's, which a reply to the message's
        end, where its question is, quotes (§6:2, §4:13). A message cut short between
        parts is never recorded done: it is *unknown* where the part that failed may
        have reached Telegram, and *not done* otherwise, and what the chat holds of it
        is what the episode records as sent. The whole text is sent, however long: the
        line splits a message and cuts none (§6:6).

        Returns:
            What came of it.
        """
        if channel != self._channel:
            _log.warning("telegram_message_unsent", stage="writer", reason="other_chat")
            return Delivery(ToolOutcome.FAILED, reason=_OTHER_CHAT)
        parts = split_message(text)
        sent: list[str] = []
        last: int | None = None
        for part in parts:
            outcome = await self._send(part, attempt=effect_id)
            if outcome is None or not outcome.done:
                return _cut_short(outcome, sent, len(parts))
            sent.append(part)
            last = outcome.message_id
        if last is None:
            return Delivery(ToolOutcome.FAILED, reason=_NOT_SENT)
        return Delivery(ToolOutcome.SUCCEEDED, position=last, written=text)

    async def _send(self, text: str, *, attempt: str) -> TelegramSendOutcome | None:
        """Send one part, retrying only as §6:3 allows; ``None`` where it cannot be sent."""
        outcome: TelegramSendOutcome | None = None
        for tried in range(1, SEND_ATTEMPTS + 1):
            try:
                outcome = await self._client.send(
                    attempt=attempt,
                    chat_id=self._client.chat_id,
                    text=text,
                    timeout=self._send_bound,
                )
            except ValueError:
                # Refused before anything was read: nothing reached Telegram.
                _log.warning("telegram_message_unsent", stage="writer", reason="unsendable")
                return None
            wait = _wait_before_retry(outcome)
            if wait is None or tried == SEND_ATTEMPTS:
                return outcome
            await self._sleep(wait)
        return outcome

    async def fixed(self, claim: Callable[[], Awaitable[str | None]], text: str) -> bool:
        """Send one fixed line by rule, each try claimed through ``claim`` (§13:2).

        ``claim`` is the intake record's claim for the line — a non-text message's
        reply, or the message after a restart — which answers ``None`` where no line
        may be sent: one already sent, possibly sent, or refused for good. A try that
        came back with a failure §6:3 lets the writer retry is claimed again, which is
        the retry, as many times as :data:`SEND_ATTEMPTS` allows.

        Returns:
            Whether the line was claimed at least once, so the intake record holds it.

        Raises:
            TelegramIntakeRecordError: If the record cannot be written for the claim.
        """
        claimed = False
        for tried in range(1, SEND_ATTEMPTS + 1):
            attempt = await claim()
            if attempt is None:
                return claimed
            claimed = True
            outcome = await _finished(
                self._intake,
                attempt,
                partial(
                    self._client.send,
                    attempt=attempt,
                    chat_id=self._client.chat_id,
                    text=text,
                    timeout=self._send_bound,
                ),
            )
            wait = _wait_before_retry(outcome)
            if wait is None or tried == SEND_ATTEMPTS:
                if not outcome.done:
                    _log.info(
                        "telegram_fixed_line_unsent", stage="writer", reason=_failure(outcome)
                    )
                return claimed
            await self._sleep(wait)
        return claimed

    async def typing(self, activation_id: str) -> None:
        """Renew the typing indicator for ``activation_id`` until cancelled (§6:7).

        Each renewal is claimed on the intake record and finished with its outcome; a
        renewal cut off by the cancellation is finished *unknown*. It shows the
        assistant's state to the user's end and writes nothing into the chat
        (ADR-0292 §11:7). A record that cannot be claimed ends the renewals: nothing is
        sent unclaimed (§13:2).
        """
        while True:
            try:
                attempt = await self._intake.claim_typing(activation_id)
            except TelegramIntakeRecordError:
                _log.warning("telegram_typing_stopped", stage="writer", reason="store_failed")
                return
            await _finished(
                self._intake,
                attempt,
                partial(
                    self._client.show_typing,
                    attempt=attempt,
                    chat_id=self._client.chat_id,
                    timeout=self._send_bound,
                ),
            )
            await self._sleep(TYPING_RENEWAL.total_seconds())


def _cut_short(outcome: TelegramSendOutcome | None, sent: Sequence[str], parts: int) -> Delivery:
    """A message whose part was not sent: unknown where it may have been, else not done."""
    written = _INPUT_SEPARATOR.join(sent) if sent else None
    if outcome is not None and outcome.failure is TelegramFailure.UNKNOWN:
        _log.info("telegram_message_unknown", stage="writer", parts_sent=len(sent), parts=parts)
        return Delivery(ToolOutcome.INDETERMINATE, written=written)
    reason = (
        _NOT_SENT
        if outcome is None or outcome.failure is None
        else f"{_NOT_SENT}:{outcome.failure.value}"
    )
    _log.info("telegram_message_unsent", stage="writer", parts_sent=len(sent), parts=parts)
    return Delivery(ToolOutcome.FAILED, reason=reason, written=written)


def card_notice(request: ApprovalRequest, *, now: datetime) -> str:
    """What a card too long for one Telegram message shows instead (ADR-0361 §4:4).

    Plain text, well within one message: that the request is answered on the hub page,
    the capability it asks about, when it expires, and its state.

    Args:
        request: The request.
        now: The instant it is rendered at.

    Returns:
        The text.
    """
    whole = card_text(request, CardFacts(origin=None, read_outside=False), now=now)
    state = whole.rsplit("\n", 1)[-1]
    return "\n".join(
        (
            f"Approval needed: {request.call.tool.capability}",
            CARD_TOO_LONG_LINE,
            "",
            state,
        )
    )


def _buttons(token: str) -> tuple[TelegramButton, ...]:
    """A card's Approve and Deny buttons, each carrying the card's token (§4:2, §4:10)."""
    return (
        TelegramButton(label=APPROVE_LABEL, data=f"{token}{_VERB_SEPARATOR}{_APPROVE_VERB}"),
        TelegramButton(label=DENY_LABEL, data=f"{token}{_VERB_SEPARATOR}{_DENY_VERB}"),
    )


def _mint_token() -> str:
    """An opaque token for one card's buttons, naming no record (ADR-0361 §4:10)."""
    return secrets.token_urlsafe(16)


#: How a card's post went, by the failure it came back with (ADR-0361 §2:7).
_POST_FAILED: Final = {
    TelegramFailure.UNAVAILABLE: CardOutcome.NOT_POSTED,
    TelegramFailure.UNKNOWN: CardOutcome.UNKNOWN,
}


def _ended_by(episode: EpisodicMemory, moment: datetime) -> bool:
    """Whether ``episode``'s processing ended at or before ``moment`` (ADR-0455 §5:2)."""
    processing = episode.processing_record
    return (
        processing is not None
        and processing.ended_at is not None
        and (processing.ended_at <= moment)
    )


class TelegramCards:
    """The line's approval cards: the post, the edits and the tap (ADR-0361 §4).

    **The post** (:meth:`post`, §4:2-§4:4) is ``request_approval``'s
    :class:`~ai_assistant.orchestration.approval_calls.CardPoster`: one card, sent into
    the line's one chat whatever place asked, as the assistant's own message, under the
    request's id, the durable record written before it; the card and its token are then
    recorded on the request, which completes it (``PlanStore.record_approval_card``). A
    send is retried only as ADR-0323 §6:3 allows, never one whose outcome is unknown.

    **The edits** (:meth:`refresh`, §4:5) are the hub's own, no message and no act of any
    activation: after every poll the reader has it read the requests its cards are on,
    and each card whose rendering changed is edited in place to show the request's
    state, its buttons taken away once it is no longer pending. An edit that fails
    changes nothing in the store, and one Telegram may retry is tried again at the next
    read. After a start it reads the person's requests once, so a card whose request
    changed while the hub was down is edited too.

    **The tap** (:meth:`tap`, §4:7-§4:10) is a command: its token is resolved by the
    store's read by card token, and who tapped, and at what level, are read through the
    link of the account the callback names as its sender, as a message from it is read
    (ADR-0377 §2:1, §2:2). A tap whose token resolves to no request, or to a request
    whose person is not the one read, identified, is left unanswered (ADR-0362 §4:4,
    ADR-0377 §3:5): a tapper at none is an unidentified sender (ADR-0368 §9:4).
    One from the request's person below ``normal``, read when it lands, changes nothing and
    is answered with
    :data:`TAP_NOT_ANSWERED_LINE` (§3:1 to §3:4). Otherwise the request is marked approved
    or denied with the tap's instant as the line's ``ApprovalGiver`` and the person and
    level read (§4:1), in one step where the first tap wins, the callback answered, the
    card edited and the Approvals sensor woken.
    """

    def __init__(  # noqa: PLR0913 — the bot and its records, the stores, the person, the clock and the two seams a test varies
        self,
        *,
        client: TelegramBotClient,
        intake: TelegramIntakeRecord,
        channel: ChannelIdentity,
        send_bound: timedelta,
        plans: PlanStore,
        memory: MemoryStore,
        identities: IdentityStore | None,
        person: str,
        now: Clock,
        mint: Callable[[], str] = _mint_token,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        """Wire the cards to the bot, the line's records, its one place and the stores.

        Args:
            client: The bot.
            intake: Where a tap's answer is claimed, as ``/stop``'s is (§13:2).
            channel: The line's channel, whose place is the one chat (§2:3).
            send_bound: The bound on one call (§11:12).
            plans: The plan store, which holds the Approvals channel's requests.
            memory: The memory store, where a card's facts are read again after a start
                from the asking activation's episode.
            identities: The identity store a tapper's link is read from (ADR-0377 §2),
                or ``None`` where none is wired, which reads as links that cannot be
                read (ADR-0374 §2:1).
            person: The line's person, the configured account's, whose requests' cards
                the line's chat holds: the window shows them and a start reads them to
                edit (§4:3, §4:5). Whom a tap may answer is read through the tapper's
                link instead (ADR-0377 §3:1).
            now: The wall clock, in UTC.
            mint: Mints a card's token.
            sleep: How a retry waits.
        """
        self._client = client
        self._intake = intake
        self._channel = channel
        self._send_bound = send_bound
        self._plans = plans
        self._memory = memory
        self._identities = identities
        self._person = person
        self._now = now
        self._mint = mint
        self._sleep = sleep
        self._wake: Callable[[], None] | None = None
        #: The facts each card this process posted shows, by its request.
        self._facts: dict[str, CardFacts] = {}
        #: What each card shows now, as last sent or edited, by request and position.
        self._shown: dict[tuple[str, int], tuple[str, bool]] = {}
        #: The requests whose cards on the line may still need an edit, in the order
        #: they are next looked at: one looked at goes to the end.
        self._watched: dict[str, None] = {}
        #: Whether the first read after a start is still owed.
        self._settled = False
        #: The words each card was posted with, by its request, as this process sent it.
        self._posted: dict[str, str] = {}

    def wake_with(self, wake: Callable[[], None]) -> None:
        """Have a tap that changed a request wake the Approvals sensor (§3:4).

        The composition root hands it the engine's ``approvals_changed`` once the engine
        is built, which is after the line's seams.
        """
        self._wake = wake

    # --- the post (§4:2-§4:4) ---

    async def post(
        self, request: ApprovalRequest, facts: CardFacts, *, plans: Bound[PlanStore]
    ) -> CardPosted:
        """Post ``request``'s card into the line's chat, and say how it went (§2:7, §4:2).

        The card is recorded on its request through ``plans``, the plan store bound to the
        sight of the work that asked, never its writing sight, whose own request it is and
        which that store holds (ADR-0383 §7:4, §7:5; ADR-0457 §5:1).

        Returns:
            Sent, with what it sent; *not done* or *unknown*, as ADR-0323 §6:2-§6:5
            record a message; or *not posted* where the line is not connected.
        """
        request_id = str(request.id)
        self._facts[request_id] = facts
        now = self._now()
        text = card_text(request, facts, now=now)
        token = self._mint()
        buttons = _buttons(token)
        if telegram_length(text) > TELEGRAM_MESSAGE_LIMIT:
            # §4:4: no buttons, and the panel shows it whole.
            text, buttons = card_notice(request, now=now), ()
        outcome = await self._retried(
            partial(
                self._client.send_with_buttons,
                attempt=request_id,
                chat_id=self._client.chat_id,
                text=text,
                buttons=buttons,
                timeout=self._send_bound,
            )
            if buttons
            else partial(
                self._client.send,
                attempt=request_id,
                chat_id=self._client.chat_id,
                text=text,
                timeout=self._send_bound,
            )
        )
        if outcome is None:
            _log.warning("approval_card_unsent", stage="writer", reason="unsendable")
            return CardPosted(CardOutcome.NOT_DONE)
        failure = outcome.failure
        if failure is TelegramFailure.UNAVAILABLE:
            _log.info("approval_card_unsent", stage="writer", reason="unavailable")
            return CardPosted(CardOutcome.NOT_POSTED)
        if failure is None or failure is TelegramFailure.UNKNOWN:
            await self._recorded(plans, request_id, outcome.message_id, token if buttons else None)
            if outcome.message_id is not None:
                self._shown[request_id, outcome.message_id] = (text, bool(buttons))
                self._posted[request_id] = text
            self._watched[request_id] = None
        card = (
            CardOutcome.SENT if failure is None else _POST_FAILED.get(failure, CardOutcome.NOT_DONE)
        )
        _log.info("approval_card_posted", stage="writer", card=card.value)
        return CardPosted(card, _delivery(text, self._channel, failure))

    async def _recorded(
        self,
        plans: Bound[PlanStore],
        request_id: str,
        position: int | None,
        token: str | None,
    ) -> None:
        """Record the card on its request, with its token (§4:10); a fault is logged.

        Through ``plans``, bound to the asking work's sight, never its writing sight
        (ADR-0383 §7:5, ADR-0457 §5:1): a work's write.
        """
        try:
            await plans.record_approval_card(
                request_id, ApprovalCard(place=self._channel, position=position, token=token)
            )
        except PlanningError:
            _log.warning("approval_card_unrecorded", stage="writer", reason="store_failed")

    async def _retried(
        self, call: Callable[[], Awaitable[TelegramSendOutcome]]
    ) -> TelegramSendOutcome | None:
        """One send, retried only as ADR-0323 §6:3 allows; ``None`` where it cannot be sent."""
        outcome: TelegramSendOutcome | None = None
        for tried in range(1, SEND_ATTEMPTS + 1):
            try:
                outcome = await call()
            except ValueError:
                return None  # refused before anything was read: nothing reached Telegram
            wait = _wait_before_retry(outcome)
            if wait is None or tried == SEND_ATTEMPTS:
                return outcome
            await self._sleep(wait)
        return outcome

    # --- the edits (§4:5) ---

    async def refresh(self) -> None:
        """Edit each card whose request's state changed since it was last shown (§4:5).

        Never raises but for a cancellation or a defect: a store that cannot be read
        edits nothing now, and the next read tries again.
        """
        try:
            if not self._settled:
                await self._settle()
                self._settled = True
            if not self._watched:
                return
            asked = list(self._watched)
            found = {str(one.id): one for one in await self._plans.approval_requests(sorted(asked))}
        except PlanningError:
            _log.warning("approval_cards_unread", stage="reader", reason="store_failed")
            return
        budget = _EDITS_PER_READ
        for request_id in asked:
            request = found.get(request_id)
            if request is None:
                # Gone from the store. A card posted while the read was out is not in
                # ``asked``, and stays watched.
                self._watched.pop(request_id, None)
                continue
            if budget <= 0:
                break
            done, tried = await self._edited(request, budget)
            budget -= tried
            if tried:
                # Looked at with an edit: to the end, so every watched card has its turn.
                self._watched.pop(request_id, None)
                self._watched[request_id] = None
            if done and _settled_state(request):
                self._watched.pop(request_id, None)

    async def _settle(self) -> None:
        """Read the person's requests once after a start, to check every card on the line.

        Which edits landed is held in memory alone, so after a start any card may show a
        state its request has left: one whose edit a stop cut off, whatever its age, or
        one whose request the sensor ended before this first read. So every request with
        a card on the line is watched, newest first, and each read edits as many as its
        bound allows (:data:`_EDITS_PER_READ`), each card in turn; one that can still
        change stays watched, and a settled one leaves once its card shows it. Telegram
        refuses an edit that would change nothing, which costs a call and changes nothing.

        Raises:
            PlanningError: If the store cannot be read.
        """
        requests = await self._plans.person_approval_requests(
            self._person, tuple(ApprovalRequestState)
        )
        carded = [one for one in requests if any(self._on_line(card) for card in one.cards)]
        self._watched.update(dict.fromkeys(str(one.id) for one in reversed(carded)))

    async def on_line(
        self, *, plans: Bound[PlanStore], memory: Bound[MemoryStore]
    ) -> dict[int, tuple[LineMessage, str]]:
        """The cards the line's chat holds, each its asking activation's message (§4:3).

        For a work's window, so read through the plan store and the memory store bound to
        the work's sight (ADR-0383 §7:7): a request, or the episode its card's words are
        read from, that the sight does not see is no card here (§8:3). A card is its
        asking activation's message, recorded by that episode's call entry (ADR-0361
        §4:3), and shows what its request does not record from it (``CardFacts``), so
        it is shown, and linked to that activation, only where the bound memory store
        returns that episode (ADR-0420 §6:3, §6:6), whether its words are this process's
        own or read from the entry: a card this process posted is read so as one after a
        start is (pre-review BLK-1).

        The newest, as many as a window shows, whatever place asked (§4:2), each at its
        position, linked to its request's asking activation by the card's own record,
        and in the words the chat shows: the card as it stands. A store that cannot be
        read shows none, the conservative direction, and the window is still brought in.

        The window shows a card in the words it was posted with, which its call's entry
        holds (§4:3, ADR-0356 §8:4): an edit is no message (§4:5), and one that did not
        land would otherwise show words the chat never held. A card whose posted words
        cannot be told, as one whose episode cannot be read, is not shown.

        Returns:
            Each card as the window shows it, and the activation that asked, by its
            position.
        """
        try:
            requests = await plans.person_approval_requests(
                self._person, tuple(ApprovalRequestState)
            )
        except PlanningError:
            _log.warning("approval_cards_unread", stage="reader", reason="store_failed")
            return {}
        placed = sorted(
            (
                (card.position, one, card)
                for one in requests
                for card in one.cards
                if self._on_line(card) and card.position is not None
            ),
            key=lambda item: item[0],
        )[-CHAT_WINDOW_SIZE:]
        if not placed:
            return {}
        try:
            asked = await memory.get_many(
                list(dict.fromkeys(f"activation:{one.activation_id}" for _, one, _ in placed))
            )
        except MemoryStoreError:
            _log.warning("approval_card_facts_unread", stage="reader", reason="store_failed")
            return {}
        shown: dict[int, tuple[LineMessage, str]] = {}
        for position, request, card in placed:
            episode = asked.get(f"activation:{request.activation_id}")
            processing = episode.processing_record if isinstance(episode, EpisodicMemory) else None
            if processing is None:
                # ADR-0420 §6:3, §6:6: its asking episode is not returned, so neither the
                # card nor its link is shown, from this process's words or the entry's.
                continue
            text = self._posted.get(str(request.id))
            if text is None:
                text = self._entry_words(request, card, processing)
            if text is None:
                continue
            message = LineMessage(
                position=position,
                written_at=request.written_at,
                author=MessageAuthor.ASSISTANT,
                text=text,
                # ADR-0394 §2:1, ADR-0395 §5:3: a card's words are its request's, a
                # stored record, by its score, say and level.
                people=Recorded.of(request),
            )
            shown[position] = (message, str(request.activation_id))
        return shown

    def _on_line(self, card: ApprovalCard) -> bool:
        """Whether ``card`` is in the line's chat, at a position the hub can edit it by."""
        return card.place == self._channel and card.position is not None

    async def _edited(self, request: ApprovalRequest, budget: int) -> tuple[bool, int]:
        """Edit the request's cards to show it as it stands, within ``budget`` edits.

        A card whose rendering has not changed is not edited. An edit Telegram may retry
        leaves the card owed, and any other outcome settles it, so the same rendering is
        never sent twice: an edit Telegram refused or never answered is not tried again
        until the request changes.

        Returns:
            Whether every card shows it, and how many edits were made.
        """
        now = self._now()
        facts = await self._facts_of(request)
        if facts is None:
            return False, 0
        settled = True
        tried = 0
        for card in request.cards:
            if not self._on_line(card):
                continue
            assert card.position is not None  # noqa: S101 — _on_line read it
            text, buttons = self._rendered(request, card, facts, now=now)
            key = (str(request.id), card.position)
            if self._shown.get(key) == (text, bool(buttons)):
                continue
            if tried >= budget:
                settled = False
                continue
            tried += 1
            outcome = await self._edit(str(request.id), card.position, text, buttons)
            if outcome.failure is not None and outcome.failure.retryable:
                settled = False
                continue
            self._shown[key] = (text, bool(buttons))
        return settled, tried

    async def _posted_words(
        self, request: ApprovalRequest, card: ApprovalCard, *, memory: MemoryStore
    ) -> str | None:
        """For an edit, the words a card was posted with: as this process sent them, or by entry.

        After a start, from the asking episode, read through ``memory``, the cards' own
        store, an edit being the hub's own (§4:5); a work's window reads the episode
        through the store bound to its sight instead, whatever this process holds
        (:meth:`on_line`). The ``request_approval`` entry of the request's round, as
        :meth:`_entry_words` finds it, so two cards of one round are never confused.
        ``None`` where no entry holds them.
        """
        held = self._posted.get(str(request.id))
        if held is not None:
            return held
        try:
            record = await memory.get(f"activation:{request.activation_id}")
        except MemoryStoreError:
            _log.warning("approval_card_facts_unread", stage="reader", reason="store_failed")
            return None
        processing = record.processing_record if isinstance(record, EpisodicMemory) else None
        if processing is None:
            return None
        return self._entry_words(request, card, processing)

    def _entry_words(
        self, request: ApprovalRequest, card: ApprovalCard, processing: EpisodeProcessingRecord
    ) -> str | None:
        """The words the asking episode's entry holds this card posted with (§4:3).

        The ``request_approval`` entry of the request's round delivered into the line's
        chat whose words are this card as it was posted, pending, with the origin its
        trigger records and with or without the outside line; held for the process once
        found. ``None`` where no entry holds them.
        """
        sent = {
            one.delivered.words
            for one in processing.call_records
            if one.round == request.round
            and one.capability == REQUEST_APPROVAL_CAPABILITY
            and one.delivered is not None
            and one.delivered.went == self._channel
        }
        target = processing.trigger.channel or processing.trigger.target
        origin = target if isinstance(target, ChannelIdentity) else None
        as_posted = request.model_copy(
            update={
                "state": ApprovalRequestState.PENDING,
                "answer": None,
                "ticket": None,
                "spent_by": None,
                "pushed_to": None,
            }
        )
        for read_outside in (False, True):
            facts = CardFacts(origin=origin, read_outside=read_outside)
            text, _ = self._rendered(as_posted, card, facts, now=request.written_at)
            if text in sent:
                self._posted[str(request.id)] = text
                self._facts.setdefault(str(request.id), facts)
                return text
        return None

    @staticmethod
    def _rendered(
        request: ApprovalRequest, card: ApprovalCard, facts: CardFacts, *, now: datetime
    ) -> tuple[str, tuple[TelegramButton, ...]]:
        """What one card shows now, and its buttons: none once the request is not pending.

        §4:4: a card that does not fit one message, as posted or as its state grew it,
        shows what a card too long to post shows, with no buttons.
        """
        text = card_text(request, facts, now=now)
        long = card.token is None or telegram_length(text) > TELEGRAM_MESSAGE_LIMIT
        if long:
            text = card_notice(request, now=now)
        pending = card_state(request, now=now) == "pending"
        token = card.token
        return text, (_buttons(token) if pending and not long and token is not None else ())

    async def _edit(
        self, request_id: str, position: int, text: str, buttons: tuple[TelegramButton, ...]
    ) -> TelegramOutcome:
        """One edit, under an attempt naming the request and the step (§4:5).

        ADR-0323 §13:2 for a card's edit is interim here: ADR-0362 settles whether it is
        claimed on a record of the line's own.
        """
        try:
            outcome = await self._client.edit_message(
                attempt=f"{request_id}/edit/{position}",
                chat_id=self._client.chat_id,
                message_id=position,
                text=text,
                buttons=buttons,
                timeout=self._send_bound,
            )
        except ValueError:
            _log.warning("approval_card_unedited", stage="reader", reason="unsendable")
            return TelegramOutcome(failure=TelegramFailure.REFUSED)
        if not outcome.done:
            _log.info("approval_card_unedited", stage="reader", reason=_failure(outcome))
        return outcome

    async def _facts_of(self, request: ApprovalRequest) -> CardFacts | None:
        """What the request's card shows beside it: posted here, or read from its episode.

        After a start, from the asking activation's episode: the facts its card's entry
        shows it was posted with (:meth:`_posted_words`); or, where no entry holds it,
        its trigger's channel and whether its ``request_approval`` entries in the
        request's round rest on outside content (ADR-0356 §8:7), an episode holding no
        such entry showing the outside line, the cautious reading. ``None`` where the
        episode cannot be read now.
        """
        held = self._facts.get(str(request.id))
        if held is not None:
            return held
        card = next((one for one in request.cards if self._on_line(one)), None)
        if (
            card is not None
            and await self._posted_words(request, card, memory=self._memory) is not None
        ):
            # Its entry held the card as posted, and so the facts it was posted with.
            return self._facts[str(request.id)]
        try:
            record = await self._memory.get(f"activation:{request.activation_id}")
        except MemoryStoreError:
            _log.warning("approval_card_facts_unread", stage="reader", reason="store_failed")
            return None
        processing = record.processing_record if isinstance(record, EpisodicMemory) else None
        if processing is None:
            facts = CardFacts(origin=None, read_outside=True)
        else:
            target = processing.trigger.channel or processing.trigger.target
            entries = [
                one
                for one in processing.call_records
                if one.round == request.round and one.capability == REQUEST_APPROVAL_CAPABILITY
            ]
            facts = CardFacts(
                origin=target if isinstance(target, ChannelIdentity) else None,
                read_outside=not entries or any(one.marked for one in entries),
            )
        self._facts[str(request.id)] = facts
        return facts

    # --- the tap (§4:7-§4:10) ---

    async def tap(
        self, callback: TelegramCallback, claim: Callable[[], Awaitable[str | None]]
    ) -> None:
        """Carry out a tap from an addressee of the request: mark, answer, edit and wake (§4:9).

        Who tapped, and at what level, are read through the link of the account the
        callback names as its sender, as a message arriving by it now would be (ADR-0377
        §2:1, §2:2). The tap goes ahead only where its token resolves to a request among
        whose addressees that person is, identified (ADR-0362 §4:4, ADR-0418 §7:3). Where it
        resolves to none, to a request that does not ask the tapper, or the tapper is not
        identified, at weak or above
        (ADR-0368 §9:4), or the store cannot say,
        nothing is claimed, marked or answered, and the callback's spinner times out on the
        phone, as ADR-0323 §5:2 leaves another account's update (ADR-0377 §3:5).

        A tap from an addressee on a request it could answer now, pending and before its
        expiry, answers it only at or above ``normal`` (§3:1 as ADR-0413 §4:8 replaces it,
        ADR-0418 §7:3). Below it, it changes nothing: the request is not marked, no card is
        edited, and the callback is answered with :data:`TAP_NOT_ANSWERED_LINE` alone (§3:3,
        §3:4), or, where another tap answered the request meanwhile, with its state (§4:9). On a
        request no tap can answer now the tap is carried out as before, and the store's
        step answers it with the request's state.

        The answer records the speaker and sureness read (ADR-0418 §7:2).

        ``claim`` is the intake record's claim of the tap's answer, which records the
        update answered, as ``/stop``'s does: a tap the record already holds was carried
        out, and a repeated fetch changes nothing and answers nothing.

        Raises:
            TelegramIntakeRecordError: If the record cannot be written for the claim;
                nothing is then changed.
        """
        resolved = await self._resolved(callback)
        if resolved is None:
            return  # ADR-0362 §4:4: no request, so no answer goes ahead
        request, state = resolved
        tapper = await sender_of(
            self._identities, line_account(callback.sender_id), stage="telegram_cards"
        )
        if not tapper.identified or tapper.person not in request.addressees:
            # ADR-0418 §7:3, ADR-0377 §3:5: a tap by anyone not among the request's
            # addressees, an unidentified sender's at none among them (ADR-0368 §9:4),
            # settles nothing, as another account's update (§5:2).
            _log.info("approval_tap_refused", stage="reader", reason="not_the_persons")
            return
        now = self._now()
        short = self._falls_short(request, tapper, now=now)
        first = await claim()
        if first is None:
            return  # held already: a repeat carries nothing out (§5:9)
        if short:
            # ADR-0377 §3:3, §3:4: nothing marked, no card edited, the one fixed text.
            await self._answered(callback, await self._unanswered(request, now=now), first, claim)
            return
        words, shown = await self._marked(request, state, tapper, at=now)
        await self._answered(callback, words, first, claim)
        self._watched[str(shown.id)] = None
        await self._edited(shown, _EDITS_PER_READ)

    @staticmethod
    def _falls_short(request: ApprovalRequest, tapper: ReadSender, *, now: datetime) -> bool:
        """Whether a tap by an addressee of the request falls below ``normal`` (§3:1).

        Only a request a tap could answer now, pending and before its expiry, is weighed:
        on any other the store's step changes nothing whoever tapped. The level is
        ``normal`` (ADR-0377 §3:1 as ADR-0413 §4:8 replaces it), the built condition kept
        beside a ticket's call being checked at ``confirmed`` (ADR-0418 §10:2).
        """
        if card_state(request, now=now) != "pending":
            return False
        if tapper.sureness is None or tapper.sureness < TAP_LEVEL_NEEDED:
            _log.info("approval_tap_not_answered", stage="reader", reason="below_level")
            return True
        return False

    async def _unanswered(self, request: ApprovalRequest, *, now: datetime) -> str:
        """What a tap that marked nothing is answered with (ADR-0377 §3:4, §4:9).

        The request is read again: another tap may have answered it while the tap was
        read, and a later tap is answered with the state the first gave it. Where it still
        waits, or cannot be read again, the one fixed text. Never raises but for a
        cancellation.
        """
        try:
            again = await self._plans.approval_requests([str(request.id)])
        except PlanningError:
            _log.warning("approval_tap_unread", stage="reader", reason="store_failed")
            return TAP_NOT_ANSWERED_LINE
        current = again[0] if again else request
        if card_state(current, now=now) == "pending":
            return TAP_NOT_ANSWERED_LINE
        return _TAP_ALREADY.get(current.state, _TAP_EXPIRED)

    async def _resolved(
        self, callback: TelegramCallback
    ) -> tuple[ApprovalRequest, ApprovalRequestState] | None:
        """The tap's request and the state its button asks for, or ``None`` (ADR-0362 §4:4).

        ``None`` where the data is malformed, the token names no card of this channel's,
        or the store failed to read it. Whose request it is, is the tap's to weigh against
        who tapped (ADR-0377 §3:1). Never raises but for a cancellation.
        """
        data = callback.data or ""
        token, _, verb = data.rpartition(_VERB_SEPARATOR)
        if not token or verb not in {_APPROVE_VERB, _DENY_VERB}:
            _log.info("approval_tap_ignored", stage="reader", reason="malformed")
            return None
        try:
            request = await self._plans.approval_request_by_token(token)
        except PlanningError:
            _log.warning("approval_tap_unread", stage="reader", reason="store_failed")
            return None
        if request is None or not any(
            one.token == token and one.place == self._channel for one in request.cards
        ):
            _log.info("approval_tap_ignored", stage="reader", reason="unknown_token")
            return None
        state = (
            ApprovalRequestState.APPROVED if verb == _APPROVE_VERB else ApprovalRequestState.DENIED
        )
        return request, state

    async def _marked(
        self,
        request: ApprovalRequest,
        state: ApprovalRequestState,
        tapper: ReadSender,
        *,
        at: datetime,
    ) -> tuple[str, ApprovalRequest]:
        """Mark ``request`` as the tap asks; what to answer, and the request as it stands.

        The first tap to land wins, and a later one is answered with the request's state
        (§4:9). The answer records ``tapper``'s speaker and sureness (ADR-0418 §7:2), and
        the tap's instant ``at`` (ADR-0377 §4:1). Never raises but for a cancellation: a
        store that fails is answered so.
        """
        try:
            step = await self._plans.answer_approval_request(
                str(request.id),
                state,
                ApprovalTap(
                    who=ApprovalGiver.USER_TAP_ON_TELEGRAM_CARD,
                    at=at,
                    speaker=tapper.sender.speaker,
                    sureness=tapper.sureness,
                ),
            )
        except PlanningError:
            _log.warning("approval_tap_unrecorded", stage="reader", reason="store_failed")
            return _TAP_UNRECORDED, request
        _log.info("approval_tap", stage="reader", step=step.answer.value)
        if step.answer is ApprovalStepAnswer.CHANGED:
            self._woken()
            return (_TAP_APPROVED if state is ApprovalRequestState.APPROVED else _TAP_DENIED), (
                step.request
            )
        if step.answer is ApprovalStepAnswer.PAST_EXPIRY:
            self._woken()  # the sensor ends it expired at its next look (§3:5)
            return _TAP_EXPIRED, step.request
        return _TAP_ALREADY.get(step.request.state, _TAP_EXPIRED), step.request

    def _woken(self) -> None:
        """Wake the Approvals sensor: a tap's store step landed (§3:4)."""
        if self._wake is not None:
            self._wake()

    async def _answered(
        self,
        callback: TelegramCallback,
        words: str,
        first: str,
        claim: Callable[[], Awaitable[str | None]],
    ) -> None:
        """Answer the callback, each try claimed through ``claim`` (§4:9, ADR-0323 §13:2).

        A try that came back with a failure §6:3 lets the line retry is claimed again,
        which is the retry, as a fixed reply's is.
        """
        attempt: str | None = first
        for tried in range(1, SEND_ATTEMPTS + 1):
            if attempt is None:
                return
            outcome = await _finished(
                self._intake,
                attempt,
                partial(
                    self._client.answer_callback,
                    attempt=attempt,
                    chat_id=self._client.chat_id,
                    callback_id=callback.callback_id,
                    text=words,
                    timeout=self._send_bound,
                ),
            )
            wait = _wait_before_retry(outcome)
            if wait is None or tried == SEND_ATTEMPTS:
                if not outcome.done:
                    _log.info("approval_tap_unanswered", stage="reader", reason=_failure(outcome))
                return
            await self._sleep(wait)
            attempt = await claim()


def _settled_state(request: ApprovalRequest) -> bool:
    """Whether a request can change no more: denied, expired, or its ticket spent or void."""
    if request.state is ApprovalRequestState.APPROVED:
        return request.ticket is not None and request.ticket is not TicketState.HELD
    return request.state is not ApprovalRequestState.PENDING


def _delivery(
    text: str, channel: ChannelIdentity, failure: TelegramFailure | None
) -> RecordedDelivery:
    """What a card sent, where and how, as its call's entry holds it (ADR-0356 §8:4)."""
    if failure is None:
        return RecordedDelivery(words=text, went=channel, status=DeliveryStatus.SENT)
    if failure is TelegramFailure.UNKNOWN:
        return RecordedDelivery(
            words=text, went=channel, status=DeliveryStatus.UNKNOWN, reason=f"{_NOT_SENT}:unknown"
        )
    return RecordedDelivery(
        words=text,
        went=channel,
        status=DeliveryStatus.FAILED,
        reason=f"{_NOT_SENT}:{failure.value}",
    )


@dataclass(frozen=True, slots=True)
class _PlaceWriter:
    """The writer of one place's activation messages, as the phases are handed it."""

    writer: TelegramWriter
    channel: ChannelIdentity

    def fitted(self, text: str) -> Fitted:
        """The text, whole: a longer one is split into parts, never cut (§6:6)."""
        return Fitted(text=text)

    async def deliver(self, fitted: Fitted, *, effect_id: str) -> Delivery:
        """:meth:`TelegramWriter.deliver`, into this place."""
        return await self.writer.deliver(self.channel, fitted.text, effect_id=effect_id)


@dataclass(slots=True)
class _Batch:
    """What one poll handed back, as the reader deals with it (§5:6)."""

    ids: list[int]
    dealt: set[int] = field(default_factory=set)
    inputs: list[TelegramUpdate] = field(default_factory=list)

    @property
    def through(self) -> int | None:
        """The highest id every update up to which is dealt with, or ``None``."""
        through: int | None = None
        for one in self.ids:
            if one not in self.dealt:
                break
            through = one
        return through


@dataclass(frozen=True, slots=True)
class _Turn:
    """One activation the reader runs beside its loop, while it runs (ADR-0332 §8:7).

    Attributes:
        activation_id: The activation.
        task: What runs it: the activation, then the reader's account of what it marked.
        handed: The updates handed to it, which no later poll hands anything again
            while it runs.
    """

    activation_id: str
    task: asyncio.Future[None]
    handed: frozenset[int]


class TelegramReader:
    """The line's reader, its sensor: one loop that polls, deals and polls again (§5).

    :meth:`run` is the line's long-running task, which the engine starts with the hub
    and stops with it: :meth:`close` ends a poll or a rest at once, and each activation
    running then is drained as any other, the loop ending once they have.
    """

    def __init__(  # noqa: PLR0913 — the bot and its records, the episodes, how an activation runs and stops, the engine's two seams, the holder and the writers' links, the hold, the links, and two bounds
        self,
        *,
        seams: TelegramLineSeams,
        writer: TelegramWriter,
        memory: MemoryStore,
        activate: Callable[[TelegramInput], Awaitable[bool]],
        stop: Callable[[str], Awaitable[bool]],
        closing: Callable[[], bool],
        mint: Callable[[], str],
        identities: IdentityStore | None = None,
        stores: BoundStores | None = None,
        written: Callable[
            [str, Sequence[str], Sequence[int], Bound[PlanStore]],
            Awaitable[Mapping[int, WrittenBy]],
        ]
        | None = None,
        elsewhere: Callable[[Bound[MemoryStore]], Awaitable[Sequence[EpisodicMemory]]]
        | None = None,
        hold: Callable[[ChannelIdentity], HeldInput] | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        """Wire the reader.

        Args:
            seams: The bot, the line's records, its channel and its bounds.
            writer: The line's writer, which answers by rule and shows typing.
            memory: The memory store, unbound, which the chat's last activation is read
                from before the first poll, the engine's start's read (ADR-0383 §7:8).
                No window is read through it.
            activate: Admits one activation for an input, which marks its updates taken
                in (:meth:`take_in`), has its window read (:meth:`windowed`) and writes
                its reply. It returns whether anything was marked, once the activation
                has ended, or raises ``CancelledError`` where a shutdown cancelled it.
            stop: Stops one running activation as ``stop_activation`` does (ADR-0332
                §8:4), and answers whether it stopped it.
            closing: Whether the engine has begun shutting down, after which nothing
                new is taken in.
            mint: The activation id the next input is admitted with.
            identities: The identity store a stop command's sender is read from
                (ADR-0377 §5:1), or ``None`` where none is wired, which reads as links
                that cannot be read (ADR-0374 §2:1): no stop command is then carried out.
            stores: The holder every read made for a work's window goes through, each
                store bound to the work's sight (ADR-0383 §7:7, §7:9, §9:1): the line's
                episodes, the hub's own lines in it (ADR-0420 §6:12), the effect records
                and the cards' requests and episodes. ``None`` reads no window:
                :meth:`windowed` refuses.
            written: Reads which activation wrote each message at named positions in a
                place, by its effect record (ADR-0303 §7:1), through the plan store it is
                handed bound to the work's sight: the phases' ``written_in``. It links a
                message the bot wrote that the input quotes from outside the window
                (§4:13); ``None`` links none such. The window's own lines are read from
                their records whatever it is (ADR-0420 §6:12).
            elsewhere: The recent episodes of activations started from another place that
                may have written into the line's chat, the Task Scheduler's (ADR-0350
                §9:1), read through the memory store it is handed bound to the work's
                sight: the window shows each message one of them wrote here, linked to
                it, and nothing of its input. ``None`` reads none.
            hold: Tells the engine of an input the reader holds in its start wait,
                given the line's place (ADR-0349 §7:12): the reader says which
                activation it admitted it as, and lets it go once that activation has
                ended or nothing was taken in. ``None`` tells nothing.
            sleep: How the reader rests between polls.
        """
        self._client = seams.client
        self._cards = seams.cards
        self._elsewhere = elsewhere
        self._intake = seams.intake
        self._channel = seams.channel
        self._place = place_of(seams.channel)
        self._poll_wait = seams.poll_wait
        self._poll_bound = seams.poll_bound
        self._writer = writer
        self._memory = memory
        self._stores = stores
        self._activate = activate
        self._closing = closing
        self._mint = mint
        self._written = written
        self._sleep = sleep
        self._stop = stop
        self._identities = identities
        self._start_wait = seams.start_wait
        self._task: asyncio.Task[object] | None = None
        # Whether the loop is polling or resting, which a close ends at once; an
        # activation it runs is the drain's.
        self._idle = False
        self._stopped = False
        # What each running activation marked taken in, by its id, until it ends.
        self._marked: dict[str, list[int]] = {}
        # ADR-0332 §8:7, ADR-0349 §8:1: each activation running beside the loop, in the
        # order it was admitted, until it ends.
        self._turns: dict[str, _Turn] = {}
        # ADR-0332 §5:3, ADR-0349 §8:2: the start wait has passed for the input waiting,
        # so the next poll that returns it takes it in, whatever runs.
        self._started = False
        # ADR-0349 §7:12: what the engine is told the start wait holds, until the input
        # is admitted; then its activation's, until that ends.
        self._hold = hold
        self._held: HeldInput | None = None
        # Whether the rest before the next poll is the pace (ADR-0332 §8:8), which an
        # activation's end cuts short; set by the poll that chose it.
        self._pacing = False

    @property
    def channel(self) -> ChannelIdentity:
        """The line's channel (§2:3)."""
        return self._channel

    @property
    def working(self) -> tuple[str, ...]:
        """The activations the reader has an input in for, oldest first, each until it ends."""
        return tuple(self._turns)

    def close(self) -> None:
        """Stop the loop: a poll or a rest in progress ends at once (§11:11).

        A poll cut off so is finished *unknown* and takes nothing in; each activation
        running beside the loop is left to finish or be cancelled by the engine's drain,
        and the loop ends once they have, without polling again.
        """
        self._stopped = True
        if self._idle and self._task is not None:
            self._task.cancel()

    async def run(self) -> None:
        """The line's long-running task: restart's message, then poll until closed.

        Raises:
            CancelledError: Where :meth:`close` or a shutdown cancelled it.
        """
        self._task = asyncio.current_task()
        try:
            await self._after_restart()
            while not self._done():
                await self._once()
        finally:
            # An input still in its start wait is taken in by no one now.
            self._unhold()
            # Each activation running beside the loop is the drain's: the loop ends once
            # they have, and a further cancellation reaches them.
            running = [one.task for one in self._turns.values()]
            if running:
                await asyncio.gather(*running, return_exceptions=True)

    async def _once(self) -> None:
        """One poll, what it returned dealt with, and the rest before the next."""
        self._pacing = False
        try:
            outcome = await self._poll()
            if outcome.done:
                wait = await self._deal_with(outcome.updates)
            else:
                wait = _poll_backoff(outcome)
            if self._cards is not None and not self._done():
                # ADR-0361 §4:5: each card shows its request's state, after every poll.
                await self._cards.refresh()
        except asyncio.CancelledError:
            raise
        except TelegramIntakeRecordError, MemoryStoreError:
            _log.warning("telegram_read_failed", stage="reader", reason="store_failed")
            wait = POLL_BACKOFF
        except Exception as exc:  # the line runs as long as the hub: a defect is logged
            if is_defect(exc):
                log_defect("telegram_read_failed", exc, stage="reader", activation_id=None)
            else:
                _log.warning("telegram_read_failed", stage="reader", reason="failed")
            wait = POLL_BACKOFF
        if wait is not None and not self._done():
            await self._idly(self._rest(wait))

    async def _rest(self, wait: timedelta) -> None:
        """Rest before the next poll; a pace while work runs ends with any of it (§8:8).

        Only a pace (:attr:`_pacing`): a start wait, or a backoff, of the same length
        runs to its end whatever ends meanwhile (ADR-0332 §5:3, ADR-0349 §8:2).
        """
        running = [one.task for one in self._turns.values()]
        resting = asyncio.ensure_future(self._sleep(wait.total_seconds()))
        try:
            if not running or not self._pacing:
                await resting
            else:
                await asyncio.wait((resting, *running), return_when=asyncio.FIRST_COMPLETED)
        finally:
            resting.cancel()
            await asyncio.gather(resting, return_exceptions=True)

    def _done(self) -> bool:
        return self._stopped or self._closing()

    async def _idly[T](self, work: Awaitable[T]) -> T:
        """Await ``work`` as a wait :meth:`close` cuts short by cancelling the loop."""
        self._idle = True
        try:
            return await work
        finally:
            self._idle = False

    async def _poll(self) -> TelegramPollOutcome:
        """One claimed poll, sending the offset the intake record owes (§5:6, §11:10).

        Only the call itself is a wait :meth:`close` cuts short: the claim and the
        finish are the record's, and a poll cut off is finished *unknown* (§11:11). A
        close that came while the poll was being claimed sends nothing, and the claim
        is finished as a request never written.
        """
        claim = await self._intake.claim_poll()

        async def call() -> TelegramPollOutcome:
            if self._done():
                return TelegramPollOutcome(failure=TelegramFailure.NOT_WRITTEN)
            return await self._idly(
                self._client.poll(
                    attempt=claim.attempt,
                    offset=claim.offset,
                    wait=self._poll_wait,
                    timeout=self._poll_bound,
                )
            )

        outcome = await _finished(self._intake, claim.attempt, call)
        if not outcome.done:
            _log.info("telegram_poll_not_done", stage="reader", reason=_failure(outcome))
        return outcome

    async def _deal_with(self, updates: Sequence[TelegramUpdate]) -> timedelta | None:
        """Deal with what one poll handed back, then say what is dealt with (§5:6).

        In the order Telegram gave them (:meth:`_scan`), and then the input left, which
        is taken in once the start wait has passed (:meth:`_begin`), whatever runs
        (ADR-0349 §8:1). An update handed to a running activation and not yet marked is
        neither dealt with nor input, and is dealt with once a later poll finds it taken
        in.

        Returns:
            The rest before the next poll: none where every update was dealt with, or
            where an activation ended meanwhile; the start wait where it has just begun;
            the pace while an activation runs; and the backoff otherwise.

        Raises:
            TelegramIntakeRecordError: If the record cannot be read or written.
        """
        batch = _Batch(ids=[one.update_id for one in updates])
        if not batch.ids:
            return None
        ran = bool(self._turns)
        pending = await self._scan(updates, batch)
        begun: bool | None = None
        if pending and not self._closing():
            begun = await self._begin(pending)
        elif not pending:
            # Nothing is left for a start wait begun earlier to take in.
            self._started = False
            self._unhold()
        through = batch.through
        if through is not None:
            await self._intake.confirm_through(through)
        if through == batch.ids[-1] or begun is False:
            # All dealt with; or just taken in, its updates dealt with once a poll
            # finds them marked, so the next poll is at once.
            return None
        if begun:
            return self._start_wait
        if self._turns:
            self._pacing = True
            return RUNNING_POLL_PACE
        return None if ran else POLL_BACKOFF

    async def _scan(self, updates: Sequence[TelegramUpdate], batch: _Batch) -> list[TelegramUpdate]:
        """Deal with each update in order, but the input; answer the input left after.

        An update held already, or not input, is dealt with; a stop command is acted on
        at once (:meth:`_stopping`), stopping what runs and leaving the input around it
        to start (ADR-0349 §4:3, §8:1); and a non-text message is answered by rule
        (§5:3).

        Returns:
            The input, in order.
        """
        recorded = await self._intake.recorded(batch.ids)
        handed = frozenset().union(*(one.handed for one in self._turns.values()))
        pending: list[TelegramUpdate] = []
        for update in updates:
            if update.update_id in recorded:
                batch.dealt.add(update.update_id)  # §5:9: taken in or answered once
                continue
            if update.update_id in handed:
                continue  # a running activation's, its marking not yet landed
            if update.callback is not None:
                # ADR-0361 §4:7: a tap is a command, never input, whoever sent it.
                await self._tapped(update.update_id, update.callback)
                batch.dealt.add(update.update_id)
                continue
            message = self._own(update)
            if message is None:
                batch.dealt.add(update.update_id)  # §5:2: not input, recorded nowhere
            elif is_stop_command(message):
                if await self._stopping(update.update_id, message.sender_id):
                    batch.dealt.add(update.update_id)
            elif message.text is None or not message.text.strip():
                # §5:3: answered by rule. Whether this claimed the reply or the record
                # already held it answered or taken in, the record now holds it.
                await self._writer.fixed(
                    partial(self._intake.claim_reply, update.update_id), NON_TEXT_LINE
                )
                batch.dealt.add(update.update_id)
            else:
                pending.append(update)
        return pending

    async def _tapped(self, update_id: int, callback: TelegramCallback) -> None:
        """Hand a tap to the cards where it passes the line's gate (ADR-0377 §2:3).

        The line's gate stays in front of the link: the tapper is the configured account,
        no bot, in its private chat with the bot. A tap from anyone else, or anywhere else,
        changes nothing, its link is not read, and it is dealt with as §5:2 deals with
        another account's update: not input, recorded nowhere and not answered. Whether
        one that passes answers anything is the cards' to read through its link
        (:meth:`TelegramCards.tap`).

        Raises:
            TelegramIntakeRecordError: If the record cannot be written for the claim; the
                tap is then not dealt with, and nothing is changed.
        """
        if (
            self._cards is None
            or callback.sender_is_bot
            or callback.sender_id != self._client.chat_id
            or callback.chat_id != self._client.chat_id
            or not callback.private_chat
        ):
            return
        await self._cards.tap(callback, partial(self._intake.claim_reply, update_id))

    def _own(self, update: TelegramUpdate) -> TelegramMessage | None:
        """The update's message, where it is the configured account's in its chat (§5:1)."""
        message = update.message
        if (
            message is None
            or not message.private_chat
            or message.chat_id != self._client.chat_id
            or message.sender_id != self._client.chat_id
            or message.sender_is_bot
            or message.message_id < 1
        ):
            return None
        return message

    async def _begin(self, updates: Sequence[TelegramUpdate]) -> bool:
        """Start the start wait, or once it has passed take ``updates`` in (ADR-0332 §5:3).

        Whatever runs (ADR-0349 §8:2). The engine is told the wait holds an input from
        the moment it begins (§7:12).

        Returns:
            Whether this began the start wait: nothing is taken in yet, and the next poll
            after it takes in what has arrived.
        """
        if not self._started:
            self._started = True
            if self._hold is not None and self._held is None:
                self._held = self._hold(self._channel)
            return True
        await self._admit(updates)
        self._started = False
        return False

    def _unhold(self) -> None:
        """Let go of what the start wait held: nothing it holds will be taken in now."""
        held, self._held = self._held, None
        if held is not None:
            held.release()

    async def _admit(self, updates: Sequence[TelegramUpdate]) -> None:
        """Bring the updates in as one activation's input (§5:5).

        The activation runs beside the loop (ADR-0332 §8:7), beside any other running
        from the chat (ADR-0349 §8:1): the loop goes on polling while it runs, and its
        updates are dealt with once a later poll finds them taken in. Its window is not
        read here: the work's sight is made only as the activation is admitted, and the
        window is read through it (:meth:`windowed`, ADR-0383 §7:9).
        """
        taken = TelegramInput(
            channel=self._channel,
            activation_id=self._mint(),
            updates=tuple(updates),
        )
        held, self._held = self._held, None
        if held is not None:
            held.admitted(taken.activation_id)
        self._marked[taken.activation_id] = []
        task = asyncio.ensure_future(self._running(taken, held))
        self._turns[taken.activation_id] = _Turn(
            activation_id=taken.activation_id, task=task, handed=frozenset(taken.update_ids)
        )
        task.add_done_callback(partial(self._ended, taken.activation_id))

    async def _running(self, taken: TelegramInput, held: HeldInput | None) -> None:
        """Run the input's activation, showing typing while it runs (§6:7)."""
        typing = asyncio.ensure_future(self._writer.typing(taken.activation_id))
        try:
            await self._activate(taken)
        except asyncio.CancelledError:
            raise
        except TelegramIntakeRecordError, MemoryStoreError:
            _log.warning("telegram_read_failed", stage="reader", reason="store_failed")
        except Exception as exc:  # the line runs as long as the hub: a defect is logged
            if is_defect(exc):
                log_defect(
                    "telegram_read_failed", exc, stage="reader", activation_id=taken.activation_id
                )
            else:
                _log.warning("telegram_read_failed", stage="reader", reason="failed")
        finally:
            self._marked.pop(taken.activation_id, None)
            if held is not None:
                held.release()
            typing.cancel()
            await asyncio.gather(typing, return_exceptions=True)

    def _ended(self, activation_id: str, task: asyncio.Future[None]) -> None:
        """The activation has ended: it is no longer running from the chat."""
        turn = self._turns.get(activation_id)
        if turn is not None and turn.task is task:
            del self._turns[activation_id]
        if not task.cancelled():
            task.exception()  # retrieved, so a failure is never reported unretrieved

    async def _stopping(self, update_id: int, sender_id: int | None) -> bool:
        """Act on a stop command: record it answered, stop what runs, answer (§8:4-§8:6).

        Its sender, and the level, are read first, through the link of the Telegram
        account that sent it, as a message from it is read now (ADR-0377 §5:1). Where
        the sender is not identified, at weak or above (§5:2), it stops nothing, is
        claimed and answered nowhere, and is dealt with as another account's update
        (§5:4); the log line that says so names no account and no person, and no record
        gains who sent it (§5:5).

        Otherwise the record holds it answered before anything is stopped, so a poll that
        returns it again stops nothing and answers nothing (§8:6). Then each activation
        running from the line's chat is stopped, each by the one stop (ADR-0349 §4:3),
        and the line answers by rule from the writer, never from an activation (§8:5).

        Returns:
            Whether it is dealt with: the record holds it answered, or it was not
            carried out.

        Raises:
            TelegramIntakeRecordError: If the record cannot be written for the claim; it
                is then not dealt with, and nothing is stopped.
        """
        sender = await sender_of(self._identities, line_account(sender_id), stage="telegram_reader")
        if not sender.identified:
            _log.info("telegram_stop_not_carried_out", stage="reader", reason="not_identified")
            return True
        first = await self._intake.claim_reply(update_id)
        if first is None:
            return True  # held already: a repeat stops nothing (§5:9)
        running = [one.activation_id for one in self._turns.values() if not one.task.done()]
        stopped = False
        failed: Exception | None = None
        for activation_id in running:
            try:
                stopped = await self._stop(activation_id) or stopped
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # one stop that fails leaves the others to be made
                failed = failed or exc
                if is_defect(exc):
                    log_defect("telegram_stop_failed", exc, stage="reader", activation_id=None)
                else:
                    _log.warning("telegram_stop_failed", stage="reader", reason="failed")
        if failed is not None and not stopped:
            # Something ran and nothing was stopped: neither fixed line is true, so it
            # fails as a stop that cannot be made always did.
            raise failed
        _log.info("telegram_stop_command", stage="reader", stopped=stopped, running=len(running))
        claims: list[str] = [first]

        async def claim() -> str | None:
            if claims:
                return claims.pop()
            return await self._intake.claim_reply(update_id)

        await self._writer.fixed(claim, STOPPED_LINE if stopped else NOTHING_RUNNING_LINE)
        return True

    async def take_in(self, taken: TelegramInput, *, into: list[int]) -> None:
        """Mark the input's updates taken in by its activation (§5:8, ADR-0293 §6:8).

        Called by the activation once it is admitted, so the marking and the episode
        that records the activation stand or fall together. The ids it marked are
        added to ``into``, and kept for the reader, which confirms them once the
        activation has ended (§5:6).

        Raises:
            TelegramIntakeRecordError: If the record cannot be written.
        """
        marked = await self._intake.take_in(taken.update_ids, activation_id=taken.activation_id)
        into.extend(marked)
        self._marked.setdefault(taken.activation_id, []).extend(marked)

    async def _after_restart(self) -> None:
        """Send the restart's one fixed message, where it cut the chat's last activation off.

        The chat's last activation is the one its newest episode records (ADR-0283 §3:1):
        the engine closes a dead process's open episodes before the reader starts, so
        the activation a restart cut off is among them. It is read from the episodes and
        not from the intake record, since the reader confirms an activation's updates
        while it runs (ADR-0332 §8:7), and a confirmed update leaves the record. Where
        that episode closed *interrupted*, and not by the user's stop, which writes
        nothing (ADR-0295 §3:3), the writer sends :data:`INTERRUPTED_LINE`, claimed once
        per activation (§6:10). Anything that cannot be read sends nothing.

        Read unbound: it is the engine's start's read, for no work (ADR-0383 §7:8).
        """
        try:
            page = await self._memory.channel_episodes(self._channel, limit=1)
            newest = page.entries[-1].record if page.entries else None
            if not isinstance(newest, EpisodicMemory) or not _cut_off(newest):
                return
            assert newest.processing_record is not None  # noqa: S101 — read by _cut_off
            last = newest.processing_record.activation_id
            await self._writer.fixed(lambda: self._intake.claim_interrupted(last), INTERRUPTED_LINE)
        except TelegramIntakeRecordError, MemoryStoreError:
            _log.warning("telegram_restart_unread", stage="reader", reason="store_failed")
        except Exception as exc:  # the line still starts: a defect is logged, never raised
            if is_defect(exc):
                log_defect("telegram_restart_unread", exc, stage="reader", activation_id=None)
            else:
                _log.warning("telegram_restart_unread", stage="reader", reason="failed")

    # --- the window (§10) ---

    async def windowed(
        self, taken: TelegramInput, *, sight: Sight, read_at: datetime | None = None
    ) -> TelegramInput:
        """``taken`` with its window, read for its activation by the work's sight (§10).

        With ``read_at``, the first read's moment, it is the second read ADR-0455 §5:2
        makes at a re-run's start once understanding's ask has answered, through the
        re-run's sight, bounded to what the first read could have held: no episode whose
        processing ended after that moment (``EpisodeProcessingRecord.ended_at``), no card
        whose request was written after it (``ApprovalRequest.written_at``), and no hub's
        line claimed after it (ADR-0455 §5's note); nor any card or hub's line at a position
        past the input's last, the hub chat's own bound, which only narrows.

        Called by the activation once it is admitted, its sight made, and its updates
        marked taken in (ADR-0383 §7:9, §5:8): every read the window needs is of a store
        the holder binds to ``sight`` (§7:7), so an episode, a card, a link or a writer
        the sight does not see is absent from it (§8:3). The line's episodes are its
        frozen ones (ADR-0286 §6:1), so the activation's own open episode is no part of
        it. The window is read for every message the reader handed the activation, as
        before its marking, and the caller narrows it to what it marked
        (:meth:`TelegramInput.narrowed`).

        Raises:
            ConfigurationError: If the reader was built without the holder.
            MemoryStoreError: If the line's episodes cannot be read.
        """
        if self._stores is None:
            msg = "a channel's reader reads a work's window through the holder (ADR-0383 §9:1)"
            raise ConfigurationError(msg)
        memory = self._stores.memory(sight)
        page = await memory.channel_episodes(self._channel, limit=_WINDOW_EPISODES)
        plans = self._stores.plans(sight)
        window = await self._window(
            taken.messages, page, memory=memory, plans=plans, read_at=read_at
        )
        return replace(taken, window=window)

    async def _window(
        self,
        messages: Sequence[TelegramMessage],
        page: ChannelEpisodePage,
        *,
        memory: Bound[MemoryStore],
        plans: Bound[PlanStore],
        read_at: datetime | None = None,
    ) -> TranscriptWindow:
        """The line's window, with what the input replies to (§10, §4:12).

        A person's messages are shown from the episodes the sight returns, as built; the
        hub's own lines from their records of what was sent, each read on its own score
        and in the words it holds, and linked to its activation only where the sight
        returns that activation's episode (ADR-0420 §6:12, ADR-0414 §10:15); and each
        card as its asking activation's message (ADR-0442 §12:1), shown and linked only
        where the sight returns that activation's episode (:meth:`TelegramCards.on_line`).

        Args:
            messages: The input's messages.
            page: The line's recent episodes, the newest :data:`_WINDOW_EPISODES`, read
                through ``memory``.
            memory: The memory store bound to the work's sight, the Task Scheduler's
                episodes and the cards' are read through.
            plans: The plan store bound to the work's sight, the hub's lines, the effect
                records and the cards' requests are read through.
            read_at: The first read's moment, for a second read (ADR-0455 §5:2): nothing
                ended, written or claimed after it is admitted, nor a card or a hub's line
                past the input's last position. ``None`` for the first.

        Raises:
            MemoryStoreError: If the episodes cannot be read.
        """
        episodes = [
            one.record
            for one in page.entries
            if isinstance(one.record, EpisodicMemory) and one.record.processing_record is not None
        ]
        if self._elsewhere is not None:
            # ADR-0350 §9:1: a scheduled task's activation's messages in the line's chat.
            # Its input was never the line's, so its episode shows only what it wrote.
            held = {one.id for one in episodes}
            episodes.extend(
                one
                for one in await self._elsewhere(memory)
                if one.id not in held
                and one.processing_record is not None
                and one.processing_record.trigger.channel != self._channel
            )
        returned = {
            one.processing_record.activation_id: one
            for one in episodes
            if one.processing_record is not None
        }
        # ADR-0361 §4:3: an approval request's card is its asking activation's message,
        # whatever place asked (§4:2), linked by the card's own record.
        carded = (
            {} if self._cards is None else await self._cards.on_line(plans=plans, memory=memory)
        )
        lines = await self._lines(plans)
        if read_at is not None:
            # ADR-0455 §5:2 and its note: what the first read could have held, and nothing
            # ended, written or claimed since; and, as the hub chat's second read is bound
            # (``ChatReader.windowed``), no card or hub's line past the input's last
            # position (pre-review B-M2, B-m2): a line claimed before the first read and
            # sent after it, or a card recorded after it, is at a later position, since a
            # chat's message ids only increase and the input came before the first read.
            last = max((one.message_id for one in messages), default=None)
            episodes = [one for one in episodes if _ended_by(one, read_at)]
            returned = {
                activation: one for activation, one in returned.items() if _ended_by(one, read_at)
            }
            carded = {
                position: one
                for position, one in carded.items()
                if one[0].written_at is not None
                and one[0].written_at <= read_at
                and (last is None or position <= last)
            }
            lines = tuple(
                one
                for one in lines
                if one.claimed_at <= read_at
                and (last is None or (one.position is not None and one.position <= last))
            )
        inputs = tuple(self._input_message(one) for one in messages)
        taken = {one.position for one in inputs}
        shown: dict[int, LineMessage] = {}
        links: dict[int, str] = {}
        forwarded: dict[int, ClaimedAuthor] = {}
        for episode in episodes:
            self._episode_items(episode, shown, links, forwarded)
        for line in lines:
            self._line_item(line, returned, shown, links)
        for position, (card, asked_by) in carded.items():
            shown[position] = card
            links[position] = asked_by
        recent = tuple(one for position, one in sorted(shown.items()) if position not in taken)[
            -CHAT_WINDOW_SIZE:
        ]
        replied, claimed = await self._replied(
            messages, inputs, recent, list(returned), plans=plans, links=links
        )
        for one in messages:
            if one.forward_origin is not None:
                forwarded[one.message_id] = ClaimedAuthor(
                    name=one.forward_origin.name, account_id=one.forward_origin.account_id
                )
        kept = {one.position for one in (*recent, *replied, *inputs)}
        return TranscriptWindow(
            conversation=self._channel,
            messages=recent,
            input_messages=inputs,
            replied_to=replied,
            links={position: one for position, one in links.items() if position in kept},
            forwarded={position: one for position, one in forwarded.items() if position in kept},
            claimed=frozenset(claimed),
        )

    def _episode_items(
        self,
        episode: EpisodicMemory,
        shown: dict[int, LineMessage],
        links: dict[int, str],
        forwarded: dict[int, ClaimedAuthor],
    ) -> None:
        """One episode's messages: the person's, from its input.

        Its input is its trigger's messages and each joined on the line's chat
        (ADR-0332 §3:16): a joined message is the activation's input as its trigger's
        are, so the window shows it, linked to that activation. One a takeover brought
        from another place is not the line's, and is not shown here. What the activation
        wrote into the line is shown from its own records (:meth:`_line_item`).
        """
        processing = episode.processing_record
        if processing is None:
            return
        activation_id = processing.activation_id
        score = episode.placement.reach
        # ADR-0394 §2:1: a user's message is the input it came in, whose label is recorded
        # on that input; the episode's score where the input recorded none.
        trigger_people = labels_floor(processing.trigger.labels) or score
        joined = (
            (one, labels_floor(each.labels) or score)
            for each in processing.joined
            if each.channel == self._channel and each.taken_over_from is None
            for one in each.messages
        )
        for one, people in (
            *((message, trigger_people) for message in processing.trigger.messages),
            *joined,
        ):
            if one.position is None or one.position < 1 or not one.text.strip():
                continue
            shown[one.position] = LineMessage(
                position=one.position,
                written_at=one.sent_at,
                author=MessageAuthor.USER,
                text=one.text,
                # ADR-0395 §4:2, §5:3: a message shown from the window is read as it was
                # said, by the say and level it records.
                people=Recorded(people=people, said=Said.of(one)),
            )
            links[one.position] = activation_id
            if one.forwarded_from is not None:
                forwarded[one.position] = one.forwarded_from

    async def _lines(self, plans: Bound[PlanStore]) -> tuple[ActivationEffect, ...]:
        """The hub's newest lines in the line's chat, from their records (ADR-0420 §6:12).

        As many as a window shows, read through the plan store bound to the work's sight,
        so a record the sight does not see is not among them (ADR-0383 §7:7, §8:2). A
        store that cannot be read shows none, the conservative direction, and the window
        is still brought in.
        """
        try:
            return await plans.place_messages(self._place, limit=CHAT_WINDOW_SIZE)
        except PlanningError:
            _log.warning("telegram_lines_unread", stage="reader", reason="store_failed")
            return ()

    @staticmethod
    def _line_item(
        line: ActivationEffect,
        returned: Mapping[str, EpisodicMemory],
        shown: dict[int, LineMessage],
        links: dict[int, str],
    ) -> None:
        """One of the hub's lines, shown from its record of what was sent (ADR-0420 §6:12).

        In the words its record holds, and read on its own score, not on its episode's:
        who may see it, and its say and level, are its record's. A record holding no words,
        one claimed before they were recorded, is not shown. It is linked to its activation,
        and dated by its activation's end as the window dated it from the episode, only
        where the sight returns that activation's episode (ADR-0414 §10:15); otherwise it is
        linked to nothing and dated by its claim.
        """
        position = line.position
        if position is None or position < 1 or line.text is None or not line.text.strip():
            return
        episode = returned.get(line.activation_id)
        processing = None if episode is None else episode.processing_record
        shown[position] = LineMessage(
            position=position,
            written_at=(
                line.claimed_at
                if episode is None or processing is None
                else processing.ended_at or episode.occurred_at
            ),
            author=MessageAuthor.ASSISTANT,
            text=line.text,
            # ADR-0394 §2:1, ADR-0395 §5:3: a stored record, by its own score, say and level.
            people=Recorded(
                people=line.placement.reach,
                said=Said(say=derived_say(line.score), level=derived_level(line.score)),
            ),
        )
        if episode is not None:
            links[position] = line.activation_id

    def _input_message(self, message: TelegramMessage) -> LineMessage:
        """One message of the input, at its Telegram id and time (§5:4)."""
        quoted = message.reply_to
        replies_to = (
            quoted.message_id
            if quoted is not None and 1 <= quoted.message_id < message.message_id
            else None
        )
        return LineMessage(
            position=message.message_id,
            written_at=message.sent_at,
            author=MessageAuthor.USER,
            text=message.text or "",
            replies_to=replies_to,
        )

    async def _replied(  # noqa: PLR0913 — the input, the window, its activations and the store they are read by
        self,
        messages: Sequence[TelegramMessage],
        inputs: Sequence[LineMessage],
        recent: Sequence[LineMessage],
        activations: Sequence[str],
        *,
        plans: Bound[PlanStore],
        links: dict[int, str],
    ) -> tuple[tuple[LineMessage, ...], set[int]]:
        """Each message the input replies to that the window does not show (§4:12-§4:13).

        Telegram sends the quoted message with the reply, so it is brought in as it
        came: the assistant's where the bot wrote it, and otherwise an author the line
        does not establish (§4:2). That one is claimed — it may be the user's own, or a
        forward Telegram quotes without its origin — so planning is never shown its
        raw text (ADR-0307 §9:2). Telegram gives no time with it, so it is dated by the
        reply that quotes it. One the bot wrote links to the activation that wrote it by
        that message's effect record, where the window's activations, those of the
        episodes the sight returns, include the writer (ADR-0414 §10:15).

        Returns:
            The messages, ascending, and the positions of those whose author is claimed.
        """
        shown = {one.position for one in (*recent, *inputs)}
        replied: dict[int, LineMessage] = {}
        claimed: set[int] = set()
        for one in messages:
            quoted = one.reply_to
            if (
                quoted is None
                or quoted.message_id in shown
                or quoted.message_id in replied
                or not 1 <= quoted.message_id < one.message_id
                or quoted.text is None
                or not quoted.text.strip()
            ):
                continue
            bot = quoted.sender_is_bot
            replied[quoted.message_id] = LineMessage(
                position=quoted.message_id,
                written_at=one.sent_at,
                author=MessageAuthor.ASSISTANT if bot else MessageAuthor.USER,
                text=quoted.text,
            )
            if not bot:
                claimed.add(quoted.message_id)
        bots = [one.position for one in replied.values() if one.author is MessageAuthor.ASSISTANT]
        writes: Mapping[int, WrittenBy] = (
            {}
            if self._written is None or not activations or not bots
            else await self._written(self._place, activations, bots, plans)
        )
        for position, writer in writes.items():
            if position in replied:
                links[position] = writer.activation_id
        return tuple(one for _, one in sorted(replied.items())), claimed


def _cut_off(record: EpisodicMemory) -> bool:
    """Whether a restart cut the episode's activation off: closed *interrupted*, not stopped."""
    processing = record.processing_record
    return (
        processing is not None
        and processing.status is ProcessingStatus.INTERRUPTED
        and processing.reason is not ProcessingReason.STOPPED
    )


def _failure(outcome: TelegramOutcome) -> str:
    """A failed call's class, as a log line names it."""
    return "done" if outcome.failure is None else outcome.failure.value


def _poll_backoff(outcome: TelegramOutcome) -> timedelta | None:
    """How long to rest after a poll that was not done, before polling again (§11:11).

    A poll at its bound, or one whose answer was lost, is polled again at once; one
    that was never written, or that Telegram refused, rests; a rate limit rests as long
    as Telegram asked; and a line that is unavailable rests longest, until the owner's
    act changes the answer (§3:7).
    """
    failure = outcome.failure
    if failure is None or failure is TelegramFailure.UNKNOWN:
        return None
    if failure is TelegramFailure.UNAVAILABLE:
        return UNAVAILABLE_BACKOFF
    if failure is TelegramFailure.RATE_LIMITED and outcome.retry_after_seconds is not None:
        return timedelta(seconds=outcome.retry_after_seconds)
    return POLL_BACKOFF
