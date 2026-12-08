"""Lane Q2c's outcome table: ADR-0441 §12, row by row and bullet by bullet.

From lane Q2c the authorizer decides every call by ADR-0418 §6's ``check_authority`` (and a
ticket's by ``check_confirmed``), handed the score ADR-0441 §4:1 gives it, the work's
requesters whole and each person requester's trusted entities. §12 lists every case where
that decides otherwise than ``main``: one test per row, named for it, ``main``'s value in
its docstring and the new one in its assertions. And for each bullet of §12's "Changes that
move no call's outcome", a test that the outcome is unmoved.

Each case runs over the stage and its canonical fakes as the composition root builds it
(``say_support._Hub``), a round handed the requesters and score the case names, the
tables a hub here starts with and the rows the case adds.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Final

import pytest
from say_support import _BOOK, _BOOK_KIND, _CHAT, _LINE, _STARTING, _calls, _Hub, _messages
from structlog.testing import capture_logs
from test_authorizer import _ACTIVATION, _AT, _now
from test_authorizer_check import _BOOK as _ONE_KIND_BOOK
from test_authorizer_check import _LOOKUP as _ONE_KIND_LOOKUP
from test_authorizer_check import _Hub as _CheckHub
from test_authorizer_check import _tables, _two_calls
from test_authorizer_send_check import _ASK_EMAIL, _asking
from voices_support import NO_VOICES, heard, owners, unknowns, voiced

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    ActionRequest,
    ActivationEffect,
    ApprovalGiver,
    CallKind,
    ChannelInput,
    CheckVerdict,
    FixedGround,
    NewConversation,
    RecordedMessageScore,
    RecordHome,
    Say,
    Sureness,
    TextChannelPayload,
    VoiceOutcome,
    WholeTextReply,
    said_score,
)
from ai_assistant.orchestration import authorizer
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.orchestration.authority_check import check_confirmed
from ai_assistant.orchestration.authorizer import Verdict, values_digest
from ai_assistant.orchestration.channel_kinds import SenderReads
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing import OWNERS_SCORE, FakeIdentityStore
from ai_assistant.testing.parties import tap_read_as
from ai_assistant.testing.scores import placed_home_stamps

pytestmark = pytest.mark.anyio

#: An entity linked to an account, as ADR-0418 §5:2 gives a requester.
_DOORBELL: Final = "entity:doorbell"
_LOOKUP_KIND: Final = CallKind(capability="lookup", name="any")
#: The owner as a work's one requester.
_OWNERS: Final = (OWNER_PERSON_ID,)


async def _hub(*rows: tuple[object, Sureness | None], **knobs: Any) -> _Hub:
    """A stage over fakes, the booking's kind given ``rows``: the owner's own at a
    threshold (``OWNER_PERSON_ID``), the default row (``"default"``), Unknown's (``UNKNOWN``)."""
    hub = _Hub(**knobs)
    await hub.tables.write_starting_tables(_STARTING)
    default = next((at for who, at in rows if who == "default"), None)
    unknown = any(who is UNKNOWN for who, _ in rows)
    await hub.tables.set_default_rows(_BOOK_KIND, default, unknown_may=unknown, by=OWNER_PERSON_ID)
    for who, at in rows:
        if who == OWNER_PERSON_ID:
            await hub.tables.add_row(_BOOK_KIND, OWNER_PERSON_ID, by=OWNER_PERSON_ID)
            if at is not None:
                await hub.tables.set_threshold(_BOOK_KIND, OWNER_PERSON_ID, at, by=OWNER_PERSON_ID)
    return hub


async def _booked(hub: _Hub, *, person: str | None, **voices: Any) -> authorizer.CallVerdict:
    """A booking's verdict in a work of ``voices``, the work ``person``'s or no person's."""
    decided = await hub.authorize(_calls("book", person=person, **voices))
    (verdict,) = decided.verdicts
    return verdict


# --- §12's rows: a check that decides otherwise than ``main`` -------------------------------


