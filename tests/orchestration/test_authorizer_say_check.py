"""ADR-0397's check, worked out beside the authorizer's and counted (§7:1 to §7:3, §7:5).

Over the stage and the canonical fakes, as the composition root builds it, counting: for
each work kind of §2's table, every call, ``text`` call and round's own message is decided
exactly as it is with nothing worked out, the verdicts, the calls handed on, the messages
and the rulings recorded all alike (§1:3, §7:2); and one ``say_check_counted`` event is
written for each whose worked-out outcome differs from the built one, in codes and levels
alone (§7:3, §7:5). A call under a ticket writes none, and a stage refuses to be built
deciding, which only the switch builds (§7:1, §7:6).
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

import anyio
import pytest
from sight_support import SIGHT, holder
from structlog.testing import capture_logs
from test_authorizer import _AT, _call, _episode, _Ids, _now, _round, _tool
from test_authorizer_send_check import _ASK_EMAIL, _Allowing, _asking, _email_values, _sends

from ai_assistant.core.types import (
    ANYONE_GROUP_ID,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationEffect,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    CallCheckKind,
    CheckedFor,
    DefaultGrant,
    GrantHow,
    LineParts,
    PeopleSet,
    PermissionLineKind,
    PlanningRound,
    ProposedCall,
    RecordHome,
    Say,
    Sureness,
    ThingKey,
    ThingRecord,
)
from ai_assistant.orchestration import authorizer
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL, AskedFrom
from ai_assistant.orchestration.authorizer import (
    AuthorizingStage,
    CallToAuthorize,
    RoundAuthorization,
    RoundMessage,
    RoundToAuthorize,
    Verdict,
    WorkingRecord,
)
from ai_assistant.orchestration.permission_check import CheckSubject
from ai_assistant.orchestration.said import say_kind
from ai_assistant.orchestration.say_check import (
    SAY_CHECK_COUNTED,
    SayCheckFacts,
    SayCheckMode,
    WouldCarry,
)
from ai_assistant.testing import (
    OWNERS_MARK,
    OWNERS_SCORE,
    FakeAuditTrail,
    FakeEgressBinder,
    FakeMemoryStore,
    FakePermissionLineStore,
    FakePlanStore,
    FakeStoryStore,
    FakeToolRegistry,
)
from ai_assistant.testing.scores import OWNERS_SAY
from ai_assistant.tools.send_email import EMAIL

if TYPE_CHECKING:
    from collections.abc import MutableMapping, Sequence

    from ai_assistant.core.types import PermissionLine, RequestedCall

pytestmark = pytest.mark.anyio

_CHAT: Final = "conversation:c1"
_LINE: Final = "telegram:conn-1:424242"
_APPROVALS: Final = "approvals:approvals"
_SCHEDULE: Final = "task_scheduler:schedule"
_WORDS: Final = "On my way."

#: A look-up, its default grant to anyone at none, as every look-up is declared (ADR-0407
#: §8:2).
_LOOKUP: Final = _tool(
    "lookup", default_grant=DefaultGrant(how=GrantHow.ALLOWED, bar=Sureness.NONE)
)
#: A booking with no default line: only a grant the owner makes covers it.
_BOOK: Final = _tool("book")

_OWNER_AT_NORMAL: Final = CheckSubject(
    runs=(CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),)
)
_NO_ONE: Final = CheckSubject(runs=(CheckedFor.no_one(),))
_ANYONE: Final = CheckSubject(runs=(CheckedFor.anyone(),))
_OWNERS: Final = WouldCarry(persons=(OWNER_PERSON_ID,))


def _read(
    say: Say = OWNERS_SAY,
    level: Sureness = Sureness.NORMAL,
    carries: WouldCarry = _OWNERS,
    sureness: Sureness = Sureness.NORMAL,
) -> SayCheckFacts:
    # The lines planning's offer read for the round: a store holding no made line.
    return SayCheckFacts(say=say, level=level, sureness=sureness, carries=carries, lines=())


#: §2's table, row by row, as the round would be handed what it reads.
_OWN_WORDS: Final = _read()
_SEARCHED: Final = _read(level=Sureness.WEAK)
#: A forward in the owner's chat: the owner at normal and anyone (ADR-0407 §5:2, §15).
_FORWARD: Final = _read(say=Say.owner_with_a_stranger())
_UNIDENTIFIED: Final = _read(
    say=Say.a_stranger(),
    level=Sureness.NONE,
    carries=WouldCarry(unidentified=True),
    sureness=Sureness.NONE,
)
_TASK_WITH_A_STRANGER: Final = _read(say=Say.owner_with_a_stranger())
_NO_AUTHORITY: Final = _read(level=Sureness.NONE, carries=WouldCarry(), sureness=Sureness.NONE)


class _Hub:
    """The stage counting, with a line store, the owner's email account bound, over fakes."""

    def __init__(self, lines: Any = None, things: Any = None) -> None:
        self.lines: Any = FakePermissionLineStore(now=_now) if lines is None else lines
        binder = FakeEgressBinder()
        binder.register_egress(EMAIL, reference="conn-a", identity="me@example.invalid")
        self.memory = FakeMemoryStore(now=_now)
        self.plans = FakePlanStore()
        self.trail = FakeAuditTrail(now=_now, lines=self.lines)
        self.stage = AuthorizingStage(
            stores=holder(stories=FakeStoryStore(now=_now), memory=self.memory, plans=self.plans),
            registry=FakeToolRegistry((_LOOKUP, _BOOK, EMAIL, REQUEST_APPROVAL)),
            policy=_Allowing(),
            trail=self.trail,
            binder=binder,
            lines=self.lines,
            things=things,
            now=_now,
            new_decision_id=_Ids("decision"),
            new_effect_id=_Ids("effect"),
            say_check=SayCheckMode.COUNT,
        )

    async def authorize(self, given: RoundToAuthorize) -> RoundAuthorization:
        episode = _episode()
        if await self.memory.get(episode.id) is None:
            await self.memory.add(episode)
        return await self.stage.authorize(given, sight=SIGHT)


