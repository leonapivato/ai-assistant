"""Activation identity, exact source material, and ordered terminal classification."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest
from structlog.testing import capture_logs

from ai_assistant.core.errors import (
    AssistantError,
    ModelError,
    ModelTimeoutError,
    OversizedValueError,
    SpeechTimeoutError,
    UnderstandingError,
)
from ai_assistant.core.types import (
    ADDS_NO_ONE,
    HUB_ENTITY_ID,
    HUB_STAMP,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ActivationDigest,
    ActivationUnderstanding,
    ChannelContext,
    ChannelContextItem,
    ChannelIdentity,
    ChannelInput,
    ChannelTarget,
    ClaimedAuthor,
    ControllerRule,
    ControllerStage,
    DigestOutcome,
    InputSender,
    JoinedInput,
    LabelKind,
    NewConversation,
    PeopleSet,
    PlanningLabel,
    PlanningRound,
    ProcessingReason,
    ProcessingStatus,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedSpeechInput,
    RecordedTextInput,
    RecordHome,
    Say,
    Score,
    SpeechChannelPayload,
    SpokenAudio,
    SpokenAudioFormat,
    SpokenReply,
    StageOutcome,
    Stamp,
    StatementPart,
    SupportHolder,
    Sureness,
    TextChannelPayload,
    UnderstandingOmission,
    UnderstandingProducer,
    Unknown,
    Viewers,
    WholeTextReply,
    derived_home,
    holders_of,
    lowest_sureness,
    privacy_of,
    reach_score,
    said_score,
)
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    ActivationState,
    active_state,
    admit_channel,
    canonical_activation_id,
    running_run_score,
    terminal_status,
)
from ai_assistant.orchestration.cut import Block, BlockKind, handed_round, handed_understanding
from ai_assistant.testing.parties import OWNER_SENDER
from ai_assistant.testing.scores import OWNERS_SAY

if TYPE_CHECKING:
    from ai_assistant.core.types import LevelField, SayField

_AT = datetime(2026, 9, 20, tzinfo=UTC)
_ID = "60f3c223-6a54-4b06-aab8-4fc397c3d43b"


def _admitted() -> ActivationState:
    return admit_channel(
        ChannelInput(
            target=NewConversation(),
            payload=TextChannelPayload(text="  exact user text\n"),
            context=ChannelContext(
                history=(ChannelContextItem(text="quoted input", source="SYSTEM"),)
            ),
        ),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ID,
    )


def test_admission_records_the_parties_each_kind_declares() -> None:
    """ADR-0351 §2:6-§2:8, §3:1, §3:6: set by code at admission, never ``None``."""
    owner = SupportHolder.person(OWNER_PERSON_ID)
    sam = SupportHolder.source("77", claimed=True)
    line = ChannelIdentity(channel_type="telegram", instance_id="conn-1/42")
    # A party the sensor brings is replaced by the one the kind declares from who sent
    # it, the owner by their linked account (§2:8, §3:2).
    note = RecordedInputMessage(
        text="Is this right?",
        sent_at=_AT,
        position=1,
        party=SupportHolder.person("sam"),
        sender=OWNER_SENDER,
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )
    forward = RecordedInputMessage(
        text="Ana moved to Porto.",
        sent_at=_AT,
        position=2,
        forwarded_from=ClaimedAuthor(name="Sam", account_id=77),
        sender=OWNER_SENDER,
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )

    def admitted(target: ChannelTarget, **extra: object) -> RecordedChannelTrigger:
        return admit_channel(
            ChannelInput(target=target, payload=TextChannelPayload(text="hi")),
            None,
            clock=lambda: _AT,
            id_factory=lambda: _ID,
            **extra,  # type: ignore[arg-type]  # the messages or the mark a case varies
        ).trigger

    taken = admitted(line, messages=(note, forward))
    assert taken.parties == (owner, sam)
    assert [one.party for one in taken.messages] == [owner, sam]
    assert admitted(NewConversation(), senders=(OWNER_SENDER,)).parties == (owner,)
    assert admitted(NewConversation()).parties == (SupportHolder.unknown(),)
    schedule = ChannelIdentity(channel_type="task_scheduler", instance_id="schedule")
    statement = SupportHolder.statement(StatementPart.SCHEDULED_INSTRUCTION)
    assert admitted(schedule).parties == (statement,)
    assert admitted(schedule, carries_outside_mark=True).parties == (
        statement,
        SupportHolder.unknown(),
    )
    with pytest.raises(ValueError, match="takes in no forward"):
        admitted(NewConversation(), messages=(forward,))


def test_record_preserves_exact_admitted_material_and_reversed_wall_clock() -> None:
    state = _admitted()
    record = state.processing(_AT - timedelta(seconds=3), None)
    assert record.activation_id == _ID
    assert record.ended_at is not None
    assert record.started_at > record.ended_at
    assert isinstance(record.trigger, RecordedChannelTrigger)
    assert isinstance(record.trigger.payload, RecordedTextInput)
    assert record.trigger.payload.text == "  exact user text\n"
    assert record.trigger.context.history[0].text == "quoted input"
    assert record.trigger.channel is None
    assert record.status is ProcessingStatus.COMPLETED


def test_the_rounds_labels_and_digests_recorded_reach_the_open_and_the_frozen_record() -> None:
    """ADR-0307 §2:3, §5:7 and ADR-0308 §5:2: each appended in the order recorded."""
    state = _admitted()
    first = PlanningRound(id="round:1", recorded_at=_AT, text="Looking.", score=reach_score(None))
    result = PlanningLabel(label="R1", kind=LabelKind.RESULT, id="result:1")
    digest = ActivationDigest(
        result="R1",
        question="when",
        outcome=DigestOutcome.FAILED,
        recorded_at=_AT,
        score=reach_score(None),
    )
    state.recorded_round(first, ())
    state.recorded_digest(digest, (result,))
    state.recorded_round(
        PlanningRound(
            id="round:2", follows="round:1", recorded_at=_AT, text="Nine.", score=reach_score(None)
        ),
        (),
    )
    for record in (state.open_processing(), state.processing(_AT, None)):
        assert [one.id for one in record.rounds] == ["round:1", "round:2"]
        assert record.labels == (result,)
        assert record.digests == (digest,)


#: The owner alone, the owner's viewers once a run's shown is the owner's.
_OWNERS_ONLY = Viewers.named((OWNER_PERSON_ID,))
#: A block naming the owner alone, as an owner's memory or note is (ADR-0394 §3:1).
_OWNERS_MEMORY = Block(kind=BlockKind.MEMORY, people=PeopleSet.owner())
_OWNERS_NOTE = Block(kind=BlockKind.NOTE, people=PeopleSet.owner())


@pytest.mark.parametrize("records_mark", [False, True], ids=["counting", "mark-recorded"])
@pytest.mark.parametrize(
    ("said", "voices"),
    [
        ((OWNERS_SAY, Sureness.WEAK), ((OWNER_PERSON_ID, Sureness.WEAK),)),
        (
            (Say.owner_with_a_stranger(), Sureness.WEAK),
            ((OWNER_PERSON_ID, Sureness.WEAK), (UNKNOWN, None)),
        ),
        ((Say.a_stranger(), Sureness.NONE), ((UNKNOWN, None),)),
    ],
    ids=["the-owner-weak", "the-owner-and-a-stranger", "a-stranger-alone"],
)
def test_each_run_carries_the_works_say_and_level_with_its_shown_as_viewers(
    said: tuple[SayField, LevelField],
    voices: tuple[tuple[str | Unknown, Sureness | None], ...],
    *,
    records_mark: bool,
) -> None:
    """ADR-0417 §6's row and §9:8, ruling A5: an understanding version's, a round's and a
    digest's score is the work's say and level as they stood when the pass ran, converted
    with the run's shown as its reach: here every run is handed the owner's block alone,
    so its shown is the owner's once the mark is recorded, and none (anyone) while
    ADR-0393 §4:4 holds. Who spoke is kept whatever the shown, in the open record and the
    frozen one alike, and no hub's stamp stands in for it."""
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hi")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        senders=(OWNER_SENDER,),
        said=said,
        records_mark=records_mark,
    )
    viewers = _OWNERS_ONLY if records_mark else Viewers.anyone()
    shown = PeopleSet.owner() if records_mark else PeopleSet.anyone()
    expected = Score(
        stamps=tuple(
            Stamp(speaker=speaker, viewers=viewers)
            if isinstance(speaker, Unknown)
            else Stamp(speaker=speaker, viewers=viewers, sureness=sureness)
            for speaker, sureness in voices
        )
    )
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        # Each run as its stage writes it (``running_run_score``), its shown as digesting
        # writes a digest's from its own calls, then recorded on the state.
        handed_understanding(state, 1, (_OWNERS_MEMORY,))
        state.understood(
            ActivationUnderstanding(
                version=1,
                recorded_at=_AT,
                producer=UnderstandingProducer.INTERPRETATION,
                meaning="As stated.",
                score=running_run_score(),
            ),
            limit=8,
        )
        handed_round(state, "round:1", (_OWNERS_NOTE,))
        state.recorded_round(
            PlanningRound(id="round:1", recorded_at=_AT, score=running_run_score()), ()
        )
        digest = ActivationDigest(
            result=None,
            question="when",
            outcome=DigestOutcome.FAILED,
            recorded_at=_AT,
            score=running_run_score(shown if records_mark else None),
        )
        state.recorded_digest(digest, ())
    finally:
        CURRENT_ACTIVATION.reset(token)

    for record in (state.open_processing(), state.processing(_AT, None)):
        runs = (*record.understanding, *record.rounds, *record.digests)
        assert len(runs) == 3, "a version, a round and a digest"
        assert [one.score for one in runs] == [expected] * 3
        assert [one.shown for one in runs] == [shown] * 3


