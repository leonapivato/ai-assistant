"""The check for everyone in a work's say, worked out (ADR-0397 §2, §3, §6, §7:3).

The module's pure functions, over the canonical line store and the tools' own declarations:
whose authority a work would carry, a forward's and a relayed input's their author's, while
the built facts and readers stay as they are (§2:3, §2:7); whom the check would run for
(§2:2, §2:4, §6:5); each kind's reply line and how it is weighed (§6:1 to §6:3); the join
of the runs in its order, the first card's bar and the grant a ruling names (§2:5, §2:6,
§3:2); a card no one can be asked, and one a round's own message would need (§3:1, §3:6,
§3:7); and the event's fields, codes and levels alone (§7:3, §7:5).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final

import pytest
from sight_support import SIGHT
from structlog.testing import capture_logs
from test_authorizer import _tool

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    AuthorityKind,
    ChannelIdentity,
    ChannelInput,
    CheckedFor,
    CheckOutcome,
    CheckOutcomeKind,
    ClaimedAuthor,
    DefaultGrant,
    GrantHow,
    InputSender,
    JoinedInput,
    LineParts,
    PermissionLineKind,
    RecordedInputMessage,
    Say,
    Sureness,
    TextChannelPayload,
    WholeTextReply,
    WorkAuthority,
    WorkFacts,
    WorkFor,
)
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.orchestration.approvals import THE_APPROVALS
from ai_assistant.orchestration.channel_kinds import (
    ACCOUNT_KINDS,
    CONNECTION_KINDS,
    connection_kind,
)
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.say_check import (
    SAY_CHECK_COUNTED,
    AlsoNeeded,
    BuiltOutcome,
    SayCheckFacts,
    SayRun,
    WorkedOut,
    WorkedOutcome,
    WouldCarry,
    counted,
    reply_bar,
    runs_for,
    say_check_facts,
    second_card_settled,
    with_reply_line,
    worked_out,
    would_carry,
)
from ai_assistant.orchestration.work_facts import check_runs_for, persons_authority, started
from ai_assistant.testing import FakePermissionLineStore
from ai_assistant.testing.scores import OWNERS_SAY, messages_level, messages_say
from ai_assistant.tools.send_email import EMAIL

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.types import PermissionLine, ToolDefinition
    from ai_assistant.orchestration.activation_state import ActivationState

_AT: Final = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="conn-1:424242")
_CHAT: Final = "conversation:chat-1"
_ACCOUNT: Final = "account:conn-a"
_OWNER: Final = InputSender(person=OWNER_PERSON_ID, level=Sureness.NORMAL)
_UNIDENTIFIED: Final = InputSender(person=None, level=Sureness.NONE)
_SAM: Final = ClaimedAuthor(name="Sam", account_id=777)

#: A look-up, its default grant to anyone at none, as every look-up is declared (ADR-0407
#: §8:2).
_LOOKUP: Final = _tool(
    "lookup", default_grant=DefaultGrant(how=GrantHow.ALLOWED, bar=Sureness.NONE)
)
#: A write, its default grant to anyone at weak: a person's, as every write stays (§8:3).
_WRITE: Final = _tool("book", default_grant=DefaultGrant(how=GrantHow.ALLOWED, bar=Sureness.WEAK))
#: A booking, no default line: only a grant the owner makes covers it.
_BOOK: Final = _tool("book")

_OWNERS: Final = WouldCarry(persons=(OWNER_PERSON_ID,))


def _now() -> datetime:
    return _AT


def _message(sender: InputSender, *, forwarded: bool = False) -> RecordedInputMessage:
    return RecordedInputMessage(
        text="see this",
        sent_at=_AT,
        position=7,
        forwarded_from=_SAM if forwarded else None,
        sender=sender,
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
    )


def _on_the_line(*messages: RecordedInputMessage) -> ActivationState:
    """A line message, admitted as the engine admits one."""
    return admit_channel(
        ChannelInput(target=_LINE, payload=TextChannelPayload(text="see this")),
        WholeTextReply(),
        clock=_now,
        id_factory=lambda: "60f3c223-6a54-4b06-aab8-4fc397c3d43b",
        messages=messages,
    )


def _joining(sender: InputSender, *, forwarded: bool = False) -> JoinedInput:
    messages = _on_the_line(_message(sender, forwarded=forwarded)).trigger.messages
    return JoinedInput(
        joined_at=_AT,
        channel=_LINE,
        messages=messages,
        say=messages_say(messages),
        level=messages_level(messages),
    )


def _facts(
    say: Say = OWNERS_SAY,
    level: Sureness = Sureness.NORMAL,
    carries: WouldCarry = _OWNERS,
    sureness: Sureness | None = Sureness.NORMAL,
) -> SayCheckFacts:
    return SayCheckFacts(say=say, level=level, sureness=sureness, carries=carries)


_OWN_WORDS: Final = _facts()
_SEARCHED: Final = _facts(level=Sureness.WEAK)
#: A forward in the owner's chat: the owner at normal and anyone (ADR-0407 §5:2, §15).
_FORWARD: Final = _facts(say=Say.owner_with_a_stranger())
_UNIDENTIFIEDS: Final = _facts(
    say=Say.a_stranger(),
    level=Sureness.NONE,
    carries=WouldCarry(unidentified=True),
    sureness=Sureness.NONE,
)
_NO_AUTHORITY: Final = _facts(level=Sureness.NONE, carries=WouldCarry(), sureness=Sureness.NONE)


def _work(
    facts: SayCheckFacts,
    tool: ToolDefinition = _LOOKUP,
    lines: Sequence[PermissionLine] = (),
    **given: Any,
) -> WorkedOut:
    handed: dict[str, Any] = {"thing": None, "met": None, "person": OWNER_PERSON_ID}
    return worked_out(lines, tool, facts=facts, **{**handed, **given})


# --- whose authority a work would carry (§2:3, §2:7) ---------------------------------------


def test_the_owners_own_words_would_carry_what_their_facts_carry() -> None:
    state = _on_the_line(_message(_OWNER))
    assert would_carry(state.work_facts, state.trigger, state.joined) == _OWNERS


def test_a_forward_would_carry_its_authors_authority_and_the_built_facts_stay() -> None:
    """§2:3: worked out beside ``started``, which still records none, and the readers built
    on it, which still read none: nothing a built reader returns changes."""
    state = _on_the_line(_message(_OWNER, forwarded=True))
    assert state.work_facts is not None
    assert state.work_facts.authority == WorkAuthority.none()
    assert started(state.trigger) == state.work_facts
    assert persons_authority(state.work_facts, state.held_senders) is None
    assert would_carry(state.work_facts, state.trigger, state.joined) == _OWNERS


def test_a_relayed_input_would_carry_its_authors_authority() -> None:
    """§2:7: a relay mark changes no fact (ADR-0368 §2:4); the built reader still reads it
    as carrying none, and the check as running for no one."""
    state = _on_the_line(_message(_OWNER))
    facts = state.work_facts
    assert persons_authority(facts, state.held_senders, relayed=True) is None
    assert check_runs_for(facts, own_input=True, relayed=True) == (CheckedFor.no_one(),)
    assert would_carry(facts, state.trigger, state.joined) == _OWNERS


def test_an_unidentified_senders_forward_would_carry_an_unidentified_senders() -> None:
    state = _on_the_line(_message(_UNIDENTIFIED, forwarded=True))
    assert would_carry(state.work_facts, state.trigger, ()) == WouldCarry(unidentified=True)


def test_a_join_keeps_the_authority_only_where_the_joining_inputs_is_the_same() -> None:
    """ADR-0368 §2:5 as ``joined`` reads it, a forward joining read as its author's."""
    owners = _on_the_line(_message(_OWNER))
    none = WorkFacts(
        for_whom=WorkFor.for_person(OWNER_PERSON_ID),
        authority=WorkAuthority.none(),
        level=Sureness.NORMAL,
    )
    forward = (_joining(_OWNER, forwarded=True),)
    assert would_carry(none, owners.trigger, forward) == _OWNERS
    stranger = (_joining(_UNIDENTIFIED),)
    assert would_carry(none, owners.trigger, stranger) == WouldCarry()


