"""``request_approval``'s runner: the Approvals channel's actuator (ADR-0361 §2, §3:3).

**The write** (§2:6-§2:9, §3:3). A ``request_approval`` call authorizing allowed reaches
acting as a call whose runner claims its own effect record (ADR-0350 §3:3's shape): the
request and the call's effect record, naming the request, are written in one plan-store
step (``PlanStore.write_approval_request``), which decides the stop, §2:8's duplicate
check and the backstop. Code fills in everything the request records: the person, who is
the asking activation's; the asking activation and its round; the call, as authorizing
ruled it, with the values the hub filled in and the binding computed for it, which
:class:`ApprovalAsker` carries by the decision that allowed the call (§2:3); ``why``;
when it was written; and its expiry, the composition root's 24 hours on (§3:5).

**What comes back** (§2:7-§2:8). Done once the request is written: it holds up no round
and waits for no answer, and its result says that the request waits on the person, that
the hub page's panel shows it, and how its card went on the line. The card is posted
through the seam (:class:`CardPoster`), which the line fills (ADR-0361 §9:3), handed what
the request does not record and the card shows (:class:`CardFacts`): where the asking work
came from, and whether it had read outside content (§2:11). Where no poster is wired, the
result says the card was not posted, which leaves the request on the panel alone. A
request duplicating a pending one writes nothing and comes back saying it is already
waiting, and since when.

**What the card shows** (§2:11) is :func:`card_text`'s, the one renderer for every
surface: the line's card and the hub page's panel show a request the same way. **The
card is the asking activation's message** (§4:3): what the poster sent, where and how, is
kept by the call's decision until the phases record the call's entry
(:meth:`ApprovalCalls.card_delivery`, ADR-0356 §8:4).

**Who asks** (:class:`ApprovalAsker`, :func:`asking`). The phases open it around acting,
as they open the Task Scheduler's spawner (ADR-0350 §3:4), so the runner reads who calls
from the activation, never from what the call carries.

**It logs stage and code-owned reason only** (ADR-0275 §8).
"""

from __future__ import annotations

import contextlib
import contextvars
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Protocol
from uuid import uuid4

import structlog
from pydantic import ValidationError

from ai_assistant.core.channel_validation import origin_kind
from ai_assistant.core.errors import PlanningError
from ai_assistant.core.types import (
    WORDED_CAPABILITIES,
    ActivationEffectClaim,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalWriteAnswer,
    ChannelIdentity,
    RecordedDelivery,
    RecordHome,
    TicketState,
    ToolOutcome,
    ToolResult,
)
from ai_assistant.orchestration.acting import Unwritten
from ai_assistant.orchestration.activation_state import active_state, work_sight, writing_sight
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL_CAPABILITY, WHY_ARGUMENT
from ai_assistant.orchestration.person_calls import NotDone, recorded_wording
from ai_assistant.orchestration.planning import exact_line
from ai_assistant.orchestration.renames import carried

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping
    from datetime import datetime, timedelta

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.protocols import PlanStore
    from ai_assistant.core.types import (
        ActivationEffect,
        RequestedCall,
        ToolCall,
    )
    from ai_assistant.orchestration.acting import ClaimingAnswer, OwnRecordsAnswer
    from ai_assistant.orchestration.activation_state import ActivationState, WriteScore
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores

__all__ = [
    "OUTSIDE_LINE",
    "ApprovalAsker",
    "ApprovalCalls",
    "ApprovalsSeams",
    "CardFacts",
    "CardOutcome",
    "CardPosted",
    "CardPoster",
    "asking",
    "card_state",
    "card_text",
    "current_asker",
]

_log = structlog.get_logger(__name__)

_ASKER: contextvars.ContextVar[ApprovalAsker | None] = contextvars.ContextVar(
    "approval_asker", default=None
)