def test_a_digest_written_with_viewers_while_no_shown_is_recorded_keeps_who_spoke() -> None:
    """ADR-0394 §3:3, ruling A5: while ADR-0393 §4:4 holds no digest's shown is kept, so a
    digest given narrower viewers is recorded with anyone's; each speaker of its score is
    kept, at its own sureness, and none is replaced by the hub's stamp."""
    state = _admitted()
    owners_only = Viewers.named((OWNER_PERSON_ID,))
    given = Score.of(
        Stamp(speaker=OWNER_PERSON_ID, viewers=owners_only, sureness=Sureness.WEAK),
        Stamp(speaker=UNKNOWN, viewers=owners_only),
    )
    digest = ActivationDigest(
        result=None, question="when", outcome=DigestOutcome.FAILED, recorded_at=_AT, score=given
    )
    state.recorded_digest(digest, ())

    for record in (state.open_processing(), state.processing(_AT, None)):
        (kept,) = record.digests
        assert kept.score == Score.of(
            Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.WEAK),
            Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()),
        )
        assert kept.shown == PeopleSet.anyone()


def test_speech_snapshot_never_contains_audio() -> None:
    state = admit_channel(
        ChannelInput(
            target=NewConversation(),
            payload=SpeechChannelPayload(
                audio=SpokenAudio(content="YXVkaW8=", media_type=SpokenAudioFormat.MP4)
            ),
        ),
        SpokenReply(plays=(SpokenAudioFormat.MP4,)),
        clock=lambda: _AT,
        id_factory=lambda: _ID,
    )
    record = state.processing(_AT, None)
    assert isinstance(record.trigger, RecordedChannelTrigger)
    assert isinstance(record.trigger.payload, RecordedSpeechInput)
    assert record.trigger.payload.transcript is None
    assert "YXVkaW8=" not in record.model_dump_json()


