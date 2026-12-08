"""A work's say and level, kept from what each of its models is shown (ADR-0395 §5, §6:2).

Each kind of block's say and level by §3's row for it (§5:3); the fold on the activation's
state, taken at the moment each run hands its model its rendering, a digest's run apart
(§5:1, §5:2); the relay mark (§5:4); the re-run (§5:5); a join; the episode's writes, which
never rise (§5:6); and the event the episode's freeze writes, in codes and numbers alone
(§6:2, §6:4).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from structlog.testing import capture_logs

from ai_assistant.core.logging import redact_sensitive
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    UNKNOWN,
    ActivationRecall,
    ActivationUnderstanding,
    ChannelContext,
    ChannelIdentity,
    ChannelInput,
    ClaimedAuthor,
    DeletedMessage,
    JoinedInput,
    MessageAuthor,
    NewConversation,
    PeopleSet,
    RecallCue,
    RecallOutcome,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedTextInput,
    RecordHome,
    Say,
    StoryNote,
    StoryNoteAuthor,
    StorySummaryLine,
    Sureness,
    TextChannelPayload,
    TranscriptMessage,
    UnderstandingProducer,
    WholeTextReply,
    converted_score,
    reach_score,
    said_score,
)
from ai_assistant.orchestration.activation_state import ActivationState, admit_channel
from ai_assistant.orchestration.cut import (
    SAID_KINDS,
    Block,
    BlockKind,
    BlockList,
    BuiltFrom,
    Findings,
    RawResult,
    TakenCut,
    entry_built_from,
    handed_digest,
    handed_round,
    handed_understanding,
    said_frozen,
    said_of,
)
from ai_assistant.orchestration.matters import InProgressEntry
from ai_assistant.orchestration.said import (
    NOTHING,
    SAID_COUNTED,
    UNREAD,
    UNRULED,
    Recorded,
    Said,
    folded,
    said_together,
)
from ai_assistant.orchestration.story_links import ShortView
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE
from ai_assistant.testing.parties import OWNER_READ
from ai_assistant.testing.scores import OWNERS_STAMPS, message_score

if TYPE_CHECKING:
    from collections.abc import Mapping

pytestmark = pytest.mark.anyio

AT: Final = datetime(2026, 11, 1, 9, tzinfo=UTC)
OWNER: Final = PeopleSet.owner()
ANYONE: Final = PeopleSet.anyone()
NO_ONE: Final = PeopleSet.no_one()
CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
STRANGERS: Final = Say.a_stranger()
BOTH: Final = Say.owner_with_a_stranger()
#: The text of the work's input, which no event may carry.
WORDS: Final = "the surprise party is on Friday"
WORK_ID: Final = "9b1c3f6e-2f44-4f0f-9d6a-2d1b7c1f4a10"
#: A run of recall that found nothing: a re-run's, as recorded.
_FOUND_NOTHING: Final = ActivationRecall(
    outcome=RecallOutcome.NOTHING_FOUND, cues=(RecallCue.ACTIVATION_INPUT,)
)
#: The owner's own words, at the sureness the owner's sender records.
OWNERS: Final = Said(say=OWNERS_SAY, level=Sureness.NORMAL)
#: The owner's own record at weak: a memory a weak link wrote.
OWNERS_WEAK: Final = Said(say=OWNERS_SAY, level=Sureness.WEAK)
#: A digest's findings over the owner's record at weak (ADR-0407 §4:4): the record's own.
WEAK_FINDINGS: Final = Findings(BuiltFrom((Recorded(people=OWNER, said=OWNERS_WEAK),)))


def _work() -> ActivationState:
    """The owner's work in their chat: its say the owner's, its level normal."""
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text=WORDS)),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ID,
        senders=(OWNER_READ,),
        labels=(OWNER,),
    )


def _block(kind: BlockKind, source: Any) -> Block:
    """The block a run would list from ``source``, as every stage lists one."""
    held = BlockList()
    held.add("one", kind, source)
    (block,) = held.blocks
    return block


def _version(version: int, *, relayed: bool = False) -> ActivationUnderstanding:
    return ActivationUnderstanding(
        version=version,
        recorded_at=AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning="a meaning",
        relayed=relayed,
        score=reach_score(None),
    )


def _message(say: Say, level: Sureness, *, forwarded: bool = False) -> RecordedInputMessage:
    return RecordedInputMessage(
        text="a forward" if forwarded else "my words",
        sent_at=AT,
        forwarded_from=ClaimedAuthor(name="someone") if forwarded else None,
        score=said_score(say, level),
    )


def _joined(say: Say, level: Sureness, *, relayed: bool = False) -> JoinedInput:
    return JoinedInput(
        joined_at=AT,
        channel=CHAT,
        messages=(_message(say, level),),
        relayed=relayed,
        score=said_score(say, level),
    )


def _note(say: Say, level: Sureness) -> StoryNote:
    return StoryNote(
        note_id=1,
        text="a note",
        author=StoryNoteAuthor.PLANNING,
        written_during="a-1",
        outside=False,
        written_at=AT,
        score=converted_score(say, level, OWNERS_SCORE),
    )


def _transcript(say: Say, level: Sureness) -> TranscriptMessage:
    return TranscriptMessage(
        conversation_id="c-1",
        position=1,
        written_at=AT - timedelta(minutes=5),
        author=MessageAuthor.USER,
        text="Find a campsite.",
        device_id="phone",
        message_id="m-1",
        score=message_score(home=RecordHome.owners(), placement=OWNERS_SCORE, say=say, level=level),
    )


def _entry(said: Said | None) -> InProgressEntry:
    return InProgressEntry(
        activation_id="a-2",
        channel=CHAT,
        input=None,
        acted=False,
        parties=(),
        labels=(ANYONE,),
        score=OWNER,
        said=said,
    )


def _as_logged(event: Mapping[str, Any]) -> dict[str, Any]:
    """``event`` as the hub's log keeps it: through its redaction, as JSON renders it."""
    return dict(json.loads(json.dumps(dict(redact_sensitive(None, "info", dict(event))))))


