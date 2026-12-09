"""CLI episode inspection preserves exact records and discards incomplete reads."""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import UTC, datetime, timedelta
from io import StringIO
from typing import TYPE_CHECKING, Literal, get_args

import pytest
from rich.console import Console
from typer.testing import CliRunner

from ai_assistant.core.config import Settings
from ai_assistant.core.errors import StaleEpisodeReadError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    UNKNOWN,
    ActivationRecall,
    ActivationUnderstanding,
    BeliefBand,
    ChannelContext,
    ChannelIdentity,
    ControllerRule,
    ControllerStage,
    EpisodeChunk,
    EpisodeProcessingRecord,
    EpisodicMemory,
    MemoryKind,
    MemorySource,
    PeopleSet,
    Placement,
    PlacementSetter,
    ProcessingReason,
    ProcessingStatus,
    Provenance,
    RecallCue,
    RecalledItem,
    RecallOutcome,
    RecallProvenance,
    RecordedChannelTrigger,
    RecordedTextInput,
    RecordHome,
    StageEntry,
    StageOutcome,
    StoryMember,
    StoryMemberKind,
    UnclearPoint,
    UnderstandingOmission,
    UnderstandingProducer,
    UnderstandingReferent,
    reach_score,
    said_score,
)
from ai_assistant.interfaces import cli, episode_inspection
from ai_assistant.testing import FakeAssistantEngine, FakeMemoryStore
from ai_assistant.testing.activation import ended_pass
from ai_assistant.testing.parties import (
    UNIDENTIFIED_WORDS,
)
from ai_assistant.testing.scores import OWNERS_SAY, OWNERS_STAMPS, message_score, with_its_parts

if TYPE_CHECKING:
    from ai_assistant.core.protocols import AssistantEngine

_AT = datetime(2026, 9, 20, tzinfo=UTC)
_CHANNEL = ChannelIdentity(channel_type="informational_event", instance_id="source")
_CONTENT = ":smile: " + 'exact private material café 🍵\\" '


#: Whether a processed episode sent a response (ADR-0284 §4:1); ``None`` builds an
#: episode with no processing record at all.
_Response = Literal["none", "sent"]


def _record(
    record_id: str,
    *,
    response: _Response | None = None,
    understanding: tuple[ActivationUnderstanding, ...] = (),
    omitted: UnderstandingOmission | None = UnderstandingOmission.NOT_REACHED,
    elided: int = 0,
) -> EpisodicMemory:
    return with_its_parts(
        EpisodicMemory(
            score=message_score(
                home=RecordHome.owners(),
                placement=Placement(),
                say=OWNERS_SAY,
                level=LOWERS_NOTHING,
            ),
            id=record_id,
            content=_CONTENT * 100,
            outcome="Recorded response" if response == "sent" else None,
            occurred_at=_AT,
            provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.9, last_updated=_AT),
            processing_record=(
                None
                if response is None
                else EpisodeProcessingRecord(
                    requesters=(UNKNOWN,),
                    activation_id="activation",
                    started_at=_AT,
                    ended_at=_AT,
                    trigger=RecordedChannelTrigger(
                        target=_CHANNEL,
                        channel=_CHANNEL,
                        payload=RecordedTextInput(text=" exact input "),
                        context=ChannelContext(),
                        reply=None,
                        parties=UNIDENTIFIED_WORDS,
                        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                    ),
                    status=ProcessingStatus.COMPLETED,
                    reason=ProcessingReason.RETURNED,
                    understanding=understanding,
                    understanding_omitted=None if understanding else omitted,
                    understanding_elided=elided,
                    stages=ended_pass(_AT),
                )
            ),
        )
    )


@pytest.fixture
def output(monkeypatch: pytest.MonkeyPatch) -> StringIO:
    """Capture only the CLI renderer, with a narrow width to expose JSON wrapping."""
    buffer = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=buffer, force_terminal=False, width=40))
    return buffer


def _wire(monkeypatch: pytest.MonkeyPatch, engine: AssistantEngine) -> None:
    async def opened() -> AssistantEngine:
        return engine

    monkeypatch.setattr(cli, "load_settings", Settings)
    monkeypatch.setattr(cli, "configure_logging", lambda _settings: None)
    monkeypatch.setattr(cli, "_open_engine", opened)


def _engine(*records: EpisodicMemory) -> FakeAssistantEngine:
    engine = FakeAssistantEngine(max_payload_bytes=1024)
    engine.episode_memory = FakeMemoryStore(now=lambda: _AT)
    for record in records:
        asyncio.run(engine.episode_memory.add(record))
    return engine


