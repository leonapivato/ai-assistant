"""ADR-0397's mode, and what the offer's weighing still reads of the built check.

**The check for everyone in a work's say is gone** with lane Q2c (ADR-0418 §10:3, ADR-0441
§8:1): ADR-0418 §6's check decides every call
(:mod:`~ai_assistant.orchestration.authority_check`), and the authorizer keeps no counting
arm. What stays here is read by others until a later lane:

- **The mode** (ADR-0397 §7:1, :class:`SayCheckMode`), fixed at the authorizer's
  construction by the composition root, which every reader that keeps it reads: the cut's
  keeping, the engine's one reading of it for each work, and the offer's ceiling (ADR-0441
  §8:2, until the last lane). No check reads it.
- **The offer's ceiling** (ADR-0397 §5:1): whose authority a work would carry
  (:func:`would_carry`), the subject a work's offer is weighed for (:func:`ceiling_subject`),
  and §7:4's second event, the offer its ceiling would make while the mode counts
  (:func:`ceiling_offer_counted`), each read by the offer's weighing as built until PT
  (ADR-0441 §9:1).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    AuthorityKind,
    CheckedFor,
    HolderKind,
    Sureness,
)
from ai_assistant.orchestration.permission_check import CheckSubject

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from ai_assistant.core.types import (
        InputSender,
        JoinedInput,
        RecordedChannelTrigger,
        SupportHolder,
        WorkFacts,
    )
    from ai_assistant.orchestration.activation_state import (
        ActivationState,
    )

__all__ = [
    "CEILING_OFFER_COUNTED",
    "CeilingOffer",
    "SayCheckMode",
    "WouldCarry",
    "ceiling_offer",
    "ceiling_offer_counted",
    "ceiling_subject",
    "would_carry",
]

_log = structlog.get_logger(__name__)

#: §7:4's second event: as a work's first round is briefed, where its ceiling would offer
#: capabilities other than the built set.
CEILING_OFFER_COUNTED: Final = "ceiling_offer_counted"

#: The people the hub admits, as :mod:`~ai_assistant.orchestration.work_facts` reads them:
#: the owner alone (ADR-0365 §1:3, ADR-0368 §1:4). Another person's authority is no one's.
_ADMITTED: Final = frozenset({OWNER_PERSON_ID})

#: The parties of an input that carries its author's authority under ADR-0392 §6:4: its
#: author, the writers of forwarded, quoted or relayed words in it, or both. An input whose
#: parties are the assistant's statement, or are unknown, carries none.
_AUTHORED: Final = frozenset({HolderKind.PERSON, HolderKind.UNKNOWN, HolderKind.OUTSIDE_SOURCE})


class SayCheckMode(StrEnum):
    """ADR-0397's mode (§7:1), as its remaining readers read it (ADR-0441 §8:2).

    A value the authorizer's construction fixes, set by the composition root, and read from
    no ``Settings`` field and no running act. Closed, **added to and never renamed**. No
    check reads it: ADR-0418 §6's check decides every call whatever it is (ADR-0441 §8:1).
    """

    COUNT = "count"
    """The cut keeps and the offer weighs as built before ADR-0397's switch (ADR-0398 §5:1):
    a value only the build's tests pass."""
    DECIDE = "decide"
    """ADR-0398's switch with the check's (§6:1): the value the composition root builds the
    authorizer with, which production reads."""


@dataclass(frozen=True, slots=True)
class WouldCarry:
    """Whose authority a work would carry under ADR-0397 §2:3 and §2:7.

    Attributes:
        persons: The admitted people whose authority it would carry, by id, in order.
        unidentified: Whether it would carry an unidentified sender's authority.
    """

    persons: tuple[str, ...] = ()
    unidentified: bool = False

    @property
    def carries_none(self) -> bool:
        """Whether it would carry no one's authority (§2:4)."""
        return not self.persons and not self.unidentified


def _authored(
    senders: Sequence[InputSender], parties: Iterable[SupportHolder | None] | None
) -> WouldCarry:
    """The authority an input from ``senders`` would carry (ADR-0392 §6:4, ADR-0368 §3:2).

    Its senders', each admitted identified one by id and whether one is unidentified, where
    its parties are its author, the writers of words a medium does not establish, or both;
    none where they are unknown or any is another kind.
    """
    held = None if parties is None else list(parties)
    if not held or any(one is None or one.kind not in _AUTHORED for one in held):
        return WouldCarry()
    persons = {one.person for one in senders if one.identified and one.person}
    return WouldCarry(
        persons=tuple(sorted(persons & _ADMITTED)),
        unidentified=any(not one.identified for one in senders),
    )


