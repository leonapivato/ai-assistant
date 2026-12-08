"""ADR-0394 §3:2, §4:3 and §4:6 at the type: each run's shown, the re-run and its rule.

The fields alone, as ADR-0394 §10's first item builds them: ``shown`` on
:class:`ActivationUnderstanding`, :class:`PlanningRound` and :class:`ActivationDigest`;
``rerun`` on :class:`EpisodeProcessingRecord`, an :class:`ActivationRerun`;
``ControllerRule.rerun_due``. Each is absent by default and round-trips; the extension
rule admits ``rerun`` taking a value once and never changing (ADR-0286 §3:3, as §8 adds to
it) and never changes a shown once written; the one place every set a stored record
carries is read from gives each shown (ADR-0393 §2:3); and the full view projects the
re-run and which versions it replaced (ADR-0358 §10:3).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.episode_encoding import episode_extends, project_episode
from ai_assistant.core.types import (
    ENDING_CONTROLLER_RULES,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationDigest,
    ActivationRecall,
    ActivationRerun,
    ActivationUnderstanding,
    BeliefBand,
    ChannelContext,
    ChannelIdentity,
    ControllerRule,
    ControllerStage,
    DigestOutcome,
    EpisodeProcessingRecord,
    EpisodeProjection,
    EpisodicMemory,
    MemoryKind,
    MemorySource,
    PeopleSet,
    Placement,
    PlacementSetter,
    PlanningRound,
    ProcessingReason,
    ProcessingStatus,
    ProjectedRecall,
    Provenance,
    RecallCue,
    RecalledItem,
    RecallOutcome,
    RecallProvenance,
    RecordedChannelTrigger,
    RecordedTextInput,
    RecordHome,
    ShownRecord,
    ShownRecordKind,
    StageEntry,
    StageOutcome,
    UnderstandingProducer,
    WholeTextReply,
    people_set_may_be_written,
    reach_score,
    record_people_sets,
    said_score,
)
from ai_assistant.testing.parties import OWNERS_WORDS
from ai_assistant.testing.scores import OWNERS_SAY, OWNERS_STAMPS, message_score

if TYPE_CHECKING:
    from collections.abc import Callable

_AT: Final = datetime(2026, 11, 29, 9, 0, tzinfo=UTC)
_ANYONE: Final = PeopleSet.anyone()
_OWNER: Final = PeopleSet.owner()
_NO_ONE: Final = PeopleSet.no_one()
_SAM: Final = PeopleSet.named(people=("person:sam",))
_CHAT: Final = ChannelIdentity(channel_type="conversation", instance_id="chat-1")


def _at(seconds: int) -> datetime:
    return _AT + timedelta(seconds=seconds)


def _scored(fields: dict[str, Any]) -> dict[str, Any]:
    """A run's fields with its score: the one given, or the one its ``shown`` converts to.

    From ADR-0417's format step a run stores its score and derives its shown (§9:1,
    §9:2): :func:`reach_score` of the shown a case names, anyone's where it names none.
    """
    if "score" in fields:
        return fields
    shown = fields.pop("shown", None)
    return {**fields, "score": reach_score(shown)}


def _version(version: int, seconds: int, **fields: Any) -> ActivationUnderstanding:
    return ActivationUnderstanding.model_validate(
        {
            "version": version,
            "recorded_at": _at(seconds),
            "producer": UnderstandingProducer.INTERPRETATION,
            "meaning": f"meaning {version}",
            **_scored(fields),
        }
    )


def _round(round_id: str, seconds: int, **fields: Any) -> PlanningRound:
    return PlanningRound.model_validate(
        {"id": round_id, "recorded_at": _at(seconds), "notes": "looking", **_scored(fields)}
    )


def _digest(seconds: int, **fields: Any) -> ActivationDigest:
    return ActivationDigest.model_validate(
        {
            "question": "What is free?",
            "outcome": DigestOutcome.ANSWERED,
            "recorded_at": _at(seconds),
            **_scored(fields),
        }
    )


def _recall(id_: str) -> ActivationRecall:
    return ActivationRecall(
        outcome=RecallOutcome.FOUND,
        cues=(RecallCue.ACTIVATION_INPUT,),
        items=(
            RecalledItem(
                kind=MemoryKind.MEMORY,
                id=id_,
                excerpt="the words the run kept",
                provenance=RecallProvenance.USER,
                standing=BeliefBand.ASSERTED,
                rests_on_recorded_external_content=False,
                found_by=(RecallCue.ACTIVATION_INPUT,),
                score=OWNERS_STAMPS,
            ),
        ),
    )


def _processing(**fields: Any) -> EpisodeProcessingRecord:
    return EpisodeProcessingRecord.model_validate(
        {
            "activation_id": "act-1",
            "started_at": _AT,
            "trigger": RecordedChannelTrigger(
                target=_CHAT,
                channel=_CHAT,
                payload=RecordedTextInput(text="book the dentist"),
                context=ChannelContext(),
                reply=WholeTextReply(),
                parties=OWNERS_WORDS,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
            # ADR-0418 §5:4: required, the owner's own words.
            "requesters": (OWNER_PERSON_ID,),
            **fields,
        }
    )


def _frozen(**fields: Any) -> EpisodeProcessingRecord:
    end = StageEntry(
        stage=ControllerStage.END,
        due=ControllerRule.NOTHING_DUE,
        started_at=_at(30),
        ended_at=_at(30),
        outcome=StageOutcome.DONE,
    )
    return _processing(
        status=ProcessingStatus.COMPLETED,
        reason=ProcessingReason.RETURNED,
        ended_at=_at(30),
        stages=(end,),
        **fields,
    )


def _episode(processing: EpisodeProcessingRecord) -> EpisodicMemory:
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(),
            placement=Placement(reach=_OWNER, set_by=PlacementSetter.DERIVED, set_at=_AT),
            say=OWNERS_SAY,
            level=LOWERS_NOTHING,
        ),
        id="activation:act-1",
        content="",
        provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.5, last_updated=_AT),
        occurred_at=_AT,
        processing_record=processing,
    )


# --- §3:2: each run's shown -----------------------------------------------------------


type _Run = ActivationUnderstanding | PlanningRound | ActivationDigest


def _understanding_run(**fields: Any) -> _Run:
    return _version(1, 1, **fields)


def _round_run(**fields: Any) -> _Run:
    return _round("r1", 2, **fields)


def _digest_run(**fields: Any) -> _Run:
    return _digest(3, **fields)


_RUNS: Final[dict[str, Callable[..., _Run]]] = {
    "understanding": _understanding_run,
    "round": _round_run,
    "digest": _digest_run,
}


@pytest.mark.parametrize("run", list(_RUNS))
def test_a_runs_shown_is_anyone_by_default(run: str) -> None:
    """ADR-0417 §9:2: a run's shown is its score's reach, anyone where its viewers are,
    never none (as ADR-0431 §3:1 has a label)."""
    assert _RUNS[run]().shown == _ANYONE


@pytest.mark.parametrize("run", list(_RUNS))
@pytest.mark.parametrize("shown", [_ANYONE, _OWNER, _NO_ONE], ids=["anyone", "owner", "no-one"])
def test_a_runs_shown_round_trips(run: str, shown: PeopleSet) -> None:
    """From ADR-0417's format step the run stores its score and derives its shown (§9:2),
    never serialized: its score's reach, anyone included."""
    made = _RUNS[run](shown=shown)
    assert type(made).model_validate_json(made.model_dump_json()) == made
    assert "shown" not in made.model_dump(mode="json")
    assert made.shown == shown