async def test_row_1_an_entity_requester_on_a_default_row_its_sureness_meets_runs() -> None:
    """§12 row 1, *a call can now run*, ADR-0418's own (§11's fifth example; ADR-0415 §8:4).
    ``main``: the entity read as unidentified, against Unknown's row, which does not stand:
    refused. Q2c: its voice against the default row at its sureness: passes."""
    hub = await _hub(("default", Sureness.WEAK))
    verdict = await _booked(hub, person=None, **voiced((_DOORBELL, Sureness.NORMAL)))
    assert verdict.verdict is Verdict.ALLOWED
    assert heard(verdict.authority) == [
        (_DOORBELL, Sureness.NORMAL, VoiceOutcome.ALLOWED_ON_NO_ROW, None)
    ]


async def test_row_2_a_trusted_entitys_voice_at_normal_not_a_requester_is_skipped() -> None:
    """§12 row 2, *a call can now run*, ADR-0418's own (§6:3, §6:4). ``main``: an entity's
    stamp in the say checked as a stranger, anyone, whom no row lets: a card. Q2c: skipped,
    the owner trusting it (and every requester the hub), so the owner's voice decides."""
    identities = FakeIdentityStore(now=_now)
    made = await identities.create_entity(by=OWNER_PERSON_ID)
    assert made.record_id is not None
    entity = str(made.record_id)
    await identities.mark_trusted(entity, by=OWNER_PERSON_ID)
    hub = await _hub(("default", Sureness.WEAK), identities=identities)
    for one in (entity, HUB_ENTITY_ID):
        voices = voiced(
            (OWNER_PERSON_ID, Sureness.NORMAL),
            (one, Sureness.NORMAL),
            requesters=_OWNERS,
        )
        verdict = await _booked(hub, person=OWNER_PERSON_ID, **voices)
        assert verdict.verdict is Verdict.ALLOWED, one
        assert (one, Sureness.NORMAL, VoiceOutcome.SKIPPED, None) in heard(verdict.authority)


async def test_row_3_a_task_whose_requesters_are_unknown_reads_unknowns_row() -> None:
    """§12 row 3, *a call can now run*, test-only, ADR-0418's own (§10's note). ``main``: the
    work checked for no one: refused. Q2c: Unknown's voice against Unknown's row: passes."""
    hub = await _hub(("default", Sureness.WEAK), (UNKNOWN, None))
    verdict = await _booked(hub, person=None, **voiced((UNKNOWN, None)))
    assert verdict.verdict is Verdict.ALLOWED


async def test_row_4_a_requester_of_whom_the_score_holds_no_stamp_is_refused() -> None:
    """§12 row 4, *only lowers*, test-only (ADR-0441 §5). ``main``: the person at none,
    against Unknown's row, which stands: allowed. Q2c: refused as an argument: not done."""
    hub = await _hub(("default", Sureness.WEAK), (UNKNOWN, None))
    verdict = await _booked(hub, person=None, **voiced((UNKNOWN, None), requesters=_OWNERS))
    assert (verdict.verdict, verdict.reason) == (Verdict.NOT_DONE, authorizer._CHECK_FAILED)
    assert verdict.authority is None


async def test_row_5_an_events_work_holding_a_persons_stamp_below_their_row_is_refused() -> None:
    """§12 row 5, *only lowers*. ``main``: run for anyone alone (ADR-0406 §4:1) against
    Unknown's row, which stands: allowed. Q2c: the owner's voice short of their own row,
    no person requester to ask: refused.

    The row is read as covering any work Unknown alone requests whose score holds a
    person's stamp below a row that person has, not an informational event's alone (the
    coordinator's ruling on the lane's reading): the same clause, ADR-0418 §6:2, decides
    it, it only lowers, and only a row made by command reaches it. A stranger's chat work
    keeping the owner's words is the other case
    (``test_authorizer_say_check_decides.test_a_strangers_work_is_checked_for_anyone_alone_the_owners_row_binding_not``)."""
    hub = await _hub((OWNER_PERSON_ID, Sureness.NORMAL), (UNKNOWN, None))
    voices = voiced((UNKNOWN, None), (OWNER_PERSON_ID, Sureness.WEAK), requesters=(UNKNOWN,))
    verdict = await _booked(hub, person=None, **voices)
    assert (verdict.verdict, verdict.reason) == (Verdict.NOT_DONE, authorizer._NO_ONE_ASKED)
    assert verdict.authority is not None
    assert verdict.authority.verdict is CheckVerdict.REFUSES