async def _grant(lines: FakePermissionLineStore, action: str, bar: Sureness) -> None:
    await lines.record_making(
        LineParts(
            kind=PermissionLineKind.GRANT,
            who=OWNER_PERSON_ID,
            action=action,
            how=GrantHow.ALLOWED,
            bar=bar,
        ),
        by=OWNER_PERSON_ID,
    )


def _counted(logs: Sequence[MutableMapping[str, Any]]) -> list[MutableMapping[str, Any]]:
    return [one for one in logs if one["event"] == SAY_CHECK_COUNTED]


def _event(  # noqa: PLR0913 — §7:3's fields a case varies
    tool: str | None,
    read: SayCheckFacts,
    *,
    built: str,
    worked: str,
    reply: bool = False,
    also: str = "neither",
) -> dict[str, Any]:
    return {
        "event": SAY_CHECK_COUNTED,
        "log_level": "info",
        "stage": "authorizing",
        "reader": SIGHT.reader.value,
        "bounds": list(SIGHT.codes),
        "tool": tool,
        "into_input_place": reply,
        "say": say_kind(read.say),
        "sureness": read.sureness.value if read.sureness is not None else "unset",
        "context_level": read.context_level.value,
        "built": built,
        "worked_out": worked,
        "also_needs_yes": also,
    }


async def _as_built(
    given: RoundToAuthorize, *, grants: Sequence[tuple[str, Sureness]] = ()
) -> list[MutableMapping[str, Any]]:
    """``given`` decided with what it reads handed in, and without: alike, every verdict,
    call handed on, message and ruling (§1:3, §7:2). The events counting wrote."""
    counting, plain = _Hub(), _Hub()
    for hub in (counting, plain):
        for action, bar in grants:
            await _grant(hub.lines, action, bar)
    with capture_logs() as logs:
        decided = await counting.authorize(given)
    before = await plain.authorize(replace(given, say_check=None))
    assert decided == before
    assert await counting.trail.export() == await plain.trail.export()
    return _counted(logs)