@pytest.mark.parametrize("run", list(_RUNS))
def test_a_run_written_before_the_field_validates_unchanged(run: str) -> None:
    """§3:3: nothing is written before the deploy it names, so a run stored without the
    field reads back with a shown of anyone, its score's."""
    stored = _RUNS[run]().model_dump(mode="json")
    # From ADR-0417's format step no shown is stored (§9:1): it is derived (§9:2).
    assert "shown" not in stored
    assert type(_RUNS[run]()).model_validate(stored).shown == _ANYONE


# --- §4:6: the re-run on the processing record ---------------------------------------


def test_a_record_carries_no_rerun_by_default() -> None:
    assert _processing().rerun is None
    stored = _processing().model_dump(mode="json")
    del stored["rerun"]
    assert EpisodeProcessingRecord.model_validate(stored).rerun is None


def test_a_rerun_is_the_second_passs_recall_and_the_versions_it_replaced() -> None:
    """§4:6: that run, beside ``recall``, which keeps the first pass's; and how many
    versions the work had recorded when it re-ran."""
    record = _processing(
        understanding=(_version(1, 1),),
        recall=_recall("mem-first"),
        rerun=ActivationRerun(recall=_recall("mem-second"), replaced=1),
    )
    assert record.recall == _recall("mem-first")
    assert record.rerun == ActivationRerun(recall=_recall("mem-second"), replaced=1)
    assert EpisodeProcessingRecord.model_validate_json(record.model_dump_json()) == record