def test_a_work_with_no_facts_or_no_sender_would_carry_none() -> None:
    approval = admit_channel(
        ChannelInput(target=THE_APPROVALS, payload=TextChannelPayload(text="approved")),
        None,
        clock=_now,
        id_factory=lambda: "60f3c223-6a54-4b06-aab8-4fc397c3d43b",
    )
    assert would_carry(approval.work_facts, approval.trigger, ()) == WouldCarry()
    assert would_carry(None, approval.trigger, ()) == WouldCarry()


def test_a_tasks_work_would_carry_its_authors_authority_in_advance() -> None:
    state = _on_the_line(_message(_OWNER))
    in_advance = WorkFacts(
        for_whom=WorkFor.for_person(OWNER_PERSON_ID),
        authority=WorkAuthority(kind=AuthorityKind.IN_ADVANCE, persons=(OWNER_PERSON_ID,)),
        level=Sureness.NORMAL,
    )
    assert would_carry(in_advance, state.trigger, ()) == _OWNERS


def test_the_round_reads_its_say_level_and_sureness_from_the_activations_state() -> None:
    """§2:1: one fold of the state, the values ADR-0395 §5 keeps."""
    state = _on_the_line(_message(_OWNER, forwarded=True))
    read = say_check_facts(state)
    assert read.say == state.say
    assert read.level == state.level
    assert read.sureness == state.sureness
    assert read.carries == _OWNERS
    assert read.detached() == read