def _messages(
    *, place: str, input_place: str = _CHAT, own: bool = True, text: bool = True, **facts: Any
) -> RoundToAuthorize:
    """A ``send_text`` into ``place`` and the round's own message into it too, the work's
    input from ``input_place``."""
    call = ProposedCall(call_id="t1", name="send_text", arguments={"words": _WORDS})
    return _sends(
        RoundToAuthorize(
            activation_id="act-1",
            round=PlanningRound(id="round:1", recorded_at=_AT, calls=(call,) if text else ()),
            working=WorkingRecord(),
            input_place=input_place,
            input_places=(input_place,),
            shown_places=(place,),
            message=RoundMessage(_WORDS, place, audience=PeopleSet.owner()) if own else None,
            call_messages=(RoundMessage(_WORDS, place, "t1", audience=PeopleSet.owner()),)
            if text
            else (),
        ),
        **facts,
    )


def _calls(*names: str, **facts: Any) -> RoundToAuthorize:
    arguments = {"lookup": {"q": "trains to Lyon"}, "book": {"q": "a table"}}
    proposed = [
        _call(f"c{n}", name, **(_email_values() if name == "send_email" else arguments[name]))
        for n, name in enumerate(names, 1)
    ]
    return _sends(_round(*proposed), **facts)


# --- §2's table, row by row --------------------------------------------------------------


async def test_the_owners_own_words_nothing_outside_write_no_event() -> None:
    """Row 1, §7's evidence: the check runs for the owner at their sureness, as today."""
    for given in (
        _calls("lookup", "send_email", check_for=_OWNER_AT_NORMAL, say_check=_OWN_WORDS),
        _messages(place=_CHAT, check_for=_OWNER_AT_NORMAL, say_check=_OWN_WORDS),
    ):
        assert await _as_built(given) == []


async def test_after_a_search_an_email_writes_the_first_card_and_a_look_up_none() -> None:
    """Row 2 (OUT-02, OUT-03): the look-up's bar is weak and it runs; the email's is normal,
    so it writes "the first card, on the level", the mark's yes and the email rule's also
    needed, as one card carries them (§3:5)."""
    given = _calls("lookup", "send_email", check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED)
    assert await _as_built(given) == [
        _event(
            "send_email", _SEARCHED, built="allowed", worked="first_card_on_the_level", also="both"
        )
    ]


async def test_a_forwards_look_up_is_worked_out_allowed_and_its_email_carded() -> None:
    """ADR-0407 §15's forward: built, the check runs for no one and neither is done; worked
    out, the owner at normal and anyone at none both may look up, and anyone's voice falls
    short of the email, which takes the first card."""
    given = _calls("lookup", "send_email", check_for=_NO_ONE, say_check=_FORWARD)
    assert await _as_built(given) == [
        _event("lookup", _FORWARD, built="not_done", worked="allowed"),
        _event(
            "send_email", _FORWARD, built="not_done", worked="first_card_on_another", also="both"
        ),
    ]


async def test_a_forwards_reply_writes_none() -> None:
    """§6's closing note: a reply into the owner's chat goes at any level and with any say,
    a ``send_text`` and the round's own message alike."""
    given = _messages(place=_CHAT, check_for=_NO_ONE, say_check=_FORWARD)
    assert await _as_built(given) == []


async def test_an_unidentified_senders_work_writes_none() -> None:
    """Row 4: not done, no one asked, as today (ADR-0368 §7:4)."""
    for given in (
        _calls("lookup", "send_email", check_for=_ANYONE, person=None, say_check=_UNIDENTIFIED),
        _messages(place=_CHAT, check_for=_ANYONE, person=None, say_check=_UNIDENTIFIED),
    ):
        assert await _as_built(given) == []


async def test_a_task_whose_say_holds_a_stranger_writes_the_first_card_on_another() -> None:
    """Row 5: its author, and anyone; a booking only the owner's grant covers is allowed for
    its author and not for the stranger, so its author is asked on the first card."""
    given = _calls("book", check_for=_OWNER_AT_NORMAL, say_check=_TASK_WITH_A_STRANGER)
    assert await _as_built(given, grants=[("book", Sureness.WEAK)]) == [
        _event("book", _TASK_WITH_A_STRANGER, built="allowed", worked="first_card_on_another")
    ]