def _frozen(state: ActivationState) -> dict[str, Any]:
    with capture_logs() as logs:
        said_frozen(state)
    (event,) = [one for one in logs if one["event"] == SAID_COUNTED]
    return _as_logged(event)


def _counts(**counts: int) -> list[list[Any]]:
    return [[kind, counts.get(kind, 0)] for kind in SAID_KINDS]


# --- a block's say and level, by §3's rows (§5:3) ------------------------------------------


def test_a_stored_record_or_an_input_counts_at_the_say_and_level_recorded_on_it() -> None:
    trigger = _work().trigger
    weak = Said(say=BOTH, level=Sureness.WEAK)
    assert said_of(trigger) == Said.of(trigger)
    assert said_of(_joined(STRANGERS, Sureness.NONE)) == UNRULED
    assert said_of(_note(BOTH, Sureness.WEAK)) == weak
    assert said_of(_transcript(BOTH, Sureness.WEAK)) == weak


def test_a_reader_s_record_counts_at_what_it_read_from_the_record() -> None:
    """A line's message, a place item, a summary's version: as the reader recorded them."""
    read = Recorded(people=OWNER, said=Said(say=STRANGERS, level=Sureness.NONE))
    assert said_of(read) == read.said
    assert _block(BlockKind.MESSAGE, read).said == read.said


def test_code_s_own_values_add_no_one_and_lower_nothing() -> None:
    marker = DeletedMessage(conversation_id="c-1", position=3)
    assert said_of(marker) == NOTHING
    assert said_of(RawResult("report_current_time")) == NOTHING


