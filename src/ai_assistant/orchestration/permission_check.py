"""The built check: a call's outcome against its kind's rows, for one person at one level.

**Read by the offer's weighing alone** from lane Q2c (ADR-0441 §9:1), until PT removes it
(ADR-0420 §10:5): ADR-0418 §6's check decides every call
(:mod:`~ai_assistant.orchestration.authority_check`), and no caller that decides a call
reads :func:`check_call`, :func:`checked` or :func:`check_confirmed` (§10:3). A call's
thing (:func:`call_thing`) and a kind's table (:func:`table_of`) are read by the authorizer
too.

ADR-0367 §4:1 has code check every call a work makes, with no model, before it runs, for
the person whose authority the work carries, at its level, and ADR-0379 §3:1 gives the six
outcomes. **From ADR-0418's lane R, rows decide inside this check** (§10:2): for each one
the check runs for, it reads the row :func:`~ai_assistant.core.types.read_row` gives on the
call's kind (ADR-0415 §4:3) and maps what it finds onto those outcomes. This module is that
check, and **nothing else**: a function of its arguments, with no model, no store and no
clock of its own, so its caller reads the kinds' tables and hands the call's table in.

**Whom it reads a row for** (:func:`check_call`, §10:2): a person at the run's level, a
person at ``none`` read as Unknown and ``strong`` as ``normal``; Unknown for a member of
anyone; and no row for no one (ADR-0368 §7:5). Unknown carries no sureness (ADR-0413
§2:2).

**What a row comes to** (§6's table of ADR-0379 §3:1's outcomes, §2:11): a voice meets the
row read where it is Unknown's row or its threshold is at or below the voice's sureness. A
voice that meets a speaker's own row is *allowed, resting on a made grant*, naming that
row (§6:14); one that meets the default row or Unknown's is *allowed, on no line*, since
neither is ever named. A row read and not met is *needs a yes: a shortfall*, its bar the
row's threshold, ``confirmed`` among them; no row read is *not done: no grant covers it*.
No row has a how or limits a call (ADR-0415 §4:10, §4:11), so neither *needs a yes: a
grant allows with approval* nor *not done: a limit covers it* is reached.

**A call under a ticket** (:func:`check_confirmed`, §6:9 read inside the built check,
§10:2): checked for the tapper at ``confirmed``, which meets every row read, so it passes
where a row is read and is not done where none is; a tapper read as anyone or no one reads
no row. Its run is recorded at the level the tap came by. **And the built condition stands
beside it**: the tap arrived at ``normal`` or above, else it falls short at ``normal``
(ADR-0377 §3:1 as ADR-0413 §4:8 replaces it), which ADR-0418 §7:3 makes the answer's own
rule from lane Q. :data:`TAP_LEVEL_NEEDED` is that level, read where a tap lands too.

**Whom it runs for** (:class:`CheckSubject`) is the offer's to weigh for (ADR-0368 §7,
:func:`~ai_assistant.orchestration.work_facts.check_runs_for`).

**A call's thing** (:func:`call_thing`, ADR-0376 §2:3) is no longer read by the check, a
row having no thing (ADR-0415 §4:11): the check of a send reads it, for whether a call
reaches the addresses it names (ADR-0396 §2:1).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.types import (
    OWN_CHAT_CONNECTION,
    UNKNOWN,
    CallCheck,
    CallCheckKind,
    CheckedFor,
    CheckedForKind,
    CheckOutcome,
    CheckOutcomeKind,
    CheckRun,
    EgressBinding,
    LineConnection,
    Sureness,
    Unknown,
    read_row,
)
from ai_assistant.orchestration.channel_kinds import ACCOUNT_PREFIX
from ai_assistant.orchestration.message_tools import EMAIL_CAPABILITY, TEXT_CAPABILITY

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ai_assistant.core.types import CallKind, KindTable, Row

__all__ = [
    "TAP_LEVEL_NEEDED",
    "CheckSubject",
    "call_thing",
    "check_call",
    "check_confirmed",
    "checked",
    "place_connection",
    "table_of",
]

#: The hub chat's channel type, whose conversations are one connection (ADR-0376 §2:4).
_OWN_CHAT_KIND: Final = OWN_CHAT_CONNECTION

#: A connection as ADR-0376 §2:4 spells one, which a call's thing is spelled as.
_LINE_CONNECTION: Final = TypeAdapter[str](LineConnection)

#: The level a tap must arrive at to answer a request, and a ticket's call to run on it
#: (ADR-0377 §3:1 as ADR-0413 §4:8 replaces it; ADR-0418 §7:3 from lane Q).
TAP_LEVEL_NEEDED: Final = Sureness.NORMAL


@dataclass(frozen=True, slots=True)
class CheckSubject:
    """Whom the check runs for in a work, at what level.

    The offer's weighing reads it (ADR-0367 §4:1, ADR-0368 §7; ADR-0441 §9:1).

    Attributes:
        runs: Each one the check runs for, at the level it runs at (ADR-0368 §7's table):
            one, save a work of several senders, which it runs for each of (§7:3). No one,
            at none, by default: a round handed nothing holds no row.
        met: The one connection the work's inputs all came by (ADR-0368 §4:2, §6:4), or
            ``None`` where no one connection is. A row names no condition (ADR-0415
            §4:11), so the check reads it no more; it is kept as the work records it.

    Raises:
        ValueError: If it runs for no one at all.
    """

    runs: tuple[CheckedFor, ...] = field(default=(CheckedFor.no_one(),))
    met: str | None = None

    def __post_init__(self) -> None:
        """It runs for at least one."""
        if not self.runs:
            msg = "the check runs for someone, or for no one, but always for one"
            raise ValueError(msg)


def table_of(tables: Iterable[KindTable], kind: CallKind | None) -> KindTable | None:
    """The table of ``kind`` among ``tables``, or ``None`` where none is held or no kind.

    A declaration that names no kind sorts its calls into none, and a kind the store does
    not hold has no table: either way no row is read, so the call is one nobody may make
    (ADR-0418 §4:3, ADR-0415 §3:5).
    """
    if kind is None:
        return None
    return next((one for one in tables if one.kind == kind), None)


def _voice(checked_for: CheckedFor) -> tuple[str | Unknown, Sureness | None] | None:
    """The voice a run reads a row for (§10:2), or ``None`` for no one.

    A person at the run's level, ``none`` read as Unknown and ``strong`` as ``normal``;
    Unknown, carrying no sureness, for a member of anyone.
    """
    if checked_for.kind is CheckedForKind.NO_ONE:
        return None
    if checked_for.kind is CheckedForKind.ANYONE or checked_for.person is None:
        return UNKNOWN, None
    level = checked_for.level
    if level is Sureness.NONE:
        return UNKNOWN, None
    if level is Sureness.STRONG:
        return checked_for.person, Sureness.NORMAL
    return checked_for.person, level


def _allowed(row: Row) -> CheckOutcome:
    """An allowing outcome, naming the row where it is a speaker's own (§6:14)."""
    if isinstance(row.subject, str):
        return CheckOutcome(kind=CheckOutcomeKind.ALLOWED_ON_MADE_GRANT, line=row.id)
    return CheckOutcome(kind=CheckOutcomeKind.ALLOWED_ON_NO_LINE)


def check_call(table: KindTable | None, *, checked_for: CheckedFor) -> CheckOutcome:
    """The check's outcome for one call, for one run, from its kind's rows (§10:2).

    Args:
        table: The call's kind's table, or ``None`` where it has none.
        checked_for: Whom the check runs for, and the level it runs at.

    Returns:
        Exactly one of ADR-0379 §3:1's outcomes, carrying what it carries.
    """
    voice = _voice(checked_for)
    if voice is None:
        return CheckOutcome(kind=CheckOutcomeKind.NOT_DONE_NO_GRANT)
    speaker, sureness = voice
    row = read_row(table, speaker)
    if row is None:
        return CheckOutcome(kind=CheckOutcomeKind.NOT_DONE_NO_GRANT)
    threshold = row.threshold
    if threshold is None or (sureness is not None and sureness.rank >= threshold.rank):
        return _allowed(row)
    return CheckOutcome(kind=CheckOutcomeKind.NEEDS_YES_SHORTFALL, bar=threshold)


def check_confirmed(table: KindTable | None, *, tapper: CheckedFor) -> CheckOutcome:
    """A call under a ticket, checked for its tapper at ``confirmed`` (§6:9, §10:2).

    It passes where :func:`~ai_assistant.core.types.read_row` gives the tapper a row, and
    is not done where it gives none; a tapper read as anyone or no one reads no row. Beside
    it the built condition stands: a tap that arrived below :data:`TAP_LEVEL_NEEDED` falls
    short at it, and answers nothing.

    Args:
        table: The call's kind's table, or ``None`` where it has none.
        tapper: Whom the tap is read as, at the level it came by (``tap_runs_for``), which
            the run is recorded at.

    Returns:
        The outcome.
    """
    if tapper.kind is not CheckedForKind.PERSON or tapper.person is None:
        return CheckOutcome(kind=CheckOutcomeKind.NOT_DONE_NO_GRANT)
    row = read_row(table, tapper.person)
    if row is None:
        return CheckOutcome(kind=CheckOutcomeKind.NOT_DONE_NO_GRANT)
    if tapper.level.rank < TAP_LEVEL_NEEDED.rank:
        return CheckOutcome(kind=CheckOutcomeKind.NEEDS_YES_SHORTFALL, bar=TAP_LEVEL_NEEDED)
    return _allowed(row)


def checked(
    table: KindTable | None,
    *,
    subject: CheckSubject,
    confirmed: bool = False,
) -> CallCheck:
    """The check run for each one ``subject`` names, recorded whole (ADR-0379 §3:2).

    Args:
        table: The call's kind's table, or ``None`` where it has none.
        subject: Whom the check runs for.
        confirmed: Whether the call runs under a ticket, so each run is its tapper's
            (:func:`check_confirmed`).

    Returns:
        The call's check, an outcome for each one it ran for, in ``subject``'s order.
    """
    return CallCheck(
        kind=CallCheckKind.CHECKED,
        runs=tuple(
            CheckRun(
                checked_for=one,
                outcome=check_confirmed(table, tapper=one)
                if confirmed
                else check_call(table, checked_for=one),
            )
            for one in subject.runs
        ),
    )


def place_connection(place: str | None) -> str | None:
    """The connection a place is in, as ADR-0376 §2:4 spells one.

    The system's own chat is one connection, whichever conversation; any other place is the
    connection it names. A place no such spelling names, such as the schedule, is in none.

    Args:
        place: The place, as an effect record names it, ``<channel type>:<instance id>``.

    Returns:
        The connection, or ``None``.
    """
    if place is None:
        return None
    kind = place.partition(":")[0]
    if kind == _OWN_CHAT_KIND:
        return OWN_CHAT_CONNECTION
    try:
        return _LINE_CONNECTION.validate_python(place)
    except ValidationError:
        return None


def call_thing(
    capability: str, *, binding: EgressBinding | None = None, place: str | None = None
) -> str | None:
    """A call's thing, derived in code from the call (ADR-0376 §2:3).

    For ``send_text``, the connection its place is in (:func:`place_connection`). For
    ``send_email``, the account connection its ``from`` names: planning writes the
    person's own account there for the account an ``L`` label named (ADR-0364 §9:11), and
    the hub binds the call to that account, one tool per connected account (ADR-0148 §6),
    so the account is read from the call's binding, ``account:`` and its reference. For
    every other capability, none.

    Args:
        capability: The call's capability.
        binding: The call's egress binding, where it has one.
        place: For a ``send_text`` call, the place it goes into.

    Returns:
        The connection, or ``None``.
    """
    if capability == TEXT_CAPABILITY:
        return place_connection(place)
    if capability == EMAIL_CAPABILITY and isinstance(binding, EgressBinding):
        try:
            return _LINE_CONNECTION.validate_python(f"{ACCOUNT_PREFIX}{binding.account.reference}")
        except ValidationError:
            return None
    return None