def test_a_level_that_lowers_nothing_runs_at_the_sureness_or_none() -> None:
    assert _facts(level=Sureness.WEAK).context_level is Sureness.WEAK
    held = SayCheckFacts(say=ADDS_NO_ONE, level=LOWERS_NOTHING, sureness=None, carries=WouldCarry())
    assert held.context_level is Sureness.NONE
    assert held.detached() == held


# --- whom the check would run for (§2:2, §2:4, §6:5) -----------------------------------------


def _owner(level: Sureness) -> CheckedFor:
    return CheckedFor.for_person(OWNER_PERSON_ID, level)


@pytest.mark.parametrize(
    ("facts", "reply", "runs"),
    [
        (_OWN_WORDS, False, (SayRun(_owner(Sureness.NORMAL), carried=True),)),
        (_SEARCHED, False, (SayRun(_owner(Sureness.WEAK), carried=True),)),
        (
            _FORWARD,
            False,
            (
                SayRun(_owner(Sureness.NORMAL), carried=True),
                SayRun(CheckedFor.anyone(), carried=False),
            ),
        ),
        (_UNIDENTIFIEDS, False, (SayRun(CheckedFor.anyone(), carried=True),)),
        (
            _facts(say=Say.owner_with_a_stranger(), level=Sureness.WEAK),
            False,
            (
                SayRun(_owner(Sureness.WEAK), carried=True),
                SayRun(CheckedFor.anyone(), carried=False),
            ),
        ),
        (_NO_AUTHORITY, False, (SayRun(CheckedFor.no_one(), carried=True),)),
        (_NO_AUTHORITY, True, (SayRun(CheckedFor.anyone(), carried=True),)),
    ],
    ids=["own-words", "searched", "forward", "unidentified", "task-stranger", "none", "reply"],
)
def test_the_check_runs_for_each_voice_at_its_own_strength(
    facts: SayCheckFacts, *, reply: bool, runs: tuple[SayRun, ...]
) -> None:
    """ADR-0407 §3:2, §3:3: each person at the level of context, anyone's voice at none."""
    assert runs_for(facts, reply=reply) == runs


# --- the reply line (§6:1 to §6:3) -------------------------------------------------------


