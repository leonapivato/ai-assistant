"""A card-approved ``remember``: its confirmation names the request (ADR-0361 §5:10).

A ``remember`` run under a ticket records its candidate in the work that ran it, the
approval's own activation or the work its input joined by a take. The observer's
confirmation support points at the approval's own episode, where the yes was given, so
its place among the person's statements is when they approved; it names the request,
whose recorded call holds the statement, and the work that ran the ticket beside.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Final

import pytest
from observer_support import AT, Harness, address, episode, found, framed, framing, scouted

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActionRequest,
    ActivationEffect,
    ApprovalGiver,
    ApprovalRequest,
    ApprovalRequestState,
    ApprovalTap,
    ConfirmationPart,
    EpisodicMemory,
    Memory,
    MemoryOperationKind,
    ObservationState,
    PlanningRound,
    ProposedCall,
    RecordHome,
    RequestedCall,
    Say,
    Sight,
    SightMode,
    Sureness,
    TicketClaim,
    ToolOutcome,
)
from ai_assistant.orchestration.authorizer import values_digest
from ai_assistant.orchestration.observer.reading import EpisodeReader, Hint
from ai_assistant.orchestration.remembering import REMEMBER_CANDIDATE
from ai_assistant.orchestration.support_parts import part_content, requests_to_read
from ai_assistant.testing import OWNERS_MARK, OWNERS_SCORE, FakeModelProvider
from ai_assistant.testing.memories import confirmed_support, memory
from ai_assistant.testing.scores import OWNERS_SAY

_WRITTEN: Final = AT - timedelta(hours=3)
_CONTRARY: Final = AT - timedelta(hours=2)
_TAPPED: Final = AT - timedelta(hours=1)
_FACT: Final = "Prefers aisle seats."


def _values() -> dict[str, Any]:
    return {
        "fact": _FACT,
        "why": "you asked me to keep it",
        "episode": address("ask"),
        "rests_on_outside_content": False,
    }


async def _approved(harness: Harness, tap: ApprovalTap | None = None) -> ApprovalRequest:
    """A remember asked about in ``ask``, approved by a tap, pushed to ``appr`` (§3:4)."""
    request = ApprovalRequest(
        placement=OWNERS_SCORE,
        mark=OWNERS_MARK,
        say=OWNERS_SAY,
        level=LOWERS_NOTHING,
        id="approval:1",
        person=OWNER_PERSON_ID,
        activation_id="ask",
        round="r-ask",
        call=RequestedCall(tool=REMEMBER_CANDIDATE, values=_values()),
        why="You asked me to keep it.",
        written_at=_WRITTEN,
        expires_at=_WRITTEN + timedelta(hours=24),
    )
    asking = ActivationEffect(
        placement=OWNERS_SCORE,
        home=RecordHome.owners(),
        id="effect-ask",
        activation_id="ask",
        round="r-ask",
        capability="request_approval",
        values_digest="0" * 64,
        decision_id="decision-ask",
        claimed_at=_WRITTEN,
        request=request.id,
    )
    await harness.plans.write_approval_request(request, asking, match=None)
    await harness.plans.answer_approval_request(
        request.id,
        ApprovalRequestState.APPROVED,
        tap or ApprovalTap(who=ApprovalGiver.USER_TAP_ON_TELEGRAM_CARD, at=_TAPPED),
    )
    await harness.plans.mark_approval_outcome_pushed(request.id, "appr")
    (held,) = await harness.plans.approval_requests([request.id])
    return held


async def _ran(harness: Harness, request: ApprovalRequest, ran_in: str) -> None:
    """The ticket's remember, claimed under it in ``ran_in`` and done (§5:4-§5:5)."""
    effect = ActivationEffect(
        placement=OWNERS_SCORE,
        home=RecordHome.owners(),
        id="effect-run",
        activation_id=ran_in,
        round="r-run",
        capability="remember_fact",
        values_digest=values_digest(ActionRequest(tool=REMEMBER_CANDIDATE, parameters=_values())),
        decision_id="decision-run",
        claimed_at=_TAPPED,
        ticket=request.id,
    )
    assert await harness.plans.claim_ticket_call(effect, match=None) is TicketClaim.CLAIMED
    await harness.plans.finish_activation_effect(effect.id, ToolOutcome.SUCCEEDED)


