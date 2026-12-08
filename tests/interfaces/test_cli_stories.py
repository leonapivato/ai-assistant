"""The owner's story commands and the episode detail's stories line (ADR-0289 §5).

Driven through the CLI over the canonical fake engine, whose nine story methods run
the engine's own logic over a real fake story store, so what is asserted here is
what the CLI renders of answers the hub would give.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from io import StringIO
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

import pytest
from rich.console import Console
from typer.testing import CliRunner

from ai_assistant.core.config import Settings
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    MAX_STORY_PAGE,
    OWNER_PERSON_ID,
    STORY_STANDING_RECENT,
    STORY_SUMMARY_CAP_CHARS,
    UNKNOWN,
    ChannelContext,
    ChannelIdentity,
    EpisodeProcessingRecord,
    EpisodicMemory,
    MemorySource,
    PeopleSet,
    Placement,
    PlacementSetter,
    ProcessingReason,
    ProcessingStatus,
    Provenance,
    RecordedChannelTrigger,
    RecordedTextInput,
    RecordHome,
    StoryActor,
    StoryChange,
    StoryDecision,
    StoryEffectState,
    StoryFlag,
    StoryFlagKind,
    StoryFlagName,
    StoryHeader,
    StoryLogLine,
    StoryLogPage,
    StoryMember,
    StoryMemberKind,
    StoryNoteAuthor,
    StoryPage,
    StoryRefusal,
    StoryRefusalReason,
    StoryRelation,
    StoryStanding,
    StoryStandingEarlier,
    StoryStandingEffect,
    StoryStandingEpisode,
    StorySummaryDraft,
    StorySummaryLine,
    StorySummaryRefusal,
    StorySummaryRefusalReason,
    StorySummaryView,
    StoryView,
    UnderstandingOmission,
    Viewers,
    converted_score,
    said_score,
)
from ai_assistant.interfaces import cli, episode_inspection, story_inspection
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE, FakeAssistantEngine, FakeMemoryStore
from ai_assistant.testing.activation import ended_pass
from ai_assistant.testing.parties import (
    UNIDENTIFIED_WORDS,
)
from ai_assistant.testing.scores import message_score, placed_home_stamps, with_its_parts
from ai_assistant.wire.errors import ProtocolError

if TYPE_CHECKING:
    from ai_assistant.core.protocols import AssistantEngine
    from ai_assistant.core.types import Identifier


#: The viewers each command here names: the owner alone (ADR-0443 §5:1, §6:2).
ONLY_YOU: Final = Viewers.named([OWNER_PERSON_ID])
_AT = datetime(2026, 10, 4, tzinfo=UTC)
_CHANNEL = ChannelIdentity(channel_type="informational_event", instance_id="source")
_FROZEN = "11111111-1111-4111-8111-111111111111"
_OPEN = "22222222-2222-4222-8222-222222222222"


def _episode(activation_id: str, *, open_: bool = False) -> EpisodicMemory:
    """The episode at ``activation:<activation_id>``, frozen or still open (ADR-0286)."""
    trigger = RecordedChannelTrigger(
        target=_CHANNEL,
        channel=_CHANNEL,
        payload=RecordedTextInput(text="input"),
        context=ChannelContext(),
        reply=None,
        parties=UNIDENTIFIED_WORDS,
        score=said_score(OWNERS_SAY, LOWERS_NOTHING),
    )
    if open_:
        processing = EpisodeProcessingRecord(
            activation_id=activation_id,
            started_at=_AT,
            trigger=trigger,
            requesters=(UNKNOWN,),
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
                id=f"activation:{activation_id}",
                content="",
                occurred_at=_AT,
                provenance=Provenance(
                    source=MemorySource.OBSERVED, confidence=0.9, last_updated=_AT
                ),
                processing_record=processing,
            )
        )
    return with_its_parts(
        EpisodicMemory(
            score=message_score(
                home=RecordHome.owners(),
                placement=Placement(),
                say=OWNERS_SAY,
                level=LOWERS_NOTHING,
            ),
            id=f"activation:{activation_id}",
            content="what happened",
            occurred_at=_AT,
            provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.9, last_updated=_AT),
            processing_record=EpisodeProcessingRecord(
                activation_id=activation_id,
                requesters=(UNKNOWN,),
                started_at=_AT,
                ended_at=_AT,
                trigger=trigger,
                status=ProcessingStatus.COMPLETED,
                reason=ProcessingReason.RETURNED,
                understanding_omitted=UnderstandingOmission.NOT_REACHED,
                stages=ended_pass(_AT),
            ),
        )
    )


def _bare_episode(record_id: str) -> EpisodicMemory:
    """An episode with no processing record, so no activation a story could hold."""
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(), placement=Placement(), say=OWNERS_SAY, level=LOWERS_NOTHING
        ),
        id=record_id,
        content="captured",
        occurred_at=_AT,
        provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.9, last_updated=_AT),
    )


def _engine(*records: EpisodicMemory, max_payload_bytes: int = 65536) -> FakeAssistantEngine:
    engine = FakeAssistantEngine(max_payload_bytes=max_payload_bytes)
    engine.episode_memory = FakeMemoryStore(now=lambda: _AT)
    for record in records:
        asyncio.run(engine.episode_memory.add(record))
    return engine


@pytest.fixture
def output(monkeypatch: pytest.MonkeyPatch) -> StringIO:
    """Capture the CLI's console, wide enough that no line is wrapped."""
    buffer = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=buffer, force_terminal=False, width=400))
    return buffer


def _wire(monkeypatch: pytest.MonkeyPatch, engine: AssistantEngine) -> None:
    async def opened() -> AssistantEngine:
        return engine

    monkeypatch.setattr(cli, "load_settings", Settings)
    monkeypatch.setattr(cli, "configure_logging", lambda _settings: None)
    monkeypatch.setattr(cli, "_open_engine", opened)


def _forbid_engine(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    opened: list[bool] = []

    async def forbidden() -> AssistantEngine:
        opened.append(True)
        return FakeAssistantEngine()

    monkeypatch.setattr(cli, "_open_engine", forbidden)
    return opened


def _activation(activation_id: str) -> StoryMember:
    return StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation_id)


def _story(story_id: str) -> StoryMember:
    return StoryMember(kind=StoryMemberKind.STORY, id=story_id)


def _create(engine: FakeAssistantEngine, *members: StoryMember) -> Identifier:
    outcome = asyncio.run(engine.create_story(members, viewers=ONLY_YOU))
    assert outcome.story_id is not None, outcome
    return outcome.story_id


#: The ``story`` commands that write, each of which names the viewers of what it writes
#: (ADR-0443 §6:4).
_WRITES: Final = frozenset({"create", "link", "unlink", "merge", "split", "note", "move"})