def would_carry(
    facts: WorkFacts | None, trigger: RecordedChannelTrigger, joined: Iterable[JoinedInput]
) -> WouldCarry:
    """Whose authority a work would carry, its forwards and relayed inputs their author's.

    ADR-0397 §2:3 and §2:7, worked out beside the built facts and never in their place: a
    work whose facts carry authority, its senders' own or in advance, would carry the same,
    a relay mark taking none of it away (ADR-0368 §2:4); a work whose facts carry none is
    read again from its inputs as ``started`` and ``joined`` read them, each input with
    senders carrying its author's authority where it is a forward, and a join keeping the
    authority only where the joining input's is the same (ADR-0368 §2:5). A work with no
    facts, or whose inputs no person sent, would carry none.

    Args:
        facts: The work's facts as they stand, or ``None`` where none were recorded.
        trigger: The work's recorded trigger.
        joined: The inputs that joined it, in order.

    Returns:
        Whose authority it would carry.
    """
    if facts is None:
        return WouldCarry()
    authority = facts.authority
    if authority.kind is AuthorityKind.IN_ADVANCE:
        return WouldCarry(persons=tuple(one for one in authority.persons if one in _ADMITTED))
    if authority.kind is AuthorityKind.SENDERS:
        return WouldCarry(
            persons=tuple(one for one in authority.persons if one in _ADMITTED),
            unidentified=authority.unidentified,
        )
    if not trigger.senders:
        return WouldCarry()
    carried = _authored(trigger.senders, trigger.parties)
    for one in joined:
        if not one.senders:
            continue
        if _authored(one.senders, (each.party for each in one.messages)) != carried:
            carried = WouldCarry()
    return carried


def _level_code(level: Sureness | None) -> str:
    """A level's code, ``unset`` for none."""
    return "unset" if level is None else level.value


# --- §7:4: the offer at the ceiling -------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CeilingOffer:
    """How the ceiling's offer differs from the built one, in counts (§7:4).

    Attributes:
        adds: How many capabilities the ceiling would offer that the built set does not.
        takes_away: How many the built set offers that the ceiling would not.
    """

    adds: int
    takes_away: int

    @property
    def differs(self) -> bool:
        """Whether the two sets differ."""
        return bool(self.adds or self.takes_away)


def _ceiling_runs(carries: WouldCarry, sureness: Sureness | None) -> tuple[CheckedFor, ...]:
    """Whom §5:1 weighs the offer for: each one whose authority it carries, at its sureness.

    Each person whose authority the work would carry (§2:3), and a member of anyone where
    it would carry an unidentified sender's, at its sureness, with no one else in its say
    counted; no one, at none, where it would carry no one's, as the built check has it.
    """
    level = Sureness.NONE if sureness is None else sureness
    runs = [CheckedFor.for_person(one, level) for one in carries.persons]
    if carries.unidentified:
        runs.append(CheckedFor.anyone(level))
    return tuple(runs) or (CheckedFor.no_one(),)


def ceiling_subject(
    carries: WouldCarry, sureness: Sureness | None, *, met: str | None
) -> CheckSubject:
    """The subject §5:1 weighs a work's offer for, in place of the check's.

    Each one whose authority the work would carry (:func:`would_carry`), at its sureness,
    with no one else in its say counted; and the connection a condition is met for, as
    the check's subject has it.

    Args:
        carries: Whose authority the work would carry.
        sureness: The work's sureness when it started, or ``None`` with no facts.
        met: The one connection a grant's condition is met for, as the built subject has it.

    Returns:
        The ceiling's subject.
    """
    return CheckSubject(runs=_ceiling_runs(carries, sureness), met=met)


def ceiling_offer(
    weigh: Callable[[CheckSubject], frozenset[str]],
    *,
    built: frozenset[str],
    subject: CheckSubject,
) -> CeilingOffer:
    """The capabilities the ceiling would offer, weighed beside the built set (§5:1).

    Args:
        weigh: The built weighing of what a work's authority could use, over the tables,
            declarations, connections, tickets and person the built offer was weighed by,
            for the subject handed it: it reads no record (ADR-0381 §6:4).
        built: The built set, by name.
        subject: The ceiling's subject (:func:`ceiling_subject`).

    Returns:
        How many the ceiling would add and how many take away.
    """
    ceiling = weigh(subject)
    return CeilingOffer(adds=len(ceiling - built), takes_away=len(built - ceiling))


def ceiling_offer_counted(
    state: ActivationState | None,
    *,
    built: frozenset[str],
    met: str | None,
    weigh: Callable[[CheckSubject], frozenset[str]] | None,
) -> None:
    """Write §7:4's second event as a work's first round is briefed, where the sets differ.

    The work's kind and bounds as ADR-0383 §11:2 codes them, its sureness, and how many
    capabilities the ceiling would add and how many take away (:func:`ceiling_offer`):
    counts and codes alone, to the hub's log alone (§7:5). Nothing is written for a pass
    with no activation state, or where the tables could not be read (``weigh`` is
    ``None``), so the built check would not run. Synchronous, and reading nothing of its
    own, so it cannot stall the round; a fault is logged under a fixed event name and
    changes nothing built.

    Args:
        state: The work's activation state, or ``None`` for a pass no channel admitted.
        built: The built set, by name, which planning keeps for the work.
        met: The one connection a grant's condition is met for, as the built subject has it.
        weigh: The built weighing, for a subject handed it, over what the built offer was
            weighed by; ``None`` where the tables could not be read.
    """
    try:
        if state is None or weigh is None:
            return
        carries = would_carry(state.work_facts, state.trigger, state.joined)
        offer = ceiling_offer(
            weigh, built=built, subject=ceiling_subject(carries, state.sureness, met=met)
        )
        if not offer.differs:
            return
        sight = state.sight
        _log.info(
            CEILING_OFFER_COUNTED,
            stage="planning",
            reader="unset" if sight is None else sight.reader.value,
            bounds=[] if sight is None else list(sight.codes),
            sureness=_level_code(state.sureness),
            would_add=offer.adds,
            would_take_away=offer.takes_away,
        )
    except Exception:  # the count is read beside the offer, never in its place
        _log.warning("ceiling_offer_unrun", stage="planning", reason="defect")