#: Why a call reaches the runner with no asker open: acting ran it outside the phases.
_NOT_OFFERED: Final = "request_approval runs only in an activation that is a person's"
#: Why a call reaches the runner with no ruled call held for its decision.
_UNRULED: Final = "the call to approve was not ruled on, so no request was written"
#: Why a request could not be built: its ``why`` is past its bound, or its call does not fit.
_MALFORMED: Final = "the request is malformed: why is too long, or the call does not fit"
#: ADR-0338 §8:6, ADR-0361 §2:11: a pin's or an unpin's card shows its memory's wording as
#: the asking round read it, so one whose memory that read did not return current, or found
#: resting on outside content (ADR-0307 §9:2), is not asked about.
_UNWORDED: Final = (
    "the memory is not current, or rests on outside content, so the card could not show "
    "its wording; nothing was asked"
)
#: Why a request could not be written: the hub's records could not be written.
_STORE_FAULT: Final = "the request could not be written: the hub's records failed"


@dataclass(frozen=True, slots=True)
class ApprovalAsker:
    """What the phases know of the activation calling ``request_approval`` (§2:5-§2:6).

    Attributes:
        person: The person the activation is for: only a person's work asks (§2:5).
        activation_id: The asking activation.
        round_id: The round whose calls acting runs.
        requested: The call each ``request_approval`` call of the round asks about, by
            the id of the decision that allowed it, as authorizing ruled it (§2:3).
        addressees: Whom each request is raised to, by the id of the decision that
            allowed its ``request_approval`` call: the addressees ADR-0418 §6:8 found for
            the call it asks about, as authorizing ruled it (ADR-0441 §3:4, §7:1).
        read_outside: Whether the activation had read outside content when authorizing
            ruled the round (ADR-0306 §4:5), which the card says (ADR-0361 §2:11).
        off_the_line: The ``request_approval`` calls whose card the check of a send holds
            off the line, by the id of the decision that allowed each (ADR-0396 §5:3):
            each request is written and waits on the panel alone (§2:7).
    """

    person: str
    activation_id: str
    round_id: str
    requested: Mapping[str, RequestedCall] = field(default_factory=dict)
    addressees: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    read_outside: bool = False
    off_the_line: frozenset[str] = frozenset()


@contextlib.contextmanager
def asking(asker: ApprovalAsker | None) -> Iterator[None]:
    """Open ``asker`` as the activation calling ``request_approval``, around acting."""
    token = _ASKER.set(asker)
    try:
        yield
    finally:
        _ASKER.reset(token)


def current_asker() -> ApprovalAsker | None:
    """The activation calling ``request_approval``, where the phases opened one."""
    return _ASKER.get()


class CardOutcome(StrEnum):
    """How a request's card went on the line (ADR-0361 §2:7, ADR-0323 §6:2-§6:5)."""

    SENT = "sent"
    NOT_DONE = "not_done"
    UNKNOWN = "unknown"
    NOT_POSTED = "not_posted"
    """No card was posted: the line is not connected, or no poster is wired (AP3)."""


@dataclass(frozen=True, slots=True)
class CardFacts:
    """What a card shows that its request does not record (ADR-0361 §2:11).

    Attributes:
        origin: Where the asking work came from: its input's channel and place, or
            ``None`` where that is not recorded.
        read_outside: Whether the asking work had read outside content when it asked
            (ADR-0306 §4:5).
    """

    origin: ChannelIdentity | None
    read_outside: bool


@dataclass(frozen=True, slots=True)
class CardPosted:
    """How a request's card went, and what it sent (ADR-0361 §2:7, §4:3).

    Attributes:
        outcome: How it went.
        delivered: What it sent, where and how, as the call's entry holds it (ADR-0356
            §8:4); ``None`` where nothing was sent or tried, as a card not posted.
    """

    outcome: CardOutcome
    delivered: RecordedDelivery | None = None