def _invoke(*arguments: str, viewers: str | None = "me") -> tuple[int, str]:
    """Run the command line; a story write names ``viewers`` first, unless ``None`` is given."""
    named = list(arguments)
    if named[:1] == ["story"] and len(named) > 1 and named[1] in _WRITES and viewers is not None:
        named[2:2] = ["--viewers", viewers]
    result = CliRunner().invoke(cli.app, named)
    return result.exit_code, result.output


# --- the viewers each write names (ADR-0443 §6:4) -----------------------------------


@pytest.mark.parametrize("write", ["create", "link", "unlink", "merge", "split", "note", "move"])
def test_a_write_without_its_viewers_is_refused_by_the_parser_and_sends_nothing(
    monkeypatch: pytest.MonkeyPatch, write: str
) -> None:
    """A required ``--viewers``, with no default; nothing is filled in."""
    engine = _engine(_episode(_FROZEN))
    story = _create(engine, _activation(_FROZEN))
    other = _create(engine, _activation(_FROZEN))
    _wire(monkeypatch, engine)
    engine.calls.clear()
    arguments = {
        "create": ("-a", _FROZEN),
        "link": (story, "-a", _FROZEN),
        "unlink": (story, "-a", _FROZEN),
        "merge": (story, "--into", other),
        "split": (story, "-a", _FROZEN),
        "note": (story, "A note"),
        "move": (story, "--to", other, "-a", _FROZEN),
    }[write]

    code, _ = _invoke("story", write, *arguments, viewers=None)

    assert code == 2
    assert engine.calls == []


# --- the group ------------------------------------------------------------------


def test_the_group_says_it_is_for_testing_and_lists_its_commands() -> None:
    """§5:1's seven and ADR-0300 §8:4's four story commands; the help says testing."""
    group = next(group for group in cli.app.registered_groups if group.name == "story")
    assert group.typer_instance is not None
    names = {command.name for command in group.typer_instance.registered_commands}
    assert names == {
        "create",
        "link",
        "unlink",
        "merge",
        "split",
        "list",
        "show",
        "summary",
        "standing",
        "note",
        "move",
    }
    code, text = _invoke("story", "--help")
    assert code == 0
    assert "For testing" in " ".join(text.split())


# --- writes -----------------------------------------------------------------------