def test_an_approval_s_outcome_offered_to_the_work_that_asked_adds_no_one() -> None:
    """§3:2, ADR-0368 §4:1: the ticket, whatever its request carries."""
    from ai_assistant.core.types import (  # noqa: PLC0415 — one case's request
        ApprovalGiver,
        ApprovalRequest,
        ApprovalRequestState,
        ApprovalTap,
        RequestedCall,
        TicketState,
    )
    from ai_assistant.orchestration.approvals import Ticket  # noqa: PLC0415
    from ai_assistant.testing.searching import (  # noqa: PLC0415
        DEFAULT_SEARCH_ORIGIN,
        FAKE_WEB_SEARCH,
    )

    request = ApprovalRequest(
        id="approval:1",
        addressees=("person:owner",),
        activation_id="act-asking",
        round="round:asking",
        call=RequestedCall(
            tool=FAKE_WEB_SEARCH,
            values={"origin": DEFAULT_SEARCH_ORIGIN, "query": "hotels in rome"},
        ),
        why="You asked for it.",
        written_at=AT,
        expires_at=AT + timedelta(days=1),
        state=ApprovalRequestState.APPROVED,
        answer=ApprovalTap(who=ApprovalGiver.USER_TAP_ON_HUB_PANEL, at=AT, speaker=UNKNOWN),
        ticket=TicketState.HELD,
        score=converted_score(BOTH, Sureness.NONE, OWNERS_SCORE),
    )
    assert said_of(Ticket(request=request)) == NOTHING


def test_a_raw_result_that_may_carry_outside_text_is_a_source_s_text_shown_by_no_rule() -> None:
    """ADR-0371 §3:6: no direct read is built, so no rule of §3 shows it (§6:1)."""
    assert said_of(RawResult("search_web")) == UNRULED
    assert Said(say=STRANGERS, level=Sureness.NONE) == UNRULED
    assert _block(BlockKind.RESULT, RawResult("search_web")).said_as == "unruled"


@pytest.mark.parametrize("capability", ["booking_availability", "book_stay", "note_matter"])
def test_a_raw_result_declared_to_hold_no_outside_text_lowers_nothing(capability: str) -> None:
    """The coordinator's ruling of 2026-12-01: ADR-0306 §2's declaration, §3's typed row."""
    assert said_of(RawResult(capability)) == NOTHING
    assert _block(BlockKind.RESULT, RawResult(capability)).said_as == "result"


def test_a_raw_result_built_from_records_or_placed_by_no_ruling_is_unread() -> None:
    assert said_of(RawResult("search_memories")) == UNREAD
    assert said_of(RawResult("a_capability_no_ruling_names")) == UNREAD
    assert _block(BlockKind.RESULT, RawResult("search_memories")).said_as == "result"


def test_findings_carry_the_voices_of_what_the_digest_read() -> None:
    """ADR-0407 §4:4: the hub's records their own voices, a page's anyone's, taken together."""
    owners = BuiltFrom((Recorded(people=OWNER, said=OWNERS),))
    page = BuiltFrom((Recorded(people=ANYONE, said=UNRULED),))
    both = BuiltFrom((*owners.parts, *page.parts))
    assert said_of(Findings(owners)) == OWNERS, "recall's digest over the owner's records"
    assert said_of(Findings(page)) == UNRULED, "a search's digest: anyone's voice"
    assert said_of(Findings(both)) == Said(say=BOTH, level=Sureness.NORMAL)
    assert said_of(WEAK_FINDINGS) == OWNERS_WEAK, "a record's own level, never raised"
    block = _block(BlockKind.EVIDENCE, Findings(owners))
    assert (block.people, block.said, block.said_as) == (OWNER, OWNERS, "findings")


def test_findings_read_from_nothing_recorded_are_anyones() -> None:
    """ADR-0407 §4:4: text no person is established for is anyone's voice, never nothing,
    and no model's summary takes a voice out (ADR-0371 §4:4)."""
    assert said_of(Findings(BuiltFrom())) == UNREAD
    assert said_of(Findings(BuiltFrom((Recorded.unread(),)))) == UNREAD
    coded = BuiltFrom((Recorded(people=ANYONE, said=NOTHING),))
    assert said_of(Findings(coded)) == NOTHING, "a value code set carries no voice"