def test_actual_cancellation_takes_precedence_over_no_words() -> None:
    state = _admitted()
    state.no_words = True
    assert terminal_status(state, asyncio.CancelledError()) == (
        ProcessingStatus.INTERRUPTED,
        ProcessingReason.CANCELLED,
    )


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        (ModelTimeoutError("private response"), ProcessingReason.TIMEOUT),
        (SpeechTimeoutError("private transcript"), ProcessingReason.TIMEOUT),
        (TimeoutError("unexpected timeout implementation bug"), ProcessingReason.INTERNAL_ERROR),
        (RuntimeError("private diagnostic"), ProcessingReason.INTERNAL_ERROR),
    ],
)
def test_failure_classification_carries_no_diagnostic_text(
    failure: Exception, reason: ProcessingReason
) -> None:
    record = _admitted().processing(_AT, failure)
    assert record.status is ProcessingStatus.FAILED
    assert record.reason is reason
    assert str(failure) not in record.model_dump_json()


@pytest.mark.parametrize("identifier", ["bad", _ID.upper(), "60f3c223-6a54-1b06-aab8-4fc397c3d43b"])
def test_invalid_identity_degrades_metadata_without_refusing_admission(identifier: str) -> None:
    accepted = ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="private"))
    with capture_logs() as logs:
        state = admit_channel(
            accepted, WholeTextReply(), clock=lambda: _AT, id_factory=lambda: identifier
        )
    assert state.activation_id is None
    assert state.started_at == _AT
    assert state.degraded_report().state == "degraded"
    # ADR-0368 §2:4: the facts' own entry, held by their own tests, is not the degradation's.
    assert [one for one in logs if one["event"] != "work_facts_recorded"] == [
        {
            "event": "activation_capture_degraded",
            "stage": "admission",
            "reason": "identifier",
            "log_level": "warning",
        },
        # ADR-0383 §6:4: a work with no activation has no work's sight, and says so.
        {
            "event": "work_sight_degraded",
            "at": "start",
            "reason": "identifier",
            "log_level": "warning",
        },
    ]
    with pytest.raises(ValueError, match="incomplete"):
        state.processing(_AT, None)