def test_create_names_each_member_with_the_kind_its_option_states(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """§2: the kind is carried with the id, and the CLI never reads it off the id."""
    engine = _engine(_episode(_FROZEN))
    inner = _create(engine, _activation(_FROZEN))
    _wire(monkeypatch, engine)
    code, _ = _invoke("story", "create", "--story", inner, "-a", f" {_FROZEN} ")
    assert code == 0, output.getvalue()
    method, arguments = engine.calls[-1]
    assert method == "create_story"
    # Activations first, then stories, each in the order given; ids stripped.
    assert arguments["members"] == (_activation(_FROZEN), _story(inner))
    assert arguments["viewers"] == ONLY_YOU
    created = asyncio.run(engine.stories()).stories[0].story_id
    assert output.getvalue() == f'Created story "{created}"; 3 change-log lines appended.\n'


def test_a_story_id_given_as_an_activation_is_an_activation(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """A ``story:``-prefixed id named with ``--activation`` is refused as an activation."""
    engine = _engine(_episode(_FROZEN))
    story = _create(engine, _activation(_FROZEN))
    _wire(monkeypatch, engine)
    code, _ = _invoke("story", "create", "--activation", story)
    assert code == 1
    assert output.getvalue() == (
        f'Refused (unknown_activation): activation "{story}" has no episode record.\n'
    )


def test_link_unlink_split_and_merge_reach_the_engine_and_say_what_they_left(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine = _engine(_episode(_FROZEN), _episode(_OPEN, open_=True))
    first = _create(engine, _activation(_FROZEN))
    second = _create(engine, _activation(_OPEN))
    _wire(monkeypatch, engine)

    assert _invoke("story", "link", first, "-a", _OPEN)[0] == 0
    assert engine.calls[-1] == (
        "link_story",
        {"story_id": first, "members": (_activation(_OPEN),), "viewers": ONLY_YOU},
    )
    assert output.getvalue().endswith(f'Linked to story "{first}"; 1 change-log line appended.\n')

    assert _invoke("story", "link", first, "-a", _OPEN)[0] == 0
    assert output.getvalue().endswith(
        f'Linked to story "{first}"; 0 change-log lines appended. '
        "Nothing changed: every member named was passed over.\n"
    )

    assert _invoke("story", "unlink", first, "-a", _OPEN)[0] == 0
    assert engine.calls[-1] == (
        "unlink_story",
        {"story_id": first, "members": (_activation(_OPEN),), "viewers": ONLY_YOU},
    )

    assert _invoke("story", "split", second, "-a", _OPEN)[0] == 0
    assert engine.calls[-1] == (
        "split_story",
        {
            "story_id": second,
            "members": (_activation(_OPEN),),
            "notes": (),
            "viewers": ONLY_YOU,
        },
    )
    split_off = asyncio.run(engine.stories()).stories[0].story_id
    assert f'new story "{split_off}"' in output.getvalue()

    assert _invoke("story", "merge", split_off, "--into", first)[0] == 0
    assert engine.calls[-1] == (
        "merge_stories",
        {"story_id": split_off, "into": first, "viewers": ONLY_YOU},
    )
    assert output.getvalue().endswith(
        f'Merged into story "{first}"; 4 change-log lines appended.\n'
    )


#: A tidy-up's flag, by the name ADR-0302 §2 gives it.
_TIDY_UP_FLAG = StoryFlagName(
    story="story:x",
    version=7,
    flag=StoryFlag(kind=StoryFlagKind.LIKE_ANOTHER, story="story:y"),
)


def _refusals() -> list[tuple[StoryRefusal, str]]:
    member = _activation("a-1")
    return [
        (StoryRefusal(reason=StoryRefusalReason.NO_MEMBERS), "no member was named"),
        (
            StoryRefusal(reason=StoryRefusalReason.UNKNOWN_STORY, story_id="story:x"),
            'there is no story "story:x"',
        ),
        (
            StoryRefusal(
                reason=StoryRefusalReason.MERGED_STORY, story_id="story:x", merged_into="story:y"
            ),
            'story "story:x" was merged into story "story:y"',
        ),
        (
            StoryRefusal(reason=StoryRefusalReason.SELF_MERGE, story_id="story:x"),
            'story "story:x" cannot be merged into itself',
        ),
        (
            StoryRefusal(
                reason=StoryRefusalReason.LOOP, story_id="story:x", loop=("story:x", "story:y")
            ),
            'story "story:x" would contain itself: "story:x" contains "story:y" contains "story:x"',
        ),
        (
            StoryRefusal(reason=StoryRefusalReason.NOT_A_MEMBER, story_id="story:x", member=member),
            'activation "a-1" is not a member of story "story:x"',
        ),
        (
            StoryRefusal(reason=StoryRefusalReason.UNKNOWN_ACTIVATION, member=member),
            'activation "a-1" has no episode record',
        ),
        (
            StoryRefusal(reason=StoryRefusalReason.UNKNOWN_FLAG, flag=_TIDY_UP_FLAG),
            'no record holds flag like_another naming story "story:y" raised by version 7 '
            'of story "story:x"',
        ),
        (
            StoryRefusal(
                reason=StoryRefusalReason.ALREADY_DECIDED,
                flag=StoryFlagName(activation="a-1"),
            ),
            'the flag on activation "a-1" linking it into several stories was already decided',
        ),
        (
            StoryRefusal(reason=StoryRefusalReason.NO_NOTES, story_id="story:x"),
            'story "story:x" holds none of the notes named',
        ),
        (
            StoryRefusal(reason=StoryRefusalReason.NOTE_NOT_HELD, story_id="story:x"),
            'story "story:x" does not hold a note named',
        ),
        (
            StoryRefusal(reason=StoryRefusalReason.ANOTHER_HOME, story_id="story:y"),
            'story "story:y" is of another home',
        ),
    ]


def test_every_refusal_reason_has_a_rendering() -> None:
    """Spelled out per reason, so a reason added to the closed enumeration fails here."""
    covered = {refusal.reason for refusal, _ in _refusals()}
    assert covered == set(StoryRefusalReason)


@pytest.mark.parametrize(("refusal", "detail"), _refusals())
def test_a_refusal_names_its_reason_and_what_it_was_refused_over(
    refusal: StoryRefusal, detail: str
) -> None:
    assert story_inspection.refusal_text(refusal) == f"Refused ({refusal.reason.value}): {detail}."


def test_a_refused_write_exits_non_zero_and_names_the_story_merged_into(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine = _engine(_episode(_FROZEN))
    absorbed = _create(engine, _activation(_FROZEN))
    kept = _create(engine, _story(absorbed))
    _wire(monkeypatch, engine)
    assert _invoke("story", "link", kept, "-s", kept)[0] == 1
    assert output.getvalue().startswith("Refused (loop): ")
    assert _invoke("story", "merge", absorbed, "--into", kept)[0] == 0
    code, _ = _invoke("story", "link", absorbed, "-a", _FROZEN)
    assert code == 1
    assert output.getvalue().endswith(
        f'Refused (merged_story): story "{absorbed}" was merged into story "{kept}".\n'
    )
    assert _invoke("story", "create")[0] == 1
    assert output.getvalue().endswith("Refused (no_members): no member was named.\n")


@pytest.mark.parametrize(
    "arguments",
    [
        ["create", "-a", "  "],
        ["create", "-s", ""],
        ["link", " ", "-a", _FROZEN],
        ["merge", "story:x", "--into", " "],
        ["split", "", "-s", "story:x"],
        ["show", "  "],
        ["list", "--limit", "0"],
        ["list", "--limit", str(MAX_STORY_PAGE + 1)],
        ["list", "--cursor", "-1"],
        ["summary", " "],
        ["standing", ""],
        ["note", "story:x", "   "],
        ["note", "story:x", "x" * 2001],
        ["note", " ", "a note"],
        ["move", "story:x", "--to", " story:x ", "-a", _FROZEN],
        ["move", "story:x", "--to", " ", "-a", _FROZEN],
        ["move", "story:x", "--to", "story:y", "-a", " "],
        ["split", "story:x", "-a", _FROZEN, "--note", "0"],
        ["split", "story:x", "-a", _FROZEN, "--note", "#3"],
        ["move", "story:x", "--to", "story:y", "-a", _FROZEN, "-n", "-2"],
        ["move", "story:x", "--to", "story:y", "-a", _FROZEN, "-n", str(2**63)],
    ],
)
def test_a_malformed_argument_is_a_usage_error_before_any_engine(
    monkeypatch: pytest.MonkeyPatch, arguments: list[str]
) -> None:
    opened = _forbid_engine(monkeypatch)
    code, _ = _invoke("story", *arguments)
    assert code == 2
    assert not opened


# --- reads --------------------------------------------------------------------------


def test_show_renders_members_then_the_log_oldest_first(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """§5:2: an episode's one-line summary, in progress while open; forgotten; a story's count."""
    forgotten = "33333333-3333-4333-8333-333333333333"
    engine = _engine(_episode(_FROZEN), _episode(_OPEN, open_=True), _episode(forgotten))
    inner = _create(engine, _activation(_FROZEN), _activation(_OPEN))
    story = _create(engine, _activation(_OPEN), _story(inner), _activation(forgotten))
    assert asyncio.run(engine.episode_memory.delete(f"activation:{forgotten}"))
    _wire(monkeypatch, engine)

    code, _ = _invoke("story", "show", story)
    assert code == 0, output.getvalue()
    lines = output.getvalue().splitlines()
    log = asyncio.run(engine.story_log(story))
    assert log is not None
    assert lines == [
        f'Story "{story}"',
        f"Created: {log.story.created_at.isoformat()}",
        "Members: 3",
        f'  Episode "activation:{_OPEN}" | Occurred: {_AT.isoformat()} | Activation: {_OPEN} '
        f"| Channel: informational_event/source; modality: text "
        f"| Processing: {episode_inspection.IN_PROGRESS}",
        f'  Story "{inner}": 2 members',
        f'  Activation "{forgotten}": forgotten',
        "Change log, oldest first:",
        *(
            f"  #{line.sequence} {line.at.isoformat()} owner: created"
            if line.member is None
            else f"  #{line.sequence} {line.at.isoformat()} owner: "
            f'added {line.member.kind.value} "{line.member.id}"'
            for line in log.lines
        ),
    ]
    assert [line.change for line in log.lines] == [
        StoryChange.CREATED,
        StoryChange.ADDED,
        StoryChange.ADDED,
        StoryChange.ADDED,
    ]


def test_an_activation_line_states_what_the_episode_list_states(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """The story view's activation line and the list's row come from one source."""
    engine = _engine(_episode(_FROZEN))
    story = _create(engine, _activation(_FROZEN))
    _wire(monkeypatch, engine)
    assert _invoke("episodes")[0] == 0
    row = output.getvalue().split("\n\n")[0].splitlines()
    output.truncate(0)
    output.seek(0)
    assert _invoke("story", "show", story)[0] == 0
    member = output.getvalue().splitlines()[3]
    assert member == " | ".join(line.strip() for line in row[:5]).replace(
        'Episode "', '  Episode "', 1
    )


def test_a_merged_story_shows_only_the_story_it_went_into(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine = _engine(_episode(_FROZEN))
    absorbed = _create(engine, _activation(_FROZEN))
    kept = _create(engine, _activation(_FROZEN))
    assert asyncio.run(engine.merge_stories(absorbed, kept, viewers=ONLY_YOU)).refusal is None
    _wire(monkeypatch, engine)
    before = len(engine.calls)
    assert _invoke("story", "show", absorbed)[0] == 0
    assert output.getvalue() == f'Story "{absorbed}" was merged into story "{kept}".\n'
    assert [method for method, _ in engine.calls[before:]] == ["story_log"]


def test_show_of_an_unknown_story_exits_non_zero(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    _wire(monkeypatch, _engine())
    assert _invoke("story", "show", "story:absent")[0] == 1
    assert output.getvalue() == 'No story "story:absent".\n'


def test_show_reads_every_page_of_a_story_too_large_for_one(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """A page the payload limit shortens is followed to the end, members then log."""
    ids = [f"{n:08d}-0000-4000-8000-000000000000" for n in range(12)]
    engine = _engine(*(_episode(activation) for activation in ids), max_payload_bytes=2048)
    story = _create(engine, *(_activation(activation) for activation in ids))
    _wire(monkeypatch, engine)
    assert _invoke("story", "show", story)[0] == 0, output.getvalue()
    story_calls = [arguments for method, arguments in engine.calls if method == "story"]
    log_calls = [arguments for method, arguments in engine.calls if method == "story_log"]
    assert len(story_calls) > 1
    assert len(log_calls) > 1
    rendered = output.getvalue()
    assert all(f"Activation: {activation} " in rendered for activation in ids)
    assert rendered.count(" owner: added activation ") == len(ids)


class _ChangingEngine(FakeAssistantEngine):
    """Answers a continuation page of the view or the log with the story changed."""

    def __init__(self, change: str) -> None:
        super().__init__(max_payload_bytes=2048)
        self.change = change

    async def story(
        self, story_id: Identifier, *, cursor: int | None = None, limit: int = 50
    ) -> StoryView | None:
        view = await super().story(story_id, cursor=cursor, limit=limit)
        if cursor is None or view is None:
            return view
        if self.change == "count":
            return view.model_copy(update={"member_count": view.member_count + 1})
        if self.change == "header":
            merged = view.story.model_copy(update={"merged_into": "story:elsewhere"})
            return view.model_copy(update={"story": merged})
        if self.change == "stalled":
            return view.model_copy(update={"next_cursor": cursor})
        return None if self.change == "gone" else view

    async def story_log(
        self, story_id: Identifier, *, cursor: int | None = None, limit: int = 50
    ) -> StoryLogPage | None:
        page = await super().story_log(story_id, cursor=cursor, limit=limit)
        if cursor is None or page is None or not self.change.startswith("log-"):
            return page
        if self.change == "log-header":
            merged = page.story.model_copy(update={"merged_into": "story:elsewhere"})
            return page.model_copy(update={"story": merged})
        if self.change == "log-stalled":
            return page.model_copy(update={"next_cursor": cursor})
        return None


@pytest.mark.parametrize(
    "change", ["count", "header", "stalled", "gone", "log-header", "log-stalled", "log-gone"]
)
def test_a_story_that_changes_between_pages_is_discarded(
    monkeypatch: pytest.MonkeyPatch, output: StringIO, change: str
) -> None:
    engine = _ChangingEngine(change)
    engine.episode_memory = FakeMemoryStore(now=lambda: _AT)
    ids = [f"{n:08d}-0000-4000-8000-000000000000" for n in range(12)]
    for activation in ids:
        asyncio.run(engine.episode_memory.add(_episode(activation)))
    story = _create(engine, *(_activation(activation) for activation in ids))
    with pytest.raises(ProtocolError):
        asyncio.run(story_inspection.read_story(engine, story))
    _wire(monkeypatch, engine)
    assert _invoke("story", "show", story)[0] == 1
    assert "Activation:" not in output.getvalue()


class _WritingEngine(FakeAssistantEngine):
    """Unlinks a member on the first view read, before or after reading the page."""

    def __init__(self, when: str, member: StoryMember) -> None:
        super().__init__()
        self.when = when
        self.member = member
        self.written = False

    async def _write(self, story_id: Identifier) -> None:
        if not self.written:
            self.written = True
            outcome = await self.story_store.unlink(
                story_id, (self.member,), actor=StoryActor.OWNER
            )
            assert outcome.logged == 1

    async def story(
        self, story_id: Identifier, *, cursor: int | None = None, limit: int = 50
    ) -> StoryView | None:
        if self.when == "before":
            await self._write(story_id)
        view = await super().story(story_id, cursor=cursor, limit=limit)
        if self.when == "after":
            await self._write(story_id)
        return view


@pytest.mark.parametrize("when", ["before", "after"])
def test_a_write_between_the_log_and_the_members_is_discarded(
    monkeypatch: pytest.MonkeyPatch, output: StringIO, when: str
) -> None:
    """A membership and a log from two states of the story are never rendered together.

    The log is read first and the members after it; an unlink landing on either side
    of the member read appends a line the closing log read finds, so the read is
    discarded rather than showing a member beside the log line that removed it.
    """
    engine = _WritingEngine(when, _activation(_FROZEN))
    engine.episode_memory = FakeMemoryStore(now=lambda: _AT)
    asyncio.run(engine.episode_memory.add(_episode(_FROZEN)))
    asyncio.run(engine.episode_memory.add(_episode(_OPEN, open_=True)))
    story = _create(engine, _activation(_FROZEN), _activation(_OPEN))
    _wire(monkeypatch, engine)
    code, _ = _invoke("story", "show", story)
    assert engine.written
    assert code == 1
    assert "story changed while it was read" in output.getvalue()
    assert "Activation:" not in output.getvalue()


def test_list_pages_newest_first_with_a_continuation(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine = _engine(_episode(_FROZEN))
    absorbed = _create(engine, _activation(_FROZEN))
    kept = _create(engine, _activation(_FROZEN))
    assert asyncio.run(engine.merge_stories(absorbed, kept, viewers=ONLY_YOU)).refusal is None
    _wire(monkeypatch, engine)
    assert _invoke("story", "list", "--limit", "1")[0] == 0
    assert engine.calls[-2:] == [
        ("stories", {"cursor": None, "limit": 1}),
        ("story_summary", {"story_id": kept}),
    ]
    first = output.getvalue().splitlines()
    assert first[0].startswith(f'Story "{kept}"  created ')
    cursor = first[1].removeprefix("Next cursor: ")
    output.truncate(0)
    output.seek(0)
    assert _invoke("story", "list", "--cursor", cursor)[0] == 0
    assert output.getvalue().startswith(f'Story "{absorbed}"  created ')
    assert output.getvalue().rstrip().endswith(f'merged into "{kept}"')
    _wire(monkeypatch, _engine())
    output.truncate(0)
    output.seek(0)
    assert _invoke("story", "list")[0] == 0
    assert output.getvalue() == "No stories.\n"


def _tidied(
    engine: FakeAssistantEngine, story: Identifier, *lines: str, outside: bool = False
) -> None:
    """Write ``story``'s summary as a tidy-up would, taking in its frozen episode."""
    stories = engine.story_store
    state = asyncio.run(stories.current_summary(story))
    assert state is not None
    written = asyncio.run(
        stories.write_summary(
            story,
            StorySummaryDraft(
                lines=tuple(StorySummaryLine(text=line) for line in lines),
                took_in_notes=tuple(note.note_id for note in state.pending_notes),
                took_in_episodes=(_FROZEN,),
                outside=outside,
                score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
            ),
            as_of=state.as_of,
        )
    )
    assert written.version is not None


def test_list_shows_each_summary_first_line_its_mark_or_that_it_was_withheld(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """ADR-0303 §10:3, read through the story summary command; §3:8 and ADR-0304 §4 shown."""
    engine = _engine(_episode(_FROZEN), _episode(_OPEN, open_=True))
    plain = _create(engine, _activation(_FROZEN))
    _tidied(engine, plain, "A camping trip\nin May", "No Fridays")
    marked = _create(engine, _activation(_FROZEN))
    _tidied(engine, marked, "Riverside, per the campground's email", outside=True)
    empty = _create(engine, _activation(_FROZEN))
    _tidied(engine, empty)
    never = _create(engine, _activation(_OPEN))
    absorbed = _create(engine, _activation(_OPEN))
    assert asyncio.run(engine.merge_stories(absorbed, never, viewers=ONLY_YOU)).refusal is None
    _wire(monkeypatch, engine)
    assert _invoke("story", "list")[0] == 0, output.getvalue()
    lines = output.getvalue().splitlines()
    assert len(lines) == 7
    assert lines[0].startswith(f'Story "{absorbed}"')
    assert lines[0].endswith(f'merged into "{never}"')
    assert lines[1].startswith(f'Story "{never}"')
    assert lines[2].startswith(f'Story "{empty}"')
    assert lines[3].startswith(f'Story "{marked}"')
    assert lines[4] == '  [outside content] "Riverside, per the campground\'s email"'
    assert lines[5].startswith(f'Story "{plain}"')
    assert lines[6] == '  "A camping trip\\nin May"'
    # A merged story's summary is not asked for: its header says where it went.
    assert [call for call in engine.calls if call[0] == "story_summary"] == [
        ("story_summary", {"story_id": story}) for story in (never, empty, marked, plain)
    ]

    # ADR-0304 §4:3, §5: forgetting what a summary took in withholds nothing from the owner.
    assert asyncio.run(engine.episode_memory.delete(f"activation:{_FROZEN}"))
    _clear(output)
    assert _invoke("story", "list")[0] == 0, output.getvalue()
    assert output.getvalue().splitlines() == lines

    # A view that says the summary was withheld is rendered as such, and nothing of it.
    header = StoryHeader(
        story_id="story:w",
        created_at=_AT,
        merged_into=None,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    listing = story_inspection.StoryListing(
        StoryPage(stories=(header,), next_cursor=None),
        MappingProxyType(
            {"story:w": StorySummaryView(story=header, version=4, tidied_at=_AT, withheld=True)}
        ),
        frozenset(),
    )
    buffer = StringIO()
    story_inspection.render_listing(Console(file=buffer, force_terminal=False, width=400), listing)
    assert buffer.getvalue().splitlines()[1:] == ["  Summary: withheld from this reader."]


def test_list_says_a_summary_too_large_to_read_rather_than_failing(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine = _engine(_episode(_FROZEN), max_payload_bytes=2048)
    large = _create(engine, _activation(_FROZEN))
    for index in range(3):
        written = asyncio.run(
            engine.add_story_note(large, f"{index} " + "n" * 800, viewers=ONLY_YOU)
        )
        assert written.note is not None
    small = _create(engine, _activation(_FROZEN))
    _tidied(engine, small, "A short summary")
    _wire(monkeypatch, engine)
    assert _invoke("story", "list")[0] == 0, output.getvalue()
    lines = output.getvalue().splitlines()
    assert lines[0].startswith(f'Story "{small}"')
    assert lines[1] == '  "A short summary"'
    assert lines[2].startswith(f'Story "{large}"')
    assert lines[3] == "  Summary: too large to read here."


def test_split_and_move_carry_the_notes_named(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """ADR-0303 §10:4: the notes that go are named by number; the rest stay."""
    engine = _engine(_episode(_FROZEN), _episode(_OPEN, open_=True))
    source = _create(engine, _activation(_FROZEN), _activation(_OPEN))
    target = _create(engine, _activation(_OPEN))
    first = asyncio.run(engine.add_story_note(source, "No Fridays", viewers=ONLY_YOU)).note
    second = asyncio.run(engine.add_story_note(source, "Riverside", viewers=ONLY_YOU)).note
    assert first is not None
    assert second is not None
    _wire(monkeypatch, engine)
    code, _ = _invoke(
        "story", "split", source, "-a", _FROZEN, "--note", str(first.note_id), "-n", "999"
    )
    assert code == 0, output.getvalue()
    assert engine.calls[-1] == (
        "split_story",
        {
            "story_id": source,
            "members": (_activation(_FROZEN),),
            "notes": (first.note_id, 999),
            "viewers": ONLY_YOU,
        },
    )
    split_off = asyncio.run(engine.stories()).stories[0].story_id
    off = asyncio.run(engine.story_summary(split_off))
    assert off is not None
    assert [shown.note for shown in off.notes] == [first]
    code, _ = _invoke(
        "story", "move", source, "--to", target, "-a", _OPEN, "-n", str(second.note_id)
    )
    assert code == 0, output.getvalue()
    assert engine.calls[-1] == (
        "move_story_members",
        {
            "story_id": source,
            "to": target,
            "members": (_activation(_OPEN),),
            "notes": (second.note_id,),
            "viewers": ONLY_YOU,
        },
    )
    there = asyncio.run(engine.story_summary(target))
    assert there is not None
    assert [shown.note for shown in there.notes] == [second]
    left = asyncio.run(engine.story_summary(source))
    assert left is not None
    assert left.notes == ()


def test_move_may_name_notes_and_no_member_and_show_logs_them_on_both_stories(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """ADR-0304 §9: a note moves on its own, and each story's log shows it came or went."""
    engine = _engine(_episode(_FROZEN), _episode(_OPEN, open_=True))
    source = _create(engine, _activation(_FROZEN))
    target = _create(engine, _activation(_OPEN))
    note = asyncio.run(
        engine.add_story_note(source, "Fishing, not the dentist", viewers=ONLY_YOU)
    ).note
    assert note is not None
    _wire(monkeypatch, engine)
    code, _ = _invoke("story", "move", source, "--to", target, "--note", str(note.note_id))
    assert code == 0, output.getvalue()
    assert engine.calls[-1] == (
        "move_story_members",
        {
            "story_id": source,
            "to": target,
            "members": (),
            "notes": (note.note_id,),
            "viewers": ONLY_YOU,
        },
    )
    assert output.getvalue() == f'Moved to story "{target}"; 2 change-log lines appended.\n'
    there = asyncio.run(engine.story_summary(target))
    assert there is not None
    assert [(shown.note, shown.pending) for shown in there.notes] == [(note, True)]
    for story, rendered in (
        (source, f'moved out note #{note.note_id} to story "{target}"'),
        (target, f'moved in note #{note.note_id} from story "{source}"'),
    ):
        _clear(output)
        assert _invoke("story", "show", story)[0] == 0
        log = asyncio.run(engine.story_log(story))
        assert log is not None
        last = log.lines[-1]
        assert output.getvalue().splitlines()[-1] == (
            f"  #{last.sequence} {last.at.isoformat()} owner: {rendered}"
        )
    _clear(output)
    code, _ = _invoke("story", "move", source, "--to", target, "-n", str(note.note_id))
    assert code == 1
    assert output.getvalue() == (
        f'Refused (no_notes): story "{source}" holds none of the notes named.\n'
    )


def test_show_renders_a_carried_note_with_its_trigger() -> None:
    """ADR-0304 §9:6: the note, the other story, and the activation that triggered it."""
    header = StoryHeader(
        story_id="story:x",
        created_at=_AT,
        merged_into=None,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    log = tuple(
        StoryLogLine(
            sequence=sequence,
            story_id="story:x",
            change=change,
            member=None,
            other_story="story:y",
            actor=StoryActor.MATTERS_PASS,
            trigger="a-1",
            at=_AT,
            note=4,
        )
        for sequence, change in ((3, StoryChange.NOTE_MOVED_OUT), (5, StoryChange.NOTE_MOVED_IN))
    )
    buffer = StringIO()
    story_inspection.render_story(
        Console(file=buffer, force_terminal=False, width=400),
        story_inspection.StoryRead(header, 0, (), log),
    )
    assert buffer.getvalue().splitlines()[-2:] == [
        f'  #3 {_AT.isoformat()} matters_pass: moved out note #4 to story "story:y" '
        '(triggered by activation "a-1")',
        f'  #5 {_AT.isoformat()} matters_pass: moved in note #4 from story "story:y" '
        '(triggered by activation "a-1")',
    ]


def test_every_change_has_a_rendering() -> None:
    assert set(story_inspection.CHANGE_TEXT) == set(StoryChange)


def test_every_decision_has_a_rendering() -> None:
    assert set(story_inspection.DECISION_TEXT) == set(StoryDecision)


def test_show_renders_a_decision_with_its_outcome_and_the_flag_by_identity() -> None:
    """ADR-0302 §8:2: a ``decided`` line names its outcome and the flag it answers."""
    header = StoryHeader(
        story_id="story:x",
        created_at=_AT,
        merged_into=None,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )

    def decided(sequence: int, flag: StoryFlagName, outcome: StoryDecision) -> StoryLogLine:
        return StoryLogLine(
            sequence=sequence,
            story_id="story:x",
            change=StoryChange.DECIDED,
            member=None,
            other_story=None,
            actor=StoryActor.MATTERS_PASS,
            trigger=None,
            at=_AT,
            answers=flag,
            outcome=outcome,
        )

    two_matters = StoryFlagName(
        story="story:x", version=11, flag=StoryFlag(kind=StoryFlagKind.TWO_MATTERS)
    )
    log = (
        StoryLogLine(
            sequence=1,
            story_id="story:x",
            change=StoryChange.CREATED,
            member=None,
            other_story=None,
            actor=StoryActor.OWNER,
            trigger=None,
            at=_AT,
        ),
        decided(9, _TIDY_UP_FLAG, StoryDecision.LEFT),
        decided(12, two_matters, StoryDecision.SPLIT),
        decided(14, StoryFlagName(activation="a-1"), StoryDecision.GROUPED),
    )
    buffer = StringIO()
    story_inspection.render_story(
        Console(file=buffer, force_terminal=False, width=400),
        story_inspection.StoryRead(header, 0, (), log),
    )
    assert buffer.getvalue().splitlines()[-3:] == [
        f"  #9 {_AT.isoformat()} matters_pass: decided left as they were, answering flag "
        'like_another naming story "story:y" raised by version 7 of story "story:x"',
        f"  #12 {_AT.isoformat()} matters_pass: decided split, answering flag two_matters "
        'raised by version 11 of story "story:x"',
        f"  #14 {_AT.isoformat()} matters_pass: decided grouped under a larger story, "
        'answering the flag on activation "a-1" linking it into several stories',
    ]


def test_an_id_cannot_forge_a_line_or_drive_the_terminal() -> None:
    hostile = 'story:a\nStory "forged"\x1b[2J\x9b\u2028end'
    rendered = story_inspection.quoted(hostile)
    assert rendered.isprintable()
    assert rendered == '"story:a\\nStory \\"forged\\"\\u001b[2J\\u009b\\u2028end"'


# --- the episode detail (§5:3) ------------------------------------------------------


def test_the_episode_detail_names_the_activations_stories(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine = _engine(_episode(_FROZEN), _episode(_OPEN, open_=True))
    older = _create(engine, _activation(_FROZEN))
    newer = _create(engine, _activation(_FROZEN), _activation(_OPEN))
    _wire(monkeypatch, engine)
    assert _invoke("episode", f"activation:{_FROZEN}")[0] == 0
    assert engine.calls[-1] == ("activation_stories", {"activation_id": _FROZEN})
    headers = asyncio.run(engine.activation_stories(_FROZEN))
    expected = ", ".join(f'"{header.story_id}"' for header in headers)
    assert {header.story_id for header in headers} == {older, newer}
    assert f"\nStories: {expected}\n" in output.getvalue()


def test_the_episode_detail_says_an_activation_belongs_to_no_story(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    _wire(monkeypatch, _engine(_episode(_OPEN, open_=True)))
    assert _invoke("episode", f"activation:{_OPEN}")[0] == 0
    assert "\nResponse: none yet\nStories: none\n" in output.getvalue()


def test_an_episode_with_no_activation_asks_for_no_stories(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine = _engine(_bare_episode("bare"))
    _wire(monkeypatch, engine)
    assert _invoke("episode", "bare")[0] == 0
    assert "\nStories: unavailable\n" in output.getvalue()
    assert "activation_stories" not in {method for method, _ in engine.calls}


def test_the_json_detail_asks_for_no_stories(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """``--json`` prints the canonical record and nothing else."""
    engine = _engine(_episode(_FROZEN))
    _create(engine, _activation(_FROZEN))
    _wire(monkeypatch, engine)
    assert _invoke("episode", f"activation:{_FROZEN}", "--json")[0] == 0
    assert "activation_stories" not in {method for method, _ in engine.calls}
    assert "Stories:" not in output.getvalue()


# --- the story commands (ADR-0300 §8) -----------------------------------------------


def _clear(output: StringIO) -> None:
    output.truncate(0)
    output.seek(0)


def test_note_adds_the_owners_note_and_summary_shows_it_pending(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """§8:3: the note is the owner's, written as given, and the summary shows it pending."""
    engine = _engine(_episode(_FROZEN))
    story = _create(engine, _activation(_FROZEN))
    _wire(monkeypatch, engine)
    code, _ = _invoke("story", "note", story, " Leaning against Saturday ")
    assert code == 0, output.getvalue()
    assert engine.calls[-1] == (
        "add_story_note",
        {"story_id": story, "text": " Leaning against Saturday ", "viewers": ONLY_YOU},
    )
    summary = asyncio.run(engine.story_summary(story))
    assert summary is not None
    (shown,) = summary.notes
    note = shown.note
    assert output.getvalue() == (
        f'Added note #{note.note_id} to story "{story}"; '
        "it is pending until the summary is next tidied.\n"
    )
    _clear(output)
    assert _invoke("story", "summary", story)[0] == 0
    assert output.getvalue().splitlines() == [
        f'Story "{story}"',
        "Never tidied: no summary has been written yet.",
        "Notes, newest first: 1",
        f"  #{note.note_id} {note.written_at.isoformat()} owner [pending]: "
        '" Leaning against Saturday "',
    ]


def test_a_refused_note_exits_non_zero_naming_where_the_story_went(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine = _engine(_episode(_FROZEN))
    absorbed = _create(engine, _activation(_FROZEN))
    kept = _create(engine, _activation(_FROZEN))
    assert asyncio.run(engine.merge_stories(absorbed, kept, viewers=ONLY_YOU)).refusal is None
    _wire(monkeypatch, engine)
    assert _invoke("story", "note", absorbed, "a note")[0] == 1
    assert output.getvalue() == (
        f'Refused (merged_story): story "{absorbed}" was merged into story "{kept}".\n'
    )


def test_summary_renders_the_tidied_summary_its_mark_and_its_notes_newest_first(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """ADR-0303 §10:2: outside content is labelled on the summary and on a note (§3:9)."""
    engine = _engine(_episode(_FROZEN), _episode(_OPEN, open_=True))
    story = _create(engine, _activation(_FROZEN), _activation(_OPEN))
    stories = engine.story_store
    emailed = asyncio.run(
        stories.append_note(
            story,
            "Riverside, per the campground's email",
            author=StoryNoteAuthor.PLANNING,
            written_during=_FROZEN,
            outside=True,
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
    )
    assert emailed.note is not None
    state = asyncio.run(stories.current_summary(story))
    assert state is not None
    written = asyncio.run(
        stories.write_summary(
            story,
            StorySummaryDraft(
                lines=(
                    StorySummaryLine(
                        text="A camping trip\nto Riverside, per the campground's email"
                    ),
                    StorySummaryLine(text="Booked Sunday"),
                ),
                took_in_notes=(emailed.note.note_id,),
                took_in_episodes=(_FROZEN,),
                outside=True,
                score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
            ),
            as_of=state.as_of,
        )
    )
    assert written.version is not None
    waiting = asyncio.run(
        stories.append_note(
            story,
            "Waiting on the canoe",
            author=StoryNoteAuthor.PLANNING,
            written_during=_OPEN,
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
        )
    )
    assert waiting.note is not None
    _wire(monkeypatch, engine)
    assert _invoke("story", "summary", story)[0] == 0, output.getvalue()
    assert output.getvalue().splitlines() == [
        f'Story "{story}"',
        f"Last tidied: {written.version.written_at.isoformat()} "
        f"(version {written.version.version})",
        "Summary: [outside content]",
        '  "A camping trip\\nto Riverside, per the campground\'s email"',
        '  "Booked Sunday"',
        "Notes, newest first: 2",
        f"  #{waiting.note.note_id} {waiting.note.written_at.isoformat()} planning "
        f'during activation "{_OPEN}" [pending]: "Waiting on the canoe"',
        f"  #{emailed.note.note_id} {emailed.note.written_at.isoformat()} planning "
        f'during activation "{_FROZEN}": [outside content] '
        '"Riverside, per the campground\'s email"',
    ]
    assert engine.calls[-1] == ("story_summary", {"story_id": story})


def test_summary_renders_a_withheld_summary_an_empty_one_and_the_notes_beyond_the_bound() -> None:
    """ADR-0303 §3:7, §5:3, §10:2: the reader is told what it is not shown."""
    header = StoryHeader(
        story_id="story:a",
        created_at=_AT,
        merged_into=None,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    for view, expected in (
        (
            StorySummaryView(story=header, version=4, tidied_at=_AT, withheld=True, more_notes=3),
            [
                "Summary: withheld from this reader.",
                "Notes, newest first: 3",
                "  and 3 older notes not shown.",
            ],
        ),
        (
            StorySummaryView(story=header, version=4, tidied_at=_AT, more_notes=1),
            ["Summary:", "  (no line)", "Notes, newest first: 1", "  and 1 older note not shown."],
        ),
    ):
        buffer = StringIO()
        story_inspection.render_summary(Console(file=buffer, force_terminal=False, width=400), view)
        assert buffer.getvalue().splitlines()[2:] == expected


def test_standing_renders_the_timeline_and_the_related_matters(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine = _engine(_episode(_FROZEN), _episode(_OPEN, open_=True))
    inner = _create(engine, _activation(_OPEN))
    outer = _create(engine, _story(inner), _activation(_FROZEN))
    _wire(monkeypatch, engine)
    assert _invoke("story", "standing", inner)[0] == 0, output.getvalue()
    assert engine.calls[-1] == ("story_standing", {"story_id": inner})
    assert output.getvalue().splitlines() == [
        f'Story "{inner}"',
        "What was done: nothing recorded.",
        "Timeline, most recent first:",
        f'  {_AT.isoformat()} activation "{_OPEN}" [in progress] [outside content]: '
        "no meaning understood",
        "Related matters:",
        f'  part of story "{outer}": 2 members',
    ]


def test_standing_renders_what_was_done_and_the_earlier_episodes() -> None:
    """What acting will fill (§8:1), rendered now so its shape is fixed."""
    buffer = StringIO()
    console = Console(file=buffer, force_terminal=False, width=400)
    header = StoryHeader(
        story_id="story:a",
        created_at=_AT,
        merged_into=None,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    standing = StoryStanding(
        story=header,
        done=(
            StoryStandingEffect(activation_id="a1", state=StoryEffectState.UNKNOWN, at=_AT),
            StoryStandingEffect(activation_id="a2", state=StoryEffectState.DONE, at=_AT),
        ),
        recent=tuple(
            StoryStandingEpisode(
                activation_id=f"r{index}",
                occurred_at=_AT,
                meaning="Asked about the canoe" if index == 0 else None,
                in_progress=False,
                outside=False,
            )
            for index in range(STORY_STANDING_RECENT)
        ),
        earlier=StoryStandingEarlier(episodes=1, first_at=_AT, last_at=_AT),
    )
    story_inspection.render_standing(console, standing)
    lines = buffer.getvalue().splitlines()
    assert lines[:6] == [
        'Story "story:a"',
        "What was done:",
        f'  Activation "a1": not known whether it took effect ({_AT.isoformat()})',
        f'  Activation "a2": took effect ({_AT.isoformat()})',
        "Timeline, most recent first:",
        f'  {_AT.isoformat()} activation "r0": "Asked about the canoe"',
    ]
    assert lines[6] == f'  {_AT.isoformat()} activation "r1": no meaning understood'
    assert lines[-2:] == [
        f"  Earlier: 1 episode, from {_AT.isoformat()} to {_AT.isoformat()}",
        "Related matters: none.",
    ]


def test_a_merged_story_summary_and_standing_show_only_where_it_went(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine = _engine(_episode(_FROZEN))
    absorbed = _create(engine, _activation(_FROZEN))
    kept = _create(engine, _activation(_FROZEN))
    assert asyncio.run(engine.merge_stories(absorbed, kept, viewers=ONLY_YOU)).refusal is None
    _wire(monkeypatch, engine)
    merged = f'Story "{absorbed}" was merged into story "{kept}".\n'
    assert _invoke("story", "summary", absorbed)[0] == 0
    assert output.getvalue() == merged
    _clear(output)
    assert _invoke("story", "standing", absorbed)[0] == 0
    assert output.getvalue() == merged
    _clear(output)
    assert _invoke("story", "summary", "story:absent")[0] == 1
    assert output.getvalue() == 'No story "story:absent".\n'
    _clear(output)
    assert _invoke("story", "standing", "story:absent")[0] == 1
    assert output.getvalue() == 'No story "story:absent".\n'


def test_move_names_activations_only_and_says_where_they_went(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine = _engine(_episode(_FROZEN), _episode(_OPEN, open_=True))
    source = _create(engine, _activation(_FROZEN), _activation(_OPEN))
    target = _create(engine, _activation(_OPEN))
    _wire(monkeypatch, engine)
    code, _ = _invoke("story", "move", f" {source} ", "--to", target, "-a", _FROZEN)
    assert code == 0, output.getvalue()
    assert engine.calls[-1] == (
        "move_story_members",
        {
            "story_id": source,
            "to": target,
            "members": (_activation(_FROZEN),),
            "notes": (),
            "viewers": ONLY_YOU,
        },
    )
    assert output.getvalue() == f'Moved to story "{target}"; 2 change-log lines appended.\n'
    _clear(output)
    assert _invoke("story", "move", source, "--to", target, "-a", _FROZEN)[0] == 1
    assert output.getvalue() == (
        f'Refused (not_a_member): activation "{_FROZEN}" is not a member of story "{source}".\n'
    )
    _clear(output)
    assert _invoke("story", "move", source, "--to", target)[0] == 1
    assert output.getvalue() == "Refused (no_members): no member was named.\n"


def _summary_refusals() -> list[tuple[StorySummaryRefusal, str]]:
    return [
        (
            StorySummaryRefusal(reason=StorySummaryRefusalReason.UNKNOWN_STORY, story_id="story:x"),
            'there is no story "story:x"',
        ),
        (
            StorySummaryRefusal(
                reason=StorySummaryRefusalReason.MERGED_STORY,
                story_id="story:x",
                merged_into="story:y",
            ),
            'story "story:x" was merged into story "story:y"',
        ),
        (
            StorySummaryRefusal(
                reason=StorySummaryRefusalReason.SUMMARY_MOVED_ON, story_id="story:x"
            ),
            'the summary of story "story:x" was written again since it was read',
        ),
        (
            StorySummaryRefusal(
                reason=StorySummaryRefusalReason.UNKNOWN_NOTE, story_id="story:x", note=7
            ),
            "there is no note #7",
        ),
        (
            StorySummaryRefusal(reason=StorySummaryRefusalReason.OVER_CAP, story_id="story:x"),
            'the summary of story "story:x" is over its cap of '
            f"{STORY_SUMMARY_CAP_CHARS} characters",
        ),
        (
            StorySummaryRefusal(
                reason=StorySummaryRefusalReason.NOT_HELD, story_id="story:x", activation="a-2"
            ),
            'story "story:x" does not hold activation "a-2"',
        ),
        (
            StorySummaryRefusal(
                reason=StorySummaryRefusalReason.NOT_HELD, story_id="story:x", note=9
            ),
            'story "story:x" does not hold note #9',
        ),
        (
            StorySummaryRefusal(reason=StorySummaryRefusalReason.ANOTHER_HOME, story_id="story:y"),
            'story "story:y" is of another home',
        ),
    ]


def test_every_summary_refusal_reason_has_a_rendering() -> None:
    covered = {refusal.reason for refusal, _ in _summary_refusals()}
    assert covered == set(StorySummaryRefusalReason)


@pytest.mark.parametrize(("refusal", "detail"), _summary_refusals())
def test_a_summary_refusal_names_its_reason_and_what_it_was_refused_over(
    refusal: StorySummaryRefusal, detail: str
) -> None:
    assert story_inspection.summary_refusal_text(refusal) == (
        f"Refused ({refusal.reason.value}): {detail}."
    )


def test_every_effect_state_and_relation_has_a_rendering() -> None:
    assert set(story_inspection.EFFECT_TEXT) == set(StoryEffectState)
    assert set(story_inspection.RELATION_TEXT) == set(StoryRelation)