def test_a_view_built_from_records_is_theirs_taken_together_and_the_lowest() -> None:
    weak = Recorded(people=OWNER, said=Said(say=OWNERS_SAY, level=Sureness.WEAK))
    strangers = Recorded(people=ANYONE, said=Said(say=STRANGERS, level=LOWERS_NOTHING))
    coded = Recorded(people=ANYONE, said=NOTHING)
    assert said_of(BuiltFrom((weak, strangers, coded))) == Said(say=BOTH, level=Sureness.WEAK)
    assert said_of(BuiltFrom((coded,))) == NOTHING
    assert said_of(BuiltFrom(())) == NOTHING, "built from nothing, it changes nothing"


def test_a_short_view_is_its_summary_s_version_its_notes_and_its_episodes() -> None:
    summary = Recorded(people=OWNER, said=Said(say=STRANGERS, level=Sureness.NONE))
    view = ShortView(
        story_id="s-1",
        lines=(StorySummaryLine(text="A trip."),),
        notes=(_note(OWNERS_SAY, Sureness.WEAK),),
        episodes=(),
        written=True,
        summary_version=1,
        summary_score=summary,
        story_score=OWNERS_STAMPS,
    )
    # ADR-0407 §5:2: the summary holding anyone's voice alone lowers no level the notes
    # name the owner at.
    assert said_of(view) == Said(say=BOTH, level=Sureness.WEAK)
    unshown = ShortView(
        story_id="s-1",
        lines=(),
        notes=(),
        episodes=(),
        written=True,
        summary_version=1,
        summary_score=summary,
        story_score=OWNERS_STAMPS,
    )
    assert said_of(unshown) == NOTHING, "a summary not shown is no part of the block"


def test_another_work_s_entry_is_what_it_is_built_from_and_unread_where_not_read() -> None:
    said = Said(say=BOTH, level=Sureness.NONE)
    assert said_of(_entry(said)) == said
    assert said_of(_entry(None)) == UNREAD
    assert said_of(entry_built_from(_entry(said))) == said


def test_a_record_shown_twice_counts_at_every_view_of_it_taken_together() -> None:
    held = BlockList()
    held.add("m-1", BlockKind.MESSAGE, Recorded(people=OWNER, said=OWNERS))
    held.add("m-1", BlockKind.MESSAGE, Recorded(people=OWNER, said=OWNERS_WEAK))
    (block,) = held.blocks
    assert block.said == Said(say=OWNERS_SAY, level=Sureness.WEAK)


# --- the fold on the state (§5:1, §5:2) ---------------------------------------------------


def test_a_work_starts_at_its_inputs_say_and_its_sureness() -> None:
    state = _work()
    assert state.said_now() == (OWNERS_SAY, Sureness.NORMAL)


def test_a_record_written_after_a_round_shown_a_weak_block_is_weak_and_one_before_is_not() -> None:
    state = _work()
    before = state.said_now()
    handed_round(state, "round:1", (_block(BlockKind.EVIDENCE, WEAK_FINDINGS),))
    after = state.said_now()
    assert before == (OWNERS_SAY, Sureness.NORMAL)
    assert after == (OWNERS_SAY, Sureness.WEAK)


def test_a_run_taken_in_adds_anyones_voice_as_its_model_is_handed_the_rendering() -> None:
    """ADR-0407 §5:2: a page's text adds anyone's voice, and the owner keeps their strength."""
    state = _work()
    shown = _block(BlockKind.RESULT, RawResult("search_web"))
    handed_understanding(state, 1, (shown,))
    assert state.said_now() == (BOTH, Sureness.NORMAL)


def test_a_run_shown_the_owners_words_at_weak_lowers_the_work() -> None:
    """ADR-0407 §5:2: a text naming a person lowers the level to its own."""
    state = _work()
    weak = Recorded(people=OWNER, said=Said(say=OWNERS_SAY, level=Sureness.WEAK))
    handed_understanding(state, 1, (_block(BlockKind.MEMORY, weak),))
    assert state.said_now() == (OWNERS_SAY, Sureness.WEAK)


def test_a_digest_s_run_changes_neither_though_the_mark_meets_it() -> None:
    """§5:2: a digest is separate work; ADR-0394 §3:1's mark still meets what it read."""
    state = _work()
    read = _block(BlockKind.RESULT, Recorded(people=NO_ONE, said=UNRULED))
    handed_digest(state, "result:1", (read,))
    assert state.said_now() == (OWNERS_SAY, Sureness.NORMAL)
    assert state.mark == NO_ONE
    assert [one.counts_for_said for one in state.run_blocks] == [False]


