"""The tidy-up: one completion rewrites a story's summary whole (ADR-0303 §5).

An operation on the assistant's own records, orchestration-local and not a Protocol
(ADR-0300 §5:1): :class:`StoryTidyUp` holds an injected ``StructuredCompleter`` and the
holder that binds the story store and the memory store to a sight
(:class:`~ai_assistant.orchestration.bound_stores.BoundStores`), and ``core/protocols.py``
gains nothing for it. A model call is processing (ADR-0292 §12:4); what it writes is the
assistant's own records.

**What it reads** (ADR-0300 §5:2, ADR-0303 §5:1, ADR-0304 §3). The story's summary,
the only summary a run reads, every note pending on it, and its pending member episodes
that are frozen. An open episode is not
read and stays pending for a later run, as does one the memory store no longer holds.
And it reads the decisions recorded for the story (ADR-0302 §6:1): the ``decided``
lines on its change log and on the change logs of the stories merged into it, newest
first and up to its bound, each rendered by its outcome, the flag it answers and the
stories that flag concerns, followed through merges as they now stand
(:mod:`~ai_assistant.orchestration.story_flags`). Its instruction raises such a flag
again only where what the run takes in bears on it (§6:2).

**The other stories it is shown** (ADR-0303 §5:7), for its *looks like another story*
flag: first the stories the episodes it reads also belong to, by identity; then the
stories of the episodes a search of the memory store finds, searched as recall searches
it (ADR-0281 §3: one search per band, ``ASSERTED``, ``ATTESTED``, ``DERIVED`` in that
order, a record kept only at or above recall's threshold), with a query built from
what the run reads. The story's own members are passed over, and the search asks for
as many more as it may pass over, as recall does with the windows' ids (ADR-0282 §4).
Each story is shown by its summary's first line and that summary's mark, no more
than the composition root's bound counts them all. **A story shown for the flag is not a
summary the run read** (ADR-0304 §3): it is there to judge the flag, it marks nothing,
nothing of it is copied, and the run records nothing of it, so no version names
``read_pages``. The instruction says so, and says that sharing an episode is not by
itself a reason to raise the flag (ADR-0304 §6).

**Nothing but outside content** (§5:8). A run does not start on a story whose every
activation member's trigger's input is outside and whose every note is marked:
it makes no completion and writes nothing, so what is pending stays pending, and the
first run after anything else comes to the story takes it all in.

**How it renders** (ADR-0300 §5:3, ADR-0303 §3:7). Each episode through ``core``'s one
projection (ADR-0284 §8) with outside input withheld, so the user's own input is shown
as written, any other input only through its latest understanding's meaning, and the
assistant's reply as recorded; an outside episode's raw input is never rendered. The
summary, every note, every episode and every other story reach the model as quoted source
data in one JSON object (ADR-0098 §2), attributed by their records and never by their
text: the summary as the tidy-up's and marked or not, a note by who wrote it and whether
it is marked, and a marked one as outside content, never as the user's words. A note
the user wrote directly is shown as the user's own words, weighed as anything the user
says (§2:6).

**One completion** (§5:2) produces the new summary's lines and its flags, and nothing
else; it may produce no line, and then an empty summary is written (§5:3). Its
instruction states that the user's newer statement wins, that the user's requirements
stay, that a done step and an answered question drop off (§5:4); that a vague later
remark leaves an earlier statement of the user's standing, only the user's later, clear
words replacing it (ADR-0304 §7); the summary's cap, and that the summary is condensed
to fit it (§5:5); and that a line resting on outside content says so in its words
(§3:5), says only what its source reported, and does not blend sources (ADR-0304 §7). A
line cites nothing (§2:7). The instruction is a template (ADR-0334): the system message
is rendered from :data:`STORY_TIDY_UP_PROMPT`'s template, which the composition root
reads at start and hands the operation, and this module keeps no copy of its text
(§3:1). The tidy-up writes no diagnostic entry, so the version each run sent is the one
the start's log line names (§8:3).

**The hub's checks** (§5:6), by rule, before writing: the reply parses, every flag
names what it may, and the lines fit the cap. The completion is one structured call with
:class:`TidyUpReply`, read by ``core``'s one rule alone (ADR-0354 §3:4, §9:1): a returned
``invalid``, ``empty`` or ``cut`` is a reply that does not parse, and a returned
``refused`` fails the run as a raised ``ModelContentFilterError`` does (§9:2). An
output that fails is refused whole, writes nothing and makes no second completion
(ADR-0300 §5:8); the store's ``over_cap`` stays the backstop.

**The summary's mark comes from records, never from the model** (§3:4): it is set where
the run read a marked note, an outside episode — its trigger's input is outside, read
with its relay mark (ADR-0351 §5:7), or its provenance records outside content
(:func:`~ai_assistant.core.types.rests_on_recorded_external_content`) — or a marked
current summary. Another story's summary shown for the flag marks nothing, however it
is marked (ADR-0304 §3).

**No reader's rule, but a sight** (ADR-0304 §4:4, as ADR-0384 §9:1 leaves it). The
tidy-up is no reader of a summary under :mod:`~ai_assistant.orchestration.story_privacy`:
it reads the story's summary and notes, and the other stories' first lines, whatever a
reader would be shown of them, of the records its sight sees.

**Through a sight** (ADR-0383 §6:8, §7:7, ADR-0384 §6:1, §7:1). Every read and write of a
run is of the story store and the memory store bound to the sight the run is handed,
never made here (§9:2): a scheduled run's, made once for the run from the domain it tends
(:func:`~ai_assistant.orchestration.upkeep.upkeep_run`), and planning's call's, its work's
sight with a one-domain bound for the story's domain, made where the call starts the run
(:class:`~ai_assistant.orchestration.story_calls.StoryCalls`). So in a build whose stores
withhold, a record that sight does not see is absent to the run (ADR-0384 §5:2): the
story, a member episode, a story sharing an episode, an episode the look-alike search
would find, the stories a recorded decision concerns, each read as one never written,
shown, named and counted nowhere. In the counting build every read answers as the unbound
store does and writes its count, its reader ``run`` for a scheduled run and ``work`` for
planning's call (ADR-0383 §11:1).

**The domain a run tends** (ADR-0384 §4, §5, §6:2). Every run is handed the domain it
tends, and writes only there: a story of another domain is absent to it, answered
``no_story`` as a story the store does not hold is (§5:2); a member episode of another
home is not taken in, as a member the memory store no longer holds is not (the paragraph
under §5:3, ADR-0383 §4:7), so it is neither shown nor recorded as taken in, and stays
pending; and a *looks like another story* flag naming a story of another domain is a
change naming a record of another domain, so the output is refused whole and nothing of
it is written (§4:2). These are checks on what the run writes, which take effect in the
counting build as in one whose stores withhold (ADR-0383 §11:4); where the stores
withhold, the run's sight already keeps every such record from it.

**The write** goes through ``StoryStore.write_summary`` with the ``as_of`` of the read
it was built on, taking in exactly the pending notes and episodes it read, so a run
that lost a race is refused by the store and writes nothing (ADR-0300 §3:10).

**At most one run per story** (ADR-0300 §5:10): a run asked for while one is running
on the same story does not start and answers :attr:`TidyUpResult.BUSY`. The hub is
one resident process per data directory, so a set held in the process is the whole of
it. Nobody waits for a run, and its finishing starts nothing (§5:11); a caller that
starts one in the background does not await it.

**It logs code-owned counts only**: no story id, no note, no line and no episode
content (ADR-0275 §8). A reply carrying keys its shape does not name is read without them,
and the run logs how many it dropped, never which (#3246).

**The scheduled tidy-up** (ADR-0358 §4). Planning's tidy-up call is one caller of the
operation; :class:`ScheduledTidyUp` is the other, the body of the scheduler's
``scheduled_tidy_up`` row through ``Engine.tidy_stories``. It runs the same one
:class:`StoryTidyUp`, so nothing about what a run reads, writes, checks or flags changes
(§4:5), and a story planning is tidying answers busy to it (ADR-0300 §5:10). A story is
due once the count planning is shown, its notes and episodes pending (ADR-0307 §6:3),
reaches a threshold, or once that count is at least one and the newest of what is
pending came longer ago than a quiet period (§4:2). A run takes the due stories oldest
pending first, a story whose last run in this process wrote nothing after every one
whose has not (§4:4), and stops at its bound on tidy-ups started or its budget (§4:3).
It is background maintenance of the assistant's own records (§4:7): it starts no
activation, records no episode and tells nobody.

**A run for each domain** (ADR-0384 §5:1, §10). One firing of the row runs once for each
domain :data:`~ai_assistant.orchestration.upkeep.UPKEEP_DOMAINS` names, the owner's
first, and hands each tidy-up its run's domain and sight
(:func:`~ai_assistant.orchestration.upkeep.upkeep_run`). A run finds what is due through
the story store bound to its sight (ADR-0384 §7:1), and only the stories of its domain, so
it starts no tidy-up of another's. The runs share one budget and each keeps its own bound
on tidy-ups started (:class:`~ai_assistant.orchestration.upkeep.FiringBudget`); the
firing's report and its one log line are the runs' counts added together.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import math
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from typing import TYPE_CHECKING, Final

import structlog
from pydantic import BaseModel, ConfigDict, ValidationError

from ai_assistant.core.clock import checked_clock
from ai_assistant.core.episode_encoding import project_episode
from ai_assistant.core.errors import (
    MemoryStoreError,
    ModelContentFilterError,
    ModelError,
    StoryStoreError,
)
from ai_assistant.core.prompts import PromptDeclaration
from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    MAX_STORY_PAGE,
    STORY_SUMMARY_CAP_CHARS,
    BeliefBand,
    EpisodicMemory,
    MemoryKind,
    Message,
    Placement,
    RecordHome,
    ReplyFailure,
    Role,
    StoryFlag,
    StoryFlagKind,
    StoryMember,
    StoryMemberKind,
    StoryNoteAuthor,
    StorySummaryDraft,
    StorySummaryLine,
    level_field_of,
    parties_are_outside,
    say_field_of,
)
from ai_assistant.orchestration.episode_reads import is_open_episode, without_open_episodes
from ai_assistant.orchestration.outside_content import (
    projected_assistants,
    projected_outside,
    projected_own,
    relayed_by,
)
from ai_assistant.orchestration.stories import episode_address, summary_said, summary_score
from ai_assistant.orchestration.story_flags import (
    StoryRecords,
    read_headers,
    read_records,
    recorded_decisions,
)
from ai_assistant.orchestration.story_privacy import activation_of
from ai_assistant.orchestration.upkeep import UPKEEP_DOMAINS, FiringBudget, upkeep_run

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from datetime import datetime

    from ai_assistant.core.prompts import PromptTemplate
    from ai_assistant.core.protocols import MemoryStore, StoryStore, StructuredCompleter
    from ai_assistant.core.types import (
        EpisodeProjection,
        LevelField,
        SayField,
        Sight,
        StoryNote,
        StorySummaryRefusal,
        StorySummaryState,
        StorySummaryVersion,
    )
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores
    from ai_assistant.orchestration.story_flags import RecordedDecision
    from ai_assistant.orchestration.upkeep import UpkeepRun

__all__ = [
    "STORY_TIDY_UP_PROMPT",
    "ScheduledTidyUp",
    "ScheduledTidyUpReport",
    "StoryTidyUp",
    "TidyUpOutcome",
    "TidyUpReply",
    "TidyUpResult",
]

_log = structlog.get_logger(__name__)

#: ADR-0072 §5's precedence, the order recall searches the bands in (ADR-0281 §3).
_BANDS: Final = (BeliefBand.ASSERTED, BeliefBand.ATTESTED, BeliefBand.DERIVED)


class TidyUpResult(StrEnum):
    """What one tidy-up run did. Code-owned; never persisted or carried on the wire."""

    WRITTEN = "written"
    """The summary was written: a new version, with what it took in."""

    BUSY = "busy"
    """A run was already running on the story, so this one did not start (§5:10)."""

    NOTHING_TO_READ = "nothing_to_read"
    """No note was pending and no pending episode was frozen and held, so there was
    nothing to fold in: no completion was made and nothing was written."""

    OUTSIDE_ONLY = "outside_only"
    """Nothing but outside content has come to the story (ADR-0303 §5:8): every
    activation member's trigger came from outside and every note it holds is marked,
    so no completion was made and nothing was written. What is pending stays pending."""

    NO_STORY = "no_story"
    """The store holds no such story, or it is merged: nothing is pending on it. Also a
    story of another domain than the run tends, or one its sight does not see, which is
    absent to it (ADR-0384 §5:2, ADR-0383 §8:2)."""

    REFUSED = "refused"
    """The completion failed to parse or a check, so it was refused whole (§5:6)."""

    STORE_REFUSED = "store_refused"
    """The store refused the summary write, a lost race included (§3:10)."""

    MEMBERS_MOVED = "members_moved"
    """An episode the run read left the story, or was unlinked and linked again,
    while the run was out (a split, a move, an unlink), so the summary was not written:
    the summary would carry what an episode the write does not take in said (#2761). The
    episode stays pending wherever it now is, so nothing is lost."""

    FAILED = "failed"
    """A store or the provider raised, or the run's budget expired."""


#: The results of a run that started on its story and wrote nothing: a run with one of
#: these is a failed attempt, which ADR-0358 §4:4 puts behind every story that has not
#: failed. A reply that never parses is the case §4:4 names; a store's refusal and a
#: member moved mid-run are counted with it, since each wrote nothing and may recur.
_FAILED_RESULTS: Final = frozenset(
    {
        TidyUpResult.REFUSED,
        TidyUpResult.STORE_REFUSED,
        TidyUpResult.MEMBERS_MOVED,
        TidyUpResult.FAILED,
    }
)

#: The results of a run that did not start on its story, which a scheduled run passes
#: over without counting it toward its bound (ADR-0358 §4:6): merged or gone, already
#: being tidied, nothing but outside content, and nothing pending it can read, an open
#: episode or one the memory store no longer holds, which made no completion either.
_PASSED_OVER: Final = frozenset(
    {
        TidyUpResult.NO_STORY,
        TidyUpResult.BUSY,
        TidyUpResult.OUTSIDE_ONLY,
        TidyUpResult.NOTHING_TO_READ,
    }
)


@dataclass(frozen=True, slots=True)
class TidyUpOutcome:
    """One run's result, for a caller to log or, once the phases build it, to report.

    Attributes:
        result: What the run did.
        version: The version written, on ``written``.
        refusal: What the store refused, on ``store_refused``.
        problem: Which check or parse failed, on ``refused``: code-owned text, never
            any of the completion's.
        error: What raised, on ``failed``; never recorded.
    """

    result: TidyUpResult
    version: StorySummaryVersion | None = None
    refusal: StorySummaryRefusal | None = None
    problem: str | None = None
    error: Exception | None = None


class _Refused(Exception):  # noqa: N818 — a control-flow signal inside the checks, never raised out
    """A check failed: the output is refused whole, carrying which check."""


# --- the instruction ---------------------------------------------------------------

#: The story tidy-up's prompt (ADR-0334 §2): the system message of its one completion is
#: the template ``story_tidy_up.txt`` shipped beside this module, or the owner's override
#: of it, which the composition root reads and hands the operation (§3:5). It names no
#: flag. Its one value, ``story_summary_cap_chars``, is the cap the hub's check enforces,
#: :data:`~ai_assistant.core.types.STORY_SUMMARY_CAP_CHARS`, so the instruction states the
#: cap the code holds. The rendered request and every check on a reply stay here,
#: whatever a template says (§1:3, §7:2).
#:
#: **What the instruction must say**, which binds the default and every override alike
#: (ADR-0334 §7:1), and which a promotion's review reads it against (§7:3): that the
#: user's newer statement wins, the user's requirements stay, and a done step and an
#: answered question drop off (ADR-0303 §5:4); the summary's cap, and that the summary is
#: condensed to fit it (ADR-0303 §5:5); that a line resting on outside content says so in
#: its words (ADR-0303 §3:5), says only what its source reported and does not blend
#: sources (ADR-0304 §7:2); that a vague later remark leaves an earlier statement of the
#: user's standing (ADR-0304 §7:1); that the summary does not repeat the records (ADR-0300
#: §2:3); that the other stories are shown only for the flag, and sharing an episode is
#: no reason by itself to raise it (ADR-0304 §6:2-§6:3); and that a flag a recorded
#: decision answered is raised again only where what the run takes in bears on it
#: (ADR-0302 §6:2).
STORY_TIDY_UP_PROMPT: Final = PromptDeclaration(
    name="story_tidy_up",
    package="ai_assistant.orchestration",
    values=frozenset({"story_summary_cap_chars"}),
)

#: The values the operation hands its template, every one it declares (ADR-0334 §4:2).
_TIDY_UP_VALUES: Final = {"story_summary_cap_chars": str(STORY_SUMMARY_CAP_CHARS)}

#: Who wrote a note, as the tidy-up renders it: the note's own record of its author,
#: never a reading of its text (ADR-0303 §3:7).
_NOTE_AUTHOR_TEXT: Final = {
    StoryNoteAuthor.PLANNING: "the assistant, while working on this matter",
    StoryNoteAuthor.TIDY_UP: "the assistant, tidying this story's summary",
    StoryNoteAuthor.OWNER: "the user, directly: the user's own words",
}
_SUMMARY_AUTHOR_TEXT: Final = "the assistant, tidying this story's summary"
_NO_SUMMARY: Final = "missing: no summary has been written for this story yet"
_EMPTY_SUMMARY: Final = "empty: the last tidy-up wrote no line"
_SHARES_AN_EPISODE: Final = "an episode read here also belongs to it"
_FOUND_BY_SEARCH: Final = "a search found an episode of it resembling what is read here"
_THIS_STORY: Final = "this story"


# --- the reply -----------------------------------------------------------------------


class _ProposedFlag(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    kind: StoryFlagKind
    story: str | None = None


class TidyUpReply(BaseModel):
    """The tidy-up's reply shape (ADR-0354 §9:1): its lines and its flags, and nothing else.

    Its field names are the ones the prompt asks for (§5:2), and the schema sent for it
    carries nothing else (ADR-0354 §3:2). A reply missing its lines, or carrying a value
    of the wrong kind, does not parse and is refused whole (§5:6).
    """

    model_config = ConfigDict(frozen=True, extra="ignore", strict=True)
    lines: tuple[str, ...]
    flags: tuple[_ProposedFlag, ...] = ()


# --- what one run read ---------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Episode:
    """One pending, frozen episode the run read, with its record-derived facts.

    ``placement`` is its record's score, which the version the run writes is met with
    (ADR-0393 §4:3), and ``said`` its record's say and level, which that version's are
    folded with (ADR-0395 §3's producer row); nothing of either is shown.
    """

    activation_id: str
    projection: EpisodeProjection
    placement: Placement
    said: tuple[SayField, LevelField]

    @property
    def outside(self) -> bool:
        """ADR-0303 §3:2: its trigger came from outside, or what it read rests on outside."""
        return projected_outside(self.projection) or self.projection.derived_from_external

    @property
    def cue(self) -> str | None:
        """What of it the lookalike search's query carries: what the rendering shows.

        The user's own input where it is shown, else the latest understanding's
        meaning; an outside episode's raw input never, since it is never rendered.
        """
        projection = self.projection
        if projection.input is not None:
            return projection.input.text
        return projection.meaning

    def rendering(self, label: str) -> dict[str, object]:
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
            "outside_content": self.outside,
        }
        if projection.input is not None:
            rendered["the_users_own_input"] = projection.input.text
            rendered["input_cut_to_first_chars"] = projection.input.cut
        if projection.meaning is not None:
            rendered["understood_then"] = {
                "provisional": "what the assistant understood then, not an established fact",
                "meaning": projection.meaning,
            }
        if projection.response is not None:
            rendered["assistants_reply"] = projection.response.text
            rendered["reply_cut_to_first_chars"] = projection.response.cut
        return rendered


@dataclass(frozen=True, slots=True)
class _Other:
    """Another story the run was shown for its flag, by its summary's first line.

    It is not a summary the run read (ADR-0304 §3): nothing of it reaches the version
    the run writes, its mark included. ``written`` says whether it has a summary, and
    ``outside`` that summary's mark, ``False`` where it has none. ``found_by_search``
    says whether it was shown because a search found it (§5:7) rather than because an
    episode the run read also belongs to it.
    """

    story_id: str
    first_line: StorySummaryLine | None
    home: RecordHome
    placement: Placement
    said: tuple[SayField, LevelField] = (ADDS_NO_ONE, LOWERS_NOTHING)
    written: bool = False
    outside: bool = False
    found_by_search: bool = False

    def rendering(self, label: str) -> dict[str, object]:
        """The story under its label: what its summary says the matter is, as data."""
        line = self.first_line
        rendered: dict[str, object] = {
            "label": label,
            "shown_because": _FOUND_BY_SEARCH if self.found_by_search else _SHARES_AN_EPISODE,
        }
        if not self.written:
            rendered["what_its_summary_says_the_matter_is"] = _NO_SUMMARY
        elif line is None:
            rendered["what_its_summary_says_the_matter_is"] = _EMPTY_SUMMARY
        else:
            rendered["what_its_summary_says_the_matter_is"] = {
                "written_by": _SUMMARY_AUTHOR_TEXT,
                "text": line.text,
            }
        if self.written:
            rendered["outside_content"] = self.outside
        return rendered


@dataclass(frozen=True, slots=True)
class _Reads:
    """The two stores one run reads and writes, bound to its sight (ADR-0383 §7:7).

    Attributes:
        stories: The story store.
        memory: The memory store its episodes are fetched from and its search searches.
    """

    stories: Bound[StoryStore]
    memory: Bound[MemoryStore]


@dataclass(frozen=True, slots=True)
class _Reading:
    """Everything one run read, under the labels it renders.

    ``tends`` is the domain the run tends (ADR-0384 §4, §6:2). Each decision is held
    with the stories its flag concerns that the run's records hold, the only ones it
    may show or count (ADR-0384 §5:2).
    """

    story_id: str
    state: StorySummaryState
    notes: dict[str, StoryNote]
    episodes: dict[str, _Episode]
    others: dict[str, _Other]
    tends: RecordHome
    decisions: tuple[tuple[RecordedDecision, tuple[str, ...]], ...] = ()

    def summary(self) -> dict[str, object] | str:
        """The summary, as the tidy-up's and marked or not (ADR-0303 §3:7)."""
        summary = self.state.summary
        if summary is None:
            return _NO_SUMMARY
        return {
            "written_by": _SUMMARY_AUTHOR_TEXT,
            "outside_content": summary.outside,
            "lines": [line.text for line in summary.lines],
        }

    def written_from(self) -> Placement:
        """The meet of the scores of what the run was shown (ADR-0393 §4:3, ADR-0390 §3:3).

        The summary it writes is a producer's record, so its score is that meet: the
        story's own, each pending note and each episode shown, and each other story shown
        by its first line, met with the version that wrote that line
        (:func:`~ai_assistant.orchestration.stories.summary_score`). The store meets in
        again the notes taken in and the version this one replaces, the summary the run
        was shown of this story.
        """
        return Placement.narrowest_of(
            (
                self.state.story.placement,
                *(note.placement for note in self.notes.values()),
                *(episode.placement for episode in self.episodes.values()),
                *(other.placement for other in self.others.values()),
            )
        )

    def said(self) -> tuple[SayField, LevelField]:
        """The say and level of what the run was shown (ADR-0395 §3's producer row).

        The summary it writes is a run of upkeep's record, so it carries every record it
        was written from, their says taken together and the lowest of their levels: each
        pending note and each episode shown, and each other story shown by its first line,
        by the version that wrote that line, where it has one
        (:func:`~ai_assistant.orchestration.stories.summary_said`). The story carries
        neither, and a decision shown is a log line logging a change to a story, which
        adds no one (``StoryLogLine``). The store folds in again the notes taken in and
        the version this one replaces, the summary the run was shown of this story.
        """
        held = (
            *((note.say, note.level) for note in self.notes.values()),
            *(episode.said for episode in self.episodes.values()),
            *(other.said for other in self.others.values()),
        )
        return say_field_of(one[0] for one in held), level_field_of(one[1] for one in held)

    def outside(self) -> bool:
        """ADR-0303 §3:4: whether the run read a marked note, an outside episode or summary.

        The only summary a run reads is the one it replaces (ADR-0304 §3): another
        story shown for the flag marks nothing, however it is marked.
        """
        summary = self.state.summary
        return (
            (summary is not None and summary.outside)
            or any(note.outside for note in self.notes.values())
            or any(episode.outside for episode in self.episodes.values())
        )

    def payload(self) -> dict[str, object]:
        """The one JSON object the model is shown."""
        notes: list[dict[str, object]] = [
            {
                "label": label,
                "written_by": _NOTE_AUTHOR_TEXT[note.author],
                "written_at": note.written_at.isoformat(),
                "outside_content": note.outside,
                "text": note.text,
            }
            for label, note in self.notes.items()
        ]
        return {
            "current_summary": self.summary(),
            "notes": notes,
            "episodes": [episode.rendering(label) for label, episode in self.episodes.items()],
            "other_stories": [other.rendering(label) for label, other in self.others.items()],
            "decisions": [
                self._decision(decision, concerns) for decision, concerns in self.decisions
            ],
        }

    def _decision(self, decision: RecordedDecision, concerns: tuple[str, ...]) -> dict[str, object]:
        """One decision recorded for the story, by identity only (ADR-0302 §6:1).

        Its outcome, the kind of flag it answered, when it was recorded, and the stories
        that flag concerns: this story, another story shown under its label, or, for
        one not shown, only a count, since the run cannot name it. ``concerns`` holds
        only the stories the run's bound store gave back, so a story its sight does not
        see is neither named nor counted (ADR-0383 §8:4).
        """
        labels = {other.story_id: label for label, other in self.others.items()}
        shown: list[str] = []
        for story_id in concerns:
            if story_id == self.story_id:
                shown.append(_THIS_STORY)
            elif (label := labels.get(story_id)) is not None:
                shown.append(label)
        name = decision.flag
        return {
            "outcome": decision.outcome.value,
            "flag": "one_input_in_several_stories" if name.flag is None else name.flag.kind.value,
            "stories_its_flag_concerns": shown,
            "other_stories_its_flag_concerns": len(concerns) - len(shown),
            "recorded_at": decision.at.isoformat(),
        }


def _query(state: StorySummaryState, episodes: Sequence[_Episode], *, bound: int) -> str:
    """ADR-0303 §5:7's query, built from what the run reads, cut to ``bound`` characters.

    The summary's first line, then each pending note's text, then each episode's
    cue, in the order the run reads them: what the summary says the matter is first, so
    a cut keeps it.
    """
    parts: list[str] = []
    summary = state.summary
    if summary is not None and summary.lines:
        parts.append(summary.lines[0].text)
    parts.extend(note.text for note in state.pending_notes)
    parts.extend(cue for episode in episodes if (cue := episode.cue) is not None)
    return "\n".join(parts)[:bound].strip()


# --- the operation -------------------------------------------------------------------


class StoryTidyUp:
    """Rewrite a story's summary whole from one completion (ADR-0303 §5).

    It holds the provider, the holder that binds the story store and the memory store to
    a run's sight, and its bounds. It is not a Protocol (ADR-0300 §5:1).
    """

    def __init__(  # noqa: PLR0913 — the two injected seams, the four bounds, recall's threshold and the prompt
        self,
        *,
        model: StructuredCompleter,
        stores: BoundStores,
        excerpt_chars: int,
        other_stories: int,
        decisions: int,
        budget: timedelta,
        threshold: float,
        prompt: PromptTemplate,
    ) -> None:
        """Wire the operation to its seams and its bounds.

        Args:
            model: The structured seam its one completion is made through (ADR-0354
                §9:1).
            stores: The holder giving the story store it reads and writes, and the
                memory store its pending episodes are fetched from and its lookalike
                search searches (ADR-0303 §5:7), each bound to the sight a run is
                handed (ADR-0383 §7:7).
            excerpt_chars: The bound, in characters, on each episode's input and reply,
                and on the lookalike search's query.
            other_stories: The most other stories it shows, those sharing an episode
                and those the search found counted together (§5:7).
            decisions: The most decisions recorded for the story it shows, newest
                first (ADR-0302 §6:1).
            budget: How long one run may take, its completion included; a run past it
                writes nothing and answers ``failed``, so a hung run does not hold
                its story for ever.
            threshold: Recall's threshold for the embedder wired (ADR-0281 §3): the
                lowest score a record the search returns is kept at.
            prompt: The template of :data:`STORY_TIDY_UP_PROMPT`, default or override,
                as the composition root read it at start (ADR-0334 §3:5).

        Raises:
            ValueError: If a bound is not positive, the threshold is not finite, or
                ``prompt`` is not a template of :data:`STORY_TIDY_UP_PROMPT`.
        """
        if excerpt_chars < 1 or other_stories < 0 or decisions < 0 or budget.total_seconds() <= 0:
            msg = "the tidy-up's bounds are positive"
            raise ValueError(msg)
        if not math.isfinite(threshold):
            msg = "the tidy-up's search threshold is a finite number (ADR-0281 §3)"
            raise ValueError(msg)
        if prompt.declaration != STORY_TIDY_UP_PROMPT:
            msg = "the story tidy-up renders the story_tidy_up prompt (ADR-0334 §2)"
            raise ValueError(msg)
        self._prompt = prompt
        self._model = model
        self._stores = stores
        self._excerpt_chars = excerpt_chars
        self._other_stories = other_stories
        self._decisions = decisions
        self._budget = budget
        self._threshold = threshold
        self._running: set[str] = set()
        # ADR-0358 §4:4: when each story's last run in this process failed, as a place
        # in the order of attempts, cleared once a run on it writes.
        self._attempts = itertools.count()
        self._failed: dict[str, int] = {}

    def last_failure(self, story_id: str) -> int | None:
        """Where the story's last failed run falls in this process's order of attempts.

        A failed run is one that started on the story and wrote nothing: its reply did
        not parse or failed a check, the store refused the write, a member moved, or a
        store or the provider raised. Whoever ran it, planning's call or a scheduled
        run, counts. A later run that writes clears it; one that does not start leaves
        it as it was. Held in the process, so a restart forgets it (ADR-0358 §4:4).

        Args:
            story_id: The story asked about.

        Returns:
            A number that is larger the more recent the failure, or ``None`` where no
            run on the story has failed since the process started or since its last
            write.
        """
        return self._failed.get(story_id)

    async def run(self, story_id: str, *, sight: Sight, tends: RecordHome) -> TidyUpOutcome:
        """Tidy one story's summary, unless a run on it is already running.

        Args:
            story_id: The story whose summary is tidied.
            sight: The sight every read and write of the run is bound by (ADR-0383 §6:8):
                a scheduled run's, or the tidy-up's a work asks for. Read, never made
                or changed here (§9:2).
            tends: The domain the run tends (ADR-0384 §4, §5, §6:2): a scheduled run's,
                or the domain the asking work's records land in. A story of another
                domain is absent to the run, a member episode of another home is not
                taken in, and a flag naming a story of another domain refuses the
                output.

        Returns:
            What the run did. A store or provider error, and the budget expiring, are
            a ``failed`` outcome rather than raised: nobody waits on a run (§5:11).
        """
        if story_id in self._running:
            _log.info("story_tidy_up", stage="tidy_up", result=TidyUpResult.BUSY.value)
            return TidyUpOutcome(TidyUpResult.BUSY)
        self._running.add(story_id)
        try:
            async with asyncio.timeout(self._budget.total_seconds()):
                outcome = await self._run(story_id, self._bound(sight), tends)
        except (StoryStoreError, MemoryStoreError, ModelError, TimeoutError) as exc:
            outcome = TidyUpOutcome(TidyUpResult.FAILED, error=exc)
        finally:
            self._running.discard(story_id)
        if outcome.result is TidyUpResult.WRITTEN:
            self._failed.pop(story_id, None)
        elif outcome.result in _FAILED_RESULTS:
            self._failed[story_id] = next(self._attempts)
        _log.info(
            "story_tidy_up",
            stage="tidy_up",
            result=outcome.result.value,
            # Code-owned text and an enumeration: which check or parse refused the
            # reply, and what the store refused the write for, never the reply's own.
            problem=outcome.problem,
            refusal=None if outcome.refusal is None else outcome.refusal.reason.value,
            took_in_notes=None if outcome.version is None else len(outcome.version.took_in_notes),
            took_in_episodes=(
                None if outcome.version is None else len(outcome.version.took_in_episodes)
            ),
        )
        return outcome

    def _bound(self, sight: Sight) -> _Reads:
        """The two stores a run reads and writes, bound to its sight (ADR-0383 §7:7)."""
        return _Reads(stories=self._stores.stories(sight), memory=self._stores.memory(sight))

    async def _run(self, story_id: str, reads: _Reads, tends: RecordHome) -> TidyUpOutcome:
        # Read before the summary, so a member re-linked between the two reads shows as
        # changed at the write, never as the same membership (#2761's guard).
        linked = await self._linked(reads, story_id)
        state = await reads.stories.current_summary(story_id)
        if (
            state is None
            or state.story.merged_into is not None
            # ADR-0384 §5:2, §6:2: a story of another domain is absent to the run. A
            # write's check (§4:2), which a store that withholds makes by the sight.
            or state.story.home != tends
        ):
            return TidyUpOutcome(TidyUpResult.NO_STORY)
        episodes = await self._episodes(reads, state.pending_episodes, tends)
        if not state.pending_notes and not episodes:
            return TidyUpOutcome(TidyUpResult.NOTHING_TO_READ)
        if await self._outside_only(reads, story_id, state, episodes, linked, tends):
            return TidyUpOutcome(TidyUpResult.OUTSIDE_ONLY)
        reading = await self._reading(reads, story_id, state, episodes, linked, tends)
        # §5:2: exactly one completion, and no second whatever it answers.
        reply = await self._model.complete_structured(
            [
                Message(role=Role.SYSTEM, content=self._prompt.render(values=_TIDY_UP_VALUES)),
                Message(role=Role.USER, content=json.dumps(reading.payload(), ensure_ascii=True)),
            ],
            TidyUpReply,
        )
        if reply.failure is ReplyFailure.REFUSED:
            # ADR-0354 §9:2: where a raised refusal lands, a failed run (§5:11).
            msg = "the provider refused the tidy-up's completion (ADR-0354 §9:2)"
            raise ModelContentFilterError(msg)
        proposal = reply.value
        if proposal is None:
            return TidyUpOutcome(TidyUpResult.REFUSED, problem="the reply did not parse")
        try:
            draft = _checked(proposal, reading)
        except _Refused as refused:
            return TidyUpOutcome(TidyUpResult.REFUSED, problem=str(refused))
        return await self._write(reads, story_id, draft, as_of=state.as_of, linked=linked)

    async def _write(
        self,
        reads: _Reads,
        story_id: str,
        draft: StorySummaryDraft,
        *,
        as_of: int,
        linked: Mapping[str, int],
    ) -> TidyUpOutcome:
        """Write the checked draft, unless an episode it rests on has left the story."""
        if await self._members_moved(reads, story_id, draft, linked):
            return TidyUpOutcome(TidyUpResult.MEMBERS_MOVED)
        written = await reads.stories.write_summary(story_id, draft, as_of=as_of)
        if written.refusal is not None:
            return TidyUpOutcome(TidyUpResult.STORE_REFUSED, refusal=written.refusal)
        return TidyUpOutcome(TidyUpResult.WRITTEN, version=written.version)

    async def _members_moved(
        self, reads: _Reads, story_id: str, draft: StorySummaryDraft, linked: Mapping[str, int]
    ) -> bool:
        """Whether an episode the draft takes in was relinked.

        ``as_of`` refuses a summary version written since the read (§3:10), never a
        membership change, and a store takes in an episode only where it was pending
        at the read. So the membership is read once before the summary, and again just
        before the write, and each such episode must still be a member **by the same
        link**: the entry's ``position`` is the change-log line that added it, unique
        across the store, so a split, a move, or an unlink and a relink in between all
        show as a change. Otherwise the summary could carry what an episode said that its
        story no longer holds, or holds by a later link the write does not take in.

        **This narrows the race; it does not close it.** A change landing between the
        second read and the write is not seen. That window is waived under the
        coordinator's ruling on PR #2758, and the atomic refusal inside
        ``write_summary``'s transaction is #2761.
        """
        wanted = set(draft.took_in_episodes)
        if not wanted:
            return False
        now = await self._linked(reads, story_id)
        return any(
            (before := linked.get(activation)) is None or now.get(activation) != before
            for activation in wanted
        )

    @staticmethod
    async def _linked(reads: _Reads, story_id: str) -> dict[str, int]:
        """Each activation member of the story, by the position of the link that added it."""
        linked: dict[str, int] = {}
        cursor: int | None = None
        while True:
            page = await reads.stories.view(story_id, cursor=cursor, limit=MAX_STORY_PAGE)
            if page is None:
                return linked
            for entry in page.entries:
                if entry.member.kind is StoryMemberKind.ACTIVATION:
                    linked[entry.member.id] = entry.position
            if page.next_cursor is None or page.next_cursor == cursor:
                return linked
            cursor = page.next_cursor

    async def _episodes(
        self, reads: _Reads, pending: Sequence[str], tends: RecordHome
    ) -> list[_Episode]:
        """§5:2: the pending member episodes that are frozen and held, in link order.

        An episode of another home than the domain the run tends is not taken in, as one
        the memory store no longer holds is not (ADR-0384 §5, ADR-0383 §4:7): it is not
        shown, the version does not record it taken in, and it stays pending. Where the
        stores withhold, the run's bound memory store already gives back none.
        """
        if not pending:
            return []
        addresses = [episode_address(activation_id) for activation_id in pending]
        found = without_open_episodes(await reads.memory.get_many(addresses))
        read: list[_Episode] = []
        for activation_id, address in zip(pending, addresses, strict=True):
            record = found.get(address)
            if (
                not isinstance(record, EpisodicMemory)
                or activation_of(record) != activation_id
                or not _of(record, tends)
            ):
                continue
            projection = project_episode(record, excerpt_chars=self._excerpt_chars)
            read.append(
                _Episode(
                    activation_id=activation_id,
                    projection=projection,
                    placement=record.placement,
                    said=(record.say, record.level),
                )
            )
        return read

    async def _outside_only(  # noqa: PLR0913 — the stores, the story, what was read of it and its domain
        self,
        reads: _Reads,
        story_id: str,
        state: StorySummaryState,
        episodes: Sequence[_Episode],
        linked: Mapping[str, int],
        tends: RecordHome,
    ) -> bool:
        """ADR-0303 §5:8: whether nothing but outside content has come to the story.

        Every activation member's trigger's input is outside, by its episode's
        record, open or frozen, and every note the story holds is marked. A member
        whose episode the store no longer holds, or whose trigger's input is not outside
        by its parties and relay mark, is not established as outside, so the run starts. A
        member of another home than the domain a run tends is read as one the store no
        longer holds (ADR-0384 §5). The
        cheap tests run first: an episode or a note already read answers most stories
        without a further read.
        """
        if any(not projected_outside(episode.projection) for episode in episodes):
            return False
        if any(not note.outside for note in state.pending_notes):
            return False
        return await self._every_note_marked(reads, story_id) and await self._every_member_outside(
            reads, linked, tends
        )

    @staticmethod
    async def _every_member_outside(
        reads: _Reads, linked: Mapping[str, int], tends: RecordHome
    ) -> bool:
        """Whether every activation member's trigger's input is outside, by record.

        The trigger is read off the stored processing record itself, never through
        the model-facing projection, which refuses an open episode: an open member is
        read here, and nothing of it reaches the model.
        """
        if not linked:
            return True
        addresses = {activation_id: episode_address(activation_id) for activation_id in linked}
        found = await reads.memory.get_many(list(addresses.values()))
        for activation_id, address in addresses.items():
            record = found.get(address)
            if (
                not isinstance(record, EpisodicMemory)
                or activation_of(record) != activation_id
                or not _of(record, tends)
            ):
                return False
            processing = record.processing_record
            if processing is None or not parties_are_outside(
                processing.trigger.parties, relayed=relayed_by(processing.understanding)
            ):
                return False
        return True

    @staticmethod
    async def _every_note_marked(reads: _Reads, story_id: str) -> bool:
        """Whether every note the story holds is marked, read page by page."""
        cursor: int | None = None
        while True:
            listed = await reads.stories.notes(story_id, cursor=cursor, limit=MAX_STORY_PAGE)
            if listed is None:
                return True
            if any(not note.outside for note in listed.notes):
                return False
            if listed.next_cursor is None or listed.next_cursor == cursor:
                return True
            cursor = listed.next_cursor

    async def _reading(  # noqa: PLR0913 — the stores, the story, what was read of it and its domain
        self,
        reads: _Reads,
        story_id: str,
        state: StorySummaryState,
        episodes: list[_Episode],
        linked: Mapping[str, int],
        tends: RecordHome,
    ) -> _Reading:
        """The pending notes, the episodes and the other stories, labelled for rendering."""
        others = await self._others(reads, story_id, state, episodes, linked)
        return _Reading(
            story_id=story_id,
            state=state,
            notes={f"N{index}": note for index, note in enumerate(state.pending_notes, start=1)},
            episodes={f"E{index}": episode for index, episode in enumerate(episodes, start=1)},
            others={f"S{index}": other for index, other in enumerate(others, start=1)},
            decisions=await self._recorded(reads, story_id),
            tends=tends,
        )

    async def _recorded(
        self, reads: _Reads, story_id: str
    ) -> tuple[tuple[RecordedDecision, tuple[str, ...]], ...]:
        """ADR-0302 §6:1: the decisions recorded for the story, newest first, with their stories.

        Read from the story's change log and those of the stories merged into it, and
        only where one is found is anything more read: the headers, to follow each
        flag's stories through merges, and, where a decision answers understanding's
        flag, every change log, since only those say which stories hold its lines. Each
        read is of the run's bound story store, and each decision keeps only the stories
        its flag concerns whose header that store gave back, so one the run's sight does
        not see is neither shown nor counted (ADR-0384 §5:2, ADR-0383 §8:4).
        """
        if self._decisions == 0:
            return ()
        decisions = (await recorded_decisions(reads.stories, story_id))[: self._decisions]
        if not decisions:
            return ()
        if any(decision.flag.activation is not None for decision in decisions):
            records = await read_records(reads.stories, versions=False)
        else:
            records = StoryRecords(headers=await read_headers(reads.stories), logs={})
        return tuple(
            (decision, records.held(records.concerned(decision.flag))) for decision in decisions
        )

    async def _others(
        self,
        reads: _Reads,
        story_id: str,
        state: StorySummaryState,
        episodes: Sequence[_Episode],
        linked: Mapping[str, int],
    ) -> list[_Other]:
        """ADR-0303 §5:7's material: the stories sharing an episode, then the search's.

        Each once, no more than the bound counting both, and each by its summary's first
        line. Each is read through the run's bound stores, so a story or an episode its
        sight does not see is neither shown nor takes a slot (ADR-0384 §5, the paragraph
        under §5:3).
        """
        chosen: dict[str, bool] = {}
        for episode in episodes:
            if len(chosen) >= self._other_stories:
                break
            member = StoryMember(kind=StoryMemberKind.ACTIVATION, id=episode.activation_id)
            for header in await reads.stories.stories_of(member):
                if header.story_id != story_id and header.merged_into is None:
                    chosen.setdefault(header.story_id, False)
        if len(chosen) < self._other_stories:
            query = _query(state, episodes, bound=self._excerpt_chars)
            if query:
                await self._searched(reads, story_id, query, linked, chosen)
        others: list[_Other] = []
        for other_id, found_by_search in list(chosen.items())[: self._other_stories]:
            other = await reads.stories.current_summary(other_id)
            if other is None or other.story.merged_into is not None:
                continue
            summary = other.summary
            others.append(
                _Other(
                    story_id=other_id,
                    first_line=summary.lines[0] if summary is not None and summary.lines else None,
                    home=other.story.home,
                    # ADR-0393 §4:3: what the run is shown of it is its summary's first
                    # line, so the version that wrote it is among what the run's version
                    # is written from, with the story's own score.
                    placement=await summary_score(other, reads.stories),
                    # ADR-0395 §3: the version that wrote that line, whose say and level
                    # the run's version is folded with, as it is met with its score. A
                    # summary of no line is shown by the code's own placeholder, a value
                    # code sets: it adds no one and lowers nothing.
                    said=(
                        await summary_said(other, reads.stories)
                        if summary is not None and summary.lines
                        else (ADDS_NO_ONE, LOWERS_NOTHING)
                    ),
                    written=summary is not None,
                    outside=summary is not None and summary.outside,
                    found_by_search=found_by_search,
                )
            )
        return others

    async def _searched(
        self,
        reads: _Reads,
        story_id: str,
        query: str,
        linked: Mapping[str, int],
        chosen: dict[str, bool],
    ) -> None:
        """Add the stories of the episodes a search finds to ``chosen``, as recall searches.

        One search per band, in ADR-0072 §5's precedence, over episodes alone, since
        only an episode belongs to a story; a record is kept at or above recall's
        threshold, and only where its stored id is its activation's episode, as
        recall reads a kept episode's stories (ADR-0300 §7:1). The story's own members
        are passed over, so they take no slot, and each search asks for as many more
        as it may pass over (ADR-0282 §4): its own members whose episode the run's bound
        memory store gives back, the only ones a search through it can find, so a
        member withheld or no longer held widens nothing (ADR-0384 §5:2, ADR-0383
        §8:2). Learning which those are is one ``get_many`` over the story's activation
        members, made only where a search is made. An open episode is passed over too: no
        model is shown one (ADR-0286 §6:4). Once the bound is filled no further band is
        searched, so a search the run has no use for can neither fail it nor spend
        its budget.
        """
        own = frozenset(
            episode_address(activation_id)
            for activation_id in await _given_back(reads.memory, list(linked))
        )
        limit = self._other_stories + len(own)
        for band in _BANDS:
            if len(chosen) >= self._other_stories:
                return
            found = await reads.memory.search(
                query, limit=limit, kinds=(MemoryKind.EPISODIC,), bands=(band,)
            )
            for record in found.records:
                if len(chosen) >= self._other_stories:
                    return
                if (
                    not isinstance(record, EpisodicMemory)
                    or record.id in own
                    or is_open_episode(record)
                    # Affirmatively at or above: a NaN score is not, and no score is not.
                    or record.score is None
                    or not record.score >= self._threshold
                ):
                    continue
                activation = activation_of(record)
                if activation is None or record.id != episode_address(activation):
                    continue
                member = StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation)
                for header in await reads.stories.stories_of(member):
                    if header.story_id != story_id and header.merged_into is None:
                        chosen.setdefault(header.story_id, True)


