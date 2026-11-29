"""The matters pass: each flag decided once, and the decision recorded (ADR-0300 §9:3, ADR-0302 §5).

An operation on the assistant's own records, orchestration-local and not a Protocol,
of the tidy-up's kind: :class:`MattersPass` holds an injected ``StructuredCompleter`` and
the holder that binds the story store and the memory store to a run's sight
(:class:`~ai_assistant.orchestration.bound_stores.BoundStores`). Its changes are
background maintenance, not actions under ADR-0292 §12:1-§12:2, in the scope ADR-0300's
header gives, and it writes every one through the store with the actor ``matters_pass``.

**Which flags** (§5:1, ADR-0303 §8:1-§8:3). A tidy-up's flags are the only flags:
understanding linking one input to two stories is that many links, and the pass reads
no such flag. One run reads the store's records
(:func:`~ai_assistant.orchestration.story_flags.read_records`) and decides the flags no
``decided`` line answers, in the order they were raised, except that a flag whose
completion failed earlier in this process goes after every flag that has not: a reply
that never parses must not hold the front of the queue on every run. Each decision is
written through ``answers`` or ``leave_flag``, so it and the change it records stand
or fall together, and the store refuses a second answer to one flag whatever the
timing.

**A run for each domain** (ADR-0384 §4, §5). One run of the pass tends one domain, and
one firing of its row runs it once for each domain
:data:`~ai_assistant.orchestration.upkeep.UPKEEP_DOMAINS` names, the owner's first, the
runs sharing one budget, each with its own bound on completions. A run decides only the
flags every story of which, followed through merges, is of its domain: a flag one of
whose stories is of another domain, or is one the run's records do not hold, is decided
by no run, with no completion and nothing written for it, no ``decided`` or
``not_applied`` line and no flag left (§5:3). It changes only stories of its domain,
since it names only the stories the flag concerns, and a story its grouping mints takes
its domain (§4:1, ADR-0383 §4:5). A split or a move naming a member episode of another
home is a change naming a record of another domain, refused before the write as a check
refuses a reply, with nothing written (§4:2): ADR-0303 §8's ``not_applied`` records a
change *the store* refused, and no clause lets the pass's own refusal be recorded as one.
A story store's refusal of the change, ``another_home`` included, is recorded
``not_applied`` as every refusal other than the two below is. These checks are on what a
run writes, and take effect in every build (ADR-0383 §11:4).

**Through the run's sight** (ADR-0383 §6:8, §7:7, ADR-0384 §7:1). Every read and write of
a run, its finding of what is due included, is of the story store and the memory store
bound to the sight :func:`~ai_assistant.orchestration.upkeep.upkeep_run` makes once for
the run, from the domain it tends: no stage here makes or changes a sight (§9:2). So in a
build whose stores withhold, a run reads no story, log, version, note or episode of
another domain: the records it finds flags in, the episodes it shows and the decisions it
is shown are its domain's alone, and a story a decision concerns that its records do not
hold is neither shown nor counted (ADR-0384 §5:2, ADR-0383 §8:4). In the counting build
every read answers as the unbound store does and writes its count, its reader ``run``
(§11:1).

**Its stories as they now stand.** Each flag's stories, and the stories of the
decisions it is shown, are followed through merges by every story's header read when
the flag is decided, not by the run's first read, so a merge landing meanwhile neither
joins two stories nor parts one in the pass's eyes. A change landing after that is
later than the decision, as any change after one is, and the store places the
decision's lines on the stories as they stand in its own transaction (§3:4).

**By rule** (§5:3). A ``like_another`` flag whose two stories have since become one is
recorded ``left`` with no model call.

**Otherwise one completion** decides it: merge, split, move members or notes, group the
stories under a larger one, or leave them (ADR-0300 §9:3, ADR-0304 §9). The pass is
shown the stories the flag concerns, each with its summary, its newest notes and its
latest episodes, and the decisions recorded for those stories, first those whose flags
concern the same stories, then the rest, each group newest first, up to its bound
(§5:4). Its instruction says a flag raised again after a decision is decided as before
unless what came to those stories since bears on it (§5:5); it is a template
(ADR-0334), :data:`MATTERS_PASS_PROMPT`'s, which the composition root reads at start and
hands the pass, and this module keeps no copy of its text (§3:1). The pass writes no
diagnostic entry, so the version each completion sent is the one the start's log line
names (§8:3). Each episode is shown once,
under one label, with every story shown that holds it (#2775). The summary and every
note are quoted source data attributed by their records, never by their text (ADR-0303
§3:7): the summary as the tidy-up's, with its mark beside it, and each note by who wrote
it and its mark.

**The notes that go** (ADR-0303 §6, §8:7-§8:8). Each story is shown its notes, newest
first, up to a bound, each under a label of the run's, so a split or a move can name
the ones that go with it, the user's own notes included (#2771). The hub keeps of the
named notes only those the run showed held by the story the change moves from; any
other name is dropped before the write and counted. The store then moves exactly the
notes named, and no note by the activation it was written during. A merge names none:
it carries every note of the story absorbed.

**A move may name notes alone** (ADR-0304 §9), by label and no episode, so a note left
on the wrong story moves without an episode. Where every note it names is one the hub's
check drops, or it names none, it reaches the store with no member and no note and is
refused ``no_members``; where its notes survive the check but the story no longer holds
them by the write, it is refused ``no_notes``. Either way the flag is recorded
``not_applied``, as for any refusal below.

The reply names what it was shown by label, and the labels are the run's: each is
mapped back to the story, the activation or the note this run read, so a decision about
anything it was not shown cannot be written.

**The reply's decision** is one structured call's value, of :class:`MattersPassReply`,
read by ``core``'s one rule alone (ADR-0354 §3:4, §9:1). The shape is one closed object,
the prompt's: ``decision`` names the kind, and every kind's fields are optional in it
(§9:3). After the parse, the fields the reply set are read as that kind's shape, so a
decision missing a field its kind needs, or carrying another kind's field, is no
decision; another kind's field set to null carries nothing, and is passed over. A
returned ``invalid``, ``empty`` or ``cut`` is a reply that fails to parse, and a returned
``refused`` is raised as ``ModelContentFilterError``, where a provider's refusal raised
before (§9:2).

**A refusal** (§5:6, ADR-0303 §8:6). Where the store refuses the chosen change for a
reason other than ``unknown_flag`` or ``already_decided``, the stories stay as they are
and the flag is recorded ``not_applied``, which answers it as ``left`` does, so it is
not retried; on either of those two, nothing more is written for it. A reply that fails
to parse or a check is no decision: nothing is written, and the flag is decided on a
later run.

**One bounded run.** At most ``flags_per_run`` completions, and no new flag started
once the budget is spent, so a run overruns by at most one flag's work. The budget
starts once the flags are found, and the first flag is always started, so a store
whose reading outlasts the budget still has a flag decided on every run (#2770 is the
reading's own cost). A store or a provider error ends the run and propagates; what was
written before it stands, each decision being its own transaction.

**Not yet: an episode's notes** (ADR-0303 §8:9). They are read with their episode once
the phases' decision gives episodes notes (#2723), which binds no lane before then.

**It logs code-owned text only**: its counts, and for each refused completion whether
the parse or a check refused it and the code-owned problem, never a story id, a line,
a note, an episode's content or the reply's own text (ADR-0275 §8).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import StrEnum
from types import NoneType
from typing import TYPE_CHECKING, Annotated, Final, Literal, get_args

import structlog
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from pydantic.json_schema import SkipJsonSchema

from ai_assistant.core.episode_encoding import project_episode
from ai_assistant.core.errors import ModelContentFilterError
from ai_assistant.core.prompts import PromptDeclaration
from ai_assistant.core.types import (
    MAX_STORY_PAGE,
    EpisodicMemory,
    Message,
    Placement,
    RecordHome,
    ReplyFailure,
    Role,
    StoryActor,
    StoryDecision,
    StoryFlagKind,
    StoryMember,
    StoryMemberKind,
    StoryNoteAuthor,
    StoryRefusalReason,
)
from ai_assistant.orchestration.episode_reads import is_open_episode
from ai_assistant.orchestration.outside_content import (
    projected_assistants,
    projected_outside,
    projected_own,
)
from ai_assistant.orchestration.reply_keys import shape_keys
from ai_assistant.orchestration.stories import episode_address, summary_score
from ai_assistant.orchestration.story_flags import (
    StoryRecords,
    read_headers,
    read_records,
    reread,
)
from ai_assistant.orchestration.story_privacy import activation_of
from ai_assistant.orchestration.upkeep import UPKEEP_DOMAINS, FiringBudget, upkeep_run

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from datetime import timedelta

    from ai_assistant.core.prompts import PromptTemplate
    from ai_assistant.core.protocols import MemoryStore, StoryStore, StructuredCompleter
    from ai_assistant.core.types import (
        EpisodeProjection,
        StoryEntry,
        StoryFlagName,
        StoryNote,
        StoryNoteId,
        StoryOutcome,
        StorySummary,
        StorySummaryState,
    )
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores
    from ai_assistant.orchestration.story_flags import RaisedFlag, RecordedDecision
    from ai_assistant.orchestration.upkeep import UpkeepRun

__all__ = ["MATTERS_PASS_PROMPT", "MattersPass", "MattersPassReply", "MattersPassReport"]

_log = structlog.get_logger(__name__)

_ACTOR: Final = StoryActor.MATTERS_PASS

#: The two refusals on which the pass writes nothing more for a flag (§5:6): the store
#: holds no such flag, or a decision already answers it.
_ANSWERED: Final = frozenset({StoryRefusalReason.UNKNOWN_FLAG, StoryRefusalReason.ALREADY_DECIDED})


@dataclass(frozen=True, slots=True)
class MattersPassReport:
    """What one run did, in code-owned counts. Never persisted or carried on the wire.

    Attributes:
        flags: The flags no ``decided`` line answered when the run read the store.
        waiting: Always 0. No flag waits for an episode any more, because
            understanding raises none (ADR-0303 §8:1); the count stays because the
            engine's trace of a run reads it.
        left_by_rule: Flags recorded ``left`` without a model call (§5:3).
        decided: Flags a completion decided and the store recorded, ``left`` included.
        left_after_refusal: Flags recorded ``not_applied`` because the store refused
            the change a completion chose (ADR-0303 §8:6), under the name the engine's
            trace of a run reads.
        refused: Completions whose reply failed to parse or a check: nothing written.
        raced: Flags the store answered ``unknown_flag`` or ``already_decided`` for,
            or whose stories could no longer be read as the run read them: nothing
            more written.
        notes_dropped: Notes a split or a move named that the run did not show held
            by the story the change moves from, dropped before the write (§8:8).
        exhausted: Whether the run reached every flag it found, rather than stopping
            at its budget or its bound on completions.
    """

    flags: int = 0
    waiting: int = 0
    left_by_rule: int = 0
    decided: int = 0
    left_after_refusal: int = 0
    refused: int = 0
    raced: int = 0
    notes_dropped: int = 0
    exhausted: bool = True


@dataclass(slots=True)
class _Tally:
    """A run's counts as it goes; frozen into :class:`MattersPassReport` at the end."""

    flags: int = 0
    left_by_rule: int = 0
    decided: int = 0
    not_applied: int = 0
    refused: int = 0
    raced: int = 0
    notes_dropped: int = 0
    exhausted: bool = True

    def count(self, result: _Result) -> None:
        """Count one flag's result."""
        match result:
            case _Result.LEFT_BY_RULE:
                self.left_by_rule += 1
            case _Result.DECIDED:
                self.decided += 1
            case _Result.NOT_APPLIED:
                self.not_applied += 1
            case _Result.REFUSED:
                self.refused += 1
            case _Result.RACED:
                self.raced += 1

    def report(self) -> MattersPassReport:
        """The counts, frozen."""
        return MattersPassReport(
            flags=self.flags,
            left_by_rule=self.left_by_rule,
            decided=self.decided,
            left_after_refusal=self.not_applied,
            refused=self.refused,
            raced=self.raced,
            notes_dropped=self.notes_dropped,
            exhausted=self.exhausted,
        )


