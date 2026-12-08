"""The authorizing stage: every call of a round checked by rule (ADR-0306 §4).

One orchestration-local phase module (ADR-0309 §2:2), of the kind
:class:`~ai_assistant.orchestration.acting.ActingStage` is. It is named ``authorizer``
and not ``authorizing``, which is the retiring old path's module (ADR-0312 §3, ADR-0309
§5:3). It holds injected seams onto the tool registry, the permission policy, the audit
trail, the story store, the memory store and the egress binder, and it is **not a
Protocol**. It calls no model and runs nothing: each :meth:`AuthorizingStage.
authorize` is one controller step over one recorded planning round (ADR-0309 §3:2), and
what it hands on is the decision acting and planning's next round read.

**Selection first** (§4:10, ADR-0144). Each call names a capability. The registry's
tools for it must all declare alike (ADR-0306 §2:7), the hub fills the arguments the
declaration names ``system_supplied`` (ADR-0254 §3), the fit filter drops the tools the
arguments do not satisfy (ADR-0145 §2), and the least severe tool is selected. A call
that cannot be bound to exactly one tool is not done, with its reason, and no ruling is
sought.

**Then the checks, in order** (§4:1). The policy, ``ActionPolicy`` (§4:11). Then the
outside-content stand-in (§4:4 to §4:6). Then, for a candidate or a person model's call,
its rule below. A call runs only where every check that applies allows it. A deny is
*not done* with the reason (§4:9); a confirm, or a stand-in send to the user, is *needs
you* (§4:8). Nothing parks and nothing resumes. The round's message is checked by its
place alone (§4:7), and so is each ``text`` call, which is the round's message in the form
of a call (ADR-0356 §7:7): never by the policy or the outside-content rule.

**Recorded and read back before anything runs** (§4:10, ADR-0037 §2 to §3). Every
ruling is bound to its request, appended to the trail, and read back; a trail that hands
back anything other than what was written raises. A call to a capability whose calls get
an effect record carries, on its decision, the id of the record acting will claim it
under, minted before the ruling (ADR-0306 §5:8, §6's ``PermissionDecision.effect``).

**The stand-in** is the built lineage rule. :func:`read_outside_content` computes, over
the activation's whole record, whether it has read outside content, and the fact reaches
the policy as ``planned_with_external_content`` on the call's egress binding, where the
policy applies ADR-0181 §5:2 with ADR-0247 §3's exception. A call that leaves the hub with
no binding to carry the fact gets the rule here, with no exception: it needs the user.

**The duplicate backstop's match is collected once, here** (§5:10, §6:3). Where an
allowed call's capability is not safe to repeat, the activations of the episodes in this
activation's stories are read from the story store as they stand now, and handed on.

**A candidate** (ADR-0329 §5). A ``remember`` call records a candidate and passes no
``MemoryPolicy`` (§5:6): the observer's writes do. Authorizing rules by rule, with no
model, that one with *confirm* set needs you (§5:2), and under a ticket it runs as any
approved call does, the policy's recorded allow its deciding decision (§5:3). A candidate
it cannot read is not done. ADR-0328 §13's interim, under which remembering passed
``MemoryPolicy`` here, is retired with the composition root's switch.

**An email** (ADR-0357 §2:5-§2:10). Its tool's own checks run before it is ruled on: a
recipient that is not an address comes back saying an address is needed, since no
ADR-0148 §5:2 source resolves a person to one in this build; an attachment comes back;
and an email from the assistant's address comes back, since none is connected. One from
the user's address needs their yes, by rule, beside the policy's allow, which stays the
deciding decision, so it never runs without their yes to that exact email (§2:10).

**The person model's calls** (ADR-0338 §8:5). Every ``set_profile``, ``pin`` and
``unpin`` call needs the person's yes, by rule and with no model: a source of *needs you*
beside the policy's confirm, the stand-in's and a candidate's *confirm*, with the
policy's recorded allow as the deciding decision (ADR-0321 §4:17). Under a ticket it runs
as any approved call does (ADR-0361 §5:4); a deny still refuses it, and the policy's
confirm still asks.

**The check decides, first** (ADR-0367 §4:5, ADR-0379 §3), **read of rows** from
ADR-0418's lane R (§10:2). Once a call is bound it is sorted into one of the kinds its
declaration names (§4:5, :mod:`~ai_assistant.orchestration.call_kinds`); a call the sorting
cannot read, or sorts into a kind its declaration does not name, is a **broken call**, not
done as a call its tool's own checks stop, before any table is read or any ruling sought
(ADR-0423 §3:2, §3:3, ADR-0364 §6:2). Before the policy, the check of
:mod:`~ai_assistant.orchestration.permission_check` reads the call's kind's rows, the kinds'
tables read from the table store for each call's check, so a row changed while a round is
authorized bears on its later calls, for whom the round is handed (``check_for``, ADR-0368
§7), or, for a ticket's call, for its tapper at ``confirmed``, the tap having arrived at
``normal`` or above (§6:9, §10:2). Its outcome rides on the call's verdict, whole (ADR-0379
§3:2), and is turned into what ADR-0379 §3:3's table rules, and nothing else:

- *allowed*: on to the other checks, in their order, unchanged; resting on a speaker's own
  row, the request carries that row (``ActionRequest.rests_on``), which the policy names in
  its ruling (ADR-0418 §6:15);
- *not done*, no row read: not done, with its reason, asking no one, the policy never
  asked;
- *needs a yes*, short of a row's threshold: the call needs the person, as a confirm does
  (ADR-0361 §2:4); in a work that is no person's it is not done (ADR-0368 §7:4). A policy's
  deny still refuses such a call.

A check that could not run decides too: tables that cannot be read and a check that raises
each leave the call not done, recorded as such (ADR-0379 §3:2). The call a
``request_approval`` asks about is checked as a call made would be, and is asked about only
where it needs a yes, or is allowed. ``request_approval`` itself names no kind and is never
checked on its own kinds (ADR-0418 §4:2, §4:3). A ``text`` call is sorted by its target
place (§4:8) and checked as every call is, and is sent only where the check allows it; one
that needs a yes runs nothing and comes back needing the person, as any call does, and is
asked about through ``request_approval`` (ADR-0408 §2:1), where its place is one a card can
name (§3:6). The round's own message is never asked about. A stage handed no table store
checks nothing, so the composition root always hands it one. Every reason is code's own
and names no row and no threshold (ADR-0367 §3:7). The register of calls that always need
approval, and *confirm* read as asking, retired (ADR-0418 §6:20): every email and each of
the person model's calls starts with its kind's default row at ``confirmed``.

**The check of a send runs last** (ADR-0396 §4:1), after every other check and the place,
and reaches only a send no other check leaves not done: an email, through a connection
whose kind reaches the addresses a call names, a ``text`` call, the round's own message,
and a ``request_approval``'s card (§2:1, :mod:`~ai_assistant.orchestration.send_check`). It
reads the send's audience, handed in with the round for a message and its card, and read
from an email's recipients (§3), and the mark the work carries, handed in with the round as
``check_for`` is, or, where it carries none, the home's people of the records it writes
(§4:2). Whether it decides is fixed at construction (§9:1). **Counting**, nothing it finds
changes any verdict, and each send it would not pass writes one ``send_check_counted``
event in codes alone; a call under a ticket writes none (§9:2, §9:3). **Deciding**, a send
beyond the mark needs the person's yes, under the first check's reason where another
needs one (§4:4); one whose work's person is outside the mark, or in a work that is no
person's, is not done (§4:5); a ``text`` call beyond the mark needs the person's yes as a
call does, and the round's own message beyond it is not sent, never asked about (§4:8,
ADR-0408 §2:1); a ticket passes the mark where its person answered it (§4:7); and a card the line's
chat would show beyond the mark, not asking for the mark's yes, is held off the line, its
request on the panel alone (§5:3).

**ADR-0397's check is worked out beside the built one, and counted** (§7:1 to §7:3,
:mod:`~ai_assistant.orchestration.say_check`): for each call the check reaches outside a
ticket, each ``text`` call and the round's own message, from what the round is handed
(§2:1), and one ``say_check_counted`` event is written where it differs. It changes no
verdict, and a fault in it is logged and passed over.

**The stand-in's two rules are counted** (ADR-0398 §6:4, §6:5,
:mod:`~ai_assistant.orchestration.stand_in_count`): each call the stand-in's hold holds, or
whose recorded ruling the lineage floor confirms (its binding carrying the fact), writes one
``stand_in_counted`` event, from the outcome the count above worked out for that same call,
which ``_say_counted`` hands back for it. It changes no verdict, ruling or record, and a fault
in it is logged and passed over.

**Where ADR-0397's mode decides** (§7:6), read once for each round, its check takes the
built check's place outside a ticket. Every call, ``request_approval``'s own and the call
it asks about included, is checked once for each one §2:2 names, each voice at its own
strength (ADR-0407 §3:2, §3:3): each person at the level of the work's context the round is
handed once (§2:1), anyone's voice at none; a work carrying an unidentified sender's
authority and no person's for anyone alone (ADR-0406 §4:1); and decided in §2:5's order:
not done, asking no one, for a limit or no grant for one whose authority the work carries;
the first card, needing the person, where one of them falls short or another in the say may
not make it; the second card, the holder's yes as built; allowed otherwise, naming the made
grant its run for anyone's voice rested on (ADR-0406 §4:3), or one only where it ran for one
alone (§2:6). A card in a work that is no person's, or one asked of
``request_approval`` or the round's own message, is not done, saying why (§3:1, §3:6,
§5:4); a ``send_text`` call that needs a yes needs the person (ADR-0408 §2:1). No
message stays outside the check: each ``text`` call and the round's own message is checked
as a ``send_text`` into its place, sorted into its kind (ADR-0418 §4:8; §6:3, §6:4, §6:6),
and so, in a person's work, is a text into a place that is that person's own, whatever
voices the work holds (ADR-0411 §2:3), the phases handing in which places are whose own
(``own_places``); then by its place and the check of a send as built. A ticket's call is
checked for its tapper as built (§2:1). A round handed nothing it reads, or a stage handed
no table store, fails closed: each call and message it checks is not done. The stand-in's
hold is gone, and no rule here reads whether the activation read outside content for a
call (ADR-0398 §2:3, §2:4), every call that leaves the hub being checked at the level of
its work's context or not done (§2:1, §2:2). Neither count is written (ADR-0397 §7:3,
ADR-0398 §6:4).

**A ticket's text** (ADR-0408 §5). A ``run_approved`` whose ticket holds a ``send_text``
reaches here as a ``text`` call naming its ticket, its words and place the request's, as
the phases filled them in. It is sent only where ADR-0361 §5:3's checks hold against the
request as the plan store holds it then, the message being that request's text into that
request's place (§5:2); where its place still stands as the phases read it, admitted for
that text alone whatever place list the work holds (§5:3-§5:5); where the check allows it
for its tapper alone, at the level the tap came by, as a ticket's call is checked, never
kept outside the check; and past the mark as a ticket's call is (§5:6, ADR-0396 §4:7). It
is never ruled by the policy, as no message is. Whatever fails, it is not sent, saying why,
and its ticket stays as it was (§5:2, §5:7).

**It logs stage and code-owned reason only**, never arguments or rulings' text (ADR-0275
§8).

**What it gives the diagnostic record** (ADR-0314 §4), through the sink the composition
root hands it where the record is on: once the round is checked, or the checking fails,
for each call the verdict of each check it reached and that check's reason, the
message's verdict, and whether the activation had read outside content, with each
ground of ADR-0306 §4:5 that held and the record it rests on, as
:func:`read_outside_content` gives them.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Final, cast
from uuid import uuid4

import structlog
from pydantic import BaseModel, ValidationError

from ai_assistant.core.clock import checked_clock
from ai_assistant.core.diagnostics import failure_body, write_diagnostic
from ai_assistant.core.errors import (
    AuditError,
    EgressBindingError,
    PlanningError,
    StoryStoreError,
)
from ai_assistant.core.types import (
    CHECK_NEEDS_A_YES,
    MAX_STORY_PAGE,
    ActionRequest,
    ActivationDigest,
    Approval,
    ApprovalEnd,
    ApprovalGiven,
    ApprovalRequestState,
    CallCheck,
    CallCheckKind,
    CapabilityEffect,
    CapabilityResult,
    CarriedProvenance,
    CheckedFor,
    CheckedForKind,
    CheckOutcomeKind,
    DiagnosticKind,
    DiagnosticSource,
    DigestOutcome,
    EgressBinding,
    EpisodicMemory,
    LabelKind,
    PeopleSet,
    PermissionDecision,
    PermissionOutcome,
    PermissionRuling,
    PlanningLabel,
    PlanningRound,
    ProposedCall,
    RequestedCall,
    SpanCoverage,
    StoryMember,
    StoryMemberKind,
    StoryNote,
    TapOnCard,
    ThingKey,
    ThingKind,
    TicketState,
    ToolCall,
    ToolOutcome,
    canonical_json_bytes,
    rests_on_recorded_external_content,
)
from ai_assistant.orchestration.approvals import (
    ALREADY_ON_A_CARD,
    CALL_ARGUMENT,
    NESTED_REPEAT_KEY,
    REQUEST_APPROVAL_CAPABILITY,
    AskedFrom,
    nested_call,
)
from ai_assistant.orchestration.call_kinds import (
    BROKEN,
    BROKEN_CALL,
    Broken,
    TextTarget,
    sorted_kind,
)
from ai_assistant.orchestration.message_tools import (
    BCC_ARGUMENT,
    CC_ARGUMENT,
    EMAIL_CAPABILITY,
    FROM_ARGUMENT,
    FROM_THE_PERSONS_ACCOUNT,
    TEXT_CALL,
    TEXT_CAPABILITY,
    TO_ARGUMENT,
    WORDS_ARGUMENT,
    exact_words,
    reworded,
    text_arguments,
)
from ai_assistant.orchestration.outside_content import from_outside, is_outside_episode
from ai_assistant.orchestration.permission_check import (
    CheckSubject,
    call_thing,
    checked,
    table_of,
)
from ai_assistant.orchestration.remembering import (
    EPISODE_ARGUMENT,
    OUTSIDE_CONTENT_ARGUMENT,
    REMEMBER_CAPABILITY,
    candidate_of,
)
from ai_assistant.orchestration.renames import Void, current_name, translated
from ai_assistant.orchestration.say_check import (
    AlsoNeeded,
    BuiltOutcome,
    SayCheckFacts,
    SayCheckMode,
    WorkedOutcome,
    second_card_settled,
    worked_out,
)
from ai_assistant.orchestration.say_check import counted as say_counted
from ai_assistant.orchestration.selection import (
    Preference,
    eligible_candidates,
    model_supplied_keys,
    select,
)
from ai_assistant.orchestration.send_check import (
    SendCheckMode,
    SendCheckOutcome,
    SendKind,
    card_outcome,
    counted,
    email_audience,
    reaches_named_addresses,
    send_outcome,
)
from ai_assistant.orchestration.stand_in_count import (
    AlsoAsks,
    HeldBy,
    asks_without_the_floor,
    hold_counted,
)
from ai_assistant.orchestration.stories import episode_address
from ai_assistant.orchestration.work_facts import tap_runs_for

if TYPE_CHECKING:
    from collections.abc import Callable, MutableMapping, Sequence

    from ai_assistant.core.protocols import (
        ActionPolicy,
        AuditTrail,
        DiagnosticSink,
        EgressBinder,
        IdentityStore,
        MemoryStore,
        PermissionTableStore,
        PlanStore,
        StoryStore,
        ThingRecordStore,
        ToolRegistry,
    )
    from ai_assistant.core.types import (
        ActivationEffect,
        ApprovalRequest,
        ApprovalTap,
        CallKind,
        FrozenJson,
        FrozenJsonMapping,
        KindTable,
        Sight,
        ToolDefinition,
    )
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores
    from ai_assistant.orchestration.say_check import WorkedOut

__all__ = [
    "AllowedCall",
    "AskedText",
    "AuthorizingStage",
    "CallToAuthorize",
    "CallVerdict",
    "MessageVerdict",
    "OutsideGround",
    "RoundAuthorization",
    "RoundMessage",
    "RoundToAuthorize",
    "Verdict",
    "WorkingRecord",
    "gets_effect_record",
    "read_outside_content",
    "shown_values",
    "values_digest",
]

_log = structlog.get_logger(__name__)

# Code-owned reasons, which planning's next round is shown (ADR-0306 §4:9).
_NO_TOOL: Final = "no tool satisfies this capability"
_DISAGREE: Final = "the tools satisfying this capability do not declare alike"
_HUB_FILLS: Final = "the call names an argument the hub fills"
_UNFILLABLE: Final = "the capability names an argument the hub cannot fill"
_UNCHECKABLE: Final = "the arguments could not be checked against the tool's schema"
_NO_FIT: Final = "the arguments fit no tool of this capability"
_TIED: Final = "more than one tool fits equally, and none is chosen"
_UNBINDABLE: Final = "the call could not be bound to where it would go"
_MALFORMED: Final = "the call's arguments do not make a request"
_DENIED: Final = "the permission policy denies this call"
_CONFIRM: Final = "the permission policy asks the user about this call"
_STAND_IN: Final = (
    "the call leaves the assistant, and this activation has read outside content, so it "
    "needs the user"
)
_UNCLAIMED_MEMORY: Final = "remembering is claimed under an effect record, and this is not"
#: ADR-0329 §5:2: a candidate whose wording planning asked the user to confirm.
_ELSEWHERE: Final = (
    "a message goes only into a connection this work was shown that takes a text message"
)
_NOT_AN_ACCOUNT: Final = (
    f"{FROM_ARGUMENT!r} names no email account you were shown: name one by its L label"
)
#: ADR-0350 §6:7: the reason a message of an activation the Task Scheduler started is
#: refused where it names no place on its place list.
_OFF_THE_LIST: Final = (
    "a message of work the Task Scheduler started goes only into the one connection it "
    "names by its L label, one marked suggested or the messaging line's chat"
)
#: ADR-0350 §5:9, §6:7: the reason such a message is refused where the place it names was
#: on the list as built for the round and is gone when authorizing checks it (#3448).
_GONE_SINCE: Final = (
    "the connection this message names is gone since it was shown: a conversation "
    "deleted, or the line disconnected, so no message goes into it"
)
_UNKNOWN_REPEAT: Final = (
    "a deliberate repeat of a call whose earlier outcome is unknown or not yet written "
    "needs the user's yes"
)

#: ADR-0361 §2:3: why ``request_approval``'s own decision allows it.
_RULED_BY_ITS_CALL: Final = (
    "request_approval is ruled by the call it asks about, whose own decision ruled it"
)
#: ADR-0361 §5:3: why a ticket's call runs nothing, in words planning reads.
_TICKET_NOT_HELD: Final = (
    "the ticket is not this work's: only the work holding the approval's input can use it"
)
_TICKET_UNREAD: Final = "the ticket could not be read from the hub's records, so nothing ran"
_TICKET_NOT_GRANTED: Final = "no ticket was granted: the person did not approve that request"
_TICKET_USED: Final = "the ticket is used: it runs its call once"
_TICKET_VOID: Final = "the ticket is void: the work that held it ended without running it"
_TICKET_EXPIRED: Final = "the ticket has expired: running the call takes a new request"
_TICKET_NOT_THE_CALL: Final = (
    "the call the ticket holds can no longer run as the person approved it"
)
#: ADR-0408 §5:3: a ticket's text whose request's place no longer stands as it runs.
_TICKET_PLACE_GONE: Final = (
    "the connection the ticket's text goes into is gone, disconnected or no longer takes a "
    "text message, so it is not sent"
)


def _held_by_this_rounds_requests(state: _Round) -> None:
    """A direct call this round's own request asks about waits on its card (§2:3, §2:8).

    The round's calls are ruled before any request of it is written, so a direct call
    identical to the call a ``request_approval`` of the same round asks about, in either
    order, is held back as already asked: planning narrowed it, and it runs only under
    the ticket a tap grants.
    """
    asked = [one.requested for one in state.allowed if one.requested is not None]
    if not asked:
        return
    held: set[str] = set()
    for one in state.allowed:
        if one.requested is not None or one.call.decision.approval is not None:
            continue
        request = one.call.request
        try:
            same = RequestedCall(
                tool=request.tool, values=request.parameters, binding=request.egress_binding
            )
        except ValidationError, ValueError:
            continue
        if any(each.same_call(same) for each in asked):
            held.add(str(one.call.decision.id))
    if not held:
        return
    state.allowed = [one for one in state.allowed if str(one.call.decision.id) not in held]
    state.verdicts = [
        replace(one, verdict=Verdict.NEEDS_YOU, reason=ALREADY_ON_A_CARD)
        if one.decision_id in held
        else one
        for one in state.verdicts
    ]


def _the_ticket_text(asked: RequestedCall, message: RoundMessage) -> bool:
    """Whether ``message`` is the text the request's call holds, into its place (§5:1).

    ADR-0408 §5:1, ADR-0361 §5:2: the call is a ``send_text`` under the very declaration
    its card showed, which every round still offers, and the message is its words as the
    wording step renders them, into the place the request records (§3:1, §3:5), as the
    phases filled them in. The ``L`` label in its values is read by no one.
    """
    if (
        str(asked.tool.capability) != TEXT_CAPABILITY
        or not _same_model(asked.tool, TEXT_CALL)
        or asked.place is None
        or asked.place != message.place
    ):
        return False
    checked = text_arguments(asked.values)
    if isinstance(checked, str):
        return False
    read = exact_words(checked.words)
    return not isinstance(read, str) and reworded(read) == message.text


def _not_asked(reason: str | None) -> str:
    """ADR-0361 §2:3: a nested call refused by the ruling is not to be asked about."""
    why = "" if reason is None else f" ({reason})"
    return f"not allowed{why}, so no request was written: do not ask the person about it"


class Verdict(StrEnum):
    """What authorizing made of one call (ADR-0306 §4:8 to §4:9)."""

    ALLOWED = "allowed"
    """Every check that applies allowed it; acting runs it."""

    NEEDS_YOU = "needs_you"
    """A confirm, the stand-in, or a memory ask: it cannot be done yet."""

    NOT_DONE = "not_done"
    """A deny, a memory reject, or a call no tool could be bound to: never run."""


# --- the check decides (ADR-0367 §4:5, ADR-0379 §3) --------------------------------------

#: ADR-0367 §4:2, §3:7: why the check leaves a call not done, in words naming no line.
_LIMITED: Final = "this call is not permitted: it is forbidden for whom this work acts for"
_NOT_GRANTED: Final = "this call is not permitted: nothing allows it for whom this work acts for"
#: ADR-0379 §3:2: a check that could not run is not done, failing closed.
_CHECK_UNREAD: Final = (
    "whether this call is permitted could not be checked: the permissions could not be "
    "read, so it is not done"
)
_CHECK_FAILED: Final = "whether this call is permitted could not be checked, so it is not done"
#: ADR-0368 §7:4: a call needing a yes, in a work that is no person's.
_NO_ONE_ASKED: Final = (
    "this call needs a person's yes, and this work is no person's, so no one is asked and "
    "it is not done"
)
#: ADR-0367 §5:3: a shortfall, which the person is asked about.
_NOT_SURE_ENOUGH: Final = "this call needs the person's yes: this work is not sure enough of them"
#: ADR-0367 §5:6, ADR-0381 §6: a grant that asks, which whoever the thing is asked about.
_THEIR_YES: Final = "this call needs the yes of whoever it acts through"
#: ADR-0381 §5:2: the thing it acts through has no record, so no one's yes is asked.
_NO_ONES_THING: Final = (
    "this call needs the yes of whoever the connection it acts through belongs to, and it "
    "belongs to no one, so no one is asked and it is not done"
)
#: A yes no one this work is for can give: it is not asked for (ADR-0367 §16's
#: "Approvals" change is not built).
_SOMEONE_ELSES: Final = (
    "this call needs the yes of someone this work is not for, who cannot be asked, so it "
    "is not done"
)
#: ADR-0361 §2:9: ``request_approval`` never needs the person itself.
_NOT_ASKABLE: Final = "asking for a yes is not permitted in this work"
#: The round's own message needing a yes: it is no call, and never asked about (ADR-0397
#: §3:6).
_MESSAGE_NOT_ASKED: Final = (
    "this message needs the person's yes, and a message is not asked about, so it is not sent"
)
#: ADR-0408 §3:6, §3:7: a ``send_text`` call needing a yes into a place no card can name
#: apart from every other place a text could go into, such as a hub chat conversation.
_TEXT_NOT_ASKED_THERE: Final = (
    "this message needs the person's yes, and a text into this connection cannot be asked "
    "about on a card, since a card cannot tell it apart from others of its kind, so it is "
    "not sent"
)
#: ADR-0408 §3:6, §3:7: a ``request_approval`` for such a text writes no request.
_REQUEST_NOT_ASKED_THERE: Final = (
    "a text into this connection cannot be asked about on a card, since a card cannot tell "
    "it apart from others of its kind, so no request was written"
)
#: ADR-0367 §5:4, §5:5: a ticket whose tap fell short of what its call needs.
_TAPPED_SHORT: Final = (
    "the yes that approved this call was given less surely than this call needs, so it is not done"
)
#: ADR-0367 §5:6: a ticket whose tap is not the yes its call needs.
_NOT_THEIR_YES: Final = "the yes that approved this call is not the yes it needs, so it is not done"
#: ADR-0382 §4:4: an approval's work whose asking activation could not be read keeps no
#: place outside the check, so a text its place list allows is not done, and says why.
_ASKED_UNREAD: Final = "where the request was asked could not be read, so this message is not sent"

# --- the check of a send (ADR-0396 §4), in words a model reads where it decides (§9:4) -----

#: §4:4: a send beyond the mark, in a person's work whose person is in it.
_BEYOND_THE_MARK: Final = (
    "this call needs the person's yes: it reaches people beyond who may see what this work has seen"
)
#: §4:5: a send beyond the mark, whom its work is for not in the mark.
_FOR_OUTSIDE_THE_MARK: Final = (
    "this call reaches people beyond who may see what this work has seen, and the person "
    "this work is for is not one of them, so no one is asked and it is not done"
)
#: §4:5: a send beyond the mark, in a work that is no person's (ADR-0368 §9:5).
_NO_PERSONS_SEND: Final = (
    "this call reaches people beyond who may see what this work has seen, and this work is "
    "no person's, so no one is asked and it is not done"
)
#: §4:8: a text beyond the mark, which needs the yes of whom its work is for and is not sent.
_MESSAGE_BEYOND_THE_MARK: Final = (
    "this message needs the person's yes: it reaches people beyond who may see what this "
    "work has seen, and a message is not asked about, so it is not sent"
)
#: §4:5 for a text, whom its work is for not in the mark.
_MESSAGE_FOR_OUTSIDE_THE_MARK: Final = (
    "this message reaches people beyond who may see what this work has seen, and the "
    "person this work is for is not one of them, so it is not sent"
)
#: §4:5 for a text, in a work that is no person's.
_MESSAGE_NO_PERSONS: Final = (
    "this message reaches people beyond who may see what this work has seen, and this "
    "work is no person's, so it is not sent"
)

#: Why a call that is a send is not done, by the outcome that leaves it so (§4:5).
_CALL_NOT_SENT: Final = {
    SendCheckOutcome.FOR_OUTSIDE_THE_MARK: _FOR_OUTSIDE_THE_MARK,
    SendCheckOutcome.NO_PERSONS_WORK: _NO_PERSONS_SEND,
}
#: Why a message is not sent, by the outcome that holds it (§4:5, §4:8).
_MESSAGE_NOT_SENT: Final = {
    SendCheckOutcome.BEYOND_THE_MARK: _MESSAGE_BEYOND_THE_MARK,
    SendCheckOutcome.FOR_OUTSIDE_THE_MARK: _MESSAGE_FOR_OUTSIDE_THE_MARK,
    SendCheckOutcome.NO_PERSONS_WORK: _MESSAGE_NO_PERSONS,
}


def _check_word(made: CallCheck) -> str:
    """What the check made of a call, as the diagnostic record notes it: codes alone."""
    if made.kind is not CallCheckKind.CHECKED:
        return made.kind.value
    return "+".join(one.outcome.kind.value for one in made.runs)


@dataclass(frozen=True, slots=True)
class _TextRuled:
    """What a ``send_text`` call into its place comes to (ADR-0408 §2:1, §3:2).

    ``verdict`` is allowed, needs you or not done, with code's own ``reason`` for either
    but allowed; ``check`` is what the check made of it, where it reached it; ``placed``
    is the allowed text's verdict, its effect record minted, where it is allowed; and
    ``beyond`` whether its audience is beyond the work's mark (ADR-0396 §4:4), so a card
    asking about it asks for the mark's yes too (§5:3); and ``broken`` whether it is a
    broken call, its target unsorted (ADR-0423 §3:2).
    """

    verdict: Verdict
    reason: str | None = None
    check: CallCheck | None = None
    placed: MessageVerdict | None = None
    beyond: bool = False
    broken: bool = False


@dataclass(frozen=True, slots=True)
class _Decided:
    """What the check decides of one call (ADR-0379 §3:3).

    ``reason`` is code's own, naming no line and no bar (ADR-0367 §3:7); ``rests_on`` is the
    made grant an allowed call rests on, where it rests on one (§4:1).
    """

    verdict: Verdict
    reason: str | None = None
    rests_on: str | None = None


def _refused_by(made: CallCheck) -> str | None:
    """Why the check leaves a call not done whoever would be asked, or ``None``.

    A check that did not run (ADR-0379 §3:2), and a limit or no grant for any one it ran
    for (ADR-0367 §4:2, ADR-0368 §7:3), in that order.
    """
    if made.kind is CallCheckKind.LINES_UNREAD:
        return _CHECK_UNREAD
    if made.kind is CallCheckKind.FAILED:
        return _CHECK_FAILED
    kinds = {one.outcome.kind for one in made.runs}
    if CheckOutcomeKind.NOT_DONE_LIMIT in kinds:
        return _LIMITED
    if CheckOutcomeKind.NOT_DONE_NO_GRANT in kinds:
        return _NOT_GRANTED
    return None


def _outside_the_check(snapshot: RoundToAuthorize, place: str | None) -> bool:
    """Whether a ``text`` call into ``place`` stays outside the check.

    A place one of the work's own inputs came from (ADR-0367 §4:7), or, in an approval's
    work, one an input of the asking activation came from (ADR-0382 §2:1).
    """
    if place is None:
        return False
    own = (snapshot.input_place, *snapshot.taken_places, *snapshot.input_places)
    return place in own or _asked_there(snapshot, place)


def _asked_there(snapshot: RoundToAuthorize, place: str | None) -> bool:
    """Whether ``place`` is where an approval's work's request was asked (ADR-0382 §2:1)."""
    asked = snapshot.asked_from
    return place is not None and asked is not None and place in asked.places


def _asked_unread(snapshot: RoundToAuthorize, place: str | None) -> bool:
    """Whether a text no grant allows goes where §4:4 of ADR-0382 says why it is not done.

    An approval's work whose asking activation could not be read, writing into a place on
    its place list. Read only where the check ran for no one (:func:`_for_no_one`): a tap's
    outcome's work whose facts carry its tapper's authority has its text checked as any
    work's, and a refusal then says the check's own reason (ADR-0402 §2:5, §7's table).
    """
    asked = snapshot.asked_from
    if asked is None or asked.read or place is None:
        return False
    return snapshot.places is not None and place in snapshot.places


def _for_no_one(made: CallCheck) -> bool:
    """Whether the check ran for no one alone: a work that carries no one's authority."""
    return all(one.checked_for.kind is CheckedForKind.NO_ONE for one in made.runs)


def _needs_a_yes(made: CallCheck) -> frozenset[CheckOutcomeKind]:
    """The outcomes of ``made`` under which its call needs a yes (ADR-0379 §3:1)."""
    return frozenset(one.outcome.kind for one in made.runs) & CHECK_NEEDS_A_YES


def _rests_on(made: CallCheck) -> str | None:
    """The made grant an allowed call rests on (ADR-0379 §4:1), or ``None``.

    Named only where the check ran for one: a work of several senders is done only where
    every one is allowed (ADR-0368 §7:3), and how their outcomes join beyond that is left
    to a later decision (ADR-0379 §8), so a ruling names no grant for it and ADR-0021
    §5's floor still asks about a disclosing call.
    """
    if len(made.runs) != 1:
        return None
    outcome = made.runs[0].outcome
    return outcome.line if outcome.kind is CheckOutcomeKind.ALLOWED_ON_MADE_GRANT else None


# --- the input -----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CallToAuthorize:
    """One call of the round that passed planning's own check (ADR-0307 §5:3 to §5:4).

    Authorizing's own shape, because no phase module imports another (ADR-0309 §2:3): the
    lane that wires the phases fills it from planning's decision.

    Attributes:
        call: The call with ids in place of labels, and without its *looking for* or
            *deliberate repeat* (ADR-0306 §2:10).
        deliberate_repeat: Whether planning marked it a deliberate repeat.
        ticket: Where planning ran a ticket by its ``A`` label (ADR-0361 §5:2), the
            approval request it names; ``None`` otherwise. It is a claim to check: the
            call runs under the ticket only where §5:3's checks hold against the request
            as the plan store holds it, and is rebuilt from the call the request holds.
        nested_repeat: For a ``request_approval``, whether its nested call was marked a
            deliberate repeat, which the request records (ADR-0361 §2:6).
        nested_looking_for: For a ``request_approval``, its nested call's *looking for*,
            which the request keeps beside that mark (ADR-0364 §10:2).
        asked_text: For a ``request_approval`` whose call is a ``send_text``, that text
            as the phases read it in the asking work (ADR-0408 §3:1); ``None`` on every
            other call.
    """

    call: ProposedCall
    deliberate_repeat: bool = False
    ticket: str | None = None
    nested_repeat: bool = False
    nested_looking_for: str | None = None
    asked_text: AskedText | None = None


@dataclass(frozen=True, slots=True)
class RoundMessage:
    """The round's message, and the place it would be written into (ADR-0306 §4:7).

    A ``text`` call is the round's message in the form of a call (ADR-0356 §7:7), and is
    checked as one: by its place alone.

    Attributes:
        text: The message's text: a ``text`` call's words.
        place: The place it would go into; ``None`` where a message of an activation the
            Task Scheduler started names no place on its list (ADR-0350 §6:7).
        call_id: The ``text`` call it is, by the id the round proposed it under; ``None``
            for the round's own message.
        audience: Its place's audience (ADR-0396 §3:1), as ADR-0393 §3:2 gives it, read
            when the round is authorized and never the place's start level; ``None`` where
            it was not read, which the check of a send reads as anyone, never narrower.
        ticket: For a ticket's text (ADR-0408 §5:1), the approval request whose ticket it
            runs under, a ``run_approved`` planning handed on as its ``send_text``; ``None``
            on every other message. Its text and place are the ones the phases filled in
            from that request, and a claim to check: it is sent only where §5:3's checks
            hold against the request as the plan store holds it, and it is that request's
            text into that request's place.
    """

    text: str
    place: str | None
    call_id: str | None = None
    audience: PeopleSet | None = None
    ticket: str | None = None


@dataclass(frozen=True, slots=True)
class AskedText:
    """The ``send_text`` call a ``request_approval`` asks about, read in the asking work.

    ADR-0408 §3:1: code resolves its ``connection``'s ``L`` label in the asking work as it
    resolves a direct ``send_text`` call's, and the request records the place that label
    names; its card shows the words as the send will carry them (§4:2). The phases read
    it, as they read a direct one (ADR-0364 §9:1-§9:9), and hand on one of two things.

    Attributes:
        message: The text as a direct ``send_text`` call into its place would be: its words
            with their exact parts read out and their tags removed, its place, its place's
            audience read now, and the ``request_approval``'s call id. ``None`` where it
            could not be read.
        refused: Why it could not be read: its label names no connection the work was shown
            that takes a text message, or its words' exact parts do not read (ADR-0364
            §9:8). ``None`` where ``message`` is set.
        tool_check: Whether ``refused`` is the tool's own check, its exact parts, which
            comes back not done rather than refused (ADR-0408 §3:2, ADR-0364 §6:2).
    """

    message: RoundMessage | None = None
    refused: str | None = None
    tool_check: bool = False


@dataclass(frozen=True, slots=True)
class WorkingRecord:
    """What the working set holds of the activation's record, whether or not it was kept.

    An append that fails is a capture failure and holds nothing back (ADR-0307 §2:4,
    ADR-0308 §5:2), so the episode in the store may lack a round or a digest planning was
    shown. The lane that wires the phases fills this from the working set, so that what
    the activation read is computed over everything it read.

    Attributes:
        rounds: This activation's rounds. The stage adds the one it is authorizing.
        labels: The labels those rounds assigned, the round being authorized's included.
        digests: This activation's digests, recall's included.
        fetched_outside: Whether a record the activation read before planning, its
            windows' or recall's, rests on outside content (ADR-0181 §4, ADR-0223),
            which neither its episode nor its labels need carry.
        fetched_outside_from: What made ``fetched_outside`` hold, each named once, for
            the diagnostic record (ADR-0314 §4): a fetched episode or memory record by
            its id, a story's marked summary by the story's id, a marked note by its
            id, and a marked moment of where a matter stands by its episode's address.
            Empty where the working set keeps no name for it.
        notes: The story notes planning was shown, as the stories held them, whose
            marks (ADR-0303 §3:1) say whether each ``N`` label is outside content
            read. A note's mark never changes once it is written.

    Raises:
        ValueError: If ``fetched_outside_from`` names something while
            ``fetched_outside`` does not hold: a name says why it holds, and never makes
            it hold.
    """

    rounds: tuple[PlanningRound, ...] = ()
    labels: tuple[PlanningLabel, ...] = ()
    digests: tuple[ActivationDigest, ...] = ()
    fetched_outside: bool = False
    fetched_outside_from: tuple[str, ...] = ()
    notes: tuple[StoryNote, ...] = ()

    def __post_init__(self) -> None:
        """A name is given only where ``fetched_outside`` holds."""
        if self.fetched_outside_from and not self.fetched_outside:
            msg = "what a fetched record rests on is named only where it rests on outside content"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class RoundToAuthorize:
    """One recorded planning round, as authorizing takes it.

    Attributes:
        activation_id: The activation the round belongs to.
        round: The round, as planning recorded it, or as it would have been where its
            append failed (ADR-0307 §2:4).
        working: What the working set holds of the activation's record, with the labels
            this round assigned.
        calls: The calls that passed planning's check, in the round's order.
        input_place: The place the activation's input came from, or ``None`` where it
            came from none.
        message: The round's message, where it has one to write.
        call_messages: Each ``text`` call of the round that passed planning's check, as
            the message it is (ADR-0356 §7:7), in the round's order: checked by its place
            alone, never by the policy or the outside-content rule, and so never among
            ``calls``.
        places: For an activation the Task Scheduler started, the places on its place
            list as built for the round, which its message may go into in place of the
            place its input came from (ADR-0350 §6:7); ``None`` for every other.
        gone: Those of ``places`` that are gone as the list stands when authorizing
            checks the message, a place gone since the list was built (§5:8-§5:9).
        person: The person the activation is for, whose tickets alone it may run
            (ADR-0361 §5:3); ``None`` where it is no person's.
        tickets: The approval requests whose tickets the activation holds the input of
            (ADR-0361 §5:6): the approval's own, or one a take brought it.
        taken_places: For an activation that is not the Task Scheduler's, the places an
            input it took by a take came from that take a message, which its messages
            may go into beside its input's (ADR-0361 §7:3, ADR-0306 §4:7).
        shown_places: For a work that keeps no list, each connection it was shown that
            takes a text message, which a ``send_text`` call may go into beside its
            input's (ADR-0364 §9:3).
        check_for: Whom the check runs for in the work, at what level, and the one
            connection a condition is met for (ADR-0368 §7), as the work records them:
            handed in, and decided nowhere here. No one, by default. A call run under a
            ticket is checked for its tapper instead (ADR-0367 §5:5).
        input_places: Every place one of the work's own inputs came from, its trigger's
            and each joined input's, an absorbed or a taken one's included: a ``text``
            call into one stays outside the check (ADR-0367 §4:7). It widens no place a
            message may go into.
        asked_from: For an approval's work, where its request was asked (ADR-0382 §2:2):
            a ``text`` call into one of its places stays outside the check as one into
            ``input_places`` does (§2:1), and, where it could not be read, a text the
            place list allows is not done, saying so (§4:4). It widens no place a message
            may go into (§2:3). ``None`` for every other work, which nothing here changes.
        check_sink: Where each call's check is written as it is made, by call id, so a
            round whose authorizing then fails or is cancelled keeps what the check made
            of the calls it reached (ADR-0379 §3:2); ``None`` where no one keeps them.
            Written, never read, and handed through by reference.
        mark: The mark the work carries when the round is authorized, as the reading
            decision keeps it on the activation's state (ADR-0396 §4:2, ADR-0394 §3:3):
            handed in, as ``check_for`` is, and decided nowhere here. ``None`` for a work
            with no floor, which carries no mark.
        writes_for: The home's people of the records the work writes (ADR-0393 §4:4),
            which the check of a send reads where the work carries no mark (ADR-0396
            §4:2); ``None`` where it was not handed in, which reads as no one, failing
            closed.
        reaching_named: The connections the work's round knows whose kind reaches the
            addresses a call names (ADR-0396 §2:1); ``None`` where it knows no
            connection's kind, and then every account is read as one that does.
        card_line: The audience of the line's chat a card is posted into (ADR-0396 §3:3);
            ``None`` where it was not read, which reads as anyone, never narrower.
        requesters: The persons among the activation's stored requesters whom the hub
            admits (ADR-0418 §5:4), as the round is handed them; ``None`` where it was
            handed none, and then they are read as the round's check reads its subject.
        say_check: What the worked-out check reads once for the round (ADR-0397 §2:1): the
            say, the level of context and the sureness the activation's state holds when
            authorizing takes it, and whose authority the work would carry (§2:3, §2:7).
            Handed in, decided nowhere here, and read by no built check; ``None`` where it
            was not handed in, and then nothing is worked out or counted. Where ADR-0397's
            mode decides, it is what the check reads in place of ``check_for``'s runs,
            ``check_for`` still naming the connection a condition is met for; ``None``
            there leaves every call and message the check reaches not done.
        ticket_places: The places a ticket's text among ``call_messages`` goes into that
            stand as the round is authorized: a connection that still takes a text message
            and is neither gone nor disconnected (ADR-0408 §5:3), read by the phases for
            those texts alone. A ticket's text is admitted into its request's place where
            that place is here, whatever ``places`` holds; it widens no place any other
            message may go into (§5:4, §5:5).
        card_places: Each place a text that needs a yes may be asked about on a card for:
            the only place of its kind the hub holds a connection for, its kind declaring a
            name for a person reading a card (ADR-0408 §3:6, §3:7). A ``send_text`` that
            needs a yes into any other is not sent, and a request for one is not written.
        task_places: For an activation the Task Scheduler started, the places on its
            place list as built for the round (ADR-0350 §6:7): a message into one is a
            reply, sorted into ``send_text``'s ``reply`` kind (ADR-0407 §8:5); empty for
            every other work, an approval's included. It admits no place: ``places``
            still decides where a message may go (ADR-0350 §6:8), and a ticket's text
            gains nothing from it (ADR-0408 §5:5).
        own_places: Each place a message of the round goes into that is a person's own,
            with that person (ADR-0411 §2:2), read by the phases when the round is
            authorized: where ADR-0397's check decides, and in what it works out while it
            counts, a text into one in that person's work is covered by its kind's line at
            none (§2:3). A place missing from it is no person's own, a place whose start
            level could not be read among them. It admits no place: ``places`` and the
            message place check still decide where a message may go (§2:5).
        unread_holders: Each place a message of the round goes into whose holder could not
            be read, read with ``own_places`` (ADR-0427 §3:3, §3:4): its connection has no
            record, the record cannot be read, no store is wired, or it names no
            connection. A text into one that is no reply is a broken call; empty by
            default, so a round handed none sorts every text as built.

    Raises:
        ValueError: If two calls or message calls share a call id, a message call names
            no call the round proposed, a call is not one the round proposed under that
            id and name, or the round's own message names a ticket. A ticket run by its
            label is recorded under ``run_approved`` and handed on as its capability's
            call (ADR-0361 §5:2), so it is matched by its id alone.
    """

    activation_id: str
    round: PlanningRound
    working: WorkingRecord
    calls: tuple[CallToAuthorize, ...] = ()
    input_place: str | None = None
    message: RoundMessage | None = None
    call_messages: tuple[RoundMessage, ...] = ()
    places: tuple[str, ...] | None = None
    gone: tuple[str, ...] = ()
    person: str | None = None
    tickets: frozenset[str] = frozenset()
    taken_places: tuple[str, ...] = ()
    shown_places: tuple[str, ...] = ()
    check_for: CheckSubject = field(default_factory=CheckSubject)
    input_places: tuple[str, ...] = ()
    check_sink: MutableMapping[str, CallCheck] | None = None
    asked_from: AskedFrom | None = None
    mark: PeopleSet | None = None
    writes_for: PeopleSet | None = None
    reaching_named: frozenset[str] | None = None
    card_line: PeopleSet | None = None
    say_check: SayCheckFacts | None = None
    requesters: frozenset[str] | None = None
    ticket_places: tuple[str, ...] = ()
    card_places: frozenset[str] = frozenset()
    task_places: tuple[str, ...] = ()
    own_places: Mapping[str, str] = field(default_factory=dict)
    unread_holders: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        """Each call is one the round proposed, once; only a ``text`` call runs a ticket."""
        if self.message is not None and self.message.ticket is not None:
            msg = "the round's own message is no call, so no ticket runs it (ADR-0408 §5:1)"
            raise ValueError(msg)
        proposed = {one.call_id: one.name for one in self.round.calls}
        ids = [one.call.call_id for one in self.calls]
        messages = [one.call_id for one in self.call_messages]
        if len(set(ids) | set(messages)) != len(ids) + len(messages):
            msg = "a round's calls are authorized once each"
            raise ValueError(msg)
        if any(one is None or one not in proposed for one in messages):
            msg = "a message call checked is one the round proposed, by its id"
            raise ValueError(msg)
        for one in self.calls:
            named = proposed.get(one.call.call_id)
            if named is None or (one.ticket is None and named != one.call.name):
                msg = "authorizing checks only the calls the round proposed"
                raise ValueError(msg)


# --- the decision ----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CallVerdict:
    """What authorizing made of one call, as planning's next round reads it.

    Attributes:
        call_id: The provider's id for the call in its round.
        verdict: Allowed, needs you, or not done.
        reason: Why it is not allowed, in code-owned words; ``None`` where it is.
        decision_id: The recorded ``PermissionDecision``, where a ruling was sought.
        effect_id: The effect record the call is or would be claimed under, where its
            capability's calls get one, or where it runs under an approval.
        tool_check: Whether it is not done by the tool's own checks, which code runs here
            before the ruling, as an email's recipients and exact parts are, so planning
            is shown it not done rather than refused (ADR-0364 §6:2, §9:8, §9:13).
        check: What the check made of it (ADR-0379 §3:2), which decides first (ADR-0367
            §4:5); ``None`` where it never reached the check.
    """

    call_id: str
    verdict: Verdict
    reason: str | None = None
    decision_id: str | None = None
    effect_id: str | None = None
    tool_check: bool = False
    check: CallCheck | None = None


@dataclass(frozen=True, slots=True)
class AllowedCall:
    """One call acting may run, as acting's ``AuthorizedCall`` takes it.

    Attributes:
        call: The call as it will be invoked, with the recorded ``ALLOW`` decision that
            authorises it, which names the effect record where the call gets one.
        deliberate_repeat: Whether planning marked the call a deliberate repeat; set only
            on a call to a capability that is not safe to repeat. For a call that runs
            under a ticket, the mark recorded with its request (ADR-0361 §2:6).
        requested: For a ``request_approval`` call, the call it asks about as ruled
            here, with the values the hub filled in and its binding (ADR-0361 §2:3,
            §2:6), which its request records; ``None`` on every other call.
        recorded: For a call that runs under a ticket, its capability as the request
            records it, an old name included, which its effect record is claimed under
            (ADR-0364 §8:5-§8:6); ``None`` on every other call.
        off_the_line: For a ``request_approval`` call, whether its card is held off the
            line, its request waiting on the panel alone, since the line's chat would show
            it beyond the asking work's mark (ADR-0396 §5:3). Set only where the check of a
            send decides; ``False`` on every other call.
    """

    call: ToolCall
    deliberate_repeat: bool = False
    requested: RequestedCall | None = None
    recorded: str | None = None
    off_the_line: bool = False


@dataclass(frozen=True, slots=True)
class MessageVerdict:
    """What authorizing made of the round's message (ADR-0306 §4:7).

    Attributes:
        place: The place it would go into, or ``None`` where it names none.
        allowed: Whether it may be written there.
        effect_id: The effect record it is to be claimed under, where it is allowed
            (ADR-0306 §5:3).
        reason: Why it is not allowed; ``None`` where it is.
        call_id: The ``text`` call it rules on, by its id; ``None`` for the round's own
            message (ADR-0356 §7:7).
        check: For a ``text`` call, what the check made of it (ADR-0367 §4:7, ADR-0379
            §3:2), which decides beside its place's check; ``None`` for the round's own
            message, which is no call.
        needs_you: For a ``text`` call not allowed, whether it needs the person's yes,
            and so comes back as a call ruled to need the person does, to be asked about
            through ``request_approval`` (ADR-0408 §2:1, ADR-0361 §2:4).
        held: For the round's own message, whether the check of a send held it, deciding:
            it then comes back to planning as not sent, with ``reason``, and a further
            round is due (ADR-0412 §5:3). ``False`` for a ``text`` call, which comes back
            as any call does.
        tool_check: For a ``text`` call not allowed, whether it is a broken call, whose
            target could not be sorted (ADR-0423 §3:2): it comes back not done, as a call
            its tool's own checks stop (ADR-0364 §6:2), rather than refused.
    """

    place: str | None
    allowed: bool
    effect_id: str | None = None
    reason: str | None = None
    call_id: str | None = None
    check: CallCheck | None = None
    needs_you: bool = False
    held: bool = False
    tool_check: bool = False


@dataclass(frozen=True, slots=True)
class RoundAuthorization:
    """Authorizing's decision for one round: the working-set entry ADR-0309 §3:2 names.

    It carries what acting's ``AuthorizedRound`` is built from (the activation, the round,
    the allowed calls in the round's order and the stories' activations) and what
    planning's next round reads (each call's verdict), so the lane that wires the phases
    hands each phase its own shape without either importing the other (ADR-0309 §2:3).

    Attributes:
        activation_id: The activation the round belongs to.
        round_id: The planning round.
        verdicts: Each call's verdict, in the round's order.
        allowed: The calls acting may run, in the round's order.
        story_activations: The activations of the episodes in this activation's stories,
            taken when the round was authorized (ADR-0306 §5:10); empty where no allowed
            call's capability is unsafe to repeat.
        message: The message's verdict, where the round has one.
        call_messages: Each ``text`` call's verdict, by its call id, in the round's order
            (ADR-0356 §7:7).
        read_outside_content: Whether the activation's record says it had read outside
            content when the round was authorized (ADR-0306 §4:5).
    """

    activation_id: str
    round_id: str
    verdicts: tuple[CallVerdict, ...] = ()
    allowed: tuple[AllowedCall, ...] = ()
    story_activations: tuple[str, ...] = ()
    message: MessageVerdict | None = None
    call_messages: tuple[MessageVerdict, ...] = ()
    read_outside_content: bool = False


# --- the rules ---------------------------------------------------------------------------


def gets_effect_record(tool: ToolDefinition) -> bool:
    """Whether a call under ``tool`` gets an effect record (ADR-0306 §5:3).

    A call in the world, and a call to a capability that is not safe to repeat. Acting
    states the same rule for the record it claims; this module may not import acting
    (ADR-0309 §2:3), and a test holds the two to one answer.

    Args:
        tool: The declaration selected for the call.

    Returns:
        Whether the call's decision names an effect record.
    """
    return tool.effect is CapabilityEffect.WORLD or not tool.safe_to_repeat


@dataclass(frozen=True, slots=True)
class OutsideGround:
    """One ground of ADR-0306 §4:5 that held, and the record it rests on (ADR-0314 §4).

    Attributes:
        ground: Which ground, as a code-owned word.
        record: The record it rests on: an episode's or a round's id, a digest's result
            label, a note's id, a story's id for its marked summary, a moment's episode
            address; ``None`` where the working set holds no name for it.
    """

    ground: str
    record: str | None = None


#: The grounds, as :func:`read_outside_content` names them.
_FETCHED_OUTSIDE: Final = "fetched_outside"
_OWN_EPISODE_UNREAD: Final = "own_episode_unread"
_EPISODE_MARKED: Final = "episode_marked"
_TRIGGER_OUTSIDE: Final = "trigger_outside"
_DIGEST_ANSWERED: Final = "digest_answered"
_NOTES_MARKED: Final = "notes_marked"
_NOTE_SHOWN_MARKED: Final = "note_shown_marked"
_EPISODE_SHOWN_UNREAD: Final = "episode_shown_unread"
_OUTSIDE_EPISODE_SHOWN: Final = "outside_episode_shown"


def _digest_identity(digest: ActivationDigest) -> str:
    """What tells one digest from another: its whole value, since it is never edited.

    Its result label alone does not, since a search's digest and a follow-up's both
    name the result they read, and no part of it short of the whole does either: two
    digests may share a result, a question and an instant and differ in evidence. The
    episode's copy and the working set's of one digest are one value (ADR-0308 §5:2).
    """
    return digest.model_dump_json()


def _note_is_marked(label_id: str, notes: Sequence[StoryNote]) -> bool:
    """Whether a story note planning was shown under ``label_id`` is marked (ADR-0303 §3:1).

    Read from the notes the working set holds as shown. A note it does not hold, such as
    one an earlier pass labelled, has a mark this stage cannot read, so it counts,
    failing closed.
    """
    held = [one.outside for one in notes if str(one.note_id) == label_id]
    return not held or any(held)


async def read_outside_content(  # noqa: C901, PLR0911, PLR0912 — §4:5's grounds, in order, each able to end the read
    memory: Bound[MemoryStore],
    activation_id: str,
    *,
    working: WorkingRecord,
    grounds: list[OutsideGround] | None = None,
) -> bool:
    """Whether the activation's record says it has read outside content (ADR-0306 §4:5).

    Computed over the activation's whole record, every round included (§4:6), and never
    from a value a model, a tool or a plan emits. The record is the activation's episode
    at its address together with ``working``, what the working set holds of it, since an
    append that fails holds nothing back (ADR-0307 §2:4, ADR-0308 §5:2) and so cannot be
    what clears the lineage. It has read outside content where:

    - a record it read before planning rests on outside content
      (``working.fetched_outside``);
    - its episode is marked (ADR-0106 §1), or its trigger came from outside;
    - a digest answered, with or without items (ADR-0308 §5:4);
    - a round's notes are marked, which the hub does where the activation had read
      outside content when they were written (ADR-0307 §4:3, ADR-0303 §3:1);
    - planning was shown a marked story note (an ``N`` label), read from
      ``working.notes``, or one whose mark the working set does not hold, which fails
      closed;
    - or planning was shown an outside episode (an ``E`` label, ADR-0303 §3:2, as
      :func:`~ai_assistant.orchestration.outside_content.is_outside_episode` decides
      it), or one that can no longer be read, which fails closed too.

    Where the activation's own episode cannot be read, or carries no processing record,
    nothing says it has not read outside content, so it has.

    **The grounds that held** (ADR-0314 §4). Where ``grounds`` is handed in, every
    ground is gone through rather than the first that holds, and each that held is
    appended with the record it rests on, for the diagnostic record. The answer is the
    same either way: a read that fails once a ground already held ends the going
    through, since the answer is already yes, and costs only the grounds after it.
    Each ground is appended once per record it rests on: the episode's record and the
    working set hold the same rounds, digests and labels once their appends landed, and
    a round, a digest or a label held twice is counted once, by its identity.

    Args:
        memory: The memory store the episodes are read from, bound to its reader's
            sight (ADR-0383 §7:7): the observer's, the producer's for the episode it
            reads (§6:7). Authorizing still hands its unbound store (milestone 22's B8d).
        activation_id: The activation.
        working: What the working set holds of the activation's record.
        grounds: Where given, collects every ground that held, in order.

    Returns:
        Whether the activation has read outside content.

    Raises:
        MemoryStoreError: If the memory store cannot be read before any ground held;
            once one has, a failed read only ends the going through.
    """
    every = grounds is not None
    held: list[OutsideGround] = [] if grounds is None else grounds

    counted: set[object] = set()

    def first(identity: object) -> bool:
        """Whether ``identity`` is seen here for the first time; noting it."""
        if identity in counted:
            return False
        counted.add(identity)
        return True

    def found(ground: str, record: str | None = None) -> bool:
        """Note ``ground``; whether to stop here, which is unless every ground is asked."""
        held.append(OutsideGround(ground, record))
        return not every

    if working.fetched_outside:
        for fetched in dict.fromkeys(working.fetched_outside_from) or (None,):
            if found(_FETCHED_OUTSIDE, fetched):
                return True
    own = episode_address(activation_id)
    try:
        record = await memory.get(own)
    except Exception:
        # A read the answer no longer needs: once a ground holds it is yes, so going
        # through every ground for the record never raises where the answer alone
        # would not have read at all (ADR-0314 §2:4).
        if every and held:
            return True
        raise
    if not isinstance(record, EpisodicMemory) or record.processing_record is None:
        _log.info("authorizing_record_unread", stage="authorizing", reason="no_episode")
        found(_OWN_EPISODE_UNREAD, own)
        return True
    processing = record.processing_record
    rounds = (*processing.rounds, *working.rounds)
    digests = (*processing.digests, *working.digests)
    labels = (*processing.labels, *working.labels)
    if rests_on_recorded_external_content(record.provenance) and found(_EPISODE_MARKED, own):
        return True
    if from_outside(record) and found(_TRIGGER_OUTSIDE, own):
        return True
    for digest in digests:
        if (
            digest.outcome is DigestOutcome.ANSWERED
            and first((_DIGEST_ANSWERED, _digest_identity(digest)))
            and found(_DIGEST_ANSWERED, digest.result)
        ):
            return True
    for planned in rounds:
        if (
            planned.notes_marked
            and first((_NOTES_MARKED, planned.id))
            and found(_NOTES_MARKED, planned.id)
        ):
            return True
    for label in labels:
        if (
            label.kind is LabelKind.NOTE
            and _note_is_marked(label.id, working.notes)
            and first((_NOTE_SHOWN_MARKED, label.id))
            and found(_NOTE_SHOWN_MARKED, label.id)
        ):
            return True
    shown = sorted({one.id for one in labels if one.kind is LabelKind.EPISODE} - {own})
    if not shown:
        return bool(held)
    try:
        episodes = await memory.get_many(shown)
    except Exception:
        if every and held:  # as above: the answer is already yes
            return True
        raise
    for episode_id in shown:
        other = episodes.get(episode_id)
        if not isinstance(other, EpisodicMemory):
            if found(_EPISODE_SHOWN_UNREAD, episode_id):
                return True
        elif is_outside_episode(other) and found(_OUTSIDE_EPISODE_SHOWN, episode_id):
            return True
    return bool(held)


def _declared(tool: ToolDefinition) -> tuple[object, ...]:
    """What every tool of one capability must declare alike (ADR-0306 §2:7)."""
    return (
        tool.effect,
        tool.leaves_hub,
        tool.result,
        tool.outcome_can_be_unknown,
        tool.safe_to_repeat,
        tool.model_dump()["parameters_schema"],
        tuple(tool.system_supplied),
    )


def shown_values(tool: ToolDefinition, values: FrozenJsonMapping) -> dict[str, FrozenJson]:
    """A call's values as an exact line shows them (ADR-0321 §2:5).

    Every value but those the declaration names ``system_supplied``, which the hub fills
    in itself; the *looking for* argument and the *deliberate repeat* mark never reach
    authorizing (ADR-0306 §2:10). Two calls with the same tool and binding are the same
    call shown exactly where these are equal.

    Args:
        tool: The declaration the call is under.
        values: The call's values.

    Returns:
        The values a question shows.
    """
    excluded = set(tool.system_supplied)
    return {key: value for key, value in values.items() if key not in excluded}


def values_digest(request: ActionRequest) -> str:
    """The digest of a call's values the duplicate backstop compares (ADR-0306 §5).

    Acting states the same digest for the record it claims; this module may not import
    acting (ADR-0309 §2:3), and a test holds the two to one answer, as it does
    :func:`gets_effect_record`. Authorizing reads it to find the effects a deliberate
    repeat's claim would match (ADR-0321 §6:1).

    Args:
        request: The call as ruled on.

    Returns:
        A lowercase SHA-256 hex digest.
    """
    arguments = shown_values(request.tool, request.parameters)
    binding = request.egress_binding
    bound: dict[str, object] | None = None
    if isinstance(binding, EgressBinding):
        bound = {
            "account": binding.account.model_dump(mode="json"),
            "transport_endpoint": binding.transport_endpoint,
            "canonical_destination_set": [
                member.model_dump(mode="json") for member in binding.canonical_destination_set
            ],
        }
    document = cast("FrozenJson", {"arguments": arguments, "binding": bound})
    return hashlib.sha256(canonical_json_bytes(document)).hexdigest()


def _same_values(one: FrozenJsonMapping, other: FrozenJsonMapping) -> bool:
    """Whether two calls' values are the same JSON, by their canonical encoding.

    Python's equality is not JSON's: ``True == 1`` and ``1 == 1.0``, so two calls whose
    values differ as JSON, and whose parameters digests differ, would compare equal
    (ADR-0321 §4:4, §4:11 require the values to be identical).
    """
    return canonical_json_bytes(cast("FrozenJson", dict(one))) == canonical_json_bytes(
        cast("FrozenJson", dict(other))
    )


def _same_model(one: BaseModel | None, other: BaseModel | None) -> bool:
    """Whether two declarations or bindings are the same, by value and by their JSON.

    Their JSON compared by its canonical encoding, as :func:`_same_values` compares
    values: a ``True`` against a ``1`` differs, and an object's key order does not.
    """
    if one is None or other is None:
        return one is None and other is None
    return one == other and canonical_json_bytes(
        cast("FrozenJson", one.model_dump(mode="json"))
    ) == canonical_json_bytes(cast("FrozenJson", other.model_dump(mode="json")))


def _detached_round(given: RoundToAuthorize) -> RoundToAuthorize:
    """Revalidate and detach the round, so nothing a caller still holds is ruled on."""
    message = given.message
    working = given.working
    return RoundToAuthorize(
        activation_id=str(given.activation_id),
        round=PlanningRound.model_validate(given.round.model_dump()),
        working=WorkingRecord(
            rounds=tuple(PlanningRound.model_validate(one.model_dump()) for one in working.rounds),
            labels=tuple(PlanningLabel.model_validate(one.model_dump()) for one in working.labels),
            digests=tuple(
                ActivationDigest.model_validate(one.model_dump()) for one in working.digests
            ),
            fetched_outside=bool(working.fetched_outside),
            fetched_outside_from=tuple(str(one) for one in working.fetched_outside_from),
            notes=tuple(StoryNote.model_validate(one.model_dump()) for one in working.notes),
        ),
        calls=tuple(
            CallToAuthorize(
                call=ProposedCall.model_validate(one.call.model_dump()),
                deliberate_repeat=bool(one.deliberate_repeat),
                ticket=None if one.ticket is None else str(one.ticket),
                nested_repeat=bool(one.nested_repeat),
                nested_looking_for=(
                    None if one.nested_looking_for is None else str(one.nested_looking_for)
                ),
                asked_text=None if one.asked_text is None else _detached_asked(one.asked_text),
            )
            for one in given.calls
        ),
        input_place=None if given.input_place is None else str(given.input_place),
        message=None if message is None else _detached_message(message),
        call_messages=tuple(_detached_message(one) for one in given.call_messages),
        places=None if given.places is None else tuple(str(one) for one in given.places),
        gone=tuple(str(one) for one in given.gone),
        person=None if given.person is None else str(given.person),
        tickets=frozenset(str(one) for one in given.tickets),
        taken_places=tuple(str(one) for one in given.taken_places),
        shown_places=tuple(str(one) for one in given.shown_places),
        check_for=CheckSubject(
            runs=tuple(CheckedFor.model_validate(one.model_dump()) for one in given.check_for.runs),
            met=None if given.check_for.met is None else str(given.check_for.met),
        ),
        input_places=tuple(str(one) for one in given.input_places),
        check_sink=given.check_sink,
        asked_from=None
        if given.asked_from is None
        else AskedFrom(
            places=tuple(str(one) for one in given.asked_from.places),
            read=bool(given.asked_from.read),
        ),
        mark=_detached_people(given.mark),
        writes_for=_detached_people(given.writes_for),
        reaching_named=None
        if given.reaching_named is None
        else frozenset(str(one) for one in given.reaching_named),
        card_line=_detached_people(given.card_line),
        say_check=None if given.say_check is None else given.say_check.detached(),
        ticket_places=tuple(str(one) for one in given.ticket_places),
        card_places=frozenset(str(one) for one in given.card_places),
        task_places=tuple(str(one) for one in given.task_places),
        own_places={str(place): str(person) for place, person in given.own_places.items()},
        unread_holders=frozenset(str(one) for one in given.unread_holders),
    )


def _marked(snapshot: RoundToAuthorize) -> PeopleSet:
    """What the check of a send reads as the work's mark (ADR-0396 §4:2).

    The mark it carries, as handed in; where it carries none, the home's people of the
    records it writes (ADR-0393 §4:4), never wider than them; and no one where neither was
    handed in, failing closed.
    """
    if snapshot.mark is not None:
        return snapshot.mark
    if snapshot.writes_for is not None:
        return snapshot.writes_for
    return PeopleSet.no_one()


def _replies_into(snapshot: RoundToAuthorize) -> frozenset[str]:
    """Every place a message is a reply into, as the count reads it (ADR-0397 §6:3, §6:6).

    A place one of the work's own inputs came from; in an approval's work, one an input of
    the asking activation came from; and in a task's work, one on its place list (ADR-0407
    §8:5).
    """
    asked = () if snapshot.asked_from is None else snapshot.asked_from.places
    return frozenset((*snapshot.input_places, *asked, *snapshot.task_places))


def _replies_deciding(snapshot: RoundToAuthorize) -> frozenset[str]:
    """Every place a message is a reply into, where ADR-0397's check decides (§6:3, §6:6).

    Each place the built exemption it replaces kept a ``text`` outside the check for
    (:func:`_outside_the_check`): :func:`_replies_into`'s, and the place the work's input
    came from and each a taken input came from, as each is handed apart.
    """
    handed = () if snapshot.input_place is None else (snapshot.input_place,)
    return _replies_into(snapshot) | frozenset((*handed, *snapshot.taken_places))


def _requesters(snapshot: RoundToAuthorize) -> frozenset[str]:
    """The persons among the activation's requesters, as the round is handed them.

    The persons among its stored requesters whom the hub admits, as the round is handed
    them (ADR-0418 §5:4); where it was handed none, the persons whose authority the work
    would carry (ADR-0397 §2:3), or, where it was handed nothing it reads, the persons its
    check runs for.
    """
    if snapshot.requesters is not None:
        return snapshot.requesters
    if snapshot.say_check is not None:
        return frozenset(snapshot.say_check.carries.persons)
    return frozenset(
        one.person
        for one in snapshot.check_for.runs
        if one.kind is CheckedForKind.PERSON and one.person is not None
    )


def _text_kind(snapshot: RoundToAuthorize, message: RoundMessage) -> CallKind | Broken | None:
    """The kind a ``text`` call or the round's own message is sorted into (ADR-0418 §4:8).

    By its target place, the first that holds deciding: a reply's place (ADR-0397 §6:3,
    §6:6, ADR-0407 §8:5); the own place of a person among the requesters (ADR-0411 §2:3);
    a place for the household alone, by its audience as the hub looked it up when the
    round was authorized; or any other. A message naming no place, or whose audience was
    not looked up and is neither of the first two, is a broken call (ADR-0423 §3:2).
    """
    return _sorted_text(
        message,
        replies=_replies_deciding(snapshot),
        own=snapshot.own_places,
        requesters=_requesters(snapshot),
        unread=snapshot.unread_holders,
    )


def _sorted_text(
    message: RoundMessage,
    *,
    replies: frozenset[str],
    own: Mapping[str, str],
    requesters: frozenset[str],
    unread: frozenset[str] = frozenset(),
) -> CallKind | Broken | None:
    """:func:`_text_kind`, from the facts the round holds, read by the count too.

    A text that is no reply into a place whose holder could not be read is a broken call
    (ADR-0427 §3:4, ADR-0423 §3:2), never sorted by the place's audience; a reply into it
    sorts ``reply`` as before.
    """
    place = message.place
    if place is None:
        return BROKEN
    if place in unread and place not in replies:
        return BROKEN
    whose = own.get(place)
    target = TextTarget(
        reply=place in replies,
        own_requester=whose is not None and whose in requesters,
        audience=message.audience,
    )
    return sorted_kind(TEXT_CALL, {}, text=target)


def _say_count(snapshot: RoundToAuthorize, sight: Sight) -> _SayCount | None:
    """The round's worked-out check, where it is handed what it reads (ADR-0397 §2:1)."""
    if snapshot.say_check is None:
        return None
    return _SayCount(
        facts=snapshot.say_check,
        sight=sight,
        replies_into=_replies_into(snapshot),
        own=snapshot.own_places,
    )


def _ran(made: CallCheck | None) -> bool:
    """Whether the built check ran to an outcome for each one it runs for."""
    return made is not None and made.kind is CallCheckKind.CHECKED


def _built(verdict: Verdict) -> BuiltOutcome:
    """What the built check decided of a call, in §7:3's words."""
    if verdict is Verdict.ALLOWED:
        return BuiltOutcome.ALLOWED
    return BuiltOutcome.NEEDS_A_YES if verdict is Verdict.NEEDS_YOU else BuiltOutcome.NOT_DONE


def _detached_people(people: PeopleSet | None) -> PeopleSet | None:
    """A people set's copy, revalidated, so nothing a caller still holds is read."""
    return None if people is None else PeopleSet.model_validate(people.model_dump())


def _detached_message(message: RoundMessage) -> RoundMessage:
    """A message's copy, so nothing a caller still holds is checked."""
    return RoundMessage(
        str(message.text),
        None if message.place is None else str(message.place),
        None if message.call_id is None else str(message.call_id),
        _detached_people(message.audience),
        None if message.ticket is None else str(message.ticket),
    )


def _detached_asked(asked: AskedText) -> AskedText:
    """A requested text's copy, so nothing a caller still holds is checked."""
    return AskedText(
        message=None if asked.message is None else _detached_message(asked.message),
        refused=None if asked.refused is None else str(asked.refused),
        tool_check=bool(asked.tool_check),
    )


def _detached_request(request: ActionRequest) -> ActionRequest:
    """The copy the policy rules on, taken before it is reached (ADR-0021 §3)."""
    return ActionRequest.model_validate(request.model_dump())


@dataclass(frozen=True, slots=True)
class _Selected:
    """A call bound to one tool, with its arguments complete."""

    tool: ToolDefinition
    parameters: dict[str, FrozenJson]


@dataclass(frozen=True, slots=True)
class _Ruled:
    """A call ruled on: its request and the decision the trail holds.

    ``yes`` is why the check has the call need a yes (ADR-0379 §3:3), where it does: the
    call needs the person whatever the policy's other rules allow, unless they deny it.
    ``worked`` is what ADR-0397's count worked out for the call, ``None`` where it worked
    nothing out, read by the stand-in's count alone (ADR-0398 §6:4).
    """

    request: ActionRequest
    decision: PermissionDecision
    effect_id: str | None
    yes: str | None = None
    worked: WorkedOut | None = None


@dataclass(frozen=True, slots=True)
class _Shown:
    """A ticket's call, its checks held (ADR-0361 §5:3-§5:4).

    ``request`` is the call rebuilt from the request's, its binding through
    ``EgressBinder.rebind`` (§5:2, ADR-0321 §4:2), and ``approval`` the tap's, whose form
    names the request. ``repeat`` is the deliberate-repeat mark the request recorded.
    ``tap`` is the request's answer as the plan store holds it, whose person and level the
    ticket's call is checked for (ADR-0367 §5:5, ADR-0377 §4:2).
    """

    approval: Approval
    request: ActionRequest
    tap: ApprovalTap
    repeat: bool = False
    recorded: str | None = None


@dataclass
class _SayCount:
    """One round's worked-out check, while it counts (ADR-0397 §7:2).

    ``facts`` are what it reads once for the round (§2:1); ``sight`` the work's, whose kind
    and bounds its events code (§7:3); ``replies_into`` every place a message is a reply into
    (§6:3, §6:6); ``own`` each place a message goes into that is a person's own, with that
    person (ADR-0411 §2:2). It reads nothing of its own from any store.
    """

    facts: SayCheckFacts
    sight: Sight
    replies_into: frozenset[str]
    own: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class _Deciding:
    """One round's check, where ADR-0397's mode decides (§7:6).

    ``facts`` are what it reads once for the round (§2:1), ``None`` where the round was
    handed none, and then every call and message it checks is not done, failing closed;
    ``replies_into`` every place a message is a reply into (§6:3, §6:6); ``own`` each place
    a message goes into that is a person's own, with that person (ADR-0411 §2:2).
    """

    facts: SayCheckFacts | None
    replies_into: frozenset[str]
    own: Mapping[str, str] = field(default_factory=dict)


@dataclass
class _Round:
    """The facts every call of one round is checked against.

    ``checks`` holds, by call id, each check a call reached, for the diagnostic record
    (ADR-0314 §4); ``None`` where the record is off, so nothing is noted. ``rounds`` are
    this activation's rounds the working set holds, the one being authorized included;
    ``stories`` are read once, the first time a call needs them.

    ``subject`` is whom the check runs for (ADR-0368 §7); ``unread`` is set where a read
    of the kinds' tables failed, after which no call of the round reads them again;
    ``made`` holds, by call id, the call's capability and what the check made of it,
    which its verdict carries once the round's verdicts are final.

    ``plans`` and ``story_store`` are the plan and story stores bound to the sight of
    the work whose round this is, every read of the round's checks made through them
    (ADR-0383 §7:7).

    ``mark`` is what the check of a send reads as the work's mark (ADR-0396 §4:2): the mark
    handed in, or, where the work carries none, the home's people of the records it writes,
    or no one where neither was handed in. ``reaching_named`` and ``card_line`` are the
    round's, as handed in.

    ``tables`` are the kinds' tables the check last read in the round, and ``holders``
    whose each thing it read is, by thing, both of which the worked-out check reads beside
    it; ``say`` is the round's worked-out check, ``None`` where nothing is worked out
    (ADR-0397 §7:2). No built check reads ``tables``, ``holders`` or ``say``.

    ``deciding`` is the round's check where ADR-0397's mode decides (§7:6), ``None`` where
    it counts; while it is set, ``say`` is ``None`` and nothing is counted.
    """

    activation_id: str
    read_outside: bool
    plans: Bound[PlanStore]
    story_store: Bound[StoryStore]
    rounds: tuple[PlanningRound, ...] = ()
    verdicts: list[CallVerdict] = field(default_factory=list)
    allowed: list[AllowedCall] = field(default_factory=list)
    checks: dict[str, list[dict[str, object]]] | None = None
    stories: tuple[str, ...] | None = None
    person: str | None = None
    tickets: frozenset[str] = frozenset()
    subject: CheckSubject = field(default_factory=CheckSubject)
    unread: bool = False
    made: dict[str, tuple[str, CallCheck]] = field(default_factory=dict)
    sink: MutableMapping[str, CallCheck] | None = None
    mark: PeopleSet = field(default_factory=PeopleSet.no_one)
    reaching_named: frozenset[str] | None = None
    card_line: PeopleSet | None = None
    tables: tuple[KindTable, ...] | None = None
    say: _SayCount | None = None
    holders: dict[str, str | None] = field(default_factory=dict)
    deciding: _Deciding | None = None

    def checked(self, call_id: str, capability: str, made: CallCheck) -> None:
        """Keep what the check made of a call, and write it to the sink where there is one."""
        self.made[call_id] = (capability, made)
        if self.sink is not None:
            self.sink[call_id] = made

    def note(self, call: ProposedCall, check: str, verdict: str, reason: str | None) -> None:
        """Note one check ``call`` reached, its verdict and its reason."""
        self.note_call(call.call_id, check, verdict, reason)

    def note_call(self, call_id: str, check: str, verdict: str, reason: str | None) -> None:
        """Note one check the call proposed under ``call_id`` reached."""
        if self.checks is None:
            return
        self.checks.setdefault(call_id, []).append(
            {"check": check, "verdict": verdict, "reason": reason}
        )


# --- the stage ---------------------------------------------------------------------------


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _new_decision_id() -> str:
    return f"decision:{uuid4().hex}"


def _new_effect_id() -> str:
    return f"effect:{uuid4().hex}"


def _is_delivered(effect: ActivationEffect) -> bool:
    """Whether ``effect`` is a message done, its position written (ADR-0306 §5:5)."""
    return (
        not effect.is_call
        and effect.outcome is ToolOutcome.SUCCEEDED
        and effect.position is not None
    )


def _ruled_verdict(
    call: ProposedCall, kind: Verdict, reason: str | None, decision: PermissionDecision
) -> CallVerdict:
    """A verdict on a call ruled under an approval, naming its deciding decision."""
    if kind is not Verdict.ALLOWED:
        _log.info("authorizing_call_not_allowed", stage="authorizing", verdict=kind.value)
    return CallVerdict(
        call.call_id, kind, reason=reason, decision_id=decision.id, effect_id=decision.effect
    )


def _not_done(call: ProposedCall, reason: str) -> CallVerdict:
    _log.info("authorizing_call_not_done", stage="authorizing")
    return CallVerdict(call.call_id, Verdict.NOT_DONE, reason=reason)


def _email_not_done(call: ProposedCall, reason: str) -> CallVerdict:
    """An email the tool's own checks stop, or one naming no account, which is refused."""
    _log.info("authorizing_call_not_done", stage="authorizing")
    return CallVerdict(
        call.call_id, Verdict.NOT_DONE, reason=reason, tool_check=reason != _NOT_AN_ACCOUNT
    )


def _broken(call: ProposedCall) -> CallVerdict:
    """A broken call: not done, as one its tool's own checks stop (ADR-0423 §3:2, §3:3).

    The call's sorting could not read it, or gave a kind its declaration does not name, so
    no table is read, no ruling sought and no ``PermissionDecision`` recorded (ADR-0364
    §6:2), and it never runs.
    """
    _log.info("authorizing_call_not_done", stage="authorizing", reason="broken")
    return CallVerdict(call.call_id, Verdict.NOT_DONE, reason=BROKEN_CALL, tool_check=True)


#: The recipient arguments of an email, in the order a coming back names them.
_RECIPIENTS: Final = (TO_ARGUMENT, CC_ARGUMENT, BCC_ARGUMENT)

#: What an email address looks like before its protocol's canonicaliser reads it: one
#: ``@`` between a local part and a domain, with no space.
_ADDRESS: Final = re.compile(r"[^@\s]+@[^@\s]+")


def _email_comes_back(
    arguments: Mapping[str, FrozenJson],
) -> str | dict[str, FrozenJson]:
    """Why an email runs nothing before it is ruled on, or the arguments it is ruled on.

    The email tool's own checks (ADR-0357 §6:1), before the ruling. Every recipient is an
    email address, and one that is not comes back saying an address is needed, nothing
    guessed (ADR-0364 §9:13). ``from`` names the account planning's check mapped from an
    ``L`` label, the person's own (§9:11). And the words' exact parts are read: an
    unclosed tag, a tag opened inside a marked part or a closing tag with none open comes
    back (§9:8); otherwise the words are ruled on, and sent, as the wording step renders
    them, the tags removed (§9:7, §9:9), so the person approves exactly what is sent.
    Whether the rest fits the schema is selection's, after this.

    Returns:
        The reason the call comes back not done, or its arguments as they are ruled on.
    """
    for argument in _RECIPIENTS:
        value = arguments.get(argument)
        recipients = [value] if isinstance(value, str) else value
        if not isinstance(recipients, list | tuple):
            continue
        for number, one in enumerate(recipients, 1):
            if isinstance(one, str) and _ADDRESS.fullmatch(one.strip()) is None:
                return (
                    f"{argument!r} recipient {number} is not an email address: an email goes "
                    "to an address, so name theirs"
                )
    sender = arguments.get(FROM_ARGUMENT)
    if sender is not None and sender != FROM_THE_PERSONS_ACCOUNT:
        return _NOT_AN_ACCOUNT
    ruled: dict[str, FrozenJson] = dict(arguments)
    words = arguments.get(WORDS_ARGUMENT)
    if isinstance(words, str):
        read = exact_words(words)
        if isinstance(read, str):
            return read
        ruled[WORDS_ARGUMENT] = reworded(read)
    return ruled


class AuthorizingStage:
    """Check each call of a round by rule, and record every ruling (ADR-0306 §4)."""

    def __init__(  # noqa: PLR0913 — one keyword per seam the checks read, the preference, and the clock and id sources
        self,
        *,
        registry: ToolRegistry,
        policy: ActionPolicy,
        trail: AuditTrail,
        stores: BoundStores,
        binder: EgressBinder | None = None,
        tables: PermissionTableStore | None = None,
        things: ThingRecordStore | None = None,
        identities: IdentityStore | None = None,
        preference: Preference | None = None,
        registered_search: frozenset[str] = frozenset(),
        registered_forecast: frozenset[str] = frozenset(),
        now: Callable[[], datetime] = _utcnow,
        new_decision_id: Callable[[], str] = _new_decision_id,
        new_effect_id: Callable[[], str] = _new_effect_id,
        diagnostics: DiagnosticSink | None = None,
        send_check: SendCheckMode = SendCheckMode.COUNT,
        say_check: SayCheckMode = SayCheckMode.COUNT,
    ) -> None:
        """Wire the stage to its seams.

        Args:
            registry: The tool registry selection reads.
            policy: The permission policy, built without goal authorizations and goal
                quotes (ADR-0306 §4:11).
            trail: The audit trail every ruling is recorded in and read back from.
            stores: The holder that binds stores for a pass (ADR-0383 §9:1), wired with
                the story, memory and plan stores, each read bound to the sight of the
                work whose round is authorized (§7:7): the story store the backstop's
                match is collected from (§5:10); the memory store the activation's record
                is read from; and the plan store whose records a ticket's checks and a
                pending request's are read from (ADR-0361 §2:8, §5:3), with the effects a
                deliberate repeat's claim would match (ADR-0321 §6:1).
            binder: The egress binding seam, or ``None`` where none is wired.
            tables: The table store the check reads the kinds' tables from, for each
                call's check (ADR-0418 §10:2); ``None`` where none is wired, and then no
                call is checked, which only a stage built to test the other checks is.
            things: The store of whose each thing is, which a call covered only by a
                grant that asks reads for whose yes it needs (ADR-0381 §6:1); ``None``
                where none is wired, and then every thing reads as no one's (§5:1).
            identities: The identity store each person requester's trusted entities are
                read from, by ``IdentityStore.trusted_by``, for ADR-0418 §6's check
                (§6:1, §6:4); ``None`` where none is wired, and then each person requester
                trusts no entity but the hub, which every requester trusts.
            preference: The deployment's tool preference sequence (ADR-0144 §4).
            registered_search: The ids of the tools that are this deployment's own
                registered search (ADR-0247 §4), whose calls carry ``closed_loop``.
            registered_forecast: The ids of the tools that are this deployment's own
                configured forecast read (ADR-0260 §6), whose calls carry
                ``forecast_reach``.
            now: The clock a decision's ``decided_at`` is read from.
            new_decision_id: Mints a decision's id.
            new_effect_id: Mints an effect record's id, before the ruling.
            diagnostics: The diagnostic record's write seam (ADR-0314 §4:4), or
                ``None`` where the record is off.
            send_check: Whether the check of a send decides or only counts (ADR-0396
                §9:1): fixed here, by the composition root, and read from no setting or
                running act. Counting, every send runs or asks as it does today.
            say_check: Whether ADR-0397's check for everyone in a work's say decides or
                only counts (§7:1): fixed here, by the composition root, read from no
                setting or running act, and kept as given. Counting, every call and message
                runs as built, and one whose worked-out outcome differs writes an event
                (§7:2, §7:3); deciding, the check takes the built one's place outside a
                ticket and the stand-in's hold is gone (§7:6, ADR-0398 §2:3, §6:6).
        """
        self._registry = registry
        self._policy = policy
        self._trail = trail
        self._stores = stores
        self._binder = binder
        self._tables = tables
        self._things = things
        self._identities = identities
        self._preference = Preference() if preference is None else preference
        self._registered_search = frozenset(registered_search)
        self._registered_forecast = frozenset(registered_forecast)
        self._now = checked_clock(now, owner="AuthorizingStage")
        self._new_decision_id = new_decision_id
        self._new_effect_id = new_effect_id
        self._diagnostics = diagnostics
        self._send_check = SendCheckMode(send_check)
        self._deciding = self._send_check is SendCheckMode.DECIDE
        self._say_check = SayCheckMode(say_check)

    @property
    def say_check(self) -> SayCheckMode:
        """The mode ADR-0397's check runs in, fixed at construction (§7:1), as it was given."""
        return self._say_check

    @property
    def send_check(self) -> SendCheckMode:
        """The mode the check of a send runs in, fixed at construction (ADR-0396 §9:1).

        Read by the engine as it is built, for whether ADR-0393 §4:4 has ended (§8:2).
        """
        return self._send_check

    async def authorize(self, given: RoundToAuthorize, *, sight: Sight) -> RoundAuthorization:
        """Check every call of ``given`` in the round's order, and its message.

        The round is revalidated and detached before the first ``await``, so every check
        reads one snapshot of it.

        Args:
            given: The recorded round, its calls and its message.
            sight: The sight of the work whose round this is, read by its caller from
                the pass and never made here (ADR-0383 §9:2): every read the round's
                checks make of the memory, story and plan stores is bound to it (§7:7).

        Returns:
            Each call's verdict, the calls acting may run, the stories' activations
            where an allowed call needs them, and the message's verdict.

        Raises:
            AuditError: If the trail refused a ruling's append, or handed back anything
                other than the decision written.
            MemoryStoreError: If the activation's record cannot be read.
            StoryStoreError: If the story store cannot be read, or pages it without end.
            Exception: Whatever the registry, the policies or the binder raised beyond
                the refusals handled here. Nothing has run.
        """
        snapshot = _detached_round(given)
        noting = self._diagnostics is not None
        grounds: list[OutsideGround] | None = [] if noting else None
        progress: list[_Round] = []
        try:
            decided = await self._authorized(
                snapshot, grounds, sight=sight, noting=noting, progress=progress
            )
        except Exception as exc:
            reached = progress[0] if progress else None
            await self._returned(snapshot, grounds, None, state=reached, failure=exc)
            raise
        await self._returned(snapshot, grounds, decided, state=progress[0])
        return decided

    async def _authorized(
        self,
        snapshot: RoundToAuthorize,
        grounds: list[OutsideGround] | None,
        *,
        sight: Sight,
        noting: bool,
        progress: list[_Round],
    ) -> RoundAuthorization:
        """Check every call of the detached round, and its message.

        The round's state joins ``progress`` once it exists, so a failure part-way is
        written with the checks it reached.
        """
        held = snapshot.working
        read_outside = await read_outside_content(
            # ADR-0383 §7:7: the activation's record, read by the work's sight.
            self._stores.memory(sight),
            snapshot.activation_id,
            working=replace(held, rounds=(*held.rounds, snapshot.round)),
            grounds=grounds,
        )
        # ADR-0397 §7:6: the mode, read once for the round; deciding, nothing is counted.
        deciding = (
            _Deciding(
                facts=snapshot.say_check,
                replies_into=_replies_deciding(snapshot),
                own=snapshot.own_places,
            )
            if self._say_check is SayCheckMode.DECIDE
            else None
        )
        counts = deciding is None and self._tables is not None
        state = _Round(
            activation_id=snapshot.activation_id,
            read_outside=read_outside,
            plans=self._stores.plans(sight),
            story_store=self._stores.stories(sight),
            rounds=(*held.rounds, snapshot.round),
            checks={} if noting else None,
            person=snapshot.person,
            tickets=snapshot.tickets,
            subject=snapshot.check_for,
            sink=snapshot.check_sink,
            mark=_marked(snapshot),
            reaching_named=snapshot.reaching_named,
            card_line=snapshot.card_line,
            say=_say_count(snapshot, sight) if counts else None,
            deciding=deciding,
        )
        progress.append(state)
        for one in snapshot.calls:
            await self._check(one, state, snapshot)
        _held_by_this_rounds_requests(state)
        stories: tuple[str, ...] = ()
        if any(not one.call.request.tool.safe_to_repeat for one in state.allowed):
            stories = await self._stories_of(state)
        if snapshot.message is not None and deciding is not None:
            # ADR-0397 §6:4, §3:6: checked as a ``send_text`` into its place, never asked.
            message: MessageVerdict | None = await self._own_message(
                snapshot, snapshot.message, state
            )
        else:
            message = (
                None
                if snapshot.message is None
                else self._message_sent(
                    self._message(snapshot, snapshot.message), snapshot.message, state
                )
            )
        if snapshot.message is not None and deciding is None:
            # ADR-0397 §6:4, §7:2: the round's own message, which the built check does not
            # reach, worked out as a ``send_text`` into its place, never asked (§3:6).
            self._say_counted(
                state, TEXT_CALL, built=BuiltOutcome.ALLOWED, message=snapshot.message
            )
        call_messages: list[MessageVerdict] = []
        for text in snapshot.call_messages:
            # ADR-0408 §5:1: a ticket's text is checked as a ticket's, every other as built.
            checking = (
                self._call_message(snapshot, text, state)
                if text.ticket is None
                else self._ticket_message(snapshot, text, state)
            )
            call_messages.append(await checking)
        verdicts = tuple(
            one if one.call_id not in state.made else replace(one, check=state.made[one.call_id][1])
            for one in state.verdicts
        )
        return RoundAuthorization(
            activation_id=snapshot.activation_id,
            round_id=snapshot.round.id,
            verdicts=verdicts,
            allowed=tuple(state.allowed),
            story_activations=stories,
            message=message,
            call_messages=tuple(call_messages),
            read_outside_content=read_outside,
        )

    async def _returned(
        self,
        snapshot: RoundToAuthorize,
        grounds: list[OutsideGround] | None,
        decided: RoundAuthorization | None,
        *,
        state: _Round | None = None,
        failure: Exception | None = None,
    ) -> None:
        """Write what authorizing made of the round, or how far it got (ADR-0314 §4)."""

        def body() -> dict[str, object]:
            checks = {} if state is None or state.checks is None else state.checks
            verdicts = {} if decided is None else {one.call_id: one for one in decided.verdicts}
            calls: list[dict[str, object]] = []
            for one in snapshot.calls:
                call_id = one.call.call_id
                verdict = verdicts.get(call_id)
                calls.append(
                    {
                        "call_id": call_id,
                        "name": one.call.name,
                        "checks": checks.get(call_id, []),
                        "verdict": None if verdict is None else verdict.verdict.value,
                        "reason": None if verdict is None else verdict.reason,
                    }
                )
            returned: dict[str, object] = {"round": snapshot.round.id, "calls": calls}
            message = None if decided is None else decided.message
            if message is not None:
                returned["message"] = {
                    "place": message.place,
                    "allowed": message.allowed,
                    "reason": message.reason,
                }
            if decided is not None and decided.call_messages:
                returned["call_messages"] = [
                    {
                        "call_id": one.call_id,
                        "place": one.place,
                        "allowed": one.allowed,
                        "reason": one.reason,
                    }
                    for one in decided.call_messages
                ]
            if state is not None:
                returned["read_outside_content"] = state.read_outside
            returned["grounds"] = [
                {"ground": one.ground, "record": one.record} for one in grounds or ()
            ]
            if failure is not None:
                returned["failure"] = failure_body(failure)
            return returned

        await write_diagnostic(
            self._diagnostics, DiagnosticSource.AUTHORIZING, DiagnosticKind.RETURNED, body
        )

    async def _check(self, one: CallToAuthorize, state: _Round, snapshot: RoundToAuthorize) -> None:
        """Select, rule, record, and apply the checks after the policy, for one call.

        A ticket (ADR-0361 §5:2) and a ``request_approval`` (§2:3) each take their own
        path first; every other call is checked as every call is.
        """
        if one.ticket is not None:
            await self._check_ticket(one, state)
            return
        if one.call.name == REQUEST_APPROVAL_CAPABILITY:
            await self._check_request(one, state, snapshot)
            return
        if one.call.name == EMAIL_CAPABILITY:
            # ADR-0357 §6:1, ADR-0364 §9:7-§9:13: the email tool's own checks, before the
            # ruling, and the words it is ruled on.
            back = _email_comes_back(one.call.arguments)
            if isinstance(back, str):
                state.note(one.call, "email", Verdict.NOT_DONE.value, back)
                state.verdicts.append(_email_not_done(one.call, back))
                return
            one = replace(
                one,
                call=ProposedCall(call_id=one.call.call_id, name=one.call.name, arguments=back),
            )
        selected = await self._selected(one.call, state)
        if isinstance(selected, CallVerdict):
            state.note(one.call, "selection", selected.verdict.value, selected.reason)
            state.verdicts.append(selected)
            return
        state.note(one.call, "selection", "passed", None)
        ruled = await self._ruled(one.call, selected, state)
        if isinstance(ruled, CallVerdict):
            state.note(one.call, "request", ruled.verdict.value, ruled.reason)
            state.verdicts.append(ruled)
            return
        verdict = await self._after_the_policy(one.call, ruled, state)
        tool = ruled.request.tool
        repeat = one.deliberate_repeat and not tool.safe_to_repeat
        if (
            verdict.verdict is Verdict.ALLOWED
            and repeat
            and await self._matches_unknown(ruled.request, state)
        ):
            # ADR-0321 §6:1: the claim would refuse it as already done; it needs you.
            state.note(one.call, "repeat", Verdict.NEEDS_YOU.value, _UNKNOWN_REPEAT)
            verdict = replace(verdict, verdict=Verdict.NEEDS_YOU, reason=_UNKNOWN_REPEAT)
        if verdict.verdict is not Verdict.NOT_DONE:
            verdict = await self._needing_you(one.call, verdict, ruled.request, state)
        # ADR-0396 §4:1: the check of a send, last of the call's checks.
        verdict = self._call_sent(one.call, ruled.request, verdict, state)
        state.verdicts.append(verdict)
        if verdict.verdict is Verdict.ALLOWED:
            state.allowed.append(
                AllowedCall(
                    ToolCall(request=ruled.request, decision=ruled.decision),
                    deliberate_repeat=repeat,
                )
            )

    async def _needing_you(
        self, call: ProposedCall, verdict: CallVerdict, request: ActionRequest, state: _Round
    ) -> CallVerdict:
        """A call identical to one a pending request holds waits on its card (ADR-0361 §2:8).

        Whether the fresh checks would allow it or need the person: a call allowed now
        that ran while its request waited would run again on the ticket a tap grants
        (ADR-0321 §4:12 as ADR-0361 §11 amends it). A refusal stays a refusal, and a call
        that runs under a ticket never reaches here.
        """
        if await self._waiting_on_a_card(request, state):
            _log.info("authorizing_call_already_requested", stage="authorizing")
            state.note(call, "requested", "waiting", ALREADY_ON_A_CARD)
            return replace(verdict, verdict=Verdict.NEEDS_YOU, reason=ALREADY_ON_A_CARD)
        return verdict

    async def _waiting_on_a_card(self, request: ActionRequest, state: _Round) -> bool:
        """Whether a pending request for the person holds this very call (ADR-0361 §2:8).

        The same capability, values and binding, not yet expired. A store that cannot
        be read is no answer that none waits, so the call goes back needing the person.
        """
        if state.person is None:
            return False
        try:
            asked = RequestedCall(
                tool=request.tool, values=request.parameters, binding=request.egress_binding
            )
            pending = await state.plans.person_approval_requests(
                state.person, [ApprovalRequestState.PENDING]
            )
        except ValidationError, ValueError:
            return False
        except PlanningError:
            _log.warning("authorizing_requests_unread", stage="authorizing")
            return True
        now = self._now()
        declared = await self._declared_by_name()
        for one in pending:
            # ADR-0364 §8:6: a request written under an old name holds the new tool's call.
            held = translated(one.call, declared)
            if one.expires_at > now and not isinstance(held, Void) and held.same_call(asked):
                return True
        return False

    async def _selected(self, call: ProposedCall, state: _Round) -> _Selected | CallVerdict:
        """Bind ``call`` to one tool, its hub-filled arguments added (ADR-0144, ADR-0254 §3)."""
        offered = await self._offered(call, state)
        if isinstance(offered, CallVerdict):
            return offered
        candidates, parameters = offered
        eligibility = eligible_candidates(parameters, candidates)
        if eligibility.failure is not None:
            return _not_done(call, _UNCHECKABLE)
        if not eligibility.eligible:
            return _not_done(call, _NO_FIT)
        selection = select(eligibility.eligible, self._preference)
        if selection.tool is None:
            return _not_done(call, _TIED)
        return _Selected(tool=selection.tool, parameters=parameters)

    async def _offered(
        self, call: ProposedCall, state: _Round
    ) -> tuple[list[ToolDefinition], dict[str, FrozenJson]] | CallVerdict:
        """The capability's tools, which must declare alike, and the call's whole arguments.

        The hub fills every argument the declaration names ``system_supplied``, before the
        fit test, and a call whose own arguments name one is refused (ADR-0254 §3).
        """
        candidates = await self._registry.find(call.name)
        if not candidates:
            return _not_done(call, _NO_TOOL)
        first = candidates[0]
        if any(_declared(other) != _declared(first) for other in candidates[1:]):
            return _not_done(call, _DISAGREE)
        arguments: dict[str, FrozenJson] = dict(call.arguments)
        if model_supplied_keys(arguments, first):
            return _not_done(call, _HUB_FILLS)
        fills = self._filled(list(first.system_supplied), state)
        if fills is None:
            return _not_done(call, _UNFILLABLE)
        return list(candidates), {**arguments, **fills}

    @staticmethod
    def _filled(keys: Sequence[str], state: _Round) -> Mapping[str, FrozenJson] | None:
        """The values the hub fills for ``keys``, or ``None`` where it cannot fill one."""
        known: dict[str, FrozenJson] = {
            EPISODE_ARGUMENT: episode_address(state.activation_id),
            OUTSIDE_CONTENT_ARGUMENT: state.read_outside,
        }
        if any(key not in known for key in keys):
            return None
        return {key: known[key] for key in keys}

    async def _ruled(
        self, call: ProposedCall, selected: _Selected, state: _Round, *, keep: bool = True
    ) -> _Ruled | CallVerdict:
        """Bind the egress, build the request, check it, ask the policy, record the ruling.

        **The check runs first** of ADR-0306 §4:1's checks, and decides (ADR-0367 §4:5),
        once the call is bound, since a call's thing may be the account it is bound to
        (ADR-0376 §2:3). A call it leaves not done is not ruled on: no policy is asked and
        nothing is recorded in the trail (§4:2). One it allows resting on a made grant is
        ruled on carrying that grant (``ActionRequest.rests_on``, ADR-0379 §4:1); one that
        needs a yes is ruled on as any call, and needs the person unless the policy denies
        it. ``keep`` is off for the call a ``request_approval`` asks about, whose check
        decides whether it is asked about while the episode keeps ``request_approval``'s
        own. Where ADR-0397's mode decides, :meth:`_worked` runs the check for everyone in
        the work's say at the level of its context and :meth:`_decided_by` decides by it.

        **The kind's carried fact is written here, as the old path writes it**
        (ADR-0247 §4, ADR-0260 §6): ``closed_loop`` exactly for a call to this
        deployment's own registered search, and ``forecast_reach`` exactly for a call to
        its configured forecast read, each decided by the selected tool being the one the
        deployment registered and never by a value a model wrote. The policy reaches
        ADR-0247 §2's configured-provider route only through it, so ADR-0247 §3's
        exception, which the stand-in keeps (ADR-0306 §4:4), holds for the phases' calls.
        """
        tool = selected.tool
        parameters: Mapping[str, FrozenJson] = selected.parameters
        binding: EgressBinding | None = None
        if self._binder is not None:
            try:
                bound = await self._binder.bind(
                    tool,
                    parameters=selected.parameters,
                    provenance=CarriedProvenance(
                        spans={},
                        planned_with_external_content=state.read_outside,
                        coverage=SpanCoverage.MODEL_ON_EVERY_PATH,
                        closed_loop=str(tool.id) in self._registered_search,
                        forecast_reach=str(tool.id) in self._registered_forecast,
                    ),
                )
            except EgressBindingError:
                return _not_done(call, _UNBINDABLE)
            if bound is not None:
                tool, parameters, binding = bound.tool, bound.parameters, bound.binding
        try:
            request = ActionRequest(tool=tool, parameters=parameters, egress_binding=binding)
        except ValidationError, ValueError:
            return _not_done(call, _MALFORMED)
        # ADR-0418 §4:5, ADR-0423 §3:2, §3:3: sorted into its kind before any table is read.
        kind = sorted_kind(request.tool, request.parameters)
        if self._checks(state) and isinstance(kind, Broken):
            state.note(call, "kind", Verdict.NOT_DONE.value, BROKEN_CALL)
            return _broken(call)
        kind = None if isinstance(kind, Broken) else kind
        thing = call_thing(str(request.tool.capability), binding=request.egress_binding)
        worked: WorkedOut | None = None
        made: CallCheck | None
        if state.deciding is not None:
            # ADR-0397 §7:6: the check for everyone in the work's say decides, at the level
            # of its context, the call a ``request_approval`` asks about included (§2:1).
            made, worked = await self._worked(call.call_id, request.tool, kind, state, keep=keep)
            decided = await self._decided_by(made, worked, state, thing=thing)
        else:
            made = await self._check_kind(call.call_id, request.tool, kind, state, keep=keep)
            decided = await self._decided(made, state, thing=thing)
        if keep and state.deciding is None and _ran(made):
            # ADR-0397 §7:2: worked out beside the built check, which it changes nothing of.
            worked = self._say_counted(
                state,
                request.tool,
                built=_built(decided.verdict),
                kind=kind,
                thing=thing,
                mark=self._call_send(request, state) is SendCheckOutcome.BEYOND_THE_MARK,
            )
        if decided.verdict is Verdict.NOT_DONE:
            return _not_done(call, decided.reason or _CHECK_FAILED)
        if decided.rests_on is not None:
            request = ActionRequest(
                tool=request.tool,
                parameters=request.parameters,
                egress_binding=request.egress_binding,
                rests_on=decided.rests_on,
            )
        effect_id = self._new_effect_id() if gets_effect_record(request.tool) else None
        ruling = await self._policy.decide(_detached_request(request))
        # Noted as the policy answers, so a check reached is in the record even where
        # appending its ruling to the trail then fails (ADR-0314 §4).
        state.note(call, "policy", ruling.outcome.value, ruling.reason)
        decision = await self._recorded(request, ruling, effect_id)
        yes = decided.reason if decided.verdict is Verdict.NEEDS_YOU else None
        return _Ruled(
            request=request, decision=decision, effect_id=effect_id, yes=yes, worked=worked
        )

    async def _recorded(
        self,
        request: ActionRequest,
        ruling: PermissionRuling,
        effect_id: str | None,
        *,
        resolves: str | None = None,
        shown: _Shown | None = None,
    ) -> PermissionDecision:
        """Bind the ruling to its request, append it, and read it back (ADR-0037 §2-§3).

        Where ``shown`` is given the decision names its approval and the part this call
        is (ADR-0321 §4:8); ``resolves`` names the confirm a route (a) decision answers
        (§4:7).

        Raises:
            AuditError: If the trail refused the append, holds nothing under the id, or
                holds anything other than the decision written.
        """
        decision = PermissionDecision.from_request(
            request,
            ruling,
            id=self._new_decision_id(),
            decided_at=self._now(),
            resolves=resolves,
            effect=effect_id,
            approval=None if shown is None else shown.approval,
        )
        await self._trail.record(decision)
        recorded = await self._trail.get(decision.id)
        if recorded is None or recorded.id != decision.id or recorded != decision:
            msg = "the trail does not hold the decision that was recorded"
            raise AuditError(msg)
        return recorded

    async def _after_the_policy(  # noqa: C901 — ADR-0306 §4:1's checks after the policy, in order, each able to end the ruling
        self, call: ProposedCall, ruled: _Ruled, state: _Round
    ) -> CallVerdict:
        """The policy's ruling, the check's yes, then the stand-in.

        ADR-0306 §4:1 to §4:9. A deny refuses whatever the check said (ADR-0367 §4:5); a
        call the check has need a yes needs the person, as a confirm does (ADR-0379 §3:3).
        **The register's rules are retired** (ADR-0418 §6:20): every email and each of the
        person model's calls starts with its kind's default row at ``confirmed`` instead
        (ADR-0415 §5:1), and a ``remember``'s *confirm* is a kind of its own (§5:3).
        """
        decision = ruled.decision

        def verdict(kind: Verdict, reason: str | None = None) -> CallVerdict:
            if kind is not Verdict.ALLOWED:
                _log.info("authorizing_call_not_allowed", stage="authorizing", verdict=kind.value)
            return CallVerdict(
                call.call_id,
                kind,
                reason=reason,
                decision_id=decision.id,
                effect_id=ruled.effect_id,
            )

        outcome = decision.ruling.outcome
        if outcome is PermissionOutcome.DENY:
            return verdict(Verdict.NOT_DONE, _DENIED)
        tool = ruled.request.tool
        # ADR-0398 §2:3, §2:4: where ADR-0397's check decides, the stand-in's hold is gone,
        # and no rule here reads for a call whether the activation read outside content.
        standing = state.deciding is None
        binding = ruled.request.egress_binding
        carried = isinstance(binding, EgressBinding) and binding.planned_with_external_content
        if standing and carried and outcome is PermissionOutcome.CONFIRM:
            # ADR-0398 §6:4: the lineage floor holds it (ADR-0181 §5:2), counted.
            self._hold_counted(HeldBy.LINEAGE_FLOOR, ruled, state)
        if ruled.yes is not None:
            # ADR-0379 §3:3, ADR-0361 §2:4: the check has it need the person's yes.
            return verdict(Verdict.NEEDS_YOU, ruled.yes)
        if outcome is PermissionOutcome.CONFIRM:
            return verdict(Verdict.NEEDS_YOU, _CONFIRM)
        if standing and tool.leaves_hub and state.read_outside and not carried:
            state.note(call, "stand_in", Verdict.NEEDS_YOU.value, _STAND_IN)
            # ADR-0398 §6:4: the stand-in's hold, counted.
            self._hold_counted(HeldBy.STAND_IN, ruled, state)
            return verdict(Verdict.NEEDS_YOU, _STAND_IN)
        if standing and tool.leaves_hub:
            state.note(call, "stand_in", "passed", None)
        if tool.capability == REMEMBER_CAPABILITY:
            remembered = self._candidate(ruled, call, state)
            if remembered is not None:
                kind, reason = remembered
                return verdict(kind, reason)
        return verdict(Verdict.ALLOWED)

    @staticmethod
    def _candidate(ruled: _Ruled, call: ProposedCall, state: _Round) -> tuple[Verdict, str] | None:
        """Where a ``remember`` that records a candidate stops (ADR-0329 §5:2-§5:3, §5:6).

        No ``MemoryPolicy``: a candidate writes no memory. It is claimed under an effect
        record, which is what a candidate is joined to (§3:3), and read as a candidate,
        or it is not done. *Confirm* is no rule that asks any more (ADR-0418 §6:20): a call
        setting it is sorted into ``with_confirm``, whose rows ask (ADR-0415 §5:3).
        """
        if ruled.effect_id is None:
            state.note(call, "candidate", Verdict.NOT_DONE.value, _UNCLAIMED_MEMORY)
            return Verdict.NOT_DONE, _UNCLAIMED_MEMORY
        try:
            candidate_of(ruled.request.parameters)
        except ValueError:
            state.note(call, "candidate", Verdict.NOT_DONE.value, _MALFORMED)
            return Verdict.NOT_DONE, _MALFORMED
        return None

    # --- asking, and running a ticket (ADR-0361 §2, §5) ---------------------------------

    async def _check_request(  # noqa: C901, PLR0911 — each way the nested call is refused is a return of its own
        self, one: CallToAuthorize, state: _Round, snapshot: RoundToAuthorize
    ) -> None:
        """Rule a ``request_approval`` call by the call it asks about (ADR-0361 §2:3, §2:9).

        ``request_approval`` is checked as a call of its own first, and its verdict records
        that check (ADR-0379 §3:2): where it is not allowed, nothing is asked. The nested
        call is then selected, checked and ruled as every call is (ADR-0306 §4:1). Where the
        check leaves it not done, a limit or no grant covering it or its thing being no
        one's (ADR-0381 §5:2), where the policy denies it, or where no tool takes it, the
        request is not written, and the call comes back not allowed and not to be asked
        about (ADR-0321 §2:10's second case). Otherwise the request is written, whether or
        not the ruling needs the person: planning may narrow what runs freely, never widen
        it. ``request_approval`` itself never needs the person and the stand-in never
        applies to it, so its own decision is an allow resting on that ruling, naming the
        effect record its write claims, and the grant the owner made that its own check
        rests on, where it rests on one (ADR-0367 §4:6). A ``send_text`` call takes
        :meth:`_check_asked_text` (ADR-0408 §3).
        """
        call = one.call
        nested = nested_call(call.arguments)
        if nested is None:
            state.note(call, "request", Verdict.NOT_DONE.value, _MALFORMED)
            state.verdicts.append(_not_done(call, _MALFORMED))
            return
        capability, arguments = nested
        if capability == TEXT_CAPABILITY:
            await self._check_asked_text(one, arguments, state, snapshot)
            return
        held = call.arguments.get(CALL_ARGUMENT)
        # ADR-0361 §2:6, ADR-0364 §10:2: planning hands its nested call's mark and *looking
        # for* beside the call; a call recorded before carried the mark in it.
        marked = one.nested_repeat or (
            isinstance(held, Mapping) and held.get(NESTED_REPEAT_KEY) is True
        )
        inner = ProposedCall(call_id=call.call_id, name=capability, arguments=arguments)
        if capability == EMAIL_CAPABILITY:
            back = _email_comes_back(inner.arguments)
            if isinstance(back, str):
                state.note(call, "email", Verdict.NOT_DONE.value, back)
                state.verdicts.append(_email_not_done(call, back))
                return
            inner = ProposedCall(call_id=call.call_id, name=capability, arguments=back)
        selected = await self._selected(inner, state)
        if isinstance(selected, CallVerdict):
            state.note(call, "selection", selected.verdict.value, selected.reason)
            state.verdicts.append(_not_done(call, _not_asked(selected.reason)))
            return
        own = await self._selected(call, state)
        if isinstance(own, CallVerdict):
            state.verdicts.append(own)
            return
        # ADR-0379 §3:2: ``request_approval`` is a call of its own, checked as one, first.
        asking = await self._asking(call.call_id, own.tool, state)
        if asking.verdict is not Verdict.ALLOWED:
            reason = _NOT_ASKABLE if asking.verdict is Verdict.NEEDS_YOU else asking.reason
            state.note(call, "request", Verdict.NOT_DONE.value, reason)
            state.verdicts.append(_not_done(call, reason or _NOT_ASKABLE))
            return
        ruled = await self._ruled(inner, selected, state, keep=False)
        if isinstance(ruled, CallVerdict):
            state.note(call, "request", ruled.verdict.value, ruled.reason)
            # ADR-0423 §3:2: a nested broken call comes back as one its tool's own checks
            # stop, as the same call made directly does.
            state.verdicts.append(
                replace(_not_done(call, _not_asked(ruled.reason)), tool_check=ruled.tool_check)
            )
            return
        verdict = await self._after_the_policy(inner, ruled, state)
        if verdict.verdict is Verdict.NOT_DONE:
            state.verdicts.append(
                CallVerdict(
                    call.call_id,
                    Verdict.NOT_DONE,
                    reason=_not_asked(verdict.reason),
                    decision_id=verdict.decision_id,
                )
            )
            return
        # ADR-0396 §4:1, §5:3: the call asked about is checked as a send as a call made
        # would be, and the card, before its request is written.
        asked = self._asked_sent(inner, ruled.request, verdict, state)
        if isinstance(asked, CallVerdict):
            state.verdicts.append(
                CallVerdict(
                    call.call_id,
                    Verdict.NOT_DONE,
                    reason=_not_asked(asked.reason),
                    decision_id=asked.decision_id,
                )
            )
            return
        try:
            requested = RequestedCall(
                tool=ruled.request.tool,
                values=ruled.request.parameters,
                binding=ruled.request.egress_binding,
                deliberate_repeat=marked and not ruled.request.tool.safe_to_repeat,
                looking_for=(
                    one.nested_looking_for
                    if ruled.request.tool.result is CapabilityResult.MAY_CARRY_OUTSIDE_TEXT
                    else None
                ),
            )
        except ValidationError, ValueError:
            state.verdicts.append(_not_done(call, _MALFORMED))
            return
        await self._request_allowed(one, own, asking, requested, state, off_the_line=asked)

    async def _request_allowed(  # noqa: PLR0913 — the call, its own selection and check, the call it asks about, the round, and its card
        self,
        one: CallToAuthorize,
        own: _Selected,
        asking: _Decided,
        requested: RequestedCall,
        state: _Round,
        *,
        off_the_line: bool,
    ) -> None:
        """Allow a ``request_approval``, resting on the ruling of the call it asks about.

        Its own decision is an allow naming the effect record its write claims, and the
        grant the owner made that its own check rests on, where it rests on one (ADR-0367
        §4:6); the request it writes records ``requested``.
        """
        call = one.call
        try:
            # ADR-0367 §4:6: where its own check rests on a grant the owner made, its own
            # request and ruling name that grant, which the trail resolves.
            request = ActionRequest(
                tool=own.tool, parameters=own.parameters, rests_on=asking.rests_on
            )
        except ValidationError, ValueError:
            state.verdicts.append(_not_done(call, _MALFORMED))
            return
        effect_id = self._new_effect_id()
        ruling = PermissionRuling(
            outcome=PermissionOutcome.ALLOW,
            reason=_RULED_BY_ITS_CALL,
            authorised_by=asking.rests_on,
        )
        state.note(call, "request", Verdict.ALLOWED.value, None)
        decision = await self._recorded(request, ruling, effect_id)
        state.verdicts.append(_ruled_verdict(call, Verdict.ALLOWED, None, decision))
        state.allowed.append(
            AllowedCall(
                ToolCall(request=request, decision=decision),
                deliberate_repeat=one.deliberate_repeat,
                requested=requested,
                off_the_line=off_the_line,
            )
        )

    async def _check_asked_text(  # noqa: PLR0911 — each way the text is not asked about is a return of its own
        self,
        one: CallToAuthorize,
        arguments: Mapping[str, FrozenJson],
        state: _Round,
        snapshot: RoundToAuthorize,
    ) -> None:
        """Rule a ``request_approval`` whose call is a ``send_text`` (ADR-0408 §2:2, §3).

        The text is the one the phases read in the asking work, its ``L`` label resolved to
        the place it names (§3:1); one they could not read comes back as they said, not
        done or refused, writing nothing (§3:2). ``request_approval`` is checked as a call
        of its own first (ADR-0379 §3:2). The text is then ruled as a direct ``send_text``
        call into that place would be (:meth:`_text_ruled`): where that leaves it not done,
        rather than needing a yes, no request is written, saying why (§3:2). A request is
        written only for a place a card can name apart from every other (§3:6, §3:7), and
        its card is checked as a send as any request's is (ADR-0396 §5:3). No policy rules
        the text: it is a message, never selected or ruled on as a call (ADR-0356 §7:7).
        The request records the place, set here by code; the ``L`` label stays in its
        values as planning sent it (§3:5).
        """
        call = one.call
        asked = one.asked_text
        message = None if asked is None else asked.message
        if asked is None or message is None:
            reason = _MALFORMED if asked is None or asked.refused is None else asked.refused
            state.note(call, "text", Verdict.NOT_DONE.value, reason)
            state.verdicts.append(
                CallVerdict(
                    call.call_id,
                    Verdict.NOT_DONE,
                    reason=reason,
                    tool_check=asked is not None and asked.tool_check,
                )
            )
            return
        own = await self._selected(call, state)
        if isinstance(own, CallVerdict):
            state.verdicts.append(own)
            return
        # ADR-0379 §3:2: ``request_approval`` is a call of its own, checked as one, first.
        asking = await self._asking(call.call_id, own.tool, state)
        if asking.verdict is not Verdict.ALLOWED:
            refused = _NOT_ASKABLE if asking.verdict is Verdict.NEEDS_YOU else asking.reason
            state.note(call, "request", Verdict.NOT_DONE.value, refused)
            state.verdicts.append(_not_done(call, refused or _NOT_ASKABLE))
            return
        ruled = await self._text_ruled(snapshot, message, state, asked=True)
        if ruled.verdict is Verdict.NOT_DONE:
            state.note(call, "request", Verdict.NOT_DONE.value, ruled.reason)
            # ADR-0423 §3:2: a broken text comes back as one its tool's own checks stop, as
            # the same text sent directly does.
            state.verdicts.append(
                replace(_not_done(call, _not_asked(ruled.reason)), tool_check=ruled.broken)
            )
            return
        if message.place is None or message.place not in snapshot.card_places:
            state.note(call, "request", Verdict.NOT_DONE.value, _REQUEST_NOT_ASKED_THERE)
            state.verdicts.append(_not_done(call, _REQUEST_NOT_ASKED_THERE))
            return
        # ADR-0396 §5:3: the card, checked as a send before it is posted.
        carded = self._card_checked(
            call,
            CallVerdict(call.call_id, ruled.verdict, reason=ruled.reason),
            state,
            asks_the_marks_yes=ruled.beyond,
        )
        if isinstance(carded, CallVerdict):
            state.verdicts.append(_not_done(call, _not_asked(carded.reason)))
            return
        try:
            requested = RequestedCall(tool=TEXT_CALL, values=arguments, place=message.place)
        except ValidationError, ValueError:
            state.verdicts.append(_not_done(call, _MALFORMED))
            return
        await self._request_allowed(one, own, asking, requested, state, off_the_line=carded)

    async def _asking(self, call_id: str, tool: ToolDefinition, state: _Round) -> _Decided:
        """``request_approval``'s own check: none, so it is allowed (ADR-0418 §4:2, §4:3).

        ``request_approval`` names no kind and is never checked on its own kinds, its
        nested call being checked as its own kind (ADR-0415 §2:4, ADR-0361 §2:9): what it
        asks about is what decides whether it is asked about. So nothing is read, recorded
        or counted for it here, and it rests on no row.
        """
        del call_id, tool, state
        return _Decided(Verdict.ALLOWED)

    async def _check_ticket(self, one: CallToAuthorize, state: _Round) -> None:
        """Run a ticket's call under its approval, or refuse it saying why (ADR-0361 §5:3).

        Refused, not done, unless every check holds; it is never run as an ordinary call.
        """
        ticketed = await self._ticket_shown(one, state)
        if isinstance(ticketed, str):
            state.note(one.call, "ticket", "failed", ticketed)
            state.verdicts.append(_not_done(one.call, ticketed))
            return
        state.note(one.call, "ticket", "held", None)
        await self._check_approved(one, ticketed, state)

    async def _ticket_held(  # noqa: PLR0911 — each of §5:3's checks is a return of its own
        self, request_id: str | None, state: _Round
    ) -> tuple[ApprovalRequest, ApprovalTap] | str:
        """Check §5:3's facts of a ticket against the records, read afresh (ADR-0361 §5:3).

        The label named a ticket this round was shown (planning's check); here, read
        afresh from the plan store, the request was approved by its person, the activation
        calling holds the approval's input (§5:6), the ticket is unused and not void, and
        it has not expired. Each failing check is said in words planning reads. A ticket's
        call and a ticket's text (ADR-0408 §5:2) are each checked so.

        Returns:
            The request and its tap where every check holds; otherwise why not.
        """
        if request_id is None or request_id not in state.tickets:
            return _TICKET_NOT_HELD
        try:
            found = await state.plans.approval_requests([request_id])
        except PlanningError:
            _log.warning("authorizing_ticket_unread", stage="authorizing")
            return _TICKET_UNREAD
        request = found[0] if found else None
        answer = None if request is None else request.answer
        if (
            request is None
            or answer is None
            or request.state is not ApprovalRequestState.APPROVED
            or state.person is None
            or request.person != state.person
        ):
            return _TICKET_NOT_GRANTED
        if request.ticket is TicketState.USED:
            return _TICKET_USED
        if request.ticket is not TicketState.HELD:
            return _TICKET_VOID
        if self._now() >= request.expires_at:
            return _TICKET_EXPIRED
        return request, answer

    async def _ticket_shown(self, one: CallToAuthorize, state: _Round) -> _Shown | str:
        """Check §5:3's facts against the records, and rebuild the ticket's call (§5:2).

        :meth:`_ticket_held` checks the ticket. The call is then rebuilt from the
        request's: its declaration still offered, its values its own, its binding through
        ``EgressBinder.rebind`` (§5:2, ADR-0321 §4:2, §4:16).

        Returns:
            The rebuilt call and the tap's approval where every check holds; otherwise
            why not.
        """
        held_ticket = await self._ticket_held(one.ticket, state)
        if isinstance(held_ticket, str):
            return held_ticket
        request, answer = held_ticket
        # ADR-0364 §8:6: a ticket written under an old name is read as the new tool's call.
        held = translated(request.call, await self._declared_by_name())
        if isinstance(held, Void) or one.call.name != held.tool.capability:
            return _TICKET_NOT_THE_CALL
        rebuilt = await self._rebuilt(held)
        if rebuilt is None:
            return _TICKET_NOT_THE_CALL
        approval = Approval(
            who=answer.who,
            how=TapOnCard(
                request=request.id,
                activation_id=request.activation_id,
                round=request.round,
                expires_at=request.expires_at,
            ),
            given=ApprovalGiven(activation_id=state.activation_id, at=answer.at),
            ends=ApprovalEnd.WHEN_USED_OR_EXPIRED,
        )
        return _Shown(
            approval=approval,
            request=rebuilt,
            tap=answer,
            repeat=held.deliberate_repeat,
            recorded=str(request.call.tool.capability),
        )

    async def _declared_by_name(self) -> Callable[[str], ToolDefinition | None]:
        """Each capability's first declaration the registry offers, by its name."""
        found: dict[str, ToolDefinition] = {}
        for one in sorted(await self._registry.all_tools(), key=lambda tool: str(tool.id)):
            found.setdefault(str(one.capability), one)
        return found.get

    async def _rebuilt(self, asked: RequestedCall) -> ActionRequest | None:
        """The call a request holds, rebuilt from its record, or ``None`` where it differs.

        The registry must still offer the very declaration the card showed, and the
        values recorded with the request are the values it sends, whatever the proposal
        carries beside the label (ADR-0361 §5:2, ADR-0321 §4:2). Its binding comes through
        ``EgressBinder.rebind``, which re-derives it and refuses one unequal to the
        binding shown (§4:16), so the coverage is the binding that was shown, never one
        derived over the proposal's arguments (#2847).
        """
        offered = await self._registry.find(asked.tool.capability)
        if not any(_same_model(one, asked.tool) for one in offered):
            return None
        tool: ToolDefinition = asked.tool
        parameters: FrozenJsonMapping = asked.values
        binding: EgressBinding | None = None
        if self._binder is not None:
            try:
                bound = await self._binder.rebind(
                    asked.tool, parameters=asked.values, approved=asked.binding
                )
            except EgressBindingError:
                return None
            if bound is not None:
                tool, parameters, binding = bound.tool, bound.parameters, bound.binding
        if not (
            _same_model(tool, asked.tool)
            and _same_values(parameters, asked.values)
            and _same_model(binding, asked.binding)
        ):
            return None
        try:
            return ActionRequest(tool=tool, parameters=parameters, egress_binding=binding)
        except ValidationError, ValueError:
            return None

    async def _check_approved(  # noqa: C901 — its kind, the check, the policy and its resolution, in order, each able to end it
        self, one: CallToAuthorize, shown: _Shown, state: _Round
    ) -> None:
        """Rule a ticket's call fresh, and record it (ADR-0361 §5:4, ADR-0321 §4:3-§4:17).

        The check runs first, for its tapper at the tap's level (ADR-0367 §5:5), and a call
        it does not allow is not done, the policy never asked: a limit, no grant, a tap
        given less surely than a grant's bar (§5:4), and a grant that asks whose yes the
        tap is not, being the yes of whoever the call's thing belongs to (§5:6, ADR-0381
        §6:1), or for a call with no thing the request's person's (ADR-0381 §6:2). The
        policy is then asked as for every call. A deny refuses it, and is recorded naming
        no approval: a yes never overrides one (§4:12). A confirm, the lineage rule's
        included, is resolved on route (a): the confirm is recorded naming the approval,
        ``ActionPolicy.resolve`` is asked with ``approved=True``, and the resolving
        decision records ``resolves`` naming it (§4:7). An allow is recorded naming the
        approval. The approval then lifts the outside-content stand-in and stands for a
        candidate's *confirm* (ADR-0329 §5:3), and a deliberate repeat's claim passes an
        unknown match (§6:2). Every call under an approval gets an effect
        record, its id minted before the ruling (§4:10).
        """
        call = one.call
        request = shown.request
        # ADR-0418 §10:2, §6:9: checked for the person whose tap approved it at confirmed,
        # whatever the work carries, its run recorded at the level the tap came by
        # (ADR-0377 §4:2), a tap that arrived below normal falling short.
        kind = sorted_kind(request.tool, request.parameters)
        if self._checks(state) and isinstance(kind, Broken):
            state.note(call, "kind", Verdict.NOT_DONE.value, BROKEN_CALL)
            state.verdicts.append(_broken(call))
            return
        kind = None if isinstance(kind, Broken) else kind
        tapper = CheckSubject(runs=(tap_runs_for(shown.tap),))
        made = await self._check_kind(
            call.call_id, request.tool, kind, state, subject=tapper, confirmed=True
        )
        thing = call_thing(str(request.tool.capability), binding=request.egress_binding)
        decided = await self._decided(made, state, thing=thing, tap=shown.tap)
        if decided.verdict is not Verdict.ALLOWED:
            reason = decided.reason or _CHECK_FAILED
            state.note(call, "check", Verdict.NOT_DONE.value, reason)
            state.verdicts.append(_not_done(call, reason))
            return
        if decided.rests_on is not None:
            request = ActionRequest(
                tool=request.tool,
                parameters=request.parameters,
                egress_binding=request.egress_binding,
                rests_on=decided.rests_on,
            )
        effect_id = self._new_effect_id()
        ruling = await self._policy.decide(_detached_request(request))
        state.note(call, "policy", ruling.outcome.value, ruling.reason)
        if ruling.outcome is PermissionOutcome.DENY:
            denied = await self._recorded(request, ruling, effect_id)
            state.verdicts.append(_ruled_verdict(call, Verdict.NOT_DONE, _DENIED, denied))
            return
        if ruling.outcome is PermissionOutcome.CONFIRM:
            confirm = await self._recorded(request, ruling, effect_id, shown=shown)
            resolved = await self._policy.resolve(confirm, approved=True)
            state.note(call, "resolve", resolved.outcome.value, resolved.reason)
            if resolved.outcome is not PermissionOutcome.ALLOW:
                denied = await self._recorded(request, resolved, effect_id, resolves=confirm.id)
                state.verdicts.append(_ruled_verdict(call, Verdict.NOT_DONE, _DENIED, denied))
                return
            decision = await self._recorded(
                request, resolved, effect_id, resolves=confirm.id, shown=shown
            )
        else:
            decision = await self._recorded(request, ruling, effect_id, shown=shown)
        tool = request.tool
        if tool.leaves_hub:
            state.note(call, "stand_in", "lifted", None)
        if tool.capability == REMEMBER_CAPABILITY:
            ruled = _Ruled(request=request, decision=decision, effect_id=effect_id)
            remembered = self._candidate(ruled, call, state)
            if remembered is not None and remembered[0] is Verdict.NOT_DONE:
                state.verdicts.append(
                    _ruled_verdict(call, Verdict.NOT_DONE, remembered[1], decision)
                )
                return
        allowed = self._ticket_sent(
            call, request, _ruled_verdict(call, Verdict.ALLOWED, None, decision), shown, state
        )
        state.verdicts.append(allowed)
        if allowed.verdict is not Verdict.ALLOWED:
            return
        state.allowed.append(
            AllowedCall(
                ToolCall(request=request, decision=decision),
                deliberate_repeat=shown.repeat and not tool.safe_to_repeat,
                recorded=shown.recorded,
            )
        )

    def _ticket_sent(
        self,
        call: ProposedCall,
        request: ActionRequest,
        verdict: CallVerdict,
        shown: _Shown,
        state: _Round,
    ) -> CallVerdict:
        """The check of a send for a ticket's call (ADR-0396 §4:7, §9:3).

        It passes the mark where its request was answered by its person, whom the asking
        work was for, whatever the request was asked for; otherwise, deciding, it is
        checked as any call is. A call under a ticket writes no count.
        """
        if not self._deciding or shown.tap.speaker == state.person:
            return verdict
        return self._call_sent(call, request, verdict, state)

    async def _matches_unknown(self, request: ActionRequest, state: _Round) -> bool:
        """Whether a deliberate repeat's claim would match an unknown effect (ADR-0321 §6:1).

        The effects the claim would match are this activation's and those of the
        activations of the episodes in its stories (ADR-0306 §5:9 to §5:10): a call of
        the same capability and values digest whose outcome is unknown or not yet
        written. A done match the repeat passes, and one not done never matches.

        Raises:
            PlanningError: If the plan store cannot be read.
            StoryStoreError: If the story store cannot be read.
        """
        stories = await self._stories_of(state)
        match = tuple(dict.fromkeys((state.activation_id, *stories)))
        digest = values_digest(request)
        return any(
            effect.is_call
            and effect.capability is not None
            # ADR-0364 §8:5: an effect recorded under an old name is the same tool's.
            and current_name(effect.capability) == current_name(request.tool.capability)
            and effect.values_digest == digest
            and effect.outcome in {None, ToolOutcome.INDETERMINATE}
            for effect in await state.plans.activation_effects(match)
        )

    async def _stories_of(self, state: _Round) -> tuple[str, ...]:
        """The activations of this activation's stories, read once per round (§5:10)."""
        if state.stories is None:
            state.stories = await _story_activations(state.story_store, state.activation_id)
        return state.stories

    def _checks(self, state: _Round) -> bool:
        """Whether the round's calls are checked: a table store is wired, or the check decides."""
        return self._tables is not None or state.deciding is not None

    async def _tables_now(self, state: _Round) -> tuple[KindTable, ...] | None:
        """The kinds' tables, read for each call's check; ``None`` where they cannot be.

        A change to a kind's rows bears on every call the check checks after it is
        recorded, a later call of a round already being authorized included, so each call's
        check reads the tables as they then stand. What the check made of a call already
        checked is kept as it was.

        A read that fails, for any reason, is logged once under a fixed event name with a
        code-owned reason alone, and that call and every later call of the round are then
        recorded as the check not having run, with no further read: each is not done.
        """
        if state.unread or self._tables is None:
            return None
        try:
            state.tables = tuple(await self._tables.tables())
            return state.tables
        except Exception:  # a fault in the read is the check not having run, never a row
            _log.warning("permission_check_unrun", stage="authorizing", reason="tables_unread")
            state.unread = True
            return None

    async def _check_kind(  # noqa: PLR0913 — the call, its declaration and kind, the round, and whom and how it runs for
        self,
        call_id: str,
        tool: ToolDefinition,
        kind: CallKind | None,
        state: _Round,
        *,
        subject: CheckSubject | None = None,
        confirmed: bool = False,
        keep: bool = True,
    ) -> CallCheck | None:
        """Run the check for one call, and keep its outcome for the call's verdict.

        ADR-0379 §3:2: every call the check checks gets one outcome for each one it runs
        for (``subject``, or the work's), recorded whole, each read of the call's kind's
        rows (ADR-0418 §10:2), or for a ticket's call its tapper's at ``confirmed``
        (``confirmed``). Where the tables cannot be read it records that it did not run, and
        where it raises, that it failed, logged under a fixed event name; :meth:`_decided`
        turns either into the call not done. ``keep`` off notes it for the diagnostic
        record alone, for a call whose verdict records another's check.

        Returns:
            What the check made of the call; ``None`` where no table store is wired, and
            then nothing is checked, save where ADR-0397's check decides: there a ticket's
            call, the one call this still checks, is recorded as the check not having run.
        """
        if self._tables is None and state.deciding is None:
            return None
        capability = str(tool.capability)
        tables = await self._tables_now(state)
        made: CallCheck
        if tables is None:
            made = CallCheck(kind=CallCheckKind.LINES_UNREAD)
        else:
            try:
                made = checked(
                    table_of(tables, kind),
                    subject=state.subject if subject is None else subject,
                    confirmed=confirmed,
                )
            except Exception:  # a check that raises is recorded as such, and fails closed
                _log.warning("permission_check_failed", stage="authorizing", reason="defect")
                made = CallCheck(kind=CallCheckKind.FAILED)
        if keep:
            state.checked(call_id, capability, made)
        state.note_call(call_id, "check" if keep else "asked_check", _check_word(made), None)
        return made

    async def _decided(
        self,
        made: CallCheck | None,
        state: _Round,
        *,
        thing: str | None,
        tap: ApprovalTap | None = None,
    ) -> _Decided:
        """What the check's outcome decides of a call (ADR-0379 §3:3).

        Not done where the check did not run, or a limit or no grant covers the call for
        any one it ran for (ADR-0367 §4:2, ADR-0368 §7:3); needing a yes where a grant
        would cover it but for its bar, or covers it only with approval
        (:meth:`_yes_needed`); otherwise allowed, naming the made grant it rests on where it
        rests on one (ADR-0379 §4:1). ``None`` is no check wired: allowed, resting on none.

        Args:
            made: What the check made of the call, or ``None``.
            state: The round.
            thing: The call's thing, whose record names whose yes a grant that asks needs.
            tap: For a call run under a ticket, the tap that approved it.

        Returns:
            The decision.
        """
        if made is None:
            return _Decided(Verdict.ALLOWED)
        refused = _refused_by(made)
        if refused is not None:
            return _Decided(Verdict.NOT_DONE, refused)
        needs = _needs_a_yes(made)
        if needs:
            return await self._yes_needed(needs, state, thing=thing, tap=tap)
        return _Decided(Verdict.ALLOWED, rests_on=_rests_on(made))

    async def _yes_needed(
        self,
        needs: frozenset[CheckOutcomeKind],
        state: _Round,
        *,
        thing: str | None,
        tap: ApprovalTap | None,
    ) -> _Decided:
        """What a call needing a yes comes to (ADR-0367 §5:3 to §5:6, ADR-0381 §5, §6).

        A shortfall's yes is the person's whose authority the work carries; a grant that
        asks needs the yes of whoever the call's thing belongs to, read from its record,
        and, for a call with no thing, of the person the work is for. In a person's work
        the call needs the person, unless that yes is no one's (no record) or someone
        else's, when no one is asked and it is not done; in a work that is no person's it
        is not done (ADR-0368 §7:4). Under a ticket, :meth:`_tap_is_the_yes` decides.
        """
        if tap is not None:
            return await self._tap_is_the_yes(needs, state, thing=thing, tap=tap)
        if state.person is None:
            return _Decided(Verdict.NOT_DONE, _NO_ONE_ASKED)
        if CheckOutcomeKind.NEEDS_YES_SHORTFALL in needs:
            return _Decided(Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH)
        whose = state.person if thing is None else await self._whose(thing)
        if thing is not None:
            state.holders[thing] = whose
        if whose is None:
            return _Decided(Verdict.NOT_DONE, _NO_ONES_THING)
        if whose != state.person:
            return _Decided(Verdict.NOT_DONE, _SOMEONE_ELSES)
        return _Decided(Verdict.NEEDS_YOU, _THEIR_YES)

    async def _tap_is_the_yes(
        self,
        needs: frozenset[CheckOutcomeKind],
        state: _Round,
        *,
        thing: str | None,
        tap: ApprovalTap,
    ) -> _Decided:
        """Whether the tap that approved a ticket's call is the yes the call needs.

        A shortfall for the tapper at the tap's level means the tap was given below the
        bar, which answers nothing (ADR-0367 §5:4), so the call is not done. A grant that
        asks is met where the tapper is whoever the call's thing belongs to, or, for a call
        with no thing, the request's person (§5:6, ADR-0381 §6:1, §6:2); otherwise it is
        not done.
        """
        if CheckOutcomeKind.NEEDS_YES_SHORTFALL in needs:
            return _Decided(Verdict.NOT_DONE, _TAPPED_SHORT)
        whose = state.person if thing is None else await self._whose(thing)
        if whose is None and thing is not None:
            return _Decided(Verdict.NOT_DONE, _NO_ONES_THING)
        if whose is None or whose != tap.speaker:
            return _Decided(Verdict.NOT_DONE, _NOT_THEIR_YES)
        return _Decided(Verdict.ALLOWED)

    async def _whose(self, thing: str) -> str | None:
        """The person a connection's record names, or ``None`` (ADR-0381 §5:1, §6:1).

        A thing with no record is no one's, and so is one whose record cannot be read,
        logged under a fixed event name with a code-owned reason alone.
        """
        if self._things is None:
            return None
        try:
            record = await self._things.whose(ThingKey(kind=ThingKind.CONNECTION, identifier=thing))
        except Exception:  # §5:1: a record the store cannot read is read as none
            _log.warning("thing_record_unread", stage="authorizing", reason="store")
            return None
        return None if record is None else str(record.person)

    async def _message_checked(
        self, snapshot: RoundToAuthorize, message: RoundMessage, state: _Round, *, keep: bool
    ) -> CallCheck | None:
        """What the check makes of a ``text`` call (ADR-0367 §4:7).

        A text into a place one of the work's own inputs came from, its trigger's or one
        that joined it by an absorption or a take, stays outside the check, checked by its
        place alone (ADR-0306 §4:7); so does one from an approval's work into a place an
        input of the asking activation came from (ADR-0382 §2:1). A text into any other
        connection passes the check as every call does, its thing the connection it goes
        into. The round's own message is no call. ``keep`` off notes it for the diagnostic
        record alone, for a text a ``request_approval`` asks about, whose verdict records
        that call's own check.
        """
        call_id = message.call_id
        if call_id is None or self._tables is None:
            return None
        if _outside_the_check(snapshot, message.place):
            outside = CallCheck(kind=CallCheckKind.OUTSIDE)
            if keep:
                state.checked(call_id, TEXT_CAPABILITY, outside)
            state.note_call(call_id, "check" if keep else "asked_check", outside.kind.value, None)
            return outside
        kind = _text_kind(snapshot, message)
        if isinstance(kind, Broken):  # pragma: no cover — _text_ruled sorts it first
            return CallCheck(kind=CallCheckKind.FAILED)
        return await self._check_kind(call_id, TEXT_CALL, kind, state, keep=keep)

    async def _call_message(
        self, snapshot: RoundToAuthorize, message: RoundMessage, state: _Round
    ) -> MessageVerdict:
        """A ``text`` call's verdict: the check, its place, then the check of a send.

        Ruled by :meth:`_text_ruled`. One that needs a yes runs nothing and comes back
        needing the person, to be asked about through ``request_approval`` (ADR-0408 §2:1),
        save where its place is one no card can name apart from every other, where it is
        not sent, saying why (§3:6, §3:7); in a work that is no person's no one is asked
        either way (ADR-0368 §7:4). One allowed, or needing a yes, whose very text into its
        place a request of this round or a pending one already asks about, waits on that
        card (ADR-0361 §2:8, as for any call), so a tap never sends it a second time. A
        ticket's text is :meth:`_ticket_message`'s.
        """
        ruled = await self._text_ruled(snapshot, message, state, asked=False)
        if ruled.verdict is Verdict.NOT_DONE:
            sent = self._not_sent(message, ruled.reason or _CHECK_FAILED, ruled.check, state)
            return replace(sent, tool_check=ruled.broken)
        if await self._text_on_a_card(message, state):
            _log.info("authorizing_call_already_requested", stage="authorizing")
            return self._needs_you(message, ALREADY_ON_A_CARD, ruled.check, state)
        if ruled.verdict is Verdict.NEEDS_YOU:
            if message.place is None or message.place not in snapshot.card_places:
                return self._not_sent(message, _TEXT_NOT_ASKED_THERE, ruled.check, state)
            return self._needs_you(message, ruled.reason or _NOT_SURE_ENOUGH, ruled.check, state)
        placed = ruled.placed
        if placed is None:  # pragma: no cover — an allowed text is placed
            return self._not_sent(message, _CHECK_FAILED, ruled.check, state)
        outside = ruled.check is not None and ruled.check.kind is CallCheckKind.OUTSIDE
        if outside and _asked_there(snapshot, message.place):
            # ADR-0382 §2:1: an approval's outcome, told where the request was asked.
            _log.info("approval_outcome_outside", stage="authorizing")
        return placed

    async def _text_ruled(  # noqa: C901, PLR0911, PLR0912 — the check, its place and the check of a send, in order, each able to end the ruling
        self,
        snapshot: RoundToAuthorize,
        message: RoundMessage,
        state: _Round,
        *,
        asked: bool,
    ) -> _TextRuled:
        """A ``send_text`` call into its place, ruled as a direct one is (ADR-0408 §2:1, §3:2).

        The check first, where it reaches the text (ADR-0367 §4:5, §4:7), or ADR-0397's
        where that decides (§6:4); then its place (ADR-0306 §4:7); then the check of a send
        (ADR-0396 §4:1). A text the check leaves not done, or its place does not take, is
        not done; one the check has need a yes needs the person, under the reason that
        ground gives a call (ADR-0408 §2:1); one beyond the mark needs the person's yes, as
        a call does, under the first check's reason where another needs one (ADR-0396 §4:4,
        §4:8), and one whose work's person is outside it, or in a work that is no person's,
        is not done (§4:5). ``asked`` is for the text a ``request_approval`` asks about
        (§3:2): its check is noted, never kept, and the worked-out check is not counted
        for it, as for any call one asks about, and the check of a send counts a send it
        would not pass only where deciding would leave it not done, as for any call.
        """
        keep = not asked
        place = message.place
        thing = call_thing(TEXT_CAPABILITY, place=place)
        if place is None:
            # A text naming no place its list or its work admits is refused by its place,
            # as built, before anything is sorted (ADR-0350 §6:7).
            placed = self._message(snapshot, message)
            return _TextRuled(Verdict.NOT_DONE, placed.reason or _ELSEWHERE, None)
        if self._checks(state) and isinstance(_text_kind(snapshot, message), Broken):
            # ADR-0423 §3:2: a text whose target cannot be read is a broken call, not done
            # before any table is read, as a call its tool's own checks stop. A stage that
            # checks nothing sorts nothing.
            if message.call_id is not None:
                state.note_call(message.call_id, "kind", Verdict.NOT_DONE.value, BROKEN_CALL)
            return _TextRuled(Verdict.NOT_DONE, BROKEN_CALL, None, broken=True)
        made: CallCheck | None
        if state.deciding is not None:
            made, decided = await self._message_decided(
                snapshot, message, state, keep=keep, askable=True
            )
        else:
            made = await self._message_checked(snapshot, message, state, keep=keep)
            decided = _Decided(Verdict.ALLOWED)
            if made is not None and made.kind is not CallCheckKind.OUTSIDE:
                decided = await self._decided(made, state, thing=thing)
                if (
                    decided.reason == _NOT_GRANTED
                    and _for_no_one(made)
                    and _asked_unread(snapshot, place)
                ):
                    decided = _Decided(Verdict.NOT_DONE, _ASKED_UNREAD)
            if keep and made is not None and (made.kind is CallCheckKind.OUTSIDE or _ran(made)):
                # ADR-0397 §6:4, §7:2: every ``send_text`` worked out as checked, one kept
                # outside the built check included.
                self._say_counted(state, TEXT_CALL, built=_built(decided.verdict), message=message)
        if decided.verdict is Verdict.NOT_DONE:
            return _TextRuled(Verdict.NOT_DONE, decided.reason or _CHECK_FAILED, made)
        placed = self._message(snapshot, message)
        if not placed.allowed:
            return _TextRuled(Verdict.NOT_DONE, placed.reason, made)
        audience = PeopleSet.anyone() if message.audience is None else message.audience
        outcome = send_outcome(audience, state.mark, person=state.person)
        beyond = outcome is SendCheckOutcome.BEYOND_THE_MARK
        needs = decided.verdict is Verdict.NEEDS_YOU
        if outcome is not SendCheckOutcome.PASSES:
            if not self._deciding:
                if not asked or outcome in _CALL_NOT_SENT:
                    counted(
                        SendKind.TEXT_CALL,
                        tool=TEXT_CAPABILITY,
                        outcome=outcome,
                        another_needs_yes=needs,
                    )
            elif beyond:
                if not needs:
                    if message.call_id is not None:
                        state.note_call(
                            message.call_id, "send", Verdict.NEEDS_YOU.value, _BEYOND_THE_MARK
                        )
                    decided = _Decided(Verdict.NEEDS_YOU, _BEYOND_THE_MARK)
            else:
                reason = _MESSAGE_NOT_SENT[outcome]
                _log.info("authorizing_message_not_allowed", stage="authorizing", reason="send")
                if message.call_id is not None:
                    state.note_call(message.call_id, "send", Verdict.NOT_DONE.value, reason)
                return _TextRuled(Verdict.NOT_DONE, reason, made)
        if decided.verdict is Verdict.NEEDS_YOU:
            return _TextRuled(Verdict.NEEDS_YOU, decided.reason, made, beyond=beyond)
        return _TextRuled(
            Verdict.ALLOWED, None, made, placed=replace(placed, check=made), beyond=beyond
        )

    async def _text_on_a_card(self, message: RoundMessage, state: _Round) -> bool:
        """Whether a request already asks about this very text (ADR-0361 §2:8, ADR-0408 §3:4).

        A ``request_approval`` of this round that was allowed, or a request pending for
        the work's person and not yet expired, whose ``send_text`` call carries these words
        into this place, as the send would carry them (:func:`_the_ticket_text`). A store
        that cannot be read is no answer that none waits, so the text waits on the card.
        """
        if state.person is None or message.call_id is None:
            return False
        if any(
            one.requested is not None and _the_ticket_text(one.requested, message)
            for one in state.allowed
        ):
            return True
        try:
            pending = await state.plans.person_approval_requests(
                state.person, [ApprovalRequestState.PENDING]
            )
        except PlanningError:
            _log.warning("authorizing_requests_unread", stage="authorizing")
            return True
        now = self._now()
        return any(one.expires_at > now and _the_ticket_text(one.call, message) for one in pending)

    # --- a ticket's text (ADR-0408 §5) ---------------------------------------------------

    async def _ticket_message(  # noqa: PLR0911 — each of §5:2's checks, the kind and the check, is a return of its own
        self, snapshot: RoundToAuthorize, message: RoundMessage, state: _Round
    ) -> MessageVerdict:
        """A ticket's text: its ticket, its place as it stands, the check, then the mark.

        §5:2: ADR-0361 §5:3's checks against the request as the plan store holds it now,
        the message being the text that request holds into the place it records, else
        not sent, saying why, and nothing spent. §5:3-§5:5: its place admitted where it
        still stands (``ticket_places``), for this text alone, whatever place list the work
        holds. §5:6, §5:7: the check for its tapper alone at the level the tap came by,
        as a ticket's call is checked (ADR-0367 §5:5, ADR-0407 §10:1), so one that needs
        another yes is not sent; then the mark as a ticket's call meets it (ADR-0396
        §4:7). No policy rules it: it is a message.
        """
        held = await self._ticket_held(message.ticket, state)
        if isinstance(held, str):
            return self._ticket_not_sent(message, "ticket", held, state)
        request, tap = held
        if not _the_ticket_text(request.call, message):
            return self._ticket_not_sent(message, "ticket", _TICKET_NOT_THE_CALL, state)
        if message.call_id is not None:
            state.note_call(message.call_id, "ticket", "held", None)
        if message.place is None or message.place not in snapshot.ticket_places:
            return self._ticket_not_sent(message, "place", _TICKET_PLACE_GONE, state)
        kind = _text_kind(snapshot, message)
        if self._checks(state) and isinstance(kind, Broken):
            return self._ticket_not_sent(message, "kind", BROKEN_CALL, state, broken=True)
        kind = None if isinstance(kind, Broken) else kind
        tapper = CheckSubject(runs=(tap_runs_for(tap),))
        made = await self._check_kind(
            message.call_id or "", TEXT_CALL, kind, state, subject=tapper, confirmed=True
        )
        thing = call_thing(TEXT_CAPABILITY, place=message.place)
        decided = await self._decided(made, state, thing=thing, tap=tap)
        if decided.verdict is not Verdict.ALLOWED:
            return self._not_sent(message, decided.reason or _CHECK_FAILED, made, state)
        verdict = MessageVerdict(
            place=message.place,
            allowed=True,
            effect_id=self._new_effect_id(),
            call_id=message.call_id,
            check=made,
        )
        if not self._deciding or tap.speaker == state.person:
            # ADR-0396 §4:7: answered by its person, it passes the mark; a call under a
            # ticket writes no count (§9:3).
            return verdict
        return self._ticket_text_sent(verdict, message, state)

    @staticmethod
    def _ticket_not_sent(
        message: RoundMessage, check: str, reason: str, state: _Round, *, broken: bool = False
    ) -> MessageVerdict:
        """A ticket's text not sent, saying why, before the check reached it (§5:2, §5:3).

        ``broken`` for one whose target could not be sorted, which comes back not done as
        a call its tool's own checks stop (ADR-0423 §3:2).
        """
        _log.info("authorizing_message_not_allowed", stage="authorizing", reason=check)
        if message.call_id is not None:
            state.note_call(message.call_id, check, Verdict.NOT_DONE.value, reason)
        return MessageVerdict(
            place=message.place,
            allowed=False,
            reason=reason,
            call_id=message.call_id,
            tool_check=broken,
        )

    @staticmethod
    def _ticket_text_sent(
        verdict: MessageVerdict, message: RoundMessage, state: _Round
    ) -> MessageVerdict:
        """The mark, deciding, for a ticket's text whose tap was not its person's (§4:7).

        As :meth:`_call_sent` meets a ticket's call that its person did not answer: beyond
        the mark, it needs the person's yes, so it is not sent; with its person outside the
        mark, or in a work that is no person's, not sent, saying why (ADR-0396 §4:4,
        §4:5). Its audience is its place's, read when the round is authorized (§3:1).
        """
        audience = PeopleSet.anyone() if message.audience is None else message.audience
        outcome = send_outcome(audience, state.mark, person=state.person)
        if outcome is SendCheckOutcome.PASSES:
            return verdict
        reason = (
            _BEYOND_THE_MARK
            if outcome is SendCheckOutcome.BEYOND_THE_MARK
            else _CALL_NOT_SENT[outcome]
        )
        _log.info("authorizing_message_not_allowed", stage="authorizing", reason="send")
        if message.call_id is not None:
            state.note_call(message.call_id, "send", Verdict.NOT_DONE.value, reason)
        return replace(verdict, allowed=False, effect_id=None, reason=reason)

    # --- the check for everyone in a work's say, deciding (ADR-0397 §7:6) ----------------

    async def _worked(  # noqa: PLR0913 — the call, its declaration and kind, the round, and how it is checked
        self,
        call_id: str | None,
        tool: ToolDefinition,
        kind: CallKind | None,
        state: _Round,
        *,
        reply: bool = False,
        askable: bool = True,
        keep: bool = True,
    ) -> tuple[CallCheck, WorkedOut | None]:
        """Run ADR-0397's check for one call where it decides, and keep it for its verdict.

        Once for each one §2:2 names, each person at the level of the work's context the
        round read once (§2:1) and anyone's voice at none (ADR-0407 §3:3), each read of the
        call's kind's rows (ADR-0418 §10:2); its runs are the call's check, recorded whole
        (ADR-0379 §3:2). It fails closed as the built check does: where the round was
        handed nothing it reads, or the check raises, it is recorded as failed, and where
        the tables cannot be read, or no table store is wired, as not having run;
        :meth:`_decided_by` turns either into the call not done. ``keep`` off notes it for
        the diagnostic record alone, as the built check does; a message with no call id,
        the round's own, is neither kept nor noted.

        Returns:
            What the check made of the call, and what §2 to §6 make of it, ``None`` where
            the check did not run.
        """
        deciding = state.deciding
        facts = None if deciding is None else deciding.facts
        worked: WorkedOut | None = None
        if facts is None:
            # Point 5 of the lane: a round that holds no say and level decides nothing.
            _log.warning("permission_check_unrun", stage="authorizing", reason="no_say")
            made = CallCheck(kind=CallCheckKind.FAILED)
        else:
            tables = await self._tables_now(state)
            if tables is None:
                made = CallCheck(kind=CallCheckKind.LINES_UNREAD)
            else:
                try:
                    worked = worked_out(
                        table_of(tables, kind),
                        facts=facts,
                        reply=reply,
                        person=state.person,
                        askable=askable,
                    )
                    made = CallCheck(kind=CallCheckKind.CHECKED, runs=worked.runs)
                except Exception:  # a check that raises is recorded as such, and fails closed
                    _log.warning("permission_check_failed", stage="authorizing", reason="defect")
                    worked = None
                    made = CallCheck(kind=CallCheckKind.FAILED)
        if call_id is not None:
            if keep:
                state.checked(call_id, str(tool.capability), made)
            state.note_call(call_id, "check" if keep else "asked_check", _check_word(made), None)
        return made, worked

    async def _decided_by(  # noqa: PLR0911 — each of §2:5's limbs, and each refusal, is a return of its own
        self,
        made: CallCheck,
        worked: WorkedOut | None,
        state: _Round,
        *,
        thing: str | None,
        unasked: str = _NOT_ASKABLE,
    ) -> _Decided:
        """What ADR-0397's worked-out outcome decides of a call (§2:5, §2:6, §3).

        In §2:5's order: not done, asking no one, for a limit or no grant for one whose
        authority the work carries (ADR-0367 §4:2); the first card, needing the person, on
        the level, on another in the say or on both (§3:1); the second card, the yes of
        whoever the call's thing belongs to, as :meth:`_yes_needed` builds it (§3:7); and
        allowed, naming the made grant its run for anyone's voice rested on, whatever other
        runs it made (ADR-0406 §4:3), or otherwise one only where the check ran for one
        alone (§2:6). A card
        in a work that is no person's, or that carries no one's authority but theirs, is
        not done, no one asked (§3:1, ADR-0368 §7:4); one no card can carry is not done
        with ``unasked`` (§3:6, §5:4). A check that did not run is not done, as built.

        Args:
            made: What the check made of the call.
            worked: What §2 to §6 make of it, ``None`` where the check did not run.
            state: The round.
            thing: The call's thing, whose record names whose yes a grant that asks needs.
            unasked: Why a card no card can carry leaves it not done.

        Returns:
            The decision.
        """
        if worked is None:
            return _Decided(Verdict.NOT_DONE, _refused_by(made) or _CHECK_FAILED)
        outcome = worked.outcome
        if outcome is WorkedOutcome.ALLOWED:
            return _Decided(Verdict.ALLOWED, rests_on=worked.rests_on)
        if outcome is WorkedOutcome.NOT_DONE:
            if worked.refused is CheckOutcomeKind.NOT_DONE_LIMIT:
                return _Decided(Verdict.NOT_DONE, _LIMITED)
            if worked.refused is CheckOutcomeKind.NOT_DONE_NO_GRANT:
                return _Decided(Verdict.NOT_DONE, _NOT_GRANTED)
            return _Decided(Verdict.NOT_DONE, unasked)
        if outcome is WorkedOutcome.NOT_DONE_NO_ONE_TO_ASK:
            return _Decided(Verdict.NOT_DONE, _NO_ONE_ASKED)
        if outcome is WorkedOutcome.SECOND_CARD:
            asks = frozenset({CheckOutcomeKind.NEEDS_YES_WITH_APPROVAL})
            return await self._yes_needed(asks, state, thing=thing, tap=None)
        # The first card (§3:1): the built reason of a shortfall, the nearest one built for
        # another in the say, which names no one (§3:3).
        return _Decided(Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH)

    async def _message_decided(
        self,
        snapshot: RoundToAuthorize,
        message: RoundMessage,
        state: _Round,
        *,
        keep: bool = True,
        askable: bool = False,
    ) -> tuple[CallCheck, _Decided]:
        """ADR-0397's check of a message where it decides (§6:3, §6:4, §6:6, §3:6).

        A ``text`` call or the round's own message, checked as a ``send_text`` into its
        place, none kept outside the check: a reply where its place is one an input of the
        work, or in an approval's work of the asking activation, came from, sorted into
        ``send_text``'s ``reply`` kind, and a text into the own place of a person among the
        requesters into its ``to_self`` kind, that place read through ``whose_own``
        (ADR-0418 §4:8, ADR-0411 §2:3).
        A ``text`` call (``askable``) that needs a yes needs the person,
        as any call does (ADR-0408 §2:1); the round's own message is never asked about, so
        one that needs a yes is not sent, saying so (§3:6). ADR-0382 §4:4's reason stands
        where the asking activation could not be read.

        Returns:
            What the check made of it, and what it decides.
        """
        deciding = state.deciding
        place = message.place
        reply = deciding is not None and place is not None and place in deciding.replies_into
        thing = call_thing(TEXT_CAPABILITY, place=place)
        kind = _text_kind(snapshot, message)
        made, worked = await self._worked(
            message.call_id,
            TEXT_CALL,
            None if isinstance(kind, Broken) else kind,
            state,
            reply=reply,
            askable=askable,
            keep=keep,
        )
        decided = await self._decided_by(
            made, worked, state, thing=thing, unasked=_MESSAGE_NOT_ASKED
        )
        if (
            decided.verdict is Verdict.NOT_DONE
            and decided.reason == _NOT_GRANTED
            and _for_no_one(made)
            and _asked_unread(snapshot, place)
        ):
            return made, _Decided(Verdict.NOT_DONE, _ASKED_UNREAD)
        return made, decided

    async def _own_message(
        self, snapshot: RoundToAuthorize, message: RoundMessage, state: _Round
    ) -> MessageVerdict:
        """The round's own message, where ADR-0397's check decides (§6:4, §3:6).

        Checked as a ``send_text`` into the place it names (:meth:`_message_decided`), then
        by its place and the check of a send, as built. It is no call, so its verdict
        carries no check (ADR-0306 §4:7).
        """
        if message.place is None:
            # Refused by its place, as built, before anything is sorted (ADR-0350 §6:7).
            return self._message_sent(self._message(snapshot, message), message, state)
        if isinstance(_text_kind(snapshot, message), Broken):
            # ADR-0423 §3:2: a broken call, sent nowhere, before any table is read.
            return self._not_sent(message, BROKEN_CALL, None, state)
        _, decided = await self._message_decided(snapshot, message, state)
        if decided.verdict is not Verdict.ALLOWED:
            return self._not_sent(message, decided.reason or _CHECK_FAILED, None, state)
        return self._message_sent(self._message(snapshot, message), message, state)

    @staticmethod
    def _needs_you(
        message: RoundMessage, reason: str, made: CallCheck | None, state: _Round
    ) -> MessageVerdict:
        """A ``text`` call that needs the person's yes, saying why (ADR-0408 §2:1)."""
        _log.info("authorizing_message_not_allowed", stage="authorizing", verdict="needs_you")
        if message.call_id is not None:
            state.note_call(message.call_id, "check", Verdict.NEEDS_YOU.value, reason)
        return MessageVerdict(
            place=message.place,
            allowed=False,
            reason=reason,
            call_id=message.call_id,
            check=made,
            needs_you=True,
        )

    @staticmethod
    def _not_sent(
        message: RoundMessage, reason: str, made: CallCheck | None, state: _Round
    ) -> MessageVerdict:
        """A message the check does not send, saying why, its call's check carried."""
        _log.info("authorizing_message_not_allowed", stage="authorizing")
        if message.call_id is not None:
            state.note_call(message.call_id, "check", Verdict.NOT_DONE.value, reason)
        return MessageVerdict(
            place=message.place, allowed=False, reason=reason, call_id=message.call_id, check=made
        )

    # --- the check of a send (ADR-0396 §4, §5:3, §9) -------------------------------------

    @staticmethod
    def _call_send(request: ActionRequest, state: _Round) -> SendCheckOutcome | None:
        """What the check of a send makes of a call, or ``None`` where it is no send (§2).

        A call is a send where it is in the world through a connection whose kind reaches
        the addresses a call names, its thing as ADR-0376 §2:3 derives it from the call
        (§2:1, §2:2); its audience is then anyone wherever it names a recipient (§3:2). A
        ``send_text`` is the round's message in the form of a call and is checked as one.
        """
        thing = call_thing(str(request.tool.capability), binding=request.egress_binding)
        if not reaches_named_addresses(
            request.tool, thing=thing, reaching_named=state.reaching_named
        ):
            return None
        return send_outcome(email_audience(request.parameters), state.mark, person=state.person)

    def _call_sent(
        self, call: ProposedCall, request: ActionRequest, verdict: CallVerdict, state: _Round
    ) -> CallVerdict:
        """The check of a send, last of a call's checks (§4:1), on its verdict so far.

        It reaches only a send no other check leaves not done. Counting, nothing changes
        and a send it would not pass writes §9:2's one event. Deciding (§9:4): one beyond
        the mark needs the person's yes, under the reason of the first check that needs
        it where another does (§4:4); one beyond it whose work's person is not in the mark,
        or in a work that is no person's, is not done, saying why (§4:5).
        """
        if verdict.verdict is Verdict.NOT_DONE:
            return verdict
        outcome = self._call_send(request, state)
        if outcome is None or outcome is SendCheckOutcome.PASSES:
            return verdict
        asked = verdict.verdict is Verdict.NEEDS_YOU
        if not self._deciding:
            counted(
                SendKind.EMAIL,
                tool=str(request.tool.capability),
                outcome=outcome,
                another_needs_yes=asked,
            )
            return verdict
        if outcome is SendCheckOutcome.BEYOND_THE_MARK:
            if asked:
                state.note(call, "send", Verdict.NEEDS_YOU.value, verdict.reason)
                return verdict
            kind, reason = Verdict.NEEDS_YOU, _BEYOND_THE_MARK
        else:
            kind, reason = Verdict.NOT_DONE, _CALL_NOT_SENT[outcome]
        state.note(call, "send", kind.value, reason)
        _log.info("authorizing_call_not_allowed", stage="authorizing", verdict=kind.value)
        return replace(verdict, verdict=kind, reason=reason)

    def _asked_sent(
        self, inner: ProposedCall, request: ActionRequest, verdict: CallVerdict, state: _Round
    ) -> CallVerdict | bool:
        """The check of a send for a ``request_approval``: its call, then its card.

        The call it asks about is checked as a call made would be (§4:1): where that would
        leave it not done (§4:5), it is not asked about, and the verdict saying why comes
        back. Otherwise the card is checked as a send before it is posted, on each surface
        it is shown on (§3:3, §5:3): one asking for the mark's yes passes; any other the
        panel would show beyond the mark, its person outside it, is not asked, saying why
        (§4:5); and one only the line's chat would show beyond it is held off the line.
        Counting, nothing changes, and each send it would not pass writes one event (§9:2).

        Returns:
            The asked call's verdict where it is not to be asked about; otherwise whether
            the card is held off the line.
        """
        outcome = self._call_send(request, state)
        if outcome in _CALL_NOT_SENT:
            # Deciding, it is not done; counting, it is counted, and its card, which
            # deciding would never make, is not.
            checked = self._call_sent(inner, request, verdict, state)
            return checked if checked.verdict is Verdict.NOT_DONE else False
        return self._card_checked(
            inner,
            verdict,
            state,
            asks_the_marks_yes=outcome is SendCheckOutcome.BEYOND_THE_MARK,
        )

    def _card_checked(
        self,
        inner: ProposedCall,
        verdict: CallVerdict,
        state: _Round,
        *,
        asks_the_marks_yes: bool,
    ) -> CallVerdict | bool:
        """A request's card, checked as a send before it is posted (ADR-0396 §5:3).

        One asking for the mark's yes passes; any other the panel would show beyond the
        mark, its person outside it, is not asked, saying why (§4:5); and one only the
        line's chat would show beyond it is held off the line. Counting, nothing changes,
        and a card it would not pass writes one event (§9:2).

        Returns:
            The asked call's verdict where it is not to be asked about; otherwise whether
            the card is held off the line.
        """
        card = card_outcome(
            line=PeopleSet.anyone() if state.card_line is None else state.card_line,
            panel=None if state.person is None else PeopleSet.named(people=(state.person,)),
            mark=state.mark,
            asks_the_marks_yes=asks_the_marks_yes,
        )
        if card is SendCheckOutcome.PASSES:
            return False
        if not self._deciding:
            counted(
                SendKind.CARD,
                tool=REQUEST_APPROVAL_CAPABILITY,
                outcome=card,
                another_needs_yes=False,
            )
            return False
        if card is SendCheckOutcome.FOR_OUTSIDE_THE_MARK:
            state.note(inner, "send", Verdict.NOT_DONE.value, _FOR_OUTSIDE_THE_MARK)
            _log.info("authorizing_call_not_allowed", stage="authorizing", verdict="not_done")
            return replace(verdict, verdict=Verdict.NOT_DONE, reason=_FOR_OUTSIDE_THE_MARK)
        state.note(inner, "send", "off_the_line", None)
        return True

    def _message_sent(
        self, verdict: MessageVerdict, message: RoundMessage, state: _Round
    ) -> MessageVerdict:
        """The check of a send for the round's own message its place allows (§4:1).

        Its audience is its place's, handed in with it (§3:1). Counting, nothing changes and
        one it would not pass writes §9:2's one event. Deciding (§9:4), a message beyond
        the mark is not sent, saying it needs the yes of whom its work is for, since the
        round's own message is no call and is never asked about (§4:8); one whose work's
        person is not in the mark, or in a work that is no person's, is not sent, saying why
        (§4:5). A ``text`` call meets the mark in :meth:`_text_ruled`.
        """
        if not verdict.allowed:
            return verdict
        audience = PeopleSet.anyone() if message.audience is None else message.audience
        outcome = send_outcome(audience, state.mark, person=state.person)
        if outcome is SendCheckOutcome.PASSES:
            return verdict
        if not self._deciding:
            text = message.call_id is not None
            counted(
                SendKind.TEXT_CALL if text else SendKind.ROUND_MESSAGE,
                tool=TEXT_CAPABILITY if text else None,
                outcome=outcome,
                another_needs_yes=False,
            )
            return verdict
        reason = _MESSAGE_NOT_SENT[outcome]
        _log.info("authorizing_message_not_allowed", stage="authorizing")
        if message.call_id is not None:
            state.note_call(message.call_id, "send", Verdict.NOT_DONE.value, reason)
        return MessageVerdict(
            place=verdict.place,
            allowed=False,
            reason=reason,
            call_id=verdict.call_id,
            check=verdict.check,
            # ADR-0412 §5:3: the round's own message the check holds comes back to planning.
            held=message.call_id is None,
        )

    # --- the check for everyone in a work's say, counted (ADR-0397 §7) -------------------

    def _say_counted(  # noqa: PLR0911, PLR0913 — the round, the call, what the built check made of it, and what else it needs
        self,
        state: _Round,
        tool: ToolDefinition,
        *,
        built: BuiltOutcome,
        kind: CallKind | None = None,
        thing: str | None = None,
        message: RoundMessage | None = None,
        mark: bool = False,
        askable: bool = True,
    ) -> WorkedOut | None:
        """Work out what ADR-0397 §2 and §6 would make of a call, and count a difference.

        A message is a ``send_text`` into its place, sorted into its kind as the deciding
        check sorts it (ADR-0418 §4:8), a reply where its place is in ``replies_into``
        (§6:3, §6:6), ``into_input_place`` still saying whether it is a reply; the round's
        own message is never asked (§3:6). A fault is logged under a fixed event name and
        never reaches a verdict. Its tables are the built check's last read in the round,
        or else planning's for the round, so a row made between planning's read and
        authorizing is not seen by the count of a message-only round (#3872).

        Args:
            state: The round.
            tool: The call's declaration; ``send_text``'s for a message.
            built: What the built check made of it.
            kind: The call's kind; for a message, sorted from its place.
            thing: The call's thing; for a message, read from its place.
            message: For a ``send_text`` call or the round's own message, the message.
            mark: Whether the check of a send has the call beyond the work's mark.
            askable: Whether a card can ask about it: never for ``request_approval``.

        Returns:
            What it worked out, settled, for the stand-in's count to read (ADR-0398 §6:4);
            ``None`` wherever it works nothing out.
        """
        count = state.say
        if count is None:
            return None
        try:
            # §7:2: the tables the built check last read in the round, or else those its
            # offer was narrowed by; the count reads none of its own.
            tables = count.facts.tables if state.tables is None else state.tables
            if tables is None:
                return None
            place = None if message is None else message.place
            if message is not None:
                thing = call_thing(TEXT_CAPABILITY, place=place)
                audience = PeopleSet.anyone() if message.audience is None else message.audience
                mark = (
                    send_outcome(audience, state.mark, person=state.person)
                    is SendCheckOutcome.BEYOND_THE_MARK
                )
                askable = message.call_id is not None
                sorted_into = _sorted_text(
                    message,
                    replies=count.replies_into,
                    own=count.own,
                    requesters=frozenset(count.facts.carries.persons),
                )
                if isinstance(sorted_into, Broken):
                    return None
                kind = sorted_into
            reply = place is not None and place in count.replies_into
            worked = worked_out(
                table_of(tables, kind),
                facts=count.facts,
                reply=reply,
                person=state.person,
                askable=askable,
            )
            if worked.outcome is WorkedOutcome.SECOND_CARD:
                # ADR-0381 §5:2, §6: a call with no thing asks the work's person; a thing's
                # holder is the one the built check read in the round. The count reads no
                # record of its own, so a holder no one read leaves the call unworked.
                if thing is not None and thing not in state.holders:
                    return None
                holder = state.person if thing is None else state.holders[thing]
                worked = second_card_settled(worked, person=state.person, holder=holder)
            if worked.outcome.built_as is built:
                return worked
            say_counted(
                sight=count.sight,
                tool=None if message is not None and not askable else str(tool.capability),
                into_input_place=reply,
                facts=count.facts,
                built=built,
                worked=worked.outcome,
                also=AlsoNeeded.of(mark=mark, rule=False),
            )
        except Exception:  # the count is read beside the check, never in its place
            _log.warning("say_check_unrun", stage="authorizing", reason="defect")
            return None
        return worked

    # --- the stand-in's two rules, counted (ADR-0398 §6:4) -----------------------------

    def _hold_counted(self, held: HeldBy, ruled: _Ruled, state: _Round) -> None:
        """Write §6:4's one event for a call ``held`` holds, changing nothing (§6:2).

        Each other check that already needs a yes of it is read as the checks after the
        policy read it, beside them and never in their place: the built check's yes, the
        mark (the check of a send, counting), and a rule's. For the floor, whether the
        policy asks on another ground is asked of it once more, over a copy with the fact
        cleared and given no time (:func:`asks_without_the_floor`); a call the stand-in
        holds the policy allowed. The two holds that read the plan store, an unknown
        repeat's and a call already on a card, are not read. A fault is logged under a
        fixed event name and never reaches a verdict.
        """
        try:
            request = ruled.request
            also: set[AlsoAsks] = set()
            if ruled.yes is not None:
                also.add(AlsoAsks.CHECK)
            if held is HeldBy.LINEAGE_FLOOR:
                asks = asks_without_the_floor(self._policy, request)
                if asks is None:
                    also.add(AlsoAsks.POLICY_UNKNOWN)
                elif asks:
                    also.add(AlsoAsks.POLICY)
            if self._call_send(request, state) is SendCheckOutcome.BEYOND_THE_MARK:
                also.add(AlsoAsks.MARK)
            count = state.say
            hold_counted(
                held,
                tool=str(request.tool.capability),
                worked=ruled.worked,
                facts=None if count is None else count.facts,
                sight=None if count is None else count.sight,
                also=also,
            )
        except Exception:  # the count is read beside the rules, never in their place
            _log.warning("stand_in_count_unrun", stage="authorizing", reason="defect")

    def _message(self, snapshot: RoundToAuthorize, message: RoundMessage) -> MessageVerdict:
        """A message's place, and nothing else, checked (§4:7).

        The round's own message, or a ``text`` call, which is the round's message in the
        form of a call and is checked by the same rule (ADR-0356 §7:7): no place is
        widened (§7:10).
        """
        if snapshot.places is not None:
            # ADR-0350 §6:7: the one place on its list it names, a place gone since the
            # list was built included, and none off it.
            if message.place is None or message.place not in snapshot.places:
                _log.info("authorizing_message_not_allowed", stage="authorizing")
                return MessageVerdict(
                    place=message.place,
                    allowed=False,
                    reason=_OFF_THE_LIST,
                    call_id=message.call_id,
                )
            if message.place in snapshot.gone:
                _log.info("authorizing_message_not_allowed", stage="authorizing")
                return MessageVerdict(
                    place=message.place,
                    allowed=False,
                    reason=_GONE_SINCE,
                    call_id=message.call_id,
                )
            return MessageVerdict(
                place=message.place,
                allowed=True,
                effect_id=self._new_effect_id(),
                call_id=message.call_id,
            )
        if message.place is None or (
            message.place != snapshot.input_place
            # ADR-0361 §7:3: or a place an input taken by a take came from.
            and message.place not in snapshot.taken_places
            # ADR-0364 §9:3: or, for a ``send_text`` call, any connection the work was
            # shown that takes a text message.
            and (message.call_id is None or message.place not in snapshot.shown_places)
        ):
            _log.info("authorizing_message_not_allowed", stage="authorizing")
            return MessageVerdict(
                place=message.place, allowed=False, reason=_ELSEWHERE, call_id=message.call_id
            )
        return MessageVerdict(
            place=message.place,
            allowed=True,
            effect_id=self._new_effect_id(),
            call_id=message.call_id,
        )


async def _story_activations(stories: Bound[StoryStore], activation_id: str) -> tuple[str, ...]:
    """The activations of the episodes in this activation's stories, as they stand now.

    Each story the activation belongs to directly, read whole, page by page; each
    activation once, in the order found (ADR-0306 §5:9, §6:3).

    Raises:
        StoryStoreError: If the store cannot be read, or a page's cursor does not
            move on.
    """
    member = StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation_id)
    found: list[str] = []
    for header in await stories.stories_of(member):
        cursor: int | None = None
        while True:
            page = await stories.view(header.story_id, cursor=cursor, limit=MAX_STORY_PAGE)
            if page is None:
                break
            found.extend(
                entry.member.id
                for entry in page.entries
                if entry.member.kind is StoryMemberKind.ACTIVATION
            )
            if page.next_cursor is None:
                break
            if cursor is not None and page.next_cursor <= cursor:
                msg = "the story store's cursor did not move on"
                raise StoryStoreError(msg)
            cursor = page.next_cursor
    return tuple(dict.fromkeys(found))