def test_a_rerun_counts_the_versions_its_record_elided() -> None:
    """§4:6, ADR-0276 §7:4: elided ones counted."""
    record = _processing(
        understanding=(_version(1, 1), _version(4, 4)),
        understanding_elided=2,
        rerun=ActivationRerun(recall=_recall("mem"), replaced=4),
    )
    assert record.rerun is not None
    assert record.rerun.replaced == 4


@pytest.mark.parametrize("replaced", [0, -1])
def test_a_rerun_replaces_at_least_one_version(replaced: int) -> None:
    """§4:3: it answers only once the first pass's understanding is recorded."""
    with pytest.raises(ValidationError):
        ActivationRerun(recall=_recall("mem"), replaced=replaced)


def test_a_rerun_replacing_more_than_was_recorded_is_refused() -> None:
    with pytest.raises(ValidationError, match="only versions the work recorded"):
        _processing(
            understanding=(_version(1, 1),),
            understanding_elided=1,
            rerun=ActivationRerun(recall=_recall("mem"), replaced=3),
        )
    with pytest.raises(ValidationError, match="only versions the work recorded"):
        _processing(rerun=ActivationRerun(recall=_recall("mem"), replaced=1))


# --- §4:3: the rule's member ----------------------------------------------------------


def test_the_rerun_rule_is_a_member_that_makes_a_stage_due() -> None:
    assert ControllerRule("rerun_due") is ControllerRule.RERUN_DUE
    assert ControllerRule.RERUN_DUE not in ENDING_CONTROLLER_RULES
    entry = StageEntry(
        stage=ControllerStage.RECALL,
        due=ControllerRule.RERUN_DUE,
        started_at=_AT,
        ended_at=_AT,
        outcome=StageOutcome.DONE,
    )
    assert StageEntry.model_validate_json(entry.model_dump_json()) == entry


# --- ADR-0286 §3:3, as ADR-0394 §8 adds to it: the extension rule ---------------------


def _open(**fields: Any) -> EpisodicMemory:
    return _episode(_processing(understanding=(_version(1, 1), _version(2, 3)), **fields))


def test_a_rerun_takes_a_value_once() -> None:
    unset = _open()
    rerun = _open(rerun=ActivationRerun(recall=_recall("mem"), replaced=1))
    assert episode_extends(unset, rerun)


def test_a_rerun_once_set_is_never_changed() -> None:
    first = _open(rerun=ActivationRerun(recall=_recall("mem"), replaced=1))
    for changed in (
        ActivationRerun(recall=_recall("mem-other"), replaced=1),
        ActivationRerun(recall=_recall("mem"), replaced=2),
    ):
        assert not episode_extends(first, _open(rerun=changed))


def test_a_rerun_once_set_is_never_unset() -> None:
    first = _open(rerun=ActivationRerun(recall=_recall("mem"), replaced=1))
    assert not episode_extends(first, _open())


def test_a_rerun_set_keeps_its_value_as_the_record_is_extended() -> None:
    rerun = ActivationRerun(recall=_recall("mem"), replaced=1)
    first = _open(rerun=rerun)
    later = _episode(
        _processing(understanding=(_version(1, 1), _version(2, 3), _version(3, 5)), rerun=rerun)
    )
    assert episode_extends(first, later)


@pytest.mark.parametrize("run", ["understanding", "rounds", "digests"])
def test_a_shown_is_written_on_the_run_an_extension_appends(run: str) -> None:
    held = {
        "understanding": (_version(1, 1),),
        "rounds": (_round("r1", 2),),
        "digests": (_digest(3),),
    }
    appended = {
        "understanding": (*held["understanding"], _version(2, 4, shown=_OWNER)),
        "rounds": (*held["rounds"], _round("r2", 5, follows="r1", shown=_OWNER)),
        "digests": (*held["digests"], _digest(6, shown=_OWNER)),
    }
    before = _episode(_processing(**held))
    after = _episode(_processing(**{**held, run: appended[run]}))
    assert episode_extends(before, after)


@pytest.mark.parametrize("run", ["understanding", "rounds", "digests"])
@pytest.mark.parametrize(
    ("was", "becomes"),
    [
        pytest.param(_OWNER, _ANYONE, id="widened"),
        pytest.param(_OWNER, None, id="dropped"),
        pytest.param(_ANYONE, _OWNER, id="narrowed"),
        pytest.param(None, _OWNER, id="set-on-a-stored-run"),
    ],
)
def test_a_shown_on_a_stored_run_is_never_changed(
    run: str, was: PeopleSet | None, becomes: PeopleSet | None
) -> None:
    """A run is never edited, so a shown once written is never widened or dropped
    (ADR-0393 §5:5's rule, applied as the extension rule holds every stored entry)."""

    def holding(shown: PeopleSet | None) -> EpisodicMemory:
        runs = {
            "understanding": (_version(1, 1, shown=shown if run == "understanding" else None),),
            "rounds": (_round("r1", 2, shown=shown if run == "rounds" else None),),
            "digests": (_digest(3, shown=shown if run == "digests" else None),),
        }
        return _episode(_processing(**runs))

    assert not episode_extends(holding(was), holding(becomes))


