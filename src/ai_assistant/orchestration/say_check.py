"""The check for everyone in a work's say, worked out beside the built one, and counted.

ADR-0397's check (§2, §3, §6), as code the authorizer runs beside its own while it only
counts (§7:1 to §7:3, §7:5), with no Protocol, model or ``core`` change (§11's second item).
Counting, nothing here changes a built outcome, card, offer, read or message, or what a
built reader of a work's facts returns (§1:3, §7:2). Where the authorizer's mode decides,
:func:`worked_out` is what it decides a call by, in place of the built check (§7:6).

- **What a round reads once** (§2:1, :class:`SayCheckFacts`): the say, the level of context
  and the sureness its activation's state holds, and whose authority the work would carry
  (:func:`would_carry`), a forward's and a relayed input's their author's (§2:3, §2:7),
  worked out beside ``started``, ``joined`` and ``persons_authority``, never in them.
- **Whom the check would run for** (§2:2, §2:4, §6:5, :func:`runs_for`), at the level of
  context; **the reply line** each kind declares (§6:1, :func:`reply_bar`), weighed as a
  default line (§6:3, :func:`with_reply_line`); and **the join** in its order, the first
  card's bar and the grant a ruling names (§2:5, §2:6, §3, :func:`worked_out`).
- **The mode** (§7:1, :class:`SayCheckMode`), fixed at the authorizer's construction, which
  refuses to be built deciding; and **the event** (§7:3, §7:5, :func:`counted`), in codes
  and levels alone, to the hub's log alone. A call under a ticket writes none.
- **§7:4's two events**, beside it: as a work's episode freezes, the sight a stranger in
  its say would have capped (§4:1, :func:`capped_sight_counted`); and as its first round
  is briefed, the offer its ceiling would make (§5:1, :func:`ceiling_offer_counted`).
  Each is worked out from what the work already holds and read, reads nothing of its own,
  and a fault in it is logged under a fixed event name and changes nothing built.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from itertools import takewhile
from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    AuthorityKind,
    CheckedFor,
    CheckedForKind,
    CheckOutcome,
    CheckOutcomeKind,
    CheckRun,
    HolderKind,
    PermissionLine,
    Say,
    SightBoundKind,
    Sureness,
    say_field_of,
    senders_level,
)
from ai_assistant.orchestration.bound_stores import READ_STORES
from ai_assistant.orchestration.channel_kinds import connection_kind
from ai_assistant.orchestration.permission_check import CheckSubject, check_call
from ai_assistant.orchestration.said import say_kind

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from ai_assistant.core.types import (
        InputSender,
        JoinedInput,
        LevelField,
        RecordedChannelTrigger,
        SayField,
        Sight,
        SupportHolder,
        ToolDefinition,
        WorkFacts,
    )
    from ai_assistant.orchestration.activation_state import (
        ActivationState,
        PlacedSaidStep,
        SaidCame,
    )

__all__ = [
    "CAPPED_SIGHT_COUNTED",
    "CEILING_OFFER_COUNTED",
    "SAY_CHECK_COUNTED",
    "AlsoNeeded",
    "BuiltOutcome",
    "CappedSight",
    "CeilingOffer",
    "SayCheckFacts",
    "SayCheckMode",
    "SayRun",
    "WorkedOut",
    "WorkedOutcome",
    "WouldCarry",
    "capped_sight",
    "capped_sight_counted",
    "ceiling_offer",
    "ceiling_offer_counted",
    "ceiling_subject",
    "counted",
    "reply_bar",
    "runs_for",
    "say_check_facts",
    "second_card_settled",
    "with_reply_line",
    "worked_out",
    "would_carry",
]

_log = structlog.get_logger(__name__)

#: §7:3's one event, for a call or a round's own message whose worked-out outcome differs.
SAY_CHECK_COUNTED: Final = "say_check_counted"

#: §7:4's first event: as a work's episode freezes, where its say came to hold a stranger
#: while its sight held no anyone bound.
CAPPED_SIGHT_COUNTED: Final = "capped_sight_counted"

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

#: The outcomes under which a grant covering a call applies at a level, one that asks
#: counted alike (ADR-0379 §2:5, ADR-0367 §5:1): what §3:2's bar is read by.
_A_GRANT_APPLIES: Final = frozenset(
    {
        CheckOutcomeKind.ALLOWED_ON_NO_LINE,
        CheckOutcomeKind.ALLOWED_ON_MADE_GRANT,
        CheckOutcomeKind.NEEDS_YES_WITH_APPROVAL,
    }
)

#: The levels, least first.
_LEVELS: Final = tuple(sorted(Sureness, key=lambda level: level.rank))


class SayCheckMode(StrEnum):
    """Whether ADR-0397's check decides or only counts (§7:1).

    A value the authorizer's construction fixes, set by the composition root, and read from
    no ``Settings`` field and no running act. Closed, **added to and never renamed**.
    """

    COUNT = "count"
    """Every call, message, read and offer runs as built; each call or round's own message
    whose worked-out outcome differs from the built one writes an event (§7:2, §7:3)."""
    DECIDE = "decide"
    """§2 to §6 decide (§7:6). The authorizer's construction refuses it until the switch;
    its deciding arm is built behind it, and no composed hub holds it."""


class BuiltOutcome(StrEnum):
    """What the built check makes of a call or a message, as §7:3's event names it.

    For a call, the built check's decision (ADR-0379 §3:3); for a ``send_text`` call, whether
    it is sent on the check, one needing a yes not being sent; for a round's own message,
    which the built check does not reach, allowed.
    """

    ALLOWED = "allowed"
    NEEDS_A_YES = "needs_a_yes"
    NOT_DONE = "not_done"


class WorkedOutcome(StrEnum):
    """What §2 and §6 would make of a call or a message (§7:3's worked-out outcome)."""

    ALLOWED = "allowed"
    """Allowed for everyone the check runs for."""
    FIRST_CARD_ON_THE_LEVEL = "first_card_on_the_level"
    """A run for one whose authority the work carries falls short (§2:5, §3)."""
    FIRST_CARD_ON_ANOTHER = "first_card_on_another"
    """A run for another in the say is not done or needs a yes (§2:5, §3)."""
    FIRST_CARD_ON_BOTH = "first_card_on_both"
    """Both grounds hold: still one first card (ADR-0392 §2:3)."""
    SECOND_CARD = "second_card"
    """A grant that asks applies for one whose authority the work carries (§2:5)."""
    NOT_DONE = "not_done"
    """A limit or no grant covers it for one whose authority the work carries; or a card
    a round's own message or ``request_approval`` would need, which is never asked (§3:6)."""
    NOT_DONE_NO_ONE_TO_ASK = "not_done_no_one_to_ask"
    """It needs a card, and the work is no person's, carries no person's authority, or
    needs the yes of someone it is not for (§3:1, §3:7, ADR-0368 §7:4)."""

    @property
    def built_as(self) -> BuiltOutcome:
        """The built outcome's word it is compared by: a card needs a yes."""
        if self is WorkedOutcome.ALLOWED:
            return BuiltOutcome.ALLOWED
        if self in _NOT_DONE:
            return BuiltOutcome.NOT_DONE
        return BuiltOutcome.NEEDS_A_YES


_NOT_DONE: Final = frozenset({WorkedOutcome.NOT_DONE, WorkedOutcome.NOT_DONE_NO_ONE_TO_ASK})
_FIRST_CARDS: Final = frozenset(
    {
        WorkedOutcome.FIRST_CARD_ON_THE_LEVEL,
        WorkedOutcome.FIRST_CARD_ON_ANOTHER,
        WorkedOutcome.FIRST_CARD_ON_BOTH,
    }
)
_CARDS: Final = _FIRST_CARDS | {WorkedOutcome.SECOND_CARD}


class AlsoNeeded(StrEnum):
    """Whether the mark's yes or a rule's yes is also needed of it (§7:3's last field)."""

    NEITHER = "neither"
    MARK = "mark"
    """The check of a send has it beyond the work's mark (ADR-0396 §4:4)."""
    RULE = "rule"
    """A rule needs approval of its every call (ADR-0364 §7:5)."""
    BOTH = "both"

    @classmethod
    def of(cls, *, mark: bool, rule: bool) -> AlsoNeeded:
        """The value for whether the mark's yes and a rule's yes are needed."""
        if mark and rule:
            return cls.BOTH
        if mark:
            return cls.MARK
        return cls.RULE if rule else cls.NEITHER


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
    if senders_level(trigger.senders) is None:
        return WouldCarry()
    carried = _authored(trigger.senders, trigger.parties)
    for one in joined:
        if senders_level(one.senders) is None:
            continue
        if _authored(one.senders, (each.party for each in one.messages)) != carried:
            carried = WouldCarry()
    return carried


@dataclass(frozen=True, slots=True)
class SayCheckFacts:
    """What the worked-out check reads once for a round (§2:1).

    Attributes:
        say: The work's say, as the activation's state holds it (ADR-0395 §5:1).
        level: The work's level of context, as the state holds it.
        sureness: The work's sureness when it started, or ``None`` with no facts.
        carries: Whose authority the work would carry (:func:`would_carry`).
        lines: The standing lines this round's offer was narrowed by, read by planning,
            which the count reads where the round's own check reads none: it reads no
            line of its own (§7:2). ``None`` where none were read. A limit of the count
            (#3872): a line made or removed between planning's read and authorizing is not
            seen by the count of a round whose own check reads no line.
    """

    say: SayField
    level: LevelField
    sureness: Sureness | None
    carries: WouldCarry
    lines: tuple[PermissionLine, ...] | None = None

    @property
    def context_level(self) -> Sureness:
        """The level the check would run at: the level of context, a level always.

        A level that lowers nothing is held only by a work with no facts, which carries no
        authority, so its sureness or none stands in for it.
        """
        if isinstance(self.level, Sureness):
            return self.level
        return Sureness.NONE if self.sureness is None else self.sureness

    def detached(self) -> SayCheckFacts:
        """A copy, revalidated, so nothing a caller still holds is read."""
        say = self.say
        return SayCheckFacts(
            say=ADDS_NO_ONE if say is ADDS_NO_ONE else Say.model_validate(say.model_dump()),
            level=LOWERS_NOTHING if self.level is LOWERS_NOTHING else Sureness(self.level),
            sureness=None if self.sureness is None else Sureness(self.sureness),
            carries=WouldCarry(
                persons=tuple(str(one) for one in self.carries.persons),
                unidentified=bool(self.carries.unidentified),
            ),
            lines=None
            if self.lines is None
            else tuple(PermissionLine.model_validate(one.model_dump()) for one in self.lines),
        )


def say_check_facts(
    state: ActivationState, lines: tuple[PermissionLine, ...] | None = None
) -> SayCheckFacts:
    """What a round's worked-out check reads, from the activation's state as it stands.

    Whose authority it would carry is read from the facts the switch would decide by
    (:attr:`~ai_assistant.orchestration.activation_state.ActivationState.worked_out_facts`):
    a tap's outcome's work's from its tap's, its tapper's at the level the tap came by,
    before they decide (ADR-0402 §1:2, §2:2).

    Args:
        state: The activation's state when authorizing takes the round.
        lines: The standing lines planning read for the round, or ``None``.

    Returns:
        Its say, level of context and sureness, and whose authority it would carry.
    """
    fold = state.said_fold
    return SayCheckFacts(
        say=fold.say,
        level=fold.level,
        sureness=state.sureness,
        carries=would_carry(state.worked_out_facts, state.trigger, state.joined),
        lines=lines,
    )


@dataclass(frozen=True, slots=True)
class SayRun:
    """One the worked-out check runs for, and whether the work carries their authority.

    Attributes:
        checked_for: Whom it runs for, at what level.
        carried: Whether it is one whose authority the work would carry; ``False`` for
            another its say names, or the stranger it holds.
    """

    checked_for: CheckedFor
    carried: bool


def runs_for(facts: SayCheckFacts, *, reply: bool) -> tuple[SayRun, ...]:
    """Whom the check would run for (§2:2, §2:4, §6:5), at the level of the work's context.

    Each person whose authority the work would carry, and a member of anyone where it would
    carry an unidentified sender's; then each other person its say names, and a member of
    anyone where its say holds a stranger and none is run for already. A work that would
    carry no one's authority runs for no one, and a reply in it for a member of anyone at
    none.

    Args:
        facts: What the round reads.
        reply: Whether the call or message is a reply.

    Returns:
        The runs, in that order, no one twice; at least one.
    """
    carries = facts.carries
    if carries.carries_none:
        return (SayRun(CheckedFor.anyone() if reply else CheckedFor.no_one(), carried=True),)
    level = facts.context_level
    runs = [SayRun(CheckedFor.for_person(one, level), carried=True) for one in carries.persons]
    if carries.unidentified:
        runs.append(SayRun(CheckedFor.anyone(level), carried=True))
    say = facts.say
    if isinstance(say, Say):
        runs.extend(
            SayRun(CheckedFor.for_person(one, level), carried=False)
            for one in say.people
            if one not in carries.persons
        )
        if say.stranger and not carries.unidentified:
            runs.append(SayRun(CheckedFor.anyone(level), carried=False))
    return tuple(runs)


def reply_bar(place: str | None) -> Sureness | None:
    """The bar of the reply line the kind of ``place`` declares, or ``None`` for none (§6:1).

    Args:
        place: The place a reply goes into, as an effect record names it.

    Returns:
        Its kind's reply bar; ``None`` where its kind declares none, or it names no place.
    """
    kind = None if place is None else connection_kind(place)
    return None if kind is None else kind.reply_bar


def with_reply_line(outcome: CheckOutcome, *, bar: Sureness, level: Sureness) -> CheckOutcome:
    """``outcome`` with a reply line covering the call weighed beside its lines (§6:2, §6:3).

    The reply line is a default line to anyone that allows at ``bar``, weighed as ADR-0379
    §2 weighs one: a limit still decides (§2:2); an outcome that already allows stands, a
    made grant still named (§2:3); otherwise, where the reply line applies at ``level``, it
    allows on no line; and where it does not, it is a covering grant that falls short, so
    no grant becomes a shortfall at its bar and a shortfall's bar is the least of the two
    (§2:5). It covers a member of anyone and every person alike, and never no one.

    Args:
        outcome: The check's outcome over the standing lines and the tool's default line.
        bar: The reply line's bar.
        level: The level the check runs at.

    Returns:
        The outcome with the reply line weighed.
    """
    kind = outcome.kind
    if kind is CheckOutcomeKind.NOT_DONE_LIMIT or outcome.allows:
        return outcome
    if level >= bar:
        return CheckOutcome(kind=CheckOutcomeKind.ALLOWED_ON_NO_LINE)
    if kind is CheckOutcomeKind.NEEDS_YES_WITH_APPROVAL:
        return outcome
    least = bar if outcome.bar is None else min(outcome.bar, bar)
    return CheckOutcome(kind=CheckOutcomeKind.NEEDS_YES_SHORTFALL, bar=max(least, Sureness.WEAK))


def _outcome(  # noqa: PLR0913 — the lines, the call, and whom and how it is checked
    lines: Sequence[PermissionLine],
    tool: ToolDefinition,
    *,
    thing: str | None,
    checked_for: CheckedFor,
    met: str | None,
    bar: Sureness | None,
) -> CheckOutcome:
    """One run's outcome, the reply line weighed where the call is a reply under one."""
    made = check_call(lines, tool, thing=thing, checked_for=checked_for, met=met)
    if bar is None or checked_for.kind is CheckedForKind.NO_ONE:
        return made
    return with_reply_line(made, bar=bar, level=checked_for.level)


@dataclass(frozen=True, slots=True)
class WorkedOut:
    """What §2 and §6 would make of one call or message.

    Attributes:
        outcome: The worked-out outcome.
        runs: Each run's outcome, in :func:`runs_for`'s order.
        bar: For a first card, the level a tap must reach (§3:2); ``None`` otherwise.
        rests_on: The made grant a ruling would name, only where the check ran for one
            alone and it allowed resting on one (§2:6); ``None`` otherwise.
        refused: For a call not done by §2:5's first limb, what refused it for one whose
            authority the work carries: a limit before no grant (ADR-0367 §4:2), which the
            authorizer says why by when the check decides; ``None`` otherwise, a card no
            one can ask about included.
    """

    outcome: WorkedOutcome
    runs: tuple[CheckRun, ...]
    bar: Sureness | None = None
    rests_on: str | None = None
    refused: CheckOutcomeKind | None = None


#: §2:5's first limb, the outcomes that leave a call not done for one whose authority the
#: work carries, in the order a refusal names them: a limit, then no grant.
_REFUSING: Final = (CheckOutcomeKind.NOT_DONE_LIMIT, CheckOutcomeKind.NOT_DONE_NO_GRANT)


def _joined(made: Sequence[tuple[SayRun, CheckOutcome]]) -> WorkedOutcome:
    """§2:5's join of the runs, in its order, the first that applies deciding."""
    carried = [outcome.kind for run, outcome in made if run.carried]
    if set(_REFUSING) & set(carried):
        return WorkedOutcome.NOT_DONE
    on_the_level = CheckOutcomeKind.NEEDS_YES_SHORTFALL in carried
    on_another = any(not outcome.allows for run, outcome in made if not run.carried)
    if on_the_level and on_another:
        return WorkedOutcome.FIRST_CARD_ON_BOTH
    if on_the_level:
        return WorkedOutcome.FIRST_CARD_ON_THE_LEVEL
    if on_another:
        return WorkedOutcome.FIRST_CARD_ON_ANOTHER
    if CheckOutcomeKind.NEEDS_YES_WITH_APPROVAL in carried:
        return WorkedOutcome.SECOND_CARD
    return WorkedOutcome.ALLOWED


def worked_out(  # noqa: PLR0913 — the lines, the call, what the round reads, and who may be asked
    lines: Sequence[PermissionLine],
    tool: ToolDefinition,
    *,
    facts: SayCheckFacts,
    thing: str | None,
    met: str | None,
    reply: bool = False,
    place: str | None = None,
    person: str | None,
    askable: bool = True,
) -> WorkedOut:
    """What §2, §3 and §6 would make of one call or message, from the lines the check read.

    Args:
        lines: The standing made lines, as the built check read them.
        tool: The call's declaration; ``send_text``'s for a round's own message (§6:4).
        facts: What the round reads (§2:1).
        thing: The call's thing, as ADR-0376 §2:3 derives it.
        met: The one connection a grant's condition is met for, as the built check has it.
        reply: Whether it is a reply (§6:1, §6:6).
        place: For a reply, the place it goes into, whose kind's reply line covers it.
        person: The person whose work it is, or ``None`` (ADR-0368 §9:5).
        askable: Whether a card can ask about it: never for a round's own message (§3:6) or
            ``request_approval`` (§5:4).

    Returns:
        The worked-out outcome, its runs, the first card's bar and the grant it rests on.
    """
    bar = reply_bar(place) if reply else None
    made = [
        (
            run,
            _outcome(lines, tool, thing=thing, checked_for=run.checked_for, met=met, bar=bar),
        )
        for run in runs_for(facts, reply=reply)
    ]
    outcome = _joined(made)
    carried = {one.kind for run, one in made if run.carried}
    refused = next((kind for kind in _REFUSING if kind in carried), None)
    asked = person if person is not None and facts.carries == WouldCarry((person,)) else None
    if outcome in _CARDS and asked is None:
        outcome = WorkedOutcome.NOT_DONE_NO_ONE_TO_ASK
    elif outcome in _CARDS and not askable:
        outcome = WorkedOutcome.NOT_DONE
    first_bar = None
    if outcome in _FIRST_CARDS and asked is not None:
        first_bar = _first_card_bar(lines, tool, thing=thing, met=met, person=asked, bar=bar)
    runs = tuple(CheckRun(checked_for=run.checked_for, outcome=one) for run, one in made)
    only = runs[0].outcome if len(runs) == 1 else None
    rests_on = (
        only.line
        if only is not None
        and only.kind is CheckOutcomeKind.ALLOWED_ON_MADE_GRANT
        and outcome is WorkedOutcome.ALLOWED
        else None
    )
    return WorkedOut(
        outcome=outcome,
        runs=runs,
        bar=first_bar,
        rests_on=rests_on,
        refused=refused if outcome is WorkedOutcome.NOT_DONE else None,
    )


def _first_card_bar(  # noqa: PLR0913 — the lines, the call, and whom it asks
    lines: Sequence[PermissionLine],
    tool: ToolDefinition,
    *,
    thing: str | None,
    met: str | None,
    person: str,
    bar: Sureness | None,
) -> Sureness:
    """The first card's bar (§3:2): the least level at which a covering grant applies.

    For the person the card asks, whichever ground asked it, never below weak (ADR-0379
    §2:5's note); weak where no grant covers the call for them at any level.
    """
    for level in _LEVELS:
        found = _outcome(
            lines,
            tool,
            thing=thing,
            checked_for=CheckedFor.for_person(person, level),
            met=met,
            bar=bar,
        )
        if found.kind in _A_GRANT_APPLIES:
            return max(level, Sureness.WEAK)
    return Sureness.WEAK


def second_card_settled(worked: WorkedOut, *, person: str | None, holder: str | None) -> WorkedOut:
    """A second card, settled by whose yes it needs (§3:7, ADR-0381 §5:2, §6).

    It goes to the person whose work it is where the call's thing is theirs, or the call has
    no thing; where its thing is no one's or someone else's, it stays not done, no one asked,
    as the built check has it.

    Args:
        worked: The worked-out outcome.
        person: The person whose work it is.
        holder: Whose the call's thing is, read from its record, or the person for a call
            with no thing; ``None`` where it is no one's.

    Returns:
        ``worked``, settled; unchanged unless it is a second card.
    """
    if worked.outcome is not WorkedOutcome.SECOND_CARD or (holder is not None and holder == person):
        return worked
    return WorkedOut(
        outcome=WorkedOutcome.NOT_DONE_NO_ONE_TO_ASK,
        runs=worked.runs,
        bar=worked.bar,
        rests_on=worked.rests_on,
    )


def _level_code(level: Sureness | None) -> str:
    """A level's code, ``unset`` for none."""
    return "unset" if level is None else level.value


def counted(  # noqa: PLR0913 — §7:3's fields, each its own keyword
    *,
    sight: Sight,
    tool: str | None,
    into_input_place: bool,
    facts: SayCheckFacts,
    built: BuiltOutcome,
    worked: WorkedOutcome,
    also: AlsoNeeded,
) -> None:
    """Write §7:3's one event, in codes and levels alone (§7:5).

    Whether it is a reply, and its level of context, are under keys the hub log's redaction
    and its own ``level`` leave alone. No text, no person's words and no identifier, a
    place's included, and to the hub's log alone: no store, trace, record or surface.

    Args:
        sight: The work's sight, whose kind and bounds are coded.
        tool: The call's capability, a declared name, or ``None``.
        into_input_place: Whether it is a reply (§6:1, §6:6).
        facts: What the round read.
        built: The built outcome.
        worked: The worked-out one, which differs from it.
        also: Whether the mark's yes or a rule's yes is also needed.
    """
    _log.info(
        SAY_CHECK_COUNTED,
        stage="authorizing",
        reader=sight.reader.value,
        bounds=list(sight.codes),
        tool=tool,
        into_input_place=into_input_place,
        say=say_kind(facts.say),
        sureness=_level_code(facts.sureness),
        context_level=facts.context_level.value,
        built=built.value,
        worked_out=worked.value,
        also_needs_yes=also.value,
    )


# --- §7:4: the sight a stranger in the say would have capped ----------------------------


@dataclass(frozen=True, slots=True)
class CappedSight:
    """Where a work's say came to hold a stranger, and what it read after (§7:4).

    Attributes:
        came: The first step at which its say came to hold the stranger: its start, a
            run, a join or a relay mark.
        reads: How many reads its stages made after it, by store: each bind of a store
            to its sight to read (the coordinator's ruling on #3874), as pairs of a
            store's code and its count, every store of :data:`~ai_assistant.
            orchestration.bound_stores.READ_STORES` named in its order.
        shown: How many records its runs were put in front of after it, by kind of
            record, as pairs of a kind's code and its count, every kind the caller names
            in its order: what a capped sight would have kept
            back from its models, beside the reads.
    """

    came: SaidCame
    reads: tuple[tuple[str, int], ...]
    shown: tuple[tuple[str, int], ...]


def _holds_anyone(sight: Sight) -> bool:
    """Whether ``sight`` holds an anyone bound (ADR-0383 §6:2)."""
    return any(one.kind is SightBoundKind.ANYONE for one in sight.bounds)


def _first_stranger(steps: Iterable[PlacedSaidStep]) -> PlacedSaidStep | None:
    """The first of ``steps``, in order, after which their say held a stranger."""
    say: SayField = ADDS_NO_ONE
    for placed in steps:
        say = say_field_of((say, placed.step.said.say))
        if isinstance(say, Say) and say.stranger:
            return placed
    return None


@dataclass(frozen=True, slots=True)
class _After:
    """The first step at which a work's say held a stranger, and from where reads followed it.

    Attributes:
        came: Where that step came.
        first: How many runs were kept when the first pass's step came, so its reads and
            runs from there count; ``None`` where the first pass's say held no stranger.
            With no re-run, the work's one pass.
        second: The same for the second pass, never before its re-run; ``None`` with no
            re-run, or where its say held no stranger.
        rerun: How many runs were kept when the re-run began; ``None`` with no re-run.
    """

    came: SaidCame
    first: int | None
    second: int | None
    rerun: int | None

    def read(self, at: int, *, second: bool) -> bool:
        """Whether a read noted with ``at`` runs kept, in the second pass or not, follows."""
        since = self.second if second else self.first
        return since is not None and at >= since

    def run(self, index: int) -> bool:
        """Whether the run kept at ``index`` follows."""
        second = self.rerun is not None and index >= self.rerun
        since = self.second if second else self.first
        return since is not None and index >= since


def _after(state: ActivationState) -> _After | None:
    """The first step at which the work's say held a stranger, and the reads that followed.

    With no re-run, from that step on. Where the work re-ran (ADR-0397 §4:6, its sight made
    again from the say its second pass counts), the first pass's reads after its own step,
    looked for over every run it kept, up to the re-run; and the second pass's after its
    step, in the say :meth:`~ai_assistant.orchestration.activation_state.ActivationState.
    said_steps` takes, which holds every join and relay mark, from the re-run on.
    """
    now = _first_stranger(state.placed_said_steps())
    if state.rerun_replaced is None:
        return None if now is None else _After(now.came, now.reads_from, None, None)
    rerun = len(state.run_blocks) - len(state.counted_runs)
    first = _first_stranger(
        takewhile(lambda one: not one.rerun_began, state.placed_said_steps(every_run=True))
    )
    step = first if first is not None else now
    if step is None:
        return None
    return _After(
        came=step.came,
        first=None if first is None else first.reads_from,
        second=None if now is None else max(now.reads_from, rerun),
        rerun=rerun,
    )


def capped_sight(state: ActivationState, *, kinds: Sequence[str]) -> CappedSight | None:
    """What §4:1's anyone bound would have capped of a work, from what its state kept.

    Where the work's say came to hold a stranger while its sight held no anyone bound,
    the first step at which it did (:meth:`~ai_assistant.orchestration.activation_state.
    ActivationState.placed_said_steps`), and after it, how many reads its stages made, by
    store, and how many records its runs were shown, by kind of record. A read is a bind
    of a store to the work's sight, noted with how many runs were kept by then
    (:attr:`~ai_assistant.orchestration.activation_state.ActivationState.bound_reads`):
    one noted with as many runs kept as a join or a relay mark came at counts as after
    it, and one noted before a re-run began as the first pass's. A run's blocks are what
    its rendering put in front of its model, each record once in each run, a later round
    holding only what its rendering added; a digest's count, and a work's own inputs are
    no read (ADR-0383 §7:9). Where the work re-ran, each pass is counted from its own
    step (:func:`_after`). Nothing is read here but the state.

    Args:
        state: The work's activation state, as its episode freezes.
        kinds: Every kind of record the shown counts name, in order.

    Returns:
        The step and the counts; ``None`` where its say never held a stranger, or its
        sight is none or holds an anyone bound already.
    """
    sight = state.sight
    if sight is None or _holds_anyone(sight):
        return None
    after = _after(state)
    if after is None:
        return None
    read = Counter(
        store for at, store, second in state.bound_reads if after.read(at, second=second)
    )
    shown = Counter(
        block.kind.value
        for index, run in enumerate(state.run_blocks)
        if after.run(index)
        for block in run.blocks
    )
    return CappedSight(
        came=after.came,
        reads=tuple((store, read.get(store, 0)) for store in READ_STORES),
        shown=tuple((kind, shown.get(kind, 0)) for kind in kinds),
    )


def capped_sight_counted(state: ActivationState, *, kinds: Sequence[str]) -> None:
    """Write §7:4's first event as a work's episode freezes, where :func:`capped_sight` finds one.

    The work's kind and bounds as ADR-0383 §11:2 codes them, its say's kind, the step's
    code (``start``, ``run``, ``join``, ``relay``), the reads after it by store and the
    records shown after it by kind of record, each as pairs of a code and its count: the
    hub log's redaction masks every value under a key naming a message or a memory, so a
    store or a kind is carried as a value (§7:5). No text, no person's words and no
    identifier, and to the hub's log alone. A fault is logged under a fixed event name and
    changes nothing: the freeze it sits beside is confirmed already.

    Args:
        state: The work's activation state, as its episode freezes.
        kinds: Every kind of record the shown counts name, in order: the caller's, as
            ``said_frozen`` names its kinds, since the module that defines them imports
            this one.
    """
    try:
        capped = capped_sight(state, kinds=kinds)
        sight = state.sight
        if capped is None or sight is None:
            return
        _log.info(
            CAPPED_SIGHT_COUNTED,
            stage="capture",
            reader=sight.reader.value,
            bounds=list(sight.codes),
            say=say_kind(state.said_fold.say),
            step=capped.came.value,
            reads_after=capped.reads,
            shown_after=capped.shown,
        )
    except Exception:  # the count is read beside the freeze, never in its place
        _log.warning("capped_sight_unrun", stage="capture", reason="defect")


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
        weigh: The built weighing of what a work's authority could use, over the lines,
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
    with no activation state, or where the lines could not be read (``weigh`` is
    ``None``), so the built check would not run. Synchronous, and reading nothing of its
    own, so it cannot stall the round; a fault is logged under a fixed event name and
    changes nothing built.

    Args:
        state: The work's activation state, or ``None`` for a pass no channel admitted.
        built: The built set, by name, which planning keeps for the work.
        met: The one connection a grant's condition is met for, as the built subject has it.
        weigh: The built weighing, for a subject handed it, over what the built offer was
            weighed by; ``None`` where the lines could not be read.
    """
    try:
        if state is None or weigh is None:
            return
        carries = would_carry(state.worked_out_facts, state.trigger, state.joined)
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
