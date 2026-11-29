"""The check of a send: which calls are sends, a send's audience, its outcome, its count.

ADR-0396's sending side, as code the authorizer reads (§11): no Protocol, no model, and no
``core`` change (§11:1). The authorizer runs it last of a call's checks (§4:1); this module
holds what it decides by and the one log event it writes while it only counts (§9).

**Which calls are sends** (§2), decided in code from the call's tool and the connection it
acts through, as ADR-0376 §2:3's thing names it (§2:2): a message a work puts into a place,
a ``send_text`` call or the round's own message, which the authorizer checks as messages;
a call in the world (``CapabilityEffect.WORLD``) through a connection whose kind reaches
the addresses a call names (``ConnectionKind.reaches_named``), as ``send_email`` is
(:func:`reaches_named_addresses`); and a card, to the surfaces it is shown on. No other
call is a send (§2:3): one that changes nothing, one into the hub's own stores, and one in
the world through no connection, as ``book_stay`` is, whose call names no thing.

**A send's audience** (§3): a message's is its place's, read when it is authorized and
handed in with it, never the place's start level; an email's is anyone wherever its
``to``, ``cc`` or ``bcc`` names an address (:func:`email_audience`); a card's is that of
each surface it is shown on.

**The outcome** (§4:3 to §4:5, :func:`send_outcome`): a send whose whole audience is inside
the mark passes; one beyond it, in a person's work whose person is in the mark, needs that
person's yes; one beyond it where that person is not in the mark, or in a work that is no
person's, is not done. A card asking for the mark's yes passes; any other the panel would
show beyond the mark is not asked, and one only the line's chat would show beyond it is
held off the line (§3:3, §5:3, :func:`card_outcome`).

**The mode** (§9:1, :class:`SendCheckMode`) is one value of orchestration's, beside
``SightMode`` and ADR-0393 §7:1's mode and apart from both, fixed at construction by the
composition root and read from no setting or running act. While it counts, every send runs
or asks as it does today, and each the check would not have passed writes one event
(:func:`counted`), in codes alone (§9:2, §9:3).
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.core.types import CapabilityEffect, PeopleSet, people_meet
from ai_assistant.orchestration.channel_kinds import ACCOUNT_PREFIX
from ai_assistant.orchestration.message_tools import BCC_ARGUMENT, CC_ARGUMENT, TO_ARGUMENT

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ai_assistant.core.types import FrozenJson, ToolDefinition

__all__ = [
    "SEND_CHECK_COUNTED",
    "SendCheckMode",
    "SendCheckOutcome",
    "SendKind",
    "card_outcome",
    "counted",
    "email_audience",
    "inside_the_mark",
    "reaches_named_addresses",
    "send_outcome",
]

_log = structlog.get_logger(__name__)

#: The one log event a send the check would not have passed writes while it counts (§9:2).
SEND_CHECK_COUNTED: Final = "send_check_counted"


class SendCheckMode(StrEnum):
    """Whether the check of a send decides or only counts (ADR-0396 §9:1).

    A value the authorizer's construction fixes, set by the composition root, and read from
    no ``Settings`` field and no running act. Closed, **added to and never renamed**.
    """

    COUNT = "count"
    """Every send runs or asks as it does today; one the check would not pass writes an
    event (§9:2)."""
    DECIDE = "decide"
    """§4's outcomes decide, and nothing else changes (§9:4)."""


class SendKind(StrEnum):
    """Which of the sends of §2:1 a send is, as its count names it (§9:2)."""

    TEXT_CALL = "text_call"
    """A ``send_text`` call."""
    ROUND_MESSAGE = "round_message"
    """A round's own message, which is no call."""
    EMAIL = "email"
    """A call in the world through a connection that reaches the addresses it names."""
    CARD = "card"
    """A ``request_approval``'s card, to the surfaces it is shown on."""


class SendCheckOutcome(StrEnum):
    """What the check makes of one send (§4:3 to §4:5, §5:3), as its count names it."""

    PASSES = "passes"
    """Its whole audience is inside the mark (§4:3); a card asking for the mark's yes."""
    BEYOND_THE_MARK = "beyond_the_mark"
    """Beyond the mark, in a person's work whose person is in it: it needs their yes (§4:4)."""
    FOR_OUTSIDE_THE_MARK = "for_outside_the_mark"
    """Beyond the mark, and whom its work is for is not in it: not done (§4:5)."""
    NO_PERSONS_WORK = "no_persons_work"
    """Beyond the mark, in a work that is no person's: not done (§4:5)."""
    OFF_THE_LINE = "off_the_line"
    """A card the line's chat would show beyond the mark: not posted there (§5:3)."""


#: An email's recipients, as the call names them (§3:2).
_RECIPIENTS: Final = (TO_ARGUMENT, CC_ARGUMENT, BCC_ARGUMENT)