# --- ADR-0393 §2:3: every set a stored record carries ---------------------------------


def test_every_runs_shown_is_read_for_a_writer() -> None:
    episode = _episode(
        _processing(
            understanding=(_version(1, 1, shown=_ANYONE), _version(2, 4)),
            rounds=(_round("r1", 2, shown=_OWNER),),
            digests=(_digest(3, shown=_SAM),),
        )
    )
    # Its score, its trigger's label and its floor, then each run's shown: the versions',
    # the rounds', the digests'. From ADR-0417's format step every run's shown is derived
    # from its score, anyone included, one for each run (§9:2), and the trigger, recorded
    # with no label, derives the label and the floor anyone (ADR-0431 §3:1, §3:2).
    assert record_people_sets(episode) == (
        _OWNER,
        _ANYONE,
        _ANYONE,
        _ANYONE,
        _ANYONE,
        _OWNER,
        _SAM,
    )
    # ADR-0429 §5:2: from PN a set naming another person is one a write may carry.
    assert all(people_set_may_be_written(one) for one in record_people_sets(episode))


# --- ADR-0358 §10:3: the full view ----------------------------------------------------


def _reran(**fields: Any) -> EpisodicMemory:
    return _episode(
        _frozen(
            understanding=(_version(1, 1), _version(2, 4), _version(3, 8)),
            recall=_recall("mem-first"),
            rerun=ActivationRerun(recall=_recall("mem-rerun"), replaced=2),
            **fields,
        )
    )


def test_the_full_view_projects_the_rerun_and_the_versions_it_replaced() -> None:
    projection = project_episode(_reran(), excerpt_chars=50, owner_records=True, full_view=True)
    assert projection.rerun == ProjectedRecall(
        outcome=RecallOutcome.FOUND,
        found=(ShownRecord(kind=ShownRecordKind.MEMORY, id="mem-rerun", score=OWNERS_STAMPS),),
    )
    assert [(one.version, one.replaced) for one in projection.understood] == [
        (1, True),
        (2, True),
        (3, False),
    ]
    # The first pass's recall is kept as it was.
    assert [run.found for run in projection.recalled] == [
        (ShownRecord(kind=ShownRecordKind.MEMORY, id="mem-first", score=OWNERS_STAMPS),)
    ]


def test_the_full_view_reads_a_replaced_version_by_its_place_among_every_one_recorded() -> None:
    """ADR-0276 §7:4: the record keeps the first version and the latest after what it
    elided, so a held version's place counts the elided ones, never its number."""
    record = _episode(
        _frozen(
            understanding=(_version(1, 1), _version(9, 5), _version(7, 8)),
            understanding_elided=2,
            rerun=ActivationRerun(recall=_recall("mem-rerun"), replaced=4),
        )
    )
    projection = project_episode(record, excerpt_chars=50, owner_records=True, full_view=True)
    # Places 0, 3 and 4 among the five recorded: the first four were replaced.
    assert [one.replaced for one in projection.understood] == [True, True, False]


def test_a_work_that_did_not_rerun_projects_none_and_replaces_nothing() -> None:
    record = _episode(_frozen(understanding=(_version(1, 1), _version(2, 4))))
    projection = project_episode(record, excerpt_chars=50, owner_records=True, full_view=True)
    assert projection.rerun is None
    assert not any(one.replaced for one in projection.understood)


@pytest.mark.parametrize(
    ("full_view", "owner_records"), [(False, True), (True, False), (False, False)]
)
def test_only_the_full_view_under_its_audience_carries_the_rerun(
    *, full_view: bool, owner_records: bool
) -> None:
    projection = project_episode(
        _reran(), excerpt_chars=50, owner_records=owner_records, full_view=full_view
    )
    assert projection.rerun is None
    assert projection.understood == ()


def test_a_projection_outside_the_full_view_refuses_a_rerun() -> None:
    with pytest.raises(ValidationError, match="only the full view"):
        EpisodeProjection(
            occurred_at=_AT,
            rerun=ProjectedRecall(outcome=RecallOutcome.NOTHING_FOUND),
        )