@pytest.mark.parametrize("record_id", ["", " a ", "é", ":smile:"])
def test_json_detail_reassembles_exact_stored_record_without_wrapping(
    monkeypatch: pytest.MonkeyPatch, output: StringIO, record_id: str
) -> None:
    engine = _engine(_record(record_id, response="sent"))
    _wire(monkeypatch, engine)
    result = CliRunner().invoke(cli.app, ["episode", record_id, "--json"])
    assert result.exit_code == 0, result.exception
    rendered = output.getvalue().removesuffix("\n")
    first = asyncio.run(engine.episode_memory.episode_chunk(record_id))
    assert first is not None
    assert rendered == first.text
    assert hashlib.sha256(rendered.encode()).hexdigest() == first.version
    assert json.loads(rendered)["id"] == record_id
    calls = [args for method, args in engine.calls if method == "episode_chunk"]
    assert len(calls) > 1
    assert all(args["episode_id"] == record_id for args in calls)


@pytest.mark.parametrize(
    ("response", "label"),
    [
        (None, "unavailable"),
        ("none", "none"),
        ("sent", "sent"),
    ],
)
def test_human_detail_labels_whether_a_response_was_sent(
    monkeypatch: pytest.MonkeyPatch,
    output: StringIO,
    response: _Response | None,
    label: str,
) -> None:
    _wire(monkeypatch, _engine(_record(":smile:", response=response)))
    result = CliRunner().invoke(cli.app, ["episode", ":smile:"])
    assert result.exit_code == 0, result.exception
    rendered = " ".join(output.getvalue().split())
    assert 'Episode ":smile:"' in rendered
    assert f"Response: {label}" in rendered
    assert "does not report goal achievement or audio playback" in rendered
    assert "Retention expiry" in rendered
    assert "explicit forgetting" in rendered