# --- the scheduled tidy-up (ADR-0358 §4) ---------------------------------------------


@dataclass(frozen=True, slots=True)
class ScheduledTidyUpReport:
    """What one scheduled run did, in code-owned counts. Never persisted or carried on the wire.

    Attributes:
        due: The stories due when the run read the store (ADR-0358 §4:2).
        tidied: The tidy-ups the run started, the count its bound limits (§4:3).
        written: Of those, the ones that wrote a summary.
        not_written: Of those, the ones that wrote nothing: a reply refused, a write
            the store refused, a member moved, or a store or the provider failing.
        passed_over: Due stories the tidy-up did not start on (§4:6), which the bound
            does not count.
        exhausted: Whether the run reached every due story, rather than stopping at
            its bound or its budget.
    """

    due: int = 0
    tidied: int = 0
    written: int = 0
    not_written: int = 0
    passed_over: int = 0
    exhausted: bool = True


@dataclass(frozen=True, slots=True)
class _Due:
    """A due story, with what orders it in the run (ADR-0358 §4:4)."""

    story_id: str
    oldest: datetime
    failed: int | None

    def order(self) -> tuple[bool, int, datetime]:
        """Oldest pending first; after every story that has not failed, the oldest failure first."""
        return (self.failed is not None, self.failed or 0, self.oldest)