@pytest.mark.parametrize(
    ("ran_in", "open_"),
    [("appr", False), ("taker", False), ("taker", True)],
    ids=["its-own-activation", "after-a-take", "after-a-take-its-approval-still-open"],
)
async def test_a_card_approved_remember_is_confirmed_at_the_approvals_episode(
    ran_in: str, open_: bool
) -> None:
    """§5:10, §9:4: the approval's own episode, the request named, the work beside it; a
    contrary statement made between the request and the tap ranks below it."""
    harness = Harness()
    request = await _approved(harness)
    run = PlanningRound(
        id="r-run",
        recorded_at=_TAPPED,
        calls=(ProposedCall(call_id="c1", name="run_approved", arguments={"ticket": "A1"}),),
    )
    held = [
        episode("ask", at=_WRITTEN),
        episode("contrary", at=_CONTRARY, text="Actually I like window seats."),
        episode("appr", at=_TAPPED, rounds=(run,) if ran_in == "appr" else (), open_=open_),
    ]
    if ran_in == "taker":
        held.append(episode("taker", at=_WRITTEN, rounds=(run,)))
    await harness.hold(*held)
    await _ran(harness, request, ran_in)

    leaving = await harness.memory.get(address(ran_in))
    assert isinstance(leaving, EpisodicMemory)
    reading = await EpisodeReader(
        memory=harness.memory, plans=harness.plans, stories=harness.stories
    ).read(leaving)

    (hint,) = [one for one in reading.hints if one.confirmation is not None]
    confirmation = hint.confirmation
    assert confirmation is not None
    assert hint.fact == _FACT
    assert confirmation.part == ConfirmationPart(
        episode=address("appr"), asking_activation="ask", request=request.id, ran_in=ran_in
    )
    assert confirmation.text == _FACT, "the statement the request's recorded call holds"
    assert confirmation.when == _TAPPED
    assert confirmation.episode == address("appr")
    assert confirmation.occurred_at > _CONTRARY, "it ranks as the newer"


async def test_a_card_approved_remember_carries_its_tapper_alone_at_the_taps_strength() -> None:
    """ADR-0407 §10:2, §4:6: the person saw the exact words, so the yes carries the owner's
    voice alone at the strength the tap came by, whatever else the approval's episode held."""
    harness = Harness()
    tap = ApprovalTap(
        who=ApprovalGiver.USER_TAP_ON_TELEGRAM_CARD,
        at=_TAPPED,
        person=OWNER_PERSON_ID,
        level=Sureness.NORMAL,
    )
    request = await _approved(harness, tap)
    run = PlanningRound(
        id="r-run",
        recorded_at=_TAPPED,
        calls=(ProposedCall(call_id="c1", name="run_approved", arguments={"ticket": "A1"}),),
    )
    approval = episode("appr", at=_TAPPED, rounds=(run,)).model_copy(
        update={"say": Say.owner_with_a_stranger(), "level": Sureness.WEAK}
    )
    await harness.hold(episode("ask", at=_WRITTEN), approval)
    await _ran(harness, request, "appr")

    reading = await EpisodeReader(
        memory=harness.memory, plans=harness.plans, stories=harness.stories
    ).read(approval)

    (hint,) = [one for one in reading.hints if one.confirmation is not None]
    assert hint.confirmation is not None
    assert hint.confirmation.said == (Say.owner(), Sureness.NORMAL)