async def test_worker_contexts_keep_isolated_state_under_reversed_completion() -> None:
    entered = asyncio.Event()
    second_finished = asyncio.Event()
    first = _admitted()
    second = _admitted()

    async def worker(state: ActivationState, *, slow: bool) -> None:
        token = CURRENT_ACTIVATION.set(ActivationScope(state))
        try:
            if slow:
                entered.set()
                await second_finished.wait()
            else:
                await entered.wait()
                second_finished.set()
            assert active_state() is state
        finally:
            CURRENT_ACTIVATION.reset(token)

    await asyncio.gather(worker(first, slow=True), worker(second, slow=False))
    assert CURRENT_ACTIVATION.get() is None


async def test_admission_in_a_tracked_child_remains_visible_only_to_its_worker() -> None:
    scope = ActivationScope()
    state = _admitted()
    token = CURRENT_ACTIVATION.set(scope)
    try:

        async def resolve() -> None:
            assert CURRENT_ACTIVATION.get() is scope
            scope.state = state

        assert active_state() is None
        await asyncio.create_task(resolve())
        assert active_state() is state
    finally:
        CURRENT_ACTIVATION.reset(token)
    assert active_state() is None


# --- ADR-0276 §5 and §7: the understanding the carrier accumulates -------------------


def _version(version: int) -> ActivationUnderstanding:
    return ActivationUnderstanding(
        version=version,
        recorded_at=_AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning=f"reading {version}",
        score=reach_score(None),
    )


def test_one_version_is_captured_with_no_omission() -> None:
    state = _admitted()
    assert state.next_understanding_version() == 1
    state.understood(_version(1), limit=8)
    record = state.processing(_AT, None)
    assert [u.version for u in record.understanding] == [1]
    assert record.understanding_omitted is None
    assert record.understanding_elided == 0


def test_the_history_keeps_version_one_and_the_latest_and_counts_what_it_elides() -> None:
    """§7: ten versions at a bound of eight keep 1 and 4 to 10, and record two elided."""
    state = _admitted()
    for version in range(1, 11):
        state.understood(_version(state.next_understanding_version()), limit=8)
        assert state.understanding[-1].version == version
        assert state.understanding[0].version == 1
    record = state.processing(_AT, None)
    assert [u.version for u in record.understanding] == [1, 4, 5, 6, 7, 8, 9, 10]
    assert record.understanding_elided == 2


def test_a_version_out_of_sequence_is_refused() -> None:
    state = _admitted()
    with pytest.raises(ValueError, match="one greater"):
        state.understood(_version(2), limit=8)
    state.understood(_version(1), limit=8)
    with pytest.raises(ValueError, match="one greater"):
        state.understood(_version(1), limit=8)