async def test_a_work_with_no_authority_writes_not_done_for_a_message_that_is_no_reply() -> None:
    """§2:4, §6:4: the round's own message of a task the assistant set, into the owner's
    chat, is no reply: it is checked, for no one, and is not done; built, it is not checked."""
    given = _messages(
        place=_CHAT,
        input_place=_SCHEDULE,
        text=False,
        check_for=_NO_ONE,
        say_check=_NO_AUTHORITY,
    )
    assert await _as_built(given) == [
        _event(None, _NO_AUTHORITY, built="allowed", worked="not_done")
    ]


async def test_an_approvals_reply_where_the_request_was_asked_writes_none() -> None:
    """§6:6, §6:5: a reply, checked for a member of anyone at none, which the chat's reply
    line covers."""
    given = _messages(
        place=_CHAT,
        input_place=_APPROVALS,
        check_for=_NO_ONE,
        asked_from=AskedFrom(places=(_CHAT,), read=True),
        say_check=_NO_AUTHORITY,
    )
    assert await _as_built(given) == []


async def test_a_limit_on_text_for_anyone_still_covers_a_reply() -> None:
    """§6:3, ADR-0379 §2:2: a reply built outside the check is counted not done."""
    counting = _Hub()
    await counting.lines.record_making(
        LineParts(kind=PermissionLineKind.LIMIT, who=ANYONE_GROUP_ID, action="send_text"),
        by=OWNER_PERSON_ID,
    )
    given = _messages(
        place=_CHAT,
        input_place=_APPROVALS,
        own=False,
        check_for=_NO_ONE,
        asked_from=AskedFrom(places=(_CHAT,), read=True),
        say_check=replace(_NO_AUTHORITY, lines=tuple(await counting.lines.standing())),
    )
    with capture_logs() as logs:
        decided = await counting.authorize(given)
    (text,) = decided.call_messages
    assert text.allowed
    assert text.check is not None
    assert text.check.kind is CallCheckKind.OUTSIDE
    assert _counted(logs) == [
        _event("send_text", _NO_AUTHORITY, built="allowed", worked="not_done", reply=True)
    ]


async def test_a_message_that_would_need_a_yes_a_round_s_not_sent_a_texts_carded() -> None:
    """§3:6: in a forward's work, into the line's chat, which no input came from: the round's
    own message would need a yes and is not sent; a ``send_text`` would be asked on its card,
    where built it is not sent."""
    given = _messages(place=_LINE, check_for=_NO_ONE, say_check=_FORWARD)
    assert await _as_built(given) == [
        _event(None, _FORWARD, built="allowed", worked="not_done"),
        _event("send_text", _FORWARD, built="not_done", worked="first_card_on_another"),
    ]


async def test_request_approval_s_own_check_is_worked_out_and_never_carded() -> None:
    """§5:4, ADR-0407 §8:2: in a forward's work its own check, at a bar of none, allows it
    for the owner and anyone, where built, for no one, it falls short and is not done."""
    given = _asking(_ASK_EMAIL, check_for=_NO_ONE, say_check=_FORWARD)
    assert await _as_built(given) == [
        _event("request_approval", _FORWARD, built="not_done", worked="allowed")
    ]