def test_a_page_s_findings_add_anyones_voice_when_a_later_round_is_shown_them() -> None:
    """ADR-0407 §4:4, §15's search row: the owner at normal and anyone, never weak."""
    state = _work()
    handed_digest(state, "result:1", (_block(BlockKind.RESULT, RawResult("search_web")),))
    assert state.said_now() == (OWNERS_SAY, Sureness.NORMAL)
    page = Findings(BuiltFrom((Recorded(people=ANYONE, said=UNRULED),)))
    handed_round(state, "round:2", (_block(BlockKind.EVIDENCE, page),))
    assert state.said_now() == (BOTH, Sureness.NORMAL)


def test_findings_over_the_owner_s_own_records_leave_the_owner_alone() -> None:
    """ADR-0407 §4:4, §15's look-up row: recall's digest over the owner's records at normal."""
    state = _work()
    own = Findings(BuiltFrom((Recorded(people=OWNER, said=OWNERS),)))
    handed_round(state, "round:1", (_block(BlockKind.EVIDENCE, own),))
    assert state.said_now() == (OWNERS_SAY, Sureness.NORMAL)
    assert state.said_fold.level_lowered == {}


def test_a_join_takes_its_input_in_and_its_facts_sureness() -> None:
    state = _work()
    state.take_inputs((_joined(OWNERS_SAY, Sureness.WEAK),), merged=())
    assert state.said_now() == (OWNERS_SAY, Sureness.WEAK)


def test_an_input_appended_relayed_adds_anyones_voice_and_keeps_the_senders_strength() -> None:
    """§5:4, each input by its own mark (ADR-0351 §5:14), as ADR-0407 §4:3 reads it."""
    state = _work()
    state.take_inputs((_joined(OWNERS_SAY, Sureness.NORMAL, relayed=True),), merged=())
    assert state.said_now() == (BOTH, Sureness.NORMAL)


def test_from_the_version_that_marks_the_input_relayed_it_adds_anyones_voice() -> None:
    """ADR-0407 §4:3: the relay mark adds anyone's voice; the sender's keeps its strength."""
    state = _work()
    state.understood(_version(1), limit=4)
    written_before = state.said_now()
    state.understood(_version(2, relayed=True), limit=4)
    assert written_before == (OWNERS_SAY, Sureness.NORMAL)
    assert state.said_now() == (BOTH, Sureness.NORMAL)


#: The first pass's block below the cut's say: the owner's with a stranger, at weak.
_BELOW_THE_SAY: Final = Said(say=BOTH, level=Sureness.WEAK)


def _found_owed(state: ActivationState) -> None:
    """The first pass shown a block holding a stranger the cut's owner's say does not, at
    weak; the re-run found on the say's ground, the level's being gone (ADR-0407 §9:1)."""
    below = _block(BlockKind.MEMORY, Recorded(people=OWNER, said=_BELOW_THE_SAY))
    handed_understanding(state, 1, (below,))
    state.understood(_version(1), limit=4)
    state.take_cut(
        TakenCut(people=OWNER, links=0, unread=0, first_pass=(below,), grounds_decide=True)
    )
    assert state.rerun_owed
    state.rerun_found()


def test_a_re_run_counts_afresh_and_its_episode_carries_its_second_pass_s() -> None:
    """§5:5 and ADR-0404 §2:1: the first pass counts for nothing on the state, and a write of
    a re-run episode takes the second pass's, met with the writes before the cut alone."""
    state = _work()
    before_the_cut = state.episode_said()
    _found_owed(state)
    assert state.said_now() == (BOTH, Sureness.WEAK), "the first pass counted"
    state.rerun_begins()
    assert state.said_now() == (OWNERS_SAY, Sureness.NORMAL), "counted afresh"
    state.rerun_recalled(_FOUND_NOTHING)
    state.understood(_version(2), limit=4)
    assert before_the_cut == (OWNERS_SAY, Sureness.NORMAL)
    assert state.episode_said() == (OWNERS_SAY, Sureness.NORMAL), "the second pass's"
    handed_understanding(state, 3, (_block(BlockKind.MEMORY, Recorded.unread()),))
    assert state.said_now() == (BOTH, Sureness.NORMAL), "the second pass counts"
    assert state.episode_said() == (BOTH, Sureness.NORMAL), "and the episode takes it"