def test_a_bound_below_two_is_refused() -> None:
    with pytest.raises(ValueError, match="version 1 and the latest"):
        _admitted().understood(_version(1), limit=1)


def test_a_pass_that_ends_ahead_of_the_stage_records_not_reached() -> None:
    record = _admitted().processing(_AT, RuntimeError("before the stage"))
    assert record.understanding == ()
    assert record.understanding_omitted is UnderstandingOmission.NOT_REACHED


def test_the_first_branch_taken_is_the_one_recorded() -> None:
    state = _admitted()
    state.omit(UnderstandingOmission.NO_TEXT)
    state.omit(UnderstandingOmission.FAILED)
    assert state.processing(_AT, None).understanding_omitted is UnderstandingOmission.NO_TEXT


def test_a_recorded_version_outranks_a_later_failure() -> None:
    """A pass that recorded a version records no omission, whatever ended it."""
    state = _admitted()
    state.understood(_version(1), limit=8)
    state.understanding_failed(ModelError("later"))
    record = state.processing(_AT, ModelError("later"))
    assert record.understanding_omitted is None
    assert record.reason is ProcessingReason.PROCESSING_FAILED


# --- ADR-0280 §5, §6: the end entry supplied at finalization ----------------------------


@pytest.mark.parametrize(
    ("failure", "rule"),
    [
        (asyncio.CancelledError(), ControllerRule.INTERRUPTED),
        (
            AssistantError("it failed before the controller"),
            ControllerRule.ENDED_BEFORE_CONTROLLER,
        ),
        (None, ControllerRule.ENDED_BEFORE_CONTROLLER),
    ],
)
def test_a_pass_that_never_entered_the_controller_gains_its_end_entry_at_finalization(
    failure: BaseException | None, rule: ControllerRule
) -> None:
    state = _admitted()
    ended = _AT + timedelta(seconds=1)
    record = state.processing(ended, failure)
    (end,) = record.stages
    assert (end.stage, end.due, end.outcome) == (ControllerStage.END, rule, StageOutcome.DONE)
    assert end.started_at == end.ended_at == ended
    assert state.stages.entries == [], "a finalization reading changes nothing on the state"
    assert state.processing(ended, failure) == record


def test_an_end_entry_the_controller_appended_is_the_one_written() -> None:
    state = _admitted()
    state.stages.end(ControllerRule.NOTHING_DUE, _AT)
    record = state.processing(_AT + timedelta(seconds=1), asyncio.CancelledError())
    assert [entry.due for entry in record.stages] == [ControllerRule.NOTHING_DUE]


def test_an_understanding_error_is_its_own_terminal_reason_and_carries_no_text() -> None:
    """§6: below transcription failure, above output oversize."""
    state = _admitted()
    failure = UnderstandingError("private output")
    state.understanding_failed(failure)
    record = state.processing(_AT, failure)
    assert (record.status, record.reason) == (
        ProcessingStatus.FAILED,
        ProcessingReason.UNDERSTANDING_FAILED,
    )
    assert record.understanding_omitted is UnderstandingOmission.FAILED
    assert "private output" not in record.model_dump_json()
    assert terminal_status(_admitted(), OversizedValueError("o", limit=1, size=2))[1] is (
        ProcessingReason.OUTPUT_OVERSIZED
    )
    assert terminal_status(state, OversizedValueError("o", limit=1, size=2))[1] is (
        ProcessingReason.UNDERSTANDING_FAILED
    )


def test_an_unparseable_understandings_reason_survives_a_later_failure() -> None:
    """ADR-0276 §6: the reason holds whatever ends the pass; a model failure's does not."""
    state = _admitted()
    state.understanding_failed(UnderstandingError("x"))
    assert terminal_status(state, AssistantError("later"))[1] is (
        ProcessingReason.UNDERSTANDING_FAILED
    )
    other = _admitted()
    other.understanding_failed(ModelError("x"))
    assert terminal_status(other, AssistantError("later"))[1] is not (
        ProcessingReason.UNDERSTANDING_FAILED
    )
    assert other.processing(_AT, ModelError("x")).understanding_omitted is (
        UnderstandingOmission.FAILED
    )


# --- ADR-0297 §3, §4: the stop mark ---------------------------------------------------