class CardPoster(Protocol):
    """Posts a request's card on the line, in the same call (ADR-0361 §4:2-§4:4).

    Orchestration-local, filled by the line (§9:3,
    :class:`~ai_assistant.orchestration.telegram.TelegramCards`): its writer posts the
    card into the line's chat as the assistant's own message, records it with its token,
    and says how it went. Where none is wired, every card is *not posted*.
    """

    async def post(
        self, request: ApprovalRequest, facts: CardFacts, *, plans: Bound[PlanStore]
    ) -> CardPosted:
        """Post ``request``'s card, showing ``facts`` beside it, and say how it went.

        The card is recorded on its request through ``plans``, the plan store bound to the
        sight of the work that asked, never its writing sight: the request is that work's
        own, which that store holds (ADR-0383 §7:4, §7:5; ADR-0457 §5:1).
        """
        ...


@dataclass(frozen=True, slots=True)
class ApprovalsSeams:
    """What the composition root hands the engine for the Approvals channel (ADR-0361 §3).

    Attributes:
        expiry: How long a request waits on its person before it ends expired: the
            composition root's constant, 24 hours (§3:5), never a setting.
        recheck: The sensor's recheck interval (§3:4, ADR-0350 §12:5).
        cards: The line's card poster (AP3), or ``None``, and then no card is posted.
    """

    expiry: timedelta
    recheck: timedelta
    cards: CardPoster | None = None


#: What the result says of the card, by how it went (§2:7).
#: ADR-0364 §10:1: how a request's card went, one of three; the two panel-only ones, a
#: card that failed and no line, differ for the hub and not for planning.
_CARD_WORDS: Final = {
    CardOutcome.SENT: "sent",
    CardOutcome.NOT_DONE: "not sent, so only the approvals panel shows it",
    CardOutcome.UNKNOWN: "unknown",
    CardOutcome.NOT_POSTED: "not sent, so only the approvals panel shows it",
}