def _lowered_at_take_in(level: Sureness) -> Any:
    """The owner's hub chat message that arrived at normal, its link read at ``level`` when
    taken in (ADR-0439 §8:2): the work's state as the engine holds it."""
    read = ReadSender.of(OWNER_PERSON_ID, level)
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="book it")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: "9b1c3f6e-2f44-4f0f-9d6a-2d1b7c1f4a10",
        senders=(read,),
        message_scores=(
            RecordedMessageScore(position=0, score=said_score(Say.owner(), Sureness.NORMAL)),
        ),
        check_decides=True,
    )
    state.sender_reads = SenderReads(trigger={0: read.link})
    return state


async def test_row_6_a_link_lowered_to_unknown_before_take_in_checks_the_arrival_stamp() -> None:
    """§12 row 6, *only lowers* (§4:1, §4:2). ``main``: its requester Unknown, checked as
    anyone alone, against Unknown's row, which stands: allowed. Q2c: the arrival's stamp
    of the owner in the activation's score, beside Unknown's live stamp, each against its
    row; the owner short of their own row, no person requester to ask: refused."""
    state = _lowered_at_take_in(Sureness.NONE)
    assert state.requesters == (UNKNOWN,)
    hub = await _hub((OWNER_PERSON_ID, Sureness.CONFIRMED), (UNKNOWN, None))
    verdict = await _booked(
        hub, person=None, requesters=state.requesters, score=state.checked_score()
    )
    assert verdict.verdict is Verdict.NOT_DONE
    assert (
        OWNER_PERSON_ID,
        Sureness.NORMAL,
        VoiceOutcome.SHORT_BY_SURENESS,
        Sureness.CONFIRMED,
    ) in (heard(verdict.authority))


async def test_row_7_a_mixed_works_person_short_of_their_own_row_is_not_done() -> None:
    """§12 row 7, *only lowers* (§6:2). ``main``: at none, the person and the unidentified
    sender each read against Unknown's row, which stands: allowed. Q2c: the person's voice at
    its own sureness short of their row: the check asks them, and in a work that is no
    person's no request is raised: not done, its record saying it asked."""
    hub = await _hub((OWNER_PERSON_ID, Sureness.NORMAL), (UNKNOWN, None))
    voices = voiced((OWNER_PERSON_ID, Sureness.WEAK), (UNKNOWN, None))
    verdict = await _booked(hub, person=None, **voices)
    assert (verdict.verdict, verdict.reason) == (Verdict.NOT_DONE, authorizer._NO_ONE_ASKED)
    assert verdict.authority is not None
    assert verdict.authority.verdict is CheckVerdict.ASKS
    assert verdict.authority.addressees == (OWNER_PERSON_ID,)


async def test_row_8_a_work_a_raised_link_leaves_at_none_checks_the_take_in_sureness() -> None:
    """§12 row 8, *only lowers* (§4:2, §6:2). ``main``: the person at none and an
    unidentified sender, against Unknown's row, which stands: allowed. Q2c: the person at
    its take-in sureness and Unknown, each against its row; the person short of their own,
    and the work no person's: not done."""
    hub = await _hub((OWNER_PERSON_ID, Sureness.CONFIRMED), (UNKNOWN, None))
    voices = voiced((UNKNOWN, None), (OWNER_PERSON_ID, Sureness.NORMAL), requesters=_OWNERS)
    verdict = await _booked(hub, person=None, **voices)
    assert verdict.verdict is Verdict.NOT_DONE


# --- §12's changes that move no call's outcome ------------------------------------------------