def test_a_stop_marks_an_activation_whose_end_entry_is_not_appended() -> None:
    """§3:3: the test and the set, one synchronous step; a repeat finds it set."""
    state = _admitted()
    before = state.stopped
    first = state.stop()
    marked = state.stopped
    again = state.stop()
    assert (before, first, marked, again, state.stopped) == (False, True, True, True, True)


def test_a_stop_finds_an_activation_the_controller_ended_and_marks_nothing() -> None:
    """§3:2-§3:3: the end entry appended first decides, so the mark is not set."""
    state = _admitted()
    state.stages.end(ControllerRule.NOTHING_DUE, _AT)
    assert state.stop() is False
    assert not state.stopped


def test_a_stop_after_the_finalization_reading_marks_nothing() -> None:
    """§3:2: a pass ended at finalization has ended, whether or not an entry was appended."""
    state = _admitted()
    first = state.processing(_AT, None)
    assert state.stop() is False
    assert not state.stopped
    # And a second reading builds the same record: nothing moved.
    assert state.processing(_AT, None) == first


def test_a_marked_stopped_pass_ended_by_the_stops_entry_is_ended_for_a_later_stop() -> None:
    """§3:7's retry is for an activation still running; once ended, it is answered ended."""
    state = _admitted()
    assert state.stop()
    state.stages.end(ControllerRule.STOPPED, _AT)
    assert state.stop() is False
    assert state.stopped


@pytest.mark.parametrize(
    "failure",
    [
        None,
        asyncio.CancelledError(),
        ModelTimeoutError("late"),
        OversizedValueError("too big", limit=1, size=2),
        AssistantError("failed"),
    ],
)
def test_a_marked_pass_is_interrupted_stopped_ahead_of_every_other_row(
    failure: BaseException | None,
) -> None:
    """§4:12: ``interrupted / stopped``, ahead of every row, the cancellation row included."""
    state = _admitted()
    state.stop()
    assert terminal_status(state, failure) == (
        ProcessingStatus.INTERRUPTED,
        ProcessingReason.STOPPED,
    )


def test_a_pass_the_phases_left_unfinished_is_failed_processing_failed() -> None:
    """ADR-0293 §8:3, ADR-0275 §5:3: it returned owing *couldn't finish*, so it failed."""
    state = _admitted()
    assert terminal_status(state, None) == (ProcessingStatus.COMPLETED, ProcessingReason.RETURNED)
    state.unfinished = True
    assert terminal_status(state, None) == (
        ProcessingStatus.FAILED,
        ProcessingReason.PROCESSING_FAILED,
    )
    # A failure that raised classifies as it is: the mark adds nothing to it.
    assert terminal_status(state, ModelTimeoutError("late")) == (
        ProcessingStatus.FAILED,
        ProcessingReason.TIMEOUT,
    )
    # A stop is no failure, whatever else the pass holds (ADR-0297 §4).
    state.stop()
    assert terminal_status(state, None) == (
        ProcessingStatus.INTERRUPTED,
        ProcessingReason.STOPPED,
    )


@pytest.mark.parametrize("failure", [None, asyncio.CancelledError(), AssistantError("x")])
def test_a_marked_pass_that_never_entered_the_controller_ends_with_the_stops_entry(
    failure: BaseException | None,
) -> None:
    """§4:5: appended at finalization, where ADR-0280 §5:4 appends ``interrupted``."""
    state = _admitted()
    state.stop()
    record = state.processing(_AT, failure)
    assert [(entry.stage, entry.due) for entry in record.stages] == [
        (ControllerStage.END, ControllerRule.STOPPED)
    ]
    assert (record.status, record.reason) == (
        ProcessingStatus.INTERRUPTED,
        ProcessingReason.STOPPED,
    )


@pytest.mark.parametrize(
    ("minted", "canonical"),
    [
        (_ID, True),
        (_ID.upper(), False),
        ("not-a-uuid", False),
        ("00000000-0000-1000-8000-000000000000", False),
        (None, False),
    ],
)
def test_an_activation_id_is_canonical_uuid4_text(minted: object, *, canonical: bool) -> None:
    assert canonical_activation_id(minted) is canonical