class ApprovalCalls:
    """Acting's runner for ``request_approval`` (ADR-0361 §2:6-§2:9, §3:3).

    Structurally acting's ``OwnRecordsCalls`` and its ``ClaimingOwnRecordsCalls``: the
    call runs directly against the plan store, its request and its effect record written
    in one step, and is awaited to its end. The store is the one the holder binds to the
    sight of the work that asks (ADR-0383 §7:4, §7:5, §7:7), read as the call runs: a
    request is that work's own, whoever's sight it is.
    """

    def __init__(
        self,
        *,
        stores: BoundStores,
        expiry: timedelta,
        now: Clock,
        wake: Callable[[], None] | None = None,
        cards: CardPoster | None = None,
    ) -> None:
        """Wire the runner.

        Args:
            stores: The holder that binds stores for a pass (ADR-0383 §9:1): the plan
                store, which holds the Approvals channel's content, is read and written
                bound to the asking work's writing sight, its bounds by requester and by
                sender alone (ADR-0452 §4:3, ADR-0455 §3:3).
            expiry: How long a request waits on its person: the composition root's
                constant (§3:5).
            now: The clock a request's write is stamped by.
            wake: Wakes the sensor, which a written request may need to expire.
            cards: The line's card poster (AP3), or ``None``, and then no card is posted.

        Raises:
            ValueError: If ``expiry`` is not positive.
        """
        if expiry.total_seconds() <= 0:
            msg = "a request waits on its person for a positive time (ADR-0361 §3:5)"
            raise ValueError(msg)
        self._stores = stores
        self._expiry = expiry
        self._now = now
        self._wake = wake
        self._cards = cards
        #: §4:3: each card's delivery, by the decision of the call that posted it, until
        #: the phases record that call's entry and take it (:meth:`card_delivery`).
        self._delivered: dict[str, RecordedDelivery] = {}

    def card_delivery(self, decision_id: str) -> RecordedDelivery | None:
        """What the card a call posted sent, where and how, taken once (§4:3).

        The phases read it as they record the call's entry, beside an email's delivery
        (ADR-0356 §8:4), so the card is recorded as the asking activation's message.

        Args:
            decision_id: The id of the decision that allowed the ``request_approval``
                call.

        Returns:
            The card's delivery, or ``None`` where the call posted none.
        """
        return self._delivered.pop(decision_id, None)

    async def run(self, call: ToolCall) -> OwnRecordsAnswer:
        """``request_approval`` reaches :meth:`run_claiming` alone."""
        del call
        return NotDone(reason=_UNRULED)

    async def run_claiming(  # noqa: C901, PLR0911 — each answer the write gives is a return of its own
        self,
        call: ToolCall,
        effect: ActivationEffect,
        *,
        match: tuple[str, ...] | None,
        deliberate_repeat: bool,
    ) -> ClaimingAnswer:
        """Write the request and the call's effect record together (§2:6-§2:9, §3:3).

        Raises:
            ClaimStopped: If the store holds a stop record for the asking activation.
            RuntimeError: If no admitted work is running, which has no sight to write by.
        """
        asker = current_asker()
        if asker is None or asker.activation_id != effect.activation_id:
            return Unwritten(reason=_NOT_OFFERED)
        requested = asker.requested.get(str(call.decision.id))
        addressees = asker.addressees.get(str(call.decision.id), ())
        why = call.request.parameters.get(WHY_ARGUMENT)
        if (
            str(call.request.tool.capability) != REQUEST_APPROVAL_CAPABILITY
            or requested is None
            or not addressees
            or not isinstance(why, str)
            or not why.strip()
        ):
            return Unwritten(reason=_UNRULED)
        if str(requested.tool.capability) in WORDED_CAPABILITIES and requested.wording is None:
            _log.info("approval_not_written", stage="acting", reason="unworded")
            return Unwritten(reason=_UNWORDED)
        written_at = self._now()
        # ADR-0395 §4:3: the call's say and level are the asking work's as its state holds
        # them when acting runs this call, read with the activation's score (ADR-0438 §3).
        scored = _work_said()
        asking = _asking_work()
        try:
            # ADR-0441 §3:4: the request's home is its derived person's, the first of the
            # addressees it is raised to, as the check found them (§7:1, ADR-0418 §6:8).
            home = RecordHome.person(addressees[0])
            request = ApprovalRequest(
                id=f"approval:{uuid4().hex}",
                addressees=addressees,
                activation_id=asker.activation_id,
                round=asker.round_id,
                call=requested,
                why=why.strip(),
                written_at=written_at,
                expires_at=written_at + self._expiry,
                # ADR-0393 §4:4, §5:4, ADR-0394 §3:5: while the mark is not kept, the
                # request is scored for its home's people, the person it is for, and that
                # is its mark too; once it is, the asking work's mark as acting runs the
                # call that asks is both.
                # ADR-0417 §6's plans row, §9:3: the asking work's say and level at that
                # reach, converted, so its derived reach and mark are that one people set;
                # taken together with the asking activation's score as it stands when it
                # asks (ADR-0438 §3:1), whose privacy covers that reach.
                score=scored.at(asking.score_at(home, written_at)),
            )
        except ValidationError:
            # Its bound on ``why`` (core's APPROVAL_WHY_MAX_CHARS), or a call the store
            # could not hold: nothing is written.
            return Unwritten(reason=_MALFORMED)
        plans = self._writing(request)
        if plans is None:
            return Unwritten(reason=_NOT_OFFERED)
        try:
            answer = await plans.write_approval_request(
                request,
                effect.model_copy(update={"request": request.id}),
                match=match,
                deliberate_repeat=deliberate_repeat,
            )
        except PlanningError:
            _log.warning("approval_not_written", stage="acting", reason="store_failed")
            return Unwritten(reason=_STORE_FAULT)
        if answer.answer is ApprovalWriteAnswer.ALREADY_DONE:
            return ActivationEffectClaim.ALREADY_DONE
        if answer.answer is ApprovalWriteAnswer.ALREADY_WAITING:
            waiting = answer.request
            since = "" if waiting is None else f" since {_instant(waiting.written_at)}"
            _log.info("approval_not_written", stage="acting", reason="already_waiting")
            return Unwritten(
                reason=(
                    f"not asked again: the same request already waits for its answer{since}; "
                    "it is on the approvals panel"
                )
            )
        written = answer.request
        assert written is not None  # noqa: S101 — the store's write answer carries it
        if self._wake is not None:
            self._wake()
        if str(call.decision.id) in asker.off_the_line:
            # ADR-0396 §5:3: held off the line, the request waits on the panel alone.
            _log.info("approval_card_unposted", stage="acting", reason="off_the_line")
            posted = CardPosted(CardOutcome.NOT_POSTED)
        else:
            # ADR-0457 §5:1: the card is posted and recorded through the plan store bound
            # to the work's sight, which holds the request its activation asked (ADR-0383
            # §7:4); the writing sight is read by the two write checks alone.
            posted = await self._card(written, asker, self._stores.plans(work_sight()))
        card = posted.outcome
        if posted.delivered is not None:
            self._delivered[str(call.decision.id)] = posted.delivered
        _log.info("approval_written", stage="acting", card=card.value)
        return ToolResult(
            outcome=ToolOutcome.SUCCEEDED,
            output={"card": _CARD_WORDS[card], "expires": _instant(written.expires_at)},
        )

    def _writing(self, request: ApprovalRequest) -> Bound[PlanStore] | None:
        """The plan store ``request`` is written through, or ``None`` where it is not made.

        ADR-0383 §7:7: read after the clock, through the store bound to the work's writing
        sight, its bounds by requester and by sender alone (ADR-0452 §4:3, ADR-0455 §3:3,
        :func:`~ai_assistant.orchestration.activation_state.writing_sight`); the card is
        then posted through the work's sight's store (ADR-0457 §5:1).
        ADR-0388 §6:2: the store checks the write for an equal request already waiting, a
        figure of the requests it holds (§6:1), so it is made only where that sight, as
        it stands at the write, sees the request, which from ADR-0420's PI-a it
        does by the request's score's stamps (§6:7), in place of the domain of its person;
        ``None`` otherwise, and the call is answered as where it is not offered. Read with
        no maker: every request a work writes is its own activation's (ADR-0383 §7:4), so
        a maker would pass every one, and a stranger's work, which does not see the owner's
        requests, would write a duplicate of one the owner's already waits on (ADR-0452
        §4:1, §4:2).
        """
        sight = writing_sight()
        if not sight.sees(request.score):
            return None
        return self._stores.plans(sight)

    async def _card(
        self, request: ApprovalRequest, asker: ApprovalAsker, plans: Bound[PlanStore]
    ) -> CardPosted:
        """How the card went: the poster's answer, or *not posted* with none wired."""
        if self._cards is None:
            return CardPosted(CardOutcome.NOT_POSTED)
        state = active_state()
        target = None if state is None else (state.trigger.channel or state.trigger.target)
        facts = CardFacts(
            origin=target if isinstance(target, ChannelIdentity) else None,
            read_outside=asker.read_outside,
        )
        try:
            return await self._cards.post(request, facts, plans=plans)
        except Exception as exc:  # a card that fails leaves the request on the panel (§2:7)
            del exc
            _log.warning("approval_card_failed", stage="acting", reason="poster_raised")
            return CardPosted(CardOutcome.UNKNOWN)