def test_no_transcript_group_remains_and_episode_names_no_archive(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """ADR-0287 §3: the ``transcript`` group is removed, and ``episode`` names no archive.

    The group is asked for from both directions: the application registers no group of
    that name, and invoking it is the usage error an unknown command is. ``episode``'s
    help and the retention notice its detail renders each still distinguish retention
    expiry from explicit forgetting (ADR-0275 §11:6), with no archive in either.
    """
    runner = CliRunner()
    assert "transcript" not in {group.name for group in cli.app.registered_groups}
    assert runner.invoke(cli.app, ["transcript", "search", "lease"]).exit_code == 2

    help_text = " ".join(runner.invoke(cli.app, ["episode", "--help"]).output.split())
    assert "Retention expiry" in help_text
    assert "archive" not in help_text.lower()

    _wire(monkeypatch, _engine(_record("record", response="sent")))
    result = runner.invoke(cli.app, ["episode", "record"])
    assert result.exit_code == 0, result.exception
    rendered = " ".join(output.getvalue().split())
    assert "Retention expiry" in rendered
    assert "archive" not in rendered.lower()


def test_listing_relays_filters_and_displays_exact_id_and_next_cursor(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine = _engine(*(_record(f" row-{n}:smile: ", response="none") for n in range(10)))
    _wire(monkeypatch, engine)
    result = CliRunner().invoke(
        cli.app,
        [
            "episodes",
            "--channel-type",
            "informational_event",
            "--channel-instance",
            "source",
            "--status",
            "completed",
            "--limit",
            "5",
        ],
    )
    assert result.exit_code == 0, result.exception
    assert engine.calls[-1] == (
        "episodes",
        {"channel": _CHANNEL, "status": ProcessingStatus.COMPLETED, "cursor": None, "limit": 5},
    )
    assert 'Episode " row-9:smile: "' in output.getvalue()
    assert "Next cursor:" in output.getvalue()
    assert "exact private material" not in output.getvalue()


@pytest.mark.parametrize("response", ["none", "sent"])
def test_detail_label_reads_the_outcome(response: _Response) -> None:
    """ADR-0284 §4:3: the label is whether ``outcome`` holds a response, and nothing else.

    The record is rebuilt with each ``outcome`` whatever it was stored with, so the
    label can follow nothing but the text the activation sent.
    """
    stored = _record("record", response=response)
    for outcome, label in ((None, "none"), ("Sent text", "sent")):
        record = stored.model_copy(update={"outcome": outcome})
        buffer = StringIO()
        episode_inspection.render_detail(
            Console(file=buffer, force_terminal=False, width=200), record, stories=()
        )
        assert f"\nResponse: {label}\n" in buffer.getvalue()


def test_listing_rows_carry_no_response_line(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """ADR-0284 §4:1 leaves a summary no response fact, so a row states none (§4:3)."""
    engine = _engine(
        _record("replied", response="sent"),
        _record("silent", response="none"),
    )
    _wire(monkeypatch, engine)
    result = CliRunner().invoke(cli.app, ["episodes"])
    assert result.exit_code == 0, result.exception
    rendered = output.getvalue()
    assert 'Episode "replied"' in rendered
    assert 'Episode "silent"' in rendered
    assert "Response" not in rendered


@pytest.mark.parametrize(
    "arguments",
    [
        ["--limit", "0"],
        ["--limit", "101"],
        ["--channel-type", "conversation"],
        ["--channel-instance", "source"],
        ["--cursor", "bad"],
        ["--status", "achieved"],
    ],
)
def test_invalid_listing_options_never_open_engine(
    monkeypatch: pytest.MonkeyPatch, arguments: list[str]
) -> None:
    opened = False

    async def forbidden() -> AssistantEngine:
        nonlocal opened
        opened = True
        return FakeAssistantEngine()

    monkeypatch.setattr(cli, "_open_engine", forbidden)
    result = CliRunner().invoke(cli.app, ["episodes", *arguments])
    assert result.exit_code == 2
    assert not opened


class _BrokenDetail(FakeAssistantEngine):
    def __init__(self, failure: str) -> None:
        super().__init__(max_payload_bytes=1024)
        self.failure = failure
        self.read_count = 0

    async def episode_chunk(
        self,
        episode_id: str,
        *,
        version: str | None = None,
        offset: int = 0,
        max_bytes: int = 65536,
    ) -> EpisodeChunk | None:
        self.read_count += 1
        if self.read_count == 2:
            if self.failure == "stale":
                raise StaleEpisodeReadError
            if self.failure == "missing":
                return None
        chunk = await super().episode_chunk(
            episode_id, version=version, offset=offset, max_bytes=max_bytes
        )
        assert chunk is not None
        if self.failure == "digest":
            return chunk.model_copy(update={"text": "x" + chunk.text[1:]})
        if self.failure == "schema":
            text = '{"id":"record","content":"exact private material"}'
            return EpisodeChunk(
                episode_id=episode_id,
                version=hashlib.sha256(text.encode()).hexdigest(),
                offset=0,
                text=text,
                next_offset=None,
                total_bytes=len(text),
            )
        return chunk


@pytest.mark.parametrize("failure", ["stale", "missing", "digest", "schema"])
@pytest.mark.parametrize("as_json", [False, True])
def test_failed_reassembly_never_prints_partial_content(
    monkeypatch: pytest.MonkeyPatch, output: StringIO, failure: str, as_json: bool
) -> None:
    engine = _BrokenDetail(failure)
    engine.episode_memory = FakeMemoryStore(now=lambda: _AT)
    asyncio.run(engine.episode_memory.add(_record("record")))
    _wire(monkeypatch, engine)
    result = CliRunner().invoke(cli.app, ["episode", "record", *(["--json"] if as_json else [])])
    assert result.exit_code != 0
    assert "exact private material" not in output.getvalue()
    assert output.getvalue()


# --- the retained understanding (ADR-0276 §7) ---------------------------------

#: Referent fields ADR-0276 §7 leaves to ``--json``: each is distinctive, so its
#: absence from the human section is a check rather than a coincidence.
_REFERENT_ID = "referent-id-f00d"
_REFERENT_SOURCE = "referent-source-beef"
_REFERENT_EXCERPT = "referent-excerpt-cafe"


def _referent(kind: str) -> UnderstandingReferent:
    return UnderstandingReferent.model_validate(
        {
            "kind": kind,
            "id": None if kind == "input" else f"{_REFERENT_ID}-{kind}",
            "source": None if kind == "input" else f"{_REFERENT_SOURCE}-{kind}",
            "excerpt": f"{_REFERENT_EXCERPT}-{kind}",
            # ADR-0417 §6:2: a referent naming a stored record carries its score as read,
            # a running work's the score of the inputs it holds, and a channel item holding
            # a text that text's.
            **(
                {"score": OWNERS_STAMPS}
                if kind in {"episode", "memory", "story", "running", "channel_item"}
                else {}
            ),
        }
    )


def _version(number: int, **fields: object) -> ActivationUnderstanding:
    """One recorded version, with no ground (ADR-0353 §9:5)."""
    return ActivationUnderstanding.model_validate(
        {
            "version": number,
            "recorded_at": _AT,
            "producer": UnderstandingProducer.INTERPRETATION,
            "meaning": "compare the two quotes",
            # ADR-0417 §6: a run stores its score; a version written while ADR-0393 §4:4
            # held recorded no shown, which reads anyone.
            "score": reach_score(None),
            **fields,
        }
    )


def _understanding_section(record: EpisodicMemory) -> list[str]:
    """The human detail's understanding lines, between the recall lines and retention."""
    buffer = StringIO()
    episode_inspection.render_detail(
        Console(file=buffer, force_terminal=False, width=200), record, stories=()
    )
    lines = buffer.getvalue().splitlines()
    start = next(n for n, line in enumerate(lines) if line.startswith("Understanding"))
    end = next(n for n, line in enumerate(lines) if line.startswith("Retention expiry"))
    return lines[start:end]


#: Every member of each closed enum, spelled out so that a member added to the enum
#: fails the coverage tests below until its rendering is looked at (ADR-0276 §2).
_OMISSIONS = ("no_text", "failed", "not_reached")
#: ADR-0281 §7 adds ``memory``; the detail prints each kind's value as it is, so it
#: renders with no table entry of its own.
#: ADR-0304 §8 adds ``story``, rendered the same way, and ADR-0353 §10:1 ``running``.
_REFERENT_KINDS = ("input", "channel_item", "episode", "memory", "story", "running")


def test_rendering_tables_cover_every_member_of_each_closed_enum() -> None:
    assert {member.value for member in UnderstandingOmission} == set(_OMISSIONS)
    assert {member.value for member in UnderstandingProducer} == {"interpretation"}
    kind = UnderstandingReferent.model_fields["kind"].annotation
    assert set(get_args(kind)) == set(_REFERENT_KINDS)


def test_json_detail_carries_every_retained_version_complete(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    versions = (
        _version(
            1,
            meaning_referents=(_referent("episode"),),
            unclear=(UnclearPoint(gap="which quote", readings=("the first", "the second")),),
        ),
        _version(4, meaning_referents=(_referent("channel_item"), _referent("input"))),
    )
    record = _record("record", response="none", understanding=versions, elided=2)
    engine = _engine(record)
    _wire(monkeypatch, engine)
    result = CliRunner().invoke(cli.app, ["episode", "record", "--json"])
    assert result.exit_code == 0, result.exception
    rendered = output.getvalue().removesuffix("\n")
    first = asyncio.run(engine.episode_memory.episode_chunk("record"))
    assert first is not None
    assert rendered == first.text
    assert EpisodicMemory.model_validate_json(rendered).processing_record == (
        record.processing_record
    )
    processing = json.loads(rendered)["processing_record"]
    assert processing["understanding"] == [v.model_dump(mode="json") for v in versions]
    assert processing["understanding_elided"] == 2
    assert processing["understanding_omitted"] is None


@pytest.mark.parametrize("omission", _OMISSIONS)
def test_human_detail_names_every_omission_value(omission: str) -> None:
    record = _record(
        "record",
        response="none",
        omitted=UnderstandingOmission(omission),
    )
    assert _understanding_section(record) == [f"Understanding: not recorded ({omission})"]


def test_human_detail_without_processing_record_labels_understanding_unavailable() -> None:
    assert _understanding_section(_record("record")) == ["Understanding: unavailable"]


def test_human_detail_shows_a_versions_meaning_and_no_ground() -> None:
    """ADR-0353 §9:5, §12: the record carries no ground, so the detail shows none."""
    version = _version(1, meaning_referents=(_referent("episode"),))
    section = _understanding_section(_record("record", response="none", understanding=(version,)))
    assert section == [
        "Understanding v1 (interpretation)",
        '  Meaning: "compare the two quotes"',
        "  Cites referent kinds: episode",
        "  Relayed: no",
    ]


def test_human_detail_shows_a_versions_unclear_points_matter_links_continues_and_mark() -> None:
    """ADR-0353 §14:9: each unclear point with its readings, its matter links (#2755), the
    activations in ``continues`` and its relay mark, in that order after the meaning."""
    version = _version(
        2,
        unclear=(
            UnclearPoint(gap="which quote", readings=("the plumber's", "the roofer's")),
            UnclearPoint(gap="by when", readings=("Friday",)),
        ),
        story_links=(
            StoryMember(kind=StoryMemberKind.STORY, id="story:kitchen"),
            StoryMember(kind=StoryMemberKind.ACTIVATION, id="act-earlier"),
        ),
        continues=("act-running",),
        relayed=True,
    )
    section = _understanding_section(_record("record", response="none", understanding=(version,)))
    assert section == [
        "Understanding v2 (interpretation)",
        '  Meaning: "compare the two quotes"',
        '  Unclear: "which quote"',
        '    Reading: "the plumber\'s"',
        '    Reading: "the roofer\'s"',
        '  Unclear: "by when"',
        '    Reading: "Friday"',
        '  Belongs to story "story:kitchen"',
        '  Belongs to activation "act-earlier"',
        '  Continues activation "act-running"',
        "  Relayed: yes",
    ]


def test_human_detail_names_the_elided_count_before_the_retained_versions() -> None:
    record = _record(
        "record",
        response="none",
        understanding=(_version(1), _version(9, meaning="the latest reading")),
        elided=7,
    )
    assert _understanding_section(record) == [
        "Understanding versions elided: 7",
        "Understanding v1 (interpretation)",
        '  Meaning: "compare the two quotes"',
        "  Relayed: no",
        "Understanding v9 (interpretation)",
        '  Meaning: "the latest reading"',
        "  Relayed: no",
    ]


def test_human_detail_renders_a_full_version_and_no_referent_detail() -> None:
    """Its meaning, quoted and escaped, and each cited referent's kind; no referent's id,
    source or excerpt (ADR-0353 §14:9)."""
    version = _version(
        3,
        meaning="compare [bold]both[/bold] :smile: quotes\nUnderstanding v9 (forged)",
        meaning_referents=tuple(_referent(kind) for kind in _REFERENT_KINDS),
        unclear=(UnclearPoint(gap="which currency\nRelayed: yes", readings=("[bold]euros",)),),
    )
    section = _understanding_section(_record("record", response="none", understanding=(version,)))
    assert section == [
        "Understanding v3 (interpretation)",
        '  Meaning: "compare [bold]both[/bold] :smile: quotes\\nUnderstanding v9 (forged)"',
        "  Cites referent kinds: " + ", ".join(_REFERENT_KINDS),
        '  Unclear: "which currency\\nRelayed: yes"',
        '    Reading: "[bold]euros"',
        "  Relayed: no",
    ]
    joined = "\n".join(section)
    for withheld in (_REFERENT_ID, _REFERENT_SOURCE, _REFERENT_EXCERPT):
        assert withheld not in joined


def test_cli_human_detail_carries_the_understanding_section(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    record = _record("record", response="sent", understanding=(_version(1),))
    _wire(monkeypatch, _engine(record))
    result = CliRunner().invoke(cli.app, ["episode", "record"])
    assert result.exit_code == 0, result.exception
    rendered = " ".join(output.getvalue().split())
    assert (
        "audio playback. Recall: none recorded Recall (second run): none recorded "
        "Understanding v1 (interpretation) "
        'Meaning: "compare the two quotes" Relayed: no Retention expiry'
    ) in rendered


def _stage_section(record: EpisodicMemory) -> list[str]:
    """The human detail's stage lines, after the work's facts and before the disclaimer."""
    buffer = StringIO()
    episode_inspection.render_detail(
        Console(file=buffer, force_terminal=False, width=200), record, stories=()
    )
    lines = buffer.getvalue().splitlines()
    start = next(n for n, line in enumerate(lines) if line.startswith("Stages"))
    end = lines.index("Processing status does not report goal achievement or audio playback.")
    return lines[start:end]


def _staged(record: EpisodicMemory, **fields: object) -> EpisodicMemory:
    """The record with its processing record's stage fields replaced, and revalidated."""
    assert record.processing_record is not None
    processing = EpisodeProcessingRecord.model_validate(
        {**record.processing_record.model_dump(), **fields}
    )
    return with_its_parts(record.model_copy(update={"processing_record": processing}))


def _stage(
    stage: ControllerStage,
    due: ControllerRule,
    outcome: StageOutcome,
    *,
    millis: int,
) -> StageEntry:
    return StageEntry(
        stage=stage,
        due=due,
        started_at=_AT,
        ended_at=_AT + timedelta(milliseconds=millis),
        outcome=outcome,
    )


def test_human_detail_shows_each_stage_entry_in_order() -> None:
    stages = (
        _stage(
            ControllerStage.UNDERSTANDING,
            ControllerRule.NOT_UNDERSTOOD,
            StageOutcome.TIMED_OUT,
            millis=1250,
        ),
        *ended_pass(_AT, ControllerRule.STAGE_TIMED_OUT),
    )
    record = _staged(_record("record", response="none"), stages=stages)
    assert _stage_section(record) == [
        "Stages:",
        "  understanding (due: not_understood): timed_out, 1.250s",
        "  end (due: stage_timed_out): done, 0.000s",
    ]


def test_human_detail_shows_the_elided_count_at_the_gap() -> None:
    kept = tuple(
        _stage(
            ControllerStage.UNDERSTANDING,
            ControllerRule.NOT_UNDERSTOOD,
            StageOutcome.DONE,
            millis=n,
        )
        for n in range(3)
    )
    record = _staged(
        _record("record", response="none"),
        stages=(*kept, *ended_pass(_AT, ControllerRule.STAGE_REPEATED)),
        stages_elided=7,
    )
    assert _stage_section(record) == [
        "Stages:",
        "  understanding (due: not_understood): done, 0.000s",
        "  understanding (due: not_understood): done, 0.001s",
        "  ... 7 elided",
        "  understanding (due: not_understood): done, 0.002s",
        "  end (due: stage_repeated): done, 0.000s",
    ]


def test_human_detail_labels_a_missing_stage_record() -> None:
    # ADR-0284 §5:5 requires every processing record's stages, a resume's included, so
    # a record with a processing record and no stages is no longer constructible.
    assert _stage_section(_record("record")) == ["Stages: unavailable"]


def _recall_section(record: EpisodicMemory) -> list[str]:
    """The human detail's recall lines, between the status disclaimer and understanding."""
    buffer = StringIO()
    episode_inspection.render_detail(
        Console(file=buffer, force_terminal=False, width=200), record, stories=()
    )
    lines = buffer.getvalue().splitlines()
    start = lines.index("Processing status does not report goal achievement or audio playback.")
    end = next(n for n, line in enumerate(lines) if line.startswith("Understanding"))
    return lines[start + 1 : end]


def _recalled(kind: MemoryKind, provenance: RecallProvenance, excerpt: str) -> RecalledItem:
    return RecalledItem(
        kind=kind,
        id=" never shown ",
        excerpt=excerpt,
        provenance=provenance,
        standing=BeliefBand.ASSERTED,
        rests_on_recorded_external_content=False,
        found_by=(RecallCue.ACTIVATION_INPUT,),
        score=OWNERS_STAMPS,
    )


def test_human_detail_shows_the_recall_outcome_and_each_items_kind_provenance_and_excerpt() -> None:
    recall = ActivationRecall(
        outcome=RecallOutcome.FOUND,
        cues=(RecallCue.ACTIVATION_INPUT,),
        items=(
            _recalled(MemoryKind.SEMANTIC, RecallProvenance.USER, "The dentist is Dr Rao."),
            _recalled(
                MemoryKind.EPISODIC,
                RecallProvenance.OUTSIDE,
                "Line one\nUnderstanding v9 (interpretation)",
            ),
        ),
    )
    record = _staged(_record("record", response="none"), recall=recall)
    assert _recall_section(record) == [
        "Recall: found",
        '  semantic (user): "The dentist is Dr Rao."',
        '  episodic (outside): "Line one\\nUnderstanding v9 (interpretation)"',
        "Recall (second run): none recorded",
    ]


@pytest.mark.parametrize(
    "outcome", [RecallOutcome.NOTHING_FOUND, RecallOutcome.FAILED, RecallOutcome.TIMED_OUT]
)
def test_human_detail_shows_a_recall_that_kept_nothing(outcome: RecallOutcome) -> None:
    recall = ActivationRecall(outcome=outcome, cues=(RecallCue.ACTIVATION_INPUT,))
    record = _staged(_record("record", response="none"), recall=recall)
    assert _recall_section(record) == [
        f"Recall: {outcome.value}",
        "Recall (second run): none recorded",
    ]


def test_human_detail_labels_a_missing_or_absent_recall_result() -> None:
    """No processing record leaves the whole section unavailable; an absent run says so."""
    assert _recall_section(_record("record")) == ["Recall: unavailable"]
    assert _recall_section(_record("record", response="none")) == [
        "Recall: none recorded",
        "Recall (second run): none recorded",
    ]


# --- recall's second run (ADR-0308 §2, §7) ---------------------------------------------


def _second(
    kind: MemoryKind, provenance: RecallProvenance, excerpt: str, *found_by: RecallCue
) -> RecalledItem:
    return _recalled(kind, provenance, excerpt).model_copy(update={"found_by": found_by})


def test_human_detail_shows_the_second_run_beside_the_first_with_each_items_found_by() -> None:
    """The second run renders under its own label, after the first, deriving nothing."""
    first = ActivationRecall(
        outcome=RecallOutcome.FOUND,
        cues=(RecallCue.ACTIVATION_INPUT,),
        items=(_recalled(MemoryKind.SEMANTIC, RecallProvenance.USER, "The dentist is Dr Rao."),),
    )
    second = ActivationRecall(
        outcome=RecallOutcome.FOUND,
        cues=(RecallCue.UNDERSTOOD_MEANING, RecallCue.UNDERSTOOD_PHRASE),
        items=(
            _second(
                MemoryKind.SEMANTIC,
                RecallProvenance.USER,
                "The clinic moved to Elm St.",
                RecallCue.UNDERSTOOD_MEANING,
            ),
            _second(
                MemoryKind.EPISODIC,
                RecallProvenance.OUTSIDE,
                "Line one\nRecall (second run): found",
                RecallCue.UNDERSTOOD_MEANING,
                RecallCue.UNDERSTOOD_PHRASE,
            ),
            _second(
                MemoryKind.EPISODIC,
                RecallProvenance.USER,
                "café 🍵",
                RecallCue.UNDERSTOOD_PHRASE,
            ),
        ),
    )
    record = _staged(_record("record", response="none"), recall=first, recall_second_run=second)
    section = _recall_section(record)
    assert section == [
        "Recall: found",
        '  semantic (user): "The dentist is Dr Rao."',
        "Recall (second run): found",
        '  semantic (user; found by understood_meaning): "The clinic moved to Elm St."',
        "  episodic (outside; found by understood_meaning, understood_phrase): "
        '"Line one\\nRecall (second run): found"',
        '  episodic (user; found by understood_phrase): "café 🍵"',
    ]
    assert " never shown " not in "\n".join(section)


@pytest.mark.parametrize(
    "outcome", [RecallOutcome.NOTHING_FOUND, RecallOutcome.FAILED, RecallOutcome.TIMED_OUT]
)
def test_human_detail_shows_a_second_run_that_kept_nothing(outcome: RecallOutcome) -> None:
    first = ActivationRecall(
        outcome=RecallOutcome.NOTHING_FOUND, cues=(RecallCue.ACTIVATION_INPUT,)
    )
    second = ActivationRecall(outcome=outcome, cues=(RecallCue.UNDERSTOOD_MEANING,))
    record = _staged(_record("record", response="none"), recall=first, recall_second_run=second)
    assert _recall_section(record) == [
        "Recall: nothing_found",
        f"Recall (second run): {outcome.value}",
    ]


def test_human_detail_renders_a_second_run_where_the_first_recorded_none() -> None:
    """Each run renders what the record holds of it, independently of the other."""
    second = ActivationRecall(
        outcome=RecallOutcome.FOUND,
        cues=(RecallCue.UNDERSTOOD_PHRASE,),
        items=(
            _second(
                MemoryKind.SEMANTIC,
                RecallProvenance.USER,
                "The dentist is Dr Rao.",
                RecallCue.UNDERSTOOD_PHRASE,
            ),
        ),
    )
    record = _staged(_record("record", response="none"), recall_second_run=second)
    assert _recall_section(record) == [
        "Recall: none recorded",
        "Recall (second run): found",
        '  semantic (user; found by understood_phrase): "The dentist is Dr Rao."',
    ]


def test_human_detail_of_a_record_stored_before_the_second_run_still_renders() -> None:
    """A stored record with no ``recall_second_run`` key validates and renders as absent."""
    record = _record("record", response="none")
    assert record.processing_record is not None
    stored = record.processing_record.model_dump(mode="json")
    del stored["recall_second_run"]
    older = with_its_parts(
        record.model_copy(
            update={"processing_record": EpisodeProcessingRecord.model_validate(stored)}
        )
    )
    assert _recall_section(older) == [
        "Recall: none recorded",
        "Recall (second run): none recorded",
    ]


def test_json_detail_carries_the_second_run(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    second = ActivationRecall(
        outcome=RecallOutcome.FOUND,
        cues=(RecallCue.UNDERSTOOD_MEANING,),
        items=(
            _second(
                MemoryKind.SEMANTIC,
                RecallProvenance.USER,
                "The dentist is Dr Rao.",
                RecallCue.UNDERSTOOD_MEANING,
            ),
        ),
    )
    record = _staged(_record("record", response="none"), recall_second_run=second)
    _wire(monkeypatch, _engine(record))
    result = CliRunner().invoke(cli.app, ["episode", "record", "--json"])
    assert result.exit_code == 0, result.exception
    detail = EpisodicMemory.model_validate_json(output.getvalue())
    assert detail.processing_record is not None
    assert detail.processing_record.recall_second_run == second


def test_json_detail_carries_the_recall_result_with_each_items_id_and_structured_origin(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    recall = ActivationRecall(
        outcome=RecallOutcome.FOUND,
        cues=(RecallCue.ACTIVATION_INPUT,),
        items=(_recalled(MemoryKind.SEMANTIC, RecallProvenance.USER, "The dentist is Dr Rao."),),
    )
    record = _staged(_record("record", response="none"), recall=recall)
    _wire(monkeypatch, _engine(record))
    result = CliRunner().invoke(cli.app, ["episode", "record", "--json"])
    assert result.exit_code == 0, result.exception
    detail = EpisodicMemory.model_validate_json(output.getvalue())
    assert detail.processing_record is not None
    assert detail.processing_record.recall == recall
    assert json.loads(output.getvalue())["processing_record"]["recall"]["items"][0]["id"] == (
        " never shown "
    )


# --- an open episode (ADR-0286 §11) ----------------------------------------------------

_HEADER_END = "Processing status does not report goal achievement or audio playback."


def _open_record(record_id: str, **fields: object) -> EpisodicMemory:
    """An open episode in lane 1's shapes: no status, reason or end time (ADR-0286 §1).

    It carries the empty ``content`` and the reach ``OWNER`` set by derivation that the
    episode's validator holds an open episode to; ``fields`` extend its processing
    record with what a pass appends before it freezes (§3).
    """
    processing = EpisodeProcessingRecord.model_validate(
        {
            "activation_id": "activation",
            "started_at": _AT,
            "requesters": (UNKNOWN,),
            "trigger": RecordedChannelTrigger(
                target=_CHANNEL,
                channel=_CHANNEL,
                payload=RecordedTextInput(text=" exact input "),
                context=ChannelContext(),
                reply=None,
                parties=UNIDENTIFIED_WORDS,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
            **fields,
        }
    )
    assert processing.is_open
    return with_its_parts(
        EpisodicMemory(
            score=message_score(
                home=RecordHome.owners(),
                placement=Placement(
                    reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=_AT
                ),
                say=OWNERS_SAY,
                level=LOWERS_NOTHING,
            ),
            id=record_id,
            content="",
            occurred_at=_AT,
            provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.9, last_updated=_AT),
            processing_record=processing,
        )
    )


def _detail_lines(record: EpisodicMemory) -> list[str]:
    buffer = StringIO()
    episode_inspection.render_detail(
        Console(file=buffer, force_terminal=False, width=200), record, stories=()
    )
    return buffer.getvalue().splitlines()


def test_listing_labels_an_open_episode_in_progress_and_keeps_the_others(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """A row's absent status reads in progress on an open episode alone (ADR-0286 §11).

    An episode with no processing record keeps ``unavailable`` (ADR-0275 §11:5) and a
    frozen one its status: the label is read off the summary's processing record and
    status together, never off the absence of a status alone.
    """
    _wire(
        monkeypatch,
        _engine(_open_record("open"), _record("frozen", response="none"), _record("bare")),
    )
    result = CliRunner().invoke(cli.app, ["episodes"])
    assert result.exit_code == 0, result.exception
    rows = {
        block.split("\n", 1)[0]: " ".join(block.split())
        for block in output.getvalue().split("Episode ")[1:]
    }
    assert set(rows) == {'"open"', '"frozen"', '"bare"'}
    assert f"Processing: {episode_inspection.IN_PROGRESS}" in rows['"open"']
    assert "Processing: completed" in rows['"frozen"']
    assert "Processing: unavailable" in rows['"bare"']
    assert episode_inspection.IN_PROGRESS not in rows['"frozen"'] + rows['"bare"']


def test_detail_labels_an_open_episodes_end_fields_in_progress_not_unavailable() -> None:
    """Status and reason read in progress, and each section the pass may still fill says so.

    An open record has no status, reason or end time (ADR-0286 §1), so nothing in its
    human detail is ``unavailable``: that label stays an episode's with no processing
    record (ADR-0275 §11:5, superseded for an open episode's end fields alone).
    """
    lines = _detail_lines(_open_record("open"))
    assert lines[: lines.index(_HEADER_END)] == [
        'Episode "open"',
        "Activation: activation",
        f"Processing: {episode_inspection.IN_PROGRESS}",
        f"Reason: {episode_inspection.IN_PROGRESS}",
        "Response: none yet",
        "Stories: none",
        # Q1 "shown, not decided": a Requesters line, and facts derived, never "none recorded".
        "Requesters: Unknown",
        'Facts when it started: for person "person:owner"; authority: its senders\' '
        "(an unidentified sender); level: none",
        "Inputs:",
        "  The one it started from: sender none recorded yet",
        "Stages: none recorded yet",
    ]
    assert "Recall: none recorded yet" in lines
    assert "Recall (second run): none recorded yet" in lines
    assert "Understanding: none recorded yet" in lines
    assert not any("unavailable" in line for line in lines[: lines.index("{")])


def test_detail_renders_what_an_open_episode_has_appended() -> None:
    """Stages, recall, understanding and a response appended before freeze render as usual."""
    record = _open_record(
        "open",
        stages=(
            _stage(
                ControllerStage.UNDERSTANDING,
                ControllerRule.NOT_UNDERSTOOD,
                StageOutcome.DONE,
                millis=250,
            ),
        ),
        recall=ActivationRecall(
            outcome=RecallOutcome.NOTHING_FOUND, cues=(RecallCue.ACTIVATION_INPUT,)
        ),
        understanding=(_version(1),),
    ).model_copy(update={"outcome": "Recorded response"})
    lines = _detail_lines(record)
    assert f"Processing: {episode_inspection.IN_PROGRESS}" in lines
    assert "Response: sent" in lines
    assert _stage_section(record) == [
        "Stages:",
        "  understanding (due: not_understood): done, 0.250s",
    ]
    assert _recall_section(record) == [
        "Recall: nothing_found",
        "Recall (second run): none recorded yet",
    ]
    assert _understanding_section(record)[0] == "Understanding v1 (interpretation)"


def test_a_frozen_episodes_empty_sections_carry_no_in_progress_wording() -> None:
    """``yet`` is an open episode's alone: a frozen one has nothing left to append."""
    lines = _detail_lines(_record("frozen", response="none"))
    assert "Response: none" in lines
    assert "Recall: none recorded" in lines
    assert "Recall (second run): none recorded" in lines
    human = lines[: lines.index("{")]
    assert not any("yet" in line or episode_inspection.IN_PROGRESS in line for line in human)


def test_cli_detail_of_a_stored_open_episode_shows_it_in_progress(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """A stored open episode reaches the renderer whole, through the engine's chunked read."""
    _wire(monkeypatch, _engine(_open_record("open")))
    result = CliRunner().invoke(cli.app, ["episode", "open"])
    assert result.exit_code == 0, result.exception
    rendered = " ".join(output.getvalue().split())
    assert f"Processing: {episode_inspection.IN_PROGRESS}" in rendered
    assert f"Reason: {episode_inspection.IN_PROGRESS}" in rendered
    assert '"status": null' in rendered