def test_the_two_chats_declare_a_reply_line_at_none_and_every_other_kind_none() -> None:
    """§6:1, exactly as it lists the kinds."""
    declared = {kind: one.reply_bar for kind, one in CONNECTION_KINDS.items()}
    assert declared == {
        "conversation": Sureness.NONE,
        "telegram": Sureness.NONE,
        "task_scheduler": None,
        "approvals": None,
    }
    assert all(one.reply_bar is None for one in ACCOUNT_KINDS.values())
    assert reply_bar(_CHAT) is Sureness.NONE
    assert reply_bar("telegram:conn-1:424242") is Sureness.NONE
    assert reply_bar(_ACCOUNT) is None
    undeclared = "informational_event:calendar"
    assert connection_kind(undeclared) is not None
    assert reply_bar(undeclared) is None
    assert reply_bar(None) is None


_LIMIT: Final = CheckOutcome(kind=CheckOutcomeKind.NOT_DONE_LIMIT)
_NO_GRANT: Final = CheckOutcome(kind=CheckOutcomeKind.NOT_DONE_NO_GRANT)
_ASKS: Final = CheckOutcome(kind=CheckOutcomeKind.NEEDS_YES_WITH_APPROVAL)
_NO_LINE: Final = CheckOutcome(kind=CheckOutcomeKind.ALLOWED_ON_NO_LINE)


def _short(bar: Sureness) -> CheckOutcome:
    return CheckOutcome(kind=CheckOutcomeKind.NEEDS_YES_SHORTFALL, bar=bar)


@pytest.mark.parametrize(
    ("outcome", "bar", "level", "weighed"),
    [
        (_LIMIT, Sureness.NONE, Sureness.STRONG, _LIMIT),
        (
            CheckOutcome(kind=CheckOutcomeKind.ALLOWED_ON_MADE_GRANT, line="line:1"),
            Sureness.NONE,
            Sureness.NONE,
            CheckOutcome(kind=CheckOutcomeKind.ALLOWED_ON_MADE_GRANT, line="line:1"),
        ),
        (_NO_GRANT, Sureness.NONE, Sureness.NONE, _NO_LINE),
        (_ASKS, Sureness.NONE, Sureness.NONE, _NO_LINE),
        (_short(Sureness.NORMAL), Sureness.NONE, Sureness.NONE, _NO_LINE),
        (_NO_GRANT, Sureness.NORMAL, Sureness.WEAK, _short(Sureness.NORMAL)),
        (_short(Sureness.STRONG), Sureness.NORMAL, Sureness.WEAK, _short(Sureness.NORMAL)),
        (_short(Sureness.WEAK), Sureness.NORMAL, Sureness.NONE, _short(Sureness.WEAK)),
        (_ASKS, Sureness.NORMAL, Sureness.WEAK, _ASKS),
    ],
    ids=[
        "a-limit-still-decides",
        "a-made-grant-still-named",
        "no-grant-allowed",
        "allows-beside-one-that-asks",
        "allows-beside-a-shortfall",
        "no-grant-falls-short",
        "the-lesser-bar",
        "the-lesser-bar-other-way",
        "asks-and-falls-short",
    ],
)
def test_a_reply_line_is_weighed_as_a_default_line(
    outcome: CheckOutcome, bar: Sureness, level: Sureness, weighed: CheckOutcome
) -> None:
    """§6:3, ADR-0379 §2: beside every other line, the first that applies deciding."""
    assert with_reply_line(outcome, bar=bar, level=level) == weighed


# --- the join, row by row of §2's table (§2:5, §3) ----------------------------------------


def test_the_owners_own_words_nothing_outside_come_out_as_built() -> None:
    """Row 1: the check runs for the owner at their sureness; allowed on no line."""
    found = _work(_OWN_WORDS)
    assert found.outcome is WorkedOutcome.ALLOWED
    assert found.runs[0].outcome == _NO_LINE


def test_after_a_search_a_call_at_normal_takes_the_first_card_and_one_at_weak_runs() -> None:
    """Row 2 (OUT-02, OUT-03): at weak a look-up runs; an email asks one first card, at its
    bar of normal (§3:2)."""
    assert _work(_SEARCHED).outcome is WorkedOutcome.ALLOWED
    email = _work(_SEARCHED, EMAIL)
    assert email.outcome is WorkedOutcome.FIRST_CARD_ON_THE_LEVEL
    assert email.bar is Sureness.NORMAL