class ScheduledTidyUp:
    """ADR-0358 §4's scheduled tidy-up: the stories that have changed enough or gone quiet.

    It holds the one :class:`StoryTidyUp` planning's call runs, the holder that binds the
    story store it reads what is pending through (§4:8) to each run's sight, its three
    bounds and its budget. It is not a Protocol, and it decides nothing itself: each
    tidy-up is the operation's run.
    """

    def __init__(  # noqa: PLR0913 — the operation, the holder, the three bounds, the budget and the clock
        self,
        *,
        tidy_up: StoryTidyUp,
        stores: BoundStores,
        threshold: int,
        quiet: timedelta,
        per_run: int,
        budget: timedelta,
        now: Callable[[], datetime],
    ) -> None:
        """Wire the run to the operation, the store and its bounds.

        Args:
            tidy_up: The one tidy-up operation, planning's call's own, so at most one
                run is on a story at a time whoever started it (ADR-0300 §5:10).
            stores: The holder giving the story store, the one ``tidy_up`` reads and
                writes, bound to each run's sight (ADR-0383 §7:7, ADR-0384 §7:1).
            threshold: The count of notes and episodes pending at which a story is due
                (ADR-0358 §4:2).
            quiet: How long ago the newest of what is pending must have come for a
                story with anything pending to be due (§4:2).
            per_run: The most tidy-ups one run starts (§4:3), each domain's run its own.
            budget: The firing's budget, ``scheduler_run_budget``, shared by its run for
                each domain: once it has passed, no further tidy-up starts but each
                run's first, as the matters pass's run is bounded (§4:3).
            now: The clock the quiet period is measured on.

        Raises:
            ValueError: If a bound or the budget is not positive.
        """
        if threshold < 1 or per_run < 1 or quiet <= timedelta(0) or budget <= timedelta(0):
            msg = "the scheduled tidy-up's bounds are positive (ADR-0358 §4:3)"
            raise ValueError(msg)
        self._tidy_up = tidy_up
        self._stores = stores
        self._threshold = threshold
        self._quiet = quiet
        self._per_run = per_run
        self._budget = budget
        self._now = checked_clock(now, owner="ScheduledTidyUp")

    async def run(self) -> ScheduledTidyUpReport:
        """Tidy the stories due, a bounded run for each domain (ADR-0358 §4, ADR-0384 §5:1).

        One run for each of :data:`~ai_assistant.orchestration.upkeep.UPKEEP_DOMAINS`,
        in that order, each tending its domain alone and reading by its own sight.
        **Discovery, then tidying**, as the matters pass runs: every story's header the
        run's bound store gives back, and for a story of the run's domain its summary
        state and, where an episode is pending on it, its view, are read, and only then
        does the firing's budget start, so each run's first due story is always tried
        and a run with nothing due spends none of it.

        Returns:
            What the runs did, their counts added together. Every count zero is a
            **successful** firing over a store with no story due.

        Raises:
            StoryStoreError: If the story store cannot be read while finding what is
                due. A tidy-up's own failure is its outcome, never raised (§5:11).
        """
        budget = FiringBudget(self._budget)
        runs = [await self._tend(upkeep_run(domain), budget) for domain in UPKEEP_DOMAINS]
        report = ScheduledTidyUpReport(
            due=sum(run.due for run in runs),
            tidied=sum(run.tidied for run in runs),
            written=sum(run.written for run in runs),
            not_written=sum(run.not_written for run in runs),
            passed_over=sum(run.passed_over for run in runs),
            exhausted=all(run.exhausted for run in runs),
        )
        _log.info(
            "scheduled_tidy_up",
            stage="scheduled_tidy_up",
            due=report.due,
            tidied=report.tidied,
            written=report.written,
            not_written=report.not_written,
            passed_over=report.passed_over,
            exhausted=report.exhausted,
        )
        return report

    async def _tend(self, run: UpkeepRun, budget: FiringBudget) -> ScheduledTidyUpReport:
        """One run, tending its domain by its sight: its due stories, under the firing's budget.

        Its own bound on tidy-ups started (§4:3), and its first due story always tried.
        """
        due = sorted(
            await self._due(run, self._stores.stories(run.sight), self._stores.memory(run.sight)),
            key=_Due.order,
        )
        if due:
            budget.start()
        tidied = written = passed_over = 0
        exhausted = True
        for index, story in enumerate(due):
            if tidied >= self._per_run or (index and budget.spent()):
                exhausted = False
                break
            outcome = await self._tidy_up.run(story.story_id, sight=run.sight, tends=run.tends)
            if outcome.result in _PASSED_OVER:
                passed_over += 1
                continue
            tidied += 1
            if outcome.result is TidyUpResult.WRITTEN:
                written += 1
        return ScheduledTidyUpReport(
            due=len(due),
            tidied=tidied,
            written=written,
            not_written=tidied - written,
            passed_over=passed_over,
            exhausted=exhausted,
        )

    async def _due(
        self, run: UpkeepRun, stories: Bound[StoryStore], memory: Bound[MemoryStore]
    ) -> list[_Due]:
        """ADR-0358 §4:2: each unmerged story of the run's domain that has come due.

        Read through the stores bound to the run's sight, the finding of what is due
        included (ADR-0384 §7:1), so where the stores withhold no story of another
        domain is given back. A story of another domain the store gives back, as the
        counting build's does, is passed over on its header, before anything more of it
        is read (ADR-0384 §5:1), so that build tidies what it tidied before.

        **A pending episode counts only where the bound memory store gives it back.** The
        count and the dates are made from the pending notes and from the pending
        episodes whose episode that store holds and the run's sight sees: a member it
        does not give back, withheld or no longer held, is one the run would not take in
        (ADR-0384 §5's paragraph under §5:3), so it neither counts toward the threshold
        nor dates the story (§5:2, ADR-0383 §8:2).
        """
        quiet_since = self._now() - self._quiet
        found: list[_Due] = []
        for story_id, header in (await read_headers(stories)).items():
            if header.merged_into is not None or header.home != run.tends:
                continue
            state = await stories.current_summary(story_id)
            if state is None or state.story.merged_into is not None:
                continue
            episodes = await _given_back(memory, state.pending_episodes)
            pending = len(state.pending_notes) + len(episodes)
            if pending == 0:
                continue
            came = [note.written_at for note in state.pending_notes]
            if episodes:
                came.extend(await _linked_at(stories, story_id, episodes))
            if not came:
                # Nothing pending could be dated: what is pending was read but its links
                # were not, a race with an unlink. Only the count can make it due.
                if pending >= self._threshold:
                    found.append(_Due(story_id, self._now(), self._tidy_up.last_failure(story_id)))
                continue
            if pending >= self._threshold or max(came) < quiet_since:
                found.append(_Due(story_id, min(came), self._tidy_up.last_failure(story_id)))
        return found