async def test_the_request_form_resolves_to_the_requests_statement_or_gone() -> None:
    """§5:10: the part points at the approval's episode and its statement is the call's."""
    harness = Harness()
    request = await _approved(harness)
    part = ConfirmationPart(
        episode=address("appr"), asking_activation="ask", request=request.id, ran_in="appr"
    )
    held = episode("appr", at=_TAPPED)
    confirmed = confirmed_support(address("appr")).model_copy(update={"points_at": part})
    assert requests_to_read([memory("m-1", _FACT, confirmed)]) == (request.id,)
    resolved = part_content(
        part,
        episodes={held.id: held},
        effects={},
        carried=None,
        requests={str(request.id): request},
    )
    assert resolved == _FACT
    assert (
        part_content(part, episodes={held.id: held}, effects={}, carried=None, requests={}) is None
    ), "a request the store no longer holds is gone"
    assert part_content(part, episodes={}, effects={}, carried=None, requests={}) is None


@pytest.mark.parametrize(
    "shared",
    ["taker", "appr"],
    ids=["the-leaving-episode-of-another-home", "the-approvals-episode-of-another-home"],
)
async def test_a_request_or_approval_of_another_home_confirms_nothing(shared: str) -> None:
    """ADR-0383 §4:7: a memory from the leaving episode takes its home (§4:2), and its
    confirmation would point at the request, the owner's (§5:2), and the approval's
    episode; where either is of another home, the candidate is given no confirmation."""
    harness = Harness()
    request = await _approved(harness)
    run = PlanningRound(
        id="r-run",
        recorded_at=_TAPPED,
        calls=(ProposedCall(call_id="c1", name="run_approved", arguments={"ticket": "A1"}),),
    )
    held = [
        episode("ask", at=_WRITTEN),
        episode("appr", at=_TAPPED),
        episode("taker", at=_WRITTEN, rounds=(run,)),
    ]
    await harness.hold(
        *(
            one.model_copy(update={"home": RecordHome.shared()})
            if one.id == address(shared)
            else one
            for one in held
        )
    )
    await _ran(harness, request, "taker")

    leaving = await harness.memory.get(address("taker"))
    assert isinstance(leaving, EpisodicMemory)
    reading = await EpisodeReader(
        memory=harness.memory, plans=harness.plans, stories=harness.stories
    ).read(leaving)

    assert [one for one in reading.hints if one.confirmation is not None] == []


# --- the asking activation's episode (ADR-0388 §2:4) ----------------------------------


async def _read_by_its_sight(harness: Harness, leaving_id: str) -> tuple[Hint, ...]:
    """The leaving episode's hints, read as the observer's run reads them: through the
    stores the holder binds to the sight its facts and senders make (ADR-0383 §6:7)."""
    leaving = await harness.memory.get(address(leaving_id))
    assert isinstance(leaving, EpisodicMemory)
    processing = leaving.processing_record
    assert processing is not None
    sight = Sight.of_producer(processing.facts_now, processing.trigger.senders)
    stores = harness.stores()
    memory = stores.memory(sight)
    seen = await memory.get(address(leaving_id))
    assert isinstance(seen, EpisodicMemory)
    reading = await EpisodeReader(
        memory=memory, plans=stores.plans(sight), stories=stores.stories(sight)
    ).read(seen)
    return reading.hints


@pytest.mark.parametrize("mode", [SightMode.COUNT, SightMode.WITHHOLD], ids=["count", "withhold"])
@pytest.mark.parametrize(
    "asking", ["deleted", "of-another-home"], ids=["asking-deleted", "asking-of-another-home"]
)
async def test_an_asking_episode_not_held_leaves_the_candidate_unconfirmed(
    mode: SightMode, asking: str
) -> None:
    """§2:4: the confirmation names the asking activation; where its episode is not held,
    deleted since by a capture failure, retention, a sweep or a forget, the candidate is
    given no confirmation, so §2:1 refuses no memory for it; and where it is of another
    home, none either (§2:3). The candidate itself is still shown, its fact and its
    effect, so the scout accounts for it (ADR-0346 §4:6). In either build alike."""
    harness = Harness(sight_mode=mode)
    request = await _approved(harness)
    run = PlanningRound(
        id="r-run",
        recorded_at=_TAPPED,
        calls=(ProposedCall(call_id="c1", name="run_approved", arguments={"ticket": "A1"}),),
    )
    held = [episode("appr", at=_TAPPED, rounds=(run,))]
    if asking == "of-another-home":
        held.append(episode("ask", at=_WRITTEN).model_copy(update={"home": RecordHome.shared()}))
    await harness.hold(*held)
    await _ran(harness, request, "appr")

    hints = await _read_by_its_sight(harness, "appr")

    (hint,) = hints
    assert (hint.fact, hint.effect) == (_FACT, "effect-run")
    assert hint.confirmation is None
    assert hint.rests_on == ()