class _Result(StrEnum):
    """What deciding one flag came to."""

    LEFT_BY_RULE = "left_by_rule"
    DECIDED = "decided"
    NOT_APPLIED = "not_applied"
    REFUSED = "refused"
    RACED = "raced"


@dataclass(slots=True)
class _Run:
    """One run's state: its domain, its bound stores, the records as last read, counts.

    The stores are bound to the run's sight, once for the run (ADR-0383 §7:7).
    """

    tends: RecordHome
    stories: Bound[StoryStore]
    memory: Bound[MemoryStore]
    records: StoryRecords
    tally: _Tally = field(default_factory=_Tally)
    calls: int = 0


# --- the instruction ---------------------------------------------------------------

#: The matters pass's prompt (ADR-0334 §2): the system message of each flag's completion
#: is the template ``matters_pass.txt`` shipped beside this module, or the owner's override
#: of it, which the composition root reads and hands the pass (§3:5). It names no flag and
#: no value. The rendered request and every check on a reply stay here, whatever a
#: template says (§1:3, §7:2).
#:
#: **What the instruction must say**, which binds the default and every override alike
#: (ADR-0334 §7:1), and which a promotion's review reads it against (§7:3): that a flag
#: raised again after a decision is decided as before unless what came to those stories
#: since bears on it (ADR-0302 §5:5). For the rest — the role, the quoted data and who
#: wrote it, the labels, the five decisions and the notes that go with them, and the
#: reply's shapes — the constant it replaced cited no clause.
MATTERS_PASS_PROMPT: Final = PromptDeclaration(
    name="matters_pass", package="ai_assistant.orchestration"
)