def test_a_forward_in_the_owners_chat_looks_up_and_asks_for_a_write() -> None:
    """ADR-0407 §15's forward: the owner at normal and anyone at none; a look-up runs for
    both, and a write, a person's, falls short for anyone's voice alone and takes one first
    card to the owner, at weak (§3:4)."""
    looked = _work(_FORWARD)
    assert looked.outcome is WorkedOutcome.ALLOWED
    assert [one.checked_for for one in looked.runs] == [
        _owner(Sureness.NORMAL),
        CheckedFor.anyone(),
    ]
    wrote = _work(_FORWARD, _WRITE)
    assert wrote.outcome is WorkedOutcome.FIRST_CARD_ON_ANOTHER
    assert wrote.bar is Sureness.WEAK
    assert [one.outcome for one in wrote.runs] == [_NO_LINE, _short(Sureness.WEAK)]
    sent = _work(_FORWARD, EMAIL)
    assert sent.outcome is WorkedOutcome.FIRST_CARD_ON_ANOTHER
    assert sent.bar is Sureness.NORMAL


def test_anyones_voice_runs_at_none_whatever_the_owners_strength() -> None:
    """ADR-0407 §3:3: nothing a work reads gives another voice the work's person's strength;
    a strong owner's work holding anyone's voice still runs it at none."""
    strong = _facts(say=Say.owner_with_a_stranger(), level=Sureness.STRONG)
    found = _work(strong, _WRITE)
    assert [one.checked_for for one in found.runs] == [
        _owner(Sureness.STRONG),
        CheckedFor.anyone(),
    ]
    assert found.outcome is WorkedOutcome.FIRST_CARD_ON_ANOTHER


def test_an_unknown_sender_looks_up_and_writes_nothing_no_one_asked() -> None:
    """ADR-0407 §15's unknown sender in a chat set to anyone: anyone at none, in a work that
    is no person's; a look-up runs, and a write is not done, no one asked (§3:4)."""
    assert _work(_UNIDENTIFIEDS, person=None).outcome is WorkedOutcome.ALLOWED
    for tool in (_WRITE, EMAIL):
        found = _work(_UNIDENTIFIEDS, tool, person=None)
        assert found.outcome is WorkedOutcome.NOT_DONE_NO_ONE_TO_ASK
        assert found.bar is None


def test_a_forwards_reply_into_its_chat_goes_under_the_reply_line() -> None:
    """§6's closing note: every reply into the owner's chat goes at any level and say."""
    found = _work(_FORWARD, TEXT_CALL, thing="conversation", reply=True, place=_CHAT)
    assert found.outcome is WorkedOutcome.ALLOWED


def test_an_unidentified_senders_call_is_not_done_with_no_one_asked() -> None:
    """Row 4 (ADR-0368 §7:4): no person's work asks no one."""
    found = _work(_UNIDENTIFIEDS, _WRITE, person=None)
    assert found.outcome is WorkedOutcome.NOT_DONE_NO_ONE_TO_ASK
    assert found.bar is None


async def test_a_task_whose_say_holds_a_stranger_asks_its_author_for_anothers_shortfall() -> None:
    """Row 5: its author, and anyone; a booking only the owner's grant covers is no one's
    for the stranger, so its author is asked on the first card, at their grant's bar."""
    lines = FakePermissionLineStore(now=_now)
    await lines.record_making(
        LineParts(
            kind=PermissionLineKind.GRANT,
            who=OWNER_PERSON_ID,
            action="book",
            how=GrantHow.ALLOWED,
            bar=Sureness.WEAK,
        ),
        by=OWNER_PERSON_ID,
    )
    standing = tuple(await lines.standing())
    task = _facts(say=Say.owner_with_a_stranger())
    found = _work(task, _BOOK, standing)
    assert found.outcome is WorkedOutcome.FIRST_CARD_ON_ANOTHER
    assert found.bar is Sureness.WEAK
    assert found.rests_on is None, "§2:6: a ruling names no grant where the check ran for two"
    alone = _work(_OWN_WORDS, _BOOK, standing)
    assert alone.outcome is WorkedOutcome.ALLOWED
    assert alone.rests_on == str(standing[0].id), "§2:6: run for one alone, it is named"