async def test_a_call_under_a_ticket_is_not_worked_out_and_writes_none() -> None:
    """§2:1, §7:5: checked for its tapper alone, as built."""
    hub = _Hub()
    asked = await hub.authorize(_asking(_ASK_EMAIL, check_for=_OWNER_AT_NORMAL))
    (asking,) = asked.allowed
    requested: RequestedCall | None = asking.requested
    assert requested is not None
    request = ApprovalRequest(
        placement=OWNERS_SCORE,
        mark=OWNERS_MARK,
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
        id="approval:1",
        person=OWNER_PERSON_ID,
        activation_id="act-asker",
        round="round:ask",
        call=requested,
        why="You asked me to write to Anna.",
        written_at=_AT,
        expires_at=_AT.replace(year=_AT.year + 1),
    )
    effect = ActivationEffect(
        placement=OWNERS_SCORE,
        home=RecordHome.owners(),
        id="effect:ask",
        activation_id="act-asker",
        round="round:ask",
        capability="request_approval",
        values_digest="0" * 64,
        decision_id="decision:ask",
        claimed_at=_AT,
        request=request.id,
    )
    await hub.plans.write_approval_request(request, effect, match=None)
    tap = ApprovalTap(
        who=ApprovalGiver.USER_TAP_ON_HUB_PANEL,
        at=_AT,
        person=OWNER_PERSON_ID,
        level=Sureness.NORMAL,
    )
    await hub.plans.answer_approval_request(request.id, ApprovalRequestState.APPROVED, tap)
    given = _sends(
        RoundToAuthorize(
            activation_id="act-1",
            round=PlanningRound(
                id="round:1",
                recorded_at=_AT,
                calls=(ProposedCall(call_id="run-1", name="run_approved", arguments={}),),
            ),
            working=WorkingRecord(),
            calls=(
                CallToAuthorize(
                    ProposedCall(call_id="run-1", name="send_email", arguments={}),
                    ticket=str(request.id),
                ),
            ),
            input_place=_APPROVALS,
            tickets=frozenset({str(request.id)}),
            check_for=_NO_ONE,
            say_check=_FORWARD,
        )
    )
    with capture_logs() as logs:
        decided = await hub.authorize(given)
    (verdict,) = decided.verdicts
    assert verdict.verdict is Verdict.ALLOWED
    assert _counted(logs) == []


# --- the mode, and a count that never reaches a verdict ---------------------------------------


@pytest.mark.parametrize("mode", list(SayCheckMode))
def test_the_stage_keeps_the_mode_it_is_built_with(mode: SayCheckMode) -> None:
    """§7:1, §7:6: the mode is fixed at construction and kept as given, deciding included,
    which the switch builds; a stage given none counts."""
    built = AuthorizingStage(
        stores=holder(),
        registry=FakeToolRegistry(()),
        policy=_Allowing(),
        trail=FakeAuditTrail(now=_now),
        say_check=mode,
    )
    assert built.say_check is mode
    assert _Hub().stage.say_check is SayCheckMode.COUNT


async def test_a_round_handed_nothing_to_read_works_nothing_out() -> None:
    """§2:1: nothing is worked out where the round is not handed what it reads."""
    hub = _Hub()
    with capture_logs() as logs:
        await hub.authorize(_calls("lookup", check_for=_NO_ONE, say_check=None))
    assert _counted(logs) == []


async def test_a_fault_in_working_it_out_is_logged_and_changes_no_verdict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise RuntimeError

    monkeypatch.setattr(authorizer, "worked_out", broken)
    given = _calls("lookup", check_for=_NO_ONE, say_check=_FORWARD)
    counting = _Hub()
    with capture_logs() as logs:
        decided = await counting.authorize(given)
    assert decided == await _Hub().authorize(replace(given, say_check=None))
    assert _counted(logs) == []
    assert any(one["event"] == "say_check_unrun" and one["reason"] == "defect" for one in logs)


class _Reads:
    """The canonical line store, counting its reads of the standing lines, which fail
    from the ``failing``-th on, or never return where ``stalls``."""

    def __init__(self, *, failing: int | None = None, stalls: bool = False) -> None:
        self._store = FakePermissionLineStore(now=_now)
        self.reads = 0
        self._failing = failing
        self._stalls = stalls

    def __getattr__(self, name: str) -> Any:
        return getattr(self._store, name)

    async def standing(self) -> tuple[PermissionLine, ...]:
        self.reads += 1
        if self._stalls:
            await anyio.sleep_forever()
        if self._failing is not None and self.reads >= self._failing:
            msg = "the store is gone"
            raise OSError(msg)
        return await self._store.standing()


async def test_the_count_reads_no_line_of_its_own() -> None:
    """§7:2: whatever the round, the store is read exactly as often with the count as
    without it, and a store that fails fails the built check alike."""
    given = _messages(place=_LINE, check_for=_OWNER_AT_NORMAL, say_check=_FORWARD)
    for failing in (None, 1):
        counting, plain = _Hub(_Reads(failing=failing)), _Hub(_Reads(failing=failing))
        decided = await counting.authorize(given)
        assert decided == await plain.authorize(replace(given, say_check=None))
        assert counting.lines.reads == plain.lines.reads == 1