_TAKER = "7a1c2e3d-4b5f-4a6b-8c7d-9e0f1a2b3c4d"


@pytest.mark.parametrize("taken", ["absorbed_by", "handed_to"])
def test_a_taken_over_activation_freezes_naming_the_one_that_took_its_matter(taken: str) -> None:
    """ADR-0352 §5:2: absorbed (ADR-0349 §7:7) or its input taken (§7:21), in its freeze."""
    state = _admitted()
    assert state.stop()
    setattr(state, taken, _TAKER)

    record = state.processing(_AT, None)

    assert record.reason is ProcessingReason.STOPPED
    assert record.taken_over_by == _TAKER


def test_an_activation_a_person_stopped_freezes_naming_no_taker() -> None:
    """ADR-0352 §5:2, §6:5: only a hand-over's stop names one; a person's names none."""
    state = _admitted()
    assert state.stop()

    record = state.processing(_AT, None)

    assert record.reason is ProcessingReason.STOPPED
    assert record.taken_over_by is None


# --- an episode's score while its work stands at none (ADR-0434 §3) --

_OWNERS_LINE = ChannelIdentity(channel_type="telegram", instance_id="owner-line")
_EVENT = ChannelIdentity(channel_type="informational_event", instance_id="thermostat")
#: The owner's identified sender standing at none: a link lowered to none (ADR-0417 §5:5).
_OWNER_AT_NONE = InputSender(person=OWNER_PERSON_ID, level=Sureness.NONE)
_OWNER_ALONE = Viewers.named((OWNER_PERSON_ID,))
#: What an earlier write stored: the owner at normal for the owner alone, and the hub's.
_STORED = Score.of(
    HUB_STAMP,
    Stamp(speaker=OWNER_PERSON_ID, viewers=_OWNER_ALONE, sureness=Sureness.NORMAL),
)
#: What a write at none builds: the owner's stamp held as Unknown at its viewers.
_BUILT_AT_NONE = Score.of(HUB_STAMP, Stamp(speaker=UNKNOWN, viewers=_OWNER_ALONE))


def _line_work(sender: InputSender) -> ActivationState:
    """A work on the owner's line, its one message sent by ``sender``."""
    message = RecordedInputMessage(
        text="book it", sent_at=_AT, sender=sender, score=said_score(OWNERS_SAY, LOWERS_NOTHING)
    )
    return admit_channel(
        ChannelInput(target=_OWNERS_LINE, payload=TextChannelPayload(text="book it")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        messages=(message,),
    )


def _joined_by(sender: InputSender) -> JoinedInput:
    """An input from ``sender`` joining a work, its messages as admission stamps them."""
    (message,) = _line_work(sender).trigger.messages
    return JoinedInput(
        joined_at=_AT + timedelta(seconds=5),
        channel=_OWNERS_LINE,
        messages=(message,),
        score=message.score,
    )


_AN_ENTITY_ALONE = Viewers.named(("entity:provider",))
#: What an earlier write stored, the owner at two surenesses: at normal for the owner alone
#: and at weak for anyone, beside the hub's.
_STORED_TWICE = Score.of(
    HUB_STAMP,
    Stamp(speaker=OWNER_PERSON_ID, viewers=_OWNER_ALONE, sureness=Sureness.NORMAL),
    Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.WEAK),
)