async def test_a_limit_or_no_grant_for_the_works_own_person_asks_no_one() -> None:
    """§2:5's first limb: never carded, whoever else is in the say."""
    lines = FakePermissionLineStore(now=_now)
    await lines.record_making(
        LineParts(kind=PermissionLineKind.LIMIT, who=OWNER_PERSON_ID, action="lookup"),
        by=OWNER_PERSON_ID,
    )
    standing = tuple(await lines.standing())
    assert _work(_FORWARD, lines=standing).outcome is WorkedOutcome.NOT_DONE
    assert _work(_OWN_WORDS, _BOOK).outcome is WorkedOutcome.NOT_DONE


async def test_a_grant_that_asks_is_the_second_card_settled_by_whose_thing_it_is() -> None:
    """§2:5's third limb, §3:7: the second card to the work's own person, and not done, no
    one asked, where the thing is no one's or someone else's."""
    lines = FakePermissionLineStore(now=_now)
    await lines.record_making(
        LineParts(
            kind=PermissionLineKind.GRANT,
            who=OWNER_PERSON_ID,
            action="book",
            how=GrantHow.WITH_APPROVAL,
            bar=Sureness.WEAK,
        ),
        by=OWNER_PERSON_ID,
    )
    found = _work(_OWN_WORDS, _BOOK, tuple(await lines.standing()))
    assert found.outcome is WorkedOutcome.SECOND_CARD
    owner = OWNER_PERSON_ID
    assert second_card_settled(found, person=owner, holder=owner) == found
    for holder in (None, "person:someone-else"):
        settled = second_card_settled(found, person=owner, holder=holder)
        assert settled.outcome is WorkedOutcome.NOT_DONE_NO_ONE_TO_ASK
    assert second_card_settled(_work(_OWN_WORDS), person=owner, holder=None).outcome is (
        WorkedOutcome.ALLOWED
    )


def test_a_work_with_no_authority_does_nothing_but_reply_as_anyone_at_none() -> None:
    """§2:4, §6:5: every other call stays as ADR-0368 §7:5 rules it."""
    assert _work(_NO_AUTHORITY).outcome is WorkedOutcome.NOT_DONE
    reply = _work(_NO_AUTHORITY, TEXT_CALL, thing="conversation", reply=True, place=_CHAT)
    assert reply.outcome is WorkedOutcome.ALLOWED
    assert [one.checked_for for one in reply.runs] == [CheckedFor.anyone()]
    into = _work(_NO_AUTHORITY, TEXT_CALL, thing="conversation", reply=False, place=_CHAT)
    assert into.outcome is WorkedOutcome.NOT_DONE


def test_a_reply_into_a_place_whose_kind_declares_no_reply_line_has_only_text_lines() -> None:
    """§6:1, §6:8: no reply line covers it, so ``send_text``'s own default line, at weak,
    falls short at none, and in a work that is no person's carrying none no one is asked."""
    found = _work(_NO_AUTHORITY, TEXT_CALL, reply=True, place="approvals:approvals")
    assert found.outcome is WorkedOutcome.NOT_DONE_NO_ONE_TO_ASK
    assert found.runs[0].outcome == _short(Sureness.WEAK)


def test_a_round_message_or_request_approval_needing_a_card_is_not_asked() -> None:
    """§3:6, §5:4: no card can carry either, so it is not done."""
    found = _work(_FORWARD, TEXT_CALL, thing="telegram:conn-1:424242", askable=False)
    assert found.outcome is WorkedOutcome.NOT_DONE
    asked = _work(_FORWARD, TEXT_CALL, thing="telegram:conn-1:424242")
    assert asked.outcome is WorkedOutcome.FIRST_CARD_ON_ANOTHER