@pytest.mark.parametrize("recalled", [False, True], ids=["before-the-second-recall", "after-it"])
def test_an_episode_whose_pass_ends_before_its_second_version_carries_its_first_pass_s(
    *, recalled: bool
) -> None:
    """ADR-0404 §2:2: until its record holds the re-run and a version after it, the episode
    takes the first pass's say and level, met in as the cut found them."""
    state = _work()
    _found_owed(state)
    state.rerun_begins()
    if recalled:
        state.rerun_recalled(_FOUND_NOTHING)
    assert state.said_now() == (OWNERS_SAY, Sureness.NORMAL)
    assert state.episode_said() == (BOTH, Sureness.WEAK)


def test_a_relay_mark_survives_the_re_run() -> None:
    """The owner's ruling of 2026-12-01: the first pass's relay mark holds on the second."""
    state = _work()
    state.understood(_version(1, relayed=True), limit=4)
    state.rerun_begins()
    assert state.said_now() == (BOTH, Sureness.NORMAL)


def test_a_join_during_the_first_pass_still_counts_after_a_re_run() -> None:
    state = _work()
    state.understood(_version(1), limit=4)
    state.take_inputs((_joined(OWNERS_SAY, Sureness.WEAK),), merged=())
    state.rerun_begins()
    assert state.said_now() == (OWNERS_SAY, Sureness.WEAK)


def test_the_episode_s_writes_never_rise() -> None:
    state = _work()
    assert state.episode_said() == (OWNERS_SAY, Sureness.NORMAL)
    weak = Recorded(people=OWNER, said=Said(say=OWNERS_SAY, level=Sureness.WEAK))
    handed_round(state, "round:1", (_block(BlockKind.MEMORY, weak),))
    assert state.episode_said() == (OWNERS_SAY, Sureness.WEAK)
    handed_round(state, "round:2", (_block(BlockKind.MEMORY, Recorded.unread()),))
    assert state.episode_said() == (BOTH, Sureness.WEAK), "anyone's voice added, no rise"


# --- the fold's counts (§6:2) -------------------------------------------------------------


def test_the_fold_counts_what_lowered_each_after_the_first_say() -> None:
    def step(kind: str, said: Said) -> Any:
        from ai_assistant.orchestration.said import SaidStep  # noqa: PLC0415 — one case's step

        return SaidStep(kind=kind, said=said)

    fold = folded(
        (
            step("input", OWNERS),
            step("message", OWNERS),
            step("findings", OWNERS_WEAK),
            step("unruled", UNRULED),
            step("note", NOTHING),
        ),
        sureness=Sureness.NORMAL,
    )
    # ADR-0407 §5:2: the source's text adds anyone's voice and lowers no level; findings
    # over the owner's record at weak name the owner, so they lower it (§4:4).
    assert (fold.say, fold.level) == (BOTH, Sureness.WEAK)
    assert dict(fold.say_lowered) == {"unruled": 1}
    assert dict(fold.level_lowered) == {"findings": 1}
    assert said_together(()) == NOTHING


def test_the_fold_takes_the_sureness_with_the_texts_naming_a_person() -> None:
    """ADR-0407 §5:2, §5:3: texts naming no person fold to none, so the sureness is taken in
    the same call as the owner's words; anyone's voice before them lowers nothing."""
    from ai_assistant.orchestration.said import SaidStep  # noqa: PLC0415 — one case's step

    unruled = SaidStep(kind="unruled", said=UNRULED)
    owners_act = SaidStep(kind="input", said=Said(say=OWNERS_SAY, level=LOWERS_NOTHING))
    fold = folded((unruled, owners_act), sureness=Sureness.WEAK)
    assert (fold.say, fold.level) == (BOTH, Sureness.WEAK)
    assert dict(fold.level_lowered) == {}
    alone = folded((unruled,), sureness=Sureness.NORMAL)
    assert (alone.say, alone.level) == (STRANGERS, Sureness.NONE), "anyone's voice alone"