# --- what a card shows (ADR-0361 §2:11) ---------------------------------------------

#: The line a card shows where the asking work had read outside content (§2:11, ADR-0306
#: §4:5).
OUTSIDE_LINE: Final = (
    "This was asked after reading outside content, such as a web page or an email: "
    "check it before you approve."
)

#: What a card says of its state, by where its request stands (§2:11, §4:5).
_STATE_LINES: Final = {
    "pending": "Waiting for your answer.",
    "expired": "Expired: it was not answered in time.",
    "denied": "Denied.",
    "approved": "Approved: not used yet.",
    "used": "Approved and used.",
    "not_used": "Approved, not used.",
}


def card_state(request: ApprovalRequest, *, now: datetime) -> str:
    """Where a request stands, as its card shows it (§2:11, §4:5).

    ``pending``, ``expired``, ``denied``, or after a yes ``approved`` (its ticket held),
    ``used`` or ``not_used``. A request still pending at or after its expiry shows
    ``expired``: no tap can approve it now (§3:5), whether or not the sensor has ended it.

    Args:
        request: The request, as the store holds it.
        now: The instant the card is rendered at.

    Returns:
        The state's key.
    """
    if request.state is ApprovalRequestState.PENDING:
        return "pending" if now < request.expires_at else "expired"
    if request.state is ApprovalRequestState.APPROVED:
        return {
            TicketState.USED: "used",
            TicketState.VOID: "not_used",
        }.get(request.ticket or TicketState.HELD, "approved")
    return request.state.value