def test_a_card_in_a_work_carrying_no_persons_authority_asks_no_one() -> None:
    """§3:1: a card goes to the person whose authority the work carries, in their work."""
    both = WouldCarry((OWNER_PERSON_ID,), unidentified=True)
    email = _work(_facts(level=Sureness.WEAK, carries=both), EMAIL)
    assert email.outcome is WorkedOutcome.NOT_DONE_NO_ONE_TO_ASK
    assert _work(_SEARCHED, EMAIL, person=None).outcome is WorkedOutcome.NOT_DONE_NO_ONE_TO_ASK


def test_each_worked_out_outcome_reads_as_one_built_word() -> None:
    words = {one: one.built_as for one in WorkedOutcome}
    assert words == {
        WorkedOutcome.ALLOWED: BuiltOutcome.ALLOWED,
        WorkedOutcome.FIRST_CARD_ON_THE_LEVEL: BuiltOutcome.NEEDS_A_YES,
        WorkedOutcome.FIRST_CARD_ON_ANOTHER: BuiltOutcome.NEEDS_A_YES,
        WorkedOutcome.FIRST_CARD_ON_BOTH: BuiltOutcome.NEEDS_A_YES,
        WorkedOutcome.SECOND_CARD: BuiltOutcome.NEEDS_A_YES,
        WorkedOutcome.NOT_DONE: BuiltOutcome.NOT_DONE,
        WorkedOutcome.NOT_DONE_NO_ONE_TO_ASK: BuiltOutcome.NOT_DONE,
    }
    assert AlsoNeeded.of(mark=False, rule=False) is AlsoNeeded.NEITHER
    assert AlsoNeeded.of(mark=True, rule=False) is AlsoNeeded.MARK
    assert AlsoNeeded.of(mark=False, rule=True) is AlsoNeeded.RULE
    assert AlsoNeeded.of(mark=True, rule=True) is AlsoNeeded.BOTH


# --- the event (§7:3, §7:5) ----------------------------------------------------------------


def test_the_event_carries_codes_and_levels_alone() -> None:
    with capture_logs() as logs:
        counted(
            sight=SIGHT,
            tool="send_email",
            into_input_place=False,
            facts=_SEARCHED,
            built=BuiltOutcome.ALLOWED,
            worked=WorkedOutcome.FIRST_CARD_ON_THE_LEVEL,
            also=AlsoNeeded.BOTH,
        )
    assert logs == [
        {
            "event": SAY_CHECK_COUNTED,
            "log_level": "info",
            "stage": "authorizing",
            "reader": SIGHT.reader.value,
            "bounds": list(SIGHT.codes),
            "tool": "send_email",
            "into_input_place": False,
            "say": "owner",
            "sureness": "normal",
            "context_level": "weak",
            "built": "allowed",
            "worked_out": "first_card_on_the_level",
            "also_needs_yes": "both",
        }
    ]


def test_the_event_keeps_every_field_through_the_configured_chain() -> None:
    """The line a running hub writes, through the chain ``core.logging`` configures rather
    than ``capture_logs``, which skips it (#3865): ``add_log_level`` owns ``level``, so the
    level of context is ``context_level``; whether it is a reply is under a key naming no
    reply; and the redaction masks no field."""
    import structlog  # noqa: PLC0415 — the configured chain, read here

    from ai_assistant.core.config import Settings  # noqa: PLC0415 — configured here
    from ai_assistant.core.logging import REDACTED, configure_logging  # noqa: PLC0415

    configure_logging(Settings())
    chain = structlog.get_config()["processors"]
    captured = structlog.testing.LogCapture()
    structlog.configure(processors=[*chain[:-1], captured])
    counted(
        sight=SIGHT,
        tool="send_text",
        into_input_place=True,
        facts=_FORWARD,
        built=BuiltOutcome.NOT_DONE,
        worked=WorkedOutcome.FIRST_CARD_ON_BOTH,
        also=AlsoNeeded.MARK,
    )
    (line,) = (one for one in captured.entries if one["event"] == SAY_CHECK_COUNTED)
    assert line["level"] == "info"
    assert line["context_level"] == "normal"
    assert line["sureness"] == "normal"
    assert line["into_input_place"] is True
    assert line["say"] == "both"
    assert line["worked_out"] == "first_card_on_both"
    assert line["also_needs_yes"] == "mark"
    assert REDACTED not in line.values()