async def _given_back(memory: Bound[MemoryStore], pending: Sequence[str]) -> tuple[str, ...]:
    """Those of the ``pending`` activations whose episode the bound memory store gives back.

    One ``get_many`` for a story's pending episodes, open ones included, as the count
    has always held them; an activation whose record is not its own episode is absent.
    """
    if not pending:
        return ()
    found = await memory.get_many([episode_address(activation) for activation in pending])
    return tuple(
        activation
        for activation in pending
        if isinstance(record := found.get(episode_address(activation)), EpisodicMemory)
        and activation_of(record) == activation
    )


async def _linked_at(
    stories: Bound[StoryStore], story_id: str, pending: Sequence[str]
) -> list[datetime]:
    """When each pending episode came to the story: the link that holds it there."""
    wanted = set(pending)
    came: list[datetime] = []
    cursor: int | None = None
    while True:
        page = await stories.view(story_id, cursor=cursor, limit=MAX_STORY_PAGE)
        if page is None:
            return came
        came.extend(
            entry.linked_at
            for entry in page.entries
            if entry.member.kind is StoryMemberKind.ACTIVATION and entry.member.id in wanted
        )
        if page.next_cursor is None or page.next_cursor == cursor:
            return came
        cursor = page.next_cursor


# --- the hub's checks (§5:6) ---------------------------------------------------------