#: Who wrote a note, as the pass renders it: the note's own record of its author,
#: never a reading of its text (ADR-0303 §3:7). A note the user wrote directly is read
#: as what the user says through the assistant is (§2:6).
_NOTE_AUTHOR_TEXT: Final = {
    StoryNoteAuthor.PLANNING: "the assistant, while working on this matter",
    StoryNoteAuthor.TIDY_UP: "the assistant, tidying this story's summary",
    StoryNoteAuthor.OWNER: "the user, writing on this story directly: the user's own words",
}
#: Who wrote the summary, by its record: the tidy-up, which alone writes one (ADR-0303 §3:7).
_SUMMARY_AUTHOR_TEXT: Final = "the assistant, tidying this story's summary"
#: A marked summary's mark (ADR-0303 §3:4), said of the summary because a line carries none.
_SUMMARY_OUTSIDE_TEXT: Final = (
    "some of this summary rests on outside content: what a source reported, never something "
    "the user said; its lines' own words say which"
)
_OUTSIDE_TEXT: Final = (
    "rests on outside content: what a source reported, never something the user said"
)
_NO_SUMMARY: Final = "missing: no summary has been written for this story yet"


# --- the reply -----------------------------------------------------------------------


class _Leave(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    decision: Literal["leave"]


class _Merge(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    decision: Literal["merge"]
    story: str
    into: str


class _Split(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    decision: Literal["split"]
    story: str
    episodes: tuple[str, ...] = Field(min_length=1)
    notes: tuple[str, ...] = ()


class _Move(BaseModel):
    """A move: its episodes may be none where it names notes alone (ADR-0304 §9)."""

    model_config = ConfigDict(frozen=True, extra="ignore")
    decision: Literal["move"]
    source: str = Field(alias="from")
    to: str
    episodes: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()


class _Group(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    decision: Literal["group"]
    stories: tuple[str, ...] = Field(min_length=1)
    under: str | None


#: A decision's shapes, each the fields its kind reads (ADR-0300 §9:3, ADR-0304 §9). A
#: reply's decision is read as one of them after the parse; a key a shape does not name is
#: another kind's, and is judged before it is (:func:`_decided`).
_Proposed = Annotated[_Leave | _Merge | _Split | _Move | _Group, Field(discriminator="decision")]
_PROPOSED: Final[TypeAdapter[_Leave | _Merge | _Split | _Move | _Group]] = TypeAdapter(_Proposed)

#: Each kind's shape, by the ``decision`` that names it.
_KINDS: Final[Mapping[str, type[BaseModel]]] = {
    "leave": _Leave,
    "merge": _Merge,
    "split": _Split,
    "move": _Move,
    "group": _Group,
}


class MattersPassReply(BaseModel):
    """The matters pass's reply shape (ADR-0354 §9:1, §9:3): one closed object, the prompt's.

    ``decision`` names the kind, and each kind's fields are optional here, under the
    names the prompt asks for: the kinds are told apart by ``decision``, and each kind's
    fields are read as its own shape after the parse (:func:`_decided`). The schema sent
    for it names these fields and no other, and carries no text (§3:2). It admits null
    only where the prompt writes one, a group's ``under``; a field left out is unset.
    """

    model_config = ConfigDict(frozen=True, extra="ignore")
    decision: Literal["leave", "merge", "split", "move", "group"]
    story: str | SkipJsonSchema[None] = None
    into: str | SkipJsonSchema[None] = None
    episodes: tuple[str, ...] | SkipJsonSchema[None] = None
    notes: tuple[str, ...] | SkipJsonSchema[None] = None
    source: str | SkipJsonSchema[None] = Field(default=None, alias="from")
    to: str | SkipJsonSchema[None] = None
    stories: tuple[str, ...] | SkipJsonSchema[None] = None
    under: str | None = None


def _holds_null(shape: type[BaseModel]) -> frozenset[str]:
    """The keys ``shape`` reads null as a value of, rather than as nothing."""
    return frozenset(
        field.alias or name
        for name, field in shape.model_fields.items()
        if NoneType in get_args(field.annotation)
    )


#: The keys each kind reads null as a value of: a group's ``under``, a new story.
_NULL_VALUES: Final[Mapping[str, frozenset[str]]] = {
    decision: _holds_null(shape) for decision, shape in _KINDS.items()
}


class _Refused(Exception):  # noqa: N818 — a control-flow signal inside the checks, never raised out
    """A check failed: the reply is no decision, carrying which check."""


class _Unparsed(_Refused):
    """The reply holds no one decision, carrying why: code-owned text, never the reply's."""


def _decided(reply: MattersPassReply) -> _Leave | _Merge | _Split | _Move | _Group:
    """The decision ``reply`` states, read as its kind's shape: never one of two kinds.

    The fields the reply set are read as the shape of the kind its ``decision`` names.
    One that kind's shape does not name is another kind's, such as a split naming a story
    to move ``to`` or a merge naming notes (ADR-0303 §6:3), and makes the reply no
    decision, as an object mixing two decisions always has been, so a field is never
    dropped to turn one decision into another. A field set to null carries nothing and is
    passed over, unless the kind reads null as a value, as a group's ``under`` names a
    new story: a provider that writes every property it was sent writes null in the
    fields a kind leaves out.

    Raises:
        _Unparsed: If the reply carries another kind's field, or its kind's shape refuses
            what it set.
    """
    own = shape_keys(_KINDS[reply.decision])
    nulls = _NULL_VALUES[reply.decision]
    carried = {
        key: value
        for key, value in reply.model_dump(mode="json", by_alias=True, exclude_unset=True).items()
        if value is not None or key in nulls
    }
    if carried.keys() - own:
        msg = "the reply's decision carries another decision's field"
        raise _Unparsed(msg)
    try:
        return _PROPOSED.validate_python(carried)
    except ValidationError:
        msg = "the reply's decision is not of its kind's shape"
        raise _Unparsed(msg) from None


# --- what one flag's run read --------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Episode:
    """One frozen member episode shown, once, with every story shown that holds it.

    ``linked`` pairs each such story with when the episode was linked to it, in the
    order the stories are shown.
    """

    activation_id: str
    home: RecordHome
    linked: tuple[tuple[str, str], ...]
    projection: EpisodeProjection
    #: Its record's score, which what the run writes is met with (ADR-0393 §4:3); nothing
    #: of it is shown.
    placement: Placement

    def held_by(self, story_id: str) -> bool:
        """Whether ``story_id`` is among the stories shown holding it."""
        return any(held == story_id for held, _ in self.linked)

    def rendering(self, label: str, story_labels: Mapping[str, str]) -> dict[str, object]:
        """The episode under its label, attributed by its record (ADR-0098 §2)."""
        projection = self.projection
        source = "a channel the record does not name"
        if projection.channel is not None:
            source = f"{projection.channel.channel_type}:{projection.channel.instance_id}"
        rendered: dict[str, object] = {
            "label": label,
            "item": (
                f"a report received on {source}, never something the user said"
                if projected_outside(projection)
                else f"an exchange with the user on {source}"
                if projected_own(projection)
                else f"work the assistant scheduled, run on {source}, never something the user said"
                if projected_assistants(projection)
                else f"an episode on {source}"
            ),
            "occurred_at": projection.occurred_at.isoformat(),
            "held_by": [
                {"story": story_labels[story_id], "linked_at": linked_at}
                for story_id, linked_at in self.linked
            ],
        }
        if projection.input is not None:
            rendered["the_users_own_input"] = projection.input.text
        if projection.meaning is not None:
            rendered["understood_then"] = {
                "provisional": "what the assistant understood then, not an established fact",
                "meaning": projection.meaning,
            }
        if projection.response is not None:
            rendered["assistants_reply"] = projection.response.text
        if projected_outside(projection) or projection.derived_from_external:
            rendered["outside_content"] = _OUTSIDE_TEXT
        return rendered


@dataclass(frozen=True, slots=True)
class _Story:
    """One story the flag concerns, as the run read it.

    ``notes`` are the notes shown of it, newest first, up to the pass's bound, and
    ``notes_held`` how many it held when they were read (ADR-0303 §8:7).
    ``activations`` are its activation members whose episode the run's bound memory
    store gave back, in link order: a member whose episode it does not give back,
    withheld or no longer held, is neither shown nor counted (ADR-0384 §5:2).
    ``shown_score`` is the score of what the run is shown of the story itself: the meet
    of its own and its summary version's (ADR-0393 §4:3); nothing of it is shown.
    """

    story_id: str
    state: StorySummaryState
    activations: tuple[StoryEntry, ...]
    holds: frozenset[str]
    notes: tuple[StoryNote, ...]
    notes_held: int
    shown_score: Placement


@dataclass(slots=True)
class _Reading:
    """Everything one flag's run read, under the labels it renders.

    Notes are labelled N1, N2 and so on in the order they are shown, each story's
    newest first, a story at a time: ``notes`` maps each label to the story it was
    shown under and the note's id.
    """

    flag: RaisedFlag
    #: The score of the version that raised the flag shown, which the run's writes for it
    #: are written from (ADR-0393 §4:3); nothing of it is shown.
    flag_score: Placement
    tends: RecordHome
    stories: dict[str, _Story]
    episodes: dict[str, _Episode]
    decisions: tuple[RecordedDecision, ...]
    concerns: dict[RecordedDecision, tuple[str, ...]]
    notes: dict[str, tuple[str, StoryNoteId]] = field(init=False)
    _story_labels: dict[str, str] = field(init=False)
    _episode_labels: dict[str, str] = field(init=False)
    _note_labels: dict[StoryNoteId, str] = field(init=False)

    def __post_init__(self) -> None:
        self._story_labels = {story.story_id: label for label, story in self.stories.items()}
        self._episode_labels = {
            episode.activation_id: label for label, episode in self.episodes.items()
        }
        self.notes = {}
        self._note_labels = {}
        for story in self.stories.values():
            for note in story.notes:
                # A note is held by one story; one read under two, moved between the
                # two stories' reads, is shown under the first alone.
                if note.note_id not in self._note_labels:
                    label = f"N{len(self.notes) + 1}"
                    self.notes[label] = (story.story_id, note.note_id)
                    self._note_labels[note.note_id] = label

    def story_label(self, story_id: str) -> str | None:
        """The label a story is shown under, or ``None`` for one not shown."""
        return self._story_labels.get(story_id)

    def written_from(self) -> Placement:
        """The meet of the scores of every record the completion was shown (ADR-0393 §4:3).

        The version that raised the flag shown, each story it concerns, met with the
        version that wrote the summary shown of it, each note shown and each episode
        shown: what a story the run mints for this flag is written from (ADR-0390 §3:3,
        ADR-0217 §3's every input supplied).
        """
        return Placement.narrowest_of(
            (
                self.flag_score,
                *(story.shown_score for story in self.stories.values()),
                *(note.placement for story in self.stories.values() for note in story.notes),
                *(episode.placement for episode in self.episodes.values()),
            )
        )

    def payload(self) -> dict[str, object]:
        """The one JSON object the model is shown."""
        return {
            "flag": self._flag(),
            "stories": [self._story(label, story) for label, story in self.stories.items()],
            "episodes": [
                episode.rendering(label, self._story_labels)
                for label, episode in self.episodes.items()
            ],
            "decisions": [self._decision(decision) for decision in self.decisions],
        }

    def _flag(self) -> dict[str, object]:
        name = self.flag.name
        # A tidy-up's flags are the only flags (ADR-0303 §8:3).
        assert name.flag is not None  # noqa: S101 — StoryRecords.flags reads no other
        labels = list(self.stories)
        # The story that raised a tidy-up's flag comes first among those it concerns,
        # followed through any merge since (§2:3).
        raised_by = labels[0]
        rendered: dict[str, object] = {"raised_at": self.flag.at.isoformat()}
        if name.flag.kind is StoryFlagKind.TWO_MATTERS:
            rendered["kind"] = "two_matters"
            rendered["says"] = (
                f"a tidy-up of {raised_by}'s summary judged that it looks like two matters"
            )
        else:
            other = labels[-1]
            rendered["kind"] = "like_another"
            rendered["says"] = (
                f"a tidy-up of {raised_by}'s summary judged that it looks like the same matter "
                f"as {other}"
            )
        return rendered

    def _story(self, label: str, story: _Story) -> dict[str, object]:
        pending = {note.note_id for note in story.state.pending_notes}
        # A note read under two stories, moved between their reads, is shown once.
        labelled = ((self._note_labels[note.note_id], note) for note in story.notes)
        notes = [
            _note(shown, note, pending=note.note_id in pending)
            for shown, note in labelled
            if self.notes[shown][0] == story.story_id
        ]
        # The labels of the episodes shown that it holds, in its own link order.
        episodes = [
            self._episode_labels[entry.member.id]
            for entry in story.activations
            if entry.member.id in self._episode_labels
        ]
        return {
            "label": label,
            "its_summary": _summary(story.state.summary),
            "notes": notes,
            "notes_not_shown": story.notes_held - len(notes),
            "episodes": episodes,
            "episodes_not_shown": len(story.activations) - len(episodes),
            "holds_these_stories": [
                other for other, held in self.stories.items() if held.story_id in story.holds
            ],
        }

    def _decision(self, decision: RecordedDecision) -> dict[str, object]:
        concerns = self.concerns[decision]
        shown = [label for story_id in concerns if (label := self.story_label(story_id))]
        return {
            "outcome": decision.outcome.value,
            "flag": _kind(decision.flag),
            "stories_its_flag_concerns": shown,
            "other_stories_its_flag_concerns": len(concerns) - len(shown),
            "recorded_at": decision.at.isoformat(),
        }


def _kind(name: StoryFlagName) -> str:
    """A flag's kind, as the pass shows and logs it: code-owned, naming no story."""
    return "one_input_in_several_stories" if name.flag is None else name.flag.kind.value


def _summary(summary: StorySummary | None) -> dict[str, object] | str:
    """The summary, attributed by its record as the tidy-up's (ADR-0303 §3:7).

    A line carries no mark of its own (§2:7): the summary's mark is rendered beside its
    lines, and the lines' words say which part it is.
    """
    if summary is None:
        return _NO_SUMMARY
    rendered: dict[str, object] = {
        "written_by": _SUMMARY_AUTHOR_TEXT,
        "written_at": summary.written_at.isoformat(),
        "lines": [line.text for line in summary.lines],
    }
    if summary.outside:
        rendered["outside_content"] = _SUMMARY_OUTSIDE_TEXT
    return rendered


def _note(label: str, note: StoryNote, *, pending: bool) -> dict[str, object]:
    """A note under its label, attributed by its record (ADR-0303 §3:7)."""
    rendered: dict[str, object] = {
        "label": label,
        "written_by": _NOTE_AUTHOR_TEXT[note.author],
        "written_at": note.written_at.isoformat(),
        "pending": pending,
        "text": note.text,
    }
    if note.outside:
        rendered["outside_content"] = _OUTSIDE_TEXT
    return rendered


# --- the decision, checked ------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Choice:
    """A checked decision, every label mapped back to what the run read."""

    decision: str
    story: str | None = None
    to: str | None = None
    episodes: tuple[str, ...] = ()
    stories: tuple[str, ...] = ()
    notes: tuple[StoryNoteId, ...] = ()
    notes_dropped: int = 0


def _notes_of(
    reading: _Reading, story_id: str, labels: Sequence[str]
) -> tuple[tuple[StoryNoteId, ...], int]:
    """ADR-0303 §8:8: the notes named that the run showed held by ``story_id``.

    A name that is not one, a label of another story's note or one the run never
    showed, is dropped before the write rather than refusing the reply: the store
    passes such a note over in any case (§6:2), and the change it goes with stands.

    Returns:
        The notes kept, each once, in the order named, and how many names were dropped.
    """
    kept: dict[StoryNoteId, None] = {}
    dropped = 0
    for label in labels:
        shown = reading.notes.get(label)
        if shown is None or shown[0] != story_id:
            dropped += 1
            continue
        kept.setdefault(shown[1])
    return tuple(kept), dropped


def _story_of(reading: _Reading, label: str) -> str:
    story = reading.stories.get(label)
    if story is None:
        msg = "the reply names a story this run did not show"
        raise _Refused(msg)
    return story.story_id


def _episodes_of(reading: _Reading, story_id: str, labels: Sequence[str]) -> tuple[str, ...]:
    chosen: dict[str, None] = {}
    for label in labels:
        episode = reading.episodes.get(label)
        if episode is None or not episode.held_by(story_id):
            msg = "the reply names an episode this run did not show held by that story"
            raise _Refused(msg)
        if episode.home != reading.tends:
            # ADR-0384 §4:2: a change naming a record of another domain is refused, and
            # nothing of it is written.
            msg = "the reply names an episode of another domain than the run tends"
            raise _Refused(msg)
        chosen.setdefault(episode.activation_id)
    return tuple(chosen)


def _checked(proposed: _Leave | _Merge | _Split | _Move | _Group, reading: _Reading) -> _Choice:
    """The reply as a decision about the stories the run showed.

    Raises:
        _Refused: If it names anything the run did not show, or a change no store
            could make of what it names.
    """
    match proposed:
        case _Leave():
            return _Choice("leave")
        case _Merge(story=story, into=into):
            absorbed, kept = _story_of(reading, story), _story_of(reading, into)
            if absorbed == kept:
                msg = "a merge names one story on both sides"
                raise _Refused(msg)
            return _Choice("merge", story=absorbed, to=kept)
        case _Split(story=story, episodes=episodes, notes=notes):
            split = _story_of(reading, story)
            moved = _episodes_of(reading, split, episodes)
            going, dropped = _notes_of(reading, split, notes)
            return _Choice("split", story=split, episodes=moved, notes=going, notes_dropped=dropped)
        case _Move(source=source, to=to, episodes=episodes, notes=notes):
            moved_from, moved_to = _story_of(reading, source), _story_of(reading, to)
            if moved_from == moved_to:
                msg = "a move names one story on both sides"
                raise _Refused(msg)
            moved = _episodes_of(reading, moved_from, episodes)
            going, dropped = _notes_of(reading, moved_from, notes)
            return _Choice(
                "move",
                story=moved_from,
                to=moved_to,
                episodes=moved,
                notes=going,
                notes_dropped=dropped,
            )
        case _Group(stories=stories, under=under):
            grouped = tuple(dict.fromkeys(_story_of(reading, label) for label in stories))
            larger = None if under is None else _story_of(reading, under)
            if larger in grouped:
                msg = "a grouping puts a story under itself"
                raise _Refused(msg)
            if larger is None and len(grouped) < 2:  # noqa: PLR2004 — a new larger story groups two or more
                msg = "a grouping under a new story names fewer than two stories"
                raise _Refused(msg)
            return _Choice("group", to=larger, stories=grouped)


# --- the operation -------------------------------------------------------------------


class MattersPass:
    """Decide each flag on the stories once, and record it (ADR-0300 §9:3, ADR-0302 §5).

    It holds the provider, the holder that binds the story store and the memory store to
    each run's sight, and its bounds. It is not a Protocol.
    """

    def __init__(  # noqa: PLR0913 — the two injected seams, the six bounds and the prompt
        self,
        *,
        model: StructuredCompleter,
        stores: BoundStores,
        excerpt_chars: int,
        flags_per_run: int,
        decisions: int,
        episodes: int,
        notes: int,
        budget: timedelta,
        prompt: PromptTemplate,
    ) -> None:
        """Wire the pass to its seams and its bounds.

        Args:
            model: The structured seam each flag's one completion is made through
                (ADR-0354 §9:1).
            stores: The holder giving the story store it reads and writes, and the
                memory store the episodes it shows are read from, each bound to a run's
                sight (ADR-0383 §7:7, ADR-0384 §7:1).
            excerpt_chars: The bound, in characters, on each episode's input and reply.
            flags_per_run: The most completions one run makes, each domain's run its own.
            decisions: The most recorded decisions one flag's completion is shown
                (ADR-0302 §5:4).
            episodes: The most member episodes shown of each story, its latest links.
            notes: The most notes shown of each story, its newest, each under a label
                a split or a move may name (ADR-0303 §8:7).
            budget: How long one firing's runs, one for each domain, may spend together
                before they start no new flag but each run's first.
            prompt: The template of :data:`MATTERS_PASS_PROMPT`, default or override, as
                the composition root read it at start (ADR-0334 §3:5).

        Raises:
            ValueError: If a bound is out of range, or ``prompt`` is not a template of
                :data:`MATTERS_PASS_PROMPT`.
        """
        if (
            excerpt_chars < 1
            or flags_per_run < 1
            or decisions < 0
            or episodes < 1
            or notes < 0
            or budget.total_seconds() <= 0
        ):
            msg = "the matters pass's bounds are positive"
            raise ValueError(msg)
        if prompt.declaration != MATTERS_PASS_PROMPT:
            msg = "the matters pass renders the matters_pass prompt (ADR-0334 §2)"
            raise ValueError(msg)
        self._prompt = prompt
        self._model = model
        self._stores = stores
        self._excerpt_chars = excerpt_chars
        self._flags_per_run = flags_per_run
        self._decisions = decisions
        self._episodes = episodes
        self._notes = notes
        self._budget = budget
        # Each domain's run's own failures: one run never forgets another's.
        self._failures: dict[RecordHome, dict[StoryFlagName, int]] = {}

    async def run(self) -> MattersPassReport:
        """Decide the flags no decision answers, a bounded run for each domain.

        One run for each of :data:`~ai_assistant.orchestration.upkeep.UPKEEP_DOMAINS`,
        in that order, each deciding only the flags of its domain (ADR-0384 §5) and
        reading by its own sight. **Discovery, then deciding.** A run reads the records
        its bound store gives back, version logs included, where a tidy-up's flags are
        recorded. Only then does the firing's
        budget start, so a store whose reading outlasts the budget still decides a flag
        on every run, each run's first flag is always started, and a run that finds no
        flag of its domain spends none of it and makes no completion.

        Returns:
            What the runs did, their counts added together.

        Raises:
            StoryStoreError: If the story store cannot be read or written.
            MemoryStoreError: If the memory store cannot be read.
            ModelError: Propagated unwrapped from the provider.
        """
        budget = FiringBudget(self._budget)
        runs = [await self._tend(upkeep_run(domain), budget) for domain in UPKEEP_DOMAINS]
        report = MattersPassReport(
            flags=sum(run.flags for run in runs),
            left_by_rule=sum(run.left_by_rule for run in runs),
            decided=sum(run.decided for run in runs),
            left_after_refusal=sum(run.left_after_refusal for run in runs),
            refused=sum(run.refused for run in runs),
            raced=sum(run.raced for run in runs),
            notes_dropped=sum(run.notes_dropped for run in runs),
            exhausted=all(run.exhausted for run in runs),
        )
        _log.info(
            "matters_pass",
            stage="matters_pass",
            flags=report.flags,
            left_by_rule=report.left_by_rule,
            decided=report.decided,
            not_applied=report.left_after_refusal,
            refused=report.refused,
            raced=report.raced,
            notes_dropped=report.notes_dropped,
            exhausted=report.exhausted,
        )
        return report

    async def _tend(self, upkeep: UpkeepRun, budget: FiringBudget) -> MattersPassReport:
        """One run, tending its domain by its sight: its flags, under the firing's budget."""
        tends = upkeep.tends
        stories = self._stores.stories(upkeep.sight)
        run = _Run(
            tends=tends,
            stories=stories,
            memory=self._stores.memory(upkeep.sight),
            records=await read_records(stories, versions=True),
        )
        answered = run.records.decided()
        undecided = [
            flag
            for flag in run.records.flags()
            if flag.name not in answered
            and _within(run.records, run.records.concerned(flag.name), tends)
        ]
        # A flag decided elsewhere, or by an earlier run, is forgotten here too.
        names = {flag.name for flag in undecided}
        failures = {name: n for name, n in self._failures.get(tends, {}).items() if name in names}
        self._failures[tends] = failures
        # Stable: the raised order holds among flags that have failed equally often.
        undecided.sort(key=lambda flag: failures.get(flag.name, 0))
        run.tally.flags = len(undecided)
        if undecided:
            budget.start()
        for index, flag in enumerate(undecided):
            if index and budget.spent():
                run.tally.exhausted = False
                break
            await self._one(run, flag)
        return run.tally.report()

    async def _one(self, run: _Run, flag: RaisedFlag) -> None:
        """Decide one flag, by rule or by a completion.

        Its stories are followed through merges by every story's header as the store
        holds it now, not as the run's discovery read it, so a merge since does not
        make two stories look like one, or one look like two (§5:3), and the decisions
        it is shown are placed by the same headers (§3:6).
        """
        tally = run.tally
        concerned = await self._concerned(run, flag)
        if not _within(run.records, concerned, run.tends):
            # ADR-0384 §5:3: one of its stories is now of another domain, so this run
            # decides nothing of it and writes nothing for it. The store refuses a merge
            # across homes, so only a record already in error reaches here.
            tally.count(_Result.RACED)
            return
        if _together(flag.name, concerned):
            # ADR-0393 §4:3, §4:5: the decision is written from the flag, which the version
            # that raised it records, so its score is met into each story decided on.
            left = await run.stories.leave_flag(
                flag.name, actor=_ACTOR, placement=_flag_score(run, flag.name)
            )
            tally.count(_Result.LEFT_BY_RULE if left.refusal is None else _Result.RACED)
            return
        if run.calls >= self._flags_per_run:
            tally.exhausted = False
            return
        run.calls += 1
        # The decisions it is shown are read from the logs of these stories, and of every
        # story merged into them, as they now are: a decision this run made by rule, or
        # another writer's since, is among them.
        run.records = await reread(run.records, run.stories, concerned)
        result, touched = await self._decide(run, flag, concerned)
        tally.count(result)
        failures = self._failures.setdefault(run.tends, {})
        if result is _Result.REFUSED:
            failures[flag.name] = failures.get(flag.name, 0) + 1
        else:
            failures.pop(flag.name, None)
        if touched:
            run.records = await reread(run.records, run.stories, touched)

    async def _concerned(self, run: _Run, flag: RaisedFlag) -> tuple[str, ...]:
        """The stories ``flag`` concerns, through every merge as the headers now stand.

        Every header is read again, a page at a time, and the run's records take them,
        so whatever else this flag's decision reads of where a story went agrees.
        """
        run.records = run.records.with_headers(await read_headers(run.stories))
        return tuple(dict.fromkeys(run.records.followed(raised) for raised in flag.raised))

    async def _decide(
        self, run: _Run, flag: RaisedFlag, concerned: Sequence[str]
    ) -> tuple[_Result, tuple[str, ...]]:
        """Decide one flag by one completion, and write what it decided.

        Returns:
            What it came to, and the stories whose records it changed, to read again.
        """
        reading = await self._reading(run, flag, concerned)
        if reading is None:
            return _Result.RACED, ()
        reply = await self._model.complete_structured(
            [
                Message(role=Role.SYSTEM, content=self._prompt.render()),
                Message(role=Role.USER, content=json.dumps(reading.payload(), ensure_ascii=True)),
            ],
            MattersPassReply,
        )
        if reply.failure is ReplyFailure.REFUSED:
            # ADR-0354 §9:2: where a provider's raised refusal lands, the run's end.
            msg = "the provider refused the matters pass's completion (ADR-0354 §9:2)"
            raise ModelContentFilterError(msg)
        try:
            if reply.value is None:
                msg = f"the reply is {reply.failure}"
                raise _Unparsed(msg)
            choice = _checked(_decided(reply.value), reading)
        except _Refused as refused:
            # Code-owned text only: which of the parse or a check refused the reply,
            # and why, never the reply's own words or anything it was shown (#2778).
            _log.info(
                "matters_pass_refused",
                stage="matters_pass",
                flag=_kind(flag.name),
                failed="parse" if isinstance(refused, _Unparsed) else "check",
                problem=str(refused),
            )
            return _Result.REFUSED, ()
        run.tally.notes_dropped += choice.notes_dropped
        return await _settled(
            run.stories,
            flag.name,
            concerned,
            await _apply(run, flag.name, choice, reading),
            reading,
        )

    async def _reading(
        self, run: _Run, flag: RaisedFlag, concerned: Sequence[str]
    ) -> _Reading | None:
        """What one flag's completion is shown, or ``None`` where a story moved on.

        Each story the flag concerns is read as it now stands, through the run's bound
        story store: its summary with what is pending on it, its newest notes, and its
        members. A story the store no longer holds, or that a merge took since the
        records were read, means the records no longer say what the flag concerns, so
        nothing is decided on them this run.
        """
        records = run.records
        stories: list[tuple[str, StorySummaryState, list[StoryEntry], list[StoryNote]]] = []
        for story_id in concerned:
            state = await run.stories.current_summary(story_id)
            if state is None or state.story.merged_into is not None:
                return None
            notes = await _held_notes(run.stories, story_id)
            stories.append((story_id, state, await _members(run.stories, story_id), notes))
        episodes = await _member_episodes(
            run.memory,
            [entry for _, _, entries, _ in stories for entry in entries],
        )
        read = [
            _Story(
                story_id=story_id,
                state=state,
                activations=tuple(
                    entry
                    for entry in entries
                    if entry.member.kind is StoryMemberKind.ACTIVATION
                    and entry.member.id in episodes
                ),
                holds=frozenset(
                    entry.member.id
                    for entry in entries
                    if entry.member.kind is StoryMemberKind.STORY
                ),
                notes=tuple(reversed(notes[-self._notes :])) if self._notes else (),
                notes_held=len(notes),
                shown_score=await summary_score(state, run.stories),
            )
            for story_id, state, entries, notes in stories
        ]
        decisions = _decisions_shown(records, flag.name, concerned, self._decisions)
        return _Reading(
            flag=flag,
            flag_score=_flag_score(run, flag.name),
            tends=run.tends,
            stories={f"S{index}": story for index, story in enumerate(read, start=1)},
            episodes=self._shown_episodes(episodes, read),
            decisions=decisions,
            # ADR-0384 §5:2, ADR-0383 §8:4: only the stories the run's bound store gave
            # back are named or counted.
            concerns={
                decision: records.held(records.concerned(decision.flag)) for decision in decisions
            },
        )

    def _shown_episodes(
        self, episodes: Mapping[str, EpisodicMemory], stories: Sequence[_Story]
    ) -> dict[str, _Episode]:
        """Each story's latest member episodes that are frozen, labelled.

        A story's latest links among the members whose episode the run's bound memory
        store gave back (``episodes``, :func:`_member_episodes`), up to the bound. Each
        is shown once, under one label, with every story read that holds it, so one
        input in two stories is visibly one input (#2775). An open episode is never
        shown (ADR-0286 §6:4), and an outside episode's raw input is never rendered
        (§4). A member whose episode the store does not give back, one it no longer
        holds or, where the stores withhold, one of another home than the run's domain,
        takes no slot and is not counted (ADR-0384 §5:2, §5's paragraph under §5:3,
        ADR-0383 §8:2); in the counting build an episode of another home is given back
        and shown as before, and a change naming it is refused (:func:`_episodes_of`).
        """
        chosen: dict[str, None] = {}
        for story in stories:
            for entry in story.activations[-self._episodes :]:
                chosen.setdefault(entry.member.id)
        shown: dict[str, _Episode] = {}
        for activation_id in chosen:
            record = episodes[activation_id]
            if is_open_episode(record):
                continue
            shown[f"E{len(shown) + 1}"] = _Episode(
                activation_id=activation_id,
                home=record.home,
                linked=tuple(
                    (story.story_id, entry.linked_at.isoformat())
                    for story in stories
                    for entry in story.activations
                    if entry.member.id == activation_id
                ),
                projection=project_episode(record, excerpt_chars=self._excerpt_chars),
                placement=record.placement,
            )
        return shown


async def _settled(
    stories: Bound[StoryStore],
    flag: StoryFlagName,
    concerned: Sequence[str],
    outcome: StoryOutcome,
    reading: _Reading,
) -> tuple[_Result, tuple[str, ...]]:
    """§5:6, ADR-0303 §8:6: what the store's answer to the chosen change comes to.

    A ``not_applied`` decision is the run's write on each story the flag concerns, so it
    meets in the score of what the completion was shown (ADR-0393 §4:3, §4:5).
    """
    if outcome.refusal is None:
        minted = () if outcome.story_id is None else (outcome.story_id,)
        return _Result.DECIDED, (*concerned, *minted)
    if outcome.refusal.reason in _ANSWERED:
        return _Result.RACED, ()
    # The stories stay as they are, and the flag is recorded as a change the store
    # would not apply: answered, so not retried on nothing new.
    recorded = await stories.leave_flag(
        flag,
        actor=_ACTOR,
        outcome=StoryDecision.NOT_APPLIED,
        placement=reading.written_from(),
    )
    if recorded.refusal is not None:
        return _Result.RACED, ()
    return _Result.NOT_APPLIED, tuple(concerned)


async def _apply(
    run: _Run, flag: StoryFlagName, choice: _Choice, reading: _Reading
) -> StoryOutcome:
    """Write the checked decision through the run's bound story store, answering the flag.

    A split or a move carries exactly the notes the reply named and the hub kept
    (ADR-0303 §6:2, §8:8); a merge names none and carries every note (§6:3). A story
    a grouping mints takes the domain the run tends (ADR-0384 §4:1, ADR-0383 §4:5);
    one a split mints takes the home of the story it was split from, in the store
    (ADR-0386 §2:3).

    **Each is a run's write, so the score its rule gives is the meet of the scores of
    what it was written from** (ADR-0393 §4:3, ADR-0390 §3:3, ADR-0217 §3): every record
    the run's completion was shown, each story with its summary's version, each note and
    each episode (:meth:`_Reading.written_from`). A story a split or a grouping mints
    takes it, and every story a merge, a move, a split or a grouping under a story
    changes is met with it (§4:5, ADR-0390 §3:2). The store meets in again, as they stand
    at the write, the story a split mints from and the stories a grouping names.
    """
    stories = run.stories
    match choice.decision:
        case "merge":
            assert choice.story is not None  # noqa: S101 — _checked's own rule
            assert choice.to is not None  # noqa: S101 — _checked's own rule
            return await stories.merge(
                choice.story,
                choice.to,
                actor=_ACTOR,
                answers=flag,
                placement=reading.written_from(),
            )
        case "split":
            assert choice.story is not None  # noqa: S101 — _checked's own rule
            return await stories.split(
                choice.story,
                _activations(choice.episodes),
                placement=reading.written_from(),
                actor=_ACTOR,
                notes=choice.notes,
                answers=flag,
            )
        case "move":
            assert choice.story is not None  # noqa: S101 — _checked's own rule
            assert choice.to is not None  # noqa: S101 — _checked's own rule
            return await stories.move(
                choice.story,
                choice.to,
                _activations(choice.episodes),
                actor=_ACTOR,
                notes=choice.notes,
                answers=flag,
                placement=reading.written_from(),
            )
        case "group":
            members = [
                StoryMember(kind=StoryMemberKind.STORY, id=story_id) for story_id in choice.stories
            ]
            if choice.to is None:
                return await stories.create(
                    members,
                    home=run.tends,
                    placement=reading.written_from(),
                    actor=_ACTOR,
                    answers=flag,
                )
            return await stories.link(
                choice.to, members, actor=_ACTOR, answers=flag, placement=reading.written_from()
            )
    return await stories.leave_flag(flag, actor=_ACTOR, placement=reading.written_from())


def _flag_score(run: _Run, flag: StoryFlagName) -> Placement:
    """The score of the version that raised ``flag``, as the run's records read it.

    A decision on a flag is written from it, and the flag is what that version records
    (ADR-0393 §4:3). A flag no version the records hold raised, as understanding's flags
    are, adds nothing: anyone, the score nothing narrowed.
    """
    for version in run.records.versions.get(flag.story or "", ()):
        if version.version == flag.version:
            return version.placement
    return Placement()


async def _held_notes(stories: Bound[StoryStore], story_id: str) -> list[StoryNote]:
    """Every note a story holds, in the order they were written (ADR-0303 §8:7).

    The store reads a story's notes oldest first, so the newest are the last read.
    """
    notes: list[StoryNote] = []
    cursor: int | None = None
    while True:
        page = await stories.notes(story_id, cursor=cursor, limit=MAX_STORY_PAGE)
        if page is None:
            return notes
        notes.extend(page.notes)
        if page.next_cursor is None or page.next_cursor == cursor:
            return notes
        cursor = page.next_cursor


async def _members(stories: Bound[StoryStore], story_id: str) -> list[StoryEntry]:
    """A story's whole clean view, in link order."""
    entries: list[StoryEntry] = []
    cursor: int | None = None
    while True:
        page = await stories.view(story_id, cursor=cursor, limit=MAX_STORY_PAGE)
        if page is None:
            return entries
        entries.extend(page.entries)
        if page.next_cursor is None or page.next_cursor == cursor:
            return entries
        cursor = page.next_cursor


async def _member_episodes(
    memory: Bound[MemoryStore], entries: Sequence[StoryEntry]
) -> dict[str, EpisodicMemory]:
    """The episode of each activation member ``entries`` name that the bound store gives back.

    One ``get_many`` over every activation member of the stories a flag concerns, in one
    snapshot: which members' episodes the run's sight sees and the store still holds is
    only learnt by reading them, and the shown episodes and the count of those not shown
    are both made from this answer alone (ADR-0383 §8:4). A member whose episode is not
    given back, or whose record is not its activation's episode, is absent.
    """
    wanted = list(
        dict.fromkeys(
            entry.member.id for entry in entries if entry.member.kind is StoryMemberKind.ACTIVATION
        )
    )
    if not wanted:
        return {}
    found = await memory.get_many([episode_address(activation) for activation in wanted])
    held: dict[str, EpisodicMemory] = {}
    for activation_id in wanted:
        record = found.get(episode_address(activation_id))
        if isinstance(record, EpisodicMemory) and activation_of(record) == activation_id:
            held[activation_id] = record
    return held


def _within(records: StoryRecords, concerned: Sequence[str], tends: RecordHome) -> bool:
    """ADR-0384 §5:3: whether every story ``concerned`` names is of the domain ``tends``.

    Read by each story's header as ``records`` hold it, which are what the run's bound
    store gave back. A story they hold no header of is one the run's sight does not see,
    absent to the run (ADR-0384 §5:2), so the flag is not the run's to decide: the store
    deletes no story, so only a story of another domain, withheld, is ever missing. A
    story they hold of another domain, as the counting build gives back, is not the
    run's either.
    """
    if not concerned:
        return False
    headers = [records.headers.get(story_id) for story_id in concerned]
    return all(header is not None and header.home == tends for header in headers)


def _together(flag: StoryFlagName, concerned: Sequence[str]) -> bool:
    """§5:3: whether a ``like_another`` flag's two stories have since become one."""
    assert flag.flag is not None  # noqa: S101 — a tidy-up's flags are the only flags (ADR-0303 §8:3)
    return flag.flag.kind is StoryFlagKind.LIKE_ANOTHER and len(concerned) < 2  # noqa: PLR2004 — the two stories are one


def _activations(ids: Sequence[str]) -> list[StoryMember]:
    return [StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation) for activation in ids]


def _decisions_shown(
    records: StoryRecords, flag: StoryFlagName, concerned: Sequence[str], limit: int
) -> tuple[RecordedDecision, ...]:
    """§5:4: the decisions recorded for the flag's stories, in the order it is shown them.

    First those whose flags concern the same stories as this one, then the rest, each
    group newest first, up to ``limit``. A decision recorded on two of the stories is
    one decision, shown once.
    """
    if limit == 0:
        return ()
    found: dict[StoryFlagName, RecordedDecision] = {}
    for story_id in concerned:
        for decision in records.decisions_for(story_id):
            held = found.get(decision.flag)
            if decision.flag != flag and (held is None or decision.sequence > held.sequence):
                found[decision.flag] = decision
    newest = sorted(found.values(), key=lambda decision: decision.sequence, reverse=True)
    same = set(concerned)
    # The order is made from the stories the run's records hold alone (ADR-0383 §8:4).
    first = [d for d in newest if set(records.held(records.concerned(d.flag))) == same]
    rest = [d for d in newest if set(records.held(records.concerned(d.flag))) != same]
    return tuple((*first, *rest)[:limit])
