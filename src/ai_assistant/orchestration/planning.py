"""The planning stage: one planning round, recorded with the episode (ADR-0307).

One orchestration-local phase module (ADR-0309 §2:2), of the kind
:class:`~ai_assistant.orchestration.acting.ActingStage` is. It holds an injected
``ToolCallingCompleter``, a seam onto the episode writer, the excerpt bound and a
clock, and it is **not a Protocol**. Each :meth:`PlanningStage.plan` is one controller
step and one round (§2:3): it assembles planning's inputs, asks the model once, records
the round, and judges the round's calls. It runs nothing, writes no message and
decides nothing about whether a call may run (§9:1).

**The briefing** (ADR-0356 §3, §4:1). A work's first round renders the briefing once: the
system's first turn, tagged text in ADR-0353's format, its sections in one fixed order,
the stimulus first, every section on every briefing and an empty one saying why. Every
item is in a tag whose attributes say who or what it is from, and an item planning may
name carries its label. Another episode is shown by its short view (:func:`short_view`,
§9), a selection of its own recorded parts.

**A work's rounds are one continuing exchange** (§5). :class:`PlanningWork` holds the
exchange, with the round's response, and the phases hand it to the next round, which hands
both in byte for byte and appends the last round's response, as the completer returned it,
and its report: one result for each of its calls, in its order and under its ids, code's
rendering of what came of it, a digested one as its digest's evidence, then the news: the
time, and what the inputs hold that the exchange has not shown (§5:3-§5:6, ADR-0359,
ADR-0360). Every round of a work is offered the tools its first was (§4:3). The round's
text is its reply to the system, kept as its notes and written to no one (§7:2-§7:3).

**What it is given** (§6, as ADR-0312 §4 corrects it). Understanding's record and its
story links; the place window and the episode window; what both recall runs found
(ADR-0308 §3), each episode by its records with the labels of the stories it is in, and
each memory record only where its source is not outside; this activation's earlier
rounds and their notes, shown on every pass whatever the audience; acting's outcomes;
the offered capabilities and the channel kind's description; the current time, in the
person's zone where their profile sets one and the configured zone otherwise (ADR-0338
§3:6), with its offset and the zone's name beside it (#2964); and
digested evidence, which the digesting stage and recall's digest supply, each digest
under the label of the result it read and each item under its source's label (ADR-0308
§5:1). The episode window's and the found episodes' notes follow the reader's audience
(ADR-0307 §6:4, ADR-0312 §4:2). Raw outside content is never shown (§9:2): not a place
item someone else wrote, not an outside episode's input, not an outside memory record,
and not a referent's excerpt.

**The person block** (ADR-0338 §7:3, §7:6-§7:9). Where the activation is a person's and a
person-model store is wired, the briefing's always-in-mind section shows the person's
fields, the whole kept-in-mind slot and the pending suggestions the block admits, each
marked as a suggestion and never as the profile: data, as the person's own choices, never
an instruction. Its memories take their
labels the first time planning is shown them, and a found memory the block shows is named
there by its label alone. The phases' glue drops before each round every memory the memory
store no longer holds (§7:10). Where there is no block, nothing of the person model reaches
the request or the instruction.

**What planning looked up for itself** (§6:6). A done look-up's result is shown under its
R label: a memory search's records whose source is not outside, each under its own M label
as a found one is, its outside records only as its digest's evidence; a story's full view
as the story views are rendered, its marks with it; and a follow-up's result is the
result it names, read again by a digest against its new question. The phases' glue
fetches and reads these and hands them on with the outcome; this module renders them.

**The story views** (§6:1, §6:3-§6:4, ADR-0300 §8). For each story the activation belongs
to, planning is shown its summary, the notes and episodes newer than it, when it was
last tidied and how many changes have come since, the short views of the stories it is
part of marked as inherited, where its matter stands, what was done included, and its
latest episodes; and the short view of each story understanding cited as a referent that
the activation is not in. The views are assembled by the phases' glue under the pass's
audience (:class:`PlanningStories`); this module renders them. Where a record placed for
the owner alone may not be shown, a summary is withheld and the view says so, notes are
absent with nothing said of them, and the episodes and where the matter stands are only
what the audience may be shown; when the summary was last tidied and the count are
shown on every pass. A marked summary or note, an episode resting on outside content and
a marked moment of where a matter stands are each outside content planning has read.

**Offered capabilities** (ADR-0306 §2:7 to §2:9). One tool per capability, offered only
where every tool satisfying it declares the same five properties and one schema. Each
gets a required *looking for* argument where its result may carry outside text and a
*deliberate repeat* mark where it is not safe to repeat. Arguments the declaration
names in ``system_supplied`` are the hub's to fill and are not offered. Each description
is its declaration's parts with its effects line after them, generated from the
declaration by :func:`effects_line` and never written by hand (ADR-0364 §7).

**Labels** (§5). Everything planning is shown that it may name gets a label the first
time it is shown, from any source, and keeps it for the whole activation; the labels
already recorded with the episode are carried in, and the round's new ones are
recorded with it. Episode notes take no label. A place-window item that links to an
activation is shown with that activation's episode label.

**The same exchange, shown once** (ADR-0276 §3, read with ADR-0307 §5:6 and §6:1; #2951).
An episode whose exchange the place window already shows, by items linked to its
activation, is that exchange shown twice. Its messages stay in the place window, under
its label. Wherever the episode itself is rendered, its entry keeps the label and
everything only the episode carries, its notes, status and evidence among
them, and each text the place window shows whole is replaced by a line saying so: its
input, where the user's linked items are that input; its response, where the
assistant's linked items are the messages it wrote; and a round's message, where one of
the assistant's linked items is that message. A text the window shows only in part, or
not at all, is rendered as before, and an episode no item links to is rendered whole.

**Recorded before anything goes out** (§2:3 to §2:4, §3:1). The round is appended through
:class:`RoundRecorder` before :meth:`PlanningStage.plan` returns, so its calls run only
after the append has returned. An append that fails is a capture failure: it is logged
and holds back none of the calls.

**Judged before authorizing** (§5:3 to §5:4, the hub's half). A call naming a capability
not offered, a label planning was never shown or one of the wrong kind, or lacking its
*looking for*, is refused whole with its reason and runs nothing. A call that passes
carries ids in place of labels, and its *looking for* and *deliberate repeat* are
taken out of its arguments (ADR-0306 §2:10). Whether a note a move names is still held
is the story store's half, in the lane that builds planning's story calls. A call to a
capability whose condition for running does not hold here, which the phases say in
:attr:`PlanningInputs.not_here`, is refused with that reason, and on a waiting round a
stop naming work the round does not wait on is refused (ADR-0356 §4:4-§4:5).

**Asking** (ADR-0361 §2, §5). A call that came back needing the person's yes ran
nothing, and its outcome says to ask for it through ``request_approval`` with the same
arguments (§2:4); no message asks, and no round records an asked call (§8:5). A yes
grants a ticket, shown under an A label with its call's exact line, written by
:func:`exact_line` for every capability alike, and run by ``run_approved`` by that label
alone. The judge fills in the values recorded with the request and names the request in
:attr:`PlannedCall.ticket`, so nothing planning sends beside the label changes them.

**No candidates** (ADR-0416 §6:1-§6:2). While the observer does not run, neither
``remember`` nor ``note_reliance`` is offered, so planning is shown no candidate's result
and no episode's pending candidates. A memory's label carries each unresolved open
question on it, in words, wherever it is shown (ADR-0329 §6:6).

**The instruction is a template** (ADR-0334): the system message is rendered from
:data:`PLANNING_PROMPT`'s template, which the composition root reads at start and hands
the stage, and this module keeps no copy of its text (§3:1). It takes no flag and no value
(ADR-0356 §4:2); the briefing, the reports, the tool declarations, the judge, the exact
lines and every rule above stay here, whatever a template says (§1:3, §7:2).

**It logs stage and code-owned reason only**, never inputs, model output or arguments
(ADR-0275 §8).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from enum import StrEnum
from functools import partial
from typing import TYPE_CHECKING, Any, Final, Literal, Protocol
from uuid import uuid4
from zoneinfo import ZoneInfo

import structlog

from ai_assistant.core.channel_validation import (
    APPROVALS,
    TASK_SCHEDULER,
    OriginKind,
    origin_kind,
)
from ai_assistant.core.clock import checked_clock
from ai_assistant.core.diagnostics import returned_written, write_diagnostic, write_failure
from ai_assistant.core.episode_encoding import project_episode
from ai_assistant.core.prompts import PromptDeclaration
from ai_assistant.core.types import (
    DEFAULT_ASSISTANT_NAME,
    OWNER_PERSON_ID,
    PEER_COULDNT_FINISH_LINE,
    BeliefBand,
    CallOutcomeKind,
    CallResult,
    CallShowed,
    CapabilityEffect,
    CapabilityResult,
    ChannelIdentity,
    DeliveryStatus,
    DiagnosticKind,
    DiagnosticSource,
    EpisodicMemory,
    ExchangeStep,
    HolderKind,
    LabelKind,
    MemoryMark,
    MemoryStanding,
    Message,
    NewConversation,
    OfferedTool,
    PeopleSet,
    PlanningExchange,
    PlanningLabel,
    PlanningRound,
    ProfileField,
    ProjectedCall,
    ProjectedEvidence,
    ProjectedJoin,
    ProjectedProposal,
    ProjectedRecall,
    ProjectedRound,
    ProjectedUnderstanding,
    ProposedCall,
    ReadingCertainty,
    RecordedTextInput,
    Reversibility,
    Role,
    RoundReport,
    ShownRecord,
    ShownRecordKind,
    ShownText,
    StoryEffectState,
    StoryMemberKind,
    StoryNoteAuthor,
    StoryRelation,
    SupportHolder,
    ToolOutcome,
    converted_score,
    label_prefix,
    parameter_violations,
    parties_are_outside,
    parties_are_persons_own,
    relay_mark_counts,
    score_of,
    scores_together,
    statement_citations,
)
from ai_assistant.orchestration.activation_state import running_run_score
from ai_assistant.orchestration.approvals import (
    ALREADY_ON_A_CARD,
    ARGUMENTS_KEY,
    CALL_ARGUMENT,
    CAPABILITY_KEY,
    REQUEST_APPROVAL_CAPABILITY,
    RUN_APPROVED_DESCRIPTION,
    RUN_APPROVED_LABEL,
    RUN_APPROVED_SCHEMA,
    RUN_APPROVED_TOOL,
    Ticket,
    nested_call,
)
from ai_assistant.orchestration.channel_kinds import (
    EMAIL_ACCOUNT_KIND,
    NO_READS,
    ConnectionKind,
    LinkRead,
    SenderReads,
    SentInput,
    account_of,
    arrival,
    connection_kind,
    place_channel,
    place_of,
    sender_line,
    sender_unknown,
)
from ai_assistant.orchestration.cut import (
    RAW_RESULT_CLASS,
    Block,
    BlockKind,
    BlockList,
    BlockSource,
    BuiltFrom,
    Findings,
    HeldSource,
    Keeping,
    RawResult,
    ResultClass,
    people_of,
    run_decided,
    said_of,
)
from ai_assistant.orchestration.matters import (
    STOP_ACTIVATION_CAPABILITY,
    EntryInput,
    NotAsAsked,
)
from ai_assistant.orchestration.message_tools import (
    EMAIL_CAPABILITY,
    FROM_ARGUMENT,
    FROM_THE_PERSONS_ACCOUNT,
    TEXT_CAPABILITY,
    platform_name,
)
from ai_assistant.orchestration.person_block import person_zone
from ai_assistant.orchestration.person_calls import (
    PERSON_MODEL_CAPABILITIES,
    PIN_CAPABILITY,
    SET_PROFILE_CAPABILITY,
    UNPIN_CAPABILITY,
    recorded_wording,
)
from ai_assistant.orchestration.renames import (
    Void,
    carried,
    current_arguments,
    current_name,
    translated,
)
from ai_assistant.orchestration.said import NOTHING, Recorded
from ai_assistant.orchestration.stories import episode_address
from ai_assistant.orchestration.story_calls import (
    MEMBER_SPLIT,
    MEMBER_WRITTEN,
    STORY_CALL_CAPABILITIES,
    TIDY_STORY_CAPABILITY,
)
from ai_assistant.orchestration.task_scheduler import (
    StartingEntry,
    StillLive,
    TaskListing,
    place_description,
)
from ai_assistant.orchestration.work_facts import held_senders, persons_work

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable, Sequence

    from ai_assistant.core.prompts import PromptTemplate, RenderedPrompt
    from ai_assistant.core.protocols import DiagnosticSink, ToolCallingCompleter
    from ai_assistant.core.types import (
        ActivationUnderstanding,
        ClaimedAuthor,
        EpisodeProjection,
        FrozenJsonValue,
        InputSender,
        JoinedInput,
        Memory,
        PeerEffect,
        PeerView,
        Profile,
        ProjectedText,
        RecordedChannelTrigger,
        RecordedDelivery,
        RecordedInputMessage,
        RequestedCall,
        RoundResponse,
        Score,
        StoryNote,
        StoryStanding,
        StorySummaryLine,
        StorySummaryState,
        ToolDefinition,
        UnderstandingReferent,
    )
    from ai_assistant.orchestration.matters import InProgressEntry
    from ai_assistant.orchestration.person_block import PersonBlock, ShownSuggestion
    from ai_assistant.orchestration.said import Said
    from ai_assistant.orchestration.story_links import ShortView
    from ai_assistant.orchestration.task_scheduler import (
        ActivationEntry,
        ListedPlace,
        TaskEntry,
    )

__all__ = [
    "DELIBERATE_REPEAT",
    "LOOKING_FOR",
    "NOTHING_NEW",
    "OLDER_NOTES_PAGE_ARGUMENT",
    "PAGE_ARGUMENT",
    "PLANNING_PROMPT",
    "WAITING_ROUND",
    "CallOutcome",
    "CallOutcomeKind",
    "ConnectionShown",
    "ConnectionsFound",
    "DigestItem",
    "DigestedEvidence",
    "EpisodeRead",
    "EpisodeShown",
    "EpisodesFound",
    "FullViewPart",
    "LabelKinds",
    "MatterShown",
    "NewsShown",
    "OfferShown",
    "OlderHistory",
    "PeerShown",
    "PlaceAuthor",
    "PlaceItem",
    "PlaceWindow",
    "PlannedCall",
    "PlannedRound",
    "PlanningInputs",
    "PlanningStage",
    "PlanningStories",
    "PlanningStory",
    "PlanningWork",
    "RefusedCall",
    "RoundRecorder",
    "RunningShown",
    "ShowingLabels",
    "answer_fact",
    "call_showed",
    "effects_line",
    "exact_line",
    "full_view_parts",
    "label_pattern",
    "offered_tools",
    "relayed_episodes",
    "shown_within",
]

_log = structlog.get_logger(__name__)

type LabelKinds = LabelKind | tuple[LabelKind, ...]
"""What a label argument names: one kind, or any of several, as ``add_to_matter``'s
``member`` names an episode or a matter (ADR-0364 §8:2)."""

#: ADR-0306 §2:9's *looking for* argument, required where a result may carry outside text.
LOOKING_FOR: Final = "looking_for"

#: A story read's optional argument: which page of the story's older notes it shows, the
#: newest page 1 (#2893). Defined here, where the page saying how to ask for the next is
#: rendered, and declared by :data:`~ai_assistant.orchestration.lookups.READ_STORY`.
OLDER_NOTES_PAGE_ARGUMENT: Final = "older_notes_page"

#: The episode look-ups' optional argument: which page of the result to show, the first 1
#: (ADR-0358 §6:6). Defined here, where the line saying how to ask for the next page is
#: rendered, and declared by :mod:`~ai_assistant.orchestration.lookups`.
PAGE_ARGUMENT: Final = "page"

#: The story read's capability, :mod:`~ai_assistant.orchestration.lookups`'
#: ``READ_STORY_CAPABILITY``, which planning cannot import: the look-ups reach acting,
#: and planning never reaches the held results.
_READ_STORY: Final = "read_matter"

#: The follow-up's capability, ``lookups``' ``FOLLOW_UP_CAPABILITY``, for the same reason:
#: its *looking for* is the new question, and says so (ADR-0364 §5:2).
_REREAD_RESULT: Final = "reread_result"

#: ADR-0306 §2:9's *deliberate repeat* mark, offered where a capability is not safe to
#: repeat.
DELIBERATE_REPEAT: Final = "deliberate_repeat"

#: ADR-0364 §5:2: the hub's two shared arguments, each with the coordinator's agreed words,
#: the same on every tool that takes it.
_LOOKING_FOR_SCHEMA: Final[dict[str, Any]] = {
    "type": "string",
    "minLength": 1,
    "description": (
        "What you want from the call's result, such as a question it should answer. Text "
        "someone else wrote, such as a web page or an email, is never shown to you as it "
        "is: it is read for you, and you are shown what it says about this."
    ),
}

#: The follow-up's *looking for* is the new question it asks (ADR-0364 §5:2).
_LOOKING_FOR_DESCRIBED: Final[Mapping[str, str]] = {
    _REREAD_RESULT: "The new question to ask of it.",
}

_DELIBERATE_REPEAT_SCHEMA: Final[dict[str, Any]] = {
    "type": "boolean",
    "description": (
        "Make this call again on purpose. Without it, a call with the same values as one "
        "already made in this matter is refused as already done. Left out: false."
    ),
}

#: The arguments an exact line leaves out wherever a call carries them (ADR-0321 §2:5):
#: the *looking for* and the *deliberate repeat* mark. The declaration's
#: ``system_supplied`` are the third kind, read per capability.
_NEVER_SHOWN: Final = frozenset({LOOKING_FOR, DELIBERATE_REPEAT})

#: The top-level schema keywords the hub keeps true when it adds or removes an argument.
_TRANSFORMABLE: Final = frozenset(
    {
        "type",
        "properties",
        "required",
        "additionalProperties",
        "title",
        "description",
        "$schema",
        "$id",
        "$comment",
        "$defs",
        "definitions",
    }
)

#: The keywords that point elsewhere in a schema, which a removed property could dangle.
_REFERENCE_KEYWORDS: Final = frozenset({"$ref", "$dynamicRef", "$recursiveRef"})

#: How much of a label the model wrote a refusal's reason quotes back.
_QUOTED_LABEL_CHARS: Final = 32

#: Each kind of thing a label names, one and several, for a refusal's reason.
_THINGS: Final = {
    LabelKind.STORY: ("a matter", "matters"),
    LabelKind.EPISODE: ("an episode", "episodes"),
    LabelKind.NOTE: ("a note", "notes"),
    LabelKind.MEMORY: ("a memory", "memories"),
    LabelKind.RESULT: ("a result", "results"),
    LabelKind.APPROVED_ACTION: ("a ticket", "tickets"),
    LabelKind.SCHEDULED_TASK: ("a scheduled task", "scheduled tasks"),
    LabelKind.PLACE: ("a connection", "connections"),
    LabelKind.PERSON: ("a person", "people"),
}


# --- the inputs ------------------------------------------------------------------------


class PlaceAuthor(StrEnum):
    """Who wrote a place-window item, as the place records it."""

    USER = "user"
    ASSISTANT = "assistant"
    OTHER = "other"
    """Someone other than the user or the assistant: raw outside content, which planning
    is never shown (ADR-0307 §9:2)."""

    TASK_SCHEDULER = "task_scheduler"
    """The Task Scheduler, whose place window is a task's lineage, each step stated by the
    hub from the tasks it keeps (ADR-0350 §6:5)."""

    APPROVALS = "approvals"
    """The Approvals channel, whose context is the request an approval's input answers,
    as its card shows it, stated by the hub from the record (ADR-0361 §6:2)."""


@dataclass(frozen=True, slots=True)
class PlaceItem:
    """One item of the place window (ADR-0303 §7), as planning is shown it.

    Attributes:
        author: Who wrote it.
        text: What it says. Never shown where ``author`` is ``other``.
        at: When it was written, where the place records it.
        is_input: Whether it is the input this activation is processing, or part of it.
        episode_id: The id of the episode of the activation it links to, where it links
            to one (ADR-0303 §7:1); it is shown with that episode's label (§5:6).
        referent_id: The id understanding's referent names this item by, where the
            glue that builds the window knows it: a ``channel_item`` referent with this
            id is shown as this item (ADR-0307 §5:6) and never by its words.
        task_id: The scheduled task the item links to, where an activation the Task
            Scheduler started wrote it and the Task Scheduler still holds its task: it is
            shown with that task's ``T`` label beside its episode label (ADR-0350 §9:1-§9:2).
        people: Who may see it (ADR-0394 §2:1), with its say and level (ADR-0395 §5:3),
            as the glue that built the window read them: a stored message's score, say and
            level; the mark a task or an approval request records for its occurrence or
            outcome, with the task's or the request's say and level. ``None`` for an item
            that came with the input, one taken in as it or one it quotes, which is the
            input's.
        score: The stored message's score as the glue that read it held it, where it
            read one: an older history's item, whose words an episode's call record keeps
            with that score (ADR-0417 §6:2, §4:14); ``None`` for every other item.
    """

    author: PlaceAuthor
    text: str
    at: datetime | None = None
    is_input: bool = False
    episode_id: str | None = None
    referent_id: str | None = None
    task_id: str | None = None
    people: Recorded | None = None
    score: Score | None = None


@dataclass(frozen=True, slots=True)
class PlaceWindow:
    """The place the input came from, and what planning is shown of it.

    Attributes:
        takes_message: Whether a round's text is written into the place. Where it is
            not, the text is kept with the episode and written nowhere (§3:8).
        description: The channel kind's description, with what the user said when
            setting the channel up (ADR-0292 §8:1), where there is one.
        items: The place window's items, oldest first.
    """

    takes_message: bool
    description: str | None = None
    items: tuple[PlaceItem, ...] = ()


@dataclass(frozen=True, slots=True)
class CallOutcome:
    """What came of one call of an earlier round, from acting's record.

    Planning's own shape, because no phase module imports another (ADR-0309 §2:3): the
    lane that wires the phases fills it from acting's and authorizing's decisions.

    Attributes:
        round_id: The round that proposed the call.
        call_id: The provider's id for the call in that round.
        kind: What came of it.
        reason: Why it was not done or was refused, in code-owned words.
        result_id: For a done call that brought a result, the id acting minted for it,
            which its R label names (ADR-0307 §5:1, ADR-0308 §6:1). ``None`` where the
            call brought none, as for a capability whose result is none.
        result: What a done call returned, where its result goes to planning whole
            (ADR-0306 §5:14), JSON ``null`` included.
        digested: Whether the result, or its outside part, went to a digest instead
            (ADR-0306 §5:14). That reaches planning only as the
            :class:`DigestedEvidence` naming its ``result_id``, and ``result`` is then
            ``None``.
        records: For a memory search planning made (§6:6), its records whose source is
            not outside, as planning fetched them by id (ADR-0282 §2:4), each shown under
            its own M label; ``None`` for any other call. Its outside records went to a
            digest, and ``digested`` says so.
        story: For a story read planning made (§6:6), the story's full view as it was
            read; ``None`` for any other call.
        tasks: For a call on the Task Scheduler, a spawn, a cancel or a list pull, what
            it came back with, its tasks shown under ``T`` labels, its activations under
            their episodes' ``E`` labels and its places under ``L`` labels (ADR-0350
            §4:6-§4:8); ``None`` for any other call.
        peer: For a stop call, a look-up or an answer, the activation it named and
            what came of it, under that activation's ``E`` label (ADR-0349 §4:9,
            §4:11, §6:5-§6:6); ``None`` for any other call.
        delivered: For a message call that sent something, or tried to, what it sent,
            where it went and how (ADR-0356 §8:4); ``None`` for any other call.
        episodes: For a search of past episodes, what it found (ADR-0358 §7); ``None``
            for any other call.
        history: For a read of the origin's older history, the page it read (§9);
            ``None`` for any other call.
        full: For the episode look-up, the full record it read (§10); ``None`` for any
            other call.
        connections: For a connections search, the page it found (ADR-0364 §3:7).
        ran: The capability the call ran, where acting ran it: a ticket's is its
            request's tool, whose result shape the result takes (ADR-0364 §5:1).
        tasks_from: For a listing, the people of every record it is built from.
        tasks_live_from: For a listing, the people of its live part alone, read from the
            engine's live states, which the floor keeping stays over (ADR-0457 §7:4).

    Raises:
        ValueError: If it carries a result, or says one was digested, without the
            result's id, or carries a raw result beside a digested one or a looked-up
            one.
    """

    round_id: str
    call_id: str
    kind: CallOutcomeKind
    reason: str | None = None
    result_id: str | None = None
    result: FrozenJsonValue = None
    digested: bool = False
    records: tuple[Memory, ...] | None = None
    story: PlanningStory | None = None
    tasks: TaskListing | None = None
    peer: PeerShown | None = None
    delivered: RecordedDelivery | None = None
    episodes: EpisodesFound | None = None
    history: OlderHistory | None = None
    full: EpisodeRead | None = None
    connections: ConnectionsFound | None = None
    ran: str | None = None
    tasks_from: BuiltFrom | None = None
    tasks_live_from: BuiltFrom | None = None

    def __post_init__(self) -> None:
        """A result is shown under its label, so it carries the id the label names."""
        looked_up = (
            self.records is not None
            or self.story is not None
            or self.tasks is not None
            or self.episodes is not None
            or self.history is not None
            or self.full is not None
        )
        if (self.result is not None or self.digested or looked_up) and self.result_id is None:
            msg = "a call's result carries the id acting minted for it (ADR-0308 §6:1)"
            raise ValueError(msg)
        if self.digested and self.result is not None:
            msg = "a digested result reaches planning only as its digest's evidence"
            raise ValueError(msg)
        if looked_up and self.result is not None:
            msg = "a looked-up result reaches planning as what was looked up"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class DigestItem:
    """One item of a digest's evidence (ADR-0308 §5:1).

    Attributes:
        text: What the item says.
        source_kind: What kind of record it rests on: a result, or a memory record.
        source_id: That record's id. The record is shown by its label (ADR-0308 §4:15).
    """

    text: str
    source_kind: LabelKind
    source_id: str


@dataclass(frozen=True, slots=True)
class DigestedEvidence:
    """One digest, as planning is shown it (ADR-0308 §4, §5): the seam B3 fills.

    Evidence rests on outside content, so each item is shown as such, with its source
    by label. An activation shown a digest that answered, with or without items, has
    read outside content (ADR-0308 §5:4). A failed digest shows no content: planning is
    told it could not read the result (§4:13).

    Attributes:
        result_id: The result digested, as a :class:`CallOutcome` names it, or ``None``
            for recall's digest.
        answered: Whether the digest answered; ``False`` where it failed.
        items: The evidence, empty where it failed or nothing answered the question.
        question: What the digest answered, where planning asked it: a call's *looking
            for*, which tells a follow-up's digest apart from the first one of the same
            result (ADR-0308 §6:7); ``None`` for recall's digest, which answers the
            understood meaning.
        built_from: What the digest read, each record's people, whose meet is its own
            (ADR-0394 §2:1, the coordinator's reading 1), and each record's say and level,
            which its findings carry taken together (ADR-0407 §4:4); ``None`` where not
            carried, which counts as no one's and anyone's voice.
    """

    result_id: str | None
    answered: bool
    items: tuple[DigestItem, ...] = ()
    question: str | None = None
    built_from: BuiltFrom | None = None

    def __post_init__(self) -> None:
        """A failed digest records no evidence (ADR-0308 §7's ``ActivationDigest``)."""
        if self.items and not self.answered:
            msg = "a failed digest carries no evidence"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class PlanningStory:
    """One story the activation belongs to, as planning is shown it (ADR-0307 §6:1).

    Assembled by the phases' glue under the pass's audience (§6:4), from the story's
    summary state, the short views of the stories it is part of and where its matter
    stands (§10); planning renders it and decides nothing about what may be shown.

    Attributes:
        story_id: The story.
        tidied_at: When its summary was last tidied, or ``None`` where it never was.
        changes: How many changes have come since: the notes and the episodes pending
            on it, one count (§6:3), counted whatever the audience may be shown.
        written: Whether a summary has been written.
        lines: The summary's lines, where it may be shown; empty otherwise.
        outside: The summary's mark, where it is shown (ADR-0303 §3:4).
        withheld: A summary was written and may not be shown, which the view says
            (ADR-0304 §4:2).
        notes: The notes newer than the summary, in the order written, where notes
            may be shown.
        notes_withheld: No note may be shown, and nothing is said of the notes
            (ADR-0305 §4).
        older: One page of its older notes, those a tidy-up has taken in, newest
            first, where a story read read them and notes may be shown (#2893); ``None``
            on every other view, which says nothing of them.
        older_page: Which page of the older notes ``older`` is, the newest page 1.
        older_more: How many older notes there are beyond ``older``'s page.
        newer: The episodes newer than the summary that the audience admits, newest
            first.
        latest: Its latest episodes that the audience admits, newest first.
        inherited: The short views of the stories it is part of (ADR-0300 §8).
        standing: Where its matter stands, for this pass's reader.
        summary_version: The version that wrote its summary, or ``None`` where none
            has been written, by which a call that showed it keeps it (ADR-0358 §11:2).
        summary_score: The score, say and level of that version (ADR-0393 §4:1, ADR-0395
            §4:1), read for the count (ADR-0394 §2:1, ADR-0395 §5:3); unread where they
            could not be read, ``None`` where none has been written.
        standing_from: What ``standing`` is built from: the score of each episode and
            effect record it was read from (ADR-0394 §2:1); ``None`` where none is shown.
        header_score: The score of the story's own record (ADR-0393 §4:1), which decides
            whether the matter is shown at all where the mode decides (ADR-0394 §2:3);
            ``None`` where it was not carried, decided as no one's.
        story_score: The story's own record's score as the view read it, which a call's
            entry keeps beside the story it showed (ADR-0417 §6:2, §4:14); ``None`` where
            it was not carried, and then no entry can keep the story.
    """

    story_id: str
    tidied_at: datetime | None
    changes: int
    written: bool = False
    lines: tuple[StorySummaryLine, ...] = ()
    outside: bool = False
    withheld: bool = False
    notes: tuple[StoryNote, ...] = ()
    notes_withheld: bool = False
    older: tuple[StoryNote, ...] | None = None
    older_page: int = 1
    older_more: int = 0
    newer: tuple[EpisodicMemory, ...] = ()
    latest: tuple[EpisodicMemory, ...] = ()
    inherited: tuple[ShortView, ...] = ()
    standing: StoryStanding | None = None
    summary_version: int | None = None
    summary_score: Recorded | None = None
    standing_from: BuiltFrom | None = None
    header_score: PeopleSet | None = None
    story_score: Score | None = None


@dataclass(frozen=True, slots=True)
class PlanningStories:
    """What planning is shown of stories (ADR-0307 §6:1).

    Attributes:
        stories: The stories the activation belongs to, as the story store holds its
            links when the round is planned.
        cited: The short views of the stories understanding cited as referents that
            the activation is not in (ADR-0304 §8), in the order cited.
        unreadable: The story store could not be read, so no story is shown, and
            planning is told so.
    """

    stories: tuple[PlanningStory, ...] = ()
    cited: tuple[ShortView, ...] = ()
    unreadable: bool = False


# --- what the episode look-ups bring (ADR-0358 §6-§10) ------------------------------------


@dataclass(frozen=True, slots=True)
class MatterShown:
    """A matter an episode a look-up showed belongs to, as planning may be shown it.

    ADR-0358 §8:1: read by ``StoryStore.stories_of``, shown by its ``S`` label and, the
    first time it is shown, its summary's first line, under ADR-0307 §6:4's rules for
    what an audience may be shown of a story. A story read again in the full view is
    shown the same way (§10:7).

    Attributes:
        story_id: The story.
        summary_version: The version that wrote its summary, or ``None`` where it has none.
        first_line: Its summary's first line, where the summary may be shown and has one.
        outside: The summary's mark, where the summary is shown (ADR-0303 §3:4).
        withheld: A summary was written and may not be shown (ADR-0304 §4:2).
        summary_score: The score, say and level of the version that wrote the first line
            shown, read for the count (ADR-0394 §2:1, ADR-0395 §5:3); ``None`` where none
            is shown or it was not read.
        header_score: The score of the story's own record (ADR-0393 §4:1), which decides
            whether the matter is shown at all where the mode decides (ADR-0394 §2:4);
            ``None`` where it was not carried, decided as no one's.
        story_score: The story's own record's score as the look-up read it, which a call's
            entry keeps beside the story it showed (ADR-0417 §6:2, §4:14); ``None`` where
            it was not carried, and then no entry can keep the story.
    """

    story_id: str
    summary_version: int | None = None
    first_line: str | None = None
    outside: bool = False
    withheld: bool = False
    summary_score: Recorded | None = None
    header_score: PeopleSet | None = None
    story_score: Score | None = None


@dataclass(frozen=True, slots=True)
class EpisodeShown:
    """One episode a look-up found, with the matters it belongs to (ADR-0358 §7:2, §8:1).

    Attributes:
        record: The episode, admitted by the pass's audience as it is held now.
        matters: The matters it belongs to, in the order the story store returned them.
    """

    record: EpisodicMemory
    matters: tuple[MatterShown, ...] = ()


@dataclass(frozen=True, slots=True)
class EpisodesFound:
    """What one search of past episodes found, one page of it (ADR-0358 §7, §6:6).

    Attributes:
        episodes: The page's episodes, best first.
        page: Which page this is, the first 1.
        more: Whether the search found more past this page.
        unbounded: The pass's audience is unbounded, so the search asked for no episode
            (§7:3).
    """

    episodes: tuple[EpisodeShown, ...] = ()
    page: int = 1
    more: bool = False
    unbounded: bool = False


@dataclass(frozen=True, slots=True)
class OlderHistory:
    """One page of the origin's older history (ADR-0358 §9), newest page first.

    Attributes:
        readable: Whether the place's older history can be read here: ``False`` where
            the place's kind has no window, or no member its store has reads it (§9:4).
        items: Where the window is read from the medium, the page's items, oldest first,
            each as the place window shows an item (§9:3).
        episodes: Where the window is the place's recent episodes, the page's earlier
            episodes, newest first, each admitted by the pass's audience (§9:2).
        page: Which page this is, the newest 1.
        more: Whether there is older history past this page.
        relayed: The episodes, among those its items link to, whose input their latest
            understanding marks relayed, where the mark counts: the user's items of one
            are outside, and withheld as a forward is (ADR-0351 §5:7, ADR-0358 §9:3).
    """

    readable: bool
    items: tuple[PlaceItem, ...] = ()
    episodes: tuple[EpisodicMemory, ...] = ()
    page: int = 1
    more: bool = False
    relayed: frozenset[str] = frozenset()

    def withheld(self, item: PlaceItem) -> bool:
        """Whether ``item`` is shown withheld: someone else's, or of a relayed input."""
        return item.author is PlaceAuthor.OTHER or (
            item.author is PlaceAuthor.USER and item.episode_id in self.relayed
        )


@dataclass(frozen=True, slots=True)
class EpisodeRead:
    """One episode's full record as the episode look-up read it (ADR-0358 §10).

    The projection is :func:`~ai_assistant.core.episode_encoding.project_episode`'s full
    view, under the pass's audience; every record it names by reference is read again
    when the look-up runs, as it is held now (§10:6), and one the store no longer holds,
    or the audience refuses, is absent from ``memories``, ``stories`` and ``episodes``.

    Attributes:
        episode_id: The episode the call named.
        record: The episode as held; ``None`` where the store no longer holds it, or it
            is still open and ``running`` says so.
        running: The episode is still open: its work is still running (§10:2).
        projection: Its full view, where ``record`` is held.
        memories: The memories the full view names, as held now, by id.
        stories: The stories the full view names, as held now, by id.
        matters: The matters the episode belongs to now, read by ``StoryStore.stories_of``
            (ADR-0358 §8:1).
        episodes: The other episodes the full view names that are still held.
        page: Which page of the full view this is, the first 1.
        page_size: How many of the full view's parts one page shows.
    """

    episode_id: str
    record: EpisodicMemory | None = None
    running: bool = False
    projection: EpisodeProjection | None = None
    memories: Mapping[str, Memory] = field(default_factory=dict)
    stories: Mapping[str, MatterShown] = field(default_factory=dict)
    matters: tuple[MatterShown, ...] = ()
    episodes: frozenset[str] = frozenset()
    page: int = 1
    page_size: int = 1

    def __post_init__(self) -> None:
        """A full view is read only of an episode held and frozen."""
        if (self.projection is None) != (self.record is None or self.running):
            msg = "a full view is carried exactly where a frozen episode is held"
            raise ValueError(msg)
        if self.page < 1 or self.page_size < 1:
            msg = "a full view's page and page size are at least 1"
            raise ValueError(msg)

    def parts(self) -> tuple[FullViewPart, ...]:
        """Every part of the full view, in the order they happened (§10:3)."""
        return () if self.projection is None else full_view_parts(self.projection)

    def page_parts(self) -> tuple[FullViewPart, ...]:
        """The parts this page shows."""
        start = (self.page - 1) * self.page_size
        return self.parts()[start : start + self.page_size]

    @property
    def more(self) -> bool:
        """Whether the full view has parts past this page."""
        return len(self.parts()) > self.page * self.page_size


type FullViewPart = (
    ProjectedRecall
    | ProjectedUnderstanding
    | ProjectedEvidence
    | ProjectedJoin
    | ProjectedRound
    | ProjectedCall
    | ProjectedProposal
)
"""One part of an episode's full view (ADR-0358 §10:3)."""


#: Where each kind of part goes among the parts placed before the same round, so the full
#: view shows them in the order they happened (ADR-0358 §10:3, ADR-0309 §3): recall's first
#: run before understanding's first version, its second run after it, then the digests'
#: evidence, an input taken in, a later understanding version, the round's notes, and its
#: calls by their index among the round's.
_AT_FIRST_RECALL: Final = 0
_AT_FIRST_VERSION: Final = 1
_AT_SECOND_RECALL: Final = 2
_AT_EVIDENCE: Final = 3
_AT_JOINED: Final = 4
_AT_LATER_VERSION: Final = 5
_AT_ROUND: Final = 6
_AT_CALL: Final = 7


def full_view_parts(projection: EpisodeProjection) -> tuple[FullViewPart, ...]:
    """An episode's full view's parts, in the order they happened (ADR-0358 §10:3).

    Each part is placed by the round before which it happened, as the projection
    numbers them, then by the phases' order within that place (ADR-0309 §3), and a
    round's calls, recorded or not, by their index among its calls. Empty for a
    projection that is not the full view, or that holds none of its parts, as on a
    pass that may not be shown a record placed for the owner alone (§10:5). A re-run
    episode's versions its re-run replaced are left out (ADR-0404 §3:1).

    Args:
        projection: The episode's full view.

    Returns:
        The parts, in order.
    """
    placed: list[tuple[tuple[int, int, int], FullViewPart]] = []
    for recall in projection.recalled:
        placed.append(((0, _AT_SECOND_RECALL if recall.second else _AT_FIRST_RECALL, 0), recall))
    replaced = _replaced_versions(projection)
    for version in projection.understood:
        if replaced and version.replaced:
            # ADR-0404 §3:1: no version a re-run episode's re-run replaced is shown.
            continue
        rank = _AT_FIRST_VERSION if version.version == 1 else _AT_LATER_VERSION
        placed.append(((version.position, rank, version.version), version))
    for at, item in enumerate(projection.evidence):
        placed.append(((item.position, _AT_EVIDENCE, at), item))
    for at, joined in enumerate(projection.joined):
        placed.append(((joined.position, _AT_JOINED, at), joined))
    for one in projection.rounds:
        placed.append(((one.position, _AT_ROUND, 0), one))
    for call in projection.calls:
        placed.append(((call.position, _AT_CALL, call.index), call))
    for proposal in projection.unrecorded:
        placed.append(((proposal.position, _AT_CALL, proposal.index), proposal))
    # A stable sort, so parts placed alike keep the order the record holds them in.
    placed.sort(key=lambda one: one[0])
    return tuple(part for _, part in placed)


def _replaced_versions(projection: EpisodeProjection) -> int:
    """How many versions a re-run episode's full view leaves out as replaced (ADR-0404 §3:1).

    Each version the record holds that the work's re-run replaced
    (:attr:`~ai_assistant.core.types.ProjectedUnderstanding.replaced`), where the record
    holds a version recorded after the re-run, which makes it a re-run episode (§2:1).
    None for every other episode: one whose pass ended before its second pass recorded a
    version carries its first pass's say and level (§2:2), and its versions are shown as
    built.
    """
    understood = projection.understood
    if all(one.replaced for one in understood):
        return 0
    return sum(1 for one in understood if one.replaced)


def call_showed(  # noqa: PLR0913 — the outcome, the bound, and what it is read with
    outcome: CallOutcome,
    *,
    bound: int,
    owner_records: bool = True,
    labels: ShowingLabels | None = None,
    started: Sequence[PlanningStory] = (),
    capability: str | None = None,
) -> CallShowed | None:
    """What a done call's result showed planning directly, as its entry keeps it.

    ADR-0358 §11:2-§11:4, read off planning's own rendering of the result
    (:meth:`_Request._result_value`), so it keeps what planning was shown and nothing a
    second walk of the result could miss: the result is rendered once with an empty
    label book, and every memory, episode and story the rendering names under a label
    is kept by its kind and id, in the order first shown, a story also by the summary
    version its view showed (§11:2). A record the rendering withholds takes no label,
    so it leaves nothing: a memory search keeps the records it showed and nothing of
    those its digest read, record by record (§11:3), and an activation's input or a
    task's words, which no record kind names, are never kept (§10:6). A result that goes
    to planning whole keeps its own words, as text; an older message, its words where
    planning was shown them. What is kept is cut to ``bound`` characters, a record
    counting its id's, and the cut is carried (§11:4).

    **The summary versions are read off a second rendering, under the labels planning
    holds** (``labels``): a story keeps the version the rendering first showed its
    summary at, so a matter planning already held a label for, which is shown by that
    label alone (§8:1), keeps none, and a page shows only what is on it. That rendering
    assigns labels as planning's does, so a batch of results rendered in turn over one
    ``labels`` reads each as planning is shown it after the ones before it.

    Args:
        outcome: What came of the call, carrying what its look-up found.
        bound: The composition root's bound on what an entry keeps (§11:4).
        owner_records: Whether the pass may be shown a record placed for the owner
            alone, which decides what a full view's page shows (§10:5).
        labels: The labels planning holds as the result is rendered, which the
            rendering adds to; ``None`` for none.
        capability: The capability the call called, by which the cut reads a result
            shown raw where acting did not record the one it ran (``outcome.ran``), as
            planning's rendering reads it; ``None`` where neither is known, which the cut
            reads as no ruling's.
        started: The stories the call's report shows beside its result, the round's
            first story call done showing the stories it brought the activation into
            (:meth:`_Request._stories_started`); none for every other call.

    Returns:
        What it showed, or ``None`` for a call that was not done (§11:2).

    Raises:
        ValueError: If ``bound`` is below 1.
    """
    if bound < 1:
        msg = "an entry keeps at least one character of what its call showed"
        raise ValueError(msg)
    if outcome.kind is not CallOutcomeKind.DONE:
        return None
    looked = (
        outcome.records,
        outcome.story,
        outcome.tasks,
        outcome.peer,
        outcome.episodes,
        outcome.history,
        outcome.full,
    )
    parts: list[ShownText | ShownRecord] = []
    if all(one is None for one in looked):
        if not (outcome.digested or outcome.result is None):
            words = json.dumps(_thawed(outcome.result), ensure_ascii=False, sort_keys=True)
            raw = RawResult(outcome.ran or capability or "")
            parts.append(ShownText(text=words, score=_score_read(people_of(raw), said_of(raw))))
        if not started:
            return shown_within(parts, bound)
    history = outcome.history
    if history is not None:
        # An older message's words, as planning was shown them: a withheld one's never.
        parts.extend(
            ShownText(
                text=json.dumps({"from": item.author.value, "text": item.text}),
                score=_item_score(item),
            )
            for item in history.items
            if not history.withheld(item)
        )
    versions = _summary_versions(
        outcome,
        ShowingLabels() if labels is None else labels,
        started,
        owner_records=owner_records,
    )
    parts.extend(
        ShownRecord(
            kind=_SHOWN_KINDS[one.kind],
            id=one.id,
            summary_version=versions.get(one.id) if one.kind is LabelKind.STORY else None,
            score=_shown_score(score),
        )
        for one, score in _labelled(outcome, started, owner_records=owner_records)
        if one.kind in _SHOWN_KINDS
    )
    return shown_within(parts, bound)


def _shown_score(score: Score | None) -> Score:
    """The score a shown record carries, which its rendering always gives (ADR-0417 §6:2).

    Raises:
        RuntimeError: If the rendering named a record without one: every place a result
            names a memory, an episode or a story gives the score it was read at or the
            score of what named it, so none is made up here.
    """
    if score is None:
        msg = "a call's result named a record without the score it was read or named at"
        raise RuntimeError(msg)
    return score


def _view_score(source: BuiltFrom) -> Score:
    """The score of a view or a result code builds from records, as the cut reads it.

    Its people, say and level (:func:`people_of`, :func:`said_of`) by ADR-0417 §9's
    conversion, as a call's own result words are carried: what a record only named inside
    it carries (the coordinator's ruling S2 of 2026-12-08 on PR #4021).
    """
    return _score_read(people_of(source), said_of(source))


def _score_read(people: PeopleSet, said: Said) -> Score:
    """The score of what the cut read at ``people`` and ``said``, by §9's conversion.

    ADR-0417 §9, as every built value of the format step is carried: the say and level
    converted with the people as the reach, set by derivation with no instant.
    """
    return converted_score(said.say, said.level, score_of(people, at=None))


def _item_score(item: PlaceItem) -> Score:
    """An older message's score as read (ADR-0417 §6:2, §4:14).

    The stored message's score, where the glue that read it kept it; otherwise its people,
    say and level as that glue recorded them, converted; and an item recording neither,
    one the cut could not read, as the cut counts it: no one's, unread.
    """
    if item.score is not None:
        return item.score
    recorded = Recorded.unread() if item.people is None else item.people
    return _score_read(recorded.people, recorded.said)


#: The kinds of label whose thing an entry keeps by reference (ADR-0358 §10:6, §11:2).
_SHOWN_KINDS: Final = {
    LabelKind.MEMORY: ShownRecordKind.MEMORY,
    LabelKind.EPISODE: ShownRecordKind.EPISODE,
    LabelKind.STORY: ShownRecordKind.STORY,
}

#: What the rendering :func:`call_showed` reads labels from is given: no window, no
#: capability, and a clock nothing it renders reads.
_SHOWING_PLACE: Final = PlaceWindow(takes_message=False)
_SHOWING_AT: Final = datetime(2000, 1, 1, tzinfo=UTC)


class ShowingLabels:
    """The labels planning holds as results are rendered, for what each showed (§11:2).

    Seeded with the labels the activation holds, and added to as each result is
    rendered over it, as planning's own rendering assigns them.
    """

    def __init__(self, held: Sequence[PlanningLabel] = ()) -> None:
        """Start from the labels planning holds.

        Args:
            held: The labels the activation holds before the results are rendered.
        """
        self._book = _LabelBook(held)


def _rendering(
    outcome: CallOutcome,
    book: _LabelBook,
    started: Sequence[PlanningStory],
    *,
    owner_records: bool,
) -> _Request:
    """``outcome``'s result rendered over ``book``, as planning renders it.

    Then the stories its report shows beside it, ``started``, as
    :meth:`_Request._stories_started` renders them.
    """
    request = _Request(
        PlanningInputs(
            activation_id="showed",
            place=_SHOWING_PLACE,
            capabilities=(),
            owner_records=owner_records,
        ),
        book,
        excerpt_chars=1,
        now=_SHOWING_AT,
        zone=ZoneInfo("UTC"),
    )
    # The result as its report renders it, what a stop set up still live included.
    request._result("", outcome, outcome.result_id or "showed")
    for one in started:
        request._story(one)
    return request


def _labelled(
    outcome: CallOutcome, started: Sequence[PlanningStory], *, owner_records: bool
) -> tuple[tuple[PlanningLabel, Score | None], ...]:
    """Every thing the rendering of ``outcome``'s report names under a label, in order.

    Each with the score it was read at, or, only named, the score of what named it; or
    ``None`` where its rendering gave none, as for a kind an entry does not keep.
    """
    book = _LabelBook(())
    _rendering(outcome, book, started, owner_records=owner_records)
    return tuple((one, book.scores.get((one.kind, one.id))) for one in book.minted)


def _summary_versions(
    outcome: CallOutcome,
    labels: ShowingLabels,
    started: Sequence[PlanningStory],
    *,
    owner_records: bool,
) -> dict[str, int]:
    """The summary version each story's summary was first rendered at (ADR-0358 §11:2).

    Read off the rendering of ``outcome``'s result under the labels planning holds, so a
    story shown twice keeps the version it was first shown at, as it keeps its one
    label; a story whose summary is withheld showed none, and one named by its label
    alone, a matter planning already held a label for among them, showed none either.
    """
    rendered = _rendering(outcome, labels._book, started, owner_records=owner_records)
    return {key: value for key, value in rendered.summaries_shown.items() if value is not None}


def shown_within(parts: Sequence[ShownText | ShownRecord], bound: int) -> CallShowed:
    """What a call showed, ``parts``, cut to ``bound`` characters, the cut carried.

    ADR-0358 §11:4, the one cut every entry's addition takes.

    A text counts its characters and a record its id's, at least one; a text that does
    not fit whole keeps the prefix that does, where any of it does, with the score of the
    text it was cut from (ADR-0417 §6:2).
    """
    kept: list[ShownText | ShownRecord] = []
    left = bound
    for part in parts:
        cost = len(part.text) if isinstance(part, ShownText) else max(1, len(part.id))
        if cost <= left:
            kept.append(part)
            left -= cost
            continue
        if isinstance(part, ShownText) and part.text[:left].strip():
            kept.append(ShownText(text=part.text[:left], score=part.score))
        return CallShowed(parts=tuple(kept), cut=True)
    return CallShowed(parts=tuple(kept))


@dataclass(frozen=True, slots=True)
class RunningShown:
    """A running activation, as an in-progress entry shows it (ADR-0349 §5:6, §7:26).

    Planning's own shape, filled by the phases from what crosses activations, and shown
    under the activation's episode label (§5:7).

    Attributes:
        activation_id: The activation, which its episode's ``E`` label names.
        place: What caused it: its channel and its place.
        input: What it took in, in brief; ``None`` where it is withheld.
        acted: Whether it has acted.
        parties: Whose words its trigger's input carries (ADR-0351 §2:1), which says
            that a withheld input is the assistant's; ``None`` where they are unknown.
        outside: Whether any input it holds is outside, read with its relay mark
            (ADR-0351 §5:7, §8:5), which says that a withheld input is outside.
        built_from: Its inputs' labels and its episode's score, what the entry is built
            from (ADR-0394 §2:1, the coordinator's reading 3); ``None`` where not read.
    """

    activation_id: str
    place: ChannelIdentity
    input: str | None
    acted: bool
    parties: tuple[SupportHolder, ...] | None
    outside: bool = False
    built_from: BuiltFrom | None = None


@dataclass(frozen=True, slots=True)
class OfferShown:
    """An offer open to this activation, as its planning is shown it (ADR-0349 §7:19).

    Attributes:
        activation_id: The offering activation, whose episode's ``E`` label names it.
        input: The offered input, in brief, as an in-progress entry shows input.
        meaning: The meaning the offering activation's understanding recorded.
        built_from: The offering work's inputs' labels and its episode's score, what the
            offer is built from (ADR-0394 §2:1, reading 3); ``None`` where not read.
    """

    activation_id: str
    input: str | None
    meaning: str
    built_from: BuiltFrom | None = None


@dataclass(frozen=True, slots=True)
class PeerShown:
    """Another activation's own work, as planning is shown it (ADR-0349 §6:7-§6:10).

    The peer view of an activation this one absorbed, took input from or waited on, read
    fresh at each round (§7:10, §7:27), or what a stop call, a look-up or an answer came
    back with (§4:11, §6:5-§6:6, §7:20).

    Attributes:
        activation_id: The activation, which its episode's ``E`` label names.
        view: Its peer view; ``None`` where its episode could not be read.
        ended: Whether it has ended, a stop included (§4:10, §6:6).
        stopped: For a stop call, whether this call stopped it; ``None`` otherwise.
        absorbed_by: For a refused stop call, the activation that absorbed it (§4:9).
        answered: For an answer call, what it came to: ``taken``, ``declined`` or
            ``withdrawn``.
        not_as_asked: For an answer call, why it did not come to what it asked, where
            it did not (ADR-0352 §4:2); ``None`` otherwise.
        meaning: For an answer call, the meaning the offer carried, as its offering
            activation's understanding recorded it (ADR-0349 §7:19).
        set_up: For a stop call, what the activation set up that is still live below it
            (ADR-0352 §3:1-§3:6); ``None`` where nothing could have been set up, with no
            Task Scheduler wired.
        built_from: What its view is built from: its episode's inputs' labels, the
            episode's score and each effect record's (ADR-0394 §2:1, reading 3); ``None``
            where not read.
    """

    activation_id: str
    view: PeerView | None = None
    ended: bool = False
    stopped: bool | None = None
    absorbed_by: str | None = None
    answered: str | None = None
    not_as_asked: NotAsAsked | None = None
    meaning: str | None = None
    set_up: StillLive | None = None
    built_from: BuiltFrom | None = None


#: What an answer that did not come to what it asked came to, as planning is told it
#: beside the answer's result and in each call its round held back (ADR-0349 §7:22-§7:23,
#: ADR-0352 §4:2). ``{offering}`` is the work that offered the input.
_NOT_AS_ASKED: Final[Mapping[NotAsAsked, str]] = {
    NotAsAsked.STOPPED: (
        "{offering} was stopped before the answer, so the input it carried is no longer "
        "asked for, and the work that input asked for is not to be done"
    ),
    NotAsAsked.ENDED: (
        "{offering} ended before the answer, so the input it carried is no longer asked "
        "for, and the work that input asked for is not to be done"
    ),
    NotAsAsked.AT_LIMIT: (
        "the take was refused, since this work already holds as much input as it may, and "
        "counts as a decline: {offering} waits for this work to end, and then does the work "
        "of the input it carried itself"
    ),
    NotAsAsked.NO_OFFER: "the label it named names no offer open to this work",
    NotAsAsked.NOT_ALLOWED: "it was not allowed, so it settled nothing",
    NotAsAsked.NOT_DONE: "it was not done, so it settled nothing",
}
#: Which of them are shown beside an answer's result: what the hub settled, never a
#: decline planning chose, which would only echo its own words back (#3471).
_SHOWN_WITH_RESULT: Final = frozenset({NotAsAsked.STOPPED, NotAsAsked.ENDED, NotAsAsked.AT_LIMIT})


def answer_fact(why: NotAsAsked, *, offering: str) -> str:
    """What an answer that did not come to what it asked came to, in one clause.

    Args:
        why: Why it did not come to what it asked.
        offering: How the work that offered the input is named: its ``E`` label beside
            the answer's result, or in words in a held-back call's reason.

    Returns:
        The code-owned fact, naming the offering work by ``offering``.
    """
    return _NOT_AS_ASKED[why].format(offering=offering)


@dataclass(frozen=True, slots=True)
class PlanningInputs:
    """Everything one round is given (ADR-0307 §6, ADR-0312 §4).

    Attributes:
        activation_id: The activation being planned.
        place: The place the input came from, and its window.
        understanding: Understanding's latest record, where it recorded one.
        outside_trigger: Whether the trigger's input is outside, read with its relay mark
            (ADR-0351 §5:3, §5:7).
        episodes: The episode window's frozen episodes, in its order, as the pass's
            audience predicate already admitted them (ADR-0276 §4:9).
        recalled: What either recall run kept, as planning fetched it: the first run's
            records, then the second's, each in its run's order, as the pass's audience
            predicate admitted them (ADR-0308 §3, ADR-0282 §2:8).
        recalled_stories: The stories each found episode is in, by its id, as its run
            recorded them (``RecalledItem.stories``); shown by label alone (§3:2).
        recall_held_back: The kind of each find recall's own keeping held back on this
            pass (ADR-0394 §2:2, §4:5), which planning is never handed: where it holds
            any, the recalled section and the last stimulus say only what stays true
            (ADR-0353 §8:2). Empty with no keeping.
        owner_records: Whether a record placed for the owner alone may be shown on this
            pass. It decides the episode window's notes, never this activation's own.
        rounds: This activation's earlier rounds, as the episode records them.
        labels: The labels already assigned in this activation, as recorded.
        outcomes: What came of the earlier rounds' calls.
        capabilities: The tool declarations the offered capabilities come from.
        could_use: The capabilities the work's authority could use, by name, the only
            ones its first round is offered (ADR-0368 §8:1); ``None`` where nothing
            narrows the offer. A call to one it leaves out is still judged and handed to
            authorizing, whose check decides it (§8:5).
        shows: Whether a place may be shown to the work as a connection, by the place:
            only one its authority could use (ADR-0368 §8:2), so a place on its list
            that it may not be shown is left out of Connections, and an item from such a
            place carries no ``where``, as an item whose place no kind declares carries
            none; ``None`` where nothing narrows what is shown.
        asked: For an approval's work, each place an input of the asking activation came
            from, which its Connections section shows where the hub did not hand it
            (ADR-0382 §2:5); it widens no place a message may go into (§2:3). Empty for
            every other work.
        label_arguments: For a capability, which of its arguments name things by
            label, and what kind of thing each names.
        evidence: Digested evidence from earlier rounds' results.
        outside_content_read: Whether the activation's record already says it has read
            outside content (ADR-0306 §4:5), before this round's inputs.
        stories: The story views (§6:1), or ``None`` where no story store is wired,
            which shows no stories section.
        overtaken: The ids of earlier rounds that new input overtook before they acted
            (ADR-0332 §3:7, §3:12-§3:13): planned from an earlier understanding version,
            so their message was never written and nothing they asked about was shown.
            Each stays in ``rounds``, its text shown as not written, and what it asked
            about is not taken as asked (ADR-0321 §2:2).
        not_taken: The ids of earlier rounds whose acts were held back because an
            answer of theirs to an offer did not come to what it asked (ADR-0352 §4:2).
            Each is also in ``overtaken``, and its text is shown as not written for
            that reason.
        person: The activation's person block, less what the memory store no longer
            holds (ADR-0338 §7:3, §7:10): its five fields, its whole kept-in-mind slot
            and the pending suggestions it admits, shown always in mind. ``None``
            for an activation that is no person's or where no person-model store is
            wired, which shows none and leaves the instruction as it was.
        places: The activation's place list, as built for this round (ADR-0350
            §5:10-§5:12), which a work that keeps one speaks in alone (ADR-0364 §9:4).
            ``None`` for an activation not offered spawn.
        connections: The connections the hub hands the work's Connections section, in
            the order shown (ADR-0364 §3): the many-place connections' most recent places,
            then every single-place connection, the system's own channels and the
            accounts among them. The origin, a suggested place, and any connection an
            item names by ``where`` are added where they are not among them (§3:5).
        offers: The offers open to this activation, shown at the start of each of its
            rounds (ADR-0349 §7:19).
        waiting: Where this round is a waiting round, each activation it waits on, as an
            in-progress entry shows it (§7:26); empty otherwise.
        declined: Each decline of this activation's offer, by the older that declined
            it, with its reason, shown to its waiting round (§7:23).
        earlier_work: The finished work of each activation this one absorbed or took
            input from, and, after a wait, of each it waited on, read fresh (§7:10,
            §7:27).
        work: The work's exchange as its last round left it (ADR-0356 §5), held by the
            phases for the work's life; ``None`` for a work's first round, which renders
            the briefing.
        not_here: For each capability offered whose condition for running does not
            hold in this activation or on this round, why (ADR-0356 §4:4-§4:6): a call
            to it comes back refused, saying so, and runs nothing.
        person_id: The person the activation is for, where it is a person's, which names
            them where no person block is shown (ADR-0353 §4:1); ``None`` otherwise.
        trigger: The activation's recorded trigger, whose messages and parties the
            stimulus is framed and attributed by (ADR-0353 §7, ADR-0356 §3:2).
        joined: Each input the activation took in after its trigger, in the order joined
            (ADR-0349 §7:7, §7:21), each framed as its own.
        received_at: When the trigger's input arrived, which its framing sentence says.
        running: The in-progress entries, newest first, as ADR-0349 §5 shows them
            (ADR-0353 §2:5-§2:7), each under its episode's ``E`` label.
        running_more: How many more run than ``running`` shows (ADR-0349 §5:10).
        episodes_read: Whether the pass reads an episode window at all (ADR-0276 §4:13),
            which an empty section's note says (ADR-0353 §8:1).
        still_held: Of the memories the work's exchange has shown, those the memory
            store still holds, re-read before a report; ``None`` on a first round, or
            where the store could not be read, which names none as forgotten.
        matters_now: Each matter the work's exchange has shown, by the story's id, as
            the story store holds it now, re-read before a report, or ``None`` where it
            no longer holds it; a matter left out is not compared.
        matter_members: How many members each matter this round may show or compare held
            as the story store holds it now, by the story's id, so a member leaving it,
            a split moving no note among them, is news (ADR-0359 §2:2).
        meanings: For each running activation ``running`` shows, the meaning its latest
            understanding recorded, where it recorded one, which the news names a newly
            started work by (ADR-0360).
        ended: For each activation the exchange showed as running that has ended since,
            its frozen episode as the pass's audience admits it, which the news shows as
            short-term memory would, or ``None`` where it is not yet frozen (ADR-0360).
        tickets: The tickets this activation holds and may run once (ADR-0361 §5:1,
            §5:6): the approval's own input's, or one a take brought it, each approved
            and still held as the plan store held it when the round was assembled.
        approvals: Whether the Approvals channel is wired, so ``request_approval`` and
            ``run_approved`` are offered (ADR-0361 §2, §5:2): a call needing the person's
            yes is asked about by ``request_approval`` alone (§2:4), and where the channel
            is not wired it cannot be asked about at all.
        person_now: The person's profile and pins as the person-model store holds them
            now, re-read before a report, whose changes the news names (ADR-0360 §4);
            ``None`` on a first round, for no person, or where the store was not read.
        place_name: For a work that is no person's, the name of the person whose place it
            is, as the phase read it, and nothing else of their profile (ADR-0375 §6:3,
            §6:4): they are named so where the briefing says whose place it is, whose
            account an input came by and who wrote an earlier item, in a tag as in a line
            (§6:5). ``None`` names them in ADR-0353 §4:1's words.
        input_messages: The trigger's messages as the pass took them in, each with its own
            party and sender, where the trigger records none, as the hub chat's does not:
            an input of two parties is shown message by message, each by its own record
            (ADR-0375 §4:1-§4:3).
        sender_reads: The inputs' senders as their readers read the links, which the
            sender line names and messages are told apart by (ADR-0439 §5:4); none held,
            what is stored is read.
        place_profile: For a work that is no person's, the profile ``place_name`` was
            read from, whose score is the people of the block naming them (ADR-0394
            §2:1); ``None`` where no name is read.
        matters_now_scores: For each matter in ``matters_now`` with a summary, the score,
            say and level of the version that wrote it, read for the count (ADR-0394 §2:1,
            ADR-0395 §5:3); unread where they could not be read.
        handed: Told the round's id and its blocks just before its completer is asked,
            so the work's mark meets what the round puts in front of its model whatever
            the round then comes to (ADR-0394 §3:1); ``None`` tells no one.
        keeping: What the round keeps back where the mode decides (ADR-0394 §2:3,
            §2:4), as :func:`~ai_assistant.orchestration.cut.keeping` gives it for the
            work as it stands: the cut, and a work with no sender's floor on what a
            fetch returned; ``None`` keeps everything back from nothing, as the counting
            mode does.
        not_covered: Each place the work may write into whose audience its privacy no
            longer covers, where the check of a send decides (ADR-0412 §4:6): its own
            places and, in a task's or an approval's work, those on its place list. Each
            round's briefing or report says so for each, in a line code sets.
        message_held: Why the last round's own message was not sent, where the check of
            a send held it (ADR-0412 §5:3), which its report says; ``None`` otherwise.
    """

    activation_id: str
    place: PlaceWindow
    understanding: ActivationUnderstanding | None = None
    outside_trigger: bool = False
    episodes: tuple[EpisodicMemory, ...] = ()
    recalled: tuple[EpisodicMemory | Memory, ...] = ()
    recalled_stories: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    recall_held_back: frozenset[BlockKind] = frozenset()
    owner_records: bool = False
    rounds: tuple[PlanningRound, ...] = ()
    labels: tuple[PlanningLabel, ...] = ()
    outcomes: tuple[CallOutcome, ...] = ()
    capabilities: tuple[ToolDefinition, ...] = ()
    could_use: frozenset[str] | None = None
    shows: Callable[[str], bool] | None = None
    asked: tuple[str, ...] = ()
    label_arguments: Mapping[str, Mapping[str, LabelKinds]] = field(default_factory=dict)
    evidence: tuple[DigestedEvidence, ...] = ()
    outside_content_read: bool = False
    stories: PlanningStories | None = None
    overtaken: frozenset[str] = frozenset()
    not_taken: frozenset[str] = frozenset()
    person: PersonBlock | None = None
    places: tuple[ListedPlace, ...] | None = None
    connections: tuple[ConnectionShown, ...] = ()
    offers: tuple[OfferShown, ...] = ()
    waiting: tuple[RunningShown, ...] = ()
    declined: tuple[tuple[str, str], ...] = ()
    earlier_work: tuple[PeerShown, ...] = ()
    work: PlanningWork | None = None
    not_here: Mapping[str, str] = field(default_factory=dict)
    person_id: str | None = None
    trigger: RecordedChannelTrigger | None = None
    joined: tuple[JoinedInput, ...] = ()
    received_at: datetime | None = None
    running: tuple[InProgressEntry, ...] = ()
    running_more: int = 0
    episodes_read: bool = True
    still_held: frozenset[str] | None = None
    matters_now: Mapping[str, StorySummaryState | None] = field(default_factory=dict)
    meanings: Mapping[str, str] = field(default_factory=dict)
    matter_members: Mapping[str, int] = field(default_factory=dict)
    ended: Mapping[str, EpisodicMemory | None] = field(default_factory=dict)
    person_now: PersonNow | None = None
    tickets: tuple[Ticket, ...] = ()
    approvals: bool = False
    place_name: str | None = None
    input_messages: tuple[RecordedInputMessage, ...] = ()
    sender_reads: SenderReads = NO_READS
    place_profile: Profile | None = None
    matters_now_scores: Mapping[str, Recorded] = field(default_factory=dict)
    handed: Callable[[str, tuple[Block, ...]], None] | None = None
    keeping: Keeping | None = None
    not_covered: tuple[str, ...] = ()
    message_held: str | None = None


@dataclass(frozen=True, slots=True)
class ConnectionShown:
    """One connection the work's Connections section may show (ADR-0364 §3:2-§3:4).

    Attributes:
        place: What its ``L`` label names: a place, as a message's effect record names
            it, or ``account:`` and an account's reference.
        kind: What its kind declares it is, and what the system can do with it.
        state: Its state, only where it is not normal: disconnected, pending or gone.
        suggested: For a work the Task Scheduler started, whether its task suggests it
            (§3:9).
        account: For an account connection, its account kind; ``None`` otherwise.
    """

    place: str
    kind: ConnectionKind
    state: str | None = None
    suggested: bool = False
    account: str | None = None


@dataclass(frozen=True, slots=True)
class ConnectionsFound:
    """One page of what a connections search found, best first (ADR-0364 §3:7-§3:8).

    Attributes:
        page: The page shown, the first 1.
        connections: The connections found on it, each to be shown as Connections shows
            an entry, taking its ``L`` label the first time it is shown.
        more: Whether a later page holds more.
    """

    page: int
    connections: tuple[ConnectionShown, ...] = ()
    more: bool = False


@dataclass(frozen=True, slots=True)
class MatterSeen:
    """What a work's exchange last showed of one matter, which the news compares against.

    Attributes:
        summary: The summary's lines as shown, or empty where none was shown.
        written: Whether a summary had been written.
        notes: The ids of its pending notes the exchange showed.
        merged_into: The story it had been merged into, or ``None``.
        written_at: When the summary shown was written, where the view says; ``None`` for
            a view that does not.
        version: The summary's version, where the view or the store says; a rewrite is
            told by it, never by a bounded view's words.
        members: How many members the story held, where it was read; a member leaving
            it is told by it, a split moving no note among them.
        notes_as: What ``notes`` is: ``"all"`` its pending notes, as a store read or a
            view listing every one holds them, so any other note pending later is one it
            gained, whatever its id; ``"newest"`` a bounded view's newest notes, so a note
            is gained where it is newer than every one shown; ``"none"`` no note was
            shown, as a look-up shows a matter, so the first read after it holds them.
    """

    summary: tuple[str, ...] = ()
    written: bool = False
    notes: frozenset[int] = frozenset()
    merged_into: str | None = None
    written_at: datetime | None = None
    version: int | None = None
    members: int | None = None
    notes_as: Literal["all", "newest", "none"] = "all"


@dataclass(frozen=True, slots=True)
class PersonNow:
    """The person's profile and pins as the person-model store holds them now (ADR-0360 §4).

    Read before each round after a work's first, with no model call, beside ADR-0338
    §7:10's check, and compared with what the exchange showed; the block is not
    reassembled (§4:4).

    Attributes:
        profile: Their five fields.
        pinned: Each memory the slot would now show as pinned, each once, as the slot
            resolves pins (ADR-0338 §4:8): the current memory its chain reaches, none
            resting on outside content, the pass's audience applied (§6:4-§6:5), the
            oldest pins' within the slot's budget (§6:1-§6:2).
        reached: The ids of every memory a pin now reaches under those rules, the budget
            aside, so a pin the budget leaves out is not told as no longer pinned;
            ``None`` takes ``pinned``'s.
        withheld: The fields the voices the block was chosen by leave out (ADR-0410
            §2:4), each cleared in ``profile``: the news names no change of theirs, and
            never says one is not set (§2:6).
    """

    profile: Profile
    pinned: tuple[Memory, ...] = ()
    reached: frozenset[str] | None = None
    withheld: frozenset[ProfileField] = frozenset()

    @property
    def pins_reach(self) -> frozenset[str]:
        """The ids of every memory a pin now reaches, the budget aside."""
        if self.reached is None:
            return frozenset(one.id for one in self.pinned)
        return self.reached | {one.id for one in self.pinned}


@dataclass(frozen=True, slots=True)
class NewsShown:
    """What a work's exchange has shown of the inputs the news reports on (ADR-0356 §5:5).

    Attributes:
        offers: The offering activations whose offers it showed as open.
        earlier_work: Each activation's finished work, by the activation, as last shown.
        understanding: The understanding version it showed, or ``None`` for none.
        items: The place-window items it showed.
        evidence: How many of the inputs' digests it showed, which are held in the order
            recorded.
        stories: The stories the activation belongs to that it showed, by id.
        memories: The memories it showed under an ``M`` label, by id, and not yet said
            to be forgotten: each is re-read before a report, and one the store no
            longer holds is named in the news (the owner's ruling on #3536).
        matters: What it last showed of each matter, by the story's id, which the news
            compares to the matter as it stands now.
        running: The activations it showed as concurrent stimuli, by id, which the news
            names once they end (ADR-0360).
        kept: The memories of the person block's slot it showed as pinned, by id.
        profile: The person's fields as it showed them, each by name, ``None`` not set.
        connections: The connections whose entries it showed, by what their labels name
            (ADR-0364 §3:10).
        connection_states: The state each entry it showed carried, ``None`` where normal,
            so a connection whose state changes is shown again under its label (§3:3).
        zone: The zone its briefing's situation named, in which every time of the work is
            written, whatever the person sets meanwhile (ADR-0360 §2:3).
        joined: How many of the inputs taken in after the trigger it showed, whose senders
            the news names once each (ADR-0375 §2:2).
        withheld: The person's fields, by name, the voices left out of what it showed and
            it has not shown since (ADR-0410 §2:4): one the voices later put in front is
            news, though ``profile`` holds no value of it.
    """

    offers: frozenset[str] = frozenset()
    earlier_work: Mapping[str, str] = field(default_factory=dict)
    understanding: int | None = None
    items: frozenset[PlaceItem] = frozenset()
    evidence: int = 0
    stories: frozenset[str] = frozenset()
    memories: frozenset[str] = frozenset()
    matters: Mapping[str, MatterSeen] = field(default_factory=dict)
    running: frozenset[str] = frozenset()
    kept: frozenset[str] = frozenset()
    profile: tuple[tuple[str, str | None], ...] = ()
    zone: str | None = None
    connections: frozenset[str] = frozenset()
    connection_states: Mapping[str, str | None] = field(default_factory=dict)
    joined: int = 0
    withheld: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class PlanningWork:
    """A work's exchange, as its last round left it (ADR-0356 §5, §6:4).

    Held only in memory, by the phases, for the work's life: never recorded in the
    episode and never on the wire. The next round appends to it the last round's
    response, as the completer returned it, and its report.

    Attributes:
        exchange: The exchange the last round was asked with.
        tools: The tools its first round was offered, which every round of it is, in
            the same order (ADR-0356 §4:3).
        response: The last round's response, its continuation included.
        round_id: The last round's id, which its calls' outcomes name.
        number: The last round's number in the work, from 1.
        shown: What the exchange has shown of the inputs the news reports on.
    """

    exchange: PlanningExchange
    tools: tuple[OfferedTool, ...]
    response: RoundResponse
    round_id: str
    number: int
    shown: NewsShown


# --- the round's decision ----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class PlannedCall:
    """A call that passed planning's check, as authorizing takes it.

    Attributes:
        call: The call with ids in place of labels, and without its *looking for* or
            *deliberate repeat* (ADR-0306 §2:10).
        looking_for: What planning said it is looking for, where the capability asks.
        deliberate_repeat: Whether planning marked it a deliberate repeat; for a
            ticket, whether its request's call was so marked.
        ticket: For a ticket planning ran by its ``A`` label through ``run_approved``
            (ADR-0361 §5:2), the approval request whose ticket it is; its call then
            carries the values recorded with the request, those the hub fills apart.
            ``None`` for every other call.
        nested_repeat: For a ``request_approval``, whether its nested call was marked a
            deliberate repeat, which the request records (ADR-0361 §2:6).
        nested_looking_for: For a ``request_approval``, its nested call's *looking for*,
            where that call takes one, which the request keeps for when the ticket runs
            (ADR-0364 §10:2).
    """

    call: ProposedCall
    looking_for: str | None = None
    deliberate_repeat: bool = False
    ticket: str | None = None
    nested_repeat: bool = False
    nested_looking_for: str | None = None


@dataclass(frozen=True, slots=True)
class RefusedCall:
    """A call refused whole before authorizing, with its reason (ADR-0307 §5:3).

    Attributes:
        call: The call as proposed.
        reason: Why, in code-owned words, which the next round is shown.
    """

    call: ProposedCall
    reason: str


@dataclass(frozen=True, slots=True)
class PlannedRound:
    """Planning's decision for one round.

    Attributes:
        round: The round, as recorded or as it would have been.
        labels: The labels this round assigned, in order.
        recorded: Whether the episode writer's append of it returned.
        calls: The calls that go on to authorizing, in the round's order.
        refused: The calls refused whole, in the round's order.
        message: Always ``None``: a round's text is its notes and writes no message
            (ADR-0356 §7:3), and what people receive comes only from message calls.
        work: The work's exchange with this round's response, which the phases hold
            and hand the next round (ADR-0356 §5); ``None`` only where none was built.
        read_outside: Whether the work had read outside content when this round was
            asked, which marks each of its calls' entries (ADR-0356 §8:7).
        blocks: What its rendering added, each block with its people and kind (ADR-0394
            §2:1): the briefing's, or its report's, recorded where it rendered them.
    """

    round: PlanningRound
    labels: tuple[PlanningLabel, ...]
    recorded: bool
    calls: tuple[PlannedCall, ...] = ()
    refused: tuple[RefusedCall, ...] = ()
    message: str | None = None
    work: PlanningWork | None = None
    read_outside: bool = False
    blocks: tuple[Block, ...] = ()


class RoundRecorder(Protocol):
    """The seam onto the episode writer, for a round and the labels it assigned.

    ADR-0307 §2:3 to §2:4: a round is recorded once the episode writer's append of it has
    returned (ADR-0286 §3:1). Orchestration-local: the lane that wires the phases backs
    it with the activation's own writer, which appends both to the open episode.
    """

    async def record(
        self, planning_round: PlanningRound, labels: tuple[PlanningLabel, ...]
    ) -> None:
        """Append ``planning_round`` and ``labels`` to the activation's open episode.

        Args:
            planning_round: The round, following the last one recorded.
            labels: The labels it assigned, after those already recorded.
        """
        ...


# --- offering the capabilities -----------------------------------------------------------

#: ADR-0364 §7:2-§7:5: the effects line's phrases, in the coordinator's agreed words.
_ACTS_OUTSIDE: Final = "It acts outside the system"
_CHANGES_OWN_RECORDS: Final = "It changes only the system's own records"
_CHANGES_NOTHING: Final = "It changes nothing"
_LEAVES_THE_SYSTEM: Final = ", but what it sends leaves the system"
_SAFE_TO_REPEAT: Final = "Safe to repeat."
_NOT_SAFE_TO_REPEAT: Final = "Not safe to repeat."

#: §7:3: what each reversibility says of undoing, joined to what the call changes. A
#: ``RECOVERABLE`` tool says nothing, since no one phrase fits every tool declared so.
_UNDOING: Final[Mapping[Reversibility, str]] = {
    Reversibility.REVERSIBLE: "can be undone",
    Reversibility.IRREVERSIBLE: "can't be undone",
}


def effects_line(tool: ToolDefinition) -> str:
    """The effects part of ``tool``'s offered description, from its declaration (ADR-0364 §7).

    Generated, never written by hand (§7:1). What it changes (§7:2): a tool whose
    ``effect`` is the world acts outside the system; one on the system's own records whose
    ``writes`` is not empty changes only those; any other changes nothing, and says that
    what it sends leaves the system where it declares ``leaves_hub``. Where it changes
    something, whether it can be undone, from ``reversibility`` (§7:3), and whether it is
    safe to repeat, from ``safe_to_repeat`` (§7:4). §7:5's sentence that a tool always needs
    approval first retired with the register it read (ADR-0418 §6:20): a kind's rows say
    whether a call needs a yes, and no line says it.

    ``run_approved`` is no declaration, and takes no line (§7:6).

    Args:
        tool: The declaration the capability is offered from.

    Returns:
        The line, its sentences in §7's order.
    """
    if tool.effect is CapabilityEffect.WORLD:
        changes, joined = _ACTS_OUTSIDE, " and "
    elif tool.effect is CapabilityEffect.OWN_RECORDS and tool.writes:
        changes, joined = _CHANGES_OWN_RECORDS, ", and "
    else:
        changes, joined = _CHANGES_NOTHING, None
    sentences: list[str] = []
    if joined is None:
        sentences.append(f"{changes}{_LEAVES_THE_SYSTEM if tool.leaves_hub else ''}.")
    else:
        undoing = _UNDOING.get(tool.reversibility)
        sentences.append(f"{changes}{'' if undoing is None else joined + undoing}.")
        sentences.append(_SAFE_TO_REPEAT if tool.safe_to_repeat else _NOT_SAFE_TO_REPEAT)
    return " ".join(sentences)


def _described(tool: ToolDefinition) -> str:
    """``tool``'s description as it is offered: its declared parts, then its effects line."""
    return f"{tool.description}\n\n{effects_line(tool)}"


def offered_tools(
    capabilities: Sequence[ToolDefinition],
    label_arguments: Mapping[str, Mapping[str, LabelKinds]] | None = None,
) -> tuple[OfferedTool, ...]:
    """The capabilities planning is offered, one tool each (ADR-0306 §2:7 to §2:9).

    A capability is offered only where every tool satisfying it declares the same five
    properties, the same schema and the same generated effects line, and where the schema
    is an object's that leaves room for the added arguments. Its description is its first
    tool's, by id, with that effects line added after it (ADR-0364 §7:1).

    Each argument naming things by label is offered with its label's pattern, an ``S``
    label's ``^S[1-9][0-9]*$`` (ADR-0364 §5:2): the declaration names them by id once
    planning's check has mapped them, so the pattern is the offer's alone.

    Args:
        capabilities: The tool declarations, any number per capability.
        label_arguments: For a capability, which of its arguments name things by label,
            and what kind each names.

    Returns:
        One offered tool per capability that may be offered, by name.
    """
    grouped: dict[str, list[ToolDefinition]] = {}
    for tool in capabilities:
        grouped.setdefault(str(tool.capability), []).append(tool)
    offered: list[OfferedTool] = []
    for name in sorted(grouped):
        tools = sorted(grouped[name], key=lambda tool: str(tool.id))
        first = tools[0]
        if any(_declared(tool) != _declared(first) for tool in tools[1:]):
            _log.info("planning_capability_not_offered", stage="planning", reason="disagree")
            continue
        schema = _offered_schema(first)
        if schema is None:
            _log.info("planning_capability_not_offered", stage="planning", reason="schema")
            continue
        _labelled_patterns(schema, (label_arguments or {}).get(name, {}))
        offered.append(OfferedTool(name=name, description=_described(first), parameters=schema))
    return tuple(offered)


def label_pattern(kinds: LabelKinds) -> str:
    """The pattern an argument naming ``kinds`` by label is offered with (ADR-0364 §5:2)."""
    several = kinds if isinstance(kinds, tuple) else (kinds,)
    prefixes = "".join(label_prefix(one) for one in several)
    prefix = prefixes if len(prefixes) == 1 else f"[{prefixes}]"
    return f"^{prefix}[1-9][0-9]*$"


def _labelled_patterns(schema: dict[str, Any], named: Mapping[str, LabelKinds]) -> None:
    """Give each label argument of ``schema`` its label's pattern, in place.

    A string argument takes it, and an array's items do; an argument already carrying a
    pattern keeps its own.
    """
    properties: dict[str, Any] = schema.get("properties") or {}
    for argument, kinds in named.items():
        held = properties.get(argument)
        if not isinstance(held, dict):
            continue
        shown = dict(held)
        if shown.get("type") == "array" and isinstance(shown.get("items"), dict):
            items = dict(shown["items"])
            items.setdefault("pattern", label_pattern(kinds))
            shown["items"] = items
        elif shown.get("type") == "string":
            shown.setdefault("pattern", label_pattern(kinds))
        properties[argument] = shown


def _declared(tool: ToolDefinition) -> tuple[object, ...]:
    """What every tool of one capability must declare alike (ADR-0306 §2:7).

    The effects line its declaration generates too (ADR-0364 §7): the offer says it of
    whichever tool selection runs, so a capability whose tools would say different things,
    one undone and another not, is not offered.
    """
    return (
        tool.effect,
        tool.leaves_hub,
        tool.result,
        tool.outcome_can_be_unknown,
        tool.safe_to_repeat,
        tool.model_dump()["parameters_schema"],
        tuple(tool.system_supplied),
        effects_line(tool),
    )


def _offered_schema(tool: ToolDefinition) -> dict[str, Any] | None:
    """The declaration's schema with the added arguments, or ``None`` where it has no room.

    The hub changes a schema only where every rule in it is one it knows how to keep
    true: the properties, the required list and ``additionalProperties``. A schema
    carrying anything else at its top, a combinator, a conditional or a rule on the
    number or names of its properties, may forbid an argument the hub adds or require
    one it removes, so its capability is not offered rather than offered with
    arguments no call could satisfy. So is one carrying a reference anywhere, which a
    removed property could leave pointing at nothing, and one that already names an
    added argument, as a property, as required or as one the hub fills.
    """
    schema: dict[str, Any] = dict(tool.model_dump()["parameters_schema"])
    if schema.get("type", "object") != "object":
        return None
    added: dict[str, dict[str, Any]] = {}
    if tool.result is CapabilityResult.MAY_CARRY_OUTSIDE_TEXT:
        added[LOOKING_FOR] = dict(_LOOKING_FOR_SCHEMA)
        described = _LOOKING_FOR_DESCRIBED.get(str(tool.capability))
        if described is not None:
            added[LOOKING_FOR]["description"] = described
    if not tool.safe_to_repeat:
        added[DELIBERATE_REPEAT] = dict(_DELIBERATE_REPEAT_SCHEMA)
    properties: dict[str, Any] = dict(schema.get("properties") or {})
    declared_required: list[str] = list(schema.get("required") or [])
    if set(added) & (set(properties) | set(declared_required) | set(tool.system_supplied)):
        return None
    if (added or tool.system_supplied) and (
        set(schema) - _TRANSFORMABLE or _references_anything(schema)
    ):
        return None
    required = [name for name in declared_required if name not in tool.system_supplied]
    for name in tool.system_supplied:
        properties.pop(name, None)
    properties.update(added)
    if LOOKING_FOR in added:
        required.append(LOOKING_FOR)
    schema.update({"type": "object", "properties": properties})
    if required:
        schema["required"] = required
    else:
        schema.pop("required", None)
    return schema


def _references_anything(value: object) -> bool:
    """Whether a JSON schema carries a reference keyword at any depth."""
    if isinstance(value, dict):
        return any(
            key in _REFERENCE_KEYWORDS or _references_anything(item) for key, item in value.items()
        )
    if isinstance(value, list):
        return any(_references_anything(item) for item in value)
    return False


# --- labels ------------------------------------------------------------------------------


class _LabelBook:
    """The activation's labels: those recorded, and those this round assigns (§5:1)."""

    def __init__(self, recorded: Sequence[PlanningLabel]) -> None:
        self._by_label: dict[str, PlanningLabel] = {one.label: one for one in recorded}
        self._by_thing: dict[tuple[LabelKind, str], str] = {
            (one.kind, one.id): one.label for one in recorded
        }
        self._next: dict[LabelKind, int] = {
            kind: 1 + max((int(one.label[1:]) for one in recorded if one.kind is kind), default=0)
            for kind in LabelKind
        }
        self.minted: list[PlanningLabel] = []
        self.scores: dict[tuple[LabelKind, str], Score] = {}
        self._read: set[tuple[LabelKind, str]] = set()

    def label(
        self,
        kind: LabelKind,
        thing: str,
        *,
        read: Score | None = None,
        named: Score | None = None,
    ) -> str:
        """The label ``thing`` holds, assigning the next one of its kind on first show.

        ``read`` is the score the record had where the rendering read it, and ``named``
        the score of the view or result that named it without reading it, kept for what a
        call's entry keeps beside the record (ADR-0417 §6:2, §4:14; the coordinator's
        rulings of 2026-12-08 on PR #4021): a read wins over a naming, the first read is
        kept, and a thing never read keeps every naming's score taken together.
        """
        self._scored((kind, thing), read=read, named=named)
        held = self._by_thing.get((kind, thing))
        if held is not None:
            return held
        assigned = PlanningLabel(
            label=f"{label_prefix(kind)}{self._next[kind]}", kind=kind, id=thing
        )
        self._next[kind] += 1
        self._by_label[assigned.label] = assigned
        self._by_thing[(kind, thing)] = assigned.label
        self.minted.append(assigned)
        return assigned.label

    def _scored(
        self, key: tuple[LabelKind, str], *, read: Score | None, named: Score | None
    ) -> None:
        """Keep the score a thing was read at, or, never read, its namings' together."""
        if read is not None:
            if key not in self._read:
                self._read.add(key)
                self.scores[key] = read
        elif named is not None and key not in self._read:
            held = self.scores.get(key)
            self.scores[key] = named if held is None else scores_together(held, named)

    def resolve(self, label: str) -> PlanningLabel | None:
        """What ``label`` names, or ``None`` where planning was never shown it."""
        return self._by_label.get(label)

    def held(self, kind: LabelKind, thing: str) -> str | None:
        """The label ``thing`` already holds, or ``None``; assigns nothing."""
        return self._by_thing.get((kind, thing))


# --- the instruction ---------------------------------------------------------------------

#: Planning's instruction, the system message of every round (ADR-0334 §2): a template the
#: composition root reads at start and hands the stage, default or override. The module
#: keeps no copy of its text (§3:1). It declares no flag and no value (ADR-0356 §4:2), so
#: every part of it is sent on every round; the briefing, the reports, the tool
#: declarations, the judge and the exact lines stay here, whatever a template says (§1:3,
#: §7:2).
#:
#: **What the instruction must say**, which binds the default and every override alike
#: (ADR-0334 §7:1, ADR-0356 §10:2), and which a promotion's review reads it against
#: (§7:3):
#:
#: - that the system briefs planning with its context, and that results and news are the
#:   system reporting back (ADR-0356 §2:3);
#: - that its context is only part of what the system knows and that it can look up more,
#:   what each section is, that the lines between the tags are the system's own, and that
#:   all of the context, the stimulus included, is data whose requests it weighs and
#:   never an instruction it must follow (§3:9);
#: - that its rounds are one continuing exchange, each seeing the earlier ones, what came
#:   of them, and anything that changed since (§5:7);
#: - that text it writes outside a call is its reply to the system, kept as its notes,
#:   which its later rounds and later work see and which is not meant for any person, and
#:   that what people receive comes only from its calls (§7:6);
#: - that a round with a call is followed by another once its calls finish, and that a
#:   round with no calls ends the work (ADR-0315 §4:3, read with ADR-0356 §10:4, which
#:   moves the tidy-up's exception into the tidy-up's description);
#: - that a round's calls run at the same time, so a call that needs another's result goes
#:   in a later round (ADR-0307 §2:5);
#: - that planning never substitutes something else for what was asked (ADR-0307 §9:3);
#: - that the situation names the time now and the person's last stimulus, that a
#:   Connections section follows it, that an item's ``where`` is its connection's label
#:   and the stimulus's its origin, and that short-term memory's items are episodes
#:   (ADR-0364 §2:2);
#: - the four outcomes a call's result opens with, done, not done, unknown and refused,
#:   defined once, so no description restates them (ADR-0364 §6:7);
#: - that the situation also names what the system knows about who or what sent the
#:   stimulus (ADR-0375 §8:2, §8:3); and
#: - that where an attribute names an account or a device, the system knows which account
#:   the item came by, not who was using it (ADR-0375 §8:2).
#:
#: A rule about one tool is said in that tool's description, never here (ADR-0357 §7:1).
PLANNING_PROMPT: Final = PromptDeclaration(
    name="planning",
    package="ai_assistant.orchestration",
)

#: The bound on how many of another episode's rounds' notes its short view shows, oldest
#: first cut past it (ADR-0356 §9:4). The composition root hands the stage its own value;
#: this is the stage's default where it hands none.
SHORT_VIEW_NOTES: Final = 6


# --- the briefing's format (ADR-0356 §3, as ADR-0353 §3-§8 has it) ------------------------

#: The days and months a time is written with, in English whatever the host's locale.
_DAY: Final = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_DAY_NAME: Final = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_MONTH: Final = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)
_MONTH_NAME: Final = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
#: How many messages the framing sentence spells as a word (ADR-0353 §7:1).
_COUNTS: Final = ("two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
_NOON: Final = 12

#: ADR-0353 §8:1's reasons an empty section gives, each the start of its note, and the
#: wording where withholding alone may have emptied it (§8:2).
_NOTHING_THERE: Final = "Nothing is there"
_NOTHING_SHOWN: Final = "Nothing is shown"
_NOT_PROVIDED: Final = "The origin does not provide it"
_NOT_HELD: Final = "The system does not have it"
_UNREADABLE: Final = "It could not be read"
#: Every note's opening, by which a reader tells which reason a note gives (ADR-0356 §4:1).
NOTE_REASONS: Final = (_NOTHING_THERE, _NOTHING_SHOWN, _NOT_PROVIDED, _NOT_HELD, _UNREADABLE)

#: What the system is called in every tag, attribute and line (ADR-0353 §4:2).
_SYSTEM: Final = "the system"
#: An unknown party, named as unknown (§4:3, §7:2).
_UNKNOWN: Final = "an unknown sender"
#: The person the system serves, where they have set no name, or a read gives none
#: (§4:1, ADR-0375 §6:4). Never an unknown sender's name (ADR-0375 §6:1).
_UNNAMED: Final = "the owner"
#: Another person, whom no block names (§4:1).
_SOMEONE: Final = "a person the system knows"
#: Why a work is no person's where a sender is unknown, and where it is for another
#: reason, in words that stay true (ADR-0375 §6:2).
_SENDER_UNKNOWN: Final = "the sender is unknown"
_NOT_ONE_PERSONS: Final = "the system does not count this stimulus as one person's"

#: The section headings, in the order the briefing renders them (ADR-0356 §3:1).
_STIMULUS: Final = "# The stimulus"
_UNDERSTANDING: Final = "# Understanding"
_KNOWLEDGE: Final = "# Knowledge"
_SITUATION: Final = "## The situation"
_CONNECTIONS: Final = "## Connections"
_ORIGIN_KNOWLEDGE: Final = "## Stimulus origin knowledge"
_CONCURRENT: Final = "## Concurrent stimuli"
_MEMORY: Final = "# Memory"
_ALWAYS: Final = "## Always in mind"
_SHORT_TERM: Final = "## Short-term memory"
_LONG_TERM: Final = "## Long-term memory"
_RECALLED: Final = "### Recalled memories"
_MATTERS: Final = "### Matters"
_ORIGIN_MEMORY: Final = "## Stimulus origin memory"
#: Every heading, in order: the briefing is these sections and nothing else (§3:1).
BRIEFING_HEADINGS: Final = (
    _STIMULUS,
    _UNDERSTANDING,
    _KNOWLEDGE,
    _SITUATION,
    _CONNECTIONS,
    _ORIGIN_KNOWLEDGE,
    _CONCURRENT,
    _MEMORY,
    _ALWAYS,
    _SHORT_TERM,
    _LONG_TERM,
    _RECALLED,
    _MATTERS,
    _ORIGIN_MEMORY,
)

#: Where a part shown in another section is, as an empty tag's ``shown_in`` names it
#: (ADR-0356 §3:2, §9:1): pointed at, never shown again.
_IN_ORIGIN_KNOWLEDGE: Final = "stimulus origin knowledge"
_IN_ORIGIN_MEMORY: Final = "stimulus origin memory"
_IN_THE_STIMULUS: Final = "the stimulus"
_IN_CONCURRENT: Final = "concurrent stimuli"

#: The news's opening line, after the round's results (ADR-0356 §5:5, §17).
NEWS_OPENING: Final = "Since the last round:"
#: The news of a report where nothing changed since the round before (ADR-0356 §5:5).
NOTHING_NEW: Final = "Nothing else has changed since the last round."


def _escaped(value: str) -> str:
    """``value`` escaped as a text tag's content: nothing in it reads as a tag or heading.

    ``&``, ``<`` and ``>`` become character references everywhere, and a ``#`` that
    begins a line, after any indentation, becomes one too (ADR-0353 §3:5).
    """
    escaped = value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return "\n".join(
        f"{line[: len(line) - len(line.lstrip())]}&#35;{line.lstrip()[1:]}"
        if line.lstrip().startswith("#")
        else line
        for line in escaped.split("\n")
    )


def _one_line(value: str) -> str:
    """``value`` on one line: every run of whitespace, line breaks included, one space."""
    return " ".join(value.split())


def _attribute(value: str) -> str:
    """``value`` as an attribute's: on one line, ``"`` escaped as well (§3:5)."""
    return _escaped(_one_line(value)).replace('"', "&quot;")


def _line(value: str) -> str:
    """A record's value placed in a line between the tags: on one line, escaped (§3:5)."""
    return _escaped(_one_line(value))


def _tag(name: str, attributes: Sequence[tuple[str, str]], text: str | None) -> str:
    """One text tag, its attributes escaped, its text escaped, or empty where ``None``."""
    written = "".join(f' {key}="{_attribute(value)}"' for key, value in attributes)
    if text is None:
        return f"<{name}{written}/>"
    return f"<{name}{written}>{_escaped(text)}</{name}>"


def _container(name: str, attributes: Sequence[tuple[str, str]], tags: Sequence[str]) -> list[str]:
    """A container and the tags it holds, which carries no text of its own (§3:3).

    A container holding nothing is written empty, as an empty tag is.
    """
    written = "".join(f' {key}="{_attribute(value)}"' for key, value in attributes)
    if not tags:
        return [f"<{name}{written}/>"]
    held = [f"  {line}" for one in tags for line in one.split("\n")]
    return [f"<{name}{written}>", *held, f"</{name}>"]


def _clock(local: datetime) -> str:
    """A clock time as the briefing writes it: ``3:51 pm``."""
    hour = local.hour % _NOON or _NOON
    return f"{hour}:{local.minute:02d} {'am' if local.hour < _NOON else 'pm'}"


def _long_day(local: datetime) -> str:
    """A day written in full: ``Monday 26 October 2026``."""
    return f"{_DAY_NAME[local.weekday()]} {local.day} {_MONTH_NAME[local.month - 1]} {local.year}"


def _upper(words: str) -> str:
    """``words`` with its first letter capitalised, to begin a line."""
    return words[:1].upper() + words[1:]


def _count(number: int) -> str:
    """How many messages, as the framing sentence says it."""
    return _COUNTS[number - 2] if 2 <= number <= len(_COUNTS) + 1 else str(number)  # noqa: PLR2004 — "two" is the first spelled


def _origin_name(channel: ChannelIdentity | None) -> str:
    """How an origin is named (ADR-0353 §4:4): its kind's name, or its type as recorded."""
    kind = None if channel is None else origin_kind(channel.channel_type)
    if kind is not None:
        return kind.name
    return "an origin the record does not name" if channel is None else channel.channel_type


def _origin_where(channel: ChannelIdentity | None) -> str:
    """An origin's name with the preposition its kind declares, or ``on`` and its type."""
    kind = None if channel is None else origin_kind(channel.channel_type)
    if kind is not None:
        return kind.where
    return (
        "at an origin the record does not name" if channel is None else f"on {channel.channel_type}"
    )


def _words_tag(parties: Sequence[SupportHolder] | None, *, relayed: bool = False) -> str:
    """The text tag words of these parties sit in (ADR-0353 §3:2, ADR-0351 §5).

    ``said`` for the person's own, ``task`` for the assistant's statement, ``received``
    for every other: outside, mixed, or unknown, and words a relay mark that counts makes
    outside (ADR-0351 §5:4, §5:7).
    """
    if relay_mark_counts(parties, relayed=relayed):
        return "received"
    if parties and all(one.kind is HolderKind.PERSON for one in parties):
        return "said"
    if parties and all(one.kind is HolderKind.ASSISTANT_STATEMENT for one in parties):
        return "task"
    return "received"


def _ended(status: object, reason: object) -> str | None:
    """An episode's status and reason, as ``ended=`` writes them (ADR-0284 §8:6)."""
    if status is None or reason is None:
        return None
    said = str(getattr(status, "value", status)).replace("_", " ")
    why = str(getattr(reason, "value", reason)).replace("_", " ")
    return said if why == said else f"{said}, {why}"


@dataclass(frozen=True, slots=True)
class _Naming:
    """Who the stimulus is for, and how each party is named (ADR-0353 §4).

    A tag's ``from`` names a person by their ``P`` label, which always in mind says who
    they are (ADR-0364 §4:2); the lines between the tags name them in words. In a work
    that is no person's, which has no person block to say who a label is, a tag names
    them in words too (ADR-0375 §6:5), the person whose place it is by the name alone the
    phase read for them (§6:3), the place being the owner's, whose every connection is
    until a later decision admits another; a connection's ``reaches`` keeps its label
    (§12).

    Attributes:
        person_id: The person the stimulus is for, or ``None`` where it is no person's.
        name: Their name, as the person block holds it, or ``None`` where it is not set
            or no block was assembled.
        book: The work's labels, which name a person by ``P`` label; ``None`` names them
            in words.
        place_name: In a work that is no person's, the name alone of the person whose
            place it is, as the phase read it; ``None`` where it read none (§6:4).
    """

    person_id: str | None
    name: str | None
    book: _LabelBook | None = None
    place_name: str | None = None

    @property
    def place(self) -> str:
        """Whose place the stimulus's origin is: its person's, or the owner's (§4:1)."""
        return self.person_id or OWNER_PERSON_ID

    @property
    def who(self) -> str:
        """The person the stimulus is for, named, or in words that stay true (§4:1)."""
        if self.name:
            return self.name
        if self.place_name:
            return self.place_name
        return _UNNAMED if self.place == OWNER_PERSON_ID else _SOMEONE

    @property
    def speaker(self) -> str:
        """The person the stimulus is for, as a tag's ``from`` names them (ADR-0364 §4:2)."""
        return self.person(self.place)

    @property
    def reaches(self) -> str:
        """Whom a connection reaches, by ``P`` label (ADR-0364 §3:3, ADR-0375 §12)."""
        if self.book is not None:
            return self.book.label(LabelKind.PERSON, self.place)
        return self.who

    def in_words(self, identifier: str | None) -> str:
        """A person named in words, as the lines between the tags name them (§4:1).

        In a work that is no person's, the person whose place it is by the name read for
        them (ADR-0375 §6:3).
        """
        if identifier is None or identifier == self.place:
            return self.who
        return _UNNAMED if identifier == OWNER_PERSON_ID else _SOMEONE

    def person(self, identifier: str | None) -> str:
        """A person, by ``P`` label where the work names them so, else in words (§4:1-§4:2).

        In a person's work, the person it is for and the owner take ``P`` labels; any
        other is named in words that stay true. In a work that is no person's, every
        person is named in words (ADR-0375 §6:5).
        """
        if (
            self.book is not None
            and self.person_id is not None
            and identifier in {self.person_id, OWNER_PERSON_ID}
        ):
            return self.book.label(LabelKind.PERSON, identifier)
        return self.in_words(identifier)

    def party(self, holder: SupportHolder) -> str:
        """One party, named by what its record holds, never by its text (§4:3)."""
        if holder.kind is HolderKind.PERSON:
            return self.person(holder.identifier)
        if holder.kind is HolderKind.ASSISTANT_STATEMENT:
            return _SYSTEM
        if holder.kind is HolderKind.OUTSIDE_SOURCE and holder.identifier:
            return f"{holder.identifier}, as claimed" if holder.claimed else holder.identifier
        return _UNKNOWN

    def parties(self, parties: Sequence[SupportHolder] | None) -> str:
        """Every party of an input, named, or unknown where they are not known (§4:3)."""
        if not parties:
            return _UNKNOWN
        named = list(dict.fromkeys(self.party(one) for one in parties))
        return named[0] if len(named) == 1 else f"{', '.join(named[:-1])} and {named[-1]}"

    def forward(self, sender: ClaimedAuthor) -> str:
        """A forward's original sender, as the medium named them, claimed (§4:3)."""
        return f"{sender.name}, as claimed" if sender.name.strip() else _UNKNOWN

    def author(self, author: PlaceAuthor) -> str:
        """Who wrote a place-window item, by its record (§4:1-§4:3)."""
        if author is PlaceAuthor.USER:
            return self.speaker
        if author is PlaceAuthor.OTHER:
            return f"someone other than {self.speaker} or the system"
        return _SYSTEM


@dataclass(frozen=True, slots=True)
class _Words:
    """One text of the stimulus section: its tag, writer, time and text (ADR-0353 §7)."""

    tag: str
    writer: str
    at: datetime | None
    text: str
    forward: bool = False


# --- the rendered request -------------------------------------------------------------------

_NO_UNDERSTANDING: Final = "missing: understanding recorded no reading of this input"
#: A channel item understanding named that the place window cannot be shown pointing at.
_SOME_ITEM: Final = "an item of the place window"

#: ADR-0308 §4:13: a failed digest records no evidence, and planning is told so.
_DIGEST_FAILED: Final = "could not be read: its digest failed, and its content is not shown"
_NOTHING_ANSWERED: Final = "nothing in it answered what was looked for"
_RECALL_DIGEST: Final = "the outside memories recall found"
_DIGESTED_RESULT: Final = "read for you by a digest, under evidence"
_NONE_FOUND: Final = "none"
#: An ended step of the Task Scheduler's that wrote no message anywhere (#3445).
_WROTE_NO_MESSAGE: Final = "wrote no message"
_NO_OLDER: Final = "none on this page"
_NOTHING_DONE: Final = "nothing recorded"

#: A digested result whose digest has not yet been recorded: its evidence comes as news.
_NOT_YET_READ: Final = "not read yet: its digest's evidence comes as news once it is"
#: How one text is made of several messages: the chat's input of the messages it took in
#: (``ChatInput.text``) and an episode's response of the messages it wrote
#: (``PhaseWorking.outcome``) each join them with it. Were either to join otherwise, a
#: text would no longer match its items and would be shown again, never dropped.
_JOINED: Final = "\n\n"
_TIDY_STARTED: Final = (
    "started: it runs on its own, and how it went is recorded on the matter, not shown here"
)

#: What was done, by where it stands (ADR-0300 §8:1).
_EFFECT_TEXT: Final = {
    StoryEffectState.UNKNOWN: "unknown: it may or may not have happened",
    StoryEffectState.NOT_DONE: "not done",
    StoryEffectState.DONE: "done",
}

_RELATION_TEXT: Final = {
    StoryRelation.PART_OF: "part of",
    StoryRelation.CONTAINS: "contains",
}

#: A memory's standing in plain words (ADR-0328 §6:1, §15:5).
_STANDING_TEXT: Final = {
    MemoryStanding.CONFIRMED: "confirmed as worded",
    MemoryStanding.SAID: "as said",
    MemoryStanding.SOURCE: "from a source, not anyone's word",
    MemoryStanding.INFERENCE: "worked out by the system",
}

#: A reading certainty no backing support carries (ADR-0328 §7:5).
_NOT_JUDGED: Final = "not judged"

#: Where a cited message was said, when the window holds no label for its episode.
_SAID_ELSEWHERE: Final = "an earlier exchange"


def _holder_text(holder: SupportHolder, naming: _Naming) -> str:
    """Whose belief a support records, in plain words (ADR-0345 §12:3)."""
    match holder.kind:
        case HolderKind.PERSON:
            return naming.person(holder.identifier)
        case HolderKind.OUTSIDE_SOURCE if holder.claimed:
            return f"a forward claimed to come from {holder.identifier}"
        case HolderKind.OUTSIDE_SOURCE:
            return f"the source {holder.identifier}"
        case HolderKind.ASSISTANT_STATEMENT:
            return "the system's own words"
        case _:
            return "an unknown source"


#: An instant nothing dates (ADR-0328 §7:3-§7:4): unknown, neither fresh nor stale.
_UNKNOWN_INSTANT: Final = "unknown"


def _ordinal(number: int) -> str:
    """``number`` as an English ordinal: 1st, 2nd, 3rd, 4th, 11th, 21st."""
    suffix = (
        "th" if number % 100 in {11, 12, 13} else {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    )
    return f"{number}{suffix}"


def _looks(item: PlaceItem) -> tuple[PlaceAuthor, datetime | None, str | None]:
    """What the place window shows of an item that a reference to it can name."""
    return item.author, item.at, item.episode_id


#: The authors whose items show nothing of an episode's own exchange (ADR-0276 §3): one
#: someone else wrote is never shown, and a lineage step is the hub's statement of a
#: step, never its messages (ADR-0350 §6:5).
_NOT_AN_EXCHANGE: Final = frozenset(
    {PlaceAuthor.OTHER, PlaceAuthor.TASK_SCHEDULER, PlaceAuthor.APPROVALS}
)

#: ADR-0364 §6:1: the outcome every result opens with, one of four, which the instruction
#: defines once (§6:7).
_OUTCOME_TEXT: Final = {
    CallOutcomeKind.DONE: "done",
    CallOutcomeKind.NOT_DONE: "not done",
    CallOutcomeKind.UNKNOWN: "unknown",
    CallOutcomeKind.REFUSED: "refused",
}

#: How a short view's ``did`` says each outcome (ADR-0356 §9:2).
#: ADR-0364 §5:1: the calls whose done fields are shown as they are, not under an R
#: label: a request's card and expiry, and the Task Scheduler's task or listing.
_FIELDS_AS_THEY_ARE: Final = frozenset({REQUEST_APPROVAL_CAPABILITY})

_DID_TEXT: Final = {
    CallOutcomeKind.DONE: "Done",
    CallOutcomeKind.NOT_DONE: "Not done",
    CallOutcomeKind.UNKNOWN: "Its outcome is unknown",
    CallOutcomeKind.REFUSED: "Refused",
    # ADR-0364 §6:3: a recorded needs_you is shown refused, saying why.
    CallOutcomeKind.NEEDS_YOU: "Refused: it needed approval",
}

#: ADR-0364 §6:3: a call needing approval comes back refused, its why saying to ask with
#: request_approval.
_ASK_BY_REQUEST: Final = "it needs approval: ask for it with request_approval"
#: ADR-0361 §2:5: in a work that is no person's, nothing can be asked.
_NO_ONE_TO_APPROVE: Final = (
    "it needs approval, and this work is no person's, so no one can be asked for it"
)
#: ADR-0361 §5:1-§5:2: what a work is told of the tickets it holds.
_TICKETS_HELD: Final = (
    "- Tickets you hold, each an approval of one call on a card, which run_approved runs once "
    "by its label:"
)
#: ADR-0361 §5:1: how a ticket came to be granted.
_TICKET_BY: Final = "by a tap on its card"
#: ADR-0361 §2:4, §4:10: where the Approvals channel is not wired, nothing can ask for
#: approval, and no input approves anything.
_CANNOT_ASK: Final = "it needs approval, and nothing here can ask for it, so it will not run"
#: ADR-0364 §6:1: why a call whose outcome the record does not hold is unknown.
_NO_OUTCOME_RECORDED: Final = "no outcome was recorded for it"

#: ADR-0364 §9:5: the calls whose result is their outcome alone, the message calls.
_OUTCOME_ALONE: Final = frozenset({TEXT_CAPABILITY, EMAIL_CAPABILITY})

#: ADR-0364 §6:1: the why of an outcome other than done that recorded no reason of its own.
_NO_REASON: Final[Mapping[CallOutcomeKind, str]] = {
    CallOutcomeKind.NOT_DONE: "its tool did not do it, and said no more",
    CallOutcomeKind.UNKNOWN: "whether it was done could not be established",
    CallOutcomeKind.REFUSED: "it was stopped before its tool ran, and no more was said",
}

#: What a peer view's reader is told where the episode could not be read (§6:7).
_PEER_UNREAD: Final = "could not be read"
#: ADR-0352 §3:1: a stop call's result where the stopped activation set up nothing live.
_NOTHING_SET_UP: Final = "nothing it set up is still live"
#: Where what it set up could not be read: the stop stands, and nothing is claimed of it.
_SET_UP_UNREAD: Final = "could not be read, so nothing is known of what it set up"
#: ADR-0352 §3:4: an activation pushed from a task and not yet admitted.
_STARTING: Final = "starting"


@dataclass
class _Shown:
    """What one round's rendering showed that bears on its own record."""

    marked: bool = False


@dataclass
class _PlaceTexts:
    """What the place window shows of one episode, by who wrote it (ADR-0276 §3)."""

    user: list[str] = field(default_factory=list)
    assistant: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class _InPlace:
    """Which of an episode's texts the place window shows whole (ADR-0276 §3, #2951).

    Attributes:
        input: Its input.
        messages: The rounds recorded before ADR-0356 whose message it shows whole, by
            their position among the episode's rounds.
        delivered: The message calls whose delivered words it shows whole, by their
            round's position and their place among its calls.
        section: The section the window renders in, which a pointer names.
    """

    input: bool = False
    messages: frozenset[int] = frozenset()
    delivered: frozenset[tuple[int, int]] = frozenset()
    section: str = _IN_ORIGIN_KNOWLEDGE


#: How a place item read from the hub chat's transcript names the message it is, by its
#: position (``phase_path.place_window``, as understanding names it).
_MESSAGE_ITEM: Final = "message:"


def _position(item: PlaceItem) -> int | None:
    """The position of the transcript message a place item is, where it names one."""
    named = item.referent_id or ""
    if not named.startswith(_MESSAGE_ITEM):
        return None
    held = named.removeprefix(_MESSAGE_ITEM)
    return int(held) if held.isdecimal() else None


def _told_apart(messages: Sequence[RecordedInputMessage], reads: Mapping[int, LinkRead]) -> bool:
    """Whether an input's messages differ in party or sender, so each is shown by its own.

    ADR-0375 §2:1, §4:1: two messages the system counts as one person's may still have
    come by different accounts, or one where the links could not be read. A sender is
    told by the link it came by as read (ADR-0439 §5:4), where ``reads`` holds it.
    """
    return len({(one.party, _read_of(one, reads)) for one in messages}) > 1


def _read_of(message: RecordedInputMessage, reads: Mapping[int, LinkRead]) -> LinkRead:
    """``message``'s sender as its reader read the link, or as stored where none is held."""
    read = None if message.position is None else reads.get(message.position)
    return LinkRead.of_message(message) if read is None else read


def _withheld_tag(tag: str, writer: str) -> str:
    """An item whose words are withheld, as ADR-0353 §2:7 renders one (ADR-0356 §3:6)."""
    return _tag(tag, [("from", writer), ("withheld", "yes")], None)


class _Request:
    """One round's briefing or report, assigning labels as it shows things."""

    def __init__(  # noqa: PLR0913 — the inputs, the labels, the bound, the clock, the zone and whose it is, and the notes' bound
        self,
        inputs: PlanningInputs,
        book: _LabelBook,
        *,
        excerpt_chars: int,
        now: datetime,
        zone: ZoneInfo,
        own_zone: bool = False,
        notes_bound: int = SHORT_VIEW_NOTES,
    ) -> None:
        self._inputs = inputs
        self._book = book
        self._excerpt_chars = excerpt_chars
        self._now = now
        self._zone = zone
        self._own_zone = own_zone
        self._notes_bound = notes_bound
        # How many messages the stimulus section renders of the trigger's input, which
        # the sender line counts (ADR-0375 §5).
        self._trigger_count = 1
        # ADR-0394 §2:3, §2:4: where the mode decides, what each block is decided against
        # before it renders; ``None`` decides none, so every block renders as the counting
        # mode renders it. Read as the work stands for the round.
        self._deciding: Keeping | None = inputs.keeping
        self._fetching = False
        person = inputs.person
        # ADR-0375 §6:3: the name of the person whose place it is is read from their
        # profile, so it is named only where that profile's block is kept.
        place_profile = inputs.place_profile
        place_named = place_profile is None or self._keeps(BlockKind.PROFILE, place_profile)
        # ADR-0366 §8:4: no person's label is the same in every work by rule, so none is
        # minted ahead of the rest: each person takes the next ``P`` label where the
        # briefing first names them (§8:5 rules nothing of the order).
        # ADR-0394 §2:3: the person's name is read from their profile, so only where its
        # block is kept.
        named = person is not None and self._keeps(BlockKind.PROFILE, person.profile)
        self._naming = _Naming(
            person_id=inputs.person_id if person is None else person.person_id,
            name=person.profile.value(ProfileField.NAME) if named and person else None,
            book=book,
            place_name=None if person is not None or not place_named else inputs.place_name,
        )
        # The connections whose entries this request shows, and the places it named by
        # ``where`` (ADR-0364 §3:5).
        self._entries: set[str] = set()
        self._states: dict[str, str | None] = {}
        self._named_places: dict[str, ChannelIdentity | None] = {}
        trigger = inputs.trigger
        self._origin: ChannelIdentity | None = None if trigger is None else trigger.channel
        if (
            trigger is not None
            and self._origin is None
            and isinstance(trigger.target, NewConversation)
        ):
            # A conversation the store allocates on admission: the hub chat, not yet named.
            self._origin = ChannelIdentity(channel_type="conversation", instance_id="new")
        kind = None if self._origin is None else origin_kind(self._origin.channel_type)
        # ADR-0353 §2: a window the origin's kind builds from episodes is the system's
        # memory of the origin, and one read from the medium is knowledge.
        self._remembered = kind is not None and kind.remembered
        self.shown = _Shown()
        # ADR-0394 §2:1: each block this request renders, recorded where it renders it,
        # with its people and kind; one a call's result shows is what a fetch returned,
        # recorded so while ``_fetching`` is on (§2:4).
        self.blocks = BlockList()
        self._fetching = False
        self.kept_back: dict[tuple[object, bool], BlockKind] = {}
        # The offers this request rendered, which what it showed records (ADR-0394 §2:3).
        self._offers_shown: set[str] = set()
        self._reads_stories = False
        # Each earlier work's view as rendered, by its activation, which the news compares
        # to what the exchange showed (ADR-0356 §5:5).
        self._peers_rendered: dict[str, str] = {}
        # The episodes rendered so far, so one shown again is pointed at by its label.
        self._rendered: set[str] = set()
        # The summary version each story was first rendered with a summary at, or
        # ``None`` where its summary was withheld, in the order rendered; a story named
        # by its label alone is not here (ADR-0358 §11:2).
        self.summaries_shown: dict[str, int | None] = {}
        # The memories and the matters rendered so far, which the news later re-reads.
        self._memories: set[str] = set()
        self._matters: dict[str, MatterSeen] = {}
        # Each running activation understanding cited, named once the briefing is
        # rendered (ADR-0353 §14:1).
        self._running_cited: list[str] = []
        # What the place window shows of each episode it links to (ADR-0276 §3).
        self._in_place: dict[str, _PlaceTexts] = {}
        self._relayed = relayed_episodes(
            (*inputs.episodes, *inputs.recalled), excerpt_chars=excerpt_chars
        )
        self._by_referent: dict[str, tuple[PlaceItem, int, int]] = {}
        alike = Counter(_looks(item) for item in inputs.place.items)
        seen: Counter[tuple[PlaceAuthor, datetime | None, str | None]] = Counter()
        for item in inputs.place.items:
            seen[_looks(item)] += 1
            if item.referent_id is not None:
                self._by_referent[item.referent_id] = (
                    item,
                    seen[_looks(item)],
                    alike[_looks(item)],
                )
        for item in inputs.place.items:
            if (
                item.episode_id is None
                or item.author in _NOT_AN_EXCHANGE
                or self._relayed_item(item)
                or not self._item_kept(item)
            ):
                continue
            texts = self._in_place.setdefault(item.episode_id, _PlaceTexts())
            (texts.user if item.author is PlaceAuthor.USER else texts.assistant).append(item.text)

    def _hold(
        self,
        key: object,
        kind: BlockKind,
        source: HeldSource,
        *,
        fetched: bool | None = None,
        live: PeopleSet | None = None,
    ) -> bool:
        """Decide the block a section would render from ``source``, and record it if kept.

        Where the mode decides, a block below the work's cut is kept back (ADR-0394 §2:3),
        and so is what a fetch returned below a work with no sender's floor (§2:4): it is
        not recorded, and the section renders nothing of it; ``False`` says so, before
        anything of it is rendered or labelled. A work's own input is never kept back,
        nor what a fetch returned by the cut (:meth:`Keeping.keeps`). In the counting
        mode every block is kept.

        One record rendered both as a fetch returned it and elsewhere is two blocks, each
        counted as what it is (ADR-0394 §2:4). ``live`` is a ``task`` block's live part's
        people, which the keeping tests it by (ADR-0457 §7:4).

        Returns:
            Whether the section renders it.
        """
        held = self._fetching if fetched is None else fetched
        keeping = self._deciding
        if keeping is not None and not keeping.keeps_source(kind, source, fetched=held, live=live):
            self.kept_back[(key, held)] = kind
            return False
        self.blocks.add((key, held), kind, source, fetched=held, live=live)
        return True

    def decided(self, keeping: Keeping) -> None:
        """Write the deciding mode's events for this request's run (ADR-0394 §2:3, §2:4).

        What the cut kept back, by kind alone, through the keeping; and for a work with no
        sender, what its floor kept back of what fetches returned, ``against`` the floor,
        as the counting event tells the two apart.
        """
        blocks = self.blocks.blocks
        keeping.decided(
            [kind for (_, fetched), kind in self.kept_back.items() if not fetched],
            stage="planning",
            blocks=len(blocks),
        )
        if keeping.fetch_floor is not None:
            run_decided(
                [kind for (_, fetched), kind in self.kept_back.items() if fetched],
                stage="planning",
                against="floor",
                bound=keeping.fetch_floor,
                blocks=sum(1 for one in blocks if one.fetched),
            )

    @property
    def deciding(self) -> bool:
        """Whether this request decides its blocks against the work's cut (§2:3)."""
        return self._deciding is not None

    def _keeps(self, kind: BlockKind, source: BlockSource, *, key: object = None) -> bool:
        """Whether a block of ``source`` would be kept, deciding it and recording no block.

        For a record whose rendering is decided before the section that holds it, as the
        place window's items are (ADR-0394 §2:3). With ``key``, a block kept back is
        counted as one, as :meth:`_hold` counts it.
        """
        keeping = self._deciding
        if keeping is None or keeping.keeps_source(kind, source, fetched=self._fetching):
            return True
        if key is not None:
            self.kept_back[(key, self._fetching)] = kind
        return False

    # --- times ---

    def _at(self, instant: datetime) -> str:
        """An instant in full, in the work's zone: ``Mon 26 Oct 2026, 9:12 am`` (§5:1)."""
        local = instant.astimezone(self._zone)
        return (
            f"{_DAY[local.weekday()]} {local.day} {_MONTH[local.month - 1]} {local.year}, "
            f"{_clock(local)}"
        )

    def _at_or_unknown(self, instant: datetime | None) -> str:
        return _UNKNOWN_INSTANT if instant is None else self._at(instant)

    # --- the briefing (ADR-0356 §3) ---

    def briefing(self, offered: Sequence[OfferedTool]) -> str:
        """The briefing: every section of §3:1, in order, under its heading, as text."""
        inputs = self._inputs
        self._reads_stories = _offers_story_reads(offered)
        if inputs.place_profile is not None:
            # ADR-0375 §6:3: the name of the person whose place it is, from their profile.
            self._hold(("profile", "place"), BlockKind.PROFILE, inputs.place_profile)
        # Rendered in the order labels are minted: what is shown first takes the first
        # label of its kind. The understanding names what it cites by those labels, so it
        # is rendered last and placed second.
        stimulus = self._stimulus()
        situation = self._situation()
        connections = self._connections()
        always = self._always_in_mind()
        knowledge, origin_memory = self._origin_sections()
        concurrent = self._concurrent()
        short_term = self._short_term()
        recalled = self._recalled()
        matters = self._matters_section()
        origin_memory = origin_memory + self._origin_episodes()
        understanding = self._understanding()
        # §3:5: every connection an item names by ``where`` is shown, after the rest.
        connections.extend(self._connections_named())
        # ADR-0412 §4:6: each place it may no longer write into, once its label is minted.
        situation.extend(self._not_covered())
        sections = [
            _STIMULUS,
            *stimulus,
            "",
            _UNDERSTANDING,
            *understanding,
            "",
            _KNOWLEDGE,
            "",
            _SITUATION,
            *situation,
            "",
            _CONNECTIONS,
            *connections,
            "",
            _ORIGIN_KNOWLEDGE,
            *(knowledge or [self._knowledge_note()]),
            "",
            _CONCURRENT,
            *concurrent,
            "",
            _MEMORY,
            "",
            _ALWAYS,
            *always,
            "",
            _SHORT_TERM,
            *(short_term or [self._short_term_note()]),
            "",
            _LONG_TERM,
            _RECALLED,
            *recalled,
            "",
            _MATTERS,
            *matters,
            "",
            _ORIGIN_MEMORY,
            *(origin_memory or [self._origin_memory_note()]),
        ]
        del inputs
        return "\n".join(sections)

    def shown_now(self) -> NewsShown:
        """What the briefing just rendered showed of what the news reports on (§5:5)."""
        inputs = self._inputs
        person = inputs.person
        # ADR-0394 §2:3: what was shown, each record kept where the mode decides.
        running = self._running_shown()
        profile = (
            person.profile
            if person is not None and self._keeps(BlockKind.PROFILE, person.profile)
            else None
        )
        return NewsShown(
            offers=frozenset(self._offers_shown),
            earlier_work=dict(self._peers_rendered),
            understanding=None if inputs.understanding is None else inputs.understanding.version,
            items=frozenset(item for item in inputs.place.items if self._item_kept(item)),
            evidence=len(inputs.evidence),
            stories=frozenset(
                one.story_id for one in self._stories_held() if self._header_kept(one.header_score)
            ),
            memories=frozenset(self._memories),
            matters=dict(self._matters),
            running=running,
            kept=frozenset()
            if person is None
            else frozenset(one.id for one in person.pinned if self._keeps(BlockKind.MEMORY, one)),
            profile=_profile_of(profile, frozenset() if person is None else person.withheld),
            # ADR-0410 §2:4: the fields the voices left out of what it showed.
            withheld=frozenset()
            if profile is None or person is None
            else frozenset(one.value for one in person.withheld),
            zone=self._zone.key,
            connections=frozenset(self._entries),
            connection_states=dict(self._states),
            joined=len(inputs.joined),
        )

    def _running_shown(self) -> frozenset[str]:
        """The activations the concurrent stimuli section shows, by id."""
        inputs = self._inputs
        # ADR-0394 §2:3: what was shown, each work kept by the cut where the mode decides;
        # a running work kept back is shown by none of its views.
        left_out = {
            one.activation_id for one in inputs.running if not self._keeps(BlockKind.WORK, one)
        }
        return frozenset(
            {
                *(one.activation_id for one in inputs.running),
                *(
                    one.activation_id
                    for one in inputs.offers
                    if self._keeps(BlockKind.WORK, _built(one.built_from))
                ),
                *(
                    one.activation_id
                    for one in inputs.waiting
                    if self._keeps(BlockKind.WORK, _built(one.built_from))
                ),
            }
            - left_out
        )

    def _stories_held(self) -> tuple[PlanningStory, ...]:
        """The stories the activation belongs to, as this round's inputs hold them."""
        given = self._inputs.stories
        return () if given is None or given.unreadable else given.stories

    # --- the stimulus (ADR-0353 §7) ---

    def _stimulus(self) -> list[str]:
        """Every input the activation holds, the trigger's then each joined one, framed.

        The work's own stimulus, where understanding marks it relayed, is shown, carrying
        ``relayed="yes"`` (ADR-0356 §3:7); an input outside by its parties, and a joined
        input that is relayed, is withheld (§3:6).
        """
        inputs = self._inputs
        trigger = inputs.trigger
        # The work's own inputs, each a block never below its cut (ADR-0394 §2:3).
        self._hold(
            ("input", 0),
            BlockKind.INPUT,
            Recorded(people=PeopleSet.anyone(), said=NOTHING) if trigger is None else trigger,
        )
        for index, one in enumerate(inputs.joined, start=1):
            self._hold(("input", index), BlockKind.INPUT, one)
        parties = None if trigger is None else trigger.parties
        relayed = inputs.understanding is not None and inputs.understanding.relayed
        words = self._trigger_words(trigger, parties)
        self._trigger_count = len(words)
        # Withheld by its record's parties; with no record there is none to read. Where the
        # record holds each message with its own party, each is judged by its own (a
        # forward's sender, ADR-0351 §2:6-§2:7), and the person's own words are shown.
        held = self._held_messages()
        by_message = trigger is not None and (
            bool(trigger.messages) or _told_apart(held, inputs.sender_reads.trigger)
        )
        # ADR-0375 §2:1: where the pass's messages are held, by those the window still
        # shows, so a message since deleted lends its party to no other.
        shown_parties = _known_parties(held) if held else parties
        withheld = trigger is not None and not by_message and parties_are_outside(shown_parties)
        shown_relayed = relayed and not withheld and relay_mark_counts(parties, relayed=True)
        at = inputs.received_at
        if at is None:
            at = next((one.at for one in words if one.at is not None), self._now)
        lines = self._framed(
            self._origin,
            parties,
            words,
            at=at,
            withheld=withheld,
            relayed=shown_relayed,
            withhold_received=by_message,
        )
        if withheld or (by_message and any(one.tag == "received" for one in words)):
            self.shown.marked = True
        for one in inputs.joined:
            # ADR-0361 §6:1: an approval's input carries no one's words; its kind declares
            # its parties empty, so it is shown as the system states it.
            joined_parties = (
                () if one.channel.channel_type == APPROVALS else _known_parties(one.messages)
            )
            joined_words = [
                self._recorded_message(message, channel=one.channel, senders=one.senders)
                for message in one.messages
            ]
            hidden = parties_are_outside(joined_parties) or relay_mark_counts(
                joined_parties, relayed=one.relayed
            )
            lines.append("")
            lines.extend(
                self._framed(
                    one.channel,
                    joined_parties,
                    joined_words,
                    at=one.messages[0].sent_at,
                    taken_over=one.taken_over_from is not None,
                    withheld=hidden,
                )
            )
        return lines

    def _trigger_words(
        self,
        trigger: RecordedChannelTrigger | None,
        parties: tuple[SupportHolder, ...] | None,
    ) -> list[_Words]:
        """The trigger's words: its recorded messages, else its input text, else the items."""
        if trigger is not None and trigger.messages:
            return [
                self._recorded_message(one, channel=self._origin, senders=trigger.senders)
                for one in trigger.messages
            ]
        # ADR-0349 §6:6: what the pass took in, as the place window holds it, before the
        # text the activation was admitted with, which may hold a message since deleted.
        items = [
            one.text
            for one in self._inputs.place.items
            if one.is_input and one.author is PlaceAuthor.USER
        ]
        senders = () if trigger is None else trigger.senders
        held = self._held_messages()
        if _told_apart(held, self._inputs.sender_reads.trigger):
            # ADR-0375 §2:1, §4:1-§4:3: an input of more than one party or sender, each
            # message by its own.
            return [
                self._recorded_message(one, channel=self._origin, senders=senders) for one in held
            ]
        if held:
            # §2:1: one party and one sender among the messages the window still shows,
            # by their own record, never by a deleted message's.
            own = _known_parties(held)
            evidence = tuple(one.sender for one in held if one.sender is not None)
            return [
                _Words(
                    tag=_words_tag(own),
                    writer=self._writer(self._origin, own, evidence or senders),
                    at=None,
                    text=_JOINED.join(items),
                )
            ]
        if items:
            tag = "said" if trigger is None else _words_tag(parties)
            writer = (
                self._naming.speaker
                if trigger is None
                else self._writer(self._origin, parties, senders)
            )
            return [_Words(tag=tag, writer=writer, at=None, text=_JOINED.join(items))]
        text: str | None = None
        if trigger is not None:
            payload = trigger.payload
            text = payload.text if isinstance(payload, RecordedTextInput) else payload.transcript
        if not text:
            return []
        return [
            _Words(
                tag=_words_tag(parties),
                writer=self._writer(self._origin, parties, senders),
                at=None,
                text=text,
            )
        ]

    def _held_messages(self) -> list[RecordedInputMessage]:
        """The input's messages as the pass took them in that the place window still holds.

        Each matched to a stimulus item of the place window by its position, so a message
        since deleted is not shown (ADR-0349 §6:6); none where the trigger records its own
        messages or the pass handed none.
        """
        trigger = self._inputs.trigger
        if trigger is not None and trigger.messages:
            return []
        shown = {
            _position(one)
            for one in self._inputs.place.items
            if one.is_input and one.author is PlaceAuthor.USER
        }
        return [
            one
            for one in self._inputs.input_messages
            if one.position is not None and one.position in shown
        ]

    def _writer(
        self,
        channel: ChannelIdentity | None,
        parties: Sequence[SupportHolder] | None,
        senders: Sequence[InputSender],
    ) -> str:
        """Whom an input's words are from, as their tag's ``from`` names them (§4:3).

        Words that are one person's own are from the account or device they came by and
        its person, by ``P`` label in a person's work (ADR-0375 §4:1), where a sender
        naming that person is recorded; every other by its parties, an unknown sender's
        as unknown (§4:2).
        """
        people = {one.identifier for one in parties or ()}
        if _words_tag(parties) == "said" and len(people) == 1:
            (person,) = people
            sender = next((one for one in senders if one.person == person), None)
            told = account_of(
                None if channel is None else channel.channel_type,
                sender,
                self._naming.person(person),
            )
            if told is not None:
                return told
        return self._naming.parties(parties)

    def _recorded_message(
        self,
        message: RecordedInputMessage,
        *,
        channel: ChannelIdentity | None,
        senders: Sequence[InputSender],
    ) -> _Words:
        """One recorded message of an input, attributed by its own party (ADR-0351 §2:6).

        Its own sender names the account it came by, or its input's where it records none
        (ADR-0375 §4:1).
        """
        party = None if message.party is None else (message.party,)
        if message.forwarded_from is not None:
            return _Words(
                tag="received",
                writer=self._naming.forward(message.forwarded_from),
                at=message.sent_at,
                text=message.text,
                forward=True,
            )
        own = senders if message.sender is None else (message.sender,)
        return _Words(
            tag=_words_tag(party),
            writer=self._writer(channel, party, own),
            at=message.sent_at,
            text=message.text,
        )

    def _framed(  # noqa: PLR0913 — the origin, the parties, the texts, when, and the clauses a sentence may add
        self,
        channel: ChannelIdentity | None,
        parties: Sequence[SupportHolder] | None,
        words: Sequence[_Words],
        *,
        at: datetime,
        taken_over: bool = False,
        withheld: bool = False,
        relayed: bool = False,
        withhold_received: bool = False,
    ) -> list[str]:
        """One input's framing sentence and its tagged content (ADR-0353 §7:1-§7:5).

        ``withhold_received`` withholds each text whose own party is outside, a forward's
        among them (ADR-0356 §3:6), and shows the rest.
        """
        local = at.astimezone(self._zone)
        what, content = self._what(channel, parties, words)
        if taken_over:
            what += ", taken in from other work, which was stopped"
        opening = f"A stimulus reached the system at {_clock(local)} on {_long_day(local)}: {what}"
        if content is None or not words:
            return [f"{opening}."]
        several = len(words) > 1
        verb = "They contain" if several else "It contains"
        lines = [f"{opening}. {verb} {content}:"]
        where = self._where(channel)
        for one in words:
            attributes = [("from", one.writer)]
            if one.at is not None:
                attributes.append(("at", self._at(one.at)))
            if where is not None:
                attributes.append(("where", where))
            if withheld or (withhold_received and one.tag == "received"):
                lines.append(_tag(one.tag, [*attributes, ("withheld", "yes")], None))
                continue
            if relayed:
                attributes.append(("relayed", "yes"))
            lines.append(_tag(one.tag, attributes, one.text))
        return lines

    def _what(
        self,
        channel: ChannelIdentity | None,
        parties: Sequence[SupportHolder] | None,
        words: Sequence[_Words],
    ) -> tuple[str, str | None]:
        """The framing sentence's ``{what}`` and ``{content}`` (§7:1's table), from records."""
        kind = None if channel is None else origin_kind(channel.channel_type)
        where = _line(_origin_where(channel))
        if parties is not None and not parties:
            return f"an input with no one's words in it arrived {where}", None
        if kind is not None and kind.noun:
            return self._sent(kind, words)
        content = kind.content if kind is not None else "this text"
        if parties and all(one.kind is HolderKind.ASSISTANT_STATEMENT for one in parties):
            return "a step of scheduled work came due", content
        if parties and all(one.kind is HolderKind.OUTSIDE_SOURCE for one in parties):
            return f"a report from {_line(self._naming.parties(parties))}", content
        if len(words) > 1:
            return f"{_count(len(words))} inputs {where}", "these messages"
        return f"an input {where}", content

    def _sent(self, kind: OriginKind, words: Sequence[_Words]) -> tuple[str, str]:
        """``{what}`` for a message a person sends: where it arrived, and how many.

        ADR-0375 §3:1: by the origin's description, and for a forward that it was
        forwarded, naming no sender and no act.
        """
        forwards = sum(one.forward for one in words)
        return arrival(kind, _line(self._naming.who), count=len(words), forwards=forwards)

    # --- the understanding (ADR-0353 §14:1, ADR-0356 §3:2) ---

    def _understanding(self) -> list[str]:
        """The latest understanding: its meaning, citations, unclear points and belonging."""
        understanding = self._inputs.understanding
        lines = (
            [f"{_NOT_HELD}: understanding recorded no reading of this stimulus."]
            if understanding is None
            else self._understood_lines(understanding)
        )
        # ADR-0361 §5:1, ADR-0356 §15: a ticket renders in the input that holds it.
        lines.extend(self._tickets(self._inputs.tickets))
        return lines

    def _tickets(self, tickets: Sequence[Ticket]) -> list[str]:
        """``tickets`` under their heading, each one kept (ADR-0394 §2:3); none, nothing."""
        shown = [
            f"  {self.ticket(one)}"
            for one in tickets
            if self._hold(("ticket", one.request_id), BlockKind.TICKET, one)
        ]
        return [_TICKETS_HELD, *shown] if shown else []

    def ticket(self, one: Ticket) -> str:
        """A ticket under its A label, with its call's exact line (ADR-0361 §5:1-§5:2).

        Its block is decided by the caller, before this renders it.
        """
        request = one.request
        call = request.call
        attributes = [
            ("label", self._book.label(LabelKind.APPROVED_ACTION, one.request_id)),
            ("from", _SYSTEM),
            ("approved", _TICKET_BY),
            ("expires", self._at(request.expires_at)),
        ]
        # ADR-0338 §8:6: a pin's or an unpin's memory by the wording its card showed.
        line = exact_line(
            call, filled=_filled(self._inputs.capabilities, call), worded=recorded_wording(call)
        )
        void = carried(call)
        if void is not None:
            # ADR-0364 §8:6: a ticket whose call the renames cannot carry is void.
            attributes.append(("void", void.reason))
        return _tag("ticket", attributes, line)

    def tickets_news(self) -> list[str]:
        """The tickets this work holds that the exchange has not shown, each labelled now."""
        fresh = [
            one
            for one in self._inputs.tickets
            if self._book.held(LabelKind.APPROVED_ACTION, one.request_id) is None
        ]
        return self._tickets(fresh)

    def _understood_lines(self, understanding: ActivationUnderstanding) -> list[str]:
        """One understanding's ``understanding`` tag, ``unclear`` containers and belonging line."""
        belongs = [
            label
            for one in understanding.story_links
            if (
                label := self._cited(LabelKind.STORY, one.id)
                if one.kind is StoryMemberKind.STORY
                else self._cited(LabelKind.EPISODE, episode_address(one.id))
            )
            is not None
        ]
        cites = [
            label
            for one in understanding.meaning_referents
            if (label := self._referent(one)) is not None
        ]
        attributes = [("from", _SYSTEM)]
        if cites:
            attributes.append(("cites", " ".join(dict.fromkeys(cites))))
        lines = [_tag("understanding", attributes, understanding.meaning)]
        for point in understanding.unclear:
            lines.extend(
                _container(
                    "unclear",
                    [("from", _SYSTEM), ("gap", point.gap)],
                    [_tag("reading", [("from", _SYSTEM)], one) for one in point.readings],
                )
            )
        if belongs:
            lines.append(f"- Belongs to: {', '.join(belongs)}.")
        elif not understanding.story_links:
            lines.append("- Belongs to: nothing yet; it starts something new.")
        # Where every belonging is kept back, nothing is said of them (ADR-0394 §2:3).
        return lines

    def _referent(self, referent: UnderstandingReferent) -> str | None:
        """A cited item by its label, where it names a thing planning may name.

        A channel item is named by the episode label its item carries, where it links to
        one, and otherwise by none: an item of the place window carries no label. Running
        work is named by the label another part of the exchange gave its episode, and by
        none where nothing names it (ADR-0353 §14:1, §10:6).
        """
        kinds = {
            "story": LabelKind.STORY,
            "episode": LabelKind.EPISODE,
            "memory": LabelKind.MEMORY,
        }
        if referent.kind == "running":
            if referent.id is None:
                return None
            return self._book.held(LabelKind.EPISODE, referent.id)
        kind = kinds.get(referent.kind)
        if kind is not None and referent.id is not None:
            return self._cited(kind, referent.id)
        if referent.kind == "channel_item" and referent.id is not None:
            found = self._by_referent.get(referent.id)
            if found is not None and found[0].episode_id is not None:
                return self._cited(LabelKind.EPISODE, found[0].episode_id)
        return None

    def _cited(self, kind: LabelKind, thing: str) -> str | None:
        """The label understanding cites ``thing`` by.

        Where the mode decides, only a label something this exchange rendered already
        holds, so a record kept back, or never put in front, takes none (ADR-0394 §2:3):
        the understanding is rendered after every section it can cite.
        """
        if self._deciding is not None:
            return self._book.held(kind, thing)
        return self._book.label(kind, thing)

    # --- the situation (ADR-0353 §6, ADR-0356 §3:2, ADR-0357 §2:13) ---

    def _situation(self) -> list[str]:
        """Now with the zone, the person's last stimulus and the sender (ADR-0364 §2:2, §3:1).

        ADR-0375 §5:1: the sender line follows the person's last stimulus; §6:2: a work
        that is no person's because its sender is unknown says so, and one that is for
        another reason says that in words that stay true; §7:1: a zone that is not a
        person's is the system's.
        """
        local = self._now.astimezone(self._zone)
        now = f"{_long_day(local)}, {_clock(local)}"
        naming = self._naming
        who = _line(naming.who)
        zone = _line(self._zone.key)
        unknown = self._sender_unknown()
        why = _SENDER_UNKNOWN if unknown else _NOT_ONE_PERSONS
        if self._own_zone:
            first = (
                f"- Now: {now}, in {who}'s time zone ({zone}). Every time below is in this zone."
            )
        elif naming.person_id is not None and (not self._profile_shown() or self._zone_withheld()):
            # ADR-0353 §8:2: the profile the zone is read from was kept back by the cut,
            # or the voices left the zone out (ADR-0410 §2:6), so the sentence saying the
            # person set none is left out.
            first = f"- Now: {now}, in the system's time zone ({zone})."
        elif naming.person_id is not None and self._inputs.person is not None:
            first = (
                f"- Now: {now}, in the system's time zone ({zone}). {_upper(who)} has not set "
                "a time zone, so every time below is in the system's zone."
            )
        elif naming.person_id is not None:
            first = (
                f"- Now: {now}, in the system's time zone ({zone}). The system holds no time "
                f"zone of {who}'s, so every time below is in the system's zone."
            )
        else:
            first = (
                f"- Now: {now}, in the system's time zone ({zone}). {_upper(why)}, so every "
                "time below is in the system's zone."
            )
        last, hidden = self._last()
        second: str | None
        if naming.person_id is None:
            second = (
                f"- Last stimulus: {_SENDER_UNKNOWN}, so no earlier stimulus is named as theirs."
                if unknown
                else f"- Last stimulus: {why}, so no earlier one is named."
            )
        elif hidden:
            # ADR-0353 §8:2: the cut kept back a stimulus at least as new as any shown, so
            # the line, which would name an older one or none, is left out.
            second = None
        elif last is None:
            second = (
                f"- {_upper(who)}'s last stimulus: the system holds none earlier than this one."
            )
        else:
            second = f"- {_upper(who)}'s last stimulus: {self._at(last[0])}, {_line(last[1])}."
        # ADR-0364 §2:2, §3:1: the time now and the person's last stimulus; the origin is
        # the stimulus's ``where``, and Connections shows it. ADR-0375 §5:1: then the
        # sender line.
        third = sender_line(
            self._sent_inputs(),
            named=lambda one: _line(naming.in_words(one)),
            origin=_line(_origin_name(self._origin)),
        )
        return [first, *(() if second is None else (second,)), third]

    def _zone_withheld(self) -> bool:
        """Whether the voices left the person's time zone out of their block (ADR-0410 §2:6)."""
        person = self._inputs.person
        return person is not None and ProfileField.TIME_ZONE in person.withheld

    def _profile_shown(self) -> bool:
        """Whether the person's profile, where the work holds one, is shown (ADR-0394 §2:3).

        Decided and not recorded; always so where the mode counts or no profile is held.
        """
        person = self._inputs.person
        return person is None or self._keeps(BlockKind.PROFILE, person.profile)

    def _sent_inputs(self) -> list[SentInput]:
        """Each input the stimulus section renders, as the sender line reads it (§5:2)."""
        inputs = self._inputs
        trigger = inputs.trigger
        return [
            SentInput(
                channel_type=None if self._origin is None else self._origin.channel_type,
                senders=() if trigger is None else trigger.senders,
                messages=(
                    trigger.messages
                    if trigger is not None and trigger.messages
                    else tuple(self._held_messages()) or inputs.input_messages
                ),
                parties=None if trigger is None else trigger.parties,
                count=self._trigger_count,
                score=None if trigger is None else trigger.score,
                reads=inputs.sender_reads.trigger,
            ),
            *(
                SentInput(
                    channel_type=one.channel.channel_type,
                    senders=one.senders,
                    messages=one.messages,
                    parties=_known_parties(one.messages),
                    score=one.score,
                    reads=inputs.sender_reads.of_joined(one),
                )
                for one in inputs.joined
            ),
        ]

    def _sender_unknown(self) -> bool:
        """Whether the stimulus is no person's because a sender is unknown (ADR-0375 §6:2).

        A sender its inputs record that no link establishes as a person the system
        serves, or, where none is recorded, words whose party is unknown.
        """
        held = self._sent_inputs()
        senders = [sender for one in held for sender in one.senders]
        senders.extend(message.sender for one in held for message in one.messages if message.sender)
        if senders:
            return sender_unknown(senders)
        return any(
            party.kind is HolderKind.UNKNOWN for one in held for party in (one.parties or ())
        )

    def _last(self) -> tuple[tuple[datetime, str] | None, bool]:
        """The newest earlier stimulus for the same person among what the pass holds (§6:2).

        The same person as ADR-0349 §5:3 reads it: an input whose authors are established
        as the person, or a scheduled task's, run or running; never an event a connected
        source pushed, whose author is someone else.

        Returns:
            The newest one shown, when and where, or ``None``; and whether the cut kept
            back one at least as new, or recall's own keeping held back an episode, so
            that the line, read from what is shown, may be untrue and is left out
            (ADR-0353 §8:2). Never so where the mode counts.
        """
        person = self._naming.person_id
        if person is None:
            return None, False
        inputs = self._inputs
        before = inputs.received_at or self._now
        # ADR-0394 §2:3: read from the records kept alone, each with the block it is, which
        # the round records where the mode decides once one is chosen; each candidate with
        # whether it is kept.
        found: list[tuple[datetime, str, tuple[object, BlockKind, HeldSource | None], bool]] = [
            (
                item.at,
                _origin_where(self._origin),
                (("item", item), BlockKind.MESSAGE, item.people),
                self._item_kept(item),
            )
            for item in inputs.place.items
            if item.at is not None and item.author is PlaceAuthor.USER and not item.is_input
        ]
        for record in (*inputs.episodes, *inputs.recalled):
            if not isinstance(record, EpisodicMemory) or record.processing_record is None:
                continue
            processing = record.processing_record
            trigger = processing.trigger
            # ADR-0368 §9:5: an episode is the person's where its facts make it theirs.
            if persons_work(
                processing.facts_now, held_senders(processing.trigger, processing.joined)
            ) == person and _authored_by_them(trigger):
                found.append(
                    (
                        record.occurred_at,
                        _origin_where(trigger.channel),
                        (record.id, BlockKind.EPISODE, record),
                        self._keeps(BlockKind.EPISODE, record),
                    )
                )
        found.extend(
            (
                entry.arrived_at,
                _origin_where(entry.channel),
                (("work", entry.activation_id), BlockKind.WORK, entry),
                self._keeps(BlockKind.WORK, entry),
            )
            for entry in inputs.running
            if entry.arrived_at is not None
        )
        if BlockKind.EPISODE in inputs.recall_held_back:
            # ADR-0353 §8:2: recall's own keeping held back an episode planning is never
            # handed, whose time it cannot compare, so the line may be untrue.
            return None, True
        earlier = [one for one in found if one[0] < before]
        shown = [one for one in earlier if one[3]]
        newest = max(shown, key=lambda one: one[0]) if shown else None
        if any(not one[3] and (newest is None or one[0] >= newest[0]) for one in earlier):
            return None, True
        if newest is None:
            return None, False
        at, where, (key, kind, source), _ = newest
        if self._deciding is not None and source is not None:
            # What the line is read from is put in front, so the mark meets it (§3:1).
            self._hold(key, kind, source)
        return (at, where), False

    # --- connections (ADR-0364 §3) ---

    def _where(self, channel: ChannelIdentity | None) -> str | None:
        """An item's ``where``: its connection's ``L`` label, or ``None`` where it has none.

        ADR-0364 §3:9: the stimulus's is its origin's, and every other item's its own
        connection's. A connection named so is shown in Connections (§3:5).
        """
        if channel is None:
            return None
        place = place_of(channel)
        if connection_kind(place) is None and all(
            one.place != place for one in self._inputs.connections
        ):
            # A place no connection kind declares has no entry to show, so it takes no
            # label: every L label the briefing shows names an entry (§3:5).
            return None
        if not self._may_show(place):
            # ADR-0368 §8:2: a connection the work may not be shown has no entry either.
            return None
        self._named_places.setdefault(place, channel)
        return self._book.label(LabelKind.PLACE, place)

    def _connection_entries(self) -> list[ConnectionShown]:
        """The connections the section shows, before those items name (§3:5).

        The hub's, in its order, with the origin first where the hub did not hand it,
        each place the work's task suggests, marked suggested (§3:9), and, in an approval's
        work, each place its request was asked from (ADR-0382 §2:5).
        """
        entries = list(self._inputs.connections)
        held = {one.place for one in entries}
        suggested = {one.place for one in self._inputs.places or () if one.suggested}
        entries = [
            replace(one, suggested=True) if one.place in suggested else one for one in entries
        ]
        extra: list[ConnectionShown] = []
        if self._origin is not None and place_of(self._origin) not in held:
            built = self._built_entry(place_of(self._origin))
            if built is not None:
                extra.append(built)
        for one in self._inputs.places or ():
            if not self._may_show(one.place):
                # ADR-0368 §8:2: only a connection the work's authority could use.
                continue
            if one.place not in held and one.place not in {x.place for x in extra}:
                built = self._built_entry(one.place)
                if built is not None:
                    extra.append(replace(built, suggested=one.suggested))
        for place in self._inputs.asked:
            if not self._may_show(place) or place in held or place in {x.place for x in extra}:
                continue
            built = self._built_entry(place)
            if built is not None:
                extra.append(built)
        return [*extra, *entries]

    def _may_show(self, place: str) -> bool:
        """Whether ``place`` may be shown to the work as a connection (ADR-0368 §8:2)."""
        shows = self._inputs.shows
        return shows is None or shows(place)

    @staticmethod
    def _built_entry(place: str) -> ConnectionShown | None:
        """An entry for a place the hub did not hand, from its kind's declaration alone."""
        kind = connection_kind(place)
        return None if kind is None else ConnectionShown(place=place, kind=kind)

    def _connections(self) -> list[str]:
        """The Connections section: every connection the work is shown (ADR-0364 §3)."""
        lines = self._entry_lines(self._connection_entries())
        return lines or [f"{_NOTHING_SHOWN}: the system holds no connection to show here."]

    def _connections_named(self) -> list[str]:
        """The entries of connections items named by ``where`` and the section did not show."""
        return self._entry_lines(
            [
                entry
                for place in list(self._named_places)
                if place not in self._entries and (entry := self._built_entry(place)) is not None
            ]
        )

    def _entry_lines(self, entries: Sequence[ConnectionShown]) -> list[str]:
        """Entries, each under its ``L`` label, a many-place connection's grouped (§3:2)."""
        # Each block is a single-place connection's entry, or a many-place connection's
        # heading, which carries no label, and its places' entries, in the order first met.
        blocks: list[tuple[str | None, list[str]]] = []
        groups: dict[str, list[str]] = {}
        for one in entries:
            if one.place in self._entries:
                continue
            self._entries.add(one.place)
            tag = self._entry(one)
            group = one.kind.group
            if group is None:
                blocks.append((None, [f"- {tag}"]))
                continue
            if group not in groups:
                groups[group] = []
                blocks.append((group, groups[group]))
            groups[group].append(f"  - {tag}")
        lines: list[str] = []
        for heading, held in blocks:
            if heading is not None:
                lines.append(f"- {_line(heading)}:")
            lines.extend(held)
        return lines

    def _entry(self, one: ConnectionShown) -> str:
        """One connection's entry: its label, who it reaches, what can be done with it (§3:3).

        What it is, from its kind's declaration; who it reaches, by ``P`` label, or the
        addresses a call names; what the system can do with it, with its limits; its
        state where not normal; and whether its task suggests it. No contents, history,
        credential or identifier, an account's own address among them (§3:4).
        """
        self._states[one.place] = one.state
        attributes = [
            ("label", self._book.label(LabelKind.PLACE, one.place)),
            ("from", _SYSTEM),
        ]
        if one.kind.reaches_named:
            attributes.append(("reaches", "the addresses a call names"))
        elif one.kind.reaches_people:
            attributes.append(("reaches", self._naming.reaches))
        attributes.append(("can", one.kind.can))
        if one.state is not None:
            attributes.append(("state", one.state))
        if one.suggested:
            attributes.append(("suggested", "yes"))
        is_a = one.kind.is_a
        if one.account == EMAIL_ACCOUNT_KIND:
            is_a = f"{is_a} of {self._naming.reaches}'s"
        return _tag("connection", attributes, is_a)

    def connection_entry(self, one: ConnectionShown) -> str:
        """One connection's entry, as Connections shows it, for a search's result (§3:7)."""
        self._entries.add(one.place)
        return self._entry(one)

    def _connections_joined(self, shown: NewsShown) -> list[str]:
        """Each connection newly shown mid-work, under its ``L`` label (ADR-0364 §3:10).

        The origin of an input taken by a take, a place a task newly suggests, and any
        connection the report named by ``where`` that no entry the exchange showed covers.
        Nothing already sent is re-rendered (ADR-0356 §5:6).
        """
        self._entries.update(shown.connections)
        # Every connection the hub hands now that the exchange has not shown, such as a
        # conversation newly among the recent ones, joins (§3:5, §3:10).
        fresh = [one for one in self._connection_entries() if one.place not in self._entries]
        fresh.extend(
            entry
            for place in list(self._named_places)
            if place not in self._entries
            and place not in {one.place for one in fresh}
            and (entry := self._built_entry(place)) is not None
        )
        lines: list[str] = []
        for one in fresh:
            self._entries.add(one.place)
            lines.append(f"- A connection is now shown: {self._entry(one)}")
        # §3:3: an entry already shown whose state is not what it showed, such as the line
        # reconnected or disconnected, is shown again under its label.
        joined = {one.place for one in fresh}
        held = shown.connection_states
        for one in self._connection_entries():
            if one.place in joined or one.place not in held or held[one.place] == one.state:
                continue
            if self._states.get(one.place, held[one.place]) == one.state:
                continue
            lines.append(f"- A connection now stands otherwise: {self._entry(one)}")
        return lines

    # --- the origin's window (ADR-0353 §2, ADR-0356 §3:2) ---

    def _origin_sections(self) -> tuple[list[str], list[str]]:
        """The place window, as origin knowledge or as origin memory by its kind.

        Read from the medium, it is knowledge, and each item linking to an episode
        carries that episode's ``E`` label. Built from episodes, it is memory, and each
        item that is one exchange with an episode the pass holds is rendered once, as
        that episode's short view.
        """
        items = self._inputs.place.items
        if not self._remembered:
            return [line for item in items for line in self._item(item)], []
        held = {
            record.id: record
            for record in (*self._inputs.episodes, *self._inputs.recalled)
            if isinstance(record, EpisodicMemory)
        }
        lines: list[str] = []
        for item in items:
            record = None if item.episode_id is None else held.get(item.episode_id)
            if record is not None and item.author not in _NOT_AN_EXCHANGE:
                if record.id not in self._rendered:
                    task = (
                        ()
                        if item.task_id is None
                        else (("task", self._book.label(LabelKind.SCHEDULED_TASK, item.task_id)),)
                    )
                    lines.extend(self._episode(record, in_place=None, extra=task))
                continue
            lines.extend(self._item(item))
        return [], lines

    def _item(self, item: PlaceItem, *, withheld: bool = False) -> list[str]:
        """One item of the place window, as a ``message`` tag by who wrote it.

        ``withheld`` withholds its words whatever else holds, its links kept: an older
        history's relayed input (ADR-0358 §9:3).
        """
        if (
            not item.is_input
            and item.people is not None
            and not self._hold(("item", item), BlockKind.MESSAGE, item.people)
        ):
            # An item that came with the input is the input's block; any other, its own,
            # and one below the cut is not shown (ADR-0394 §2:3).
            return []
        attributes = [("from", self._item_writer(item))]
        if item.at is not None:
            attributes.append(("at", self._at(item.at)))
        where = self._where(self._origin)
        if where is not None:
            attributes.append(("where", where))
        if item.episode_id is not None:
            # The episode it links to, only named: by the item's own score (§6:2).
            label = self._book.label(LabelKind.EPISODE, item.episode_id, named=_item_score(item))
            attributes.append(("episode", label))
        if item.task_id is not None:
            # ADR-0350 §9:2: the scheduled task it links to, beside its episode label.
            attributes.append(("task", self._book.label(LabelKind.SCHEDULED_TASK, item.task_id)))
        if item.is_input:
            # The stimulus itself, shown in its own section and pointed at here.
            return [_tag("message", [*attributes, ("shown_in", _IN_THE_STIMULUS)], None)]
        if withheld or item.author is PlaceAuthor.OTHER or self._relayed_item(item):
            # ADR-0356 §3:6: someone else's words, and a relayed input's, are withheld.
            return [_tag("message", [*attributes, ("withheld", "yes")], None)]
        return [_tag("message", attributes, item.text)]

    def _item_kept(self, item: PlaceItem) -> bool:
        """Whether the place window shows ``item``: the input's always, any other if kept."""
        return item.is_input or item.people is None or self._keeps(BlockKind.MESSAGE, item.people)

    def _item_writer(self, item: PlaceItem) -> str:
        """Who wrote a place-window item: by its record (ADR-0353 §3:2, §4).

        The item that is the stimulus names its writer by the stimulus's own parties, an
        unknown sender only where they are unknown (ADR-0375 §4:3); every earlier item by
        its own record, as it was counted when recorded (§4:4).
        """
        trigger = self._inputs.trigger
        if item.is_input and item.author is PlaceAuthor.USER and trigger is not None:
            position = _position(item)
            own = next(
                (
                    one.party
                    for one in self._inputs.input_messages
                    if position is not None and one.position == position
                ),
                None,
            )
            return self._naming.parties(trigger.parties if own is None else (own,))
        return self._naming.author(item.author)

    def _relayed_item(self, item: PlaceItem) -> bool:
        """Whether ``item`` is the person's message of an input its episode marks relayed.

        ADR-0351 §5:7: such an input is outside, and is withheld as a forward is
        (ADR-0307 §9:2); the work's own stimulus is the one exception (ADR-0356 §3:7),
        which the window points at rather than shows.
        """
        return item.author is PlaceAuthor.USER and item.episode_id in self._relayed

    def _knowledge_note(self) -> str:
        """Origin knowledge's note where it renders nothing (ADR-0353 §8:1)."""
        name = _line(_origin_name(self._origin))
        if self._remembered:
            return (
                f"{_NOT_PROVIDED}: {name} gives the system no history of this chat, so what "
                "the system remembers of it is under stimulus origin memory."
            )
        if not all(self._item_kept(item) for item in self._inputs.place.items):
            # ADR-0353 §8:2: where the cut alone may have emptied it, only that nothing
            # is shown.
            return f"{_NOTHING_SHOWN}."
        if self._origin is None or not self._inputs.place.takes_message:
            return f"{_NOTHING_SHOWN}: the origin supplied nothing around this stimulus."
        return f"{_NOTHING_THERE}: the origin holds nothing around this stimulus."

    def _origin_memory_note(self) -> str:
        """Origin memory's note where it renders nothing (ADR-0353 §8:1)."""
        if not self._inputs.episodes_read and not self._remembered:
            return f"{_NOT_HELD}: the system's memory of this origin is not read for this stimulus."
        return f"{_NOTHING_SHOWN}: the system remembers nothing else of this origin to show here."

    def _at_origin(self, record: EpisodicMemory) -> bool:
        processing = record.processing_record
        return (
            self._origin is not None
            and processing is not None
            and processing.trigger.channel == self._origin
        )

    def _window_episodes(self) -> list[EpisodicMemory]:
        """The episode window's frozen episodes, in its order."""
        return [
            record
            for record in self._inputs.episodes
            if record.processing_record is None or not record.processing_record.is_open
        ]

    def _origin_episodes(self) -> list[str]:
        """The episode window's episodes at the origin that origin knowledge does not render.

        An episode the knowledge window shows items of is shown in short-term memory,
        pointing at those items (ADR-0356 §3:2, §9:1); one it shows nothing of, recorded at
        the stimulus's origin, is shown here.
        """
        lines: list[str] = []
        for record in self._window_episodes():
            if record.id in self._rendered or not self._at_origin(record):
                continue
            if not self._remembered and record.id in self._in_place:
                continue
            lines.extend(self._episode(record, in_place=None))
        return lines

    # --- concurrent stimuli (ADR-0349 §5, ADR-0353 §2:5-§2:7, ADR-0356 §3:2) ---

    def _concurrent(self) -> list[str]:
        """Each running activation under its episode's ``E`` label, and how many more.

        An offer open to the work is marked ``offered="yes"`` with what it was understood
        to mean (ADR-0349 §7:19); on a waiting round, each activation the work waits on is
        marked ``waited_on="yes"``, with the decline's reason (§7:26).
        """
        inputs = self._inputs
        offers = {one.activation_id: one for one in inputs.offers}
        waited = {one.activation_id: one for one in inputs.waiting}
        lines: list[str] = []
        done: set[str] = set()
        for entry in inputs.running:
            lines.extend(
                self._running_entry(
                    entry, offers.get(entry.activation_id), waited=entry.activation_id in waited
                )
            )
            # A work kept back is not shown by another of its views either.
            done.add(entry.activation_id)
        for one in inputs.offers:
            if one.activation_id not in done:
                lines.extend(self._offer_lines(one))
                done.add(one.activation_id)
        for shown in inputs.waiting:
            if shown.activation_id in done or not self._hold(
                ("work", shown.activation_id), BlockKind.WORK, _built(shown.built_from)
            ):
                continue
            tag = (
                _withheld_tag(_words_tag(shown.parties), self._naming.parties(shown.parties))
                if shown.input is None
                else _tag(
                    _words_tag(shown.parties),
                    [("from", self._naming.parties(shown.parties))],
                    shown.input,
                )
            )
            lines.extend(
                self._running_container(
                    shown.activation_id,
                    shown.place,
                    None,
                    acted=shown.acted,
                    outside=shown.outside,
                    tags=[tag],
                    offer=None,
                    waited=True,
                )
            )
        if inputs.running_more:
            lines.append(
                f"{inputs.running_more} more are running, older than those above, and are not "
                "shown."
            )
        if lines:
            return lines
        if self._naming.person_id is None and self._sender_unknown():
            # ADR-0375 §6:2: the reason, where it is the sender being unknown.
            return [
                f"{_NOT_HELD}: concurrent stimuli are shown only where the system knows who "
                "sent the stimulus."
            ]
        if self._naming.person_id is None:
            return [
                f"{_NOT_HELD}: concurrent stimuli are shown only for a stimulus that is a person's."
            ]
        return [f"{_NOTHING_SHOWN}: no other stimulus is running that can be shown here."]

    def _running_container(  # noqa: PLR0913 — the activation, where and when, what it did, what it took in, and how this work is tied to it
        self,
        activation_id: str,
        channel: ChannelIdentity,
        arrived_at: datetime | None,
        *,
        acted: bool,
        outside: bool,
        tags: Sequence[str],
        offer: OfferShown | None,
        waited: bool,
    ) -> list[str]:
        """One concurrent stimulus, as a ``stimulus`` container."""
        attributes = [
            ("label", self._book.label(LabelKind.EPISODE, episode_address(activation_id))),
            ("where", self._where(channel) or _origin_name(channel)),
        ]
        if arrived_at is not None:
            attributes.append(("at", self._at(arrived_at)))
        attributes.append(("acted", "yes" if acted else "no"))
        if outside:
            attributes.append(("outside", "yes"))
            self.shown.marked = True
        held = list(tags)
        if offer is not None:
            attributes.append(("offered", "yes"))
            held.append(_tag("understood", [("from", _SYSTEM)], offer.meaning))
        if waited:
            attributes.append(("waited_on", "yes"))
            reasons = [why for older, why in self._inputs.declined if older == activation_id]
            if reasons:
                attributes.append(("declined", reasons[-1]))
        return _container("stimulus", attributes, held)

    def _offer_lines(self, one: OfferShown) -> list[str]:
        """An offer open to this work, as a concurrent stimulus marked offered (§7:19).

        Nothing where its block is kept back (ADR-0394 §2:3).
        """
        if not self._hold_offer(one):
            return []
        self._offers_shown.add(one.activation_id)
        who = self._naming.speaker
        tag = (
            _withheld_tag("said", who)
            if one.input is None
            else _tag("said", [("from", who)], one.input)
        )
        attributes = [
            ("label", self._book.label(LabelKind.EPISODE, episode_address(one.activation_id))),
            ("offered", "yes"),
        ]
        return _container(
            "stimulus",
            attributes,
            [tag, _tag("understood", [("from", _SYSTEM)], one.meaning)],
        )

    def _running_entry(
        self, entry: InProgressEntry, offered: OfferShown | None, *, waited: bool
    ) -> list[str]:
        """One running work, with the offer it makes this work; none where kept back.

        ADR-0394 §2:3: a running work below the cut is not shown, and an offer below it
        is not shown with the work.
        """
        if not self._hold_running(entry):
            return []
        if offered is not None:
            if self._hold_offer(offered):
                self._offers_shown.add(offered.activation_id)
            else:
                offered = None
        tags = [self._entry_input(one) for one in _entry_inputs(entry)]
        return self._running_container(
            entry.activation_id,
            entry.channel,
            entry.arrived_at,
            acted=entry.acted,
            outside=entry.outside,
            tags=tags,
            offer=offered,
            waited=waited,
        )

    def _hold_running(self, entry: InProgressEntry) -> bool:
        """Decide a running work's block; an offer it makes is decided apart."""
        return self._hold(("work", entry.activation_id), BlockKind.WORK, entry)

    def _hold_offer(self, one: OfferShown) -> bool:
        """Decide an offer's block: the offering work's, as reading 3 has it."""
        return self._hold(("offer", one.activation_id), BlockKind.WORK, _built(one.built_from))

    def _entry_input(self, one: EntryInput) -> str:
        """One input of a concurrent stimulus: its brief, or the empty marker (§2:7)."""
        attributes = [("from", self._naming.parties(one.parties))]
        if one.brief is None:
            attributes.append(("withheld", "yes"))
        return _tag(_words_tag(one.parties, relayed=one.relayed), attributes, one.brief)

    # --- always in mind (ADR-0338 §7:2, ADR-0353 §4:5, ADR-0356 §10:5) ---

    def _always_in_mind(self) -> list[str]:
        """Who the person is to the system, their fields, and the slot and suggestions."""
        person = self._inputs.person
        if person is None:
            if self._naming.person_id is None:
                why = _SENDER_UNKNOWN if self._sender_unknown() else _NOT_ONE_PERSONS
                return [
                    f"{_NOT_HELD}: {why}, so nothing kept in mind about a person is read for "
                    "this stimulus."
                ]
            return [f"{_NOT_HELD}: no profile or kept memory is read for this stimulus."]
        who = _line(self._naming.who)
        lines = self._profile_lines(person)
        lines.extend(self._kept_in_mind(person))
        if not person.kept and not person.slot_withheld:
            # ADR-0410 §2:6: never where the voices left a memory of the slot out.
            lines.append(f"- {_upper(who)} keeps nothing in mind for the system yet.")
        if person.left_out:
            memories = "memory" if person.left_out == 1 else "memories"
            lines.append(
                f"- {person.left_out} more {memories} {who} keeps in mind, left out to keep "
                "this short."
            )
        lines.extend(
            f"- {said}"
            for suggestion in person.suggestions
            if (said := self._suggestion(suggestion)) is not None
        )
        # ADR-0353 §8:2: a block whose every line the cut kept back says only that nothing
        # is shown; while the mode counts, the profile's lines always render.
        return lines or [f"{_NOTHING_SHOWN}."]

    def _profile_lines(self, person: PersonBlock) -> list[str]:
        """Who the person is to the system and their fields, from their profile.

        None where the profile's block is below the cut (ADR-0394 §2:3): its fields are
        not read, and nothing is said of them.
        """
        profile = person.profile
        if not self._hold(("profile", person.person_id), BlockKind.PROFILE, profile):
            return []
        name = profile.value(ProfileField.NAME)
        assistant = profile.value(ProfileField.ASSISTANT_NAME)
        who = _line(self._naming.who)
        # ADR-0364 §4:2: who each ``P`` label is.
        label = self._naming.speaker
        # ADR-0410 §2:6: a field the voices left out is said nothing of, and never that it
        # is not set; the rest render as built.
        withheld = person.withheld
        named = bool(name) or ProfileField.NAME in withheld
        if named and assistant:
            serves = (
                f"- {label} is {who}, the one the system serves, and calls it {_line(assistant)}."
            )
        elif named and ProfileField.ASSISTANT_NAME in withheld:
            serves = f"- {label} is {who}, the one the system serves."
        elif named:
            serves = (
                f"- {label} is {who}, the one the system serves, and has not set a name for "
                f"it, so it is called {DEFAULT_ASSISTANT_NAME}."
            )
        elif assistant:
            serves = (
                f"- {label}, {who}, has not set a name, and calls the system {_line(assistant)}."
            )
        elif ProfileField.ASSISTANT_NAME in withheld:
            serves = f"- {label}, {who}, has not set a name."
        else:
            serves = (
                f"- {label}, {who}, has not set a name, nor one for the system, so it is "
                f"called {DEFAULT_ASSISTANT_NAME}."
            )
        address = profile.value(ProfileField.ADDRESS)
        language = profile.value(ProfileField.LANGUAGE)
        lines = [serves]
        if ProfileField.ADDRESS not in withheld:
            lines.append(
                f"- How {who} likes to be addressed: {_line(address)}."
                if address
                else f"- {_upper(who)} has not set how they like to be addressed."
            )
        if ProfileField.LANGUAGE not in withheld:
            lines.append(
                f"- The language {who} writes in: {_line(language)}."
                if language
                else f"- {_upper(who)} has not set the language they write in."
            )
        # ADR-0356 §10:5: the block says that its fields outweigh any memory.
        lines.append(
            f"- These fields are {who}'s current choice, and outweigh any memory stating "
            "another value for them."
        )
        return lines

    def _kept_in_mind(self, person: PersonBlock) -> list[str]:
        """The memories the person keeps in mind, each kept one (ADR-0394 §2:3)."""
        lines: list[str] = []
        for one in person.kept:
            # ADR-0338 §6:1: the slot's budget bounds its wordings, so each is shown whole.
            kept = ("pinned", "yes") if one.pinned else ("preference", "yes")
            shown = self._memory(one.memory, whole=True, extra=(kept,))
            if shown is not None:
                lines.append(f"- {shown}")
        return lines

    def _suggestion(self, one: ShownSuggestion) -> str | None:
        """A pending suggestion, marked as one and never as the person's profile (§7:3).

        ``None`` where its block, or the memory it suggests pinning, is kept back
        (ADR-0394 §2:3).
        """
        if not self._hold(
            ("suggestion", one.id)
            if one.id is not None
            else (
                "suggestion",
                one.recorded_at,
                one.kind,
                one.field,
                one.value,
                None if one.memory is None else one.memory.id,
            ),
            BlockKind.SUGGESTION,
            Recorded.unread() if one.score is None else one.score,
        ):
            return None
        noticed = self._at(one.recorded_at)
        if one.field is not None:
            return (
                f"A suggestion the system noticed on {noticed}, which {_line(self._naming.who)} "
                f"has not taken up: their {one.field.value.replace('_', ' ')} set to "
                f"{_line(one.value or '')!s}."
            )
        if one.memory is not None:
            return self._memory(one.memory, extra=(("suggested", "pin"), ("noticed", noticed)))
        return f"A suggestion the system noticed on {noticed}."

    # --- short-term memory (ADR-0356 §3:2, §9) ---

    def _short_term(self) -> list[str]:
        """The episode window's episodes no other section renders, and the earlier work."""
        lines: list[str] = []
        for record in self._window_episodes():
            if record.id in self._rendered:
                continue
            at_origin = self._at_origin(record)
            linked = record.id in self._in_place and not self._remembered
            if at_origin and not linked:
                # Shown under stimulus origin memory.
                continue
            lines.extend(self._episode(record, in_place=self._place_of(record)))
        for one in self._inputs.earlier_work:
            lines.extend(self._peer_shown(one))
        return lines

    def _short_term_note(self) -> str:
        """Short-term memory's note where it renders nothing (ADR-0353 §8:1)."""
        if not self._inputs.episodes_read:
            return f"{_NOT_HELD}: recent stimuli are not read for a stimulus from this origin."
        return f"{_NOTHING_SHOWN}: no other recent stimulus is shown here."

    def _place_of(self, record: EpisodicMemory) -> _InPlace | None:
        """Which of an episode's texts the knowledge window shows whole, if it shows any."""
        texts = self._in_place.get(record.id)
        if texts is None or self._remembered:
            return None
        trigger = self._inputs.trigger
        into = None if trigger is None else trigger.channel
        if trigger is not None and into is None and isinstance(trigger.target, ChannelIdentity):
            # A message into a conversation names it as its target (ADR-0284 §2:2).
            into = trigger.target
        window = None if into is None else place_of(into)
        messages, delivered = _messages_in_place(record, texts.assistant, window)
        return _InPlace(
            input=bool(texts.user) and _JOINED.join(texts.user) == _input_of(record),
            messages=messages,
            delivered=delivered,
        )

    # --- recalled memories ---

    def _recalled(self) -> list[str]:
        """What both recall runs kept that no other section renders (ADR-0308 §3).

        A found episode is shown as its short view, and a found memory only where its
        source is not outside; the rest reach planning as recall's digest's evidence,
        each marked outside (§3:3, ADR-0306 §5:16).
        """
        inputs = self._inputs
        window = {record.id for record in inputs.episodes}
        person = inputs.person
        kept = frozenset() if person is None else person.memory_ids
        lines: list[str] = []
        left_out = False
        for record in inputs.recalled:
            if record.id in window or record.id in kept or record.id in self._rendered:
                continue
            shown = self._recalled_one(record)
            if shown is None:
                left_out = True
            else:
                lines.extend(shown)
        for one in inputs.evidence:
            if one.result_id is None:
                lines.extend(self._evidence_lines(one))
        if lines:
            return lines
        if inputs.recalled and not left_out:
            # ADR-0353 §8:2: where recall's own keeping held a find back, not everything
            # it found is shown above; only that nothing is shown.
            if inputs.recall_held_back:
                return [f"{_NOTHING_SHOWN}."]
            return [f"{_NOTHING_SHOWN}: everything recall found is already shown above."]
        return [
            f"{_NOTHING_SHOWN}: no memory was recalled for this stimulus that can be shown here."
        ]

    def _recalled_one(self, record: EpisodicMemory | Memory) -> list[str] | None:
        """One record recall found, as the section shows it; ``None`` where kept back.

        An open episode and a memory resting on outside content show nothing, and are
        not kept back (ADR-0394 §2:3).
        """
        if isinstance(record, EpisodicMemory):
            processing = record.processing_record
            if processing is not None and processing.is_open:
                return []
            if not self._hold(record.id, BlockKind.EPISODE, record):
                # Left out, and counted so, before any of its matters takes a label.
                return None
            stories = [
                label
                for story in self._inputs.recalled_stories.get(record.id, ())
                if (label := self._matter_named(story)) is not None
            ]
            extra = (("in_matters", " ".join(stories)),) if stories else ()
            return self._episode(record, in_place=None, extra=extra)
        if record.rests_on_outside_content:
            return []
        tag = self._memory(record)
        return None if tag is None else [tag]

    # --- matters (ADR-0307 §6:1, ADR-0356 §3:2) ---

    def _matters_section(self) -> list[str]:
        """Each story the activation belongs to, and each one understanding cited."""
        given = self._inputs.stories
        if given is None:
            return [f"{_NOT_HELD}: matters are not read for this stimulus."]
        if given.unreadable:
            return [
                f"{_UNREADABLE}: the matters could not be read, so none is shown, though some "
                "may exist."
            ]
        lines: list[str] = []
        for one in given.stories:
            lines.extend(self._story(one))
        for view in given.cited:
            lines.extend(self._short(view))
        if lines:
            return lines
        if given.stories or given.cited:
            # ADR-0353 §8:2: every matter held was kept back by the cut, so only that
            # nothing is shown.
            return [f"{_NOTHING_SHOWN}."]
        return [f"{_NOTHING_SHOWN}: this stimulus belongs to no matter yet, and none was cited."]

    def _matter_named(self, story_id: str) -> str | None:
        """A matter's label where another section names it, as a recalled episode does.

        Where the mode decides, only a matter this request shows, its own record kept
        (ADR-0394 §2:3): one never put in front takes no label.
        """
        if self._deciding is None:
            return self._book.label(LabelKind.STORY, story_id)
        given = self._inputs.stories
        views: tuple[PlanningStory | ShortView, ...] = (
            () if given is None or given.unreadable else (*given.stories, *given.cited)
        )
        if any(one.story_id == story_id and self._header_kept(one.header_score) for one in views):
            return self._book.label(LabelKind.STORY, story_id)
        return None

    def _header_kept(self, score: PeopleSet | None, story_id: str | None = None) -> bool:
        """Whether a matter's own record is kept, decided and not recorded (ADR-0394 §2:3).

        ``None``, a header whose score was not carried, is decided as no one's. With
        ``story_id``, where it renders, a header kept back is counted.
        """
        key = None if story_id is None else ("matter", story_id)
        return self._keeps(BlockKind.MATTER, _scored(score), key=key)

    def _shown_note(self, note: StoryNote) -> bool:
        """Whether ``note`` is one a matter shows, which what is seen of it records."""
        return self._keeps(BlockKind.NOTE, note)

    def _story_whole(self, one: PlanningStory) -> bool:
        """Whether nothing of a matter's view is kept back, so its count of changes shows.

        Always so where the mode counts (ADR-0394 §2:3).
        """
        if self._deciding is None:
            return True
        summary = (
            not one.written
            or one.withheld
            or self._keeps(BlockKind.SUMMARY, _summary(one.summary_score))
        )
        notes = one.notes_withheld or all(
            self._shown_note(note) for note in (*one.notes, *(one.older or ()))
        )
        episodes = all(
            record.id in self._rendered or self._keeps(BlockKind.EPISODE, record)
            for record in (*one.newer, *one.latest)
        )
        inherited = all(self._short_whole(view) for view in one.inherited)
        standing = one.standing is None or (
            self._keeps(BlockKind.STANDING, _built(one.standing_from))
        )
        return summary and notes and episodes and inherited and standing

    def _short_whole(self, view: ShortView) -> bool:
        """Whether nothing of a short view is kept back (ADR-0394 §2:3)."""
        return (
            self._header_kept(view.header_score)
            and (
                not view.written
                or view.withheld
                or self._keeps(BlockKind.SUMMARY, _summary(view.summary_score))
            )
            and (view.notes_withheld or all(self._shown_note(note) for note in view.notes))
            and all(
                record.id in self._rendered or self._keeps(BlockKind.EPISODE, record)
                for record in view.episodes
            )
        )

    def _seen(self, story_id: str, seen: MatterSeen) -> None:
        """Note what a matter was shown as, which the news later compares against."""
        self._matters[story_id] = seen

    def _story(self, one: PlanningStory) -> list[str]:
        """One matter: its summary, what is newer, the tidy-up facts, and where it stands.

        When the summary was last tidied and the count of changes since are shown on every
        pass (§6:3-§6:4). On a pass that may not be shown a note, nothing about the notes
        renders (ADR-0305 §4).
        """
        if not self._header_kept(one.header_score, one.story_id):
            # ADR-0394 §2:3: a matter whose own record is below the cut is not shown.
            return []
        # Where the mode decides, the store's count of changes is shown only where nothing
        # of the matter's view is kept back, since it counts every one (ADR-0394 §2:3).
        whole = self._story_whole(one)
        if (
            one.written
            and not one.withheld
            and not self._hold(
                ("summary", one.story_id, one.summary_version),
                BlockKind.SUMMARY,
                _summary(one.summary_score),
            )
        ):
            # ADR-0304 §4:2, kept by ADR-0394 §5: a summary that may not be shown is
            # withheld, and the view says so.
            one = replace(one, lines=(), outside=False, withheld=True)
        label = self._book.label(LabelKind.STORY, one.story_id, read=one.story_score)
        attributes = [
            ("label", label),
            ("last_tidied", "never" if one.tidied_at is None else self._at(one.tidied_at)),
        ]
        if whole:
            attributes.append(("changes_since", str(one.changes)))
        tags = [self._summary_tag(one.written, one.withheld, one.lines, one.outside)]
        # ADR-0358 §11:2: the summary version it was first shown at.
        self.summaries_shown.setdefault(one.story_id, None if one.withheld else one.summary_version)
        if not one.notes_withheld:
            tags.extend(self._notes_of(one, attributes))
        newer = {record.id for record in one.newer}
        episodes = [
            *(self._episode_text(record, ("since_tidied", "yes")) for record in one.newer),
            *(self._episode_text(record) for record in one.latest if record.id not in newer),
        ]
        tags.extend(one for one in episodes if one is not None)
        for view in one.inherited:
            if inherited := self._short(view, inherited=True):
                tags.append("\n".join(inherited))
        lines = _container("matter", attributes, tags)
        if one.standing is not None and self._hold(
            ("standing", one.story_id), BlockKind.STANDING, _built(one.standing_from)
        ):
            lines.extend(
                self._standing(label, one.standing, named=_view_score(_built(one.standing_from)))
            )
        self._seen(
            one.story_id,
            MatterSeen(
                summary=tuple(line.text for line in one.lines),
                written=one.written,
                notes=frozenset(int(note.note_id) for note in one.notes if self._shown_note(note)),
                merged_into=None if one.standing is None else one.standing.story.merged_into,
                written_at=one.tidied_at,
                version=one.summary_version,
                members=self._inputs.matter_members.get(one.story_id),
            ),
        )
        return lines

    def _notes_of(self, one: PlanningStory, attributes: list[tuple[str, str]]) -> list[str]:
        """A matter's notes, on a pass that may show them, and what its older notes are.

        A tidied story says that a story read lists any older notes its summary came from,
        where a story read is offered, and not on a read's own view, which lists them, a
        page at a time (#2893, #2944).
        """
        tags = [tag for note in one.notes if (tag := self._note(note)) is not None]
        if one.older is None:
            if one.tidied_at is not None and self._reads_stories:
                attributes.append(("older_notes", "read the story to see them by their labels"))
            return tags
        older = [tag for note in one.older if (tag := self._note(note, older=True)) is not None]
        tags.extend(older)
        if one.older and not older:
            # Every older note on the page kept back: the page is not shown (ADR-0394 §2:3).
            return tags
        if one.older_more:
            attributes.append(("more_older", _more_older(one.older_more, one.older_page + 1)))
        elif not one.older:
            attributes.append(("older_notes", _NO_OLDER))
        return tags

    def _summary_tag(
        self,
        written: bool,
        withheld: bool,
        lines: Sequence[StorySummaryLine],
        outside: bool,
    ) -> str:
        """A summary's lines, or why none is shown; a marked one is read outside content."""
        if withheld:
            return _tag("summary", [("from", _SYSTEM), ("withheld", "yes")], None)
        if not written:
            return _tag("summary", [("from", _SYSTEM), ("written", "not yet")], None)
        attributes = [("from", _SYSTEM)]
        if outside:
            attributes.append(("outside", "yes"))
            # ADR-0303 §3:6: a marked summary planning reads is outside content read.
            self.shown.marked = True
        return _tag("summary", attributes, "\n".join(line.text for line in lines))

    def _note(self, note: StoryNote, *, older: bool = False) -> str | None:
        """A matter's note under its label, by who wrote it and its mark, never its text.

        ``None``, with no label taken, where its block is kept back (ADR-0394 §2:3).
        """
        if not self._hold(("note", note.note_id), BlockKind.NOTE, note):
            return None
        writer = self._naming.speaker if note.author is StoryNoteAuthor.OWNER else _SYSTEM
        attributes = [
            ("label", self._book.label(LabelKind.NOTE, str(note.note_id))),
            ("from", writer),
            ("at", self._at(note.written_at)),
        ]
        if note.author is StoryNoteAuthor.TIDY_UP:
            attributes.append(("written_by", "a tidy-up"))
        if older:
            attributes.append(("taken_in", "yes"))
        if note.outside:
            attributes.append(("outside", "yes"))
            self.shown.marked = True
        return _tag("note", attributes, note.text)

    def _short(self, view: ShortView, *, inherited: bool = False) -> list[str]:
        """A story's short view (ADR-0300 §6:2), under the same minimum (ADR-0304 §4).

        Where the mode decides, none where its story's own record is below the cut; a
        summary below it is withheld, as ADR-0304 §4:2 renders one, and each note and
        episode below it is left out (ADR-0394 §2:3).
        """
        if not self._header_kept(view.header_score, view.story_id):
            return []
        if (
            view.written
            and not view.withheld
            and not self._hold(
                ("summary", view.story_id, view.summary_version),
                BlockKind.SUMMARY,
                _summary(view.summary_score),
            )
        ):
            view = replace(view, lines=(), outside=False, withheld=True)
        attributes = [
            ("label", self._book.label(LabelKind.STORY, view.story_id, read=view.story_score))
        ]
        if inherited:
            attributes.append(("inherited", "yes"))
        tags = [self._summary_tag(view.written, view.withheld, view.lines, view.outside)]
        self.summaries_shown.setdefault(
            view.story_id, None if view.withheld else view.summary_version
        )
        if not view.notes_withheld:
            tags.extend(tag for note in view.notes if (tag := self._note(note)) is not None)
        tags.extend(
            tag for record in view.episodes if (tag := self._episode_text(record)) is not None
        )
        # A short view shows its newest notes alone; the store's read beside the briefing,
        # where there is one, holds every pending note, so a note moved in is told too.
        state = self._inputs.matters_now.get(view.story_id)
        shown = frozenset(int(note.note_id) for note in view.notes if self._shown_note(note))
        self._matters.setdefault(
            view.story_id,
            MatterSeen(
                summary=tuple(line.text for line in view.lines),
                written=view.written,
                notes=shown
                if state is None
                else shown
                | frozenset(
                    int(note.note_id) for note in state.pending_notes if self._shown_note(note)
                ),
                version=view.summary_version,
                members=self._inputs.matter_members.get(view.story_id),
                notes_as="newest" if state is None else "all",
            ),
        )
        return _container("matter", attributes, tags)

    def _standing(self, label: str, standing: StoryStanding, *, named: Score) -> list[str]:
        """Where a matter stands (ADR-0300 §8:1), each episode by its label, as lines.

        Each story and episode it names is only named, so by ``named``, the score of the
        standing it is built from (ADR-0417 §6:2; the coordinator's ruling S2).
        """
        merged = standing.story.merged_into
        if merged is not None:
            into = self._book.label(LabelKind.STORY, merged, named=named)
            return [f"- {label} was merged into {into}."]
        done = [
            f"{self._standing_episode(effect.activation_id, named)} "
            f"({_EFFECT_TEXT[effect.state]}, {self._at(effect.at)})"
            for effect in standing.done
        ]
        lines = [f"- What was done in {label}: {'; '.join(done) if done else _NOTHING_DONE}."]
        moments: list[str] = []
        for moment in standing.recent:
            attributes = [
                ("from", _SYSTEM),
                (
                    "episode",
                    self._standing_episode(moment.activation_id, named),
                ),
                ("at", self._at(moment.occurred_at)),
            ]
            if moment.outside:
                attributes.append(("outside", "yes"))
                self.shown.marked = True
            moments.append(_tag("latest", attributes, moment.meaning))
        if moments:
            lines.append(f"- {label}'s timeline, newest first:")
            lines.extend(f"  {one}" for one in moments)
        earlier = standing.earlier
        if earlier is not None:
            lines.append(
                f"- {label} has {earlier.episodes} earlier episodes, from "
                f"{self._at(earlier.first_at)} to {self._at(earlier.last_at)}."
            )
        for related in standing.related:
            members = "member" if related.member_count == 1 else "members"
            lines.append(
                f"- {label} is {_RELATION_TEXT[related.relation]} "
                f"{self._book.label(LabelKind.STORY, related.story_id, named=named)}, with "
                f"{related.member_count} {members}."
            )
        return lines

    def _standing_episode(self, activation_id: str, named: Score) -> str:
        """An episode a standing names, by its label, only named (ruling S2)."""
        return self._book.label(LabelKind.EPISODE, episode_address(activation_id), named=named)

    # --- an episode's short view (ADR-0356 §9) ---

    def _episode_text(self, record: EpisodicMemory, *extra: tuple[str, str]) -> str | None:
        """An episode inside a container: its short view, or a pointer where shown already.

        ``None`` where its block is kept back (ADR-0394 §2:3).
        """
        if record.id in self._rendered:
            label = self._book.label(LabelKind.EPISODE, record.id, read=record.score)
            return _tag("episode", [("label", label), *extra, ("shown", "above")], None)
        lines = self._episode(record, in_place=None, extra=extra)
        return "\n".join(lines) if lines else None

    def _episode(
        self,
        record: EpisodicMemory,
        *,
        in_place: _InPlace | None,
        extra: Sequence[tuple[str, str]] = (),
    ) -> list[str]:
        """Another episode, shown through its short view, under its ``E`` label (§9:1).

        Rendered from its projection alone, under the reader's audience (§9:5).
        """
        if not self._hold(record.id, BlockKind.EPISODE, record):
            # ADR-0394 §2:3: an episode is one record with one score, kept or left out whole.
            return []
        label = self._book.label(LabelKind.EPISODE, record.id, read=record.score)
        self._rendered.add(record.id)
        projection = project_episode(
            record,
            excerpt_chars=self._excerpt_chars,
            owner_records=self._inputs.owner_records,
        )
        lines, marked = short_view(
            projection,
            label,
            naming=self._naming,
            at=self._at,
            place=self._book.held,
            where=self._where,
            notes_bound=self._notes_bound,
            in_place=in_place,
            extra=extra,
        )
        if marked:
            self.shown.marked = True
        return lines

    # --- earlier work (ADR-0349 §7:10, §7:27) ---

    def _peer_shown(self, one: PeerShown) -> list[str]:
        """One activation's finished work, rendered and noted as shown; none kept back."""
        if not self._hold(("work", one.activation_id), BlockKind.WORK, _built(one.built_from)):
            return []
        lines = self._peer(one)
        self._peers_rendered[one.activation_id] = "\n".join(lines)
        return lines

    def _peer(self, one: PeerShown) -> list[str]:
        """Another activation's own work, read through the peer view (§6:7-§6:10).

        Shown as an ``episode`` container, as a short view is: what it took in, what it
        was understood to mean, read as provisional, its notes, its evidence, what it did
        and how it stands.
        """
        # The activation, only named: by the view it is shown through (§6:2; ruling S2).
        label = self._book.label(
            LabelKind.EPISODE,
            episode_address(one.activation_id),
            named=_view_score(_built(one.built_from)),
        )
        attributes = [("label", label)]
        if one.stopped is not None:
            attributes.append(("stopped_by_this_call", "yes" if one.stopped else "no"))
        if one.answered is not None:
            attributes.append(("answer", one.answered))
            why = one.not_as_asked
            tags: list[str] = []
            if why is not None and why in _SHOWN_WITH_RESULT:
                attributes.append(("because", answer_fact(why, offering=label)))
                if one.meaning is not None:
                    tags.append(_tag("understood", [("from", _SYSTEM)], one.meaning))
            return _container("episode", attributes, tags)
        attributes.append(("status", "ended" if one.ended else "running"))
        view = one.view
        tags = []
        if view is None:
            attributes.append(("work", _PEER_UNREAD))
        else:
            if view.derived_from_external:
                attributes.append(("outside", "yes"))
                self.shown.marked = True
            tags = self._peer_work(view)
        return _container("episode", attributes, tags)

    def _peer_work(self, view: PeerView) -> list[str]:
        """What a peer view shows of an activation's own work (§6:9), as tags."""
        tags: list[str] = []
        word = _words_tag(view.parties, relayed=view.relayed)
        writer = self._naming.parties(view.parties)
        if view.input is not None:
            tags.append(
                "\n".join(_container("input", [], [_projected_tag(word, writer, view.input)]))
            )
            tags.extend(
                "\n".join(_container("took_in", [], [_projected_tag(word, writer, text)]))
                for text in view.joined
            )
        else:
            tags.append("\n".join(_container("input", [], [_withheld_tag(word, writer)])))
        if view.meaning is not None:
            tags.append(
                _tag("understood", [("from", _SYSTEM), ("provisional", "yes")], view.meaning)
            )
        for notes in view.notes:
            attributes = [("from", _SYSTEM)]
            if notes.marked:
                attributes.append(("outside", "yes"))
                self.shown.marked = True
            tags.append(_projected_tag("notes", _SYSTEM, notes.notes, attributes))
        for evidence in view.evidence:
            tags.append(
                _projected_tag(
                    "evidence", _SYSTEM, evidence.text, [("from", _SYSTEM), ("outside", "yes")]
                )
            )
            self.shown.marked = True
        tags.extend(_tag("did", [("from", _SYSTEM)], _effect_text(effect)) for effect in view.did)
        if not view.did:
            tags.append(_tag("did", [("from", _SYSTEM)], _NOTHING_DONE))
        return tags

    def _set_up(self, left: StillLive, *, named: Score | None = None) -> object:
        """What a stopped activation set up that is still live (ADR-0352 §3:1-§3:6).

        Each task as the Task Scheduler's calls show one, under its ``T`` label, and each
        activation as the list pull's running part shows one, under its ``E`` label, or,
        pushed and not yet admitted, under its task's label as starting; each part says
        how many more there are past the listing bound.
        """
        if not left.read:
            return _SET_UP_UNREAD
        if left.nothing:
            return _NOTHING_SET_UP
        shown: dict[str, object] = {
            "scheduled": [self._task(one, named=named) for one in left.tasks] or _NONE_FOUND
        }
        if left.more_tasks:
            shown["more_scheduled_not_shown"] = left.more_tasks
        shown["running"] = [
            {
                "scheduled_task": self._book.label(LabelKind.SCHEDULED_TASK, one.task_id),
                "status": _STARTING,
            }
            if isinstance(one, StartingEntry)
            else self._running(one, named=named)
            for one in left.activations
        ] or _NONE_FOUND
        if left.more_activations:
            shown["more_running_not_shown"] = left.more_activations
        return shown

    # --- a remembered fact ---

    def _memory(
        self, record: Memory, *, whole: bool = False, extra: Sequence[tuple[str, str]] = ()
    ) -> str | None:
        """A memory not resting on outside content, as a ``memory`` tag under its label.

        ``None``, with no label taken, where its block is kept back (ADR-0394 §2:3).

        ADR-0328 §15:5's label, as attributes: its kind by its band, its standing, its age,
        its evidence where its standing is inference, its reading certainty where that is
        not ``sure``, its track record where it has one, and each unresolved open question
        on it (ADR-0329 §6:6); ADR-0345 §12:3-§12:4's holders, and a memory of what the
        system said, said so.
        """
        if not self._hold(record.id, BlockKind.MEMORY, record):
            return None
        who = self._naming.who
        label = self._book.label(LabelKind.MEMORY, record.id, read=record.score)
        self._memories.add(record.id)
        said = MemoryMark.ASSISTANT_STATEMENT in record.marks
        if said:
            kind = f"what the system itself said, never what {who} said or a source reported"
        else:
            kind = {
                BeliefBand.ASSERTED: f"something {who} said",
                BeliefBand.DERIVED: "something the system worked out",
                BeliefBand.ATTESTED: f"something from a source, never something {who} said",
            }[record.band]
        attributes = [("label", label), ("from", _SYSTEM), *extra, ("kind", kind)]
        if not said:
            attributes.append(("standing", _STANDING_TEXT[record.standing]))
        attributes.extend(
            [
                ("learned", self._at_or_unknown(record.learned)),
                ("as_of", self._at_or_unknown(record.as_of(self._now))),
            ]
        )
        attributes.extend(self._memory_judged(record))
        attributes.extend(self._memory_holders(record, said=said))
        fact = record.content
        bound = len(fact) if whole else self._excerpt_chars
        if len(fact) > bound:
            fact = f"{fact[:bound]}…"
            attributes.append(("cut", "yes"))
        return _tag("memory", attributes, fact)

    def _memory_judged(self, record: Memory) -> list[tuple[str, str]]:
        """What a memory's record says of how far it is to be trusted, as attributes.

        ADR-0328 §15:5: its evidence where its standing is inference, its reading certainty
        where that is not ``sure``, its track record where it has one, and each unresolved
        open question on it (ADR-0329 §6:6).
        """
        attributes: list[tuple[str, str]] = []
        if record.standing is MemoryStanding.INFERENCE:
            evidence = record.evidence_summary
            attributes.append(
                (
                    "evidence",
                    f"{evidence.supporting} for, {evidence.against} against, over "
                    f"{evidence.episodes} episodes, latest {self._at_or_unknown(evidence.latest)}",
                )
            )
        certainty = record.reading_certainty
        if certainty is not ReadingCertainty.SURE:
            attributes.append(
                ("reading_certainty", _NOT_JUDGED if certainty is None else str(certainty))
            )
        track = record.track_summary
        if track.relied_on:
            attributes.append(
                (
                    "track_record",
                    f"relied on {track.relied_on}, held up {track.held_up}, let down "
                    f"{track.let_down}",
                )
            )
        questions = [one.asks for one in record.open_questions if not one.resolved]
        if questions:
            attributes.append(("open_questions", "; ".join(questions)))
        return attributes

    def _memory_holders(self, record: Memory, *, said: bool) -> list[tuple[str, str]]:
        """ADR-0345 §12:3-§12:4's part of a memory's label, as attributes.

        Its holders wherever they are not the person alone, the holders of its counted
        ``against`` supports where it has any, and its validity end where it lies in the
        future. A memory of what the system said cites where and when, and who kept it.
        """
        attributes: list[tuple[str, str]] = []
        holders = record.holders
        if said:
            cited = [
                f"{self._book.held(LabelKind.EPISODE, one.episode) or _SAID_ELSEWHERE} at "
                f"{self._at_or_unknown(one.when)}"
                for one in statement_citations(record)
            ]
            if cited:
                attributes.append(("said_in", "; ".join(cited)))
            kept = [one for one in holders if one.kind is HolderKind.PERSON]
            if kept:
                attributes.append(
                    ("kept_by", ", ".join(_holder_text(one, self._naming) for one in kept))
                )
        elif holders and holders != (SupportHolder.person(OWNER_PERSON_ID),):
            attributes.append(
                ("held_by", ", ".join(_holder_text(one, self._naming) for one in holders))
            )
        disputed = record.against_holders
        if disputed:
            attributes.append(
                ("disputed_by", ", ".join(_holder_text(one, self._naming) for one in disputed))
            )
        end = record.validity.valid_until
        if end is not None and end > self._now:
            attributes.append(("holds_until", self._at(end)))
        return attributes

    # --- digested evidence ---

    def _evidence_lines(self, one: DigestedEvidence) -> list[str]:
        """One digest's evidence, each item an ``evidence`` tag marked outside (ADR-0308 §5).

        A result the floor kept back whole, so that no digest ran, is one line saying only
        that nothing is shown (ADR-0353 §8:2), never that its digest failed.
        """
        if self._floor_kept_back(one):
            return [f"- {_NOTHING_SHOWN}."]
        # Reading 1: a digest's people are the meet of what it read; a result's digest is
        # of what a fetch returned (ADR-0394 §2:4), recall's of what recall kept. Its say
        # and level are the voices of what it read (ADR-0407 §4:4): a page's anyone's, the
        # hub's records their own; a digest that failed shows no finding, only code's
        # notice, which adds no one and lowers nothing.
        read = _built(one.built_from)
        if not self._hold(
            ("evidence", one),
            BlockKind.EVIDENCE,
            Findings(read) if one.answered else Recorded(people=people_of(read), said=NOTHING),
            fetched=one.result_id is not None,
        ):
            # ADR-0394 §2:3: evidence below the cut is not shown.
            return []
        source = (
            _RECALL_DIGEST
            if one.result_id is None
            else self._book.label(LabelKind.RESULT, one.result_id)
        )
        if not one.answered:
            return [f"- A digest of {source} {_DIGEST_FAILED}."]
        # ADR-0308 §5:4: a digest that answered, with or without items, is read.
        self.shown.marked = True
        looking = "" if one.question is None else f", looking for {_line(one.question)}"
        if not one.items:
            return [f"- A digest of {source}{looking}: {_NOTHING_ANSWERED}."]
        lines = [f"- What a digest read of {source}{looking}, resting on outside content:"]
        for item in one.items:
            if item.source_kind is LabelKind.MEMORY:
                # ADR-0359 §3:1: re-read before each report, so its forgetting is news.
                self._memories.add(item.source_id)
            attributes = [
                ("from", _SYSTEM),
                ("source", self._book.label(item.source_kind, item.source_id)),
                ("outside", "yes"),
            ]
            lines.append("  " + _tag("evidence", attributes, item.text))
        return lines

    def _evidence(self, one: DigestedEvidence) -> str:
        """One digest, as text, for a result (ADR-0308 §5).

        For a result the floor kept back whole, as the result itself is shown where it is
        (ADR-0353 §8:2): "Where withholding alone may have emptied a section, its note
        says only that nothing is shown, which stays true."
        """
        if self._floor_kept_back(one):
            return _NOTHING_SHOWN
        return "\n".join(self._evidence_lines(one))

    def _floor_kept_back(self, one: DigestedEvidence) -> bool:
        """Whether ``one`` is a result a work with no sender's floor kept back whole.

        A result digested as its tool returned it is read as the raw result of the
        capability of the call that first brought it (ADR-0394 §2:1, reading 5): where the
        floor keeps that back (§2:4), no digest call is made and planning is handed one
        that did not answer, built from nothing. Decided here as the digest decided it, so
        a digest that failed is never taken for one: a result whose call is not among the
        outcomes, and one built from records, whose digest reads each record by its own
        people, are not decided so, and keep the words a failed digest takes. Never so
        where the mode counts or the work has a sender.
        """
        keeping = self._deciding
        if (
            keeping is None
            or keeping.fetch_floor is None
            or one.result_id is None
            or one.answered
            or one.built_from is None
            or one.built_from.parts
        ):
            return False
        ran = next(
            (
                outcome.ran
                for outcome in self._inputs.outcomes
                if outcome.result_id == one.result_id
            ),
            None,
        )
        return (
            ran is not None
            and RAW_RESULT_CLASS.get(ran) is not ResultClass.BUILT_FROM_RECORDS
            and not keeping.keeps_source(BlockKind.RESULT, RawResult(ran), fetched=True)
        )

    # --- the report (ADR-0356 §5:3-§5:6) ---

    def report(self, work: PlanningWork) -> tuple[RoundReport, NewsShown]:
        """The system's turn after the work's last round: its results, then the news.

        ADR-0356 §5:3-§5:6. One result for each call of that round, in its order and
        under its id: code's rendering of what came of it, a digested result as its
        digest's evidence, marked outside, and a result planning may name under its R
        label. Then what the inputs hold that the exchange has not shown: each offer
        newly open and each that closed, the finished work newly read of an activation
        this work took over or waited on, a stimulus taken in, with its meaning, any
        evidence not yet shown, each matter shown that has changed since, and each
        memory shown that the store no longer holds (the owner's ruling on #3536); or that
        nothing has changed.

        Returns:
            The report, and what the exchange has shown once it is sent.
        """
        inputs = self._inputs
        shown = work.shown
        self._memories.update(shown.memories)
        self._matters.update(shown.matters)
        outcomes = {
            outcome.call_id: outcome
            for outcome in inputs.outcomes
            if outcome.round_id == work.round_id
        }
        fresh = list(enumerate(inputs.evidence))[shown.evidence :]
        digests = _digests_by_call(work.response.calls, outcomes, fresh)
        reported = {at for held in digests.values() for at, _ in held}
        results: list[CallResult] = []
        # A call's result is what a fetch returned (ADR-0394 §2:4): each block it shows is
        # recorded as fetched.
        self._fetching = True
        for call in work.response.calls:
            outcome = outcomes.get(call.call_id)
            result, shown_as = self._call(call, outcome)
            if outcome is not None and outcome.digested and outcome.result_id is not None:
                # §5:4: a result resting on outside content is its digest's evidence.
                read = digests.get(call.call_id, [])
                result["evidence"] = [self._evidence(one) for _, one in read] or _NOT_YET_READ
            results.append(
                CallResult(
                    call_id=call.call_id,
                    text=json.dumps(result, ensure_ascii=False, sort_keys=False),
                    outcome=shown_as,
                )
            )
        self._fetching = False
        started = self._stories_started(work, outcomes, results, shown.stories)
        news = self._news(shown, [one for at, one in fresh if at not in reported], work.round_id)
        if inputs.message_held is not None:
            # ADR-0412 §5:3: the round's own message the check of a send held comes back.
            news.insert(0, f"- Your last message was not sent: {inputs.message_held}.")
        self._name_running()
        profile, withheld = self._profile_now(shown, work.round_id)
        return (
            RoundReport(
                results=tuple(results),
                news="\n".join(
                    [self._now_line(), *([NEWS_OPENING, *news] if news else [NOTHING_NEW])]
                ),
            ),
            NewsShown(
                # ADR-0394 §2:3: what the exchange has shown, each record kept.
                offers=frozenset(
                    one.activation_id
                    for one in inputs.offers
                    if one.activation_id in shown.offers or one.activation_id in self._offers_shown
                ),
                earlier_work={**shown.earlier_work, **self._peers_rendered},
                understanding=(
                    shown.understanding
                    if inputs.understanding is None
                    else inputs.understanding.version
                ),
                items=shown.items
                | frozenset(item for item in inputs.place.items if self._item_kept(item)),
                evidence=len(inputs.evidence),
                stories=shown.stories | started,
                memories=frozenset(self._memories),
                matters=dict(self._matters),
                running=(shown.running - frozenset(inputs.ended)) | self._running_shown(),
                connections=shown.connections | frozenset(self._entries),
                connection_states={**shown.connection_states, **self._states},
                kept=self._kept_now(shown),
                profile=profile,
                zone=shown.zone,
                joined=max(shown.joined, len(inputs.joined)),
                withheld=withheld,
            ),
        )

    def _profile_now(
        self, shown: NewsShown, round_id: str
    ) -> tuple[tuple[tuple[str, str | None], ...], frozenset[str]]:
        """The fields the exchange has shown once this report is sent, and those withheld.

        As shown before where nothing is re-read or the profile re-read is below the cut.
        Otherwise each field the re-read puts in front takes its value now; a field the
        voices leave out now keeps what this report's results set it to, where a call of
        the round set it, or else what was last shown of it (ADR-0410 §2:4, ADR-0360
        §4:5); and one never shown stays withheld until it is.
        """
        now = self._inputs.person_now
        if now is None or not self._keeps(BlockKind.PROFILE, now.profile):
            return shown.profile, shown.withheld
        held = dict(shown.profile)
        _, _, own_fields = self._chosen_here(round_id)
        # The results beside this report carry what the round's own calls set.
        own = {
            name: value
            for name, value in own_fields.items()
            if name in held or name in shown.withheld
        }
        fields = dict(_profile_of(now.profile, now.withheld))
        withheld = (
            (shown.withheld | {one.value for one in now.withheld}) - fields.keys() - own.keys()
        )
        return tuple({**held, **own, **fields}.items()), frozenset(withheld)

    def _now_line(self) -> str:
        """When the report was made, as the situation writes now (ADR-0360)."""
        local = self._now.astimezone(self._zone)
        return f"Now: {_long_day(local)}, {_clock(local)}."

    def _kept_now(self, shown: NewsShown) -> frozenset[str]:
        """The memories the exchange has shown pinned once this report is sent."""
        person = self._inputs.person_now
        if person is None:
            return shown.kept
        return (shown.kept & person.pins_reach) | {
            one.id for one in person.pinned if self._keeps(BlockKind.MEMORY, one)
        }

    def _name_running(self) -> None:
        """Nothing is left to name: running work is cited by a label already held."""

    def _stories_started(
        self,
        work: PlanningWork,
        outcomes: Mapping[str, CallOutcome],
        results: list[CallResult],
        shown: frozenset[str],
    ) -> frozenset[str]:
        """The stories the round's story calls brought the activation into, in their result.

        What came of a story call that started or linked the activation into a story is
        that story, which a later round names by its S label (ADR-0356 §5:4, ADR-0307
        §5:1): each story the inputs now hold that the exchange never showed is rendered,
        as the story views are, in the result of the round's first story call done.

        Returns:
            The stories rendered, by id; none where no story call was done.
        """
        fresh = [one for one in self._stories_held() if one.story_id not in shown]
        if not fresh:
            return frozenset()
        for at, call in enumerate(work.response.calls):
            outcome = outcomes.get(call.call_id)
            if (
                call.name in STORY_CALL_CAPABILITIES
                and outcome is not None
                and outcome.kind is CallOutcomeKind.DONE
            ):
                # ADR-0394 §2:3: a matter whose own record is kept back is not shown.
                views = {one.story_id: "\n".join(self._story(one)) for one in fresh}
                shown_now = {story_id: view for story_id, view in views.items() if view}
                if not shown_now:
                    return frozenset()
                result = json.loads(results[at].text)
                result["matters"] = list(shown_now.values())
                results[at] = CallResult(
                    call_id=call.call_id,
                    text=json.dumps(result, ensure_ascii=False),
                    outcome=results[at].outcome,
                )
                return frozenset(shown_now)
        return frozenset()

    def _joined_senders(self, shown: NewsShown) -> list[str]:
        """The sender line of each input taken in since the exchange last showed one.

        ADR-0375 §2:2: by what it came, how strong a sign that is, and whom the system
        counts it as, in the round that first reports it, as the briefing's situation
        says of the inputs it showed (§5).
        """
        fresh = self._inputs.joined[shown.joined :]
        if not fresh:
            return []
        for index, one in enumerate(fresh, start=shown.joined + 1):
            self._hold(("input", index), BlockKind.INPUT, one)
        held = [
            SentInput(
                channel_type=one.channel.channel_type,
                senders=one.senders,
                messages=one.messages,
                parties=_known_parties(one.messages),
                score=one.score,
                reads=self._inputs.sender_reads.of_joined(one),
            )
            for one in fresh
        ]
        return [
            sender_line(
                held,
                named=lambda person: _line(self._naming.in_words(person)),
                origin=_line(_origin_name(fresh[0].channel)),
                taken_in=True,
            )
        ]

    def _news(
        self, shown: NewsShown, evidence: Sequence[DigestedEvidence], round_id: str
    ) -> list[str]:
        """What the work's inputs hold that the exchange has not yet shown (§5:5-§5:6).

        ``round_id`` is the round whose calls' results this report carries.
        """
        inputs = self._inputs
        news: list[str] = []
        for one in inputs.offers:
            if one.activation_id not in shown.offers:
                news.extend(self._offer_lines(one))
        open_now = {one.activation_id for one in inputs.offers}
        for closed in sorted(shown.offers - open_now):
            label = self._book.label(LabelKind.EPISODE, episode_address(closed))
            news.append(f"- The offer of {label} is no longer open.")
        news.extend(self._earlier_work_news(shown))
        understanding = inputs.understanding
        understood_at: int | None = None
        if understanding is not None and understanding.version != shown.understanding:
            # A stimulus taken in, with its meaning (ADR-0332 §3:12).
            news.append("- A stimulus was taken in, and understood again:")
            if self._deciding is None:
                news.extend(self._understood_lines(understanding))
            else:
                # Where the mode decides, it cites only what is shown (ADR-0394 §2:3), so
                # it is rendered once every other kind of news is, in this place.
                understood_at = len(news)
        news.extend(self._joined_senders(shown))
        for item in inputs.place.items:
            if item not in shown.items:
                news.extend(self._item(replace(item, is_input=False)))
        for digest in evidence:
            news.extend(self._evidence_lines(digest))
        news.extend(self.tickets_news())
        # ADR-0364 §3:5, §3:10: the connections joined are read after every other kind of
        # news, since any of them may name one by ``where``, and shown before them.
        rest = [
            *self._matters_changed(),
            *self._forgotten(shown),
            *self._works_changed(shown),
            *self._always_changed(shown, round_id),
        ]
        if understood_at is not None and understanding is not None:
            news[understood_at:understood_at] = self._understood_lines(understanding)
        news.extend(self._connections_joined(shown))
        news.extend(rest)
        # ADR-0412 §4:6: each place it may no longer write into, after every label is minted.
        news.extend(self._not_covered())
        return news

    def _not_covered(self) -> list[str]:
        """One line for each place the work's privacy no longer covers (ADR-0412 §4:6).

        Code's own words, carrying no voice, the place by its ``L`` label where it holds one.
        """
        return [
            f"- Not everyone in {self._place_named(place)} may see what this work has read."
            for place in self._inputs.not_covered
        ]

    def _earlier_work_news(self, shown: NewsShown) -> list[str]:
        """Each finished work whose view is not what the exchange showed of it (§5:5)."""
        news: list[str] = []
        for peer in self._inputs.earlier_work:
            if not self._keeps(
                BlockKind.WORK, _built(peer.built_from), key=("work", peer.activation_id)
            ):
                # ADR-0394 §2:3: a finished work below the cut is not read, nor labelled.
                continue
            lines = self._peer(peer)
            rendered = "\n".join(lines)
            if shown.earlier_work.get(peer.activation_id) != rendered:
                self._hold(("work", peer.activation_id), BlockKind.WORK, _built(peer.built_from))
                news.append("- Finished work newly read:")
                news.extend(lines)
            self._peers_rendered[peer.activation_id] = rendered
        return news

    def _works_changed(self, shown: NewsShown) -> list[str]:
        """Other works newly running, and works shown running that have ended (ADR-0360 §3).

        By the concurrent stimuli section's own selection: each it would now enter that the
        exchange has not shown, newest first, as the section renders an entry, with its
        latest meaning as the peer view renders it, and how many more started (§3:1,
        §3:3); and each the exchange showed there that has ended, as short-term memory
        shows an episode, its input pointing at where the exchange showed it (§3:2). One
        another kind of news names in this report, or this work's own stop ended, is not
        named again (§3:4).
        """
        inputs = self._inputs
        # Named by another view the exchange shows: an offer or a finished work, each
        # kept by the cut where the mode decides (ADR-0394 §2:3).
        named = {
            one.activation_id
            for one in inputs.offers
            if one.activation_id in shown.offers or one.activation_id in self._offers_shown
        } | {
            one.activation_id
            for one in inputs.earlier_work
            if one.activation_id in self._peers_rendered
        }
        named |= self._stopped_here()
        lines: list[str] = []
        started = [
            entry
            for entry in inputs.running
            if entry.activation_id not in shown.running and entry.activation_id not in named
        ]
        told = False
        for entry in started:
            if not self._hold(("work", entry.activation_id), BlockKind.WORK, entry):
                # ADR-0394 §2:3: a work below the cut is not shown starting.
                continue
            told = True
            tags = [self._entry_input(one) for one in _entry_inputs(entry)]
            meaning = inputs.meanings.get(entry.activation_id)
            if meaning is not None:
                tags.append(
                    _tag("understood", [("from", _SYSTEM), ("provisional", "yes")], meaning)
                )
            lines.append("- Being worked on separately:")
            lines.extend(
                self._running_container(
                    entry.activation_id,
                    entry.channel,
                    entry.arrived_at,
                    acted=entry.acted,
                    outside=entry.outside,
                    tags=tags,
                    offer=None,
                    waited=False,
                )
            )
        if told and inputs.running_more:
            lines.append(
                f"- {inputs.running_more} more are running, older than those, and are not shown."
            )
        for activation_id, record in sorted(inputs.ended.items()):
            if activation_id not in shown.running or activation_id in named:
                continue
            label = self._book.label(LabelKind.EPISODE, episode_address(activation_id))
            if record is None:
                lines.append(f"- {label} has ended.")
                continue
            lines.append(f"- {label} has ended:")
            lines.extend(
                self._episode(record, in_place=_InPlace(input=True, section=_IN_CONCURRENT))
            )
        return lines

    def _stopped_here(self) -> set[str]:
        """The activations this work's own stop calls stopped, whose result reported them."""
        return {
            outcome.peer.activation_id
            for outcome in self._inputs.outcomes
            if outcome.peer is not None and outcome.peer.stopped
        }

    def _always_changed(self, shown: NewsShown, round_id: str) -> list[str]:
        """What the person newly chose to keep in mind (ADR-0360 §4).

        Each memory the slot would now show pinned that the exchange has not shown pinned,
        as always in mind renders a pinned memory; each one shown pinned that no pin now
        reaches, a pin the budget leaves out still reaching it, as no
        longer pinned; and each field changed, with its new value, or as not set; the time
        zone saying that this work's times stay in the zone its briefing named. A pin or a
        field this work's own call changed comes back in that call's result, and is not
        named again (§4:5): the result beside the news carries it, so it joins what the
        exchange has shown, and any later change, one undoing it among them, is news
        (§4:1).
        """
        person = self._inputs.person_now
        if person is None:
            return []
        who = _line(self._naming.who)
        # The changes the results beside the news carry are the exchange's already, so
        # they join what it has shown, and a later change, even one undoing them, is news.
        own_pinned, own_unpinned, own_fields = self._chosen_here(round_id)
        lines: list[str] = []
        before = dict(shown.profile)
        # ADR-0410 §2:4: a field the voices left out of what was shown is news once they
        # put it in front, with its value or as not set; one the work's own call set is in
        # its result.
        withheld = shown.withheld - before.keys()
        before.update(
            (name, value)
            for name, value in own_fields.items()
            if name in before or name in withheld
        )
        kept = (shown.kept | own_pinned) - own_unpinned
        changed = [
            (name, value)
            for name, value in _profile_of(person.profile, person.withheld)
            if (name in before and before[name] != value)
            or (name not in before and name in withheld)
        ]
        if changed and not self._hold(("profile", "now"), BlockKind.PROFILE, person.profile):
            # ADR-0394 §2:3: a profile below the cut is not read, nor its changes.
            changed = []
        for name, value in changed:
            said = name.replace("_", " ")
            if name == ProfileField.TIME_ZONE.value:
                zone = _line(shown.zone or self._zone.key)
                set_to = f"is now {_line(value)}" if value else "is no longer set"
                lines.append(
                    f"- {_upper(who)}'s time zone {set_to}; this work's times stay in {zone}."
                )
                continue
            lines.append(
                f"- {_upper(who)}'s {said} is now {_line(value)}."
                if value
                else f"- {_upper(who)}'s {said} is no longer set."
            )
        now = person.pins_reach
        for memory in person.pinned:
            if memory.id in kept:
                continue
            pinned = self._memory(memory, whole=True, extra=(("pinned", "yes"),))
            if pinned is not None:
                lines.append(f"- Now pinned: {pinned}")
        # A memory the store no longer holds is told as forgotten, not unpinned (§4:5).
        held = self._inputs.still_held
        forgotten = frozenset() if held is None else shown.memories - held
        for memory_id in sorted(kept - now - forgotten):
            label = self._book.held(LabelKind.MEMORY, memory_id)
            if label is not None:
                lines.append(f"- {label} is no longer pinned.")
        return lines

    def _chosen_here(self, round_id: str) -> tuple[set[str], set[str], dict[str, str | None]]:
        """What the done pin, unpin and profile calls of ``round_id`` changed.

        The calls whose results this report carries, and no earlier round's: the memories
        they pinned, those they unpinned, and each field with the value they set it to.
        A ticket is read as the call its request holds (ADR-0361 §5:2).
        """
        done = {
            one.call_id
            for one in self._inputs.outcomes
            if one.kind is CallOutcomeKind.DONE and one.round_id == round_id
        }
        pinned: set[str] = set()
        unpinned: set[str] = set()
        fields: dict[str, str | None] = {}
        for planning_round in self._inputs.rounds:
            if planning_round.id != round_id:
                continue
            for proposed in planning_round.calls:
                if proposed.call_id not in done:
                    continue
                call = self._as_run(proposed)
                if call.name in {PIN_CAPABILITY, UNPIN_CAPABILITY}:
                    given = str(call.arguments.get("memory", ""))
                    named = self._book.resolve(given)
                    # A ticket's values hold the memory by its id, the label resolved.
                    memory_id = (
                        named.id
                        if named is not None
                        else given
                        if self._book.held(LabelKind.MEMORY, given) is not None
                        else None
                    )
                    if memory_id is not None:
                        (pinned if call.name == PIN_CAPABILITY else unpinned).add(memory_id)
                elif call.name == SET_PROFILE_CAPABILITY:
                    value = call.arguments.get("value")
                    fields[str(call.arguments.get("field", ""))] = (
                        value if isinstance(value, str) or value is None else str(value)
                    )
        return pinned, unpinned, fields

    def _as_run(self, call: ProposedCall) -> ProposedCall:
        """A call as it ran: a ticket as the call its request holds (ADR-0361 §5:2)."""
        if call.name == RUN_APPROVED_TOOL:
            named = self._book.resolve(str(call.arguments.get(RUN_APPROVED_LABEL, "")))
            ticket = next(
                (
                    one
                    for one in self._inputs.tickets
                    if named is not None and one.request_id == named.id
                ),
                None,
            )
            if ticket is None:
                return call
            return ProposedCall(
                call_id=call.call_id,
                name=current_name(str(ticket.request.call.tool.capability)),
                arguments=dict(ticket.request.call.values),
            )
        return call

    def _forgotten(self, shown: NewsShown) -> list[str]:
        """Each memory the exchange showed that the store no longer holds (#3536).

        The briefing stays as rendered (ADR-0356 §5:2); a memory forgotten mid-work is
        named by its label as forgotten and not to be used, once.
        """
        held = self._inputs.still_held
        if held is None:
            return []
        lines: list[str] = []
        gone = shown.memories - held
        for memory_id in sorted(gone):
            label = self._book.held(LabelKind.MEMORY, memory_id)
            if label is not None:
                lines.append(
                    f"- {label} is forgotten: the system no longer holds it, so do not use it."
                )
        self._memories.difference_update(gone)
        return lines

    def _matters_changed(self) -> list[str]:
        """Each matter the exchange showed that has changed since, said once.

        Re-read as the store holds it now; planning reads the whole with a story read.
        Nothing the briefing showed is re-rendered (ADR-0356 §5:2, §5:6).
        """
        now = self._inputs.matters_now
        lines: list[str] = []
        for story_id, seen in sorted(self._matters.items()):
            if story_id not in now:
                continue
            state = now[story_id]
            if state is not None and not self._header_kept(state.story.placement.reach, story_id):
                # ADR-0394 §2:3: a matter whose own record is now below the cut has no news,
                # and what was seen of it stays as it was.
                continue
            label = self._book.label(LabelKind.STORY, story_id)
            if state is None:
                lines.append(f"- {label} is gone: the system no longer holds it.")
                del self._matters[story_id]
                continue
            said, self._matters[story_id] = self._matter_change(seen, state)
            if said:
                lines.append(f"- {label} changed: {'; '.join(said)}.")
        return lines

    def _matter_change(
        self, seen: MatterSeen, state: StorySummaryState
    ) -> tuple[list[str], MatterSeen]:
        """What changed of one matter since the exchange showed it, and what it shows now.

        ADR-0359 §2, §5: a summary's words and its notes are compared only on a pass that
        may show them (ADR-0304 §4, ADR-0305 §4), a rewritten summary marked outside is said
        to be rewritten with no line of it, and the matter a merge went into is named only
        where the pass may be shown it; a note this work wrote itself is no news to it.
        """
        visible = self._inputs.owner_records
        said: list[str] = []
        merged = state.story.merged_into
        if merged is not None and seen.merged_into is None:
            # ADR-0359 §2:4, §5:3: named by its label where the pass may be shown it.
            # Where the mode decides, only by a label it holds (ADR-0394 §2:3).
            into = (
                self._book.label(LabelKind.STORY, merged)
                if visible and self._deciding is None
                else self._book.held(LabelKind.STORY, merged)
            )
            said.append(
                "it was merged into another matter"
                if into is None
                else f"it was merged into {into}"
            )
        summary = state.summary
        texts = () if summary is None else tuple(line.text for line in summary.lines)
        if (summary is not None) != seen.written:
            rewritten = True
        elif summary is None:
            rewritten = False
        elif seen.version is not None:
            rewritten = summary.version != seen.version
        elif seen.written_at is not None:
            rewritten = summary.written_at != seen.written_at
        else:
            rewritten = visible and texts != seen.summary
        if (
            rewritten
            and visible
            and texts
            and summary is not None
            and not summary.outside
            and self._hold(
                ("summary", state.story.story_id, summary.version),
                BlockKind.SUMMARY,
                _summary(self._inputs.matters_now_scores.get(state.story.story_id)),
            )
        ):
            # A rewritten summary below the cut is said to be rewritten with no line of
            # it, as a withheld one is (ADR-0304 §4:2, ADR-0394 §2:3).
            said.append(
                f"its summary was rewritten, and now begins: {_line(texts[0]).rstrip(' .')}"
            )
        elif rewritten:
            said.append("its summary was rewritten")
        members = self._inputs.matter_members.get(state.story.story_id)
        said.extend(
            self._notes_changed(seen, state, rewritten=rewritten, members=members, merged=merged)
        )
        shown = texts if summary is None or self._summary_kept(state) else ()
        return said, MatterSeen(
            summary=shown,
            written=summary is not None,
            notes=frozenset(
                int(note.note_id) for note in state.pending_notes if self._shown_note(note)
            )
            if visible
            else seen.notes,
            notes_as="all" if visible else seen.notes_as,
            merged_into=merged,
            written_at=None if summary is None else summary.written_at,
            version=None if summary is None else summary.version,
            members=members if members is not None else seen.members,
        )

    def _summary_kept(self, state: StorySummaryState) -> bool:
        """Whether a matter's summary as now held is kept, decided and not recorded."""
        return self._keeps(
            BlockKind.SUMMARY,
            _summary(self._inputs.matters_now_scores.get(state.story.story_id)),
        )

    def _notes_changed(
        self,
        seen: MatterSeen,
        state: StorySummaryState,
        *,
        rewritten: bool,
        members: int | None,
        merged: str | None,
    ) -> list[str]:
        """A matter's notes gained, and what left it, since the exchange showed it.

        Where every pending note was shown or read, a note gained is any other pending
        now, a lower id moved in from another matter among them; where a bounded view
        showed only the newest, one newer than every note shown (note ids rise as notes
        are written); where none was, nothing yet. Only on a pass that may show notes
        (ADR-0359 §5:1). What left it is told by a member count
        that fell, a split moving no note among them, or by a note no longer pending where
        no rewrite took it in.
        """
        said: list[str] = []
        pending = frozenset(int(note.note_id) for note in state.pending_notes)
        moved = members is not None and seen.members is not None and members < seen.members
        if self._inputs.owner_records:
            newest = max(seen.notes, default=0)
            gained = [
                note
                for note in state.pending_notes
                if note.written_during != self._inputs.activation_id
                # ADR-0394 §2:3: counted over the notes the cut keeps alone.
                and self._shown_note(note)
                and (
                    int(note.note_id) not in seen.notes
                    if seen.notes_as == "all"
                    else seen.notes_as == "newest" and int(note.note_id) > newest
                )
            ]
            if gained:
                said.append(
                    "it gained a note" if len(gained) == 1 else f"it gained {len(gained)} notes"
                )
            moved = moved or (not rewritten and bool(seen.notes - pending))
        if moved and merged is None:
            said.append("some of what it held was moved or split off into another matter")
        return said

    # --- a call's result ---

    def _place_named(self, place: str) -> str:
        """A place by its ``L`` label where it is on the list, and in words otherwise."""
        held = self._book.held(LabelKind.PLACE, place)
        if held is not None:
            return held
        return f"{place_description(place_channel(place))}, not among your connections"

    def _task(self, entry: TaskEntry, *, named: Score | None = None) -> dict[str, object]:
        """A scheduled task, as the Task Scheduler's calls show it (ADR-0350 §4:6-§4:8).

        ``named`` is the score of the listing it is shown in, which its parent episode,
        only named, carries (ADR-0417 §6:2; the coordinator's ruling S2).
        """
        shown: dict[str, object] = {
            "label": self._book.label(LabelKind.SCHEDULED_TASK, entry.task_id),
            "state": entry.state,
            "falls_due": entry.falls_due,
        }
        if entry.repeats is not None:
            shown["repeats"] = entry.repeats
        if entry.waits_on:
            shown["waits_on"] = [
                self._book.label(LabelKind.SCHEDULED_TASK, one) for one in entry.waits_on
            ]
        shown["carries"] = (
            _withheld_tag("task", _SYSTEM)
            if entry.instruction is None
            else _tag("task", [("from", _SYSTEM)], entry.instruction)
        )
        if entry.instruction is None:
            self.shown.marked = True
        shown["set_by"] = entry.author
        shown["suggests"] = [self._place_named(one) for one in entry.places] or _NONE_FOUND
        # ADR-0457 §4:5: a parent whose episode the work's sight does not hold is not named.
        shown["parent"] = (
            {"is": entry.parent_text}
            if entry.parent is None
            else {
                "episode": self._book.label(
                    LabelKind.EPISODE, f"activation:{entry.parent}", named=named
                ),
                "is": entry.parent_text,
            }
        )
        return shown

    def _activation(
        self, entry: ActivationEntry, *, named: Score | None = None
    ) -> dict[str, object]:
        """A running or ended activation, as the list pull shows it (ADR-0350 §4:6-§4:7).

        Its episode only named, by ``named``, the listing's score (ruling S2).
        """
        shown: dict[str, object] = {
            "episode": self._book.label(
                LabelKind.EPISODE, f"activation:{entry.activation_id}", named=named
            ),
            "started": entry.started,
            "place": entry.place,
            "status": entry.status,
            "input": self._entry_words(entry),
        }
        if entry.wrote_into is not None and (entry.wrote_into or not entry.may_have_written_into):
            # A message whose outcome is not known is no answer that none was written.
            shown["wrote_into"] = [
                self._listed_place(one) for one in entry.wrote_into
            ] or _WROTE_NO_MESSAGE
        if entry.may_have_written_into:
            shown["may_have_written_into"] = [
                self._listed_place(one) for one in entry.may_have_written_into
            ]
        return shown

    def _entry_words(self, entry: ActivationEntry) -> str:
        """An activation's input in brief, in a text tag by whose words it carries."""
        if entry.outside:
            self.shown.marked = True
            return _withheld_tag("received", _UNKNOWN)
        if entry.assistants:
            return (
                _withheld_tag("task", _SYSTEM)
                if entry.input is None
                else _tag("task", [("from", _SYSTEM)], entry.input)
            )
        if entry.input is None:
            return _withheld_tag("said", self._naming.speaker)
        return _tag("said", [("from", self._naming.speaker)], entry.input)

    def _listed_place(self, place: str) -> str:
        """A connection a message went into, by its ``L`` label, or in words (ADR-0364 §8:4)."""
        return self._place_named(place)

    def _running(self, entry: ActivationEntry, *, named: Score | None = None) -> dict[str, object]:
        """A running activation, as the list pull's running part shows it (ADR-0349 §6:2).

        Its episode only named, by ``named``, the listing's score (ruling S2).
        """
        return {
            "episode": self._book.label(
                LabelKind.EPISODE, f"activation:{entry.activation_id}", named=named
            ),
            "where": entry.place,
            "input": self._entry_words(entry),
            "has_acted": entry.acted,
        }

    def _listing(self, listing: TaskListing, *, named: Score | None = None) -> dict[str, object]:
        """What a call on the Task Scheduler came back with, labelled (ADR-0350 §4:6-§4:8).

        ADR-0364 §11:4: a spawn's is the task's ``T`` label and its read-back alone; a
        cancel's the task as it now stands, as the list pull shows a scheduled one.
        """
        shown: dict[str, object] = {}
        if listing.spawned is not None:
            spawned: dict[str, object] = {
                "label": self._book.label(LabelKind.SCHEDULED_TASK, listing.spawned.task_id)
            }
            if listing.spawned.read_back is not None:
                spawned["read_back"] = listing.spawned.read_back
            shown["task"] = spawned
        if listing.cancelled is not None:
            shown["task"] = self._task(listing.cancelled, named=named)
        if listing.listed:
            shown["running"] = [
                self._running(one, named=named) for one in listing.running
            ] or _NONE_FOUND
            shown["scheduled"] = [
                self._task(one, named=named) for one in listing.scheduled
            ] or _NONE_FOUND
            shown["ended_lately"] = [
                self._activation(one, named=named) for one in listing.recent
            ] or _NONE_FOUND
        return shown

    def _call(
        self, call: ProposedCall, outcome: CallOutcome | None
    ) -> tuple[dict[str, object], CallOutcomeKind | None]:
        """What came of one call, as its result shows it, and the outcome it is shown under.

        ADR-0364 §6:1: it opens with its outcome, one of done, not done, unknown or
        refused; then, with any but done, why; then the tool's own fields. A tidy-up that
        started says only that, under no outcome. §6:3: a call needing approval is shown
        refused, its why saying to ask with ``request_approval``. §9:5: a message call's
        result is its outcome alone, its entry holding what was sent.
        """
        if outcome is None:
            # ADR-0307 §7:1: a tidy-up's outcome is the story's version log's, never
            # the episode's, and nothing waits for it.
            if call.name == TIDY_STORY_CAPABILITY:
                return {"outcome": _TIDY_STARTED}, None
            return (
                {
                    "outcome": _OUTCOME_TEXT[CallOutcomeKind.UNKNOWN],
                    "because": _NO_OUTCOME_RECORDED,
                },
                CallOutcomeKind.UNKNOWN,
            )
        if outcome.kind is CallOutcomeKind.NEEDS_YOU:
            return self._needs_you(outcome), CallOutcomeKind.REFUSED
        shown: dict[str, object] = {"outcome": _OUTCOME_TEXT[outcome.kind]}
        if outcome.kind is not CallOutcomeKind.DONE:
            # §6:1: with any outcome but done, why, a reason it recorded or, with none,
            # what can be said of it all the same.
            shown["because"] = (
                outcome.reason if outcome.reason is not None else _NO_REASON[outcome.kind]
            )
        shown |= self._absorbed_by(outcome.peer)
        if outcome.kind is not CallOutcomeKind.DONE or outcome.result_id is None:
            return shown, outcome.kind
        # ADR-0364 §5:1: a ticket's result is written as the tool it ran writes one.
        ran = outcome.ran if outcome.ran is not None else self._as_run(call).name
        if ran in _OUTCOME_ALONE:
            # ADR-0364 §9:5: a message call's result is its outcome alone, whatever ran it.
            return shown, outcome.kind
        shown |= self._result(ran, outcome, outcome.result_id)
        return shown, outcome.kind

    def _result(self, name: str, outcome: CallOutcome, result_id: str) -> dict[str, object]:
        """A done call's fields, as its description writes its result (ADR-0364 §5:1, §6:1).

        A look-up's, an answer's and a stop's under ``result``, with its R label; a call on
        the Task Scheduler's and a request's fields as they are; the person model's under
        ``result``, with no label.
        """
        # ADR-0394 §2:4: what the result shows of a listing or a peer, decided first.
        outcome = self._kept_outcome(outcome)
        value = self._result_value(outcome, name)
        if (name in _FIELDS_AS_THEY_ARE or outcome.tasks is not None) and isinstance(value, dict):
            return value
        if name in PERSON_MODEL_CAPABILITIES:
            return {"result": value}
        result: dict[str, object] = {"label": self._book.label(LabelKind.RESULT, result_id)}
        # A value with a label of its own, such as an episode's full view, keeps it beside
        # the R label rather than over it.
        if isinstance(value, dict) and "label" not in value:
            result |= value
        else:
            result["value"] = value
        if outcome.peer is not None and outcome.peer.set_up is not None:
            result["set_up_still_live"] = self._set_up(
                outcome.peer.set_up, named=_view_score(_built(outcome.tasks_from))
            )
        return {"result": result}

    def _result_value(self, outcome: CallOutcome, name: str = "") -> object:
        """What a done call's result shows: what it looked up, or what it returned.

        A story read's view, its marks with it, a marked line outside content read,
        which rendering it counts (ADR-0300 §10:6); a memory search's records; a call
        on the Task Scheduler or on running work; an episode
        look-up's (ADR-0358 §7-§10); or the result itself, a digested one as read for
        planning by its digest.
        """
        looked: tuple[tuple[object, Callable[[Any], object]], ...] = (
            (outcome.story, lambda story: "\n".join(self._story(story)) or _NOTHING_SHOWN),
            (outcome.records, lambda _: self._searched(outcome)),
            (
                outcome.tasks,
                lambda tasks: self._listing(tasks, named=_view_score(_built(outcome.tasks_from))),
            ),
            (outcome.peer, lambda peer: "\n".join(self._peer(peer))),
            (outcome.episodes, self._found_episodes),
            (outcome.history, self._older_history),
            (outcome.full, self._full_episode),
            (outcome.connections, self._found_connections),
        )
        for found, rendered in looked:
            if found is not None:
                return rendered(found)
        if outcome.digested:
            return _DIGESTED_RESULT
        # Reading 5, as ruled: the result as the tool returned it, by what the tool is.
        if not self._hold(
            ("result", outcome.call_id), BlockKind.RESULT, RawResult(outcome.ran or name)
        ):
            # ADR-0394 §2:4: kept back whole below a work with no sender's floor, it is
            # shown as ADR-0353 §8:2 has a section withholding emptied: "Where
            # withholding alone may have emptied a section, its note says only that
            # nothing is shown, which stays true."
            return _NOTHING_SHOWN
        return _thawed(outcome.result)

    def _kept_outcome(self, outcome: CallOutcome) -> CallOutcome:
        """``outcome`` with what a call's result shows of a listing or a peer decided.

        A listing code builds from the tasks and works it lists, and a stop's of what the
        stopped work set up (ADR-0394 §2:1), is one block, kept or left out whole: left
        out, it is shown as the empty listing is. Another work's view a call came back
        with (reading 3), left out, is shown as one not read, the call's own outcome kept
        (§2:4).
        """
        if (
            outcome.tasks is not None
            or (outcome.peer is not None and outcome.peer.set_up is not None)
        ) and not self._hold(
            ("tasks", outcome.call_id),
            BlockKind.TASK,
            _built(outcome.tasks_from),
            # ADR-0457 §7:4: the keeping as built stays over its live part alone.
            live=people_of(_built(outcome.tasks_live_from)),
        ):
            peer = outcome.peer
            outcome = replace(
                outcome,
                tasks=None if outcome.tasks is None else TaskListing(listed=outcome.tasks.listed),
                peer=peer
                if peer is None or peer.set_up is None
                else replace(peer, set_up=StillLive()),
            )
        peer = outcome.peer
        if peer is not None and not self._hold(
            ("work", peer.activation_id), BlockKind.WORK, _built(peer.built_from)
        ):
            outcome = replace(outcome, peer=replace(peer, view=None, meaning=None))
        return outcome

    def _found_connections(self, found: ConnectionsFound) -> dict[str, object]:
        """A connections search: one page of what it found (ADR-0364 §3:7).

        Each connection found as Connections shows an entry, taking its ``L`` label the
        first time it is shown, and one already shown pointed at by its label.
        """
        shown: dict[str, object] = {
            "page": found.page,
            "connections": [
                held
                if (held := self._book.held(LabelKind.PLACE, one.place)) is not None
                and one.place in self._entries
                else self.connection_entry(one)
                for one in found.connections
            ]
            or _NONE_FOUND,
        }
        if found.more:
            shown["more"] = _next_page(found.page)
        return shown

    # --- the episode look-ups' results (ADR-0358 §7-§10) ---

    def _found_episodes(self, found: EpisodesFound) -> dict[str, object]:
        """A search of past episodes: one page of what it found, each as its short view.

        ADR-0358 §7:2: each episode found is rendered as short-term memory renders an
        episode, through :meth:`_episode` over its projection under the reader's
        audience; §8:1: with the matters it belongs to. §7:3: a pass of unbounded
        audience found none.
        """
        episodes = [
            found_one
            for one in found.episodes
            if (found_one := self._found_episode(one)) is not None
        ]
        shown: dict[str, object] = {"page": found.page, "episodes": episodes or _NONE_FOUND}
        # ADR-0394 §2:4: a page is cut from the episodes kept (the look-up's reads); where
        # one is still kept back here, the word that more follow is not said.
        if found.more and len(episodes) == len(found.episodes):
            shown["more"] = _next_page(found.page)
        return shown

    def _found_episode(self, one: EpisodeShown) -> dict[str, object] | None:
        """One episode a look-up found, as its short view, with the matters it is in.

        ``None`` where the episode is left out (ADR-0394 §2:3, §2:4).
        """
        episode = self._shown_episode(one.record)
        if episode is None:
            return None
        shown: dict[str, object] = {"episode": episode}
        if one.matters:
            shown["in_matters"] = [
                kept for matter in one.matters if (kept := self._matter(matter)) is not None
            ]
        return shown

    def _shown_episode(self, record: EpisodicMemory) -> str | None:
        """An episode a look-up shows: its short view, as short-term memory shows one.

        ADR-0358 §7:2, §9:2: through the one rendering of another episode, the short view
        (ADR-0356 §9), under the reader's audience; an episode already shown is pointed at
        by its label.
        """
        return self._episode_text(record)

    def _matter(
        self, matter: MatterShown, *, again: bool = False
    ) -> dict[str, object] | str | None:
        """A matter by its S label and, the first time it is shown, its summary's first line.

        ADR-0358 §8:1, under ADR-0307 §6:4's rules for what an audience may be shown of a
        story: a summary that may not be shown is withheld, and a marked one shown is
        outside content read (ADR-0303 §3:6). ``again`` is the full view's reading of it
        as it is held now, which always shows the first line (§10:7).
        """
        held = self._book.held(LabelKind.STORY, matter.story_id) is not None
        if not self._header_kept(matter.header_score, matter.story_id):
            # ADR-0394 §2:3, §2:4: a matter whose own record is kept back as it is held
            # now is not shown, nor labelled, whatever label it holds.
            return None
        if (
            not matter.withheld
            and matter.summary_version is not None
            and matter.first_line is not None
            and not self._keeps(
                BlockKind.SUMMARY,
                _summary(matter.summary_score),
                key=("summary", matter.story_id, matter.summary_version),
            )
        ):
            # A summary kept back is withheld, as ADR-0304 §4:2 renders one.
            matter = replace(matter, first_line=None, outside=False, withheld=True)
        label = self._book.label(LabelKind.STORY, matter.story_id, read=matter.story_score)
        if held and not again:
            return label
        self.summaries_shown.setdefault(
            matter.story_id, None if matter.withheld else matter.summary_version
        )
        self._looked_up(matter, again=again)
        shown: dict[str, object] = {"label": label}
        if matter.withheld:
            shown["summary"] = _SUMMARY_WITHHELD
        elif matter.summary_version is None:
            shown["summary"] = _NO_SUMMARY
        elif matter.first_line is None:
            shown["summary"] = _NO_LINES
        else:
            self._hold(
                ("summary", matter.story_id, matter.summary_version),
                BlockKind.SUMMARY,
                _summary(matter.summary_score),
            )
            shown["summary"] = matter.first_line
            if matter.outside:
                shown["summary_outside_content"] = _OUTSIDE
                self.shown.marked = True
        return shown

    def _looked_up(self, matter: MatterShown, *, again: bool) -> None:
        """Note a matter a look-up showed, which the news later compares against.

        ADR-0359 §2:1: a matter shown in a call's result is one the work was shown. A
        look-up shows its summary's first line and no note, so the summary is compared by
        its version, and its notes from the first read after it (``notes_as="none"``); the
        full view's reading of a matter already shown is its summary as it now stands
        (ADR-0358 §10:7), and what is known of its notes is kept.
        """
        lines = () if matter.first_line is None or matter.withheld else (matter.first_line,)
        written = matter.withheld or matter.summary_version is not None
        prior = self._matters.get(matter.story_id)
        if prior is None:
            self._matters[matter.story_id] = MatterSeen(
                summary=lines,
                written=written,
                version=matter.summary_version,
                members=self._inputs.matter_members.get(matter.story_id),
                notes_as="none",
            )
        elif again:
            self._matters[matter.story_id] = replace(
                prior,
                summary=lines,
                written=written,
                version=matter.summary_version,
                written_at=None,
            )

    def _older_history(self, history: OlderHistory) -> dict[str, object] | str:
        """One page of the origin's older history, or why none is shown (ADR-0358 §9).

        Each item as the place window shows an item (§9:3), and each earlier episode by
        its label and short view (§9:2).
        """
        if not history.readable:
            return _HISTORY_UNREADABLE
        # ADR-0394 §2:4: what the floor keeps back of a page is left out of it before it
        # is shown, and the store's word that more is older is said only of a page that
        # kept back nothing.
        items = tuple(
            item
            for item in history.items
            if item.is_input
            or item.people is None
            or self._keeps(BlockKind.MESSAGE, item.people, key=("item", item))
        )
        episodes = tuple(
            record
            for record in history.episodes
            if self._keeps(BlockKind.EPISODE, record, key=record.id)
        )
        # Left out here, from a page the store cut: its word that more is older stands
        # only where nothing was.
        whole = len(items) == len(history.items) and len(episodes) == len(history.episodes)
        more = history.more and whole
        if not items and not episodes and not more and not whole:
            # A page the floor emptied: as ADR-0353 §8:2 has a section withholding
            # emptied, "its note says only that nothing is shown, which stays true".
            return _NOTHING_SHOWN
        history = replace(history, items=items, episodes=episodes, more=more)
        if not history.items and not history.episodes and not history.more:
            return _NOTHING_OLDER if history.page == 1 else _NO_OLDER
        shown: dict[str, object] = {"page": history.page}
        if history.items or not history.episodes:
            # A page whose every message was deleted, or already shown, shows none.
            shown["items"] = [
                text for item in history.items if (text := self._older_item(item, history))
            ] or (_NO_OLDER)
        if history.episodes:
            shown["episodes"] = [
                episode
                for record in history.episodes
                if (episode := self._shown_episode(record)) is not None
            ]
        if history.more:
            shown["more"] = _next_page(history.page)
        return shown

    def _older_item(self, item: PlaceItem, history: OlderHistory) -> str:
        """An older item as the place window shows one, a relayed input's withheld (§9:3)."""
        withheld = history.withheld(item) and item.author is PlaceAuthor.USER
        # Its episode and task links are kept, so planning can follow it (§9:3).
        return "\n".join(self._item(replace(item, is_input=False), withheld=withheld))

    def _full_episode(self, read: EpisodeRead) -> dict[str, object]:
        """One page of an episode's full record, its parts in the order they happened.

        ADR-0358 §10:3-§10:11. The input, the meaning, the response and how the work
        ended head every page, as the short view shows them, and the parts follow:
        on a pass that may not be shown a record placed for the owner alone there are
        none, and nothing is said of them (§10:5). A record shown again is read as it
        is held now and says so (§10:6-§10:7). A part the record no longer keeps says
        so (§10:9).
        """
        # The episode as read, its own score; one still running or no longer held was not
        # read, and is named by the look-up's own answer, built from no record (ruling S2).
        label = self._book.label(
            LabelKind.EPISODE,
            read.episode_id,
            read=None if read.record is None else read.record.score,
            named=_view_score(BuiltFrom()),
        )
        shown: dict[str, object] = {"label": label}
        projection = read.projection
        if read.running:
            shown["full_record"] = _STILL_RUNNING
            return shown
        if read.record is None or projection is None:
            shown["full_record"] = _RECORD_GONE
            return shown
        if not self._hold(read.record.id, BlockKind.EPISODE, read.record):
            # ADR-0394 §2:4: kept back below a work with no sender's floor, it is shown as
            # ADR-0353 §8:2 has a section withholding emptied: "Where withholding alone
            # may have emptied a section, its note says only that nothing is shown, which
            # stays true."
            shown["full_record"] = _NOTHING_SHOWN
            return shown
        self._rendered.add(read.episode_id)
        shown |= self._full_head(projection)
        if read.matters:
            # ADR-0358 §8:1: the matters it belongs to, as an episode search names them.
            shown["in_matters"] = [
                kept for matter in read.matters if (kept := self._matter(matter)) is not None
            ]
        if not self._inputs.owner_records:
            return shown
        shown["page"] = read.page
        if projection.understood_elided and read.page == 1:
            shown["earlier_understanding"] = _elided(projection.understood_elided)
        if (replaced := _replaced_versions(projection)) and read.page == 1:
            # ADR-0404 §3:1: how many were replaced, and nothing of any.
            shown["replaced_understanding"] = _replaced(replaced)
        shown["parts"] = [self._full_part(part, read) for part in read.page_parts()] or (
            _NONE_FOUND if read.page == 1 else _NO_OLDER
        )
        if read.more:
            shown["more"] = _next_page(read.page)
        return shown

    def _full_head(self, projection: EpisodeProjection) -> dict[str, object]:
        """What heads every page of a full view: what the short view shows of the episode."""
        shown: dict[str, object] = {"at": self._at(projection.occurred_at)}
        given = _view_input(projection, self._naming, None)
        if given:
            shown["input"] = given[0]
            if parties_are_outside(projection.parties, relayed=projection.relayed):
                self.shown.marked = True
        if projection.meaning is not None:
            shown["understood_then"] = projection.meaning
        if projection.response is not None:
            shown["response"] = _text(projection.response)
        if projection.derived_from_external:
            shown["outside_content"] = _OUTSIDE
            self.shown.marked = True
        if projection.status is not None and projection.reason is not None:
            shown["ended"] = f"{projection.status.value}: {projection.reason.value}"
        return shown

    def _full_part(self, part: FullViewPart, read: EpisodeRead) -> dict[str, object]:
        """One part of an episode's full view (ADR-0358 §10:3)."""
        if isinstance(part, ProjectedCall):
            return self._full_call(part, read)
        if isinstance(part, ProjectedRecall):
            return {
                "recall": "second run" if part.second else "first run",
                "outcome": part.outcome.value,
                "found": self._shown_again(part.found, read) or _NONE_FOUND,
            }
        if isinstance(part, ProjectedRound):
            return {"round": part.position + 1} | self._full_round(part)
        return self._full_record_part(part)

    def _full_round(self, one: ProjectedRound) -> dict[str, object]:
        """One round of a full view: an older round's message, and its notes where shown."""
        shown: dict[str, object] = {}
        if one.message is not None:
            shown["message"] = _text(one.message)
        if one.notes is not None:
            shown["notes"] = _text(one.notes)
            if one.notes_marked:
                shown["notes_outside_content"] = _OUTSIDE
                self.shown.marked = True
        return shown

    def _full_record_part(
        self,
        part: ProjectedUnderstanding | ProjectedEvidence | ProjectedJoin | ProjectedProposal,
    ) -> dict[str, object]:
        """A full view's part that names no record: understanding, evidence, an input."""
        if isinstance(part, ProjectedUnderstanding):
            understood: dict[str, object] = {"understood": part.meaning, "version": part.version}
            if part.unclear:
                understood["unclear"] = [
                    {"gap": one.gap, "readings": list(one.readings)} for one in part.unclear
                ]
            return understood
        if isinstance(part, ProjectedEvidence):
            # ADR-0358 §10:8: digested evidence is shown marked, and read outside content.
            self.shown.marked = True
            return {"evidence": _text(part.text), "outside_content": _OUTSIDE}
        if isinstance(part, ProjectedJoin):
            return {
                "took_in": _JOIN_WITHHELD if part.input is None else _text(part.input),
                "from": _place_text(part.channel),
            }
        # §10:9: a call whose entry the record does not hold keeps only its arguments.
        return {
            "round": part.position + 1,
            "tool": current_name(part.capability),
            "arguments": _shown_arguments(part.capability, part.arguments),
            "outcome": _NOT_KEPT,
        }

    def _full_call(self, call: ProjectedCall, read: EpisodeRead) -> dict[str, object]:
        """One call's entry in the full view: what came of it and what it showed."""
        shown: dict[str, object] = {
            "round": call.position + 1,
            "tool": current_name(call.capability),
            "arguments": _shown_arguments(call.capability, call.arguments),
        }
        if call.outcome is None:
            shown["outcome"] = (
                _TIDY_STARTED
                if current_name(call.capability) == TIDY_STORY_CAPABILITY
                else _NO_OUTCOME
            )
        else:
            text = _FULL_OUTCOME_TEXT[call.outcome]
            shown["outcome"] = text if call.reason is None else f"{text}: {call.reason}"
        shown |= self._delivered(call.delivered)
        if call.marked:
            # ADR-0356 §8:7, ADR-0358 §10:8: a marked entry is shown marked.
            shown["outside_content"] = _OUTSIDE
            self.shown.marked = True
        if call.outcome is not CallOutcomeKind.DONE:
            return shown
        showed = call.showed
        if showed is None:
            shown["showed"] = _NOT_KEPT
            return shown
        parts: list[object] = []
        for part in showed.parts:
            if isinstance(part, ShownText):
                parts.append({"text": part.text})
            else:
                parts.extend(self._shown_again((part,), read))
        if showed.cut:
            parts.append(_REST_NOT_KEPT)
        shown["showed"] = parts or _SHOWED_NOTHING
        return shown

    def _shown_again(
        self, records: Sequence[ShownRecord], read: EpisodeRead
    ) -> list[dict[str, object]]:
        """Records the full view shows again, each as it is held now (ADR-0358 §10:6-§10:7).

        A memory as planning is shown any memory, one resting on outside content left
        out as a found one is (ADR-0307 §9:2); a story by its label and its summary's
        first line; an episode by its label alone. One no longer held, or that the
        audience refuses, is left out with nothing said (§6:3).
        """
        shown: list[dict[str, object]] = []
        for record in records:
            if record.kind is ShownRecordKind.MEMORY:
                memory = read.memories.get(record.id)
                if memory is None or memory.rests_on_outside_content:
                    continue
                again = self._memory(memory)
                if again is not None:
                    shown.append({"memory": again, "shown": _AS_HELD_NOW})
            elif record.kind is ShownRecordKind.STORY:
                story = read.stories.get(record.id)
                again_matter = None if story is None else self._matter_again(story)
                if again_matter is not None:
                    shown.append(again_matter)
            elif record.id in read.episodes:
                # Named in the full view of the episode read, so by that episode's score.
                named = None if read.record is None else read.record.score
                shown.append(
                    {
                        "label": self._book.label(LabelKind.EPISODE, record.id, named=named),
                        "shown": _AS_HELD_NOW,
                    }
                )
        return shown

    def _matter_again(self, story: MatterShown) -> dict[str, object] | None:
        """A story the full view shows again: its label and its summary's first line.

        ``None`` where the matter is kept back (ADR-0394 §2:4).
        """
        matter = self._matter(story, again=True)
        if matter is None:
            return None
        shown: dict[str, object] = {"label": matter} if isinstance(matter, str) else matter
        return shown | {"shown": _AS_HELD_NOW}

    def _delivered(self, delivered: RecordedDelivery | None) -> dict[str, object]:
        """What a message call sent, where it went and how, as its entry holds it.

        ADR-0364 §9:5: a message call's result is its outcome alone; its episode's entry
        still holds what was sent, where and how (ADR-0357 §3:4), which the full view of
        an earlier episode shows.
        """
        if delivered is None:
            return {}
        place = place_of(delivered.went)
        shown: dict[str, object] = {
            "words": delivered.words,
            "went": self._book.held(LabelKind.PLACE, place) or place,
            "by": platform_name(delivered.went.channel_type),
            "how": delivered.status.value,
        }
        if delivered.reason is not None:
            shown["because"] = delivered.reason
        return {"delivered": shown}

    def _absorbed_by(self, peer: PeerShown | None) -> dict[str, object]:
        """ADR-0349 §4:9: the absorber a refused stop names, by its label, where one did."""
        if peer is None or peer.absorbed_by is None:
            return {}
        return {
            "absorbed_by": self._book.label(LabelKind.EPISODE, episode_address(peer.absorbed_by))
        }

    def _needs_you(self, outcome: CallOutcome) -> dict[str, object]:
        """A call needing approval, shown refused, its why saying what applies (§6:3).

        ADR-0361 §2:4-§2:5: approval is asked for by ``request_approval`` alone, in any
        work that is a person's, never by a question in words. Where the Approvals channel
        is not wired, nothing can ask for it.
        """
        shown: dict[str, object] = {"outcome": _OUTCOME_TEXT[CallOutcomeKind.REFUSED]}
        if outcome.reason == ALREADY_ON_A_CARD:
            shown["because"] = ALREADY_ON_A_CARD
        elif not self._inputs.approvals:
            shown["because"] = _CANNOT_ASK
        elif self._inputs.person_id:
            shown["because"] = _ASK_BY_REQUEST
        else:
            shown["because"] = _NO_ONE_TO_APPROVE
        return shown

    def _searched(self, outcome: CallOutcome) -> dict[str, object]:
        """A memory search's result: its records not outside, and where the rest went."""
        records = [
            tag
            for record in outcome.records or ()
            if not record.rests_on_outside_content and (tag := self._memory(record)) is not None
        ]
        shown: dict[str, object] = {"remembered": records or _NONE_FOUND}
        if outcome.digested:
            shown["resting_on_outside_content"] = _DIGESTED_RESULT
        return shown


def _built(built: BuiltFrom | None) -> BuiltFrom:
    """What a shape is built from, or no one's and unread where the phases did not read it."""
    return BuiltFrom((Recorded.unread(),)) if built is None else built


def _profile_kept(inputs: PlanningInputs) -> bool:
    """Whether the person's profile block is kept where the mode decides (ADR-0394 §2:3)."""
    person = inputs.person
    keeping = inputs.keeping
    if person is None or keeping is None:
        return True
    return keeping.keeps_source(BlockKind.PROFILE, person.profile)


def _scored(score: PeopleSet | None) -> PeopleSet:
    """A story header's score, or no one where it was not carried: never wider."""
    return PeopleSet.no_one() if score is None else score


def _summary(read: Recorded | None) -> Recorded:
    """A summary version's score, say and level, or unread where they were not read.

    No one's where the score was not read, never wider (ADR-0394 §2:1), and a stranger's
    at none, never more (ADR-0395 §5:3).
    """
    return Recorded.unread() if read is None else read


def short_view(  # noqa: PLR0913 — the projection, its label, and how its parts are named and bounded
    projection: EpisodeProjection,
    label: str,
    *,
    naming: _Naming,
    at: Callable[[datetime], str],
    place: Callable[[LabelKind, str], str | None],
    where: Callable[[ChannelIdentity | None], str | None] | None = None,
    notes_bound: int = SHORT_VIEW_NOTES,
    in_place: _InPlace | None = None,
    extra: Sequence[tuple[str, str]] = (),
) -> tuple[list[str], bool]:
    """An episode's short view: the one rendering of another episode (ADR-0356 §9).

    Short-term memory, recall, a matter and origin memory show another episode through
    it, and so does a look-up that shows an episode (ADR-0358 §7:2, §9:2). It is a
    selection of the episode's own recorded parts, made from its projection alone (§9:1):
    an ``episode`` container under its ``E`` label holding its ``input``, its
    ``understood`` meaning, then, in the order recorded, each round's ``notes``, a ``did``
    for each call whose entry records an effect, and a ``took_in`` for each input it took
    in, with its ending as the container's ``ended`` attribute. Look-ups and every call
    with no effect are left out (§9:2); a round recorded before the decision shows its
    message as a ``did`` (§9:3); the oldest notes past ``notes_bound`` are left out, and the
    view says how many (§9:4); and on a pass that may not be shown records placed for the
    owner alone, the projection holds no notes and no call, so none is shown (§9:5). A part
    resting on outside content is marked, and never shown raw (§9:6); no thinking is ever
    shown (§9:7).

    Args:
        projection: The episode's projection, under the reader's audience.
        label: Its ``E`` label.
        naming: How its parties are named.
        at: How an instant is written, in the work's zone.
        place: The label a place holds, where it holds one.
        where: The ``L`` label of the connection its origin is, which its ``where`` names
            (ADR-0364 §3:9); ``None`` names the origin in words, as ADR-0353 §4:4 did.
        notes_bound: How many rounds' notes are shown, the newest kept.
        in_place: Which of its texts another section shows whole, which are pointed at.
        extra: Further attributes of the container, each a fact the record holds.

    Returns:
        Its lines, and whether it showed outside content.
    """
    attributes, marked = _view_attributes(projection, label, at=at, where=where, extra=extra)
    tags = _view_input(projection, naming, in_place)
    if projection.meaning is not None:
        tags.append(_tag("understood", [("from", _SYSTEM)], projection.meaning))
    parts, cut, parts_marked = _view_parts(
        projection, naming, place=place, notes_bound=notes_bound, in_place=in_place
    )
    tags.extend(parts)
    if cut:
        notes = "round's notes" if cut == 1 else "rounds' notes"
        attributes.append(
            ("notes_left_out", f"{cut} older {notes}, which an episode look-up reads")
        )
    return _container("episode", attributes, tags), marked or parts_marked


def _view_attributes(
    projection: EpisodeProjection,
    label: str,
    *,
    at: Callable[[datetime], str],
    where: Callable[[ChannelIdentity | None], str | None] | None,
    extra: Sequence[tuple[str, str]],
) -> tuple[list[tuple[str, str]], bool]:
    """A short view's container attributes, and whether its episode rests on outside content."""
    attributes: list[tuple[str, str]] = [("label", label)]
    if projection.channel is not None:
        named = None if where is None else where(projection.channel)
        if named is not None:
            attributes.append(("where", named))
        else:
            attributes.append(("origin", _origin_name(projection.channel)))
    attributes.append(("at", at(projection.occurred_at)))
    ended = _ended(projection.status, projection.reason)
    if ended is not None:
        attributes.append(("ended", ended))
    recorded = projection.status is not None
    outside = projection.derived_from_external or (
        recorded and parties_are_outside(projection.parties, relayed=projection.relayed)
    )
    if outside:
        attributes.append(("outside", "yes"))
    attributes.extend(extra)
    return attributes, outside


def _view_input(
    projection: EpisodeProjection, naming: _Naming, in_place: _InPlace | None
) -> list[str]:
    """A short view's ``input``: its words, withheld, or pointing at where they are shown."""
    word = _words_tag(projection.parties, relayed=projection.relayed)
    # Parties not known are unknown, never the person (ADR-0351 §2:5, ADR-0353 §4:3).
    writer = naming.parties(projection.parties)
    if in_place is not None and in_place.input:
        return [_tag("input", [("shown_in", in_place.section)], None)]
    if projection.input is None:
        if projection.status is None:
            return []
        held = _withheld_tag(word, writer)
    else:
        held = _projected_tag(word, writer, projection.input)
    return ["\n".join(_container("input", [], [held]))]


def _view_parts(
    projection: EpisodeProjection,
    naming: _Naming,
    *,
    place: Callable[[LabelKind, str], str | None],
    notes_bound: int,
    in_place: _InPlace | None,
) -> tuple[list[str], int, bool]:
    """A short view's notes, ``did`` and ``took_in`` tags, in the order they happened.

    Each round's parts at its position: its notes, then a message an older round wrote,
    then each call with an effect in the round's call order; each input taken in before
    the round it was taken before (ADR-0356 §9:1-§9:4).

    Returns:
        The tags, how many rounds' notes the bound left out, and whether any is marked.
    """
    marked = False
    parts: list[tuple[int, int, int, str]] = []
    with_notes = [one for one in projection.rounds if one.notes is not None]
    cut = max(0, len(with_notes) - notes_bound)
    dropped = {one.position for one in with_notes[:cut]}
    for one in projection.rounds:
        if one.notes is not None and one.position not in dropped:
            attributes = [("from", _SYSTEM)]
            if one.notes_marked:
                attributes.append(("outside", "yes"))
                marked = True
            parts.append(
                (one.position, 0, 0, _projected_tag("notes", _SYSTEM, one.notes, attributes))
            )
        if one.message is not None:
            parts.append((one.position, 1, 0, _old_message_did(one, in_place)))
    for call in projection.calls:
        if not call.effect:
            continue
        attributes = [("from", _SYSTEM)]
        if call.marked:
            attributes.append(("outside", "yes"))
            marked = True
        shown = in_place is not None and (call.position, call.index) in in_place.delivered
        did = _tag("did", attributes, _did_text(call, place, shown=shown))
        parts.append((call.position, 2, call.index, did))
    for join in projection.joined:
        word = _words_tag(join.parties, relayed=join.relayed)
        writer = naming.parties(join.parties)
        held = (
            _withheld_tag(word, writer)
            if join.input is None
            else _projected_tag(word, writer, join.input)
        )
        parts.append((join.position, -1, 0, "\n".join(_container("took_in", [], [held]))))
    parts.sort(key=lambda one: (one[0], one[1], one[2]))
    return [one[3] for one in parts], cut, marked


def _digests_by_call(
    calls: Sequence[ProposedCall],
    outcomes: Mapping[str, CallOutcome],
    fresh: Sequence[tuple[int, DigestedEvidence]],
) -> dict[str, list[tuple[int, DigestedEvidence]]]:
    """Each digested call's digests, each digest given to one call (ADR-0356 §5:4).

    Two calls can read one result, a search and a follow-up of it (ADR-0308 §6:7): a
    digest goes to the call whose *looking for* it answered, and otherwise, in the calls'
    order, one to each, the last call of a result taking what is left.
    """
    digested = [
        (call, outcome.result_id)
        for call in calls
        if (outcome := outcomes.get(call.call_id)) is not None
        and outcome.digested
        and outcome.result_id is not None
    ]
    taken: set[int] = set()
    given: dict[str, list[tuple[int, DigestedEvidence]]] = {}
    for number, (call, result_id) in enumerate(digested):
        wanted = call.arguments.get(LOOKING_FOR)
        matched = [
            (at, one)
            for at, one in fresh
            if one.result_id == result_id and at not in taken and one.question == wanted
        ]
        alike = any(
            other == result_id and later.arguments.get(LOOKING_FOR) == wanted
            for later, other in digested[number + 1 :]
        )
        given[call.call_id] = matched[:1] if alike else matched
        taken.update(at for at, _ in given[call.call_id])
    for number, (call, result_id) in enumerate(digested):
        if given[call.call_id]:
            continue
        left = [(at, one) for at, one in fresh if one.result_id == result_id and at not in taken]
        last = all(other != result_id for _, other in digested[number + 1 :])
        held = left if last else left[:1]
        given[call.call_id] = held
        taken.update(at for at, _ in held)
    return given


def _profile_of(
    profile: Profile | None, withheld: frozenset[ProfileField] = frozenset()
) -> tuple[tuple[str, str | None], ...]:
    """A person's fields, each by name; none where there is no profile.

    A field the voices left out (``withheld``, ADR-0410 §2:6) is not among them: it was
    not shown, so it is neither shown as not set nor named as changed.
    """
    if profile is None:
        return ()
    return tuple((one.value, profile.value(one)) for one in ProfileField if one not in withheld)


def _projected_tag(
    name: str,
    writer: str,
    text: ProjectedText,
    attributes: Sequence[tuple[str, str]] | None = None,
) -> str:
    """A projected text in a text tag, marked ``cut`` where the excerpt bound cut it."""
    held = list(attributes) if attributes is not None else [("from", writer)]
    if text.cut:
        held.append(("cut", "yes"))
    return _tag(name, held, text.text)


def _old_message_did(one: ProjectedRound, in_place: _InPlace | None) -> str:
    """A message a round recorded before ADR-0356 wrote, as a ``did`` (§9:3)."""
    message = one.message
    assert message is not None  # noqa: S101 — the caller reads a round with a message
    if in_place is not None and one.position in in_place.messages:
        return _tag("did", [("from", _SYSTEM), ("shown_in", in_place.section)], "a message")
    text = f"a message: {message.text}" + ("…" if message.cut else "")
    return _tag("did", [("from", _SYSTEM)], text)


def _authored_by_them(trigger: RecordedChannelTrigger) -> bool:
    """Whether a stimulus is for its person as ADR-0349 §5:3 reads the same person.

    Its authors established as that person (ADR-0332 §4:1); or one the Task Scheduler
    started, whose person is the one its task is for.
    """
    if trigger.channel is not None and trigger.channel.channel_type == TASK_SCHEDULER:
        return True
    return parties_are_persons_own(trigger.parties)


def _written_into(delivered: RecordedDelivery, window: str | None) -> bool:
    """Whether a message call's message may be one the window shows, by where it went.

    Into the window's own place alone, and not known to have failed, which wrote nothing.
    """
    return (
        window is not None
        and place_of(delivered.went) == window
        and delivered.status is not DeliveryStatus.FAILED
    )


def _messages_in_place(
    record: EpisodicMemory, written: Sequence[str], window: str | None = None
) -> tuple[frozenset[int], frozenset[tuple[int, int]]]:
    """Which of an episode's messages one of ``written`` is, whole, the latest first.

    ADR-0276 §3 (#2951): decided over the episode's own whole texts, never the
    projection's cut ones: a round's text, for a round recorded before ADR-0356, and each
    message call's delivered words, from its entry. Each item of the window stands for
    one message, and the window is the conversation's most recent part, so the latest
    messages claim the items first. A message call claims an item only where it went
    into the window's own place, ``window``; one that went elsewhere is never the item,
    whatever its words (§3:2); with no place known, none does; nor does one known to
    have failed, which wrote nothing.

    Returns:
        The rounds whose message is shown, by position; and the message calls whose words
        are, by their round's position and their place among its calls.
    """
    processing = record.processing_record
    if processing is None or not written:
        return frozenset(), frozenset()
    order: list[tuple[tuple[int, int, int], str]] = []
    position = {one.id: at for at, one in enumerate(processing.rounds)}
    for at, one in enumerate(processing.rounds):
        if one.text.strip():
            order.append(((at, 1, 0), one.text))
    for entry in processing.call_records:
        round_at = position.get(entry.round)
        if entry.delivered is None or round_at is None:
            continue
        if not _written_into(entry.delivered, window):
            continue
        calls = [one.call_id for one in processing.rounds[round_at].calls]
        index = calls.index(entry.call_id) if entry.call_id in calls else 0
        order.append(((round_at, 2, index), entry.delivered.words))
    unclaimed = Counter(written)
    messages: set[int] = set()
    delivered: set[tuple[int, int]] = set()
    for key, text in sorted(order, reverse=True):
        if unclaimed[text]:
            unclaimed[text] -= 1
            if key[1] == 1:
                messages.add(key[0])
            else:
                delivered.add((key[0], key[2]))
    return frozenset(messages), frozenset(delivered)


def _did_text(
    call: ProjectedCall,
    place: Callable[[LabelKind, str], str | None],
    *,
    shown: bool = False,
) -> str:
    """What a call with an effect did, as its round recorded it, with what came of it (§9:2)."""
    outcome = "Its outcome is not recorded" if call.outcome is None else _DID_TEXT[call.outcome]
    if call.reason is not None:
        outcome = f"{outcome}: {call.reason}"
    delivered = call.delivered
    if delivered is not None:
        where = place_of(delivered.went)
        went = (
            place(LabelKind.PLACE, where)
            or f"{_origin_name(delivered.went)} ({delivered.went.instance_id})"
        )
        how = delivered.status.value
        why = "" if delivered.reason is None else f": {delivered.reason}"
        name = current_name(call.capability)
        if shown:
            by = platform_name(delivered.went.channel_type)
            return f"{name} by {by}, into {went}, shown in the window. {_upper(how)}{why}."
        return (
            f"{name} by {platform_name(delivered.went.channel_type)}, into {went}: "
            f"{delivered.words} — {_upper(how)}{why}."
        )
    arguments = _shown_arguments(call.capability, call.arguments)
    return f"{current_name(call.capability)} {arguments}. {outcome}."


def _shown_arguments(capability: str, arguments: ProjectedText) -> str:
    """A recorded call's arguments as planning is shown them, renamed (ADR-0364 §8:4-§8:5).

    The record keeps the names it was written under; where its text is whole JSON, each
    argument is shown under its name now, through the one table of the renames.
    """
    text = arguments.text + ("…" if arguments.cut else "")
    if arguments.cut:
        return text
    try:
        held = json.loads(arguments.text)
    except ValueError:
        return text
    if not isinstance(held, dict):
        return text
    return json.dumps(current_arguments(capability, held), ensure_ascii=False)


def _effect_text(effect: PeerEffect) -> str:
    """One effect another activation made, as its peer view shows it (§6:9)."""
    if effect.couldnt_finish:
        return PEER_COULDNT_FINISH_LINE
    unknown = effect.outcome is ToolOutcome.INDETERMINATE
    if effect.capability is not None:
        name = current_name(effect.capability)
        if unknown:
            return f"the tool {name} may have run; whether it did is not known"
        return f"the tool {name} ran"
    if effect.message is None:
        message = "a message"
    else:
        cut = "…" if effect.message.cut else ""
        message = f"the message: {effect.message.text}{cut}"
    return f"may have sent {message}" if unknown else f"sent {message}"


def _entry_inputs(entry: InProgressEntry) -> tuple[EntryInput, ...]:
    """A concurrent stimulus's inputs, or its one brief where its episode was never written."""
    if entry.inputs:
        return entry.inputs
    return (EntryInput(brief=entry.input, parties=entry.parties),)


def _known_parties(messages: Sequence[RecordedInputMessage]) -> tuple[SupportHolder, ...] | None:
    """An input's parties from its messages: their distinct parties, or ``None`` unknown."""
    if any(one.party is None for one in messages):
        return None
    return tuple(dict.fromkeys(one.party for one in messages if one.party is not None))


def relayed_episodes(
    records: Iterable[EpisodicMemory | Memory], *, excerpt_chars: int
) -> frozenset[str]:
    """The ids of the episodes among ``records`` whose input is relayed (ADR-0351 §5:7).

    Each read through its projection (ADR-0284 §8:3), whose relay mark is its latest
    understanding version's (§5:11, §8:4), and counted only where the mark counts. An
    open episode is never projected (ADR-0286 §6), so its mark is read off its record as
    the projection reads it: the trigger's parties and the latest version's mark.
    """
    return frozenset(
        record.id
        for record in records
        if isinstance(record, EpisodicMemory) and _input_relayed(record, excerpt_chars)
    )


def _input_relayed(record: EpisodicMemory, excerpt_chars: int) -> bool:
    """Whether ``record``'s input is relayed where the mark counts (ADR-0351 §5:7, §5:11)."""
    processing = record.processing_record
    if processing is not None and processing.is_open:
        latest = processing.understanding[-1] if processing.understanding else None
        return relay_mark_counts(
            processing.trigger.parties, relayed=latest is not None and latest.relayed
        )
    projected = project_episode(record, excerpt_chars=excerpt_chars)
    return relay_mark_counts(projected.parties, relayed=projected.relayed)


def _input_of(record: EpisodicMemory) -> str | None:
    """An episode's whole input, as :func:`project_episode` reads it before cutting it."""
    processing = record.processing_record
    if processing is None:
        return record.content
    payload = processing.trigger.payload
    return payload.text if isinstance(payload, RecordedTextInput) else payload.transcript


def _offers_story_reads(offered: Sequence[OfferedTool]) -> bool:
    """Whether a story read is among the round's offered tools (#2893, #2944)."""
    return any(tool.name == _READ_STORY for tool in offered)


#: What an episode look-up's result says of outside content and of a matter's summary.
_OUTSIDE: Final = "rests on outside content: what a source reported, never what anyone said"
_NO_SUMMARY: Final = "none written yet"
_NO_LINES: Final = "the summary has no line"
#: ADR-0304 §4:2: a summary withheld from this pass's audience, and the view says so.
_SUMMARY_WITHHELD: Final = (
    "withheld: this story has a summary, which this audience may not be shown"
)


def _text(projected: ProjectedText) -> str:
    """A projected text, saying where the excerpt bound cut it."""
    if projected.cut:
        return f"{projected.text}… (cut: {len(projected.text)} of {projected.full_chars} chars)"
    return projected.text


def _place_text(channel: ChannelIdentity) -> str:
    """A place, as a full view names where an input came from: channel and place."""
    return f"{channel.channel_type}:{channel.instance_id}"


#: What the episode look-ups' results say (ADR-0358 §6-§10).
_HISTORY_UNREADABLE: Final = "this place's older history cannot be read here"
_NOTHING_OLDER: Final = "nothing older: the place window already showed all this place holds"
_STILL_RUNNING: Final = (
    "the work is still running, so its record is not frozen yet, and it was not shown to "
    "you as running work"
)
_RECORD_GONE: Final = "its record is no longer kept"
_NOT_KEPT: Final = "no longer kept"
_REST_NOT_KEPT: Final = "the rest of what it showed is no longer kept"
_SHOWED_NOTHING: Final = "nothing"
_NO_OUTCOME: Final = "no outcome recorded"
_AS_HELD_NOW: Final = "as it is held now, not as it was then"
_JOIN_WITHHELD: Final = "an outside report, not shown"

#: What came of another episode's call, in its full view (ADR-0358 §10:3).
_FULL_OUTCOME_TEXT: Final = {
    CallOutcomeKind.DONE: "done",
    CallOutcomeKind.NOT_DONE: "not done",
    CallOutcomeKind.UNKNOWN: "unknown: it may or may not have happened",
    CallOutcomeKind.REFUSED: "refused before it ran",
    # ADR-0364 §6:3: a recorded needs_you is shown refused, saying why.
    CallOutcomeKind.NEEDS_YOU: "refused before it ran: it needed approval",
}


def _next_page(page: int) -> str:
    """What a look-up's result says where there is more past the page it shows (§6:6)."""
    return f"there is more: call again with {PAGE_ARGUMENT} {page + 1} for the next page"


def _elided(count: int) -> str:
    """What the full view says of the understanding versions the record elided (§10:9)."""
    return f"{count} earlier version{'s' if count != 1 else ''} of understanding no longer kept"


def _replaced(count: int) -> str:
    """What the full view says of the versions a re-run replaced (ADR-0404 §3:1)."""
    return f"{count} version{'s' if count != 1 else ''} of understanding replaced"


def _more_older(count: int, page: int) -> str:
    """What a story read says of the older notes beyond the page it shows (#2893)."""
    return (
        f"{count} older not shown: read the story again with "
        f"{OLDER_NOTES_PAGE_ARGUMENT} {page} for the next page"
    )


def _thawed(value: object) -> object:
    """A frozen JSON value as plain JSON, for rendering."""
    if isinstance(value, Mapping):
        return {str(key): _thawed(item) for key, item in value.items()}
    if isinstance(value, tuple | list):
        return [_thawed(item) for item in value]
    return value


# --- the exact line (ADR-0321 §2:5, ADR-0361 §2:11) ---------------------------------------


def exact_line(
    call: RequestedCall,
    *,
    filled: Collection[str] = (),
    replacing: Sequence[str] = (),
    worded: Mapping[str, str] | None = None,
) -> str:
    """The exact line a card or a ticket shows for one call (ADR-0321 §2:5, §5:5).

    One renderer for every capability. It names the capability and lists every argument
    the call sends, in the order the call carries them, each value as its JSON text, so
    a string is quoted whole and a line break in it stays on the line; a name that is not
    a plain identifier is quoted the same way. It leaves out the
    arguments the hub fills in, ``filled`` (the declaration's ``system_supplied``), and,
    wherever the call carries them, the *looking for* argument and the *deliberate
    repeat* mark.

    Args:
        call: The call asked about, as its request records it.
        filled: The arguments the hub fills in for its capability.
        replacing: For a remember, the statements its card shows it replacing, each
            shown after the arguments as "replacing".
        worded: For an argument naming a memory by its id, as a ``pin``'s does, the
            memory's wording, which the line shows in that argument's place, as the
            argument the call sends (ADR-0338 §8:6).

    Returns:
        The line, with no line break in it.
    """
    left_out = _NEVER_SHOWN | frozenset(filled)
    shown = {} if worded is None else worded
    capability = str(call.tool.capability)
    # ADR-0364 §8:4-§8:5: a call stored under an old name is shown under its name now.
    named = current_arguments(
        capability,
        {name: value for name, value in call.values.items() if name not in left_out},
    )
    arguments = [
        f"{_name_text(name)}: {_json_text(shown.get(name, value))}" for name, value in named.items()
    ]
    if replacing:
        arguments.append("replacing " + ", ".join(_json_text(one) for one in replacing))
    line = _name_text(current_name(capability))
    if arguments:
        line = f"{line} — " + "; ".join(arguments)
    return line


#: A name an exact line shows bare: one that can carry no line break, quote or
#: delimiter of the line's own.
_BARE_NAME: Final = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _name_text(name: str) -> str:
    """A capability's or an argument's name as an exact line shows it.

    Bare where it is a plain identifier, and otherwise as its JSON text, so a name can
    never start another line or pass for a delimiter, a value or another argument.
    """
    return name if _BARE_NAME.fullmatch(name) else _json_text(name)


#: Every character :meth:`str.splitlines` breaks a line at, each as its JSON escape. JSON
#: escapes those below U+0020 itself; the rest it would write as they are.
_LINE_BREAKS: Final = str.maketrans(
    {
        chr(code): f"\\u{code:04x}"
        for code in (0x0A, 0x0D, 0x0B, 0x0C, 0x1C, 0x1D, 0x1E, 0x85, 0x2028, 0x2029)
    }
)


def _json_text(value: object) -> str:
    """A value as its JSON text, on one line, with its characters as written.

    A character that would break the line is written as its JSON escape, so the text
    still decodes to the value whole.
    """
    return json.dumps(_thawed(value), ensure_ascii=False).translate(_LINE_BREAKS)


def _filled(capabilities: Sequence[ToolDefinition], call: RequestedCall) -> frozenset[str]:
    """The arguments the hub fills in for a requested call's capability (ADR-0306 §2:10).

    Those its offered declaration names, the first by id as :func:`offered_tools`
    describes the capability, and those the selected declaration itself names. Never
    more: an argument left out of an exact line is one the user is not shown.

    **Every argument, where the capability is not offered on this pass** — fail closed.
    Which arguments the hub filled is known only from the offered copy, so where there
    is none the hub cannot say, and a saved call's line shows its capability alone: a
    forecast read approved before its forecaster was unconfigured renders no coordinate
    to the model (ADR-0260 §3:2, ADR-0324 §3), and a search's no origin. Such a call
    runs nowhere either, since authorizing finds no tool for a capability not offered.
    """
    # ADR-0364 §8:4: a call stored under an old name is the new tool's; one stored as
    # ``forecast_read`` carried the configured place, the hub's then (§12:3).
    recorded = str(call.tool.capability)
    capability = current_name(recorded)
    before = _FILLED_BEFORE.get(recorded, frozenset())
    offered = next(
        (
            tool
            for tool in sorted(capabilities, key=lambda one: str(one.id))
            if str(tool.capability) == capability
        ),
        None,
    )
    if offered is None:
        return frozenset(call.values)
    # ADR-0364 §8:2: the member an add or a remove names is planning's, though the offer
    # leaves out the argument its check writes it into.
    hidden = frozenset(offered.system_supplied) - MEMBER_WRITTEN
    return frozenset({*call.tool.system_supplied, *hidden, *before})


#: ADR-0364 §12:3: the arguments a call stored under an old name carried that the hub
#: filled then, and never planning: a ``forecast_read``'s coordinates were the configured
#: place's, which planning is never shown.
_FILLED_BEFORE: Final[Mapping[str, frozenset[str]]] = {
    "forecast_read": frozenset({"latitude", "longitude"}),
}


#: ADR-0361 §5:2: the tool a ticket is run by, by its ``A`` label alone. Offered on every
#: round where the Approvals channel is wired (ADR-0356 §4:3), never a capability: the judge
#: turns a call to it into the call its ticket holds.
RUN_APPROVED_OFFERED: Final = OfferedTool(
    name=RUN_APPROVED_TOOL,
    description=RUN_APPROVED_DESCRIPTION,
    parameters=RUN_APPROVED_SCHEMA,
)


# --- judging the round's calls -------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Judge:
    """Planning's check of a round's calls before authorizing (§5:3 to §5:4)."""

    offered: Mapping[str, ToolDefinition]
    label_arguments: Mapping[str, Mapping[str, LabelKinds]]
    book: _LabelBook
    capabilities: Sequence[ToolDefinition] = ()
    not_here: Mapping[str, str] = field(default_factory=dict)
    """Why each capability whose condition does not hold here cannot run (ADR-0356 §4:4)."""
    waited: frozenset[str] | None = None
    """On a waiting round, the episodes of the activations it waits on, which a stop may
    name (§4:5, ADR-0349 §7:26); ``None`` on every other round."""
    schemas: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    """Each offered tool's parameters, by name, which a nested call is checked against
    (ADR-0361 §2:2)."""
    tickets: Mapping[str, Ticket] = field(default_factory=dict)
    """The tickets this activation holds that a round has shown under an ``A`` label, by
    the request they name (ADR-0361 §5:3)."""
    accounts: Mapping[str, str] = field(default_factory=dict)
    """Each email account connection the work may name in ``send_email``'s ``from``, by
    the id its ``L`` label names, with the value the email tool reads for it (ADR-0364
    §9:11)."""

    def __call__(self, call: ProposedCall) -> PlannedCall | RefusedCall:
        if call.name == RUN_APPROVED_TOOL and RUN_APPROVED_TOOL in self.schemas:
            return self._ticket(call)
        if call.name == REQUEST_APPROVAL_CAPABILITY and call.name in self.offered:
            why = self.not_here.get(call.name)
            return RefusedCall(call, why) if why is not None else self._request_approval(call)
        # ADR-0356 §4:4-§4:6: offered on every round, and refused, saying why, where its
        # condition for running does not hold in this activation.
        why = self.not_here.get(call.name) if call.name in self.offered else None
        if why is not None:
            return RefusedCall(call, why)
        judged = self._capability(call)
        if isinstance(judged, PlannedCall) and self._stops_elsewhere(judged.call):
            # §4:5, ADR-0349 §7:26: a waiting round's stop names work it waits on.
            return RefusedCall(call, WAITING_ROUND)
        return judged

    def _stops_elsewhere(self, call: ProposedCall) -> bool:
        """Whether ``call`` is a waiting round's stop naming work it does not wait on."""
        if self.waited is None or call.name != STOP_ACTIVATION_CAPABILITY:
            return False
        named = self.label_arguments.get(call.name, {})
        return any(
            kind is LabelKind.EPISODE and call.arguments.get(argument) not in self.waited
            for argument, kind in named.items()
        )

    def _capability(self, call: ProposedCall) -> PlannedCall | RefusedCall:
        """A call to an offered capability, its labels replaced by ids (§5:3-§5:4)."""
        tool = self.offered.get(call.name)
        if tool is None:
            return RefusedCall(call, "no capability of that name was offered")
        arguments: dict[str, Any] = dict(call.model_dump()["arguments"])
        named = [name for name in tool.system_supplied if name in arguments]
        if named:
            return RefusedCall(call, f"the hub fills {named[0]!r}; leave it out")
        looking_for: str | None = None
        if tool.result is CapabilityResult.MAY_CARRY_OUTSIDE_TEXT:
            looking_for = arguments.pop(LOOKING_FOR, None)
            if not isinstance(looking_for, str) or not looking_for.strip():
                return RefusedCall(call, f"{LOOKING_FOR!r} must say what you are looking for")
        deliberate = False
        if not tool.safe_to_repeat and DELIBERATE_REPEAT in arguments:
            mark = arguments.pop(DELIBERATE_REPEAT)
            if not isinstance(mark, bool):
                return RefusedCall(call, f"{DELIBERATE_REPEAT!r} is true or false")
            deliberate = mark
        refused = self._labels_mapped(call.name, arguments)
        if refused is not None:
            return RefusedCall(call, refused)
        planned = ProposedCall(call_id=call.call_id, name=call.name, arguments=arguments)
        return PlannedCall(planned, looking_for=looking_for, deliberate_repeat=deliberate)

    def _labels_mapped(self, name: str, arguments: dict[str, Any]) -> str | None:
        """Replace a call's labels by the ids they name, in place, or say why it is refused.

        ADR-0364 §9:11: ``send_email``'s ``from`` names an email account connection the
        work was shown, and the email tool reads the account it names.
        """
        for argument, kind in self.label_arguments.get(name, {}).items():
            if argument not in arguments:
                continue
            held = arguments[argument]
            mapped = self._mapped(held, kind)
            if isinstance(mapped, str):
                return mapped
            split = MEMBER_SPLIT.get(argument)
            known = self.book.resolve(held) if isinstance(held, str) else None
            if split is not None and known is not None and known.kind in split:
                # ADR-0364 §8:2: one argument names an episode or a matter, its label
                # saying which, and the runner reads the id by its kind.
                del arguments[argument]
                arguments[split[known.kind]] = mapped[0]
                continue
            arguments[argument] = mapped[0]
        if name == EMAIL_CAPABILITY and FROM_ARGUMENT in arguments:
            account = self.accounts.get(str(arguments[FROM_ARGUMENT]))
            if account is None:
                return _NOT_AN_ACCOUNT
            arguments[FROM_ARGUMENT] = account
        return None

    def _ticket(self, call: ProposedCall) -> PlannedCall | RefusedCall:  # noqa: PLR0911 — each check §5:3 names is a return of its own
        """A ticket, run by its ``A`` label, as the call its request holds (ADR-0361 §5:2).

        Code fills in the values recorded with the request, those the hub fills apart, and
        names the request, so nothing planning sends beside the label changes them; its
        deliberate-repeat mark is the request's. The label must name a ticket this round
        was shown that the activation holds now (§5:3): the rest of §5:3's checks are
        authorizing's, against the request as the store holds it then.
        """
        arguments: dict[str, Any] = dict(call.model_dump()["arguments"])
        label = arguments.pop(RUN_APPROVED_LABEL, None)
        if not isinstance(label, str):
            return RefusedCall(call, _TICKET_BY_LABEL)
        resolved = self._id(label, LabelKind.APPROVED_ACTION)
        if isinstance(resolved, _Refusal):
            return RefusedCall(call, resolved.reason)
        ticket = self.tickets.get(resolved)
        if ticket is None:
            return RefusedCall(call, _NO_TICKET.format(label=label[:_QUOTED_LABEL_CHARS]))
        if arguments:
            return RefusedCall(call, _TICKET_LABEL_ALONE)
        # ADR-0364 §8:6: a ticket written under an old name is read as the new tool's call.
        requested = translated(ticket.request.call, self._declared)
        if isinstance(requested, Void):
            return RefusedCall(call, f"{_TICKET_VOID}: {requested.reason}")
        # ADR-0364 §10:2: the *looking for* is the request's, kept with its call.
        looking_for: str | None = None
        if requested.tool.result is CapabilityResult.MAY_CARRY_OUTSIDE_TEXT:
            looking_for = requested.looking_for
            if looking_for is None:
                return RefusedCall(call, _NO_KEPT_LOOKING_FOR)
        filled = _filled(self.capabilities, requested)
        values = {name: value for name, value in requested.values.items() if name not in filled}
        planned = ProposedCall(
            call_id=call.call_id, name=str(requested.tool.capability), arguments=values
        )
        return PlannedCall(
            planned,
            looking_for=looking_for,
            deliberate_repeat=requested.deliberate_repeat,
            ticket=ticket.request_id,
        )

    def _declared(self, capability: str) -> ToolDefinition | None:
        """The declaration a capability is offered under here, its first by id, or ``None``."""
        return next(
            (
                tool
                for tool in sorted(self.capabilities, key=lambda one: str(one.id))
                if str(tool.capability) == capability
            ),
            None,
        )

    def _request_approval(self, call: ProposedCall) -> PlannedCall | RefusedCall:  # noqa: PLR0911 — each check §2:2 names is a return of its own
        """A request for the person's yes, its nested call checked first (ADR-0361 §2:2).

        The nested call names a capability planning is offered, other than asking,
        that this activation could run (ADR-0362 §3:6), and its arguments
        validate against that capability's offered schema;
        then its labels are replaced by ids and its *looking for* and *deliberate repeat*
        taken out, as any call's are (ADR-0306 §2:10), the mark kept beside it. A call
        that fails comes back saying why, and writes nothing (ADR-0357 §6:1).
        """
        judged = self._capability(call)
        if isinstance(judged, RefusedCall):
            return judged
        arguments = dict(judged.call.arguments)
        nested = nested_call(arguments)
        if nested is None:
            return RefusedCall(call, _NESTED_MALFORMED)
        capability, nested_arguments = nested
        quoted = repr(capability[:_QUOTED_LABEL_CHARS])
        schema = self.schemas.get(capability)
        if capability in _NEVER_ASKED or capability not in self.offered or schema is None:
            return RefusedCall(call, f"{quoted} {_NOT_ASKABLE}")
        violations = parameter_violations(schema, nested_arguments)
        if violations:
            return RefusedCall(
                call, f"the call's arguments do not fit {quoted} ({violations[0].keyword})"
            )
        # ADR-0362 §3:6: a call offered is one the asking activation could run, so one
        # that would come back not here, such as a spawn where ADR-0350 §3:4 admits none,
        # writes no request.
        why = self.not_here.get(capability)
        if why is not None:
            return RefusedCall(call, f"the call to approve cannot run here: {why}")
        inner = self._capability(
            ProposedCall(call_id=call.call_id, name=capability, arguments=nested_arguments)
        )
        if isinstance(inner, RefusedCall):
            return RefusedCall(call, f"the call to approve: {inner.reason}")
        # ADR-0364 §10:2: its *looking for* and its deliberate-repeat mark, taken out of its
        # arguments as any call's are, are kept beside the call the request records.
        arguments[CALL_ARGUMENT] = {CAPABILITY_KEY: capability, ARGUMENTS_KEY: inner.call.arguments}
        return PlannedCall(
            ProposedCall(call_id=call.call_id, name=call.name, arguments=arguments),
            deliberate_repeat=judged.deliberate_repeat,
            nested_repeat=inner.deliberate_repeat,
            nested_looking_for=inner.looking_for,
        )

    def _mapped(self, value: object, kind: LabelKinds) -> tuple[object] | str:
        """A label argument with its labels replaced by ids, or why it is refused."""
        if isinstance(value, str):
            return self._wrapped(self._id(value, kind))
        if isinstance(value, list | tuple):
            ids: list[str] = []
            for one in value:
                if not isinstance(one, str):
                    return f"an argument naming {_things(kind, 1)} takes their labels"
                resolved = self._id(one, kind)
                if isinstance(resolved, _Refusal):
                    return resolved.reason
                ids.append(resolved)
            return (ids,)
        return f"an argument naming {_things(kind, 1)} takes their labels"

    def _wrapped(self, resolved: str | _Refusal) -> tuple[object] | str:
        if isinstance(resolved, _Refusal):
            return resolved.reason
        return (resolved,)

    def _id(self, label: str, kind: LabelKinds) -> str | _Refusal:
        """The id ``label`` names, where it names a thing of ``kind`` planning was shown."""
        quoted = label[:_QUOTED_LABEL_CHARS]
        known = self.book.resolve(label)
        if known is None:
            return _Refusal(f"{quoted!r} names nothing you were shown")
        kinds = kind if isinstance(kind, tuple) else (kind,)
        if known.kind not in kinds:
            return _Refusal(f"{quoted!r} names {_THINGS[known.kind][0]}, not {_things(kind, 0)}")
        return known.id


@dataclass(frozen=True, slots=True)
class _Refusal:
    reason: str


def _things(kind: LabelKinds, number: int) -> str:
    """What ``kind`` names, one (``0``) or several (``1``), for a refusal's reason."""
    kinds = kind if isinstance(kind, tuple) else (kind,)
    return " or ".join(_THINGS[one][number] for one in kinds)


#: ADR-0356 §4:5, ADR-0349 §7:26: why a call on a waiting round runs nothing, unless it
#: is a message call or a stop naming the work the round waits on.
WAITING_ROUND: Final = (
    "this round waits on running work: only a message, or a stop naming the work it "
    "waits on, runs now; anything else waits for the next round"
)


#: ADR-0361 §5:2-§5:3: why a ``run_approved`` call runs nothing before authorizing.
_TICKET_BY_LABEL: Final = f"{RUN_APPROVED_LABEL!r} names the ticket by its A label"
_NO_TICKET: Final = (
    "{label!r} names no ticket you hold now: a ticket is usable once, only in the work "
    "holding its approval, and only until it expires; to run the call, ask again with "
    "request_approval"
)
_TICKET_LABEL_ALONE: Final = (
    "a ticket is run by its label alone: its arguments are the ones that were approved"
)
#: ADR-0364 §8:6: a ticket whose stored call the renames cannot carry.
_TICKET_VOID: Final = "the ticket's call cannot run as it was approved"
#: ADR-0364 §10:2: a ticket whose request, written before it kept one, holds no *looking
#: for* for a call whose result is read for planning.
_NO_KEPT_LOOKING_FOR: Final = (
    "the ticket's request was written before it kept what you were looking for, so its "
    "result could not be read for you: ask again with request_approval"
)
#: ADR-0364 §9:11: ``send_email``'s ``from`` names no email account the work was shown.
_NOT_AN_ACCOUNT: Final = "'from' names no email account you were shown: name one by its L label"

#: ADR-0361 §2:2: why a ``request_approval`` call writes nothing before authorizing.
_NESTED_MALFORMED: Final = (
    "call names the call to approve as its capability and its arguments, an object"
)
_NOT_ASKABLE: Final = "is not a call you are offered that a yes can approve"
#: The calls no request asks about: asking itself, and running a ticket.
_NEVER_ASKED: Final = frozenset({REQUEST_APPROVAL_CAPABILITY, RUN_APPROVED_TOOL})


# --- the stage -------------------------------------------------------------------------------


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _new_round_id() -> str:
    return f"round:{uuid4().hex}"


class PlanningStage:
    """Run one planning round and record it with the episode (ADR-0307)."""

    def __init__(  # noqa: PLR0913 — the model seam, the writer seam, the bound, the instruction, the model override, the two sources a round's record reads and the diagnostic sink
        self,
        *,
        completer: ToolCallingCompleter,
        recorder: RoundRecorder,
        excerpt_chars: int,
        prompt: PromptTemplate,
        model: str | None = None,
        now: Callable[[], datetime] = _utcnow,
        timezone: str = "UTC",
        new_id: Callable[[], str] = _new_round_id,
        diagnostics: DiagnosticSink | None = None,
        short_view_notes: int = SHORT_VIEW_NOTES,
    ) -> None:
        """Wire the stage to its seams.

        Args:
            completer: The native tool-calling seam a round is asked through.
            recorder: The seam that appends a round to the episode.
            excerpt_chars: The bound :func:`project_episode` cuts an episode's texts to.
            prompt: The template of :data:`PLANNING_PROMPT`, default or override, as the
                composition root read it at start (ADR-0334 §3:4, §3:5). Every round
                renders its system message from it.
            model: Optional ``"provider:model"`` override for planning's rounds.
            now: The clock the current time and ``recorded_at`` are read from.
            timezone: The IANA name of the zone the request shows the current time in,
                with its offset and the name beside it (#2964): ``Settings.timezone``,
                the hub's default, where the activation's person block sets no zone of
                theirs (ADR-0338 §3:6). ``recorded_at`` stays UTC.
            new_id: Mints a round's id.
            diagnostics: The diagnostic record's write seam (ADR-0314 §4:4): the
                rendered request and the offered tools before each round, and the
                returned entry where no response came back (§5:2); ``None`` where the
                record is off.
            short_view_notes: How many rounds' notes an episode's short view shows,
                the oldest left out past it (ADR-0356 §9:4).

        Raises:
            ValueError: If ``excerpt_chars`` or ``short_view_notes`` is below 1, or
                ``prompt`` is not a template of :data:`PLANNING_PROMPT`.
            ZoneInfoNotFoundError: If ``timezone`` names no known zone. ``Settings``
                refuses one at load, so a composition root reaching here has already
                been validated.
        """
        if excerpt_chars < 1:
            msg = "planning's excerpt bound must be at least 1"
            raise ValueError(msg)
        if short_view_notes < 1:
            msg = "a short view shows at least one round's notes"
            raise ValueError(msg)
        self._notes_bound = short_view_notes
        if prompt.declaration != PLANNING_PROMPT:
            msg = "the planning stage renders the planning prompt (ADR-0334 §2)"
            raise ValueError(msg)
        self._prompt = prompt
        self._zone = ZoneInfo(timezone)
        self._completer = completer
        self._recorder = recorder
        self._excerpt_chars = excerpt_chars
        self._model = model
        self._now = checked_clock(now, owner="PlanningStage")
        self._new_id = new_id
        self._diagnostics = diagnostics

    def _zone_for(self, person: PersonBlock | None) -> ZoneInfo:
        """The zone the round tells the current time in (ADR-0338 §3:6, ADR-0307 §6:1).

        The person's zone where their profile sets one, and ``Settings.timezone`` where
        it is empty or the activation is no person's, which is given no block (§2:3). The
        store validates a zone on every write (§3:2), so one that does not resolve is a
        store's defect: it is logged, and the hub's zone is used.
        """
        zone = person_zone(None if person is None else person.profile, stage="planning")
        return self._zone if zone is None else zone

    async def plan(self, inputs: PlanningInputs) -> PlannedRound:
        """Run one round over ``inputs``: ask, record, then judge its calls.

        Args:
            inputs: Everything the round is given.

        Returns:
            The round, the labels it assigned, whether it was recorded, its calls for
            authorizing, the calls it refused, and the message to write.

        Raises:
            ModelError: Whatever the tool-calling seam raised; nothing is recorded.
        """
        book = _LabelBook(inputs.labels)
        offered = offered_tools(inputs.capabilities, inputs.label_arguments)
        work = inputs.work
        if work is None:
            # ADR-0368 §8:1: only what the work's authority could use, fixed for the work.
            offered_here = (
                offered
                if inputs.could_use is None
                else tuple(one for one in offered if one.name in inputs.could_use)
            )
            if inputs.approvals and all(one.name != RUN_APPROVED_TOOL for one in offered_here):
                # ADR-0361 §5:2, ADR-0356 §4:3: offered on every round of every work, and
                # refused, saying why, where its label names no ticket this round was shown.
                offered_here = (*offered_here, RUN_APPROVED_OFFERED)
        else:
            # ADR-0356 §4:3, §5:2: every round of a work is offered what its first round was.
            offered_here = work.tools
        # ADR-0394 §2:3: the person's zone is read from their profile, so only where its
        # block is kept; otherwise the round's times are the hub's, as for no person.
        person = inputs.person if _profile_kept(inputs) else None
        own = person_zone(None if person is None else person.profile, stage="planning")
        request = _Request(
            inputs,
            book,
            excerpt_chars=self._excerpt_chars,
            now=self._now(),
            # ADR-0360 §2:3: every time of a work is in the zone its briefing named.
            zone=(
                ZoneInfo(work.shown.zone)
                if work is not None and work.shown.zone is not None
                else self._zone_for(person)
            ),
            own_zone=own is not None,
            notes_bound=self._notes_bound,
        )
        instruction: RenderedPrompt | None
        if work is None:
            # ADR-0356 §5:2: a work's first round renders the briefing, once, and the
            # instruction it is asked under, which every later round hands in unchanged.
            rendered = request.briefing(offered_here)
            # ADR-0356 §4:2: the instruction takes no flag and no value.
            instruction = self._prompt.rendered()
            exchange = PlanningExchange(instruction=instruction.text, briefing=rendered)
            shown = request.shown_now()
            number = 1
        else:
            # §5:1-§5:3: every later round appends the last round's response, as the
            # completer returned it, and its report; nothing earlier is re-rendered.
            report, shown = request.report(work)
            exchange = PlanningExchange(
                instruction=work.exchange.instruction,
                briefing=work.exchange.briefing,
                steps=(
                    *work.exchange.steps,
                    ExchangeStep(response=work.response, report=report),
                ),
            )
            instruction = None
            number = work.number + 1
        if inputs.keeping is not None:
            request.decided(inputs.keeping)
        round_id = self._new_id()
        told = inputs.handed
        response = await self._responded(
            exchange,
            offered_here,
            instruction,
            # ADR-0394 §3:1: the round's blocks meet the mark as its model is handed them.
            handing=None if told is None else partial(told, round_id, request.blocks.blocks),
        )
        read_outside = inputs.outside_content_read or inputs.outside_trigger or request.shown.marked
        # ADR-0356 §7:2-§7:3: the round's text is its reply to the system, kept as its
        # notes and written to no one; what people receive comes only from message calls.
        notes = response.text if response.text.strip() else None
        # ADR-0357 §8:1: a round recorded under ADR-0356 carries no ``text``, and so no
        # ``place``; and ADR-0361 §8:5: no round records an asked call.
        planning_round = PlanningRound(
            id=round_id,
            follows=inputs.rounds[-1].id if inputs.rounds else None,
            recorded_at=self._now(),
            calls=response.calls,
            notes=notes,
            notes_marked=notes is not None and read_outside,
            # ADR-0417 §6's row: the round's score, the work's say and level as they stand
            # now the round has run; its shown is recorded by the work's state once
            # ADR-0393 §4:4 has ended, and none is until then.
            score=running_run_score(),
        )
        labels = tuple(book.minted)
        recorded = await self._record(planning_round, labels)
        # ADR-0368 §8:5: a call to a capability the offer left out is judged as any is,
        # and handed to authorizing, whose check decides it whatever was offered.
        named = {one.name for one in offered_here}
        judged_tools = (*offered_here, *(one for one in offered if one.name not in named))
        declarations = _offered_declarations(inputs.capabilities, judged_tools)
        judge = _Judge(
            offered=declarations,
            label_arguments=inputs.label_arguments,
            book=book,
            capabilities=inputs.capabilities,
            not_here=inputs.not_here,
            schemas={one.name: one.parameters for one in judged_tools},
            tickets={
                one.request_id: one
                for one in inputs.tickets
                if book.held(LabelKind.APPROVED_ACTION, one.request_id) is not None
            },
            accounts={
                one.place: FROM_THE_PERSONS_ACCOUNT
                for one in inputs.connections
                if one.account == EMAIL_ACCOUNT_KIND
            },
            waited=(
                frozenset(episode_address(one.activation_id) for one in inputs.waiting)
                if inputs.waiting
                else None
            ),
        )
        judged = [judge(call) for call in response.calls]
        refused = tuple(one for one in judged if isinstance(one, RefusedCall))
        for _ in refused:
            _log.info("planning_call_refused", stage="planning", reason="before_authorizing")
        return PlannedRound(
            round=planning_round,
            labels=labels,
            recorded=recorded,
            calls=tuple(one for one in judged if isinstance(one, PlannedCall)),
            refused=refused,
            work=PlanningWork(
                exchange=exchange,
                tools=tuple(offered_here),
                response=response,
                round_id=planning_round.id,
                number=number,
                shown=shown,
            ),
            read_outside=read_outside,
            blocks=request.blocks.blocks,
        )

    async def _responded(
        self,
        exchange: PlanningExchange,
        offered: Sequence[OfferedTool],
        instruction: RenderedPrompt | None,
        *,
        handing: Callable[[], None] | None = None,
    ) -> RoundResponse:
        """Ask the round, its request written to the record first (ADR-0314 §4, §5).

        ``handing`` is called once the request is written and just before the completer
        is asked, with nothing awaited between, so the work's mark meets the round's
        blocks as its model is handed them, and not where the round ends before it is
        asked (ADR-0394 §3:1).

        The completer writes planning's returned entry from the provider's response,
        whether or not it reads as a round (§5:2). Where it wrote none because no
        response came back, this module writes it, with the failure; the failure is
        re-raised unchanged. The given entry records the exchange as handed in
        (ADR-0356 §13:6). While the exchange is its briefing alone, it also records the
        same request as the system and user messages it is sent as, which the owner's
        replay tool and viewer read, and names the template the instruction was rendered
        from and the flags it was rendered under (ADR-0334 §8:2, ADR-0335 §9:1). Once
        the exchange has steps, those two messages are no longer the request, so they
        are left out, and the instruction is the one the first round rendered.
        """

        def given() -> dict[str, object]:
            body: dict[str, object] = {"exchange": exchange.model_dump(mode="json")}
            if not exchange.steps:
                body["messages"] = [
                    Message(role=Role.SYSTEM, content=exchange.instruction).model_dump(mode="json"),
                    Message(role=Role.USER, content=exchange.briefing).model_dump(mode="json"),
                ]
            body["tools"] = [tool.model_dump(mode="json") for tool in offered]
            if instruction is not None:
                body["prompt"] = instruction.provenance()
            return body

        await write_diagnostic(
            self._diagnostics, DiagnosticSource.PLANNING, DiagnosticKind.GIVEN, given
        )
        written = returned_written(DiagnosticSource.PLANNING)
        if handing is not None:
            handing()
        try:
            return await self._completer.respond(exchange, offered, model=self._model)
        except Exception as exc:
            if returned_written(DiagnosticSource.PLANNING) == written:
                await write_failure(self._diagnostics, DiagnosticSource.PLANNING, exc)
            raise

    async def _record(
        self, planning_round: PlanningRound, labels: tuple[PlanningLabel, ...]
    ) -> bool:
        """Append the round; a failure is a capture failure that holds nothing back (§2:4)."""
        try:
            await self._recorder.record(planning_round, labels)
        except Exception:  # ADR-0286 §3:7: an append never fails processing
            _log.warning("activation_capture_degraded", stage="planning", reason="append_failed")
            return False
        return True


def _offered_declarations(
    capabilities: Sequence[ToolDefinition], offered: Sequence[OfferedTool]
) -> dict[str, ToolDefinition]:
    """Each offered capability's first declaration, by id, which its tools all agree with."""
    names = {tool.name for tool in offered}
    declarations: dict[str, ToolDefinition] = {}
    for tool in sorted(capabilities, key=lambda one: str(one.id)):
        declarations.setdefault(str(tool.capability), tool)
    return {name: declaration for name, declaration in declarations.items() if name in names}