def _checked(proposal: TidyUpReply, reading: _Reading) -> StorySummaryDraft:
    """The proposal as a summary draft, every §5:6 check passed and its mark from records.

    Raises:
        _Refused: If any check fails, naming it; the output is then refused whole.
    """
    lines = tuple(_line(text) for text in proposal.lines)
    if sum(len(line.text) for line in lines) > STORY_SUMMARY_CAP_CHARS:
        msg = "the lines together exceed the summary's cap"
        raise _Refused(msg)
    said = reading.said()
    try:
        return StorySummaryDraft(
            lines=lines,
            took_in_notes=tuple(note.note_id for note in reading.state.pending_notes),
            took_in_episodes=tuple(episode.activation_id for episode in reading.episodes.values()),
            flags=_flags(proposal, reading),
            outside=reading.outside(),
            placement=reading.written_from(),
            say=said[0],
            level=said[1],
        )
    except ValidationError as exc:  # pragma: no cover — every part was validated above
        msg = "the summary draft is malformed"
        raise _Refused(msg) from exc


def _of(record: EpisodicMemory, tends: RecordHome) -> bool:
    """Whether ``record`` is of the domain a run tends (ADR-0384 §4:2, ADR-0383 §4:7)."""
    return record.home == tends


def _line(text: str) -> StorySummaryLine:
    """One line of the new summary.

    Raises:
        _Refused: If its text is not a line's: blank, not encodable, or over a line's
            bound.
    """
    try:
        return StorySummaryLine(text=text)
    except ValidationError as exc:
        msg = "a line's text is blank, not encodable, or over a line's bound"
        raise _Refused(msg) from exc


def _flags(proposal: TidyUpReply, reading: _Reading) -> tuple[StoryFlag, ...]:
    """ADR-0303 §8:3's flags, a ``like_another`` naming one of the other stories shown.

    Raises:
        _Refused: If a flag names a story it may not, or names none it must.
    """
    flags: dict[StoryFlag, None] = {}
    for proposed in proposal.flags:
        if proposed.kind is StoryFlagKind.TWO_MATTERS:
            if proposed.story is not None:
                msg = "a two-matters flag names a story"
                raise _Refused(msg)
            flags.setdefault(StoryFlag(kind=StoryFlagKind.TWO_MATTERS))
            continue
        other = None if proposed.story is None else reading.others.get(proposed.story)
        if other is None:
            msg = "a like-another flag names no story this run showed"
            raise _Refused(msg)
        if other.home != reading.tends:
            # ADR-0384 §4:2: a change naming a record of another domain is refused, and
            # nothing of it is written.
            msg = "a like-another flag names a story of another domain than the run tends"
            raise _Refused(msg)
        flags.setdefault(StoryFlag(kind=StoryFlagKind.LIKE_ANOTHER, story=other.story_id))
    return tuple(flags)