async def test_unmoved_a_mixed_work_main_leaves_not_done_asks_no_one() -> None:
    """§12's first bullet: a work whose requesters hold a person beside Unknown, a call
    ``main`` leaves not done (Unknown reads no row): not done with no one asked, as on
    ``main``; its record says the check asked."""
    hub = await _hub((OWNER_PERSON_ID, Sureness.WEAK))
    verdict = await _booked(
        hub, person=None, **voiced((OWNER_PERSON_ID, Sureness.NORMAL), (UNKNOWN, None))
    )
    assert verdict.verdict is Verdict.NOT_DONE
    assert verdict.authority is not None
    assert verdict.authority.verdict is CheckVerdict.ASKS


async def test_unmoved_a_relayed_input_and_a_link_lowered_above_unknown() -> None:
    """§12's second bullet: checked with Unknown's voice (the relay mark) and at the
    take-in sureness, as on ``main``: the owner's work read at weak, its booking's default
    row normal, takes the first card; a relay mark's Unknown, whom no row lets, the same."""
    state = _lowered_at_take_in(Sureness.WEAK)
    hub = await _hub(("default", Sureness.NORMAL))
    lowered = await _booked(
        hub, person=OWNER_PERSON_ID, requesters=state.requesters, score=state.checked_score()
    )
    assert (lowered.verdict, lowered.reason) == (Verdict.NEEDS_YOU, authorizer._NOT_SURE_ENOUGH)
    relayed = await _booked(
        hub,
        person=OWNER_PERSON_ID,
        **voiced((OWNER_PERSON_ID, Sureness.NORMAL), (UNKNOWN, None), requesters=_OWNERS),
    )
    assert (relayed.verdict, relayed.reason) == (Verdict.NEEDS_YOU, authorizer._NOT_SURE_ENOUGH)


async def test_unmoved_whom_a_persons_work_asks_is_the_one_person() -> None:
    """§12's third bullet: a forward, a tap's outcome and whom a person's work asks, the
    person requesters with a row being the one person: the check asks the owner alone."""
    hub = await _hub(("default", Sureness.NORMAL))
    verdict = await _booked(hub, person=OWNER_PERSON_ID, **owners(Sureness.WEAK))
    assert verdict.verdict is Verdict.NEEDS_YOU
    assert verdict.authority is not None
    assert verdict.authority.addressees == (OWNER_PERSON_ID,)


async def test_unmoved_a_request_for_a_passing_call_is_raised_to_the_one_person() -> None:
    """§12's fourth bullet, ADR-0441 §7: a ``request_approval`` on a call that passes is
    raised to the person requesters for whom the kind gives a row: the same one person."""
    hub = _Hub()
    decided = await hub.authorize(_asking(_ASK_EMAIL, **owners(Sureness.NORMAL)))
    (allowed,) = decided.allowed
    assert allowed.requested is not None
    assert allowed.addressees == (OWNER_PERSON_ID,)