def reaches_named_addresses(
    tool: ToolDefinition, *, thing: str | None, reaching_named: frozenset[str] | None
) -> bool:
    """Whether a call is a send by §2:1's second limb: in the world, reaching named addresses.

    A call in the world (``CapabilityEffect.WORLD``) through a connection, its thing as
    ADR-0376 §2:3 derives it, whose kind reaches the addresses a call names. A call through
    no connection, as ``book_stay`` is, is no send (§2:3). ``reaching_named`` is every
    connection the work's round knows whose kind reaches named addresses; ``None`` where the
    round knows no connection's kind, and then an account a call acts through is read as one
    that does, failing closed, never as one that does not.

    Args:
        tool: The call's declaration, as selected and bound.
        thing: The connection the call acts through, or ``None``.
        reaching_named: The connections known to reach named addresses, or ``None``.

    Returns:
        Whether the call is such a send.
    """
    if tool.effect is not CapabilityEffect.WORLD or thing is None:
        return False
    if reaching_named is None:
        return thing.startswith(ACCOUNT_PREFIX)
    return thing in reaching_named


def email_audience(values: Mapping[str, FrozenJson]) -> PeopleSet:
    """An email's audience, read from its ``to``, ``cc`` and ``bcc`` as ruled (§3:2).

    Each address it is sent to counts as a member of anyone, the owner's own included, since
    no decision ties an address to a person the hub admits (ADR-0368 §9:8): anyone, wherever
    one recipient is named, and no one where none is.

    Args:
        values: The call's arguments, as ruled.

    Returns:
        Its audience.
    """
    for argument in _RECIPIENTS:
        value = values.get(argument)
        named = [value] if isinstance(value, str) else value
        if isinstance(named, list | tuple) and any(
            isinstance(one, str) and one.strip() for one in named
        ):
            return PeopleSet.anyone()
    return PeopleSet.no_one()


def inside_the_mark(audience: PeopleSet, mark: PeopleSet) -> bool:
    """Whether every member of ``audience`` is inside ``mark`` (ADR-0370 §5:2).

    Read through the people set's one meet (ADR-0393 §2:2): inside where the meet is the
    audience itself. It is taken by name, so a person the mark takes in only through a group
    reads as outside it, which is never wider than the mark.
    """
    return people_meet(audience, mark) == audience


def _takes_in(mark: PeopleSet, person: str) -> bool:
    """Whether ``mark`` takes in ``person``, by name."""
    return mark.is_anyone or person in mark.people


def send_outcome(audience: PeopleSet, mark: PeopleSet, *, person: str | None) -> SendCheckOutcome:
    """What the check makes of a send (§4:3 to §4:5).

    Args:
        audience: The send's audience (§3).
        mark: The mark its work carries, or what stands in for it (§4:2).
        person: The person its work is for, or ``None`` where it is no person's.

    Returns:
        Its outcome.
    """
    if inside_the_mark(audience, mark):
        return SendCheckOutcome.PASSES
    if person is None:
        return SendCheckOutcome.NO_PERSONS_WORK
    if not _takes_in(mark, person):
        return SendCheckOutcome.FOR_OUTSIDE_THE_MARK
    return SendCheckOutcome.BEYOND_THE_MARK


def card_outcome(
    *, line: PeopleSet, panel: PeopleSet | None, mark: PeopleSet, asks_the_marks_yes: bool
) -> SendCheckOutcome:
    """What the check makes of a card before it is posted (§3:3, §5:3).

    A card asking for the mark's yes passes. Any other goes only onto a surface whose
    audience is inside the asking work's mark, each surface checked: where the panel, which
    shows the request to its person, would show it beyond the mark, it goes onto no surface,
    since its request waits there whatever else holds it, and so is not asked (§4:5); where
    only the line's chat would, it is not posted there, and its request waits on the panel
    alone (ADR-0361 §2:7).

    Args:
        line: The audience of the line's chat a card is posted into.
        panel: The audience of the panel, the request's person; ``None`` where the asking
            work is no person's, so no request is written for it.
        mark: The mark the asking work carries, or what stands in for it.
        asks_the_marks_yes: Whether the call it asks about is a send beyond that mark.

    Returns:
        Passes, beyond the mark on the panel (whom it is for outside the mark), or held
        off the line.
    """
    if asks_the_marks_yes:
        return SendCheckOutcome.PASSES
    if panel is not None and not inside_the_mark(panel, mark):
        return SendCheckOutcome.FOR_OUTSIDE_THE_MARK
    if inside_the_mark(line, mark):
        return SendCheckOutcome.PASSES
    return SendCheckOutcome.OFF_THE_LINE


def counted(
    kind: SendKind, *, tool: str | None, outcome: SendCheckOutcome, another_needs_yes: bool
) -> None:
    """Write §9:2's one event, for a send the check would not have passed, while it counts.

    In codes alone (§9:3): the send's kind, its tool's capability (``None`` for a round's
    own message, which is no call), its outcome, and whether another check already needs a
    yes of it. No text, no person's words, no address and no identifier, a place's included,
    and to the hub's log alone: to no store, no trace, no diagnostic record and no surface.

    Args:
        kind: Which send it is.
        tool: Its tool's capability, a declared name; ``None`` for a round's own message.
        outcome: What the check would have made of it, never :attr:`SendCheckOutcome.PASSES`.
        another_needs_yes: Whether another of its call's checks already needs a yes of it.
    """
    _log.info(
        SEND_CHECK_COUNTED,
        stage="authorizing",
        send=kind.value,
        tool=tool,
        outcome=outcome.value,
        another_needs_yes=another_needs_yes,
    )