def card_text(request: ApprovalRequest, facts: CardFacts, *, now: datetime) -> str:
    """The card's text: the one renderer every surface shows a request by (§2:11, §4:6).

    In order: ADR-0321 §2:5's exact line for the call, by its one generic renderer;
    ``why``; where the asking work came from, by its channel's kind and never by a
    record's identifier (ADR-0323 §12:4); a line saying so where it had read outside
    content; when it expires; and its state (:func:`card_state`). Plain text, since the
    line shows plain text alone (ADR-0323 §6:6).

    Args:
        request: The request, as the store holds it.
        facts: What the card shows that the request does not record.
        now: The instant it is rendered at, which the state is read at.

    Returns:
        The text.
    """
    call = request.call
    line = exact_line(
        call,
        filled=call.tool.system_supplied,
        replacing=call.replaces,
        worded=recorded_wording(call),
    )
    kind = None if facts.origin is None else origin_kind(facts.origin.channel_type)
    where = (
        "Where it was asked is not recorded."
        if kind is None
        else f"Asked {kind.where_for_a_person}."
    )
    void = carried(call)
    lines = [
        "Approval needed:",
        line,
        # ADR-0364 §8:6: a call stored under an old name that the renames cannot carry is
        # void, and its card and the panel say so.
        *(() if void is None else (f"This request can no longer run as asked: {void.reason}.",)),
        "",
        f"Why: {request.why}",
        where,
        *((OUTSIDE_LINE,) if facts.read_outside else ()),
        f"Expires {_instant(request.expires_at)}.",
        "",
        _STATE_LINES[card_state(request, now=now)],
    ]
    return "\n".join(lines)


def _asking_work() -> ActivationState:
    """The asking work's state as acting runs the call that asks (ADR-0394 §3:5).

    Raises:
        RuntimeError: Where no admitted work is running here, which asks nothing.
    """
    state = active_state()
    if state is None:
        msg = "no work is running, so a request has no mark to be written with"
        raise RuntimeError(msg)
    return state


def _work_said() -> WriteScore:
    """The say and level the asking work's state holds now (ADR-0395 §4:3, §5:6).

    ``ActivationState.written_now``: with them, the activation's score as a write it makes
    now takes it in (ADR-0438 §3:1, §3:3), read at the same moment.

    Raises:
        RuntimeError: Where no admitted work is running here, which has no say to ask
            under.
    """
    state = active_state()
    if state is None:
        msg = "no work is running, so a request has no say to be written with"
        raise RuntimeError(msg)
    return state.written_now()


def _instant(at: datetime) -> str:
    """An instant as the result states it: UTC, to the minute."""
    return at.strftime("%Y-%m-%d %H:%M UTC")