async def test_a_message_only_round_is_decided_with_the_store_stalled() -> None:
    """§7:2: a reply into the input's chat, which the built check reads no line for, is
    worked out from the lines planning read, and no read of the count's stalls it."""
    hub = _Hub(_Reads(stalls=True))
    given = _messages(place=_CHAT, check_for=_NO_ONE, say_check=_FORWARD)
    with anyio.fail_after(5), capture_logs() as logs:
        decided = await hub.authorize(given)
    assert decided.message is not None
    assert decided.message.allowed
    assert [one.allowed for one in decided.call_messages] == [True]
    assert hub.lines.reads == 0
    assert _counted(logs) == []


async def test_a_round_handed_no_lines_works_out_no_message_its_check_did_not_read() -> None:
    """§7:2: with no lines read for the round, nothing is worked out of what the built
    check read none for: no event, where with the lines it is counted."""
    given = _messages(
        place=_CHAT,
        input_place=_SCHEDULE,
        text=False,
        check_for=_NO_ONE,
        say_check=replace(_NO_AUTHORITY, lines=None),
    )
    assert await _as_built(given) == []


class _Holders:
    """A record store counting its reads, holding the owner's account, a store with no
    record, or one that cannot be read."""

    def __init__(self, held: str) -> None:
        self.held = held
        self.reads = 0

    async def whose(self, key: ThingKey) -> ThingRecord | None:
        self.reads += 1
        if self.held == "unreadable":
            msg = "the store is gone"
            raise OSError(msg)
        if self.held == "none":
            return None
        return ThingRecord.model_construct(key=key, person=OWNER_PERSON_ID, recorded_at=_AT)


async def _asking_grant(hub: _Hub, bar: Sureness) -> None:
    await hub.lines.record_making(
        LineParts(
            kind=PermissionLineKind.GRANT,
            who=OWNER_PERSON_ID,
            action="send_email",
            how=GrantHow.WITH_APPROVAL,
            bar=bar,
            thing="account:conn-a",
        ),
        by=OWNER_PERSON_ID,
    )


@pytest.mark.parametrize("held", ["owner", "none", "unreadable"])
async def test_a_second_card_is_settled_by_the_holder_the_built_check_read(held: str) -> None:
    """§3:7, ADR-0381 §5:2: the count settles a second card by whose the call's thing is, as
    the built check read it in the round, so the two agree and write nothing."""
    hub = _Hub(things=_Holders(held))
    await _asking_grant(hub, Sureness.WEAK)
    given = _calls(
        "send_email",
        check_for=CheckSubject(runs=(CheckedFor.for_person(OWNER_PERSON_ID, Sureness.WEAK),)),
        say_check=_SEARCHED,
    )
    with capture_logs() as logs:
        await hub.authorize(given)
    assert _counted(logs) == []
    assert hub.stage._things is not None
    assert hub.stage._things.reads == 1  # type: ignore[attr-defined]  # the counting double


async def test_a_holder_the_built_check_did_not_read_leaves_the_call_unworked() -> None:
    """§7:2: the count reads no record of its own; where the built check read none, the
    second card cannot be settled, and nothing is counted."""
    things = _Holders("none")
    hub = _Hub(things=things)
    await _asking_grant(hub, Sureness.WEAK)
    await hub.lines.record_making(
        LineParts(
            kind=PermissionLineKind.GRANT,
            who=OWNER_PERSON_ID,
            action="send_email",
            how=GrantHow.ALLOWED,
            bar=Sureness.NORMAL,
        ),
        by=OWNER_PERSON_ID,
    )
    given = _calls("send_email", check_for=_OWNER_AT_NORMAL, say_check=_SEARCHED)
    with capture_logs() as logs:
        decided = await hub.authorize(given)
    assert [one.verdict for one in decided.verdicts] == [Verdict.NEEDS_YOU]
    assert things.reads == 0
    assert _counted(logs) == []