async def test_unmoved_a_deliberate_repeat_in_a_work_that_is_no_persons() -> None:
    """§12's fifth bullet: not done on both: ``main`` read it as needing a yes no one can
    give (needs you, with no one to ask); Q2c records the ground and asks no one."""
    hub = await _hub((UNKNOWN, None), ("default", Sureness.WEAK))
    request = ActionRequest(tool=_BOOK, parameters={"q": "a table"})
    effect = ActivationEffect(
        id="effect:earlier",
        activation_id=_ACTIVATION,
        round="round:earlier",
        capability="book",
        values_digest=values_digest(request),
        decision_id="decision:earlier",
        claimed_at=_AT,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    await hub.plans.claim_activation_effect(effect, match=None)
    given = _calls("book", person=None, **voiced((UNKNOWN, None)))
    marked = replace(given.calls[0], deliberate_repeat=True)
    decided = await hub.authorize(replace(given, calls=(marked,)))
    (verdict,) = decided.verdicts
    assert (verdict.verdict, verdict.reason) == (Verdict.NOT_DONE, authorizer._NO_ONE_ASKED)
    assert verdict.authority is not None
    assert verdict.authority.fixed_grounds == (FixedGround.DELIBERATE_REPEAT,)
    assert decided.allowed == ()


def test_unmoved_a_tickets_call_is_checked_for_its_confirmer_at_confirmed() -> None:
    """§12's sixth bullet: a ticket's call checked for its confirmer at ``confirmed``; on
    ``main`` every surface refuses a tap by anyone but the request's person and below normal
    (ADR-0439 §9), so the confirmer is the request's person at normal."""
    tap = tap_read_as(
        ApprovalGiver.USER_TAP_ON_HUB_PANEL, _AT, person=OWNER_PERSON_ID, level=Sureness.NORMAL
    )
    made = check_confirmed(_LOOKUP_KIND, None, confirmer=tap.speaker)
    assert (made.verdict, made.confirmer) == (CheckVerdict.REFUSES, OWNER_PERSON_ID)


async def test_unmoved_rests_on_in_a_several_voice_work_moves_no_verdict() -> None:
    """§12's seventh bullet: the earliest made speaker's row (ADR-0418 §6:14), where
    ``main`` named the run for anyone's (none); the verdict is allowed on both."""
    hub = await _hub((OWNER_PERSON_ID, Sureness.WEAK), (UNKNOWN, None))
    (table,) = [one for one in await hub.tables.tables() if one.kind == _BOOK_KIND]
    (own,) = [one for one in table.rows if one.subject == OWNER_PERSON_ID]
    verdict = await _booked(
        hub,
        person=OWNER_PERSON_ID,
        **voiced((OWNER_PERSON_ID, Sureness.NORMAL), (UNKNOWN, None), requesters=_OWNERS),
    )
    assert verdict.verdict is Verdict.ALLOWED
    assert verdict.authority is not None
    assert verdict.authority.rests_on == own.id
    (allowed,) = (await hub.authorize(_calls("book", **owners(Sureness.NORMAL)))).allowed
    assert allowed.call.request.rests_on == own.id


async def test_unmoved_each_calls_record_carries_its_authority_check() -> None:
    """§12's last bullet: each call's verdict, which its record is written from, carries an
    ``AuthorityCheck`` (ADR-0418 §6:16), and a request its addressees."""
    hub = await _hub(("default", Sureness.WEAK))
    verdict = await _booked(hub, person=OWNER_PERSON_ID, **owners(Sureness.NORMAL))
    assert verdict.authority is not None
    assert verdict.authority.kind == _BOOK_KIND
    assert verdict.authority.verdict is CheckVerdict.PASSES


# --- the identity store, read for each call's check (ADR-0418 §6:1, ADR-0441 §10:1) ----------


class _Withdrawing:
    """An identity store's trust read, the owner withdrawing their mark once it was read."""

    def __init__(self, entity: str) -> None:
        self.entity = entity
        self.reads = 0

    async def trusted_by(self, person_id: str) -> tuple[str, ...]:
        self.reads += 1
        return (self.entity,) if self.reads == 1 else ()


def _two_bookings(**voices: Any) -> Any:
    given = _calls("book", "book", person=OWNER_PERSON_ID, **voices)
    second = given.calls[1].call.model_copy(update={"arguments": {"q": "another table"}})
    return replace(given, calls=(given.calls[0], replace(given.calls[1], call=second)))


async def test_trust_that_cannot_be_read_leaves_the_call_and_the_rest_not_done() -> None:
    """ADR-0441 §10:1: where a person requester's trusted entities cannot be read, the check
    is not run and the call is not done, logged once, and no later call of the round reads
    them again: each is not done."""
    identities = FakeIdentityStore(now=_now)
    hub = await _hub(("default", Sureness.WEAK), identities=identities)
    identities.fail_next()
    with capture_logs() as logs:
        decided = await hub.authorize(_two_bookings(**owners(Sureness.NORMAL)))
    assert [(one.verdict, one.reason) for one in decided.verdicts] == [
        (Verdict.NOT_DONE, authorizer._CHECK_UNREAD),
        (Verdict.NOT_DONE, authorizer._CHECK_UNREAD),
    ]
    assert decided.allowed == ()
    assert [one["reason"] for one in logs if one["event"] == "permission_check_unrun"] == [
        "trust_unread"
    ]


async def test_trust_withdrawn_between_two_calls_bears_on_the_later_one() -> None:
    """ADR-0418 §6:1, §6:4: the trusted entities are read for each call's check, so a mark
    withdrawn while a round is authorized stops the entity's voice being skipped on its
    later calls."""
    entity = "entity:doorbell"
    identities = _Withdrawing(entity)
    hub = await _hub((OWNER_PERSON_ID, Sureness.WEAK), identities=identities)
    voices = voiced(
        (OWNER_PERSON_ID, Sureness.NORMAL), (entity, Sureness.NORMAL), requesters=_OWNERS
    )
    first, second = (await hub.authorize(_two_bookings(**voices))).verdicts
    assert first.verdict is Verdict.ALLOWED
    assert (entity, Sureness.NORMAL, VoiceOutcome.SKIPPED, None) in heard(first.authority)
    assert second.verdict is not Verdict.ALLOWED
    assert (entity, Sureness.NORMAL, VoiceOutcome.SHORT_BY_SPEAKER, None) in heard(second.authority)
    assert identities.reads == 2


async def test_a_deliberate_repeat_rests_on_no_row() -> None:
    """ADR-0418 §6:14, §6:15: a call under a fixed ground never passes, so its request and
    its ruling name no row, whatever the voices alone would rest on."""
    hub = await _hub((OWNER_PERSON_ID, Sureness.WEAK))
    request = ActionRequest(tool=_BOOK, parameters={"q": "a table"})
    effect = ActivationEffect(
        id="effect:earlier",
        activation_id=_ACTIVATION,
        round="round:earlier",
        capability="book",
        values_digest=values_digest(request),
        decision_id="decision:earlier",
        claimed_at=_AT,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    await hub.plans.claim_activation_effect(effect, match=None)
    given = _calls("book", person=OWNER_PERSON_ID, **owners(Sureness.NORMAL))
    decided = await hub.authorize(
        replace(given, calls=(replace(given.calls[0], deliberate_repeat=True),))
    )
    (verdict,) = decided.verdicts
    assert (verdict.verdict, verdict.reason) == (Verdict.NEEDS_YOU, authorizer._UNKNOWN_REPEAT)
    assert verdict.authority is not None
    assert verdict.authority.rests_on is None
    (decision,) = await hub.trail.export()
    assert decision.ruling.authorised_by is None


# --- outcomes the coordinator ruled kept as on ``main`` (no §12 row) ------------------------


#: ``send_text``'s ``reply`` kind (ADR-0418 §4:8).
_REPLY_KIND: Final = CallKind(capability="send_text", name="reply")


async def test_a_work_whose_facts_were_not_decided_checks_its_reply_on_its_own_voices() -> None:
    """A work whose facts could not be decided (``record_started``), the coordinator's ruling
    on round 2's architecture finding. ``main``: its deciding check read the work as
    carrying no one's authority, a reply run for a member of anyone at none and every other
    call for no one: the reply sent where Unknown's row on ``reply`` stands, every other
    call and message not done, whatever their tables let anyone do. Q2c: the round is
    handed the work's own requesters and score (ADR-0441 §4:1, which has no exception); its
    reply is checked on them as any call is (ADR-0418 §6:2), and every other call and
    message is not done before the check, its facts unread, as on ``main``. A round handed
    no voices refuses everything, its reply included."""
    hub = await _hub(("default", Sureness.WEAK), (UNKNOWN, None))
    undecided: dict[str, Any] = {**owners(Sureness.NORMAL), "undecided": True, "person": None}
    decided = await hub.authorize(_calls("book", "lookup", **undecided))
    assert [(one.verdict, one.reason) for one in decided.verdicts] == [
        (Verdict.NOT_DONE, authorizer._CHECK_FAILED),
        (Verdict.NOT_DONE, authorizer._CHECK_FAILED),
    ]
    assert [one.authority for one in decided.verdicts] == [None, None]
    assert decided.allowed == ()
    replied = await hub.authorize(_messages(place=_CHAT, **undecided))
    assert replied.message is not None
    assert replied.message.allowed
    (text,) = replied.call_messages
    assert text.allowed
    assert heard(text.authority) == [
        (OWNER_PERSON_ID, Sureness.NORMAL, VoiceOutcome.ALLOWED_ON_NO_ROW, None)
    ]
    elsewhere = await hub.authorize(_messages(place=_LINE, input_place=_CHAT, **undecided))
    assert elsewhere.message is not None
    assert not elsewhere.message.allowed
    assert [one.allowed for one in elsewhere.call_messages] == [False]
    for voices in ({**NO_VOICES, "undecided": True}, NO_VOICES):
        defect = await hub.authorize(_messages(place=_CHAT, **voices, person=None))
        assert defect.message is not None
        assert (defect.message.allowed, defect.message.reason) == (
            False,
            authorizer._CHECK_FAILED,
        )


async def test_a_work_whose_facts_were_not_decided_sends_no_reply_its_own_row_bars() -> None:
    """The one outcome the ruling moves against ``main``, *only lowers*, reached only by a
    row made by command (ADR-0441 §4:1, ADR-0418 §6:2). ``main``: the reply run for anyone
    at none against Unknown's row, which stands: sent. Q2c: the owner's voice at normal
    short of their own row on ``reply`` at ``confirmed``; the check asks the owner, but the
    work is no person's, so no request is raised and the reply is not done, no one asked
    (ADR-0441 §6:2); the round's own message, never asked about, is not sent."""
    hub = await _hub(("default", Sureness.WEAK), (UNKNOWN, None))
    await hub.tables.add_row(_REPLY_KIND, OWNER_PERSON_ID, by=OWNER_PERSON_ID)
    await hub.tables.set_threshold(
        _REPLY_KIND, OWNER_PERSON_ID, Sureness.CONFIRMED, by=OWNER_PERSON_ID
    )
    undecided: dict[str, Any] = {**owners(Sureness.NORMAL), "undecided": True, "person": None}
    replied = await hub.authorize(_messages(place=_CHAT, **undecided))
    (text,) = replied.call_messages
    assert (text.allowed, text.needs_you) == (False, False)
    assert text.reason == authorizer._NO_ONE_ASKED
    assert text.authority is not None
    assert text.authority.verdict is CheckVerdict.ASKS
    assert text.authority.addressees == (OWNER_PERSON_ID,)
    assert replied.message is not None
    assert not replied.message.allowed
    assert replied.allowed == ()


async def test_unmoved_a_call_whose_declaration_names_no_kind_is_not_done() -> None:
    """A call of a declaration that names no kind, the coordinator's ruling R3: no §12
    row, so ``main``'s verdict. ``main``: no table (``table_of`` of no kind), so each run
    its deciding check made read no row: not done, nothing granting it, the runs recorded.
    Q2c: there is no ``CallKind`` to check it as (ADR-0418 §6:11's ``kind``), so no
    ``AuthorityCheck`` is recorded; not done, nothing granting it, whoever requests the
    work, Unknown's row on every held kind standing; nothing it could run that ``main``
    did not."""
    bare = _ONE_KIND_BOOK.model_copy(update={"kinds": None})
    for voices, person in (
        (owners(Sureness.NORMAL), OWNER_PERSON_ID),
        (owners(Sureness.WEAK), OWNER_PERSON_ID),
        (unknowns(), None),
    ):
        hub = _CheckHub(_ONE_KIND_LOOKUP, bare, tables=await _tables())
        decided = await hub.authorize(_two_calls(voices, person))
        _, book = decided.verdicts
        assert (book.verdict, book.reason) == (Verdict.NOT_DONE, authorizer._NOT_GRANTED)
        assert book.authority is None
        assert [one.call.request.tool.capability for one in decided.allowed] == ["lookup"]