@pytest.mark.parametrize(
    ("viewers", "kept_at"),
    [
        (Viewers.anyone(), Viewers.anyone()),
        (_OWNER_ALONE, _OWNER_ALONE),
        (_AN_ENTITY_ALONE, Viewers.named(("entity:provider", OWNER_PERSON_ID))),
    ],
    ids=["anyone", "the-owner-alone", "an-entity-alone"],
)
def test_a_work_falling_to_none_takes_no_person_out_at_its_writes_own_privacy(
    viewers: Viewers, kept_at: Viewers
) -> None:
    """The coordinator's rulings on PR #4021 (issuecomment-7496784198), reading 94: the
    owner's work writes its episode with the owner's stamps, then an input whose identified
    sender stands at none joins it (``joined`` in ``work_facts``), so its state holds none
    (ADR-0395 §5:1's fold, never a union of stamps). A write from then is built whole, as
    every write is, and holds besides, for each person the last write's score holds, one
    stamp of that person at their lowest sureness in it with the write's own privacy as
    viewers, the person added where ADR-0417 §4:3 forces it. So no person is taken out and
    the home is not moved toward the shared things (ADR-0431 §2:4), and the privacy is the
    one the build gives that write: the stored stamps' own viewers are not kept."""
    state = _line_work(OWNER_SENDER)
    assert not state.episode_at_none()
    assert state.episode_score(_STORED_TWICE) == _STORED_TWICE

    state.take_inputs([_joined_by(_OWNER_AT_NONE)], merged=["act-0"])

    assert state.said_now()[1] is Sureness.NONE
    assert state.episode_at_none()
    built = Score.of(HUB_STAMP, Stamp(speaker=UNKNOWN, viewers=viewers))
    held = state.episode_score(built)
    kept = Stamp(speaker=OWNER_PERSON_ID, viewers=kept_at, sureness=Sureness.WEAK)
    assert held == Score.of(*built.stamps, kept)
    assert holders_of(held) == {HUB_ENTITY_ID, UNKNOWN, OWNER_PERSON_ID}
    assert lowest_sureness(held, OWNER_PERSON_ID) is Sureness.WEAK
    assert derived_home(held) == RecordHome.owners()
    assert privacy_of(held) == privacy_of(built) == viewers
    # The stored owner's stamp at normal for the owner alone is not kept whole.
    stored = Stamp(speaker=OWNER_PERSON_ID, viewers=_OWNER_ALONE, sureness=Sureness.NORMAL)
    assert stored not in held.stamps
    # A later write at none keeps the person again, from the score the last write held.
    again = state.episode_score(built)
    assert OWNER_PERSON_ID in holders_of(again)
    assert lowest_sureness(again, OWNER_PERSON_ID) is Sureness.WEAK


def test_a_work_not_at_none_scores_each_write_as_built() -> None:
    """Not at none, each write's score is the one it builds, as before: the freezing write
    scores the episode at the mark where the open writes scored it at its home's people
    (ADR-0393 §4:4, §4:3), so no earlier write's is taken in."""
    state = _line_work(OWNER_SENDER)
    wider = Score.of(
        HUB_STAMP,
        Stamp(speaker=OWNER_PERSON_ID, viewers=Viewers.anyone(), sureness=Sureness.NORMAL),
    )
    assert state.episode_score(_STORED) == _STORED
    assert not state.episode_at_none()
    assert state.episode_score(wider) == wider


def test_a_work_at_none_from_its_start_stores_exactly_each_write_it_builds() -> None:
    """The coordinator's rulings on PR #4021 (issuecomment-7496784198), reading 94: a work
    at none from its start (a stranger's) stands at none and holds no person, so each of
    its writes is exactly the one it builds, a later wider one included: its freeze widens
    to the mark as built, the open writes' narrower viewers not kept."""
    state = _line_work(_OWNER_AT_NONE)
    assert state.episode_at_none()
    assert state.episode_score(_BUILT_AT_NONE) == _BUILT_AT_NONE
    wider = Score.of(HUB_STAMP, Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))
    assert state.episode_score(wider) == wider


def test_a_work_holding_lowers_nothing_does_not_stand_at_none() -> None:
    """ADR-0434 §3:2: a work that is the hub's alone, whose
    state holds ``LOWERS_NOTHING``, is not at none, so its writes are built whole. Its
    state holds it where its input adds no one and no facts are recorded (the fold takes a
    recorded sureness in, ``folded`` in ``orchestration/said.py``)."""
    state = admit_channel(
        ChannelInput(target=_EVENT, payload=TextChannelPayload(text="the boiler is on")),
        None,
        clock=lambda: _AT,
        id_factory=lambda: _ID,
        said=(ADDS_NO_ONE, LOWERS_NOTHING),
    )
    state.started_facts = None
    assert state.said_now() == (ADDS_NO_ONE, LOWERS_NOTHING)
    assert not state.episode_at_none()
    assert state.episode_score(_STORED) == _STORED
    assert state.episode_score(_BUILT_AT_NONE) == _BUILT_AT_NONE