def _forwarding_work() -> ActivationState:
    """A work whose trigger is the owner's words and a forward nothing establishes."""
    own = _message(OWNERS_SAY, Sureness.NORMAL)
    forward = _message(STRANGERS, Sureness.NONE, forwarded=True)
    trigger = RecordedChannelTrigger(
        target=CHAT,
        channel=CHAT,
        payload=RecordedTextInput(text=WORDS),
        context=ChannelContext(),
        reply=WholeTextReply(),
        parties=None,
        messages=(own, forward),
        # ADR-0407 §5:2: the forward's anyone's voice lowers no level the owner's words hold.
        score=said_score(BOTH, Sureness.NORMAL),
    )
    return ActivationState(
        trigger=trigger, activation_id=WORK_ID, started_at=AT, conversation_id=None
    )


def test_forwarded_words_add_anyones_voice_and_lower_no_level() -> None:
    """ADR-0407 §5:2: the forward is the owner at normal with anyone, not none."""
    fold = _forwarding_work().said_fold
    assert (fold.say, fold.level) == (BOTH, Sureness.NORMAL)
    assert dict(fold.say_lowered) == {"forwarded": 1}
    assert dict(fold.level_lowered) == {}


# --- the freeze's event (§6:2, §6:4) ------------------------------------------------------


def test_the_freeze_s_event_carries_the_kinds_levels_and_counts_and_no_text() -> None:
    state = _work()
    handed_round(state, "round:1", (_block(BlockKind.EVIDENCE, WEAK_FINDINGS),))
    state.understood(_version(1, relayed=True), limit=4)
    event = _frozen(state)
    sight = state.sight
    assert sight is not None
    assert event == {
        "event": SAID_COUNTED,
        "log_level": "info",
        "reader": sight.reader.value,
        "bounds": list(sight.codes),
        "say": "both",
        "sureness": "normal",
        "context_level": "weak",
        "say_lowered": _counts(relay=1),
        "level_lowered": _counts(findings=1),
    }
    logged = json.dumps(event)
    assert WORDS not in logged
    assert WORK_ID not in logged


def test_a_work_shown_nothing_lower_writes_an_event_of_no_fall() -> None:
    """§6's evidence: a work in the owner's chat that read no outside content falls nowhere."""
    event = _frozen(_work())
    assert (event["say"], event["sureness"], event["context_level"]) == (
        "owner",
        "normal",
        "normal",
    )
    assert event["say_lowered"] == _counts()
    assert event["level_lowered"] == _counts()


def test_every_kind_the_event_counts_is_named_once() -> None:
    assert len(SAID_KINDS) == len(set(SAID_KINDS))
    assert {"input", "forwarded", "relay", "findings", "unruled"} <= set(SAID_KINDS)
    assert {kind.value for kind in BlockKind} <= set(SAID_KINDS)


@pytest.mark.parametrize("join_first", [True, False])
def test_a_join_and_a_relay_mark_between_two_runs_count_in_the_order_they_came(
    *, join_first: bool
) -> None:
    """§6:2's counts name what changed the work, in the order things came to it: anyone's
    voice, a stranger's join or a relay mark, widens the say and lowers no level (ADR-0407
    §4:3, §5:2)."""
    state = _work()
    stranger = _joined(STRANGERS, Sureness.NONE)
    if join_first:
        state.take_inputs((stranger,), merged=())
        state.understood(_version(1, relayed=True), limit=4)
    else:
        state.understood(_version(1, relayed=True), limit=4)
        state.take_inputs((stranger,), merged=())
    fold = state.said_fold
    first = "input" if join_first else "relay"
    assert (fold.say, fold.level) == (BOTH, Sureness.NORMAL)
    assert dict(fold.say_lowered) == {first: 1}
    assert dict(fold.level_lowered) == {}