@pytest.mark.parametrize("mode", [SightMode.COUNT, SightMode.WITHHOLD], ids=["count", "withhold"])
async def test_an_asking_episode_held_still_confirms_through_the_bound_store(
    mode: SightMode,
) -> None:
    """§2:4 narrows nothing else: where the asking episode is held, the candidate is
    confirmed at the approval's episode as before, read through the episode's sight."""
    harness = Harness(sight_mode=mode)
    request = await _approved(harness)
    run = PlanningRound(
        id="r-run",
        recorded_at=_TAPPED,
        calls=(ProposedCall(call_id="c1", name="run_approved", arguments={"ticket": "A1"}),),
    )
    await harness.hold(episode("ask", at=_WRITTEN), episode("appr", at=_TAPPED, rounds=(run,)))
    await _ran(harness, request, "appr")

    hints = await _read_by_its_sight(harness, "appr")

    (hint,) = [one for one in hints if one.confirmation is not None]
    assert hint.confirmation is not None
    assert hint.confirmation.part == ConfirmationPart(
        episode=address("appr"), asking_activation="ask", request=request.id, ran_in="appr"
    )


async def test_a_run_whose_asking_episode_is_gone_is_refused_nothing() -> None:
    """§2:4, the Consequences: a ticketed memory whose asking work's episode is gone lands
    without its confirmation. The run over a withholding build reads the approval's
    episode, its input the yes alone; the scout is shown the candidate unconfirmed and
    accounts for it (ADR-0346 §4:6); what is committed names no asking activation, and
    the attempt ends processed, refused nothing."""
    harness = Harness(sight_mode=SightMode.WITHHOLD)
    request = await _approved(harness)
    run = PlanningRound(
        id="r-run",
        recorded_at=_TAPPED,
        calls=(ProposedCall(call_id="c1", name="run_approved", arguments={"ticket": "A1"}),),
    )
    await harness.hold(
        episode("appr", at=_TAPPED, rounds=(run,), text="Yes."),
        episode("one", at=AT - timedelta(minutes=2), text="What time is it?"),
        episode("two", at=AT - timedelta(minutes=1), text="Thanks."),
    )
    await _ran(harness, request, "appr")
    scout = FakeModelProvider.scripted(scouted(found(_FACT, "P1", candidates=["C1"])))
    commit = FakeModelProvider.scripted(framing(framed(_FACT, "P1")))
    observer = harness.observer(scout=scout, commit=commit)

    outcome = await observer.run()

    assert outcome.processed == 1
    (shown,) = scout.calls
    assert _FACT in shown.messages[-1].content, "the candidate is shown to the scout"
    (record,) = await harness.plans.observations([address("appr")])
    assert record.state is ObservationState.PROCESSED
    (finding,) = record.findings
    assert finding.candidate == "effect-run", "the candidate is accounted for"
    assert finding.outcome is not None
    assert finding.outcome.unwritten is None, "nothing refused"
    assert [one.operations for one in finding.outcome.writes] == [(MemoryOperationKind.CREATE,)]
    written = [one for one in await harness.memory.export() if isinstance(one, Memory)]
    assert written, "the finding lands"
    assert all(
        not isinstance(support.points_at, ConfirmationPart)
        for one in written
        for support in one.supports
    ), "no support names the asking activation"
