"""The phases' thin path: one activation's rounds, wired across the phase modules.

**Glue, and not a phase module** (ADR-0309 §2:3). Each phase takes and returns its own
shapes, because no phase module imports another; this module converts between them,
holds what they decide in the episode's working set, and runs each as a controller
stage. It is outside the ``independence`` contract over the phase modules, so it may
import all of them, and none of them imports it.

**Every activation** (ADR-0309 §2:6). The composition root always builds a
:class:`PhasePath`, and the engine hands the controller its one table,
:data:`~ai_assistant.orchestration.controller.ACTIVATION_RULES`, and these stages for a
conversation turn the chat's reader starts, and for an event ``receive`` admits
(ADR-0313 §4:3).

**An event** (ADR-0313 §4:3-§4:5, ADR-0307 §3:8, ADR-0309 §5:5-§5:6). It runs as one
activation whose place takes no message: :meth:`PhasePath.begin_event` starts its
working set with no conversation, so planning is told up front that its text is kept and
written nowhere, authorizing is handed no message to check and no place, and the event
cannot message the user. Its rounds' text is kept with the episode's rounds, and nothing
is written for it, the *couldn't finish* message included. Having written nothing is not
how an event fails to finish, since it never writes: only the round limit, a stage's
failure or its deadline is, the loop guard counting as a stage's failure (ADR-0317
§3:3), and the engine reads which from the state.

**What one round is** (ADR-0307 §2, ADR-0309 §3). Planning asks the model once and
records the round; authorizing checks every call by rule and the message by its place;
acting runs the allowed calls and writes the message, with digesting beside it reading
each held result as acting holds it (§3:3); and the next round is due where the round
made a call other than a tidy-up, once its calls have finished (ADR-0315 §2:1). Each is
one controller step, and each decision is held here, in :class:`PhaseWorking`, present
once its stage has run whatever came of it (ADR-0280 §3:6).

**The conversions** (the brief's item 3). Planning's recorded round becomes
authorizing's :class:`~ai_assistant.orchestration.authorizer.RoundToAuthorize`, and
authorizing's decision acting's :class:`~ai_assistant.orchestration.acting.
AuthorizedRound`. Acting's outcomes and the digests become planning's
:class:`~ai_assistant.orchestration.planning.CallOutcome` and
:class:`~ai_assistant.orchestration.planning.DigestedEvidence`, each item under its
source's planning label (ADR-0308 §4:15). One
:class:`~ai_assistant.orchestration.digesting.ActivationLabels` holds the activation's
labels, seeded from the episode and given each round's. Whether the activation has read
digested evidence (ADR-0308 §5:4) reaches authorizing as the digests on its
:class:`~ai_assistant.orchestration.authorizer.WorkingRecord`.

**The recorders** (ADR-0307 §2:4, ADR-0308 §5:2). Planning's ``RoundRecorder`` and
digesting's ``DigestRecorder`` are one object here, which adds the round or the digest,
with its labels, to the activation's state and extends the open episode through the
episode writer. A failed append is a capture failure, which the writer handles and
which holds nothing back.

**The wait before an act, and the commitment step** (ADR-0349 §7:12-§7:14). Before
acting dispatches any call of a round that is not a pure read, or the round's message,
it waits for each newer input that could absorb the activation or offer to it, on any
place before it has committed and on its own place after, bounded by the pass's
deadline. Then, in one synchronous step with no await before the dispatch: where the
stop mark is set, nothing of the round runs; where an offer is open that the round's
planning was not shown, the round is held back — none of its calls runs and its message
is not written, by any path, and acting's decision for it says so — and planning runs a
round again, shown the offer; and otherwise the activation is marked committed.
Planning starts over for each understanding version (ADR-0332 §3:12). An input a take
brought on the activation's own place is shown to planning as an input item of the
place (ADR-0349 §7:21).

**The waits on an older activation** (ADR-0349 §7:25-§7:28). Planning holds them: while
its offer is open it plans no round; where it then waits on work still running, its
first round is a waiting round, on which every call but the stop and a message comes back
refused (ADR-0356 §4:5), and its next is planned once
each activation it waits on has ended, the time waited moving its deadline later. Every
round is shown the finished work of what it absorbed, took input from and waited on,
read fresh (§7:10, §7:27), and an older's planning the offers open to it (§7:19).

**The message** (ADR-0307 §3, ADR-0306 §5). The round's text is written into the
input's place through the chat's writer, claimed first under an
:class:`~ai_assistant.core.types.ActivationEffect` and finished with the position the
medium returns, beside the round's calls. An empty text writes nothing; where the place
takes no message the text is kept with the round and written nowhere. **An activation
whose last round made no call but a tidy-up has finished**, whatever its rounds wrote:
one that wrote nothing chose silence, ends done and writes nothing (ADR-0317 §2). The
fixed *couldn't finish* message is written where the round limit, the loop guard, a
stage's failure or a deadline ended the activation, whatever earlier rounds wrote, and
where its last message was refused by authorizing or its write did not come back done,
with none recorded after it (ADR-0317 §3); a stop, a cancellation and a restart write
nothing (§3:6). Wherever it is written the activation did not finish, so its episode
freezes ``failed`` and the conversation's current state reads *couldn't finish* beside
the message (ADR-0293 §8:3): a stage's failure classifies as it is, and an activation
that returned on the round limit, the loop guard or an undelivered last message is
``failed / processing_failed`` (ADR-0317 §3:5). The activation's messages, joined by a
blank line, are the episode's ``outcome`` at the freeze (ADR-0307 §10).

**A work's exchange, and each call's entry** (ADR-0356 §4:3, §5, §8). The hub offers one
tool set, in one fixed order (:meth:`PhasePath._offered`): the registry's capabilities,
the person model's, the Task Scheduler's and the calls on running work where each is
attached, and ``text`` last. Each work is offered only those its authority could use,
fixed when its first round is briefed, and shown only the connections it could use
(ADR-0368 §8, :meth:`PhasePath._narrowed`); every call is still checked when made. A call
whose condition for running does not hold comes back refused before authorizing, saying
why (:meth:`PhasePath._not_here`). The working set holds the work's exchange,
:class:`~ai_assistant.orchestration.planning.PlanningWork`, in memory alone, and hands it
to each round. Each call's entry is appended to the episode once what came of it is
known, before the next round's request, and every call still without one gets one at
the freeze, with no outcome (:meth:`PhaseWorking.call_entries`).

**A** ``text`` **call** (ADR-0356 §7:7-§7:8). It is taken out of the round's calls before
authorizing, which checks it by its place alone as the round's message: the place its
``via`` label names, or the input's where it names none. Allowed, it is claimed and
written as the round's message is, under an effect record naming its round and finished
with the position the medium recorded, and its entry holds the words the place took,
where they went and how. ``text``'s other arguments, its wording step and its result's
shape are ADR-0357's lane T1's.

**What wrote each message** (ADR-0303 §7:1, ADR-0306 §5:3). The chat's reader links an
assistant message in the window to the activation that wrote it, by the effect record
its message carries with its position; :meth:`PhasePath.written` is that read, over the
plan store's records of the candidate activations the reader names. A message the old
path wrote has no record, and stays not linkable (§7:5).

**The capabilities planning is offered** (ADR-0306 §2:7, ADR-0309 §4:2). Every one
:class:`PhaseTools` advertises, unless the path is handed a fixed list: each the
deployment's registry holds — the simulated booking act only where a deployment
configured it — and the assistant's own records' declarations, remembering, the story
calls and the look-ups, beside the configured search. The search is registered at the
egress seam and in no ``ToolRegistry`` (ADR-0231 §5), and the own records' calls run
against the assistant's own records (ADR-0306 §3:3), so :class:`PhaseTools` puts their
declarations in front of authorizing's selection beside the deployment's registry, and
routes a search call to the ``WebSearcher`` that proposes and performs it. The search's
``origin`` is the connected account's: planning is offered the search without it, and
the hub fills it from the searcher's own proposal (``WebSearcher.request``). **The
weather pull** (ADR-0324 §5) is offered beside them where a forecaster is configured, as
the search is: the forecast read is in no ``ToolRegistry`` either (§5:5), planning writes
none of its arguments (§3:1), the hub fills them all from the forecaster's own proposal
(``Forecaster.request``), and a forecast read is routed to ``Forecaster.read``. Its
answer reaches planning only as a digest's evidence (§2:3), the digest given its channel
and author as the hub's attribution (§2:4), and a digest that answered marks the
activation as having read outside content (§9:1). **The clock
apart** (#2942): planning's input carries the current time, so it is never offered
``report_current_time``, which would spend a round (ADR-0315 §2:1) reading what it has
(ADR-0211's decline test). The registry keeps the tool (ADR-0048 §1), and a call naming
it is refused as any capability planning was not offered is.

**Recall's second run** (ADR-0308 §2, ADR-0309 §3's row 6). The controller runs one
stage per name, so :meth:`PhasePath.recall_stage` hands it one ``recall`` stage: the
engine's first run where the pass has no recall decision, and the second run, on the
latest understanding's meaning and gaps, where it has one. The rows decide which is
due. The second run's decision is held in :class:`PhaseWorking` and carried on the
activation's state, and understanding never reads it (§2:8).

**What planning is shown of what recall found** (ADR-0308 §3). Before its first round,
planning fetches both runs' kept ids in one read, the audience predicate applied again
(ADR-0282 §2:4-§2:8), and holds what came back. A found episode is shown by its records
under its label with the labels of the stories it is in; a found memory record is shown
only where its source is not outside (ADR-0306 §5:16). Every outside memory record is
withheld: it reaches planning only as recall's digest's evidence.

**Recall's digest** (ADR-0308 §4:4-§4:6, ADR-0309 §3's row 7). Once the second run has
decided, the ids of every memory record either run kept whose source is outside are
held beside its decision, and where there are any, ``recall_undigested`` makes
``digesting`` due before planning's first round. The controller runs one stage per
name, so :meth:`PhasePath.stages` hands it one ``digesting`` stage: recall's digest
while that row's facts hold, and a round's digests beside acting otherwise. Recall's
digest fetches its records by id through the same read planning's fetch uses
(ADR-0282 §2:4-§2:8), holds what it fetched and what came back missing, and answers the
latest understanding's meaning; its evidence reaches planning under each record's own
label, and a failed one tells planning it could not read recall's outside records. It
is failure-tolerant (§4:12), and once decided, whatever came of it, its row does not
answer again; ADR-0280 §4:6's guard ends a pass that would run it twice (ADR-0309
§3:5). Its deadline is the composition root's, cut to what the pass has left.

**The story views** (ADR-0307 §6:1, §6:3-§6:4, ADR-0300 §8). Before each round,
:class:`StoryReads` reads the stories the activation belongs to, as the story store
holds its links then, and gives planning each one's summary state, the episodes newer
than its summary and its latest, the short views of the stories it is part of, and where
its matter stands, what was done included from the plan store's effect records; and the
short view of each story understanding cited as a referent that the activation is not
in. Each is read under the pass's audience: the summary and notes by whether a record
placed for the owner alone may be shown (ADR-0304 §4), the episodes and where the matter
stands by the audience predicate (ADR-0282 §2:8). A story-store or plan-store failure
shows planning that the stories could not be read, and planning goes on. A view resting
on outside content, a marked summary or note, an episode resting on outside content by
its own record, or a marked moment of where a matter stands, sets the working set's
``fetched_outside``, which reaches authorizing's ruling and planning's notes alike
(ADR-0306 §4:5-§4:6), and names what set it, which authorizing gives the diagnostic
record as the ground's record (ADR-0314 §4). Every note shown is held in the working
set with its mark and handed to authorizing, which reads each ``N`` label's mark from
it, so a note the user wrote is not counted as outside content read.

**The story calls** (ADR-0300 §10, ADR-0303 §9). Planning names stories by ``S`` label
and activations by their episodes' ``E`` labels; the composition root hands this path
which of each offered capability's arguments are labels, and planning maps them to ids
or refuses the call whole (ADR-0307 §5:2-§5:3). Each runs through acting's own-records
seam, **the tidy-up apart**: it is started in a task of its own that nothing awaits,
neither the next round nor the activation's end (ADR-0307 §7:2), which the engine
tracks so its shutdown drains it, and whatever came of it, it brings no round (§7:1).

**Planning's look-ups** (ADR-0307 §6:6, ADR-0308 §6). A memory search, a story's full
view and the follow-up run through acting's own-records seam, inside a
:meth:`~ai_assistant.orchestration.lookups.LookUps.scope` this path opens around acting
for the round, so they read under the pass's audience. A memory search's records whose
source is not outside are fetched by id before the next round, the audience predicate
applied again (ADR-0282 §2:4-§2:8), and held under the result's id, every later round
shown the same records; its outside records are held by acting by id, and its digest
fetches them by id the same way. A story's full view, read when its call ran, is held
under the call's result; it shows a page of the story's older notes too, those a tidy-up
has taken in, under the notes' placement, so a move or a split can name them (#2893).
Resting on outside content, older notes included, it sets ``fetched_outside``, as a
story view does, and the notes it shows are held with their marks for authorizing. A
follow-up's result is the result it names, as held, which digesting reads again against
the follow-up's question.

**The episode's placement** (ADR-0309 §5:10, ADR-0204 §2, ADR-0217 §3:12). The working
set holds a :class:`~ai_assistant.orchestration.supplied_records.SuppliedRecords`, handed
every memory record the activation is given or obtains as it arrives: the windows'
records, the episodes of the candidate stories understanding was shown, what either
recall run kept, what a call returned, a web search's records and a digest's included,
and what a story view shows. The value is taken once, at the freeze, over every round,
the windows' records left out on a pass of unbounded audience, and the episode is placed
for the owner alone where it is ``True``.

**No candidates** (ADR-0416 §6:1-§6:2). While the observer does not run, neither
``remember`` nor ``note_reliance`` is offered, so no round records a candidate or notes
reliance, and planning is handed no episode's pending candidates.

**The person model's calls, where a store is wired** (ADR-0338 §8:4-§8:8, §11:2). The
engine attaches the person block's assembly with :meth:`PhasePath.attach_person_model`
exactly where it is handed one; unattached, as on every hub whose switch is off, nothing
below is reached. Attached, ``set_profile``, ``pin`` and ``unpin`` are advertised beside
the own records' other declarations and offered to every round, refused in an
activation given no person block (ADR-0356 §4:5); a ``pin``'s and an ``unpin``'s memory
is named by ``M`` label; each runs through acting's own-records seam, by
:class:`~ai_assistant.orchestration.person_calls.PersonModelCalls`.

**Left to later lanes:** the calendar pull (ADR-0324 §4, §6), which needs its grant use,
``PULL``; the weather pull is built (§5).

**It logs stage and code-owned reason only** (ADR-0275 §8), and a defect by its class
and the frames it passed through, never its message (:func:`log_defect`).
"""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import json
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING, Final, Protocol, overload
from uuid import uuid4

import structlog

from ai_assistant.core.clock import checked_clock
from ai_assistant.core.errors import (
    ActivationStoppedError,
    ClaimStopped,
    ConversationStoreError,
    MemoryStoreError,
    ModelTimeoutError,
    OversizedValueError,
    PersonModelStoreError,
    PlanningError,
    StoryStoreError,
)
from ai_assistant.core.types import (
    MAX_STORY_PAGE,
    OWN_CHAT_CONNECTION,
    RECALLED_ITEMS_MAX,
    TRANSCRIPT_MESSAGE_MAX_CHARS,
    UNKNOWN,
    ActivationEffect,
    ActivationRecall,
    AuthorityCheck,
    CallShowed,
    CapabilityEffect,
    CapabilityResult,
    ChannelIdentity,
    ControllerRule,
    ControllerStage,
    DeletedMessage,
    DeliveryStatus,
    DigestOutcome,
    EpisodicMemory,
    ForecastRefusal,
    LabelKind,
    Memory,
    MemoryKind,
    MemoryStatus,
    MessageAuthor,
    Modality,
    NewMessage,
    PeopleSet,
    PlanningLabel,
    ProfileField,
    ProjectedCall,
    ProjectedEvidence,
    ProjectedRecall,
    ProjectedRound,
    ProposedCall,
    RecallOutcome,
    RecordedCall,
    RecordedDelivery,
    Score,
    SendOutcome,
    ShownRecord,
    ShownRecordKind,
    StageOutcome,
    StoryMember,
    StoryMemberKind,
    StoryRelation,
    ThingKey,
    ThingKind,
    TicketClaim,
    ToolDefinition,
    ToolFailure,
    ToolFailureKind,
    ToolOutcome,
    ToolResult,
    TranscriptMessage,
    WorkForKind,
    converted_score,
    home_may_be_written,
    home_people,
    parties_are_outside,
    score_may_be_stored,
    with_hubs_stamp,
)
from ai_assistant.orchestration.acting import (
    REFUSED_BEFORE_IT_RAN,
    TICKET_CLAIM_TEXT,
    ActedCall,
    ActedOutcome,
    ActedRound,
    ActingStage,
    AuthorizedCall,
    AuthorizedRound,
    ResultRoute,
)
from ai_assistant.orchestration.activation_state import (
    CaptureFacts,
    Commitment,
    active_state,
    work_sight,
)
from ai_assistant.orchestration.approval_calls import ApprovalAsker, ApprovalCalls, asking
from ai_assistant.orchestration.approvals import (
    APPROVAL_CAPABILITIES,
    APPROVALS_DESCRIPTION,
    ARGUMENTS_KEY,
    CALL_ARGUMENT,
    REQUEST_APPROVAL,
    REQUEST_APPROVAL_CAPABILITY,
    AskedFrom,
    Ticket,
    nested_call,
)
from ai_assistant.orchestration.authorizer import (
    AllowedCall,
    AskedText,
    AuthorizingStage,
    CallToAuthorize,
    MessageVerdict,
    RoundAuthorization,
    RoundMessage,
    RoundToAuthorize,
    Verdict,
    WorkingRecord,
)
from ai_assistant.orchestration.channel_kinds import (
    FORECAST_ACCOUNT_KIND,
    NO_READS,
    SEARCH_ACCOUNT_KIND,
    card_places,
    place_channel,
    place_of,
    places_inputs_came_from,
    served,
    takes_text,
)
from ai_assistant.orchestration.chat import couldnt_finish_text
from ai_assistant.orchestration.controller import (
    Stage,
    StageResult,
    TolerantStage,
    recall_digest_due,
)
from ai_assistant.orchestration.conversations import (
    WIDEST_STAMPS,
    conversation_channel,
)
from ai_assistant.orchestration.could_use import (
    CouldUse,
    WorkAuthority,
    capabilities_it_could_use,
    connections_it_could_use,
    records_it_needs,
    reply_kinds,
)
from ai_assistant.orchestration.cut import (
    Block,
    BuiltFrom,
    ChosenBy,
    CutMode,
    counted_digest,
    counted_round,
    entry_built_from,
    handed_digest,
    handed_round,
    keeping,
    shown_chosen_by,
)
from ai_assistant.orchestration.defects import ToleratedStageError, is_defect, log_defect
from ai_assistant.orchestration.digesting import ActivationLabels, Digested, DigestingStage
from ai_assistant.orchestration.disclosure import admitted_to_understanding
from ai_assistant.orchestration.episode_lookups import OlderSource
from ai_assistant.orchestration.held_results import HeldResult, HeldResults
from ai_assistant.orchestration.lookups import (
    OLDER_NOTES_PAGE,
    READ_EPISODE_CAPABILITY,
    READ_STORY_CAPABILITY,
    SEARCH_MEMORY_CAPABILITY,
    searched_ids,
)
from ai_assistant.orchestration.matter_calls import (
    MATTER_CALLS,
    MATTER_CAPABILITIES,
    MATTER_LABEL_ARGUMENTS,
    MatterCaller,
    MatterCalls,
    calling,
)
from ai_assistant.orchestration.matters import (
    ANSWER_OFFER_CAPABILITY,
    LOOK_UP_ACTIVATION_CAPABILITY,
    STOP_ACTIVATION_CAPABILITY,
    NotAsAsked,
    is_pure_read,
)
from ai_assistant.orchestration.message_tools import (
    EMAIL_CAPABILITY,
    EMAIL_CHANNEL_TYPE,
    TEXT_CALL,
    TEXT_CAPABILITY,
    WORDS_ARGUMENT,
    emailed_to,
    exact_words,
    reworded,
    text_arguments,
)
from ai_assistant.orchestration.outside_content import joined_parties, rests_on_outside_content
from ai_assistant.orchestration.permission_check import CheckSubject, place_connection
from ai_assistant.orchestration.person_block import chosen_profile, start_test
from ai_assistant.orchestration.person_calls import (
    PERSON_MODEL_CALLS,
    PERSON_MODEL_CAPABILITIES,
    PERSON_MODEL_LABEL_ARGUMENTS,
    PersonModelCalls,
    worded_argument,
)
from ai_assistant.orchestration.planning import (
    WAITING_ROUND,
    CallOutcome,
    CallOutcomeKind,
    ConnectionsFound,
    ConnectionShown,
    DigestedEvidence,
    DigestItem,
    EpisodeRead,
    EpisodesFound,
    LabelKinds,
    OfferShown,
    OlderHistory,
    PeerShown,
    PersonNow,
    PlaceAuthor,
    PlaceItem,
    PlaceWindow,
    PlannedRound,
    PlanningInputs,
    PlanningStage,
    PlanningStories,
    PlanningStory,
    PlanningWork,
    RefusedCall,
    RunningShown,
    ShowingLabels,
    answer_fact,
    call_showed,
    shown_within,
)
from ai_assistant.orchestration.read_allowance import reads_until
from ai_assistant.orchestration.recall import Recalled
from ai_assistant.orchestration.said import Recorded, Said
from ai_assistant.orchestration.say_check import (
    SayCheckMode,
    ceiling_offer_counted,
    ceiling_subject,
    would_carry,
)
from ai_assistant.orchestration.send_check import SendCheckMode, inside_the_mark
from ai_assistant.orchestration.stories import episode_address
from ai_assistant.orchestration.story_calls import (
    MEMBER_WRITTEN,
    STORY_CALL_CAPABILITIES,
    TIDY_STORY_CAPABILITY,
    tidy_up_asked_by,
    work_writes_to_no_story,
)
from ai_assistant.orchestration.story_links import admitted_episodes, summary_score
from ai_assistant.orchestration.story_privacy import StoryVisibility, story_visibility
from ai_assistant.orchestration.story_standing import story_standing, story_standing_scored
from ai_assistant.orchestration.supplied_records import SuppliedRecords
from ai_assistant.orchestration.task_scheduler import (
    TASK_SCHEDULER_CALLS,
    TASK_SCHEDULER_CAPABILITIES,
    TASK_SCHEDULER_DESCRIPTION,
    TASK_SCHEDULER_LABEL_ARGUMENTS,
    Spawner,
    decode_listing,
    spawning,
)
from ai_assistant.orchestration.understanding import Fetched, WrittenBy, fetch_held
from ai_assistant.orchestration.work_facts import (
    carries_in_advance,
    check_runs_for,
    met_connection,
    persons_authority,
    persons_work,
    requesting_persons,
    tapper_said,
)

if TYPE_CHECKING:
    from collections.abc import (
        Collection,
        Coroutine,
        Iterable,
        Iterator,
        MutableMapping,
        Sequence,
    )

    from ai_assistant.core.prompts import PromptTemplate
    from ai_assistant.core.protocols import (
        DiagnosticSink,
        Forecaster,
        MemoryStore,
        PermissionTableStore,
        PlanStore,
        StoryStore,
        StructuredCompleter,
        ThingRecordStore,
        ToolCallingCompleter,
        ToolInvoker,
        ToolRegistry,
        WebSearcher,
    )
    from ai_assistant.core.types import (
        ActivationDigest,
        ActivationUnderstanding,
        ApprovalRequest,
        ForecastOutcome,
        FrozenJson,
        JoinedInput,
        KindTable,
        LevelField,
        MemoryRecord,
        MessageReceipt,
        Placement,
        PlanningRound,
        Profile,
        RecordedChannelTrigger,
        RecordHome,
        RequestedCall,
        SayField,
        ScheduledTask,
        Score,
        SearchOutcome,
        Sight,
        StoryNote,
        StoryStanding,
        StorySummaryState,
        ToolCall,
        WorkFacts,
    )
    from ai_assistant.orchestration.acting import OwnRecordsAnswer, OwnRecordsCalls
    from ai_assistant.orchestration.activation_state import ActivationState, WriteScore
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores
    from ai_assistant.orchestration.controller import ControllerStageRun
    from ai_assistant.orchestration.disclosure import TurnSupply
    from ai_assistant.orchestration.lookups import EpisodeLookedUp, LookUps
    from ai_assistant.orchestration.matters import InProgressEntry, Matters
    from ai_assistant.orchestration.person_block import PersonBlock, PersonBlocks, StartTest
    from ai_assistant.orchestration.place_acts import HolderUnread
    from ai_assistant.orchestration.planning import FullViewPart, PlannedCall
    from ai_assistant.orchestration.recall import RecallStage
    from ai_assistant.orchestration.story_calls import StoryCalls
    from ai_assistant.orchestration.story_links import Candidates, ShortView, StoryCandidates
    from ai_assistant.orchestration.task_manager import ScheduledTaskCalls
    from ai_assistant.orchestration.task_scheduler import ListedPlace
    from ai_assistant.orchestration.understanding import (
        LineMessage,
        TranscriptWindow,
        Windows,
    )

__all__ = [
    "CHAT_DESCRIPTION",
    "EVENT_DESCRIPTION",
    "SHOWED_CHARS",
    "Delivery",
    "Fitted",
    "MessageWriter",
    "PhasePass",
    "PhasePath",
    "PhaseTools",
    "PhaseWorking",
    "PlaceTarget",
    "PlaceWriter",
    "Scheduling",
    "StoryReads",
    "authorized_round",
    "call_outcomes",
    "digested_evidence",
    "failing_stage",
    "had_connections",
    "is_defect",
    "log_defect",
    "place_name",
    "place_window",
]

_log = structlog.get_logger(__name__)

#: The conversation channel kind's description, which planning is shown with the place
#: (ADR-0307 §6:1, ADR-0292 §8:1). No store holds a kind's description yet, so the thin
#: path states the chat's here.
CHAT_DESCRIPTION: Final = (
    "The hub's chat: a conversation with the user, on the devices they chose for it. "
    "A message you write is added to this conversation for the user to read."
)

#: The informational-event channel kind's description, shown with its place as the
#: chat's is (ADR-0292 §8:1); stated here for the same reason. The place takes no
#: message (ADR-0307 §3:8), which planning's instruction says up front.
EVENT_DESCRIPTION: Final = (
    "An event a source reported to the hub, such as a device changing state. No one is "
    "waiting on a reply, and nothing you write here reaches the user."
)

#: The bound on what a call's entry keeps of what its result showed, in characters
#: (ADR-0358 §11:4), where the composition root names none, as a test's path does; the
#: composition root sets its own.
SHOWED_CHARS: Final = 4000

_PLANNING_EXPIRED: Final = "the activation's deadline passed before the next round"
_AUTHORIZING_EXPIRED: Final = "the activation's deadline passed before the round was checked"
_ACTING_EXPIRED: Final = "the activation's deadline passed before the round's calls ran"
_RECALL_EXPIRED: Final = "the activation's deadline passed during recall's second run"
_RECALL_DIGEST_EXPIRED: Final = "the activation's deadline passed before recall's digest"
#: The error a failed recall digest's tolerated stage result carries (ADR-0308 §4:12).
_RECALL_DIGEST_FAILED: Final = "recall's digest failed, so planning could not read its records"
#: What a recall decision makes of its stage's entry (ADR-0281 §5), for the second run
#: as for the first (ADR-0308 §2:7).
_RECALL_STAGE_OUTCOMES: Final = {
    RecallOutcome.FOUND: StageOutcome.DONE,
    RecallOutcome.NOTHING_FOUND: StageOutcome.DONE,
    RecallOutcome.FAILED: StageOutcome.FAILED,
    RecallOutcome.TIMED_OUT: StageOutcome.TIMED_OUT,
}
#: What acting decided, as the durable record would have it, for a call that may have
#: happened.
_ACTED_OUTCOMES: Final = {
    ActedOutcome.DONE: ToolOutcome.SUCCEEDED,
    ActedOutcome.UNKNOWN: ToolOutcome.INDETERMINATE,
}
_GONE: Final = "the place took no message: the conversation is gone or refused it"

#: The search refusals that leave a search's outcome unknown: it may have reached the
#: provider, and an unknown outcome is reported as unknown (ADR-0312 §2, ADR-0306 §5:13).
_UNKNOWN_SEARCHES: Final = frozenset({"deadline_expired", "transport_failed"})

#: The capabilities planning is never offered, though a registry holds them: the clock,
#: since planning's input carries ``now`` (#2942). ``tools`` declares it (ADR-0048 §1),
#: and ``orchestration`` names it by its capability.
_NOT_OFFERED: Final = frozenset({"report_current_time"})

#: The place check's refusal where it gave no reason of its own.
_NOT_ALLOWED_THERE: Final = "the message may not go there"
#: ADR-0408 §3:2: what a ``request_approval``'s ``send_text`` call that cannot be read is
#: refused under, as planning says of any nested call it refuses.
_THE_CALL_ASKED: Final = "the call to approve: "


@dataclass(frozen=True, slots=True)
class _Holders:
    """Whose own the places a round reads are (ADR-0427 §3).

    Attributes:
        owned: Each place a person's own, with that person.
        unread: Each place whose holder could not be read (§3:4): no person's own, and a
            text into it that is no reply a broken call.
    """

    owned: dict[str, str] = field(default_factory=dict)
    unread: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class _Nowhere:
    """Why a ``send_text`` call can go nowhere, with the connections it may name (§9:2)."""

    reason: str


#: Why a call whose condition for running does not hold in its activation runs nothing
#: (ADR-0356 §4:4-§4:6), each the condition that decided whether it was offered before.
_NO_PERSON: Final = "this activation is no person's, so it has no profile or pins to change"
_NO_SPAWN: Final = "only an activation that may set a task runs the Task Scheduler's calls"
#: ADR-0361 §2:5: request_approval is refused in an activation that is no person's.
_NO_ONE_TO_ASK: Final = "this activation is no person's, so there is no one to ask for a yes"
_NO_RUNNING_VIEW: Final = (
    "running work is shown only to an activation whose author its place establishes, "
    "and this one's it does not"
)
_NO_AUTHORITY: Final = "a stop runs only on an input that carries the user's authority"
_NO_OFFER: Final = "no offer is open to this work, so there is none to answer"

#: Why a ``text`` call came back unknown: whether the place took it is not known.
_UNKNOWN_WRITE: Final = "whether the place took it is not known"

#: What a write's outcome tells of how a message went (ADR-0357 §3:2-§3:3).
_DELIVERY_STATUS: Final = {
    ToolOutcome.SUCCEEDED: DeliveryStatus.SENT,
    ToolOutcome.FAILED: DeliveryStatus.FAILED,
    ToolOutcome.INDETERMINATE: DeliveryStatus.UNKNOWN,
}
#: What a finished effect record's outcome is, as planning is shown a call's (ADR-0306 §6).
_EFFECT_OUTCOMES: Final = {
    ToolOutcome.SUCCEEDED: CallOutcomeKind.DONE,
    ToolOutcome.FAILED: CallOutcomeKind.NOT_DONE,
    ToolOutcome.INDETERMINATE: CallOutcomeKind.UNKNOWN,
}
_WRITE_OUTCOME: Final = {
    ToolOutcome.SUCCEEDED: CallOutcomeKind.DONE,
    ToolOutcome.FAILED: CallOutcomeKind.NOT_DONE,
    ToolOutcome.INDETERMINATE: CallOutcomeKind.UNKNOWN,
}

#: The activation whose round's calls are running, by what it holds of what it was given:
#: a search's records are handed to it as the search returns them (ADR-0309 §5:10).
_HOLDING: Final[contextvars.ContextVar[SuppliedRecords | None]] = contextvars.ContextVar(
    "phase_tools_holding", default=None
)

#: Where a pull's attribution is noted, by its call's decision id, for the digest that
#: reads its answer (ADR-0324 §2:4).
_ATTRIBUTING: Final[contextvars.ContextVar[MutableMapping[str, str] | None]] = (
    contextvars.ContextVar("phase_tools_attributing", default=None)
)


# --- the seams this module is handed ---------------------------------------------------


class MessageWriter(Protocol):
    """The place's writer: *send a message* (ADR-0293 §6:10-§6:13).

    Structurally the chat's :class:`~ai_assistant.orchestration.chat.ChatWriter`.
    """

    def fitted(self, conversation_id: str, message: NewMessage) -> NewMessage:
        """``message`` exactly as :meth:`send` records it, cut to what a read returns."""
        ...

    async def send(self, conversation_id: str, message: NewMessage) -> MessageReceipt | None:
        """Write one assistant message into a conversation, or ``None`` where it is gone."""
        ...


@dataclass(frozen=True, slots=True)
class Delivery:
    """What came of writing one message into a place, as its effect record finishes it.

    ADR-0306 §5:5's three outcomes: done, with the position the medium recorded it at;
    not done, with why; or unknown, where it may have reached the medium.

    Attributes:
        outcome: ``SUCCEEDED``, ``FAILED`` or ``INDETERMINATE``.
        position: Where the medium recorded it; present exactly on a message done.
        reason: Why it was not done; only on ``FAILED``.
        written: The text the place now holds of it, which the episode records as sent
            (ADR-0284 §4:1): the whole message where it was done, what reached the
            place of a message cut short, and ``None`` where nothing did.
    """

    outcome: ToolOutcome
    position: int | None = None
    reason: str | None = None
    written: str | None = None

    def __post_init__(self) -> None:
        """A position is a done message's, and a reason a not-done one's.

        Raises:
            ValueError: If either rides on another outcome.
        """
        if (self.position is not None) != (self.outcome is ToolOutcome.SUCCEEDED):
            msg = "a delivery carries a position exactly where the message is done"
            raise ValueError(msg)
        if self.reason is not None and self.outcome is not ToolOutcome.FAILED:
            msg = "only a message not done carries why"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class Fitted:
    """A round's text as a place would write it: whole, or cut to fit its bounds.

    Attributes:
        text: What the place would write.
        cut_off: Whether anything of the round's text was cut to fit, so its message
            is not shown whole (ADR-0321 §4:4's *shown*).
        shipped: Whether the text is one the code ships for every work alike, holding
            only values code sets, as the fixed *couldn't finish* message and the effects
            it lists are: hub code writes it inside the activation, so it takes the
            writing activation's score, the work's say and level as its message's, and
            the hub's stamp (ADR-0417 §6's row, ADR-0414 §5:1, §3:6).
        audience: The audience of the place it goes into, as its kind declares it, read
            when it is written (ADR-0393 §3:2): the score a ticket's text takes once the
            mark is kept (``on_a_yes``, ADR-0412 §5:5); every other text is scored the
            work's mark alone, never met with it (§6:1). ``None`` where no audience was
            attached, read as anyone, as the check of a send reads it.
        said: For a ticket's text (ADR-0408 §5:8), the say and level its tapper's voice
            alone gives it, at the tap's strength, which a place that records a say writes
            in place of the work's (ADR-0407 §10:2); ``None`` for every other text.
        on_a_yes: Whether it is a ticket's text, sent on its person's yes beyond the mark
            (ADR-0396 §4:7, §8:3's last limb), so its score is the place's audience.
    """

    text: str
    cut_off: bool = False
    shipped: bool = False
    audience: PeopleSet | None = None
    said: tuple[SayField, LevelField] | None = None
    on_a_yes: bool = False


class PlaceWriter(Protocol):
    """One place's writer, as the phases write an activation's message into it.

    The hub chat's conversation is one, through its chat writer; the Telegram line's
    chat is another (ADR-0323 §6). The message is claimed under its effect record before
    :meth:`deliver` is called, and finished with what it returns (ADR-0306 §5:3-§5:5);
    the writer holds its channel's rules and its bounds, before anything leaves
    (ADR-0292 §8:3) — a conversation's transcript bound is the conversation's, and a
    line that splits a long message cuts none (ADR-0323 §6:6).
    """

    def fitted(self, text: str) -> Fitted:
        """``text`` exactly as :meth:`deliver` would write it.

        Raises:
            OversizedValueError: If no non-blank prefix fits the place's bounds.
        """
        ...

    async def deliver(self, fitted: Fitted, *, effect_id: str) -> Delivery:
        """Write ``fitted``, claimed under ``effect_id``, and say what came of it.

        Raises:
            Exception: Only for what the writer could not class; the phases then
                finish the record unknown, since it may have been written.
        """
        ...


@dataclass(frozen=True, slots=True)
class PlaceTarget:
    """The place an activation's messages go into, and its writer (ADR-0306 §4:7).

    Attributes:
        channel: The input's channel, whose place this is; its effect records name the
            place by :func:`~ai_assistant.orchestration.channel_kinds.place_of`.
        writer: The place's writer.
    """

    channel: ChannelIdentity
    writer: PlaceWriter

    @property
    def place(self) -> str:
        """The place, as a message's effect record names it."""
        return place_of(self.channel)


def _work_home() -> RecordHome:
    """The home the running work's records take: whom the work is for gives it.

    Read off the work's state as it stands (``ActivationState.home``, ADR-0383 §4:1), as
    its episode's and its stories' are: its messages, and the effect records its calls
    and messages are claimed under (ADR-0386 §4:2, §5:1).

    Raises:
        RuntimeError: If no work is running, so a record has no home to carry.
    """
    state = active_state()
    if state is None:
        msg = "no work is running, so a record has no home to be written in"
        raise RuntimeError(msg)
    return state.home


def _work_score_at(home: RecordHome, at: datetime) -> Placement:
    """The score a record the running work writes in ``home`` at ``at`` carries (§4:3).

    ``ActivationState.score_at``: the home's people while ADR-0393 §4:4 holds, and the
    work's mark once it has ended.

    Raises:
        RuntimeError: If no work is running, so a record has no score to carry.
    """
    state = active_state()
    if state is None:
        msg = "no work is running, so a record has no score to be written with"
        raise RuntimeError(msg)
    return state.score_at(home, at)


def _work_sent_score(
    home: RecordHome, audience: PeopleSet | None, *, on_a_yes: bool = False
) -> Placement:
    """The score a message the running work sends into a place carries (ADR-0412 §6:1).

    ``ActivationState.sent_score``: the work's mark alone, and for a ticket's text, sent on
    a yes (``on_a_yes``), the place's audience, anyone where none was read (ADR-0412 §5:5,
    ADR-0396 §8:3's last limb). A round's own message is no call, so none goes on a yes.

    Raises:
        RuntimeError: If no work is running, so a message has no score to carry.
    """
    state = active_state()
    if state is None:
        msg = "no work is running, so a record has no score to be written with"
        raise RuntimeError(msg)
    return state.sent_score(
        home, PeopleSet.anyone() if audience is None else audience, on_a_yes=on_a_yes
    )


def _work_written() -> WriteScore:
    """What a record the running work writes now is scored from (ADR-0438 §3:1, §3:2).

    ``ActivationState.written_now``: the say and level it carries (ADR-0395 §5:6), the
    build's, and the activation's score as the write takes it in, read at one moment.

    Raises:
        RuntimeError: If no work is running, so a record has no say to carry.
    """
    state = active_state()
    if state is None:
        msg = "no work is running, so a record has no say to be written with"
        raise RuntimeError(msg)
    return state.written_now()


def _running_sight() -> Sight | None:
    """The running work's sight, or ``None`` where no work runs (ADR-0383 §7:7, §9:2).

    What acting is handed beside :func:`_running_home`: the effect records a round's
    calls are claimed, spent and finished in are written through the plan store bound to
    it, and a round none of whose calls gets a record needs none.
    """
    state = active_state()
    return None if state is None else state.sight


def _running_scores() -> Callable[[ToolCall, RecordHome, datetime], Score] | None:
    """The running work's scoring of the effect records its calls are claimed under.

    What acting is handed beside :func:`_running_home`, or ``None`` where no work runs: an
    effect record carries the activation's score when the call is claimed and the hub's
    stamp (ADR-0417 §6's plans row), by §9's conversion of the work's say and level as they
    stand at the claim (``ActivationState.said_now``) at the work's score at the claim's
    reading (``ActivationState.score_at``, ADR-0393 §4:3, §4:4), taken together with the
    activation's score as it stands at the claim (ADR-0438 §3:1, ``WriteScore.at``). A
    ticket's treatment of the call (``ActivationState.call_said``) is the check's, and
    chooses none of the record's stamps: a confirmation clears no voice and removes no stamp
    (ADR-0414 §5:2).
    """
    state = active_state()
    if state is None:
        return None

    def claimed(_call: ToolCall, home: RecordHome, at: datetime) -> Score:
        return with_hubs_stamp(state.written_now().at(state.score_at(home, at)))

    return claimed


def _running_carried() -> Callable[[], Score] | None:
    """How the running work's activation's score is read as its writes take it in.

    ``ActivationState.carried_score`` (ADR-0438 §3:3), carried into the task a round's
    tidy-ups run in, so the summary each writes carries it when written (§6:1); ``None``
    where no work runs.
    """
    state = active_state()
    return None if state is None else state.carried_score


def _running_home() -> RecordHome | None:
    """The running work's home, or ``None`` where no work is running (ADR-0383 §4:1).

    What acting is handed for the records a round's calls are claimed under: a round
    none of whose calls gets a record needs none.
    """
    state = active_state()
    return None if state is None else state.home


@dataclass(frozen=True, slots=True)
class _ConversationWriter:
    """The hub chat's writer, as a :class:`PlaceWriter` for one conversation.

    The conversation store's answers, read as ADR-0306 §5:5's outcomes: a store fault
    is unknown, since whether it recorded is not known; a conversation gone, or one
    that refused the message, is not done; and a message recorded is done, at its
    position.

    **The message takes the home of the work writing it** (ADR-0383 §4:1, ADR-0386
    §4:2): whom the running work is for gives it, read off the work's state as it
    stands (``ActivationState.home``), as its episode's and its stories' are. Its
    conversation's home is not read. A work whose home no write may carry, one for a
    person the hub knows but does not admit, writes no message: it is not done, with
    nothing written, never unknown (ADR-0383 §2:3, §4:1).

    **Into one of the work's own places outside the filter, into any other through its
    sight**: the chat writer decides which from the work's inputs (ADR-0387 §2:4, §3:1,
    §3:2), so a place the work's sight does not see, and that is not its own, is gone to
    it. **The position the conversation recorded the message at is delivery
    bookkeeping**: it goes into the work's effect record alone, and reaches no stage,
    model or surface (§3:4).
    """

    writer: MessageWriter
    conversation_id: str

    def fitted(self, text: str) -> Fitted:
        """``text`` cut to the transcript's bound, then to the writer's (ADR-0293 §4:7)."""
        message = self._message(text)
        return Fitted(text=message.text, cut_off=message.cut_off)

    @staticmethod
    def _home() -> RecordHome:
        """The home the running work's message takes: whom the work is for gives it (§4:1).

        Raises:
            RuntimeError: If no work is running, so the message has no home to carry.
        """
        return _work_home()

    def _message(self, text: str) -> NewMessage:
        cut = len(text) > TRANSCRIPT_MESSAGE_MAX_CHARS
        return self.writer.fitted(
            self.conversation_id,
            NewMessage(
                author=MessageAuthor.ASSISTANT,
                # Fitted at the widest score a write can carry, so the one the delivery
                # writes, read later, can only make the record smaller: what is reported
                # delivered is what the transcript holds.
                score=WIDEST_STAMPS,
                text=text[:TRANSCRIPT_MESSAGE_MAX_CHARS],
                cut_off=cut,
            ),
        )

    async def deliver(self, fitted: Fitted, *, effect_id: str) -> Delivery:
        # ADR-0350 §12:9: the transcript records with the message the effect record it was
        # claimed under, so whether it was sent is read after a restart, never guessed.
        home = self._home()
        if not home_may_be_written(home):
            # ADR-0383 §2:3, §4:1: the store would refuse it before any write, so it is
            # known that nothing was written: not done, never unknown.
            _log.info("phase_message_unwritten", stage="acting", reason="home_refused")
            return Delivery(ToolOutcome.FAILED, reason=_GONE)
        # ADR-0412 §6:1: a message the work sends, its mark alone once the mark is kept,
        # and a ticket's text the place's audience (§5:5); its home's people while not
        # (ADR-0393 §4:4).
        placement = _work_sent_score(home, fitted.audience, on_a_yes=fitted.on_a_yes)
        # ADR-0395 §3, §5:6: a message the work sends takes the work's say and level when
        # written, by §9:3's conversion (ADR-0417 §6's row), taken together with the
        # activation's score as it stands (ADR-0438 §3:1). Text the code ships, the
        # *couldn't finish* message, takes the same as its own message's, and the hub's
        # stamp (ADR-0417 §6's row, ADR-0414 §5:1, §3:6); no stamp carries a home (ADR-0431
        # §2:2), so its derived home is its score's, as the work's message's is (§2:1). A
        # ticket's text keeps the build's score as built, its tapper's voice alone
        # (ADR-0407 §10:2, ADR-0408 §5:8), until PO builds ADR-0420 §5:4 (ADR-0438 §4:2).
        if fitted.shipped:
            score = with_hubs_stamp(_work_written().at(placement))
        elif fitted.on_a_yes or fitted.said is not None:
            say, level = _work_written().said if fitted.said is None else fitted.said
            score = converted_score(say, level, placement)
        else:
            score = _work_written().at(placement)
        try:
            # Fitted again with the score it is written with: a score carrying the
            # activation's (ADR-0438 §3:1) can cost more than the widest the first fit
            # measured, so what is reported written is what the transcript holds.
            message = self.writer.fitted(
                self.conversation_id,
                NewMessage(
                    author=MessageAuthor.ASSISTANT,
                    score=score,
                    text=fitted.text,
                    cut_off=fitted.cut_off,
                    effect_id=effect_id,
                ),
            )
        except OversizedValueError:
            # No prefix fits beside that score: nothing is written, so not done.
            _log.info("phase_message_unwritten", stage="acting", reason="oversized")
            return Delivery(ToolOutcome.FAILED, reason=_GONE)
        try:
            receipt = await self.writer.send(self.conversation_id, message)
        except ConversationStoreError:
            # Whether the store recorded it is not known: unknown, with no position.
            _log.warning("phase_message_unwritten", stage="acting", reason="store_failed")
            return Delivery(ToolOutcome.INDETERMINATE)
        if (
            receipt is None
            or receipt.outcome is not SendOutcome.RECORDED
            or receipt.position is None
        ):
            _log.info("phase_message_unwritten", stage="acting", reason="place_gone")
            return Delivery(ToolOutcome.FAILED, reason=_GONE)
        return Delivery(ToolOutcome.SUCCEEDED, position=receipt.position, written=message.text)


class PhasePass(Protocol):
    """What a phase stage reads of the pass's working set (ADR-0280 §3).

    The engine's working set satisfies it: the pass's deadline and audience posture,
    the windows stage's decision, recall's first decision, the understanding the
    understanding stage recorded, what that phase fetched for the windows, the
    candidate stories it was shown, and the phases' own part, :class:`PhaseWorking`.
    """

    @property
    def deadline(self) -> float:
        """The pass's deadline, on the running loop's clock."""

    @property
    def supply(self) -> TurnSupply:
        """The pass's audience posture, which recall and every fetch filter by."""

    @property
    def windows(self) -> Windows | None:
        """The windows stage's decision, where it made one (ADR-0282 §3)."""

    @property
    def recalled(self) -> Recalled | None:
        """Recall's first decision, where it made one (ADR-0281 §6)."""

    @property
    def understanding(self) -> ActivationUnderstanding | None:
        """The understanding version the stage recorded, where it recorded one."""

    @property
    def understanding_fetch(self) -> Fetched | None:
        """The window's and recall's records the understanding phase fetched by id."""

    @property
    def story_candidates(self) -> Candidates | None:
        """The candidate stories the understanding phase was shown (ADR-0300 §6:1)."""

    @property
    def phases(self) -> PhaseWorking | None:
        """The phases' working set, where the pass runs them."""


# --- the capabilities --------------------------------------------------------------------


class PhaseTools:
    """The thin path's registry and invoker over the deployment's (ADR-0309 §4:2).

    Structurally a :class:`~ai_assistant.core.protocols.ToolRegistry` and a
    :class:`~ai_assistant.core.protocols.ToolInvoker`. The registry answers what the
    deployment's answers, and also each own-records declaration it is handed, such as
    remembering, the configured search's declaration and the configured forecast read's,
    so authorizing's selection reaches them. Neither of the last two is in the
    deployment's registry (ADR-0231 §5, ADR-0260 §1:4, ADR-0324 §5:5): each is offered
    beside the registry's capabilities here, the forecast read as the search is (§5:4).
    The invoker sends a search call to the ``WebSearcher``, a forecast read to the
    ``Forecaster`` (the weather pull, ADR-0324 §5), and every other call to the
    deployment's invoker. A call to the assistant's own records never reaches it: acting
    runs those directly (ADR-0306 §3:3).

    **The arguments the hub fills.** A connected account's destination is the hub's,
    never a model's: the search's ``origin`` is its searcher's own proposal, and a
    registered tool's, such as the booking act's, is the configured value ``fills``
    names. Planning is offered each capability without them, as it is offered none the
    declaration names in ``system_supplied`` (ADR-0306 §2:10), and they are filled
    before authorizing selects and rules. **The forecast read takes no argument planning
    writes** beyond the *looking for* the hub adds (ADR-0324 §3:1): its origin and its
    coordinate are all the forecaster's own proposal (``Forecaster.request``), so no
    place crosses the planning seam (§3:4, ADR-0260 §3:2).

    **A pull's answer is attributed by the hub** (ADR-0324 §2:4, §5:3). A forecast read
    that brought records back notes, under its call's decision, its channel and its
    author — the forecaster's ``name``, and the provider, a service, claimed, as of the
    ``reported_at`` the provider declared — where a :meth:`holding` scope is open, so the
    digest reading it is given them as the hub's attribution, never from its text.
    """

    def __init__(  # noqa: PLR0913 — the deployment's pair, the added declarations, the searcher, the forecaster, and the two ways the hub fills an argument
        self,
        *,
        registry: ToolRegistry,
        invoker: ToolInvoker,
        own_records: Sequence[ToolDefinition] = (),
        searcher: WebSearcher | None = None,
        forecaster: Forecaster | None = None,
        search_query: str = "query",
        fills: Mapping[str, Mapping[str, FrozenJson]] | None = None,
    ) -> None:
        """Wire the pair over the deployment's.

        Args:
            registry: The deployment's registry.
            invoker: The deployment's invoker, the same object in production.
            own_records: The declarations of capabilities on the assistant's own
                records, which no registry holds.
            searcher: The configured search, or ``None`` where no account is connected.
            forecaster: The configured forecast read, the weather pull's sensor
                (ADR-0324 §5:1), or ``None`` where no provider is configured.
            search_query: The one argument of the search planning writes; the hub
                fills every other from the searcher's own proposal.
            fills: For a registered capability, the arguments the hub fills and their
                configured values, such as a connected account's destination.
        """
        self._registry = registry
        self._invoker = invoker
        self._own_records = tuple(own_records)
        self._searcher = searcher
        self._forecaster = forecaster
        self._search_query = search_query
        self._fills = {
            capability: dict(arguments) for capability, arguments in (fills or {}).items()
        }
        self._search: ToolDefinition | None = None
        self._forecast: ToolDefinition | None = None

    def add_own_records(self, declarations: Sequence[ToolDefinition]) -> None:
        """Advertise further declarations on the assistant's own records.

        For capabilities wired once the store they write is known: the person model's
        calls, attached where the engine is handed a person-model store (ADR-0338 §11:2).

        Args:
            declarations: The further declarations.

        Raises:
            ValueError: If one names a capability already advertised here.
        """
        held = {str(one.capability) for one in self._own_records}
        if any(str(one.capability) in held for one in declarations):
            msg = "a capability on the assistant's own records is declared once"
            raise ValueError(msg)
        self._own_records = (*self._own_records, *declarations)

    async def search_declaration(self) -> ToolDefinition | None:
        """The configured search's declaration, as its searcher proposes it, or ``None``.

        Read from the searcher's own proposal, once: the declaration a deployment
        registered carries its configured cost (ADR-0236 §1), so no copy is made here.
        """
        if self._search is None and self._searcher is not None:
            proposed = await self._searcher.request(self._search_query)
            if proposed is not None:
                self._search = proposed.tool
        return self._search

    async def forecast_declaration(self) -> ToolDefinition | None:
        """The configured forecast read's declaration, as its forecaster proposes it.

        Read from the forecaster's own proposal, once, as the search's is: the
        declaration a deployment registered carries its configured cost (ADR-0236 §1),
        so no copy is made here. ``None`` where no forecaster is configured, or where it
        proposes no read, which is a configuration fact (ADR-0260 §4).
        """
        if self._forecast is None and self._forecaster is not None:
            proposed = await self._forecaster.request()
            if proposed is not None:
                self._forecast = proposed.tool
        return self._forecast

    async def _extra(self) -> list[ToolDefinition]:
        search = await self.search_declaration()
        forecast = await self.forecast_declaration()
        configured = tuple(one for one in (search, forecast) if one is not None)
        return [*self._own_records, *configured]

    async def get(self, tool_id: str) -> ToolDefinition | None:
        """The definition registered as ``tool_id``, the added ones included."""
        for one in await self._extra():
            if str(one.id) == tool_id:
                return one
        return await self._registry.get(tool_id)

    async def find(self, capability: str) -> list[ToolDefinition]:
        """Every tool advertising ``capability``, ordered by id, the added ones included."""
        found = [one for one in await self._extra() if str(one.capability) == capability]
        found.extend(await self._registry.find(capability))
        return sorted(found, key=lambda one: str(one.id))

    async def capabilities(self) -> tuple[str, ...]:
        """Every advertised capability, sorted and de-duplicated."""
        names = {str(one.capability) for one in await self._extra()}
        names.update(await self._registry.capabilities())
        return tuple(sorted(names))

    async def all_tools(self) -> list[ToolDefinition]:
        """Every definition, ordered by id, the added ones included."""
        every = [*await self._extra(), *await self._registry.all_tools()]
        return sorted(every, key=lambda one: str(one.id))

    async def offered(self, capabilities: Sequence[str]) -> tuple[ToolDefinition, ...]:
        """The declarations planning is offered, for the named capabilities (§4:2).

        Each is offered without the arguments the hub fills, which planning's offer
        leaves out as it leaves out any argument the declaration names in
        ``system_supplied`` (ADR-0306 §2:10). A capability no tool satisfies is not
        offered.
        """
        search = await self.search_declaration()
        forecast = await self.forecast_declaration()
        offered: list[ToolDefinition] = []
        for name in capabilities:
            for one in await self.find(name):
                if search is not None and one == search:
                    hidden = _properties(one) - {self._search_query}
                elif forecast is not None and one == forecast:
                    # ADR-0364 §12:1-§12:2: the origin is the hub's, a system-supplied
                    # argument of the offer, filled by the hub before authorizing as the
                    # search's is; the coordinates are planning's.
                    hidden = _properties(one) - {_LATITUDE_ARGUMENT, _LONGITUDE_ARGUMENT}
                else:
                    # ADR-0364 §8:2: the member an add or a remove names, written by
                    # planning's check from ``member``, is no argument the model names.
                    hidden = set(self._fills.get(name, {})) | (MEMBER_WRITTEN & _properties(one))
                offered.append(_without(one, hidden))
        return tuple(offered)

    async def filled(self, call: ProposedCall) -> ProposedCall:
        """``call`` with the arguments the hub fills.

        A search's are its searcher's proposal for the query planning wrote, so its
        ``origin`` is the connected account's and never a model's; a forecast read's are
        its forecaster's proposal whole, the origin and the configured coordinate
        (ADR-0324 §3:4); any other's are the configured ``fills``. Whatever else planning
        wrote is kept, so an argument the tool does not take still fails its schema at
        authorizing, and an argument the hub fills is the hub's value whatever planning
        wrote for it. A search whose query is missing is handed on as it was, and
        authorizing finds it fits no tool.
        """
        search = await self.search_declaration()
        forecast = await self.forecast_declaration()
        filled: Mapping[str, FrozenJson] | None = self._fills.get(call.name)
        if (
            search is not None
            and self._searcher is not None
            and call.name == str(search.capability)
        ):
            query = call.arguments.get(self._search_query)
            proposed = None if not isinstance(query, str) else await self._searcher.request(query)
            filled = None if proposed is None else proposed.parameters
        elif (
            forecast is not None
            and self._forecaster is not None
            and call.name == str(forecast.capability)
        ):
            proposal = await self._forecaster.request()
            filled = None if proposal is None else _forecast_filled(proposal.parameters)
        if not filled:
            return call
        arguments: dict[str, FrozenJson] = {**call.arguments, **filled}
        return ProposedCall(call_id=call.call_id, name=call.name, arguments=arguments)

    @staticmethod
    @contextlib.contextmanager
    def holding(
        supplied: SuppliedRecords, attributions: MutableMapping[str, str] | None = None
    ) -> Iterator[None]:
        """Hand every search and forecast read run inside this scope's records to ``supplied``.

        The glue opens it around acting for a round, so the records a search or a
        forecast read returns are held by the activation that ran it, as the call
        returns them, before they are rendered to text (ADR-0309 §5:10). A forecast
        read's attribution is noted in ``attributions`` under its call's decision id
        (ADR-0324 §2:4).

        Args:
            supplied: The activation's record of what it was given or obtained.
            attributions: Where a pull's attribution is noted, by decision id, or
                ``None`` where nothing reads them.

        Yields:
            Nothing: the scope is the context it runs in.
        """
        token = _HOLDING.set(supplied)
        noted = _ATTRIBUTING.set(attributions)
        try:
            yield
        finally:
            _ATTRIBUTING.reset(noted)
            _HOLDING.reset(token)

    async def invoke(self, call: ToolCall, *, timeout: timedelta) -> ToolResult:  # noqa: ASYNC109 — the seam owns the deadline (ADR-0029 §4)
        """Invoke ``call`` through its searcher, its forecaster or the invoker.

        A search goes to its searcher, a forecast read to its forecaster, and any other
        call to the deployment's invoker. A search's or a forecast read's records are
        memory records the call returned, so they are handed to the activation running
        it, where a :meth:`holding` scope is open, before they become the result's texts.
        """
        forecast = await self.forecast_declaration()
        if forecast is not None and self._forecaster is not None and call.request.tool == forecast:
            return await self._forecast_read(self._forecaster, call, timeout=timeout)
        search = await self.search_declaration()
        if search is None or self._searcher is None or call.request.tool != search:
            return await self._invoker.invoke(call, timeout=timeout)
        outcome = await self._searcher.search(call, timeout=timeout)
        if (supplied := _HOLDING.get()) is not None:
            supplied.obtained(outcome.records)
        return _searched(outcome)

    @staticmethod
    async def _forecast_read(
        forecaster: Forecaster,
        call: ToolCall,
        *,
        timeout: timedelta,  # noqa: ASYNC109 — the seam owns the deadline (ADR-0241 §1, ADR-0324 §8:1)
    ) -> ToolResult:
        """The weather pull: ``call`` sent to ``Forecaster.read`` (ADR-0324 §5:4).

        Under the call's own deadline, which the forecaster enforces: at it the read is
        cut short and its outcome is unknown (§8:1), so nothing it would have answered
        later reaches the activation (§8:2). Its records are handed to the activation,
        and its attribution is noted under the call's decision, where a
        :meth:`holding` scope is open.
        """
        named = [
            name
            for name in (_LATITUDE_ARGUMENT, _LONGITUDE_ARGUMENT)
            if name in call.request.parameters
        ]
        if len(named) == 1:
            # ADR-0364 §12:2, ADR-0357 §5:6: both or neither is the tool's check when called.
            return ToolResult(
                outcome=ToolOutcome.FAILED,
                failure=ToolFailure(
                    kind=ToolFailureKind.INVALID_REQUEST,
                    message="give both the latitude and the longitude of a place, or neither",
                ),
            )
        outcome = await forecaster.read(call, timeout=timeout)
        if (supplied := _HOLDING.get()) is not None:
            supplied.obtained(outcome.records)
        if (attributions := _ATTRIBUTING.get()) is not None:
            attributions[call.decision.id] = _forecast_attribution(
                forecaster.name, outcome.reported_at
            )
        return _forecasted(outcome)


#: A forecast read's coordinates, as ``tools``' declaration names them, which this package
#: cannot import: planning's to give, both or neither (ADR-0364 §12:2).
_LATITUDE_ARGUMENT: Final = "latitude"
_LONGITUDE_ARGUMENT: Final = "longitude"


def _forecast_filled(proposal: Mapping[str, FrozenJson]) -> dict[str, FrozenJson]:
    """What the hub fills in a forecast read (ADR-0364 §12:1-§12:2).

    Its origin alone. Planning's own coordinates are what the call sends, so they are
    kept, one of them alone as it is, and the forecast read comes back saying both or
    neither; where it gave neither, the forecaster reads its configured place, whose
    coordinates are never written into the call, so no ticket or card shows them to
    planning (§12:3).
    """
    coordinates = (_LATITUDE_ARGUMENT, _LONGITUDE_ARGUMENT)
    return {name: value for name, value in proposal.items() if name not in coordinates}


def _forecast_attribution(channel: str, reported_at: datetime | None) -> str:
    """The hub's attribution of a forecast read's answer (ADR-0324 §2:4, §5:3).

    Its channel, the weather channel the forecaster's ``name`` identifies (§5's table),
    and its author: a service, the provider, claimed and not established, written when
    the provider reported it. Stated from the hub's own data and never from the
    answer's text (ADR-0292 §5:1, §5:8).
    """
    when = "" if reported_at is None else f", as of {reported_at.astimezone(UTC).isoformat()}"
    return (
        f"outside content: the weather channel {json.dumps(channel)}; its author is a "
        f"service, the forecast provider, claimed and not established, and it is what the "
        f"provider reported{when}"
    )


def _forecasted(outcome: ForecastOutcome) -> ToolResult:
    """A forecast read's outcome as a call's result: its records' texts, or why none.

    **The outcome is the one the forecaster's ledger completion records**, so an effect
    record a call under an approval gets carries the outcome its invocation completed
    with (ADR-0306 §5:8, ADR-0321 §4:10), and the two records never disagree. An answer
    the provider gave completed the call, whether or not it is one this system carries
    — a day described, none described, or no instant declared — so it is done, its
    texts the records it minted, none for a refusal. A read cut short by its deadline
    may have reached the provider, so its outcome is unknown (ADR-0324 §8:1). A call
    that did not complete as a call is not done. The forecaster states the same mapping
    for its ledger completion, and each subsystem's tests pin the same table.
    """
    refusal = outcome.refusal
    if refusal is None or refusal in _COMPLETED_FORECASTS:
        texts: list[FrozenJson] = [record.content for record in outcome.records]
        return ToolResult(outcome=ToolOutcome.SUCCEEDED, output=texts)
    if refusal is ForecastRefusal.DEADLINE_EXPIRED:
        return ToolResult(
            outcome=ToolOutcome.INDETERMINATE,
            failure=ToolFailure(
                kind=ToolFailureKind.TIMED_OUT, message="the forecast read ran out of time"
            ),
        )
    kind = (
        ToolFailureKind.UNAVAILABLE
        if refusal is ForecastRefusal.TRANSPORT_FAILED
        else ToolFailureKind.REFUSED
    )
    failure = ToolFailure(kind=kind, message=f"the forecast read was refused: {refusal.value}")
    return ToolResult(outcome=ToolOutcome.FAILED, failure=failure)


#: The forecast refusals of a call that completed: the provider answered, and what it
#: answered is not something this system carries.
_COMPLETED_FORECASTS: Final = frozenset({ForecastRefusal.NO_RESULT, ForecastRefusal.UNATTESTED})


def _properties(tool: ToolDefinition) -> set[str]:
    """The argument names a declaration's schema lists."""
    properties = tool.model_dump()["parameters_schema"].get("properties") or {}
    return {str(name) for name in properties}


def _without(tool: ToolDefinition, hidden: set[str]) -> ToolDefinition:
    """``tool`` as planning is offered it: the ``hidden`` arguments are the hub's to fill.

    A copy for planning's offer alone, never ruled on: authorizing selects and the
    policy rules on the registered declaration (ADR-0029 §2).
    """
    added = tuple(sorted(hidden - set(tool.system_supplied)))
    if not added:
        return tool
    return tool.model_copy(update={"system_supplied": (*tool.system_supplied, *added)})


def _searched(outcome: SearchOutcome) -> ToolResult:
    """A search's outcome as a call's result: its records' texts, or why there are none.

    A search that came back with no result completed, with nothing in it; one cut
    short, at the deadline or mid-exchange, may have reached the provider, so its
    outcome is unknown; any other refusal is not done.
    """
    if outcome.refusal is None or outcome.refusal.value == "no_result":
        texts: list[FrozenJson] = [record.content for record in outcome.records]
        return ToolResult(outcome=ToolOutcome.SUCCEEDED, output=texts)
    kind = (
        ToolFailureKind.REFUSED
        if outcome.refusal.value == "spend_refused"
        else ToolFailureKind.UNAVAILABLE
    )
    failure = ToolFailure(kind=kind, message=f"the search was refused: {outcome.refusal.value}")
    if outcome.refusal.value in _UNKNOWN_SEARCHES:
        return ToolResult(outcome=ToolOutcome.INDETERMINATE, failure=failure)
    return ToolResult(outcome=ToolOutcome.FAILED, failure=failure)


# --- the story views ---------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Reread:
    """What a work's exchange showed, read again before a report (ADR-0359, ADR-0360)."""

    still_held: frozenset[str] | None = None
    matters: dict[str, StorySummaryState | None] = field(default_factory=dict)
    meanings: Mapping[str, str] = field(default_factory=dict)
    ended: dict[str, EpisodicMemory | None] = field(default_factory=dict)
    person: PersonNow | None = None
    members: dict[str, int] = field(default_factory=dict)
    summary_scores: dict[str, Recorded] = field(default_factory=dict)


@dataclass(frozen=True)
class _RunningMeanings(Mapping[str, str]):
    """Each running work's latest meaning, read as it is looked up (ADR-0360 §3:1).

    Held on the round's inputs and read when its request is rendered, after every read
    the report awaits, so a work whose re-run is found owed meanwhile shows none: from
    then until its second pass records a version, its latest is one its re-run replaces
    (ADR-0404 §3:2, :attr:`~ai_assistant.orchestration.activation_state.ActivationState.
    meaning_replaced`). A work with no version shows none.
    """

    states: Mapping[str, ActivationState]

    def __getitem__(self, activation_id: str) -> str:
        state = self.states[activation_id]
        if not state.understanding or state.meaning_replaced:
            raise KeyError(activation_id)
        return state.understanding[-1].meaning

    def __iter__(self) -> Iterator[str]:
        return (one for one in self.states if one in self)

    def __len__(self) -> int:
        return sum(1 for _ in self)


class StoryReads:
    """What planning is shown of stories, read under the pass's audience (ADR-0307 §6:1).

    It holds the holder that binds the story store, the memory store the episodes are
    read from and the plan store the effect records are read from to a pass's sight
    (ADR-0383 §9:1), the short views' reader, and how many of a story's episodes are
    shown. Every read is of those stores bound to the sight it is handed (§7:7), so a
    story the sight does not see is one the store does not hold: no view shows it, and a
    story read naming it is told what one naming a story never written is (§8:2). It
    reads; it writes nothing and calls no model.
    """

    def __init__(
        self,
        *,
        stores: BoundStores,
        short_views: StoryCandidates,
        episodes: int,
    ) -> None:
        """Wire the reads to their stores.

        Args:
            stores: The holder giving the story store, the memory store the stories'
                episodes are fetched from and the plan store holding the effect records
                (ADR-0306 §6), each bound to a pass's sight; built with a plan store.
            short_views: The short views' reader, understanding's (ADR-0300 §6:2).
            episodes: How many of a story's latest episodes are shown, and of the
                episodes newer than its summary (#2589's numbers).

        Raises:
            ValueError: If ``episodes`` is below 1.
        """
        if episodes < 1:
            msg = "a story view shows at least one episode"
            raise ValueError(msg)
        self._stores = stores
        self._short = short_views
        self._episodes = episodes
        # ADR-0394 §6:1: the engine's mode, by which a story read decides what it shows;
        # and ADR-0397 §7:1's, held as ADR-0457 §3:1 keeps it, which no read decides by.
        self._cut_mode = CutMode.COUNT
        self._say_check = SayCheckMode.COUNT

    async def read(  # noqa: PLR0913 — the activation, its sight, its understanding, the audience, the notes' bar and the deadline
        self,
        activation_id: str,
        *,
        sight: Sight,
        understanding: ActivationUnderstanding | None,
        audience: TurnSupply,
        owner_records: bool,
        deadline: float | None = None,
    ) -> PlanningStories:
        """The views of the activation's stories, and of the stories understanding cited.

        Args:
            activation_id: The activation.
            sight: The sight the pass carries, which binds every read (ADR-0383 §7:7).
            understanding: Its latest recorded understanding, whose ``story``
                referents name the stories cited (ADR-0304 §8).
            audience: The pass's audience posture, which admits the episodes.
            owner_records: Whether a record placed for the owner alone may be shown,
                which decides the summaries and the notes (ADR-0304 §4) while the cut
                counts; where it decides, the posture's half is ``audience``'s
                (ADR-0394 §5, :func:`~ai_assistant.orchestration.story_privacy.story_visibility`).
            deadline: The pass's deadline on the running loop's clock, within which each
                summary version's score is read for the count (ADR-0394 §2:1, §6:2).

        Returns:
            The views, or none with ``unreadable`` set where the story store or the
            plan store could not be read.

        Raises:
            MemoryStoreError: If the episodes cannot be read, as planning's own fetch.
        """
        visibility = story_visibility(
            deciding=self._cut_mode is CutMode.DECIDE,
            owner_records=owner_records,
            audience=audience,
        )
        member = StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation_id)
        # ADR-0394 §6:2: one allowance for every score this read takes for the count.
        until = reads_until(deadline)
        try:
            belongs = [
                header.story_id
                for header in await self._stores.stories(sight).stories_of(member)
                if header.merged_into is None
            ]
            views = [
                view
                for story_id in belongs
                if (
                    view := await self._story(
                        story_id,
                        sight,
                        audience,
                        visibility,
                        scored=True,
                        until=until,
                    )
                )
                is not None
            ]
            shown = {*belongs, *(one.story_id for view in views for one in view.inherited)}
            cited = await self._short.short_views(
                [story_id for story_id in _cited(understanding) if story_id not in shown],
                sight=sight,
                audience=audience,
                visibility=visibility,
                scored_until=until,
            )
        except StoryStoreError, PlanningError:
            _log.warning("planning_stories_unreadable", stage="planning")
            return PlanningStories(unreadable=True)
        _log.info("planning_stories", stage="planning", stories=len(views), cited=len(cited))
        return PlanningStories(stories=tuple(views), cited=cited)

    async def members(self, story_ids: Sequence[str], *, sight: Sight) -> dict[str, int]:
        """How many members each story holds now, by its view's count; one gone is left out.

        One the pass's ``sight`` does not see is one the store does not hold (ADR-0383
        §8:2), and is left out as one gone is.

        Raises:
            StoryStoreError: If the story store cannot be read.
        """
        stories = self._stores.stories(sight)
        counts: dict[str, int] = {}
        for story_id in story_ids:
            page = await stories.view(story_id, limit=1)
            if page is not None:
                counts[story_id] = page.member_count
        return counts

    async def states(
        self, story_ids: Sequence[str], *, sight: Sight
    ) -> dict[str, StorySummaryState | None]:
        """Each story's summary state as the store holds it now, or ``None`` where it is gone.

        What the news compares a matter planning was shown against (ADR-0356 §5:5, as the
        owner's ruling widens it). It reads the store, bound to the pass's ``sight``, and
        nothing else: a story the sight does not see is ``None``, as one gone is (ADR-0383
        §8:2).

        Raises:
            StoryStoreError: If the story store cannot be read.
        """
        stories = self._stores.stories(sight)
        return {story_id: await stories.current_summary(story_id) for story_id in story_ids}

    async def summary_scores(
        self,
        states: Mapping[str, StorySummaryState | None],
        *,
        sight: Sight,
        deadline: float | None,
    ) -> dict[str, Recorded]:
        """The score, say and level of the version that wrote each summary ``states`` hold.

        Read for the count (ADR-0394 §2:1, ADR-0395 §5:3).

        ADR-0394 §2:1: what the news shows of a rewritten summary is read from that
        version. Each read within ``deadline`` as
        :func:`~ai_assistant.orchestration.story_links.summary_score` reads it; a story
        with no summary has none.
        """
        stories = self._stores.stories(sight)
        until = reads_until(deadline)
        return {
            story_id: await summary_score(stories, story_id, state.summary.version, until=until)
            for story_id, state in states.items()
            if state is not None and state.summary is not None
        }

    async def view(
        self,
        story_id: str,
        *,
        sight: Sight,
        audience: TurnSupply,
        owner_records: bool,
        older_page: int = 1,
    ) -> PlanningStory | None:
        """One story's full view, read as the views of the activation's stories are.

        The full view a story read returns (ADR-0307 §6:6, ADR-0300 §10:6), under the
        same placement (§6:4): the summary and notes by whether a record placed for the
        owner alone may be shown, the episodes and where the matter stands by the
        audience predicate. It also shows one page of the story's older notes, those a
        tidy-up has taken in, newest first (#2893), under the notes' placement: where
        no note may be shown, they are not read.

        Args:
            story_id: The story.
            sight: The sight the pass carries, which binds every read (ADR-0383 §7:7).
            audience: The pass's audience posture, which admits the episodes.
            owner_records: Whether a record placed for the owner alone may be shown.
            older_page: Which page of the older notes to show, the newest page 1.

        Returns:
            The view, or ``None`` where the store does not hold the story.

        Raises:
            StoryStoreError: If the story store cannot be read, or the story was written
                while its notes were read, every time they were read.
            PlanningError: If the plan store cannot be read.
            MemoryStoreError: If the story's episodes cannot be read.
        """
        return await self._story(
            story_id,
            sight,
            audience,
            # ADR-0394 §5: the posture's half where the cut decides, as a fetch's, which
            # the cut leaves whole (§2:4).
            story_visibility(
                deciding=self._cut_mode is CutMode.DECIDE,
                owner_records=owner_records,
                audience=audience,
            ),
            older_page=older_page,
            # ADR-0394 §2:1, §6:2: what a story read shows is counted as a fetch's, its
            # scores read within one allowance; a look-up holds no pass deadline.
            scored=True,
            until=reads_until(None),
        )

    def attach_cut_mode(self, mode: CutMode, *, say_check: SayCheckMode) -> None:
        """Decide a story read's posture by the engine's mode (ADR-0394 §6:1).

        The check's mode, its phases' authorizer's (ADR-0397 §7:1), is handed and held as
        ADR-0457 §3:1 keeps this member, with the one value production passes; from
        PI-b3b no story read decides by it. On ``main`` it decided whether a task's work
        fetched what is below its floor (ADR-0398 §5:1), by the people limb PI-b3b
        removes over the blocks a bound store returns (ADR-0449 §5:2).
        """
        self._cut_mode = mode
        self._say_check = say_check

    async def _story(  # noqa: PLR0913 — the story, the sight, the audience, the visibility, the page, and the count's read and its deadline
        self,
        story_id: str,
        sight: Sight,
        audience: TurnSupply,
        visibility: StoryVisibility,
        *,
        older_page: int | None = None,
        scored: bool = False,
        until: float | None = None,
    ) -> PlanningStory | None:
        """One story's view, or ``None`` where the store no longer holds it.

        With ``older_page``, a full view: it also carries that page of the older notes.
        With ``scored``, the people of what it shows are read for the count (ADR-0394
        §2:1): its summary version's score, its reads stopping at ``until``, and those of
        what its standing is built from.

        Raises:
            StoryStoreError: If the story store cannot be read, or, for a full view, the
                story was written while its notes were read, every time they were read.
        """
        stories = self._stores.stories(sight)
        memory = self._stores.memory(sight)
        state = await stories.current_summary(story_id)
        if state is None:
            return None
        taken_in: tuple[StoryNote, ...] | None = None
        if older_page is not None and visibility.notes_shown:
            state, taken_in = await self._older(stories, story_id, state, visibility)
            if state is None:
                return None
        standing_from: BuiltFrom | None = None
        if scored:
            read = await story_standing_scored(
                stories,
                memory,
                story_id,
                reader=audience,
                plans=self._stores.plans(sight),
            )
            standing = None if read is None else read[0]
            standing_from = None if read is None else BuiltFrom(read[1])
        else:
            standing = await story_standing(
                stories, memory, story_id, reader=audience, plans=self._stores.plans(sight)
            )
        parents: list[str] = (
            []
            if standing is None
            else [
                related.story_id
                for related in standing.related
                if related.relation is StoryRelation.PART_OF
            ]
        )
        inherited = await self._short.short_views(
            parents,
            sight=sight,
            audience=audience,
            visibility=visibility,
            scored_until=until if scored else None,
        )
        latest = [] if standing is None else _latest(standing, self._episodes)
        newer = [episode_address(activation) for activation in state.pending_episodes]
        fetched = await admitted_episodes(memory, dict.fromkeys([*newer, *latest]), audience)
        # ADR-0420 §6:6, ADR-0452 §6:2: no count of a record left out. A story's member
        # entries are held with it (ADR-0442 §9:5, ADR-0452 §6:1), so the changes count
        # only the pending episodes the memory store bound to the same sight gives back.
        held_newer = len(await memory.get_many(newer)) if newer else 0
        pending = sorted(
            (record for address in newer if (record := fetched.get(address)) is not None),
            key=lambda record: (record.occurred_at, record.id),
            reverse=True,
        )
        summary = state.summary
        shown = summary is not None and visibility.summary()
        notes_shown = visibility.notes_shown
        older: tuple[StoryNote, ...] | None = None
        more = 0
        if older_page is not None and taken_in is not None:
            start = (older_page - 1) * OLDER_NOTES_PAGE
            older = taken_in[start : start + OLDER_NOTES_PAGE]
            more = max(0, len(taken_in) - start - OLDER_NOTES_PAGE)
        return PlanningStory(
            story_id=story_id,
            tidied_at=None if summary is None else summary.written_at,
            changes=len(state.pending_notes) + held_newer,
            written=summary is not None,
            lines=summary.lines if shown and summary is not None else (),
            outside=shown and summary is not None and summary.outside,
            withheld=summary is not None and not shown,
            notes=tuple(note for note in state.pending_notes if visibility.note(note)),
            notes_withheld=not notes_shown,
            older=older,
            older_page=1 if older_page is None else older_page,
            older_more=more,
            newer=tuple(pending[: self._episodes]),
            latest=tuple(record for address in latest if (record := fetched.get(address))),
            inherited=inherited,
            standing=standing,
            summary_version=None if summary is None else summary.version,
            summary_score=None
            if summary is None or not scored
            else await summary_score(stories, story_id, summary.version, until=until),
            standing_from=standing_from,
            header_score=state.story.placement.reach,
            # ADR-0417 §6:2: the story's own record's score as read here.
            story_score=state.story.score,
        )

    @staticmethod
    async def _older(
        stories: Bound[StoryStore],
        story_id: str,
        state: StorySummaryState,
        visibility: StoryVisibility,
    ) -> tuple[StorySummaryState | None, tuple[StoryNote, ...]]:
        """The notes ``story_id`` holds that are not pending on it, newest first.

        The story store pages a story's notes in the order written; every page is read,
        as the check that a move's notes are held reads them, and the notes pending on
        the story are left out, so a note is never in both lists (#2893). The notes are
        read between two reads of the summary's state, as the owner's summary read reads
        them (:func:`~ai_assistant.orchestration.stories.owner_summary`), and kept only
        where the two are one read, ``as_of`` included: every write that adds, carries
        or takes in a note advances it (ADR-0300 §3:8), so a note written meanwhile is
        never taken for one a tidy-up took in.

        Returns:
            The state the notes were read under, ``None`` where the story is no longer
            held, and the older notes.

        Raises:
            StoryStoreError: If the store cannot be read, or the story was written
                while its notes were read, every one of :data:`_OLDER_READS` times.
        """
        for _ in range(_OLDER_READS):
            held: list[StoryNote] = []
            cursor: int | None = None
            while True:
                page = await stories.notes(story_id, cursor=cursor, limit=MAX_STORY_PAGE)
                if page is None:
                    break
                held.extend(page.notes)
                if page.next_cursor is None:
                    break
                cursor = page.next_cursor
            again = await stories.current_summary(story_id)
            if again is None:
                return None, ()
            if again == state:
                pending = {note.note_id for note in state.pending_notes}
                return state, tuple(
                    note
                    for note in reversed(held)
                    if note.note_id not in pending and visibility.note(note)
                )
            state = again
        msg = "the story was written while its notes were read, every time they were read"
        raise StoryStoreError(msg)


#: How many times a full view reads a story's notes before it gives up on a story being
#: written meanwhile, as the owner's summary read does.
_OLDER_READS: Final = 5


def _latest(standing: StoryStanding, count: int) -> list[str]:
    """The addresses of a story's latest ``count`` episodes the reader is shown.

    Where the matter stands lists them most recent first, by each episode's own
    instant, already under the reader's audience (ADR-0300 §8:1).
    """
    return [episode_address(moment.activation_id) for moment in standing.recent[:count]]


def _cited(understanding: ActivationUnderstanding | None) -> list[str]:
    """The stories understanding cited as referents (ADR-0304 §8:1), in order, once each."""
    if understanding is None:
        return []
    # ADR-0353 §9:8: a version's referents are its `meaning_referents`.
    referents = understanding.meaning_referents
    return list(
        dict.fromkeys(
            referent.id
            for referent in referents
            if referent.kind == "story" and referent.id is not None
        )
    )


def _started(work: PlanningWork | None, stories: PlanningStories | None) -> list[PlanningStory]:
    """The stories the next report shows beside the last round's first story call done.

    ADR-0356 §5:4, as planning's report renders them: each story the round's inputs hold
    that the exchange has not shown; none before the first round, or where the stories
    could not be read.
    """
    if work is None or stories is None or stories.unreadable:
        return []
    return [one for one in stories.stories if one.story_id not in work.shown.stories]


def _stories_outside(given: PlanningStories) -> tuple[str, ...]:
    """What of the story views planning is shown rests on outside content (ADR-0303 §3:6).

    A marked summary shown, named by its story's id; a marked note shown, by its id; an
    episode shown resting on outside content by its provenance, its input from outside,
    whose understood meaning is still shown, or its evidence (ADR-0303 §3:2, ADR-0308
    §5:4-§5:5), counted as the episode window's are, by its id; and a marked moment of
    where a matter stands, by its episode's address. Empty where none does.
    """
    shorts: list[ShortView] = [
        *given.cited,
        *(one for story in given.stories for one in story.inherited),
    ]
    summaries = (
        *(story.story_id for story in given.stories if story.outside),
        *(one.story_id for one in shorts if one.outside),
    )
    notes = (
        str(note.note_id)
        for note in (
            *(note for story in given.stories for note in _story_notes(story)),
            *(note for one in shorts for note in one.notes),
        )
        if note.outside
    )
    episodes = (
        *(record for story in given.stories for record in (*story.newer, *story.latest)),
        *(record for one in shorts for record in one.episodes),
    )
    moments = (
        episode_address(moment.activation_id)
        for story in given.stories
        if story.standing is not None
        for moment in story.standing.recent
        if moment.outside
    )
    return (
        *summaries,
        *notes,
        *moments,
        *(record.id for record in episodes if rests_on_outside_content(record)),
    )


def _shown_notes(given: PlanningStories) -> tuple[StoryNote, ...]:
    """Every story note a story view planning is shown carries, with its mark."""
    shorts: list[ShortView] = [
        *given.cited,
        *(one for story in given.stories for one in story.inherited),
    ]
    return (
        *(note for story in given.stories for note in _story_notes(story)),
        *(note for one in shorts for note in one.notes),
    )


def _story_notes(story: PlanningStory) -> tuple[StoryNote, ...]:
    """A story view's notes: those since it was tidied, then a story read's older ones."""
    return (*story.notes, *(story.older or ()))


def _story_records(given: PlanningStories) -> tuple[EpisodicMemory, ...]:
    """Every episode a story view planning is shown carries (ADR-0309 §5:10).

    A story's newer and latest episodes, and those of each short view beside it, each
    already admitted by the audience predicate when it was read.
    """
    shorts: list[ShortView] = [
        *given.cited,
        *(one for story in given.stories for one in story.inherited),
    ]
    return (
        *(record for story in given.stories for record in (*story.newer, *story.latest)),
        *(record for one in shorts for record in one.episodes),
    )


def _read(found: EpisodeLookedUp) -> tuple[MemoryRecord, ...]:
    """Every record an episode look-up read and shows (ADR-0309 §5:10)."""
    if isinstance(found, ConnectionsFound):
        return ()
    if isinstance(found, EpisodesFound):
        return tuple(one.record for one in found.episodes)
    if isinstance(found, OlderHistory):
        return found.episodes
    if found.record is None:
        return ()
    return (
        found.record,
        *(one for one in found.memories.values() if not one.rests_on_outside_content),
    )


def _looked_outside(found: EpisodeLookedUp) -> tuple[str, ...]:
    """What an episode look-up shows that rests on outside content (ADR-0358 §6:4).

    An episode resting on outside content, as the episode window's are counted; a marked
    summary shown, by its story; and, of a full view, its evidence, a marked note or a
    marked entry, by the episode.
    """
    if isinstance(found, ConnectionsFound):
        # ADR-0364 §3:8: a connections search shows no text it matched against.
        return ()
    if isinstance(found, EpisodesFound):
        return (
            *(one.record.id for one in found.episodes if rests_on_outside_content(one.record)),
            *(
                matter.story_id
                for one in found.episodes
                for matter in one.matters
                if matter.outside and matter.first_line is not None
            ),
        )
    if isinstance(found, OlderHistory):
        return tuple(one.id for one in found.episodes if rests_on_outside_content(one))
    if found.record is None or found.projection is None:
        return ()
    # What the page shows, as it is rendered: its evidence, a marked note or a marked
    # entry; and a marked summary of a matter the episode is in, which every page names,
    # or of a story the page shows again (ADR-0303 §3:6).
    parts = found.page_parts()
    marked = rests_on_outside_content(found.record) or any(
        isinstance(part, ProjectedEvidence)
        or (isinstance(part, ProjectedRound) and part.notes_marked)
        or (isinstance(part, ProjectedCall) and part.marked)
        for part in parts
    )
    again = {
        one.id for part in parts for one in _named_on(part) if one.kind is ShownRecordKind.STORY
    }
    summaries = (
        one.story_id
        for one in (*found.matters, *(found.stories[key] for key in again if key in found.stories))
        if one.outside and one.first_line is not None
    )
    return (*((found.episode_id,) if marked else ()), *dict.fromkeys(summaries))


def _named_on(part: FullViewPart) -> tuple[ShownRecord, ...]:
    """The records one full view's part names by reference (ADR-0358 §10:3)."""
    if isinstance(part, ProjectedRecall):
        return part.found
    if isinstance(part, ProjectedCall) and part.showed is not None:
        return tuple(one for one in part.showed.parts if isinstance(one, ShownRecord))
    return ()


# --- the working set ---------------------------------------------------------------------


@dataclass
class _Step:
    """The step that runs a round's calls, acting with digesting beside it (§3:3)."""

    deadline: datetime
    held: asyncio.Queue[HeldResult | None] = field(default_factory=asyncio.Queue)


@dataclass
class _Round:
    """One round's decisions, each present once its stage has run (ADR-0309 §3:2).

    Attributes:
        planned: Planning's decision.
        authorization: Authorizing's decision, once it has run.
        acted: Acting's decision, once it has run.
        looking_for: What each allowed call is looking for, by its decision's id.
        step: The step running the round's calls, once it has begun.
        written: Whether its message was recorded in the conversation (ADR-0317 §3:4).
        planned_from: The understanding version it was planned from, the latest when
            planning ran (ADR-0332 §3:12); ``None`` where none was recorded.
        offers_shown: The offering activations whose offers its planning was shown
            (ADR-0349 §7:19), which the commitment step reads (§7:14).
        waiting: Whether it is a waiting round (§7:26).
        not_taken: Whether its acts were held back because an answer of it did not come
            to what it asked (ADR-0352 §4:2): only its answers and pure reads ran, and
            its message was never written.
        sent: What came of each of its ``text`` calls once it was written, or held
            back unwritten, by call id (ADR-0356 §7:8).
        effects: Whether each capability it was offered declared an effect, by name,
            as its calls' entries record it (ADR-0356 §8:3).
        finished: Where acting raised and handed back no call's outcome, the outcome and
            reason each of the round's finished effect records holds, by its id
            (ADR-0306 §6), which its call's entry is made from.
        handed: What came of each call acting finished, by its decision's id, as acting
            handed each back (ADR-0356 §8:6). Where acting raised or was cancelled before
            handing back the round, each finished call's entry is made from it.
        checks: What ADR-0418 §6's check decided of each call it reached, by call id,
            written as each is made (§6:16), so a call's entry keeps it where authorizing
            then failed or was cancelled.
        ticketed: Each ticket's text of the round, by call id, as the phases filled it in
            from its request when the round was authorized (ADR-0408 §5:1), which acting
            writes where authorizing allowed it.
    """

    planned: PlannedRound
    authorization: RoundAuthorization | None = None
    acted: ActedRound | None = None
    looking_for: dict[str, str] = field(default_factory=dict)
    written: bool = False
    step: _Step | None = None
    planned_from: int | None = None
    offers_shown: frozenset[str] = frozenset()
    waiting: bool = False
    not_taken: bool = False
    sent: dict[str, _Sent] = field(default_factory=dict)
    effects: Mapping[str, bool] = field(default_factory=dict)
    finished: Mapping[str, tuple[ToolOutcome, str | None]] = field(default_factory=dict)
    handed: dict[str, ActedCall] = field(default_factory=dict)
    checks: dict[str, AuthorityCheck] = field(default_factory=dict)
    ticketed: dict[str, _TicketText] = field(default_factory=dict)

    def acted_one(self, acted: ActedCall) -> None:
        """Hold what came of one call, as acting hands it back (ADR-0356 §8:6)."""
        self.handed[acted.call.call.decision.id] = acted

    @property
    def has_messages(self) -> bool:
        """Whether it has a message to write: its own, or a ``text`` call."""
        return self.planned.message is not None or any(
            one.call.name == TEXT_CAPABILITY for one in self.planned.calls
        )

    @property
    def delivered(self) -> bool:
        """Whether every message it had to write was recorded in its place."""
        texts = [one.call.call_id for one in self.planned.calls if one.call.name == TEXT_CAPABILITY]
        sent = all(
            (one := self.sent.get(call_id)) is not None and one.kind is CallOutcomeKind.DONE
            for call_id in texts
        )
        return sent and (self.planned.message is None or self.written)


@dataclass(frozen=True, slots=True)
class _Sent:
    """What came of one ``text`` call (ADR-0356 §7:8, §8:4).

    Attributes:
        kind: Done, not done or unknown, as its write came back; not done where it was
            held back unwritten.
        reason: Why it was not done, or why it is unknown.
        delivered: What it sent, where and how, where it was written or its write was
            attempted; ``None`` where it was held back before anything was sent.
    """

    kind: CallOutcomeKind
    reason: str | None = None
    delivered: RecordedDelivery | None = None


@dataclass(frozen=True, slots=True)
class _TicketText:
    """A ticket's text, as the phases filled it in from its request (ADR-0408 §5:1).

    Attributes:
        ticket: The approval request whose ticket it runs under, which its message's
            record names and its claim spends (§5:8, ADR-0408 §6:2).
        text: The words the request records, as the wording step renders them.
        target: The place the request records, with its writer, as it stood when the
            round was authorized; ``None`` where it no longer stands, and then nothing is
            written (§5:3).
        said: Its tapper's voice alone, at the tap's strength, which what it contributes
            carries (ADR-0407 §10:2).
    """

    ticket: str
    text: str
    target: PlaceTarget | None
    said: tuple[SayField, LevelField]


@dataclass
class _Attempt:
    """One message's write as tried: its text and place, and what its writer said, if it did."""

    words: str
    went: ChannelIdentity
    delivery: Delivery | None = None


def _sent_of(delivered: Delivery, words: str, went: ChannelIdentity) -> _Sent:
    """What came of a ``text`` call, from what its place's writer said (ADR-0357 §3)."""
    reason = _UNKNOWN_WRITE if delivered.outcome is ToolOutcome.INDETERMINATE else delivered.reason
    return _Sent(
        _WRITE_OUTCOME[delivered.outcome],
        reason=reason,
        delivered=RecordedDelivery(
            words=delivered.written or words,
            went=went,
            status=_DELIVERY_STATUS[delivered.outcome],
            reason=reason,
        ),
    )


def _raised_send(attempted: Sequence[_Attempt]) -> _Sent:
    """What came of a ``text`` call whose write or whose record's finish raised (§8:4).

    Where the writer said how it went before the record's finish raised, that holds;
    where the writer itself raised after it was reached, the words and the place are
    kept, how it went unknown; where it was never reached, nothing was sent.
    """
    if not attempted:
        return _Sent(CallOutcomeKind.UNKNOWN, reason=_UNKNOWN_WRITE)
    attempt = attempted[0]
    if attempt.delivery is not None:
        return _sent_of(attempt.delivery, attempt.words, attempt.went)
    return _Sent(
        CallOutcomeKind.UNKNOWN,
        reason=_UNKNOWN_WRITE,
        delivered=RecordedDelivery(
            words=attempt.words,
            went=attempt.went,
            status=DeliveryStatus.UNKNOWN,
            reason=_UNKNOWN_WRITE,
        ),
    )


def _unwritten(
    fitted: Fitted, went: ChannelIdentity, attempted: list[_Attempt] | None
) -> tuple[Delivery, str, ChannelIdentity]:
    """A message the claim would refuse: not done, never unknown, the writer not reached.

    ADR-0383 §2:3, ADR-0386 §6, ADR-0417 §10:2: refused before anything is written, so it
    is known that nothing was claimed or sent.
    """
    _log.info("phase_message_unwritten", stage="acting", reason="home_refused")
    refused = Delivery(ToolOutcome.FAILED, reason=_GONE)
    if attempted is not None:
        attempted.append(_Attempt(words=fitted.text, went=went, delivery=refused))
    return refused, fitted.text, went


class _SendRaisedError(Exception):
    """A ``text`` call's write raised, carrying what is known of it (ADR-0356 §8:4).

    Raised from the writer's own error, which the stage ends on once its call's outcome
    is held.
    """

    def __init__(self, sent: _Sent) -> None:
        super().__init__("a text call's write raised")
        self.sent = sent


class TicketsHeld(Protocol):
    """ADR-0361 §5:6: the engine's read of the tickets an activation holds now."""

    def __call__(self, state: ActivationState, /) -> Awaitable[tuple[Ticket, ...]]:
        """Each ticket ``state`` holds, approved and still held, as the store holds it."""
        ...


#: The channel types whose places take a message from the assistant: the hub chat's
#: conversations and the line's chat (ADR-0350 §5:11).
_TAKES_A_MESSAGE: Final = frozenset({"conversation", "telegram"})


def had_connections(shown: Iterable[ConnectionShown]) -> frozenset[str]:
    """The connections the hub has, as a line names them (ADR-0376 §2:4, §2:8).

    The system's own chat always: it is one connection whatever conversations it holds,
    none included (ADR-0381 §2:1), so it is had though a work's Connections section lists
    none of its conversations. Beside it, each connection the section lists, which is
    every other the hub has: the line's chat where the line is configured, connected or
    not, and each account the composition root registered, whatever its state (ADR-0364
    §3:2-§3:6). Read from that section as built, before anything filters what a work is
    offered: a filter of what a work may use (ADR-0368 §8) is not what the hub has.

    Args:
        shown: The work's Connections section, as built for the round.

    Returns:
        Each connection, as a line names it.
    """
    return frozenset(
        {
            OWN_CHAT_CONNECTION,
            *(
                connection
                for one in shown
                if (connection := place_connection(one.place)) is not None
            ),
        }
    )


def _input_places(state: ActivationState | None) -> tuple[str, ...]:
    """Every place one of the work's own inputs came from (ADR-0367 §4:7).

    Its trigger's, and each joined input's, an absorbed or a taken one's alike, each once
    in order: a ``text`` call into one stays outside the check.
    """
    if state is None:
        return ()
    return places_inputs_came_from(state.trigger, state.joined)


def _own_places(state: ActivationState | None, working: PhaseWorking) -> tuple[str, ...]:
    """Every place one of the work's own inputs came from, which it could use (ADR-0368 §8).

    :func:`_input_places`, and, for a pass no lifecycle state holds, its trigger's place.
    """
    held = _input_places(state)
    trigger = working.trigger
    if held or trigger is None or trigger.channel is None:
        return held
    return (place_of(trigger.channel),)


def _ceiling(state: ActivationState, *, met: str | None) -> CheckSubject:
    """The subject a work's offer is weighed for once ADR-0397's check decides (§5:1).

    Each one whose authority the work carries, as its facts record it (§2:3), at its
    sureness, its facts' level as they stand, with no one else in its say counted
    (:func:`~ai_assistant.orchestration.say_check.ceiling_subject`); a work carrying none,
    no one at none, as the built check has it. ``met`` is the built subject's.
    """
    facts = state.work_facts
    return ceiling_subject(
        would_carry(facts, state.trigger, state.joined),
        None if facts is None else facts.level,
        met=met,
    )


def _taken_places(state: ActivationState | None, own: str | None) -> tuple[str, ...]:
    """The places inputs this activation took by a take came from (ADR-0361 §7:3).

    Each where its kind takes a message, other than ``own``, the place its input came
    from, each once in the order taken.
    """
    if state is None:
        return ()
    took = {one.activation_id for one in state.took}
    return tuple(
        dict.fromkeys(
            place
            for one in state.joined
            if one.taken_over_from in took
            and one.channel.channel_type in _TAKES_A_MESSAGE
            and (place := place_of(one.channel)) != own
        )
    )


def _task_places(working: PhaseWorking) -> tuple[str, ...]:
    """For a task's work, each place on its place list as last built (ADR-0407 §8:5).

    The line's chat and each place its task suggests (ADR-0350 §6:7): a message into one is
    a reply, under the reply line of that place's kind. Empty for every other work, an
    approval's included, whose list stays as ADR-0397 §6:6 has it.
    """
    scheduling = working.scheduling
    if scheduling is None or scheduling.task is None:
        return ()
    return tuple(scheduling.targets)


def _requesters(state: ActivationState) -> frozenset[str]:
    """The persons among the activation's requesters, as authorizing reads them.

    The persons its stored requesters name whom the hub admits (ADR-0418 §5:4,
    :func:`~ai_assistant.orchestration.work_facts.requesting_persons`), so the offer sorts a
    text into a person's own place for the same people the check does (§4:8).
    """
    return requesting_persons(state.requesters)


def _writable(working: PhaseWorking) -> tuple[str, ...]:
    """Each connection the work is weighed for that a text may go into (ADR-0411 §2:5).

    Each the hub has that takes a text message, and, for a work that keeps a place list,
    only those on it (ADR-0350 §6:7, ADR-0361 §6:7): a place is never widened.
    """
    places = tuple(one.place for one in working.connections if takes_text(one.place))
    scheduling = working.scheduling
    if scheduling is not None and scheduling.speaks_by_label:
        listed = frozenset(scheduling.targets)
        return tuple(one for one in places if one in listed)
    return places


def _ticket_text(
    request: ApprovalRequest,
) -> tuple[str, str, tuple[SayField, LevelField]] | None:
    """A ticket's text as the request records it: its words, its place, its tapper's voice.

    ADR-0408 §5:1: the words its ``send_text`` call holds, as the wording step renders
    them (ADR-0364 §9:7, §9:9), and the place the request records (§3:1), never the place
    its ``L`` label names now (§3:5). ADR-0407 §10:2: what it contributes carries its
    tapper's voice alone, at the tap's strength, read as the tapper's own act is.
    ``None`` where the request holds no such text, or no tap answered it.
    """
    asked = request.call
    answer = request.answer
    if str(asked.tool.capability) != TEXT_CAPABILITY or asked.place is None or answer is None:
        return None
    checked = text_arguments(asked.values)
    read = None if isinstance(checked, str) else exact_words(checked.words)
    if read is None or isinstance(read, str):
        return None
    return reworded(read), str(asked.place), tapper_said(answer)


async def _claimed(plans: Bound[PlanStore], effect: ActivationEffect) -> str | None:
    """Claim a message's record; for a ticket's text, with its ticket's spend (§5:8).

    A message's record is claimed as any is (ADR-0306 §5:3), and one naming a ticket by
    ``PlanStore.claim_ticket_message``, which decides the ticket, writes the record and
    spends the ticket in one step (ADR-0408 §6:2), never by ``claim_ticket_call``.

    Returns:
        ``None`` where the record was claimed; otherwise why the ticket runs nothing, in
        the words a ticket's call so refused comes back with (ADR-0361 §5:3-§5:5).

    Raises:
        ClaimStopped: If the store holds a stop record for the activation.
    """
    if effect.ticket is None:
        await plans.claim_activation_effect(effect, match=None)
        return None
    answer = await plans.claim_ticket_message(effect)
    if answer is TicketClaim.CLAIMED:
        return None
    _log.info("phase_message_unwritten", stage="acting", reason=f"ticket_{answer.value}")
    return TICKET_CLAIM_TEXT[answer]


def _call_words(call: ProposedCall) -> str | None:
    """A ``send_text`` call's words as the wording step renders them (ADR-0364 §9:7, §9:9).

    ``None`` where its arguments or its exact parts do not read, which the phases checked
    before authorizing (:meth:`PhasePath._text_messages`).
    """
    checked = text_arguments(call.arguments)
    read = None if isinstance(checked, str) else exact_words(checked.words)
    if read is None or isinstance(read, str):
        return None
    return reworded(read)


def _messages_in_round_order(
    planned: PlannedRound, messages: Sequence[RoundMessage]
) -> tuple[RoundMessage, ...]:
    """``messages``, each a ``text`` call's, in the order the round proposed their calls."""
    order = {one.call.call_id: at for at, one in enumerate(planned.calls)}
    return tuple(sorted(messages, key=lambda one: order.get(one.call_id or "", len(order))))


class _EpisodeReading:
    """``read_episode``'s runner: a running episode's findings, or a past one's record.

    ADR-0364 §8:3: an episode the work was shown as running is read through the peer view
    by :meth:`~ai_assistant.orchestration.matter_calls.MatterCalls.read_running`; any
    other goes to the runner the composition root wired for the episode look-up.
    """

    def __init__(self, running: MatterCalls, past: OwnRecordsCalls) -> None:
        self._running = running
        self._past = past

    async def run(self, call: ToolCall) -> OwnRecordsAnswer:
        """Read the episode ``call`` names, running or past."""
        answered = await self._running.read_running(call)
        return answered if answered is not None else await self._past.run(call)


type ConnectionsSource = Callable[
    [ChannelIdentity | None],
    Awaitable[tuple[tuple[ConnectionShown, ...], Mapping[str, PlaceTarget]]],
]
"""What builds a work's connections at each round (ADR-0364 §3): given its origin, the
entries its Connections section shows, and the writer of each that takes a text message."""


@dataclass
class Scheduling:
    """What the phases hold of an activation offered spawn (ADR-0350 §3:4, §5:10-§5:11).

    Attributes:
        person: The person the activation is for, whom a task it spawns is for (§3:5).
        set_in: The place of its input, where a task it spawns is set (§3:6).
        build: Builds its place list when it is shown, at the activation's start and at
            every planning round (§5:8), with each place's writer.
        task: For an activation the Task Scheduler started, its task, whose suggested
            places its place list marks and a spawn stating none carries forward (§5:6);
            ``None`` for every other activation, which still replies where its input came
            from (§6:8).
        places: The place list as last built.
        targets: Each place on that list, by place, with its writer.
        by_label: Whether its messages name their place by label though it is no task's:
            an approval's activation's (ADR-0361 §6:7).
        spawns: Whether it is offered spawn (§3:4): an approval's activation is shown its
            place list, and is not.
    """

    person: str
    set_in: ChannelIdentity
    build: Callable[[], Awaitable[tuple[tuple[ListedPlace, ...], Mapping[str, PlaceTarget]]]]
    task: ScheduledTask | None = None
    places: tuple[ListedPlace, ...] = ()
    targets: Mapping[str, PlaceTarget] = field(default_factory=dict)
    by_label: bool = False
    spawns: bool = True

    @property
    def speaks_by_label(self) -> bool:
        """Whether its messages name their place by label (§6:7, ADR-0361 §6:7).

        A task's activation's, and an approval's, which writes messages into places on
        its list alone, as a task's activation does.
        """
        return self.task is not None or self.by_label


class PhaseWorking:
    """The phases' part of one activation's working set (ADR-0280 §3, ADR-0309 §3:2).

    Structurally :class:`~ai_assistant.orchestration.controller.PhaseFacts`, which the
    phase rules read. It holds recall's second decision and what planning fetched of
    both runs' records, each round's decisions, the activation's labels, its digests and
    the evidence they gave, its held results (acting's part of the working episode,
    never saved), and the messages it wrote.
    """

    def __init__(  # noqa: PLR0913, PLR0915 — the activation, its place, its trigger, its audience, its round limit, its recorded labels and its input's authority
        self,
        *,
        activation_id: str,
        place: PlaceWindow,
        conversation_id: str | None,
        trigger: RecordedChannelTrigger | None,
        owner_records: bool,
        round_limit: int,
        labels: Sequence[PlanningLabel] = (),
        own_input: bool = False,
        authored_input: bool | None = None,
        activation: ActivationState | None = None,
        target: PlaceTarget | None = None,
    ) -> None:
        """Start an activation's working set, before its first round.

        Args:
            activation_id: The activation.
            place: The place the input came from, and what planning is shown of it.
            conversation_id: The conversation a message is written into, through the
                path's chat writer, or ``None`` where it is not a conversation.
            trigger: The activation's recorded trigger, whose parties say whose words its
                input carries (ADR-0351 §2:1); ``None`` where no channel admitted it.
            owner_records: Whether a record placed for the owner alone may be shown on
                this pass (ADR-0307 §6:4).
            round_limit: The most rounds the activation runs (ADR-0307 §8:4).
            labels: The labels the episode already records.
            own_input: Whether every message the input took in is its sender's own,
                written by a person and none a forward (ADR-0321 §3:3, ADR-0323 §4:6):
                where it is not, the input carries no one's authority whatever its work's
                facts say. ``False``, the default, for an input no person sent.
            authored_input: Whether every message the input took in is a person's, a
                forward among them: what is read in place of ``own_input`` once the check's
                mode decides (ADR-0397 §2:3, §2:7), as a forward then carries its author's
                authority (ADR-0392 §6:4). ``None``, the default, where it is ``own_input``,
                as for an input that cannot hold a forward.
            activation: The activation's state, whose three facts, as they stand, say
                whose authority the work carries (ADR-0368 §9:1, :attr:`authority`);
                ``None`` where there is none, and then it carries no one's.
            target: The place a message is written into and its writer, where it is
                not one of the hub chat's conversations, as the Telegram line's chat
                (ADR-0323 §6:1). Never given beside ``conversation_id``.

        Raises:
            ValueError: If ``round_limit`` is below 1, or both a conversation and a
                target are given.
        """
        if round_limit < 1:
            msg = "the round limit is at least one round (ADR-0307 §8:4)"
            raise ValueError(msg)
        if conversation_id is not None and target is not None:
            msg = "a working set's messages go into one place: a conversation or a target"
            raise ValueError(msg)
        self.activation_id = activation_id
        self.place = place
        self.conversation_id = conversation_id
        self.trigger = trigger
        self.owner_records = owner_records
        self._own_input = own_input
        self._authored_input = own_input if authored_input is None else authored_input
        self._activation = activation
        # ADR-0351 §5:9, §5:14: whether the latest understanding version marks the
        # trigger's input relayed, and whether an input an absorption or a take appended
        # is; each, once set, holds for the rest of the activation.
        self.trigger_relayed = False
        self.joined_relayed = False
        self.target = target
        self._round_limit = round_limit
        self.labels = ActivationLabels(labels)
        self.held = HeldResults(on_hold=self._on_hold)
        # A pull's attribution, by the decision id of the call that brought it, as the
        # tools note it (ADR-0324 §2:4); and by the result it is held under, once held,
        # so a follow-up offering that result again is digested under it too.
        self.attributions: dict[str, str] = {}
        # ADR-0394 §2:1: each held result's tool's capability, by the result's id.
        self._capabilities: dict[str, str] = {}
        self._attributed: dict[str, str] = {}
        self.digests: list[ActivationDigest] = []
        self.evidence: list[DigestedEvidence] = []
        self.messages: list[str] = []
        # Set once a record the windows or recall brought is seen resting on outside
        # content, before the first round is planned (ADR-0181 §4, ADR-0223), or a
        # story view planning is shown does; with what set it, each named once, in the
        # order seen, for the diagnostic record (ADR-0314 §4).
        self.fetched_outside = False
        self.fetched_outside_from: dict[str, None] = {}
        # The story notes planning has been shown, by id, whose marks authorizing reads
        # for their labels (ADR-0303 §3:1, ADR-0306 §4:5).
        self.notes: dict[int, StoryNote] = {}
        # Every memory record the activation is given or obtains, as it arrives, which
        # the episode's placement is taken over at the freeze (ADR-0309 §5:10).
        self.supplied = SuppliedRecords()
        # Recall's second decision, once that run ends (ADR-0308 §2), and the records
        # either run kept as planning fetched them before its first round (§3).
        self.second_recall: Recalled | None = None
        self.found: Fetched | None = None
        # The ids of the memory records either run kept whose source is outside, held
        # with the second decision (§4:4-§4:5); what recall's digest fetched of them
        # and what came back missing (ADR-0282 §2:7); and whether recall's digest has
        # been decided, whatever came of it.
        self.recall_outside: tuple[str, ...] = ()
        self.recall_digest_fetch: Fetched | None = None
        self.recall_digest_decided = False
        # What planning looked up for itself (ADR-0307 §6:6), by the result's id: a
        # memory search's records whose source is not outside, as fetched by id before
        # the next round (ADR-0282 §2:4), and a story's full view, as its call read it.
        self.searched: dict[str, tuple[Memory, ...]] = {}
        self.search_fetches: list[Fetched] = []
        self.pages: dict[str, PlanningStory] = {}
        # ADR-0332 §3:12: the latest understanding version the pass recorded, which
        # planning starts over for, and how many of the activation's joined inputs this
        # working set has taken into its place and its yes (§3:16).
        self.version: int | None = None
        self._joined_taken = 0
        self._rounds: list[_Round] = []
        # ADR-0350 §3:4: the Task Scheduler's part, for an activation offered spawn; and,
        # once read, the scheduled task each activation the place window links to ran,
        # by the activation (§9:1).
        self.scheduling: Scheduling | None = None
        self.task_links: dict[str, str] | None = None
        # ADR-0364 §3: the connections its Connections section shows, built at every
        # round, and the writer of each that takes a text message, by place (§9:3).
        self.connections: tuple[ConnectionShown, ...] = ()
        self.connection_targets: Mapping[str, PlaceTarget] = {}
        # ADR-0368 §8:2: of those, what the section shows this round, only what the
        # work's authority could use; and what a connections search may find, ``None``
        # where nothing narrows it. ``connections`` stays whole: what the hub has is
        # what the check reads (:func:`had_connections`), whatever a work is shown.
        self.shown_connections: tuple[ConnectionShown, ...] = ()
        self.could_show: CouldUse | None = None
        # ADR-0397 §7:2: the kinds' tables this round's offer was narrowed by, which the
        # worked-out check reads where the round's own check reads none; ``None`` unread.
        self.tables_read: tuple[KindTable, ...] | None = None
        # ADR-0397 §5:1, §5:2: once its check decides, whom what the work is offered and
        # shown is weighed for, its ceiling, whose work it is, whom a card in it would ask,
        # and the persons among its requesters (ADR-0418 §4:8), each fixed as its first
        # round is briefed, so a fall in its level, its say or
        # its facts after it hides nothing and shows nothing; ``None`` until then, and for
        # every round while the check counts.
        self.ceiling: tuple[CheckSubject, str | None, frozenset[str]] | None = None
        # ADR-0368 §8:1: whether the work's first round offered ``send_text``, which a
        # connections search reads (:attr:`CouldUse.texts`); ``None`` until it is briefed.
        self.texts_offered: bool | None = None
        # ADR-0382 §2:2: for an approval's work, where its request was asked, as code read
        # it from the asking activation; ``None`` for every other work.
        self.asked_from: AskedFrom | None = None
        # ADR-0349 §7:28: how the waits on an older activation move the pass's deadline,
        # which the engine hands in with the pass; ``None`` moves nothing.
        self.move_deadline: Callable[[float], None] | None = None
        # §7:26: whether its waiting round has been planned, and each activation it
        # waited on, whose finished work every round after the wait is shown (§7:27).
        self.waiting_round_planned = False
        self.waited: tuple[str, ...] = ()
        # §4:6, §6:1: each activation planning was shown as running, by id: in a list
        # pull's running part, an offer or a wait; and what each call on running work
        # came back with, by its result's id.
        self.shown_running: set[str] = set()
        self.peers: dict[str, PeerShown] = {}
        # ADR-0356 §5: the work's exchange as its last round left it, held in memory for
        # the work's life (§6:4) and handed to the next round; and the calls whose
        # entries the episode already records, by their round and id (§8:6).
        self.work: PlanningWork | None = None
        self._entered: set[tuple[str, str]] = set()
        # ADR-0358 §7-§10: what each done episode look-up read, by its result's id; and
        # where the place window came from, which the older history is read from (§9:2).
        self.looked: dict[str, EpisodeLookedUp] = {}
        self.older: OlderSource | None = None

    def window_read_again(self, window: TranscriptWindow) -> None:
        """The place window and its older history, made again from the channel's second read.

        ADR-0455 §5:2, row X6: once understanding's ask has answered, the hub chat's or the
        line's reader reads the window again at the re-run's start through the re-run's
        sight, and planning is shown that read, as every other stage is: the place window
        and the older history are made from it as :meth:`PhasePath.begin` and
        :meth:`PhasePath.begin_line` made them from the first read, keeping whether the
        place takes a message and its description. ``main`` read the window once, through
        a sight with no ``covers`` bound, so planning was shown that read.

        Args:
            window: The channel window as the second read gave it, narrowed to what the
                work took in.
        """
        place = place_window(window, description=self.place.description)
        self.place = replace(place, takes_message=self.place.takes_message)
        if self.conversation_id is not None:
            self.older = _chat_older(window, self.conversation_id)
        else:
            state = self._activation
            self.older = _line_older(
                self.place, window, None if state is None else state.started_at
            )

    # --- what the rules read (PhaseFacts) ---

    @property
    def recalled_again(self) -> bool:
        """Recall's second run made its decision, a failed one included (ADR-0308 §2)."""
        return self.second_recall is not None

    @property
    def recall_kept_outside(self) -> bool:
        """Either recall run kept a memory record whose source is outside (§4:5)."""
        return bool(self.recall_outside)

    @property
    def recall_digested(self) -> bool:
        """Recall's digest has been decided, a failed one included (§4:4)."""
        return self.recall_digest_decided

    @property
    def rounds(self) -> int:
        """How many planning rounds were planned from the latest understanding version.

        ADR-0332 §3:12: planning starts over for each version. Rounds planned from an
        earlier one stay in the record, and their results stay for the new rounds
        (§3:13), but are not counted.
        """
        return sum(one.planned_from == self.version for one in self._rounds)

    @property
    def round_limit(self) -> int:
        """The most rounds the activation runs."""
        return self._round_limit

    @property
    def latest_round(self) -> str | None:
        """The latest round's id, or ``None`` before the first."""
        return None if not self._rounds else self._rounds[-1].planned.round.id

    @property
    def latest_has_calls(self) -> bool:
        """The latest round proposed a call, refused ones included."""
        return bool(self._rounds) and bool(self._rounds[-1].planned.round.calls)

    @property
    def latest_has_text(self) -> bool:
        """The latest round's text is not blank."""
        return bool(self._rounds) and bool(self._rounds[-1].planned.round.text.strip())

    @property
    def latest_authorized(self) -> bool:
        """There is an authorizing decision for the latest round."""
        return bool(self._rounds) and self._rounds[-1].authorization is not None

    @property
    def latest_allows(self) -> bool:
        """The latest round's authorizing decision allows a call or a message."""
        decided = self._rounds[-1].authorization if self._rounds else None
        if decided is None:
            return False
        return (
            bool(decided.allowed)
            or (decided.message is not None and decided.message.allowed)
            or any(one.allowed for one in decided.call_messages)
        )

    @property
    def latest_acted(self) -> bool:
        """There is an acting decision for the latest round."""
        return bool(self._rounds) and self._rounds[-1].acted is not None

    @property
    def latest_digests_due(self) -> bool:
        """A call the latest round allows may bring outside text, which a digest reads."""
        decided = self._rounds[-1].authorization if self._rounds else None
        return decided is not None and any(
            one.call.request.tool.result is CapabilityResult.MAY_CARRY_OUTSIDE_TEXT
            for one in decided.allowed
        )

    @property
    def latest_calls_beyond_tidy_ups(self) -> bool:
        """The latest round proposed a call other than a tidy-up (ADR-0315 §2:1).

        Refused calls count, as every call but a tidy-up brings a round whatever came of
        it; a tidy-up never brings one, even when it fails or is refused (§2:2).
        """
        return bool(self._rounds) and any(
            one.name != TIDY_STORY_CAPABILITY for one in self._rounds[-1].planned.round.calls
        )

    @property
    def latest_brings_another(self) -> bool:
        """The latest round brings another, whatever it called (ADR-0349 §7:14, §7:26).

        A waiting round never ends the activation, and a round whose acts were held back
        for an offer it was not shown is planned again (ADR-0315 §2:1-§2:3, as ADR-0349
        §12 reads them).
        """
        if not self._rounds:
            return False
        latest = self._rounds[-1]
        return latest.waiting or (latest.acted is not None and latest.acted.set_aside)

    @property
    def latest_message_held(self) -> bool:
        """The check of a send held the latest round's own message (ADR-0412 §5:3).

        Production planning writes no round's own message (ADR-0356 §7:3), so this answers
        only for a round some other planning hands in with one.
        """
        decided = self._rounds[-1].authorization if self._rounds else None
        return decided is not None and decided.message is not None and decided.message.held

    @property
    def held_message(self) -> str | None:
        """Why the latest round's own message was held by the check of a send, or ``None``."""
        decided = self._rounds[-1].authorization if self._rounds else None
        if decided is None or decided.message is None or not decided.message.held:
            return None
        return decided.message.reason

    # --- what the stages read and write ---

    @property
    def latest(self) -> _Round:
        """The latest round.

        Raises:
            RuntimeError: If no round has run, which the rules make impossible.
        """
        if not self._rounds:
            msg = "a round's stages run after its planning round (ADR-0309 §3)"
            raise RuntimeError(msg)
        return self._rounds[-1]

    def planned(
        self,
        planned: PlannedRound,
        *,
        offers_shown: frozenset[str] = frozenset(),
        waiting: bool = False,
        effects: Mapping[str, bool] | None = None,
    ) -> None:
        """Hold a round planning decided, the labels it assigned, and its work's exchange.

        The round is planned from the latest understanding version (ADR-0332 §3:12),
        shown ``offers_shown`` (ADR-0349 §7:19), and is a waiting round where
        ``waiting`` says so (§7:26). ``effects`` says whether each capability it was
        offered declared an effect (ADR-0356 §8:3).
        """
        self.labels.add(planned.labels)
        if planned.work is not None:
            self.work = planned.work
        self._rounds.append(
            _Round(
                planned=planned,
                planned_from=self.version,
                offers_shown=offers_shown,
                waiting=waiting,
                effects=dict(effects or {}),
            )
        )

    def overtaken(self) -> frozenset[str]:
        """The rounds new input overtook before they acted (ADR-0332 §3:7, §3:12-§3:13).

        Each planned from an earlier understanding version than the latest, each whose
        acts were held back for an offer it was not shown (ADR-0349 §7:14), and each
        whose answer to an offer did not come to what it asked (ADR-0352 §4:2): its
        message was never written and nothing it asked about was shown. Only a pure read
        of it, or its answer, can have run.
        """
        return frozenset(
            one.planned.round.id
            for one in self._rounds
            if one.planned_from != self.version or _held_back(one)
        )

    def not_taken(self) -> frozenset[str]:
        """The rounds held back because an answer of theirs was not taken (ADR-0352 §4:2).

        Each is also among :meth:`overtaken`'s; planning shows its text as not written
        for that reason.
        """
        return frozenset(one.planned.round.id for one in self._rounds if one.not_taken)

    def understood(self, version: int, *, relayed: bool = False) -> None:
        """Hold the latest recorded understanding version, which planning starts over for.

        ADR-0332 §3:12: ``first_round_due`` answers until a round is planned from it,
        and ``round_due`` and ``round_limit_reached`` count that version's rounds.
        ``relayed`` is the version's relay mark on the trigger's input, which holds from
        that version on (ADR-0351 §5:9, §6:5).
        """
        self.version = version
        self.trigger_relayed = self.trigger_relayed or relayed

    @property
    def relayed(self) -> bool:
        """Whether any input the activation holds is relayed (ADR-0351 §5:11, §5:14)."""
        return self.trigger_relayed or self.joined_relayed

    @property
    def _input_carries(self) -> bool:
        """Whether the input's messages carry its senders' authority (ADR-0397 §2:3).

        Every one a person's, a forward among them (ADR-0392 §6:4): the deciding limb, the
        count's reading having left with the check's swap (ADR-0441 §8:1).
        """
        return self._authored_input

    @property
    def authority(self) -> str | None:
        """The person whose authority the work carries, where it carries one's.

        ADR-0368 §9:1: what every earlier decision's "the input carries the user's
        authority" reads (ADR-0292 §5:5, ADR-0351 §6:1, §6:5, §8:5), read from the work's
        three facts as they stand, never from the channel type it came by: the one
        identified person whose authority it carries, only while no input the activation
        holds is relayed, so an activation holding a relayed input acts with no authority
        from the version, or the append, that brings the relay mark (ADR-0351 §6:5); and,
        for authority its senders' input carries now, only while every message it took in
        is its sender's own. Authority in advance, a task's work's, is not read from its
        input's words (ADR-0368 §6:1, :func:`~ai_assistant.orchestration.work_facts.
        carries_in_advance`). ``None`` where it carries no person's.

        A forward's or a relayed input's work carries the authority ADR-0392 §6:4 gives its
        author, as its facts record it (ADR-0397 §2:7): no relay mark takes it away, and a
        forward among the messages it took in does not, the count's reading having left with
        the check's swap (ADR-0441 §8:1). Every reader of it reads the same: the stop call
        offered and allowed, and a task the work sets, which takes that author as its author
        (ADR-0368 §6:1).
        """
        state = self._activation
        if state is None:
            return None
        facts = state.work_facts
        if not self._input_carries and not carries_in_advance(facts):
            return None
        return persons_authority(facts, state.held_senders)

    def check_subject(self, has: Collection[str] | None = None) -> CheckSubject:
        """Whom the check runs for in this work, at what level, and where a condition is met.

        ADR-0368 §7's table, read from what the work records (:func:`~ai_assistant.
        orchestration.work_facts.check_runs_for`): a task's work for its task's author at
        the level the task records, as its facts record them in advance (§6:1, §6:3); a
        sender's work from its facts as they stand, read as carrying none where
        :attr:`authority` would; and the one connection every one of its senders' inputs
        came by, or its task records (§4:2, §6:4). Read by the offer's weighing alone, which
        keeps the built pieces until PT (ADR-0441 §9:1); the authorizer's check reads none
        of it (ADR-0418 §10:3).

        Args:
            has: The connections the hub has, as a line names them, where they are known:
                a condition naming one it no longer has is met for no work, so the line
                covers no call (ADR-0376 §2:8). ``None`` where they are not known.

        Returns:
            The subject.
        """
        state = self._activation
        task = None if self.scheduling is None else self.scheduling.task
        met = met_connection(
            None if state is None else state.trigger,
            () if state is None else state.joined,
            task=task,
        )
        if has is not None and met not in has:
            met = None
        return CheckSubject(
            runs=check_runs_for(
                None if state is None else state.work_facts, own_input=self._input_carries
            ),
            met=met,
        )

    @property
    def outside_trigger(self) -> bool:
        """Whether the trigger's input is outside, read with its relay mark (ADR-0351 §5:3).

        A pass no channel admitted has no trigger, and so no outside one.
        """
        return self.trigger is not None and parties_are_outside(
            self.trigger.parties, relayed=self.trigger_relayed
        )

    def take_joined(
        self,
        joined: Sequence[JoinedInput],
        place: ChannelIdentity | None,
        *,
        taken: Collection[str] = (),
    ) -> None:
        """Take the inputs an offer brought on the activation's place into what planning sees.

        ADR-0349 §7:21, ADR-0292 §6:10: an input this activation took from an offer
        (one naming an activation in ``taken``) is part of its input, and arrived after
        its window was read, so each of its messages is shown to planning as an input
        item of the place, the user's, as the reader's own are; and a yes it carries is
        given when its latest message was sent (ADR-0321 §4:6). An input an absorption
        brought reaches planning through understanding's record, and its window already
        holds what its own place showed of it. Each input is taken once.
        """
        fresh = list(joined[self._joined_taken :])
        self._joined_taken = len(joined)
        # ADR-0351 §5:13-§5:14: an input appended relayed brings its relay mark here.
        # ADR-0361 §6:6: an input whose parties are empty, an approval's, is left out.
        self.joined_relayed = self.joined_relayed or any(
            one.relayed and joined_parties(one) != () for one in fresh
        )
        sent: list[tuple[datetime, PlaceItem]] = []
        for one in fresh:
            if one.taken_over_from not in taken or one.channel != place:
                continue
            for message in one.messages:
                sent.append(
                    (
                        message.sent_at,
                        PlaceItem(
                            author=PlaceAuthor.USER,
                            text=message.text,
                            at=message.sent_at,
                            is_input=True,
                            referent_id=(
                                None if message.position is None else f"message:{message.position}"
                            ),
                        ),
                    )
                )
        if sent:
            # The window is oldest first, and a renewed offer brings the absorber's own
            # input before what it absorbed, and a later take an earlier message, so
            # each message goes into the window in the order sent (ADR-0293 §6:4).
            self.place = replace(self.place, items=_in_order(self.place.items, sent))

    @property
    def undelivered(self) -> bool:
        """The activation's last message was refused or lost, none recorded after it.

        ADR-0317 §3:4: the latest round that had a message to write did not have it
        recorded in the conversation, because authorizing refused it or its write did
        not come back done (ADR-0306 §5). A message recorded by a later round excuses an
        earlier one that was not, and an activation that had no message to write has
        none undelivered.
        """
        for one in reversed(self._rounds):
            # ADR-0332 §3:12-§3:13, ADR-0349 §7:14, ADR-0352 §4:2: a round planned from
            # an earlier version, or held back for an offer or for an answer that did not
            # come to what it asked, wrote nothing that needed writing.
            if one.planned_from != self.version or _held_back(one):
                continue
            # ADR-0356 §7:7: a ``text`` call is a message too.
            if one.has_messages:
                return not one.delivered
        return False

    def step(self, at: datetime, wait: timedelta) -> _Step:
        """The latest round's step, begun at ``at`` and waited on for ``wait`` at most.

        Begun by whichever of its two stages reaches it first, so each sees one step.
        """
        latest = self.latest
        if latest.step is None:
            latest.step = _Step(deadline=at + wait)
        return latest.step

    def result_capability(self, result_id: str) -> str:
        """The capability of the call that first brought ``result_id``, or none.

        Noted as the result is first held, while acting may still run (ADR-0308 §4:2); a
        follow-up re-reads a result under its own call, which names that result, and the
        result is still what the first call's tool returned (§6:7).
        """
        return self._capabilities.get(result_id, "")

    def _allowed_capability(self, held: HeldResult) -> str | None:
        """The capability of the call ``held``'s decision allowed, from its round."""
        for one in self._rounds:
            authorization = one.authorization
            if one.planned.round.id != held.round_id or authorization is None:
                continue
            for allowed in authorization.allowed:
                if allowed.call.decision.id == held.decision_id:
                    return str(allowed.call.request.tool.capability)
        return None

    def attribution(self, held: HeldResult) -> str | None:
        """The hub's attribution of ``held``, where a pull brought it (ADR-0324 §2:4)."""
        return self._attributed.get(held.result_id)

    def _on_hold(self, held: HeldResult) -> None:
        """Hand a result acting holds to the step digesting it (ADR-0308 §4:2).

        A pull's attribution is taken, as the result is first held, from its call's
        decision; a follow-up's offer keeps the result's id and names another decision,
        so the result's id is what carries it on (ADR-0308 §6:7).
        """
        noted = self.attributions.get(held.decision_id)
        if noted is not None:
            self._attributed.setdefault(held.result_id, noted)
        if held.result_id not in self._capabilities:
            # ADR-0394 §2:1, reading 5: the tool the result came from, noted as it is first
            # held, from its call's allowance, which a follow-up's offer keeps.
            capability = self._allowed_capability(held)
            if capability is not None:
                self._capabilities[held.result_id] = capability
        for one in reversed(self._rounds):
            if one.planned.round.id == held.round_id and one.step is not None:
                one.step.held.put_nowait(held)
                return

    def outcomes(self) -> tuple[CallOutcome, ...]:
        """What came of every round's calls, as planning reads them.

        A look-up's result is shown as what it looked up (ADR-0307 §6:6): a memory
        search's records as fetched, and a story's full view as read. A follow-up naming
        one shows only that its result was read again by a digest (ADR-0308 §6:7).
        """
        outcomes: list[CallOutcome] = []
        for one in self._rounds:
            names = {call.call_id: call.name for call in one.planned.round.calls}
            # The capability a call ran as: a ticket is run under run_approved's name and
            # runs as the capability its request holds (ADR-0361 §5:2), so a remember a
            # tap approved is rendered as one.
            ran = (
                {}
                if one.acted is None
                else {
                    acted.result_id: str(acted.call.call.request.tool.capability)
                    for acted in one.acted.calls
                    if acted.result_id is not None
                }
            )
            decisions = (
                {}
                if one.authorization is None
                else {
                    verdict.call_id: verdict.decision_id
                    for verdict in one.authorization.verdicts
                    if verdict.decision_id is not None
                }
            )
            for outcome in call_outcomes(
                one.planned, one.authorization, one.acted, one.sent, one.finished
            ):
                capability = names.get(outcome.call_id)
                if outcome.result_id is not None:
                    capability = ran.get(outcome.result_id, capability)
                looked = self._looked_up(outcome, capability)
                refused = self.peers.get(decisions.get(outcome.call_id) or "")
                if refused is not None and looked.peer is None:
                    # ADR-0349 §4:9: a stop refused, naming the absorber.
                    looked = replace(looked, peer=refused)
                outcomes.append(looked)
        return tuple(outcomes)

    def _labelled(self, outcome: CallOutcome, result_id: str) -> CallOutcome:
        """What a call on the Task Scheduler or on running work came back with, labelled.

        ADR-0350 §4:6-§4:8: a spawn's, a cancel's or a list pull's tasks, activations
        and places. ADR-0349 §4:11, §6:5-§6:6, §7:20: the peer view of the activation a
        stop or a look-up named, or what an answer came to, held by its result's id.
        """
        listing = decode_listing(outcome.result)
        if listing is not None:
            return replace(outcome, result=None, tasks=listing)
        peer = self.peers.get(result_id)
        return outcome if peer is None else replace(outcome, result=None, peer=peer)

    def running_shown(self) -> frozenset[str]:
        """Each activation planning was shown as running (ADR-0349 §4:6, §6:1).

        In a list pull's running part this activation made, an offer or a wait; and, by
        ADR-0352 §3:7, in what a stop call's result listed of what the stopped activation
        set up.
        """
        shown = set(self.shown_running)
        for outcome in self.outcomes():
            if outcome.tasks is not None and outcome.tasks.listed:
                shown.update(one.activation_id for one in outcome.tasks.running)
            set_up = None if outcome.peer is None else outcome.peer.set_up
            if set_up is not None:
                shown.update(set_up.running)
        return frozenset(shown)

    def _looked_up(self, outcome: CallOutcome, capability: str | None) -> CallOutcome:
        """``outcome``, carrying what its look-up found where it was one."""
        result_id = outcome.result_id
        if result_id is None:
            return outcome
        found = self._found(outcome, result_id, capability)
        if found is not None:
            return found
        if (
            capability in TASK_SCHEDULER_CAPABILITIES
            or capability in MATTER_CAPABILITIES
            # ADR-0364 §8:3: a read of running work is its peer view, as the look-up was.
            or (capability == READ_EPISODE_CAPABILITY and result_id in self.peers)
        ):
            return self._labelled(outcome, result_id)
        return outcome

    def _found(  # noqa: PLR0911 — one return per kind of look-up
        self, outcome: CallOutcome, result_id: str, capability: str | None
    ) -> CallOutcome | None:
        """``outcome``, carrying what its look-up found, or ``None`` where it found none.

        A story read's view, a memory search's records as fetched, and what an episode
        look-up read (ADR-0358 §7-§10).
        """
        page = self.pages.get(result_id)
        if page is not None and capability == READ_STORY_CAPABILITY:
            return replace(outcome, result=None, story=page)
        searched = self.searched.get(result_id)
        if searched is not None and capability == SEARCH_MEMORY_CAPABILITY:
            return replace(outcome, result=None, records=searched)
        looked = self.looked.get(result_id)
        if isinstance(looked, EpisodesFound):
            return replace(outcome, result=None, episodes=looked)
        if isinstance(looked, OlderHistory):
            return replace(outcome, result=None, history=looked)
        if isinstance(looked, EpisodeRead):
            return replace(outcome, result=None, full=looked)
        if isinstance(looked, ConnectionsFound):
            return replace(outcome, result=None, connections=looked)
        return None

    def unfetched_searches(self) -> dict[str, tuple[str, ...]]:
        """Each done look-up's ids for planning, by result id, not yet fetched.

        A memory search's records whose source is not outside (ADR-0307 §6:6).
        """
        unfetched: dict[str, tuple[str, ...]] = {}
        for acted in self.acted_rounds():
            for one in acted.calls:
                result_id = one.result_id
                if (
                    one.outcome is not ActedOutcome.DONE
                    or result_id is None
                    or result_id in self.searched
                ):
                    continue
                capability = str(one.call.call.request.tool.capability)
                if capability == SEARCH_MEMORY_CAPABILITY:
                    unfetched[result_id] = searched_ids(one.output)
        return unfetched

    def planning_rounds(self) -> tuple[PlanningRound, ...]:
        """Every round, as planning recorded it or as it would have been."""
        return tuple(one.planned.round for one in self._rounds)

    def call_entries(
        self,
        at: datetime,
        *,
        freezing: bool = False,
        showed: int = SHOWED_CHARS,
        reported: Sequence[PlanningStory] | None = None,
        cards: Callable[[str], RecordedDelivery | None] | None = None,
    ) -> tuple[RecordedCall, ...]:
        """Each call's entry the episode does not yet record, as of now (ADR-0356 §8).

        One for each call a round proposed, refused calls and look-ups included, once
        what came of it is known, as planning is shown it (§8:2-§8:3). A tidy-up's is
        made once it started, with no outcome, or once it was refused (§8:6). At the
        freeze (``freezing``), every call still without one gets one, with no outcome.
        Each entry is made once: the calls it is made for are held as entered.

        **A done call's entry also holds what its result showed planning** (ADR-0358
        §11:2-§11:4), read off what planning renders of it
        (:func:`~ai_assistant.orchestration.planning.call_showed`): each record by its
        kind and id, never by a copy, nothing of what was held for a digest, cut to
        ``showed`` characters. A memory search's entry waits for the fetch before the
        next round, which decides which of its records planning is shown; one whose
        records were never fetched, because no round followed, keeps at the freeze the
        records it listed for planning, by id. Each result is read under the labels
        planning holds and those each result before it assigns, as planning renders them.
        The last round's first story call done also showed, in its report, the stories it
        brought the activation into (``reported``), so the last round's story calls'
        entries wait for the reads before the next round, which say what those are.

        Args:
            at: When the entries are appended.
            freezing: Whether the episode is freezing.
            showed: The composition root's bound on what an entry keeps of what its
                call showed (§11:4).
            reported: The stories the next round's report shows beside the last round's
                first story call done, read before that round; ``None`` where they are
                not read yet.
            cards: What a ``request_approval`` call's card sent, by the call's decision
                id, which its entry holds as a message call's (ADR-0361 §4:3); ``None``
                reads none.

        Returns:
            The new entries, in the order the rounds proposed their calls.
        """
        entries: list[RecordedCall] = []
        # ADR-0358 §8:1, §11:2: each result is read as planning is shown it, under the
        # labels planning holds and those each result before it in this batch assigns.
        labels = ShowingLabels(self.labels.labels)
        # A memory search's records are fetched before the next round, and what planning
        # is shown of it is known only then: its entry waits for that fetch, and only at
        # the freeze, with no round to follow, keeps the ids it listed.
        waiting = frozenset() if freezing else frozenset(self.unfetched_searches())
        last = self._rounds[-1] if self._rounds else None
        beside_given = False
        for one in self._rounds:
            round_id = one.planned.round.id
            outcomes = {
                outcome.call_id: outcome
                for outcome in call_outcomes(
                    one.planned,
                    one.authorization,
                    one.acted,
                    one.sent,
                    one.finished,
                    handed=one.handed,
                )
            }
            # A ticket is run under run_approved and runs as its capability (ADR-0361 §5:2).
            named = {planned.call.call_id: planned.call.name for planned in one.planned.calls}
            for call in one.planned.round.calls:
                if (round_id, call.call_id) in self._entered:
                    continue
                outcome = outcomes.get(call.call_id)
                started = call.name == TIDY_STORY_CAPABILITY and one.authorization is not None
                if outcome is None and not (started or freezing):
                    continue
                if outcome is not None and outcome.result_id in waiting:
                    continue
                capability = named.get(call.call_id, call.name)
                story_done = (
                    one is last
                    and outcome is not None
                    and outcome.kind is CallOutcomeKind.DONE
                    and call.name in STORY_CALL_CAPABILITIES
                )
                if story_done and reported is None and not freezing:
                    continue
                beside: Sequence[PlanningStory] = ()
                if story_done and not beside_given:
                    # As planning's report renders them (ADR-0356 §5:4).
                    beside_given = True
                    beside = reported or ()
                sent = one.sent.get(call.call_id)
                carded = _carded(one.authorization, call.call_id, cards)
                shown = (
                    None
                    if outcome is None
                    else self._showed(outcome, capability, showed, labels, beside)
                )
                entries.append(
                    RecordedCall(
                        round=round_id,
                        call_id=call.call_id,
                        capability=capability,
                        effect=one.effects.get(capability, False),
                        outcome=None if outcome is None else outcome.kind,
                        reason=None if outcome is None else outcome.reason,
                        delivered=(
                            sent.delivered
                            if sent is not None
                            else None
                            if outcome is None
                            else outcome.delivered or carded
                        ),
                        recorded_at=at,
                        marked=one.planned.read_outside
                        or (outcome is not None and outcome.digested),
                        showed=shown,
                        # ADR-0418 §6:16: the check's outcome, whole; no entry writes the
                        # built check's ``check`` from lane Q2c (ADR-0441 §2:5).
                        authority=_checked(one.authorization, call.call_id)
                        or one.checks.get(call.call_id),
                    )
                )
                self._entered.add((round_id, call.call_id))
        return tuple(entries)

    def _showed(
        self,
        outcome: CallOutcome,
        capability: str,
        bound: int,
        labels: ShowingLabels,
        started: Sequence[PlanningStory] = (),
    ) -> CallShowed | None:
        """What a call's result showed planning, as its entry keeps it (ADR-0358 §11:2)."""
        looked = self._looked_up(outcome, capability)
        if (
            capability == SEARCH_MEMORY_CAPABILITY
            and looked.records is None
            and outcome.kind is CallOutcomeKind.DONE
        ):
            # No round followed to fetch them: the records it listed, by id (§11:2), each
            # with its score as the search read it (ADR-0417 §6:2, §4:14).
            scores = self._searched_scores(outcome.result_id)
            listed = tuple(
                ShownRecord(kind=ShownRecordKind.MEMORY, id=one, score=_searched_score(scores, one))
                for one in searched_ids(outcome.result)
            )
            return shown_within(listed, bound)
        return call_showed(
            looked,
            bound=bound,
            owner_records=self.owner_records,
            labels=labels,
            started=started,
            capability=capability,
        )

    def _searched_scores(self, result_id: str | None) -> dict[str, Score]:
        """Each record's score as the done call minting ``result_id`` read it, by its id.

        A read of the assistant's own records routed record by record carries them beside
        what went to planning (``ActedCall.scores``), whether acting handed its round back
        or only that call; none for any other result.
        """
        if result_id is None:
            return {}
        for held in self._rounds:
            calls = (*(() if held.acted is None else held.acted.calls), *held.handed.values())
            for one in calls:
                if one.result_id == result_id:
                    return dict(one.scores)
        return {}

    def acted_rounds(self) -> tuple[ActedRound, ...]:
        """Every acting decision, in round order."""
        return tuple(one.acted for one in self._rounds if one.acted is not None)

    def fetched_resting_on_outside(self, outside: Sequence[str]) -> None:
        """Note what was fetched resting on outside content, and mark the episode now.

        Sets ``fetched_outside`` with what set it, each named once, in the order seen.
        ADR-0223's value for the episode is a disjunction over what the pass was given,
        and this term already makes it true, so the pass holds it from here: ADR-0286
        §4:3 carries it into every append after this one. A restart's close keeps what
        the episode stored, so without this the mark reached only the freezing write,
        which a pass cut off before it never makes (#3270).

        Args:
            outside: The ids of what was fetched resting on outside content. Nothing is
                noted where it is empty.
        """
        if not outside:
            return
        self.fetched_outside = True
        self.fetched_outside_from.update(dict.fromkeys(outside))
        if (state := active_state()) is not None:
            state.holds_external(value=True)

    @property
    def read_outside_content(self) -> bool:
        """Whether a ruling or a digest says the activation has read outside content.

        Authorizing computes it over the activation's whole record (ADR-0306 §4:5-§4:6);
        a digest that answered says so too (ADR-0308 §5:4), and so does an outside
        trigger, a relayed input, or a fetched record resting on outside content
        (ADR-0351 §5:13).
        """
        return (
            self.outside_trigger
            or self.relayed
            or self.fetched_outside
            or any(
                one.authorization is not None and one.authorization.read_outside_content
                for one in self._rounds
            )
            or any(one.outcome is DigestOutcome.ANSWERED for one in self.digests)
        )

    def outcome(self) -> str | None:
        """The episode's ``outcome``: the messages written, joined by a blank line (§10)."""
        return "\n\n".join(self.messages) if self.messages else None


# --- the conversions ---------------------------------------------------------------------


def listings_scored(outcomes: tuple[CallOutcome, ...]) -> tuple[CallOutcome, ...]:
    """Each listing of tasks and works ``outcomes`` hold, carrying its people (§2:1).

    ADR-0394 §2:1: a listing is built by code from the tasks and the works it lists and
    what their records say. The Task Manager hands back each entry with the people of
    the records the reads that built it gave (#3839), and this passes them on: no store
    is read again for a listing. A listing of none is built from no record, so anyone's.

    Args:
        outcomes: A round's call outcomes.

    Returns:
        ``outcomes``, each listing with ``tasks_from`` and ``tasks_live_from`` set.
    """
    return tuple(
        replace(
            one,
            tasks_from=BuiltFrom(_listed_from(one)),
            tasks_live_from=BuiltFrom(_live_from(one)),
        )
        if _lists(one)
        else one
        for one in outcomes
    )


def _listed_from(outcome: CallOutcome) -> tuple[Recorded, ...]:
    """Each record a call's listing was built from, as its entries carry them.

    A list pull's, a spawn's or a cancel's, and what a stopped work set up still live.
    """
    listing = outcome.tasks
    set_up = None if outcome.peer is None else outcome.peer.set_up
    return (
        *(() if listing is None else listing.built_from),
        *(() if set_up is None else set_up.built_from),
    )


def _live_from(outcome: CallOutcome) -> tuple[Recorded, ...]:
    """Each record a call's listing's live part was built from (ADR-0457 §7:4).

    A list pull's running entries, and a stopped work's running and starting activations,
    each read from the engine's live states and from no bound store.
    """
    listing = outcome.tasks
    set_up = None if outcome.peer is None else outcome.peer.set_up
    return (
        *(() if listing is None else listing.live_from),
        *(() if set_up is None else set_up.live_from),
    )


def _lists(outcome: CallOutcome) -> bool:
    """Whether a call came back with a listing of tasks and works, an empty one included."""
    return outcome.tasks is not None or (
        outcome.peer is not None and outcome.peer.set_up is not None
    )


class _DigestShown:
    """What one digest's model is shown, kept and then counted.

    Kept on the work's state as each call is made (ADR-0394 §3:1), and counted once the
    digest ends (§6:3).
    """

    def __init__(self, state: ActivationState | None, run: str) -> None:
        self._state = state
        self._run = run
        self._blocks: tuple[Block, ...] = ()

    def told(self, blocks: tuple[Block, ...]) -> None:
        """Keep every block the model has been handed, as it is handed.

        ``blocks`` is all of them, each record once, in the order handed; the work's
        state keeps those new or narrower than when last told, so the mark meets them.
        """
        changed = tuple(
            one
            for at, one in enumerate(blocks)
            if at >= len(self._blocks) or one != self._blocks[at]
        )
        self._blocks = blocks
        if self._state is not None:
            handed_digest(self._state, self._run, changed)

    def counted(self, *, counting: bool) -> None:
        """Count everything the digest's model was shown; nothing where it was shown none."""
        if self._state is not None and self._blocks:
            counted_digest(self._state, self._blocks, counting=counting)


def place_window(
    window: TranscriptWindow, *, description: str | None = CHAT_DESCRIPTION
) -> PlaceWindow:
    """The chat's window as planning is shown it: a place that takes a message.

    Each message keeps its author; the input's messages are marked as the input; and a
    message the window links to an activation, the one that took it in or wrote it,
    names that activation's episode (ADR-0303 §7:1, ADR-0307 §5:6). Each carries the id
    understanding's referent names it by, so a reference to it reaches planning as the
    item the window shows. A deleted message is not shown. A forward is someone else's,
    claimed (ADR-0323 §4:10), as is any other message whose author the place's kind
    does not establish (§4:2): each is an item of ``other``'s, whose raw text planning
    is never shown (ADR-0307 §9:2), and reaches planning through understanding's record
    alone.

    Args:
        window: The conversation's recent transcript, brought in with the input.
        description: The channel kind's description.

    Returns:
        The place, oldest item first.
    """
    inputs = {one.position for one in window.input_messages}
    shown: dict[int, TranscriptMessage | LineMessage] = {}
    for one in (*window.replied_to, *window.messages, *window.input_messages):
        if not isinstance(one, DeletedMessage):
            shown[one.position] = one
    items = tuple(
        PlaceItem(
            author=PlaceAuthor.OTHER
            if position in window.forwarded or position in window.claimed
            else PlaceAuthor.USER
            if one.author is MessageAuthor.USER
            else PlaceAuthor.ASSISTANT,
            text=one.text,
            at=one.written_at,
            is_input=position in inputs,
            episode_id=(
                None if (linked := window.links.get(position)) is None else episode_address(linked)
            ),
            # The id understanding's referent names the message by (understanding.py
            # `_message_item`), pinned equal by test_phase_path.py.
            referent_id=f"message:{position}",
            # ADR-0394 §2:1, ADR-0395 §5:3: a stored message's score, say and level, or
            # those the line's window recorded; none for one that came with the input.
            people=Recorded.of(one) if isinstance(one, TranscriptMessage) else one.people,
        )
        for position, one in sorted(shown.items())
    )
    return PlaceWindow(takes_message=True, description=description, items=items)


def _chat_older(window: TranscriptWindow, conversation_id: str) -> OlderSource:
    """Where the hub chat's older history is read from, given its window (ADR-0358 §9:2).

    The chat's window is read from its transcript, so its older history is the transcript
    before the oldest recent message the window showed.
    """
    taken = window.input_messages
    return OlderSource(
        conversation_id=conversation_id,
        before=min((one.position for one in (*window.messages, *taken)), default=None),
        shown=frozenset(one.position for one in (*window.messages, *taken, *window.replied_to)),
    )


def _line_older(
    place: PlaceWindow, window: TranscriptWindow, started: datetime | None
) -> OlderSource:
    """Where a line's older history is read from, given its place window (ADR-0358 §9:2).

    ADR-0323 §10:1: a line's window is its recent episodes on the channel and place, so its
    older history is the earlier episodes there, bounded by the activation's start,
    ``started``, where the window showed none.
    """
    return OlderSource(
        channel=window.conversation,
        episodes=frozenset(item.episode_id for item in place.items if item.episode_id is not None),
        started=started,
    )


def call_outcomes(  # noqa: PLR0913 — each decision a round holds, and what acting handed back
    planned: PlannedRound,
    authorization: RoundAuthorization | None,
    acted: ActedRound | None,
    sent: Mapping[str, _Sent] | None = None,
    finished: Mapping[str, tuple[ToolOutcome, str | None]] | None = None,
    *,
    handed: Mapping[str, ActedCall] | None = None,
) -> tuple[CallOutcome, ...]:
    """What came of one round's calls, as planning reads them, in the round's order.

    A ``text`` call is what its write came to, with what it sent, or refused by the
    message place check, where it was not allowed (ADR-0356 §7:7-§7:8, §8:4). Any
    other call planning's own check refused, or authorizing found not done, is refused;
    one authorizing sent to the user needs you, with its reason; and one it allowed is
    what acting made of it, its result under the id acting minted (ADR-0306 §5:1,
    §5:14), or needing you where the memory writer asked at write time (ADR-0321 §5:5).
    A call with no decision yet has no outcome.

    Where acting raised or was cancelled and so made nothing of the round (``acted`` is
    ``None``), a call it ``handed`` back as it finished is what acting made of it, and
    one claimed under an effect record it did not hand back is what that record holds
    (ADR-0356 §8:6, ADR-0306 §6).
    """
    refused = {one.call.call_id: one.reason for one in planned.refused}
    verdicts = {} if authorization is None else {one.call_id: one for one in authorization.verdicts}
    messages = (
        {} if authorization is None else {one.call_id: one for one in authorization.call_messages}
    )
    written = {} if sent is None else sent
    ran = (
        dict(handed or {})
        if acted is None
        else {one.call.call.decision.id: one for one in acted.calls}
    )
    round_id = planned.round.id
    outcomes: list[CallOutcome] = []
    for call in planned.round.calls:
        call_id = call.call_id
        if call_id in refused:
            outcomes.append(
                CallOutcome(round_id, call_id, CallOutcomeKind.REFUSED, reason=refused[call_id])
            )
            continue
        text = _text_outcome(round_id, call_id, written.get(call_id), messages.get(call_id))
        if text is not None:
            outcomes.append(text)
            continue
        verdict = verdicts.get(call_id)
        if verdict is None:
            continue
        if verdict.verdict is Verdict.NEEDS_YOU:
            # ADR-0361 §2:4: it ran nothing, and is asked for by request_approval alone.
            outcomes.append(
                CallOutcome(round_id, call_id, CallOutcomeKind.NEEDS_YOU, reason=verdict.reason)
            )
            continue
        if verdict.verdict is Verdict.NOT_DONE:
            # ADR-0364 §6:2: stopped before its tool ran is refused; the tool's own checks,
            # which authorizing runs first for an email (§9:8, §9:13), are not done.
            kind = CallOutcomeKind.NOT_DONE if verdict.tool_check else CallOutcomeKind.REFUSED
            outcomes.append(CallOutcome(round_id, call_id, kind, reason=verdict.reason))
            continue
        one = None if verdict.decision_id is None else ran.get(verdict.decision_id)
        if one is None:
            held = (finished or {}).get(verdict.effect_id or "")
            if acted is None and held is not None and held[0] in _EFFECT_OUTCOMES:
                # ADR-0356 §8:6: acting raised, and the call's effect record holds what
                # came of it (ADR-0306 §6).
                outcomes.append(
                    CallOutcome(round_id, call_id, _EFFECT_OUTCOMES[held[0]], reason=held[1])
                )
            continue
        if one.outcome is ActedOutcome.NEEDS_YOU:
            # ADR-0321 §5:5: a remember the writer asked about at write time needs you.
            outcomes.append(
                CallOutcome(round_id, call_id, CallOutcomeKind.NEEDS_YOU, reason=one.reason)
            )
            continue
        kind = _acted_kind(one)
        digested = one.route is ResultRoute.DIGEST
        outcomes.append(
            CallOutcome(
                round_id,
                call_id,
                kind,
                reason=one.reason,
                result_id=one.result_id,
                result=one.output if one.route is ResultRoute.PLANNING else None,
                digested=digested,
                delivered=_emailed(one),
                ran=str(one.call.call.request.tool.capability),
            )
        )
    return tuple(outcomes)


def _searched_score(scores: Mapping[str, Score], memory_id: str) -> Score:
    """The score a memory search read ``memory_id`` at (ADR-0417 §6:2, §4:14).

    Raises:
        RuntimeError: If the search carried none for it: every record a search lists for
            planning is listed with the score it was read at, so none is made up here.
    """
    score = scores.get(memory_id)
    if score is None:
        msg = "a memory search lists a record without the score it read it at"
        raise RuntimeError(msg)
    return score


def _acted_kind(one: ActedCall) -> CallOutcomeKind:
    """What came of a call acting ran, as planning is shown it (ADR-0364 §6:1-§6:2).

    A call stopped before its tool ran, by the repeat backstop, a ticket's rule or the
    invocation seam's own refusals, is refused; one whose tool ran, or whose tool's own
    checks would not take it, and did not do it is not done.
    """
    if one.outcome is ActedOutcome.NOT_DONE and one.reason in REFUSED_BEFORE_IT_RAN:
        return CallOutcomeKind.REFUSED
    return {
        ActedOutcome.DONE: CallOutcomeKind.DONE,
        ActedOutcome.NOT_DONE: CallOutcomeKind.NOT_DONE,
        ActedOutcome.UNKNOWN: CallOutcomeKind.UNKNOWN,
    }[one.outcome]


def _checked(authorization: RoundAuthorization | None, call_id: str) -> AuthorityCheck | None:
    """What ADR-0418 §6's check decided of a call, as its verdict carries it (§6:16).

    A ``text`` call's is on its message's verdict, every other call's on its own; ``None``
    where the round was not authorized or the call never reached the check.
    """
    if authorization is None:
        return None
    for one in authorization.verdicts:
        if one.call_id == call_id:
            return one.authority
    for message in authorization.call_messages:
        if message.call_id == call_id:
            return message.authority
    return None


def _carded(
    authorization: RoundAuthorization | None,
    call_id: str,
    cards: Callable[[str], RecordedDelivery | None] | None,
) -> RecordedDelivery | None:
    """What a ``request_approval`` call's card sent, by its decision (ADR-0361 §4:3)."""
    if cards is None or authorization is None:
        return None
    decided = next((one for one in authorization.verdicts if one.call_id == call_id), None)
    return None if decided is None or decided.decision_id is None else cards(decided.decision_id)


#: How an email that acting ran went, by what acting made of it (ADR-0357 §3:1-§3:3).
_EMAIL_STATUS: Final = {
    ActedOutcome.DONE: DeliveryStatus.SENT,
    ActedOutcome.NOT_DONE: DeliveryStatus.FAILED,
    ActedOutcome.UNKNOWN: DeliveryStatus.UNKNOWN,
}


def _emailed(one: ActedCall) -> RecordedDelivery | None:
    """What an email acting ran sent, where and how, or ``None`` (ADR-0357 §3:1).

    For an ``email`` whose submission was attempted, under the effect record it was
    claimed under: its words as the wording step rendered them, the platform and its
    recipients, and sent, failed or unknown, as acting found it, with the reason. *Sent*
    is the medium's last word by the time the call returns (§3:2). ``None`` for every
    other call, and for an email refused before it was claimed, such as an accidental
    repeat, which sent nothing.
    """
    request = one.call.call.request
    if str(request.tool.capability) != EMAIL_CAPABILITY or one.outcome is ActedOutcome.NEEDS_YOU:
        return None
    if one.effect_id is None:
        return None
    # ADR-0364 §9:7: authorizing ruled on the words as the wording step renders them, the
    # tags removed, so the words the call carries are the words it sent.
    words = request.parameters.get(WORDS_ARGUMENT)
    where = emailed_to(request.parameters)
    if not isinstance(words, str) or not words.strip() or where is None:
        return None
    status = _EMAIL_STATUS[one.outcome]
    reason = None if status is DeliveryStatus.SENT else (one.reason or _UNKNOWN_WRITE)
    return RecordedDelivery(
        words=words,
        went=ChannelIdentity(channel_type=EMAIL_CHANNEL_TYPE, instance_id=where),
        status=status,
        reason=reason,
    )


def _text_outcome(
    round_id: str, call_id: str, sent: _Sent | None, verdict: MessageVerdict | None
) -> CallOutcome | None:
    """What came of a ``text`` call, or ``None`` where it is no ``text`` call or not yet.

    One that needs the person's yes needs you, as any call does (ADR-0408 §2:1); a broken
    one, whose target could not be sorted, is not done, as a call its tool's own checks
    stop (ADR-0423 §3:2, ADR-0364 §6:2).
    """
    if sent is not None:
        return CallOutcome(
            round_id, call_id, sent.kind, reason=sent.reason, delivered=sent.delivered
        )
    if verdict is not None and not verdict.allowed:
        kind = CallOutcomeKind.NEEDS_YOU if verdict.needs_you else CallOutcomeKind.REFUSED
        if verdict.tool_check:
            kind = CallOutcomeKind.NOT_DONE
        return CallOutcome(round_id, call_id, kind, reason=verdict.reason)
    return None


def authorized_round(decided: RoundAuthorization) -> AuthorizedRound:
    """Authorizing's decision as acting's input: the allowed calls, in the round's order."""
    return AuthorizedRound(
        activation_id=decided.activation_id,
        round_id=decided.round_id,
        calls=tuple(
            AuthorizedCall(one.call, deliberate_repeat=one.deliberate_repeat, recorded=one.recorded)
            for one in decided.allowed
        ),
        story_activations=decided.story_activations,
    )


def digested_evidence(digested: Digested, labels: Sequence[PlanningLabel]) -> DigestedEvidence:
    """A recorded digest as planning is shown it, each item under its source's thing.

    The digest records each item's source by label (ADR-0308 §4:15); planning names it
    by the thing that label names, so the labels the digest took resolve it.
    """
    named = {one.label: one for one in labels}
    items: list[DigestItem] = []
    for item in digested.digest.evidence:
        source = named.get(item.source)
        if source is None:  # pragma: no cover — the digest took every label it recorded
            continue
        items.append(DigestItem(text=item.text, source_kind=source.kind, source_id=source.id))
    return DigestedEvidence(
        result_id=digested.result_id,
        answered=digested.digest.outcome is DigestOutcome.ANSWERED,
        items=tuple(items),
        question=None if digested.result_id is None else digested.digest.question,
        # Reading 1: what the digest read, each record's people, whose meet is its own;
        # and each record's say and level, which its findings carry (ADR-0407 §4:4).
        built_from=BuiltFrom(
            tuple(Recorded(people=one.people, said=one.said) for one in digested.blocks)
        ),
    )


# --- the recorders -----------------------------------------------------------------------


class _RoundRecorder:
    """Planning's ``RoundRecorder``, over the episode writer (ADR-0307 §2:4).

    It adds the round and its labels to the state of the activation this task runs,
    which the open episode is built from, and extends the episode (ADR-0286 §3). The
    writer never raises but for a cancellation: a failed append ends capture, and holds
    nothing back (§3:7). A pass no channel admitted has no episode, and records nothing.
    """

    def __init__(self, path: PhasePath) -> None:
        self._path = path

    async def record(
        self, planning_round: PlanningRound, labels: tuple[PlanningLabel, ...]
    ) -> None:
        """Add the round and its labels to the activation's record, and extend it."""
        state = active_state()
        if state is None:
            return
        state.recorded_round(planning_round, labels)
        await _extended(state, self._path.append)


class _DigestRecorder:
    """Digesting's ``DigestRecorder``, over the episode writer (ADR-0308 §5:2).

    As :class:`_RoundRecorder`, for a digest and the labels it took.
    """

    def __init__(self, path: PhasePath) -> None:
        self._path = path

    async def record(self, digest: ActivationDigest, labels: tuple[PlanningLabel, ...]) -> None:
        """Add the digest and its labels to the activation's record, and extend it."""
        state = active_state()
        if state is None:
            return
        state.recorded_digest(digest, labels)
        await _extended(state, self._path.append)


async def _extended(state: ActivationState, append: Callable[[], Awaitable[None]]) -> None:
    """Extend the episode with what the record now holds, one append at a time.

    Each append writes the whole record as it stands. A recorder that finds another
    extending the episode awaits the owner's next append, which begins after its
    addition and so carries it, and returns once that append has returned: a digest is
    recorded only then (ADR-0308 §5:2, ADR-0286 §3:1). Digests recorded side by side
    would otherwise race the writer's conditioned write and end capture (ADR-0286 §3:4).
    No lock is taken (ADR-0306 §5:17). Where the owner stops before that append, a
    waiting recorder takes the appends over.
    """
    while state.extending:
        if state.extension is None:
            state.extension = asyncio.get_running_loop().create_future()
        # Shielded: a waiting recorder cancelled leaves the owner's append to the rest.
        if await asyncio.shield(state.extension):
            return
    state.extending = True
    owed: asyncio.Future[bool] | None = None
    try:
        await append()
        while state.extension is not None:
            owed, state.extension = state.extension, None
            await append()
            owed.set_result(True)
            owed = None
    finally:
        state.extending = False
        for left in (owed, state.extension):
            if left is not None and not left.done():
                left.set_result(False)
        state.extension = None


# --- the path ------------------------------------------------------------------------------


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _never() -> bool:
    return False


def _new_effect_id() -> str:
    return f"effect:{uuid4().hex}"


def _place_id(conversation_id: str) -> str:
    """The place a message goes into: the conversation, by its id (ADR-0306 §6)."""
    return place_of(conversation_channel(conversation_id))


#: Why a call of a round held back for an offer was not done (ADR-0349 §7:14), as
#: planning reads it.
_HELD_BACK: Final = (
    "not run: newer input was offered to this work before this round acted, so the round "
    "is planned again with the offer shown"
)
#: Why a call of a round whose answer to an offer did not come to what it asked was not
#: done (ADR-0352 §4:2), as planning reads it: ``{facts}`` is what each such answer came
#: to, by :func:`~ai_assistant.orchestration.planning.answer_fact`.
_NOT_TAKEN: Final = (
    "not run: this round's answer to an offer did not come to what it asked, so the round "
    "is planned again with what the answer came to: {facts}"
)
#: How a held-back call's reason names the work that offered the input, which carries no
#: label: the answer's result beside it names that work by its ``E`` label.
_OFFERING_WORK: Final = "the work that offered the input"


def _not_taken(answering: _Answering, caller: MatterCaller | None) -> str:
    """Why each held-back call of a round was not done: what its answers came to (§4:2).

    One fact for each distinct way an answer of the round did not come to what it asked:
    one refused before acting was not allowed, then each that ran says what it came to,
    in the round's order, and one whose arguments or records failed was not done.
    """
    facts: list[NotAsAsked] = []
    if answering.refused:
        facts.append(NotAsAsked.NOT_ALLOWED)
    for one in answering.first.allowed:
        decision = one.call.decision.id
        if caller is not None and decision in caller.as_asked:
            continue
        why = NotAsAsked.NOT_DONE if caller is None else caller.not_as_asked.get(decision)
        facts.append(NotAsAsked.NOT_DONE if why is None else why)
    shown = dict.fromkeys(facts or [NotAsAsked.NOT_DONE])
    return _NOT_TAKEN.format(
        facts="; ".join(answer_fact(why, offering=_OFFERING_WORK) for why in shown)
    )


def _position(item: PlaceItem) -> int | None:
    """A place-window item's position in its medium, where its referent names one."""
    referent = item.referent_id
    if referent is None or not referent.startswith("message:"):
        return None
    held = referent.removeprefix("message:")
    return int(held) if held.isdigit() else None


def _in_order(
    items: Sequence[PlaceItem], sent: Sequence[tuple[datetime, PlaceItem]]
) -> tuple[PlaceItem, ...]:
    """``items`` with each of ``sent`` placed where the medium's order puts it.

    The window keeps its own order, oldest first. Each new item goes after every item
    the medium holds before it: by position where both carry one, the medium's own
    order, which a clock set back never reverses, and by the time each was sent where
    either carries none. So a take brought in a later round still lands among the
    messages it came between.
    """
    merged = list(items)
    for at, item in sorted(sent, key=lambda pair: _order_key(pair[1], pair[0])):
        index = len(merged)
        while index > 0 and _comes_after(merged[index - 1], item, at):
            index -= 1
        merged.insert(index, item)
    return tuple(merged)


def _order_key(item: PlaceItem, at: datetime) -> tuple[int, datetime]:
    """The order new items are placed in: by position, and by time without one."""
    position = _position(item)
    return (-1 if position is None else position, at)


def _comes_after(before: PlaceItem, item: PlaceItem, at: datetime) -> bool:
    """Whether ``before``, already in the window, belongs after ``item`` (sent ``at``)."""
    mine, theirs = _position(item), _position(before)
    if mine is not None and theirs is not None:
        return theirs > mine
    return before.at is not None and before.at > at


def _held_back(one: _Round) -> bool:
    """Whether ``one``'s acts were held back, so its message was never written.

    For an offer it was not shown (ADR-0349 §7:14), or because an answer of it did not
    come to what it asked (ADR-0352 §4:2).
    """
    return one.not_taken or (one.acted is not None and one.acted.set_aside)


@dataclass(frozen=True, slots=True)
class _Answering:
    """A round that answers an offer, split as acting dispatches it (ADR-0352 §4:1).

    Attributes:
        decided: Authorizing's decision for the whole round.
        first: The same decision, its allowed answer calls alone and no message: what
            is dispatched first, and alone.
        rest: Every other allowed call, in the round's order.
        refused: Whether an answer call of the round was not allowed, refused by
            planning's own check or by authorizing, so it cannot come to what it asked
            (§4:2).
    """

    decided: RoundAuthorization
    first: RoundAuthorization
    rest: tuple[AllowedCall, ...]
    refused: bool


def _answering(latest: _Round, decided: RoundAuthorization) -> _Answering | None:
    """The round split for answering first, or ``None`` where it makes no answer call."""
    asked = [
        call.call_id for call in latest.planned.round.calls if call.name == ANSWER_OFFER_CAPABILITY
    ]
    if not asked:
        return None
    allowed = {one.call_id for one in decided.verdicts if one.verdict is Verdict.ALLOWED}

    def answers(one: AllowedCall) -> bool:
        return str(one.call.request.tool.capability) == ANSWER_OFFER_CAPABILITY

    return _Answering(
        decided=decided,
        first=replace(
            decided,
            allowed=tuple(one for one in decided.allowed if answers(one)),
            message=None,
            call_messages=(),
        ),
        rest=tuple(one for one in decided.allowed if not answers(one)),
        refused=any(call_id not in allowed for call_id in asked),
    )


def _in_round_order(decided: RoundAuthorization, *parts: ActedRound) -> ActedRound:
    """``parts``' calls as one acting decision, in the round's order (ADR-0306 §5)."""
    order = {one.call.decision.id: index for index, one in enumerate(decided.allowed)}
    calls = sorted(
        (one for part in parts for one in part.calls),
        key=lambda one: order.get(one.call.call.decision.id, len(order)),
    )
    return ActedRound(round_id=decided.round_id, calls=tuple(calls))


def _commits(latest: _Round, decided: RoundAuthorization) -> bool:
    """Whether acting would dispatch something of the round that commits (ADR-0332 §3:2).

    A call that is not a pure read as ADR-0341 §2:1 defines it (:func:`is_pure_read`),
    or the round's message where it would be written. A call whose capability declares
    a write is not a pure read, a story call, ``remember`` and a tidy-up's write to the
    hub's own records among them, and neither is one that leaves the hub or one in the
    world. A look-up in memory or of a story writes nothing and stays in the hub, so it
    does not commit.
    """
    verdict = decided.message
    message = (
        verdict is not None
        and verdict.allowed
        and verdict.effect_id is not None
        and latest.planned.message is not None
    )
    # ADR-0356 §7:7: a ``text`` call is the round's message in the form of a call.
    texts = any(one.allowed and one.effect_id is not None for one in decided.call_messages)
    return (
        message or texts or any(not is_pure_read(one.call.request.tool) for one in decided.allowed)
    )


def _commitment(
    state: ActivationState, latest: _Round, decided: RoundAuthorization
) -> ActedRound | None:
    """Acting's commitment step for the latest round, or ``None`` where it may run.

    ADR-0349 §7:14, after the wait before an act and **in one synchronous step** with no
    await between: where the stop mark is set, nothing of the round is dispatched and the
    pass ends on the stop (ADR-0297 §4); where an offer is open to this activation that
    this round's planning was not shown, made before the wait or during it, none of its
    calls and not its message is dispatched, each allowed call is not done with the
    reason, and planning runs a round again, shown the offer; and otherwise the
    activation is marked committed, if it was not already
    (:meth:`ActivationState.commit`).

    Returns:
        ``None`` where the round runs. Otherwise acting's decision for it, present and
        dispatching nothing by any path.
    """
    if state.stopped:
        _log.info("phase_round_not_acted", stage="acting", reason="stopped")
        return ActedRound(round_id=decided.round_id)
    if any(offering not in latest.offers_shown for offering in state.offers):
        _log.info("phase_round_held_back", stage="acting", reason="offer")
        return ActedRound(
            round_id=decided.round_id,
            calls=tuple(
                ActedCall(call=one, outcome=ActedOutcome.NOT_DONE, reason=_HELD_BACK)
                for one in authorized_round(decided).calls
            ),
            set_aside=True,
        )
    if state.commit() is Commitment.STOPPED:  # pragma: no cover — read just above
        return ActedRound(round_id=decided.round_id)
    return None


#: Why a ``text`` call of a round the stop ended before it was dispatched was not sent.
_STOPPED_UNSENT: Final = "the work was stopped before it was sent"


def _unsent(latest: _Round, reason: str) -> None:
    """Hold each ``text`` call the latest round may send as not done, unwritten, for ``reason``.

    ADR-0349 §7:14, ADR-0352 §4:2: a round whose acts were held back writes no message,
    a ``text`` call included (ADR-0356 §7:7), and sent nothing.
    """
    decided = latest.authorization
    if decided is None:
        return
    for one in decided.call_messages:
        if one.allowed and one.call_id is not None:
            latest.sent.setdefault(one.call_id, _Sent(CallOutcomeKind.NOT_DONE, reason=reason))


def _working(given: PhasePass) -> PhaseWorking:
    """The pass's phase working set, which a phase stage runs only where it is held.

    Raises:
        RuntimeError: If the pass runs no phases, which the rules make impossible.
    """
    working = given.phases
    if working is None:
        msg = "a phase stage runs only on a pass the phases plan (ADR-0309 §2:6)"
        raise RuntimeError(msg)
    return working


def _expired(message: str) -> Callable[[PhasePass], Exception | None]:
    """A phase stage is not entered once the pass's deadline has passed (ADR-0280 §5)."""

    def expired(given: PhasePass) -> Exception | None:
        if given.deadline <= asyncio.get_running_loop().time():
            return ModelTimeoutError(message)
        return None

    return expired


def _ended_by(state: ActivationState, rule: ControllerRule) -> bool:
    """Whether the pass's end entry is due ``rule``."""
    entries = state.stages.entries
    return bool(entries) and entries[-1].stage is ControllerStage.END and entries[-1].due is rule


def _listed(capability: str, outcome: ToolOutcome) -> str:
    """One effect, as *couldn't finish* lists it: done, or not known to be."""
    if outcome is ToolOutcome.INDETERMINATE:
        return f"the tool {capability} may have run; whether it did is not known"
    return f"the tool {capability} ran"


def _stopped(state: ActivationState | None) -> bool:
    """Whether the pass ended on a stop, which writes nothing (ADR-0295 §3:3)."""
    return state is not None and _ended_by(state, ControllerRule.STOPPED)


def _unfinished(working: PhaseWorking, state: ActivationState | None) -> bool:
    """Whether a pass that returned did not finish, so *couldn't finish* is owed.

    ADR-0317 §3:2-§3:4: the round limit or the loop guard ended it, whatever earlier
    rounds wrote, or its last message was refused or lost with none recorded after it.
    Any other pass that returned has finished, a silent one included (§2), and a stop
    owes nothing (§3:6). A place that takes no message is never written to, so there
    only the round limit and the loop guard, which counts as a stage's failure (§3:3),
    leave the activation unfinished (ADR-0313 §4:5).
    """
    if _stopped(state):
        return False
    ended = state is not None and (
        _ended_by(state, ControllerRule.ROUND_LIMIT_REACHED)
        or _ended_by(state, ControllerRule.STAGE_REPEATED)
    )
    return ended or (working.place.takes_message and working.undelivered)


async def place_name(
    blocks: PersonBlocks | None, facts: WorkFacts | None, *, sight: Sight, stage: str
) -> str | None:
    """The name alone of the person whose place a work that is no person's is at.

    ADR-0375 §6:3: in a work that is no person's, a person's name, alone of their
    profile's fields, is rendered where it says whose place it is, whose account an input
    came by and who wrote an earlier item. Whose place it is is whom the work is for, as
    its facts read it: whoever the connection it came by belongs to, where no sender is
    identified (ADR-0368 §3:3), the owner until a later decision admits another
    (milestone 5). A person the system does not serve is never read (:func:`served`).

    One read of the person-model store, of which the name alone is kept: nothing else of
    the profile, no pin and no person block leaves here (§6:4). A store that cannot be
    read, a person it does not hold or a name not set gives ``None``, and ADR-0353 §4:1's
    words stand.

    **Bound to the work's sight** (ADR-0383 §7:7): the read is of the person-model store
    bound to ``sight``, so a person whose domain the sight does not see is one the store
    does not hold, and gives ``None`` as one never written.

    Args:
        blocks: The person blocks, whose store is read; ``None`` where none is wired.
        facts: The work's facts as they stand; ``None`` where none were recorded.
        sight: The sight the work carries, which binds the read.
        stage: The stage asking, named in the log entry of a read that failed.

    Returns:
        The name, or ``None``.
    """
    named = await place_named(blocks, facts, sight=sight, stage=stage)
    return None if named is None else named[0]


async def place_named(  # noqa: PLR0913 — the read, its work's facts and sight, and its two choices
    blocks: PersonBlocks | None,
    facts: WorkFacts | None,
    *,
    sight: Sight,
    stage: str,
    chosen_by: ChosenBy | None = None,
    start: StartTest | None = None,
) -> tuple[str, Profile] | None:
    """:func:`place_name`'s name, with the profile it was read from.

    The profile is what a block naming the person is rendered from, whose score is its
    people (ADR-0394 §2:1); nothing else of it is rendered.

    **Chosen by the voices of the work's own inputs** (ADR-0410 §2:1, §2:2): where their
    ground decides, the name is given only where its field's say and level, its latest
    logged change's (§3:1), are below none of ``chosen_by``'s voices, and the profile
    handed with it is a view of the name alone, counting at that field's say and level
    (§3:2). Where it counts, or ``chosen_by`` is ``None``, the name and the profile are
    as built.

    **Tested at the start** (ADR-0454 §2:2, §3:1): the name is given only where ``start``
    shows its part too, the same start the work's person block takes, whatever the mode.

    Args:
        blocks: The person blocks, whose store is read; ``None`` where none is wired.
        facts: The work's facts as they stand; ``None`` where none were recorded.
        sight: The sight the work carries, which binds the read.
        stage: The stage asking, named in the log entry of a read that failed.
        chosen_by: The voices the work's items are chosen by, fixed on its state
            (:func:`~ai_assistant.orchestration.cut.shown_chosen_by`); ``None`` chooses nothing.
        start: The work's start test
            (:func:`~ai_assistant.orchestration.person_block.start_test`); ``None`` tests
            nothing.

    Returns:
        The name and its profile, or ``None`` where :func:`place_name` gives none, or the
        voices or the start test leave the name out.
    """
    if blocks is None or facts is None or facts.for_whom.kind is not WorkForKind.PERSON:
        return None
    person_id = facts.for_whom.id
    if person_id is None or not served(person_id):
        return None
    try:
        model = await blocks.people(sight).read(person_id)
    except PersonModelStoreError:
        _log.warning("place_name_unread", stage=stage)
        return None
    if model is None:
        return None
    chosen = chosen_profile(model, chosen_by, shows=frozenset({ProfileField.NAME}), start=start)
    name = chosen.profile.value(ProfileField.NAME)
    return None if name is None else (name, chosen.profile)


def failing_stage(state: ActivationState | None) -> ControllerStage | None:
    """The stage whose failure ended the pass, read off its record, or ``None``.

    Read as the controller chose it (ADR-0280 §5, ADR-0309 §3:3-§3:4): the step just
    before an end entry due ``stage_failed`` is its last entry, with the one run
    beside it where there was one, the two sharing their rule and their start, the
    first's entry ahead of the second's. Its first entry not ``done`` ended the pass: a
    stage that failed beside another is recorded ``failed`` too, once cancelled, but it
    is never what ended it. ``None`` where the pass did not end on a stage's failure,
    such as one that failed before its first stage ran.
    """
    if state is None or not _ended_by(state, ControllerRule.STAGE_FAILED):
        return None
    ran = state.stages.entries[:-1]
    if not ran:
        return None
    last = ran[-1]
    step = [
        one
        for one in ran[-2:]
        if one is last
        or (
            one.stage is not last.stage and (one.due, one.started_at) == (last.due, last.started_at)
        )
    ]
    return next((one.stage for one in step if one.outcome is not StageOutcome.DONE), None)


def _fetched_external(fetched: Fetched | None) -> bool:
    """Whether a record the windows or recall brought rests on outside content (ADR-0223)."""
    return bool(_fetched_outside(fetched))


def _fetched_outside(fetched: Fetched | None) -> tuple[str, ...]:
    """The ids of the records the windows or recall brought resting on outside content.

    An episode counts by its provenance, its input from outside, whose understood
    meaning planning is still shown (ADR-0303 §3:2), or its evidence (ADR-0308
    §5:4-§5:5), whether or not the round that reads it keeps notes; a marked note of its
    rounds is counted where planning is shown it, and by authorizing from its label. A
    memory record counts by its provenance (ADR-0223).
    """
    if fetched is None:
        return ()
    records = (*(fetched.episodes or ()), *fetched.recalled)
    return tuple(
        one.id
        for one in records
        if (
            rests_on_outside_content(one)
            if isinstance(one, EpisodicMemory)
            else one.rests_on_outside_content
        )
    )


def _window_records(given: PhasePass) -> tuple[MemoryRecord, ...]:
    """The stored records the pass's windows gave the activation (ADR-0276 §3-§4).

    The episode window's records as the understanding phase fetched them. The channel
    window gives none: a supplied item and a transcript message are not stored records.
    """
    fetched = given.understanding_fetch
    return () if fetched is None or fetched.episodes is None else fetched.episodes


def _hold_given(given: PhasePass, working: PhaseWorking, state: ActivationState | None) -> None:
    """Hold what the stages before planning gave the activation (ADR-0309 §5:10).

    The windows' records; the first recall run's kept records as the understanding phase
    fetched them; the episodes of the candidate stories it was shown (ADR-0300 §6:1);
    and every memory of the person block a stage was shown (ADR-0338 §7:1), as the
    activation's state holds them. Held again on each call, which holds each record once.
    """
    if state is not None:
        working.supplied.obtained(state.person_given)
    working.supplied.windows(_window_records(given))
    fetched = given.understanding_fetch
    if fetched is not None:
        working.supplied.obtained(fetched.recalled)
    candidates = given.story_candidates
    if candidates is not None:
        working.supplied.obtained(record for view in candidates.views for record in view.episodes)


def _found_outside(found: Fetched) -> tuple[str, ...]:
    """The ids of the found episodes planning is shown resting on outside content (ADR-0223).

    Counted as the episode window's are. A found memory record whose source is outside
    is never shown to planning (ADR-0308 §3:3), and one whose source is not outside rests
    on none, so only an episode can count.
    """
    return tuple(
        one.id
        for one in found.recalled
        if isinstance(one, EpisodicMemory) and rests_on_outside_content(one)
    )


def _recalled_stories(*decisions: Recalled | None) -> dict[str, tuple[str, ...]]:
    """The stories each found episode is in, as its run recorded them (ADR-0300 §7:2)."""
    return {
        item.id: tuple(item.stories)
        for decision in decisions
        if decision is not None
        for item in decision.result.items
        if item.stories
    }


def _kept_outside(*decisions: Recalled | None) -> tuple[str, ...]:
    """The memory records the runs kept whose source is outside, once each, in order.

    Read off each kept item's recorded origin (ADR-0306 §5:16, ADR-0281 §6): a memory
    resting on recorded outside content (ADR-0328 §2:5-§2:6). A found episode is never digested,
    and is shown by its records instead (ADR-0308 §3:1).
    """
    return tuple(
        dict.fromkeys(
            item.id
            for decision in decisions
            if decision is not None
            for item in decision.result.items
            if item.kind is MemoryKind.MEMORY and item.rests_on_recorded_external_content
        )
    )


@dataclass(frozen=True)
class _DigestRuns:
    """One ``digesting`` stage for recall's digest and a round's (ADR-0308 §4, ADR-0309 §3).

    ``recall_undigested`` makes digesting due for recall's digest before the first
    round, and ``round_authorized`` runs it beside acting for a round's results. The
    controller runs one stage per name, so this one runs recall's digest while that
    row's facts hold, and the round's otherwise. Recall's digest is decided before
    either returns, so the row does not answer again.
    """

    recall: ControllerStageRun[PhasePass]
    rounds: ControllerStageRun[PhasePass]

    @property
    def name(self) -> ControllerStage:
        """Digesting, under either row."""
        return ControllerStage.DIGESTING

    async def run(self, state: PhasePass) -> StageResult:
        """Run recall's digest where it is due, else the latest round's digests."""
        if recall_digest_due(_working(state)):
            return await self.recall.run(state)
        return await self.rounds.run(state)


@dataclass(frozen=True)
class _RecallRuns[P: PhasePass]:
    """One ``recall`` stage over both runs, the rows deciding which is due (ADR-0308 §2).

    ``not_recalled`` makes recall due while the pass has no first decision, and
    ``understood_not_recalled`` once it has one, so the first run runs where there is
    none and the second otherwise. Each run records its own decision before it returns.
    ``rerun_due`` makes it due for a work's re-run, which runs as the first run does
    (ADR-0394 §4:5): ``rerun`` answers where it is due.
    """

    first: ControllerStageRun[P]
    again: ControllerStageRun[PhasePass]
    rerun: Callable[[P], bool] | None = None

    @property
    def name(self) -> ControllerStage:
        """Recall, under either row."""
        return ControllerStage.RECALL

    async def run(self, state: P) -> StageResult:
        """Run the first run where there is no decision or the re-run is due, else the second."""
        if state.recalled is None or (self.rerun is not None and self.rerun(state)):
            return await self.first.run(state)
        return await self.again.run(state)


class PhasePath:
    """The phases' stages, and what one activation's rounds need around them.

    Built by the composition root on every deployment (ADR-0309 §2:6). The
    engine attaches its episode append, starts each activation's working set with
    :meth:`begin`, hands the controller :meth:`stages` beside its own, and runs the
    pass through :meth:`run`, which writes the *couldn't finish* message where it is
    owed and carries what the episode freezes with.
    """

    def __init__(  # noqa: PLR0913, PLR0915 — the four phases' seams, the tools, the writer, the store, and the provisional numbers
        self,
        *,
        completer: ToolCallingCompleter,
        provider: StructuredCompleter,
        authorizing: AuthorizingStage,
        acting: ActingStage,
        tools: PhaseTools,
        stores: BoundStores,
        writer: MessageWriter,
        round_limit: int,
        round_wait: timedelta,
        excerpt_chars: int,
        planning_prompt: PromptTemplate,
        digesting_prompt: PromptTemplate,
        part_chars: int,
        recall_cap: int,
        recall_digest_wait: timedelta,
        capabilities: Sequence[str] | None = None,
        planning_model: str | None = None,
        story_reads: StoryReads | None = None,
        label_arguments: Mapping[str, Mapping[str, LabelKinds]] | None = None,
        story_calls: StoryCalls | None = None,
        look_ups: LookUps | None = None,
        showed_chars: int = SHOWED_CHARS,
        now: Callable[[], datetime] = _utcnow,
        timezone: str = "UTC",
        new_effect_id: Callable[[], str] = _new_effect_id,
        diagnostics: DiagnosticSink | None = None,
        tables: PermissionTableStore | None = None,
        things: ThingRecordStore | None = None,
    ) -> None:
        """Wire the path.

        Args:
            completer: The native tool-calling seam planning's rounds go through.
            provider: The structured seam a digest's calls go through (ADR-0308 §4:10,
                ADR-0354 §9:1).
            authorizing: The authorizing stage, built over :class:`PhaseTools`.
            acting: The acting stage, its invoker :class:`PhaseTools`.
            tools: The thin path's registry and invoker.
            stores: The holder that binds stores for a pass (ADR-0383 §9:1), wired with
                the plan and memory stores, every read and write this path makes for a
                work going through them bound to its sight (§7:7): the plan store a
                message's effect record is claimed in, and the memory store planning
                fetches recall's kept records from (ADR-0282 §2:4).
            writer: The place's writer.
            capabilities: The capabilities planning is offered, by name (§4:2), or
                ``None``, the default, for every one ``tools`` advertises, read as each
                round is planned. Either way the clock is left out (#2942).
            round_limit: The most rounds an activation runs (ADR-0307 §8:4).
            round_wait: How long the step running a round's calls waits on its
                digests at most: the call's deadline that bounds the wait (§8:2).
            excerpt_chars: The bound planning cuts another episode's texts to.
            planning_prompt: Planning's instruction template, as the composition root
                read it at start (ADR-0334 §3:5), handed on to planning.
            digesting_prompt: Digesting's instruction template, as the composition
                root read it at start (ADR-0334 §3:5), handed on to digesting.
            part_chars: ``DIGEST_PART_CHARS`` (ADR-0308 §4:9).
            recall_cap: ``RECALL_SECOND_RUN_CAP``: how many records recall's second
                run keeps in all (ADR-0308 §2:4-§2:5).
            recall_digest_wait: The deadline bounding recall's digest, its fetch
                included, cut to what the pass has left (ADR-0308 §4:11 names only a
                result's; this one is the composition root's).
            planning_model: Optional ``"provider:model"`` override for planning.
            story_reads: What planning is shown of stories (ADR-0307 §6:1), or
                ``None`` where no story store is wired, which shows it none.
            label_arguments: For an offered capability, which of its arguments name
                things by label and what kind of thing each names, such as the story
                calls' (ADR-0307 §5:2); planning maps them to ids, and refuses whole a
                call naming a label it was never shown (§5:3).
            story_calls: The story calls' runner, whose check refuses whole, before
                authorizing, a move or a split naming a note the story it moves from does
                not hold as the stories stand then, or naming any note on a pass that may
                not show the owner's records (ADR-0307 §5:3-§5:4, §6:5); ``None`` where no
                story call is offered.
            look_ups: The look-ups' runner, the same object acting reaches through its
                own-records seam, whose scope this path opens around acting so a
                look-up reads under the pass's audience (ADR-0307 §6:6); ``None``
                where no look-up is offered.
            showed_chars: The bound, in characters, on what a call's entry keeps of what
                its result showed (ADR-0358 §11:4).
            now: The clock a step's start and an effect's claim are read from.
            timezone: The IANA name of the zone planning is shown the current time in
                (#2964), handed on to planning: ``Settings.timezone``.
            new_effect_id: Mints the *couldn't finish* message's effect record id.
            diagnostics: The diagnostic record's write seam, handed on to planning
                and digesting, which this path builds (ADR-0314 §4:4); ``None`` where
                the record is off. The path itself writes no entry (§4:2).
            tables: The table store, the **same** one the authorizer's check reads: what a
                work is offered and shown is narrowed to what its authority could use
                (ADR-0368 §8, read of rows, ADR-0418 §6:21). ``None`` where no check is
                wired, which narrows nothing.
            things: The store of whose each thing is, read for the Connections section
                as ADR-0381 §6:3 has it; ``None`` reads every connection as having no
                record (§5:1).

        Raises:
            ValueError: If ``round_limit`` is below 1, ``round_wait`` or
                ``recall_digest_wait`` not positive, ``recall_cap`` below 1 or above
                ``RECALLED_ITEMS_MAX``, or ``showed_chars`` below 1.
        """
        if showed_chars < 1:
            msg = "an entry keeps at least one character of what its call showed"
            raise ValueError(msg)
        if round_limit < 1:
            msg = "the round limit is at least one round (ADR-0307 §8:4)"
            raise ValueError(msg)
        if round_wait <= timedelta(0):
            msg = "a round's wait is positive (ADR-0307 §8:2)"
            raise ValueError(msg)
        if recall_digest_wait <= timedelta(0):
            msg = "recall's digest's deadline is positive (ADR-0308 §4:11)"
            raise ValueError(msg)
        if not 1 <= recall_cap <= RECALLED_ITEMS_MAX:
            msg = "the second run's cap is between 1 and RECALLED_ITEMS_MAX (ADR-0308 §2:5)"
            raise ValueError(msg)
        self._now = checked_clock(now, owner="PhasePath")
        self._planning = PlanningStage(
            completer=completer,
            recorder=_RoundRecorder(self),
            excerpt_chars=excerpt_chars,
            prompt=planning_prompt,
            model=planning_model,
            now=now,
            timezone=timezone,
            diagnostics=diagnostics,
        )
        self._digesting = DigestingStage(
            provider=provider,
            recorder=_DigestRecorder(self),
            part_chars=part_chars,
            prompt=digesting_prompt,
            now=now,
            diagnostics=diagnostics,
        )
        self._authorizing = authorizing
        self._acting = acting
        self._tools = tools
        self._stores = stores
        self._writer = writer
        self._capabilities = None if capabilities is None else tuple(capabilities)
        self._round_limit = round_limit
        self._round_wait = round_wait
        self._new_effect_id = new_effect_id
        self._recall_cap = recall_cap
        self._recall_digest_wait = recall_digest_wait
        self._story_reads = story_reads
        self._tables = tables
        self._things = things
        self._label_arguments: dict[str, Mapping[str, LabelKinds]] = {
            name: dict(arguments) for name, arguments in (label_arguments or {}).items()
        }
        # ADR-0357 §2:4: a ``text`` call's ``via`` names a place by its L label or a
        # platform by name, so it is resolved by the phases (`_text_place`), never by the
        # judge's label check, which would refuse a platform.
        self._story_calls = story_calls
        self._look_ups = look_ups
        self._showed_chars = showed_chars
        # ADR-0338 §11:2: the person model's calls, attached only where a store is wired.
        self._person_calls: PersonModelCalls | None = None
        self._person_blocks: PersonBlocks | None = None
        # ADR-0350 §4: the Task Scheduler's calls, attached only where it is wired.
        self._task_calls: ScheduledTaskCalls | None = None
        # ADR-0361 §2, §5: the Approvals channel's calls, and the tickets an activation
        # holds, attached only where it is wired.
        self._approval_calls: ApprovalCalls | None = None
        self._tickets: TicketsHeld | None = None
        # ADR-0349 §4-§7: what crosses the engine's activations, attached by the engine.
        self._matters: Matters | None = None
        # ADR-0394 §6:1: the engine's mode, which counts until a later build decides.
        self._cut_mode = CutMode.COUNT
        self._connections: ConnectionsSource | None = None
        # ADR-0396 §3: a place's audience, and the line's chat's a card is posted into,
        # attached by the engine, which reads each place's kind's declaration.
        self._audience: Callable[[str], PeopleSet] | None = None
        self._card_line: PeopleSet | None = None
        # ADR-0411 §2:2: whose own place a place is, read now, attached with the audiences.
        self._whose_own: Callable[[str], Awaitable[str | HolderUnread | None]] | None = None
        self._append: Callable[[], Awaitable[None]] | None = None
        self._spawn: Callable[[Coroutine[None, None, None]], None] = self._spawn_held
        self._closing: Callable[[], bool] = _never
        # The tidy-ups this path started itself, held so none is collected mid-run,
        # where no engine is attached to track them.
        self._held: set[asyncio.Task[None]] = set()

    def attach(
        self,
        append: Callable[[], Awaitable[None]],
        *,
        spawn: Callable[[Coroutine[None, None, None]], None] | None = None,
        closing: Callable[[], bool] | None = None,
    ) -> None:
        """Attach the engine's episode append, and its seams for work nobody waits on.

        Args:
            append: Extends the current activation's open episode.
            spawn: Starts a coroutine as work the engine tracks and drains at shutdown,
                in a context of its own; a tidy-up call runs under it (ADR-0307 §7:2).
                Unattached, this path holds the task itself.
            closing: Whether the engine's shutdown has begun, after which no tidy-up
                starts: what it would take in stays pending (ADR-0300 §5).
        """
        self._append = append
        if spawn is not None:
            self._spawn = spawn
        if closing is not None:
            self._closing = closing

    def _work_plans(self) -> Bound[PlanStore]:
        """The plan store, bound to the running work's sight (ADR-0383 §7:7).

        Read, never made (§9:2), as each read is made, so a join that narrows the sight
        narrows the next read (§6:6).

        Raises:
            RuntimeError: Where no admitted work is running here.
        """
        return self._stores.plans(work_sight())

    def _work_memory(self) -> Bound[MemoryStore]:
        """The memory store, bound to the running work's sight (ADR-0383 §7:7).

        Raises:
            RuntimeError: Where no admitted work is running here.
        """
        return self._stores.memory(work_sight())

    async def _requests(self, request_ids: Sequence[str]) -> Sequence[ApprovalRequest]:
        """The approval requests named, read by the calling work's sight (§7:4, §7:7).

        What a change under a ticket reads its request from (ADR-0362 §2:1): a request
        the sight does not see is read as one never written (§8:2).
        """
        return await self._work_plans().approval_requests(request_ids)

    def attach_person_model(self, blocks: PersonBlocks) -> None:
        """Offer planning the person model's three calls, over the stores ``blocks`` reads.

        ADR-0338 §8:4-§8:8. The engine attaches the person block's assembly here exactly
        where it is handed one, so the calls are offered where a person-model store is
        wired and nowhere else (§11:2): ``set_profile``, ``pin`` and ``unpin`` are
        advertised among the own records' declarations, so authorizing's selection
        reaches them; acting runs each by one
        :class:`~ai_assistant.orchestration.person_calls.PersonModelCalls`; and a
        ``pin``'s and an ``unpin``'s memory is named by its ``M`` label.

        Args:
            blocks: The person block's assembly, over the person-model store, the memory
                store and the slot's budget.

        Raises:
            ValueError: If the person model is attached already, or a capability it
                declares is advertised already.
        """
        if self._person_calls is not None:
            msg = "the person model's calls are attached once"
            raise ValueError(msg)
        # ADR-0362 §2:1: a change made under a ticket names the approval's own episode,
        # read from its request.
        # ADR-0383 §7:7: read through the plan store bound to the calling work's sight.
        calls = PersonModelCalls(blocks=blocks, requests=self._requests)
        self._tools.add_own_records(PERSON_MODEL_CALLS)
        self._acting.add_own_records(dict.fromkeys(PERSON_MODEL_CAPABILITIES, calls))
        self._label_arguments.update(PERSON_MODEL_LABEL_ARGUMENTS)
        self._person_calls = calls
        # ADR-0360: the block is assembled again before each report, for the news.
        self._person_blocks = blocks

    def attach_task_scheduler(self, calls: ScheduledTaskCalls) -> None:
        """Offer planning the Task Scheduler's three calls, run by ``calls`` (ADR-0350 §4).

        ``spawn``, ``cancel_task`` and ``list_tasks`` are advertised among the own records'
        declarations; acting runs each by ``calls``, directly against the plan store
        (§4:3); and their task, place and earlier-task arguments are named by label
        (ADR-0307 §5:2). They are offered on every round, and run only in an activation
        offered spawn (§3:4), whose working set holds :class:`Scheduling`: in any other a
        call to one comes back refused (ADR-0356 §4:5).

        Raises:
            ValueError: If it is attached already, or a capability it declares is
                advertised already.
        """
        if self._task_calls is not None:
            msg = "the Task Scheduler's calls are attached once"
            raise ValueError(msg)
        self._tools.add_own_records(TASK_SCHEDULER_CALLS)
        self._acting.add_own_records(dict.fromkeys(TASK_SCHEDULER_CAPABILITIES, calls))
        self._label_arguments.update(TASK_SCHEDULER_LABEL_ARGUMENTS)
        self._task_calls = calls

    def attach_approvals(self, calls: ApprovalCalls, tickets: TicketsHeld) -> None:
        """Offer planning ``request_approval`` and ``run_approved`` (ADR-0361 §2, §5:2).

        ``request_approval`` is advertised among the own records' declarations and run
        by ``calls``, directly against the plan store (§3:3); ``run_approved`` is offered
        on every round, and the tickets each round is shown are read through
        ``tickets``, the engine's account of which approvals' inputs the activation holds
        (§5:6). Both are offered on every round, and refused, saying why, where their
        condition does not hold (ADR-0356 §4:4).

        Raises:
            ValueError: If it is attached already, or its capability is advertised
                already.
        """
        if self._approval_calls is not None:
            msg = "the Approvals channel's calls are attached once"
            raise ValueError(msg)
        self._tools.add_own_records((REQUEST_APPROVAL,))
        self._acting.add_own_records(dict.fromkeys(APPROVAL_CAPABILITIES, calls))
        self._approval_calls = calls
        self._tickets = tickets

    async def _held_tickets(self, state: ActivationState | None) -> tuple[Ticket, ...]:
        """The tickets the activation holds, as the plan store holds them now (§5:6).

        Each one's tap is kept on the work's state as it is read (ADR-0407 §10:2), so what
        a call run under it contributes carries its tapper's voice alone: authorizing runs
        a ticket's call only where its request is among those read here for the round.
        """
        if self._tickets is None or state is None:
            return ()
        held = await self._tickets(state)
        state.hold_taps(
            (one.request_id, one.request.answer) for one in held if one.request.answer is not None
        )
        return held

    def attach_cut_mode(self, mode: CutMode) -> None:
        """Count by the engine's mode for ADR-0394's reads (§6:1), fixed at its construction.

        The story reads, which a story read's look-up shares, decide their posture by it
        too, and are handed the check's mode (:attr:`say_check_mode`), which they hold and
        no read of theirs decides by from PI-b3b (ADR-0457 §3:1).
        """
        self._cut_mode = mode
        if self._story_reads is not None:
            self._story_reads.attach_cut_mode(mode, say_check=self.say_check_mode)

    @property
    def send_check_mode(self) -> SendCheckMode:
        """The mode its authorizer's check of a send runs in (ADR-0396 §9:1).

        The one the composition root built the authorizer with, read by the engine as it is
        built for whether ADR-0393 §4:4 has ended (§8:2), so the two never disagree.
        """
        return self._authorizing.send_check

    @property
    def say_check_mode(self) -> SayCheckMode:
        """The mode its authorizer's check for everyone in a work's say runs in (ADR-0397 §7:1).

        The one the composition root built the authorizer with, and the one mode whose
        switch is ADR-0398's (§6:1): every keeping the phases decide by reads it, and the
        engine reads it as it is built, so a task's work's fetch (ADR-0398 §5:1) and the
        check never disagree.
        """
        return self._authorizing.say_check

    def attach_matters(self, matters: Matters) -> None:
        """Offer planning its calls on running work, and hold the waits (ADR-0349 §4-§7).

        The stop call, the findings look-up and the answer call are advertised among the
        own records' declarations; acting runs each by one
        :class:`~ai_assistant.orchestration.matter_calls.MatterCalls` over ``matters``; and
        each names a running activation by its episode's ``E`` label (ADR-0307 §5:2).
        Acting's wait before an act (§7:12) and planning's waits on an older activation
        (§7:25-§7:26) read ``matters`` too.

        Raises:
            ValueError: If it is attached already, or a capability it declares is
                advertised already.
        """
        if self._matters is not None:
            msg = "the calls on running work are attached once"
            raise ValueError(msg)
        self._tools.add_own_records(MATTER_CALLS)
        calls = MatterCalls(matters=matters)
        self._acting.add_own_records(dict.fromkeys(MATTER_CAPABILITIES, calls))
        # ADR-0364 §8:3: ``read_episode`` reads an episode still running through the peer
        # view, as the look-up it folds in did, and a past one as the episode look-up does.
        past = self._acting.own_records
        self._acting.add_own_records({READ_EPISODE_CAPABILITY: _EpisodeReading(calls, past)})
        self._label_arguments.update(MATTER_LABEL_ARGUMENTS)
        self._matters = matters

    def attach_connections(self, connections: ConnectionsSource) -> None:
        """Show every work its connections, read through ``connections`` (ADR-0364 §3).

        Built at every round, beside the place list, from the hub's own records: the
        many-place connections' most recent places, every single-place connection, the
        system's own channels and the accounts the composition root registered, each with
        the writer a text message into it takes (§3:2-§3:6, §9:3).

        Raises:
            ValueError: If they are attached already.
        """
        if self._connections is not None:
            msg = "the connections are attached once"
            raise ValueError(msg)
        self._connections = connections

    def attach_audiences(
        self,
        audience: Callable[[str], PeopleSet],
        *,
        card_line: PeopleSet,
        whose_own: Callable[[str], Awaitable[str | HolderUnread | None]] | None = None,
    ) -> None:
        """Read each send's audience through ``audience`` (ADR-0396 §3, ADR-0393 §3:2).

        ``audience`` gives a place's audience from its place string, as its kind declares
        it, never its start level; ``card_line`` is the audience of the line's chat a card
        is posted into (ADR-0396 §3:3). Each message's is read when its round is authorized
        and handed in with it; a path none is attached to hands in none, which the check of
        a send reads as anyone.

        ``whose_own`` reads whose own place a place is (ADR-0427 §3), from the record of
        its connection, now: a person, no one, or a holder it cannot read
        (:data:`~ai_assistant.orchestration.place_acts.HOLDER_UNREAD`). It is read for each
        message's place when its round is authorized, where a holder it cannot read makes a
        text that is no reply into it a broken call (§3:4), and for each connection a work
        could write into as its offer is weighed, where such a place is no person's own
        (§3:3). A path none is attached to holds no place a person's own, as built.

        Raises:
            ValueError: If they are attached already.
        """
        if self._audience is not None:
            msg = "the audiences are attached once"
            raise ValueError(msg)
        self._audience = audience
        self._card_line = card_line
        self._whose_own = whose_own

    async def _messages_owned(
        self,
        given: PhasePass,
        message: RoundMessage | None,
        texts: Iterable[RoundMessage | CallToAuthorize],
    ) -> _Holders:
        """Whose own place each message of a round goes into is, read as it is authorized.

        The round's own message's, each ``text`` call's and each text a request asks about
        (ADR-0408 §3:2), read within the phase's deadline as the round's other reads are:
        each place a person's own, with that person, and each place whose holder could
        not be read (ADR-0427 §3:4).
        """
        places = [None if message is None else message.place]
        for one in texts:
            if isinstance(one, RoundMessage):
                places.append(one.place)
            elif one.asked_text is not None and one.asked_text.message is not None:
                places.append(one.asked_text.message.place)
        try:
            async with asyncio.timeout_at(given.deadline):
                return await self._places_owned(places)
        except TimeoutError:
            raise ModelTimeoutError(_AUTHORIZING_EXPIRED) from None

    async def _places_owned(self, places: Iterable[str | None]) -> _Holders:
        """Each of ``places`` that is a person's own, and each whose holder is unread.

        ADR-0427 §3: read now, each once, through what the engine attached; none where
        nothing is attached, so no place is a person's own and every text is checked as
        built.
        """
        whose = self._whose_own
        if whose is None:
            return _Holders()
        held: dict[str, str] = {}
        unread: set[str] = set()
        for place in dict.fromkeys(one for one in places if one is not None):
            person = await whose(place)
            if isinstance(person, str):
                held[place] = person
            elif person is not None:  # a holder it could not read
                unread.add(place)
        return _Holders(owned=held, unread=frozenset(unread))

    async def _owner_of(self, place: str) -> str | None:
        """Whose own place ``place`` is for an offer: a holder unread is no one's (§3:3)."""
        whose = self._whose_own
        person = None if whose is None else await whose(place)
        return person if isinstance(person, str) else None

    async def declared(self) -> tuple[ToolDefinition, ...]:
        """Every tool the running hub declares for its works to call (ADR-0376's Words).

        Each declaration the phases' tools hold, in the registry or among orchestration's
        own calls attached so far, ordered by id, and ``text``'s, which every round offers
        last (ADR-0356 §4:3): each tool once, by its id. What the owner's lines are listed
        against and named by (ADR-0376 §4:2, §4:5).
        """
        held: dict[str, ToolDefinition] = {}
        for one in (*await self._tools.all_tools(), TEXT_CALL):
            held.setdefault(str(one.id), one)
        return tuple(held.values())

    def conversation_target(self, conversation_id: str) -> PlaceTarget:
        """A conversation of the hub's chat as a place a message goes into, with its writer."""
        return PlaceTarget(
            channel=conversation_channel(conversation_id),
            writer=_ConversationWriter(self._writer, conversation_id),
        )

    def _spawn_held(self, work: Coroutine[None, None, None]) -> None:
        """Start ``work`` as a task this path holds until it ends."""
        task = asyncio.get_running_loop().create_task(work, context=contextvars.Context())
        self._held.add(task)
        task.add_done_callback(self._held.discard)

    async def append(self) -> None:
        """Extend the current activation's open episode, where an append is attached."""
        if self._append is not None:
            await self._append()

    def begin(  # noqa: PLR0913 — the activation, its window, its place, its trigger, its audience and its recorded labels
        self,
        *,
        activation_id: str,
        window: TranscriptWindow,
        conversation_id: str,
        trigger: RecordedChannelTrigger | None,
        owner_records: bool,
        labels: Sequence[PlanningLabel] = (),
    ) -> PhaseWorking:
        """Start one conversation turn's working set, before its first stage.

        A turn is the hub chat's: the chat's reader brings its input in. Its input
        carries a person's authority (ADR-0321 §3:3, ADR-0292 §5:5) only where its work's
        facts carry that person's (ADR-0368 §9:1), by the links its devices hold, and
        every message taken in is a person's (:attr:`PhaseWorking.authority`).
        A yes it carries is given when its latest message was written (§4:6).

        Args:
            activation_id: The activation.
            window: The conversation's recent transcript, brought in with the input.
            conversation_id: The conversation the input came from, which a message is
                written into (ADR-0307 §3:1).
            trigger: The activation's recorded trigger, whose parties say whose words its
                input carries.
            owner_records: Whether a record placed for the owner alone may be shown.
            labels: The labels the episode already records.

        Returns:
            The working set, which the engine holds on the pass.
        """
        taken = window.input_messages
        working = PhaseWorking(
            activation_id=activation_id,
            place=place_window(window),
            conversation_id=conversation_id,
            trigger=trigger,
            owner_records=owner_records,
            round_limit=self._round_limit,
            labels=labels,
            own_input=bool(taken) and all(one.author is MessageAuthor.USER for one in taken),
            activation=active_state(),
        )
        working.older = _chat_older(window, conversation_id)
        return working

    def begin_line(  # noqa: PLR0913 — the activation, its window, its place, its kind's two facts, its trigger, its audience and its recorded labels
        self,
        *,
        activation_id: str,
        window: TranscriptWindow,
        target: PlaceTarget,
        description: str,
        trigger: RecordedChannelTrigger | None,
        owner_records: bool,
        labels: Sequence[PlanningLabel] = (),
    ) -> PhaseWorking:
        """Start one activation's working set for a line's chat, before its first stage.

        A line is a place other than the hub chat's conversations that a person sends
        on, as the Telegram line's chat (ADR-0323 §2): its reader
        brings the input in with the window its kind declares (§10), and its messages
        go into the input's place through ``target``'s writer alone (§6:1). Its input
        carries a person's authority (ADR-0321 §3:3 as ADR-0323 §4:7 restates it) only
        where its work's facts carry that person's (ADR-0368 §9:1), by the link the
        Telegram account holds, and **every message taken in is a person's and none is a
        forward** (§4:6): a forward's party is its original sender, claimed (ADR-0351
        §2:7), and an input taking one in is an outside trigger (§5:3).

        Args:
            activation_id: The activation.
            window: The line's window, brought in with the input.
            target: The line's chat and its writer.
            description: The line's kind's description, which planning is shown with
                the place (ADR-0292 §8:1).
            trigger: The activation's recorded trigger, whose parties say whose words its
                input carries.
            owner_records: Whether a record placed for the owner alone may be shown.
            labels: The labels the episode already records.

        Returns:
            The working set, which the engine holds on the pass.
        """
        taken = window.input_messages
        working = PhaseWorking(
            activation_id=activation_id,
            place=place_window(window, description=description),
            conversation_id=None,
            trigger=trigger,
            owner_records=owner_records,
            round_limit=self._round_limit,
            labels=labels,
            own_input=bool(taken)
            and all(
                one.author is MessageAuthor.USER and one.position not in window.forwarded
                for one in taken
            ),
            # ADR-0397 §2:3: once the check decides, a forward carries its author's too.
            authored_input=bool(taken) and all(one.author is MessageAuthor.USER for one in taken),
            activation=active_state(),
            target=target,
        )
        state = active_state()
        working.older = _line_older(
            working.place, window, None if state is None else state.started_at
        )
        return working

    def begin_event(
        self,
        *,
        activation_id: str,
        trigger: RecordedChannelTrigger | None,
        owner_records: bool,
        labels: Sequence[PlanningLabel] = (),
    ) -> PhaseWorking:
        """Start one event's working set: a place that takes no message (ADR-0313 §4:3).

        There is no conversation, so no message is written for the event, the *couldn't
        finish* message included, and authorizing is handed no place (ADR-0307 §3:8,
        ADR-0309 §5:6). The event's own words reach planning through understanding's
        record alone, as an outside report (ADR-0307 §9:2), so its place window is empty.

        Its input never carries the user's authority: an email, a timer or any other
        event saying yes approves nothing (ADR-0321 §3:3), and a call that needs the
        user is neither asked about nor run (§7:3). It is taken to be given when it
        begins, which only the record of a refused yes reads.

        Args:
            activation_id: The activation.
            trigger: The activation's recorded trigger.
            owner_records: Whether a record placed for the owner alone may be shown.
            labels: The labels the episode already records.

        Returns:
            The working set, which the engine holds on the pass.
        """
        return PhaseWorking(
            activation_id=activation_id,
            place=PlaceWindow(takes_message=False, description=EVENT_DESCRIPTION),
            conversation_id=None,
            trigger=trigger,
            owner_records=owner_records,
            round_limit=self._round_limit,
            labels=labels,
        )

    def begin_task(
        self,
        *,
        activation_id: str,
        trigger: RecordedChannelTrigger | None,
        lineage: Sequence[PlaceItem],
        owner_records: bool,
        labels: Sequence[PlanningLabel] = (),
    ) -> PhaseWorking:
        """Start the working set of an activation a scheduled task started (ADR-0350 §6).

        Its place is the schedule, whose window is its task's lineage (§6:5), and its
        messages go into the places on its place list it names, each by its label
        (§6:7): the engine attaches :class:`Scheduling` before the first round, and each
        round's list says whether it may write a message at all (§5:7). Its input's words
        never carry the person's authority, so no yes is read from them (§3:9); its work
        carries its task's author's in advance, as the activation's facts record it
        (ADR-0368 §6:1), which the check runs for (§7) and every reader of whose
        authority it carries reads (§9:1).

        Args:
            activation_id: The activation.
            trigger: The activation's recorded trigger, whose parties are the assistant's
                statement, with unknown where its task carries the outside-content mark
                (ADR-0351 §3:6).
            lineage: The schedule's place window, the lineage as steps (§6:5).
            owner_records: Whether a record placed for the owner alone may be shown,
                made from the pass's posture (ADR-0383 §10:3): the schedule is private.
            labels: The labels the episode already records.

        Returns:
            The working set, which the engine holds on the pass.
        """
        return PhaseWorking(
            activation_id=activation_id,
            place=PlaceWindow(
                takes_message=False, description=TASK_SCHEDULER_DESCRIPTION, items=tuple(lineage)
            ),
            conversation_id=None,
            trigger=trigger,
            owner_records=owner_records,
            round_limit=self._round_limit,
            labels=labels,
            activation=active_state(),
        )

    def begin_approval(  # noqa: PLR0913 — the activation, its trigger, its context, where it was asked, its audience and its recorded labels
        self,
        *,
        activation_id: str,
        trigger: RecordedChannelTrigger | None,
        context: Sequence[PlaceItem],
        asked_from: AskedFrom,
        owner_records: bool,
        labels: Sequence[PlanningLabel] = (),
    ) -> PhaseWorking:
        """Start the working set of an activation an approval's outcome started (ADR-0361 §6).

        Its place is the approvals, which take no message; the context its input brings,
        the request as its card shows it, is its place window (§6:2); and its messages go
        into the places on its place list it names, each by its label (§6:7): the engine
        attaches :class:`Scheduling` before the first round. No yes is read from its
        input, and no call needing the person runs but under its ticket or on a card. A
        text into a place its request was asked from stays outside the check, and it is
        shown those places (ADR-0382 §2:1, §2:5).

        **Whose authority it carries** is its activation's facts', as they stand
        (:attr:`PhaseWorking.authority`, :meth:`PhaseWorking.check_subject`): none, so the
        check runs for no one (ADR-0361 §6:1, ADR-0382 §3:1), save a tap's outcome's once
        the check's mode decides, whose facts carry its tapper's at the level the tap came
        by, and whose input is read as its tapper's own act, no one's words forwarded
        (ADR-0402 §1:2, §2:2, §2:5). Before the switch its facts are as built, so it carries
        none, as it did.

        Args:
            activation_id: The activation.
            trigger: The activation's recorded trigger, whose parties are empty.
            context: The context its input brings, as place items.
            asked_from: Where its request was asked, as the engine read it (ADR-0382 §2:2).
            owner_records: Whether a record placed for the owner alone may be shown,
                made from the pass's posture (ADR-0383 §10:3): the approvals are private.
            labels: The labels the episode already records.

        Returns:
            The working set, which the engine holds on the pass.
        """
        working = PhaseWorking(
            activation_id=activation_id,
            place=PlaceWindow(
                takes_message=False, description=APPROVALS_DESCRIPTION, items=tuple(context)
            ),
            conversation_id=None,
            trigger=trigger,
            owner_records=owner_records,
            round_limit=self._round_limit,
            labels=labels,
            # ADR-0402 §2:5: checked as any work whose facts give it authority is, read
            # from the facts alone: an expiry's, and a tap's before the switch, carry none.
            own_input=True,
            activation=active_state(),
        )
        working.asked_from = asked_from
        return working

    async def written(
        self,
        conversation_id: str,
        activation_ids: Sequence[str],
        positions: Sequence[int],
        plans: Bound[PlanStore],
    ) -> dict[int, WrittenBy]:
        """Which of ``activation_ids`` wrote each message at ``positions`` in a conversation.

        :meth:`written_in`, for the hub chat's reader, which names the conversation.
        """
        return await self.written_in(_place_id(conversation_id), activation_ids, positions, plans)

    async def written_in(
        self,
        place: str,
        activation_ids: Sequence[str],
        positions: Sequence[int],
        plans: Bound[PlanStore],
    ) -> dict[int, WrittenBy]:
        """Which of ``activation_ids`` wrote each message at ``positions`` (ADR-0303 §7:1).

        Read from their effect records (ADR-0306 §5:3): a message done in this
        conversation, at a named position, links to the activation that wrote it. A
        position no record names is simply missing, as is every one where the records
        cannot be read: the message is then not linkable, the conservative direction
        (§7:5), and the window is still brought in.

        Args:
            place: The place the messages are in, as their effect records name it
                (:func:`~ai_assistant.orchestration.channel_kinds.place_of`).
            activation_ids: The candidate activations.
            positions: The assistant messages' positions: the hub chat's window's, and
                each the line's input quotes outside its window (ADR-0323 §4:13). The
                line's window shows its own lines from their records (ADR-0420 §6:12,
                ``PlanStore.place_messages``), not through this read.
            plans: The plan store bound to the sight of the work whose window this
                links (ADR-0383 §7:7, §7:9), handed by its channel's reader: an effect
                record the sight does not see links nothing (§8:3).

        Returns:
            What wrote each message, by its position.
        """
        wanted = frozenset(positions)
        if not activation_ids or not wanted:
            return {}
        try:
            recorded = await plans.activation_effects(activation_ids)
        except Exception:  # the store is down: nothing is linked by what wrote it
            _log.warning("phase_writers_unread", stage="reader", reason="store_failed")
            return {}
        done = [
            one
            for one in recorded
            if not one.is_call
            and one.place == place
            and one.outcome is ToolOutcome.SUCCEEDED
            and one.position is not None
            and one.position in wanted
        ]
        return {
            one.position: WrittenBy(activation_id=one.activation_id, round=one.round)
            for one in done
            if one.position is not None
        }

    def stages(self) -> tuple[ControllerStageRun[PhasePass], ...]:
        """The four phase stages, as the controller runs them (ADR-0309 §3)."""
        return (
            Stage(ControllerStage.PLANNING, self._plan, expired=_expired(_PLANNING_EXPIRED)),
            Stage(
                ControllerStage.AUTHORIZING,
                self._authorize,
                expired=_expired(_AUTHORIZING_EXPIRED),
            ),
            Stage(ControllerStage.ACTING, self._act, expired=_expired(_ACTING_EXPIRED)),
            _DigestRuns(
                recall=TolerantStage(
                    ControllerStage.DIGESTING,
                    self._digest_recall,
                    expired=_expired(_RECALL_DIGEST_EXPIRED),
                ),
                rounds=Stage(ControllerStage.DIGESTING, self._digest),
            ),
        )

    def recall_stage[P: PhasePass](
        self,
        first: ControllerStageRun[P],
        recall: RecallStage | None,
        *,
        rerun: Callable[[P], bool] | None = None,
    ) -> ControllerStageRun[P]:
        """The one ``recall`` stage the controller runs on a phases pass (ADR-0308 §2).

        The controller runs one stage per name, and recall runs twice on a pass: the
        first run, before understanding, is the engine's own ``first``; the second, once
        understanding has recorded, is run here over the same ``recall`` stage (§2:1).
        Which is due is the rules': ``not_recalled`` answers only while the pass has no
        first decision and ``understood_not_recalled`` only once it has one, so the
        stage runs the first where there is none and the second otherwise.

        Args:
            first: The engine's first run, exactly as it runs on today's path.
            recall: The recall stage the engine holds, or ``None`` where none is wired;
                the second run's row then never answers.
            rerun: Whether a work's re-run is due (ADR-0394 §4:3), whose run of recall is
                the engine's ``first`` again (§4:5); ``None`` where no pass re-runs.

        Returns:
            The stage the controller runs under both rows.
        """

        async def again(given: PhasePass) -> StageResult:
            return await self._recall_again(given, recall)

        return _RecallRuns(
            first=first,
            again=TolerantStage(ControllerStage.RECALL, again, expired=_expired(_RECALL_EXPIRED)),
            rerun=rerun,
        )

    async def run(
        self,
        given: PhasePass,
        controlled: Callable[[], Awaitable[None]],
        *,
        state: ActivationState | None,
    ) -> None:
        """Run the pass, then write what its end owes and carry what the episode keeps.

        A pass that returned having finished ends done, and one whose rounds all wrote
        nothing writes nothing: planning chose silence (ADR-0317 §2). The fixed
        *couldn't finish* message is written into the input's place, whatever earlier
        rounds wrote, where a stage fails or times out, which this re-raises, and where a
        pass that returned was ended by the round limit or the loop guard, or its last
        message was refused or lost with none recorded after it (ADR-0317 §3:2-§3:4); a
        stop and a cancellation write nothing (§3:6). Where a pass that returned owes it,
        the state is marked unfinished, so the episode freezes ``failed`` and the
        current state reads *couldn't finish*, not done (ADR-0317 §3:5). Where the place
        takes no message, an event's, nothing is written, and only the round limit and
        the loop guard mark a pass that returned unfinished: having written nothing is
        how such a pass always ends (ADR-0307 §3:8, ADR-0313 §4:5). However it ended,
        the activation's messages become the episode's ``outcome``, and the facts the
        freeze derives are set (ADR-0286 §4:2): among them ADR-0204 §2's value, taken
        here once over everything the activation was given or obtained in every round
        (ADR-0309 §5:10). A defect it re-raises is not logged here: the engine, which
        answers every failure, logs it once (:func:`log_defect`, #2904).

        Raises:
            Exception: Whatever ``controlled`` raised, once the message is written.
        """
        working = _working(given)
        try:
            await controlled()
        except ActivationStoppedError:
            raise
        except Exception:
            if not _stopped(state):
                await self._couldnt_finish(working, state)
            raise
        else:
            if _unfinished(working, state):
                if state is not None:
                    # Unfinished, so the episode and the state say *couldn't finish*
                    # beside the message, not done (ADR-0317 §3:5).
                    state.unfinished = True
                await self._couldnt_finish(working, state)
        finally:
            if state is not None:
                # The state's digests are counted too: one recorded there whose append
                # was cancelled never reached the working set (ADR-0308 §5:4).
                external = (
                    working.read_outside_content
                    or _fetched_external(given.understanding_fetch)
                    or any(one.outcome is DigestOutcome.ANSWERED for one in state.digests)
                )
                state.response = working.outcome()
                # ADR-0356 §8:6: every call's entry not yet appended, its outcome where it
                # is now known and none where it is not, carried by the freezing revision.
                state.recorded_calls(
                    working.call_entries(
                        self._now(), freezing=True, showed=self._showed_chars, cards=self._cards
                    )
                )
                # ADR-0309 §5:10: taken once, here, over every round. The windows are
                # held again in case no round was planned to hold them.
                _hold_given(given, working, state)
                state.facts = CaptureFacts(
                    modality=Modality.TEXT,
                    supplied_withheld=working.supplied.withheld(given.supply),
                    derived_from_external=external,
                )
                state.holds_external(value=external)

    async def unbegun(
        self,
        *,
        activation_id: str,
        conversation_id: str | None = None,
        state: ActivationState | None,
        target: PlaceTarget | None = None,
        description: str = CHAT_DESCRIPTION,
    ) -> None:
        """Write *couldn't finish* for a conversation's activation that failed before :meth:`run`.

        What the reader marked is consumed, so an activation that failed after taking in
        any of the conversation's waiting messages and before its first stage ran writes
        the fixed message (ADR-0317 §3:3, ADR-0293 §10:2) — one that failed before its
        run began, such as a marking that failed part way, where :meth:`run` never wrote
        it. It is written as :meth:`run` writes it, claimed under the activation
        and listing the effects its records hold, and it becomes the episode's
        ``outcome``. A stop writes nothing (ADR-0295 §3:3), and a cancellation is not a
        failure and never reaches here (ADR-0293 §9:2). It never raises but for a
        cancellation: the activation is already ending on its own error.

        Args:
            activation_id: The activation that marked the messages.
            conversation_id: The conversation it marked them in, for the hub chat.
            state: The activation's state, read for its stop mark.
            target: The line's chat and its writer, for a line's activation, which
                marks what it took in on the line's own intake record (ADR-0323 §5:8).
            description: The place's kind's description.
        """
        if state is not None and state.stopped:
            return
        working = PhaseWorking(
            activation_id=activation_id,
            place=PlaceWindow(takes_message=True, description=description),
            conversation_id=conversation_id,
            trigger=None,
            owner_records=False,
            round_limit=self._round_limit,
            target=target,
        )
        try:
            await self._couldnt_finish(working, state)
        finally:
            # Whatever cancels the write, a message the place took is what the episode
            # records it sent (ADR-0284 §4:1), as :meth:`run` keeps it.
            if state is not None:
                state.response = working.outcome()

    # --- the stages ---

    def _wait(self, given: PhasePass) -> timedelta:
        """A round's wait: its call deadline, cut to what the pass has left (§8:2)."""
        return self._left(given, self._round_wait)

    @staticmethod
    def _left(given: PhasePass, bound: timedelta) -> timedelta:
        """``bound``, cut to what the pass has left."""
        left = max(given.deadline - asyncio.get_running_loop().time(), 0.0)
        return min(bound, timedelta(seconds=left))

    async def _plan(self, given: PhasePass) -> None:
        """One planning round, over everything the thin path gives it (ADR-0307 §6).

        **The waits on an older activation come first** (ADR-0349 §7:25-§7:28): while
        this activation's own offer is open, no round is planned; where, once it is not,
        it waits on work still running, its first round is a waiting round, and its
        next round is planned only once each activation it waits on has ended. The time
        waited moves its deadline later. Where a take stopped it meanwhile, no round is
        planned, and the pass ends on the stop.
        """
        working = _working(given)
        fetched = given.understanding_fetch
        state = active_state()
        if state is not None:
            await self._wait_on_older(state, working)
            if state.stopped:
                return
            # ADR-0349 §7:21: what an offer it took brought is input planning is shown.
            working.take_joined(
                state.joined, state.place, taken={one.activation_id for one in state.took}
            )
        waiting = self._waiting(state, working)
        offers = self._offers_open(state)
        working.shown_running.update(one.activation_id for one in waiting)
        working.shown_running.update(one.activation_id for one in offers)
        try:
            async with asyncio.timeout_at(given.deadline):
                found = await self._found(given, working)
                stories = await self._stories(given, working)
                await self._searched(given, working)
                person = await self._person(working)
                outcomes = listings_scored(working.outcomes())
                # ADR-0350 §5:8, §9:1: the place list built as it is shown, and the
                # scheduled task each linked activation ran.
                await self._scheduled(working)
                # ADR-0349 §7:10, §7:27: what this one took over or waited on, read now;
                # and ADR-0356 §5:5, as the owner's rulings widen it (#3536): what the
                # work was shown of memories and matters, re-read before each report.
                earlier, reread = (
                    await self._earlier_work(state, working),
                    await self._shown_now(working, state, given, stories),
                )
                if working.work is not None:
                    # ADR-0394 §2:1: what a report's news shows of a rewritten summary is
                    # read from its version, whose score is read for the count (§6:2).
                    reread = replace(
                        reread,
                        summary_scores=await self._summary_scores(
                            reread.matters, deadline=given.deadline
                        ),
                    )
        except TimeoutError:
            raise ModelTimeoutError(_PLANNING_EXPIRED) from None
        # ADR-0356 §8:6: each call's entry is appended once its outcome is known, before
        # the next round's request; after the reads, so a memory search's entry keeps the
        # records the round is shown, as fetched, and a story call's the stories its
        # report shows beside it (ADR-0358 §11:2).
        await self._entries(working, _started(working.work, stories))
        outside = (
            *_fetched_outside(fetched),
            *_found_outside(found),
            *(() if stories is None else _stories_outside(stories)),
        )
        # Carried into planning's notes and authorizing's rulings from the first round,
        # not only into the frozen episode (ADR-0181 §4, ADR-0306 §4:6).
        working.fetched_resting_on_outside(outside)
        if stories is not None:
            working.notes.update((one.note_id, one) for one in _shown_notes(stories))
        _hold_given(given, working, active_state())
        # ADR-0356 §4:3: the hub's capabilities, in one fixed order; §4:4-§4:6: each
        # whose condition does not hold here comes back refused, saying why.
        offered = await self._offered()
        tickets = await self._held_tickets(state)
        # ADR-0368 §8: what the work is offered, fixed at its first round, and shown, each
        # only what its authority could use.
        could_use = await self._narrowed(given, working, state, offered, tickets)
        not_here = self._not_here(
            offered,
            person=person is not None,
            scheduling=working.scheduling is not None and working.scheduling.spawns,
            persons=state is not None
            and persons_work(state.work_facts, state.held_senders) is not None,
            running=self._running_calls(state, working, offers=bool(offers)),
            standing=state is not None
            and state.standing is not None
            and state.standing.author is not None,
            waiting=bool(waiting),
        )
        no_persons = (
            state is not None and persons_work(state.work_facts, state.held_senders) is None
        )
        # ADR-0375 §6:3: in a work that is no person's, the name alone of the person whose
        # place it is, with the profile it was read from (ADR-0394 §2:1).
        named = (
            await place_named(
                self._person_blocks,
                state.work_facts,
                sight=work_sight(),
                stage="planning",
                # ADR-0410 §2:3: chosen by the voices the first understanding run fixed.
                chosen_by=shown_chosen_by(state, self._cut_mode),
                # ADR-0454 §2:4, §3:1: the same start; no identity store is held here, so
                # each person requester is given no trusted entity.
                start=start_test(state, trusted=None),
            )
            if state is not None and no_persons
            else None
        )
        inputs = PlanningInputs(
            activation_id=working.activation_id,
            place=working.place,
            understanding=given.understanding,
            outside_trigger=working.outside_trigger,
            episodes=() if fetched is None or fetched.episodes is None else fetched.episodes,
            recalled=found.recalled,
            recalled_stories=_recalled_stories(given.recalled, working.second_recall),
            # ADR-0353 §8:2: what recall's own keeping held back, which planning never sees.
            recall_held_back=frozenset() if given.recalled is None else given.recalled.held_back,
            owner_records=working.owner_records,
            rounds=working.planning_rounds(),
            labels=working.labels.labels,
            outcomes=outcomes,
            capabilities=offered,
            could_use=could_use,
            label_arguments=self._label_arguments,
            evidence=tuple(working.evidence),
            outside_content_read=working.read_outside_content,
            stories=stories,
            overtaken=working.overtaken(),
            not_taken=working.not_taken(),
            person=person,
            places=None if working.scheduling is None else working.scheduling.places,
            connections=working.shown_connections,
            # ADR-0368 §8:2: a list's place, or one an item names, only where it may be shown.
            shows=None if working.could_show is None else working.could_show.shows,
            # ADR-0382 §2:5: an approval's work is shown where its request was asked.
            asked=() if working.asked_from is None else working.asked_from.places,
            offers=offers,
            waiting=waiting,
            declined=() if state is None else state.declined,
            earlier_work=earlier,
            work=working.work,
            not_here=not_here,
            # ADR-0356 §3:2, ADR-0353 §4, §6, §7: whose stimulus it is, its inputs as
            # recorded, and the running work its concurrent stimuli show.
            person_id=None if state is None else persons_work(state.work_facts, state.held_senders),
            # ADR-0375 §6:3: in a work that is no person's, the name alone of the person
            # whose place it is.
            place_name=None if named is None else named[0],
            place_profile=None if named is None else named[1],
            # ADR-0375 §4:1-§4:3: each message the pass took in, by its own party and
            # sender, where the trigger records none, as the hub chat's.
            input_messages=() if state is None else state.input_messages,
            # ADR-0439 §5:4: its inputs' senders as read, which the sender line names.
            sender_reads=NO_READS if state is None else state.sender_reads,
            # ADR-0364 §3:9: the trigger as the lifecycle resolved it, so a hub chat's
            # stimulus names the conversation it came from by its ``where``.
            trigger=working.trigger if state is None else state.trigger,
            joined=() if state is None else tuple(state.joined),
            received_at=None if state is None else state.started_at,
            running=(concurrent := self._in_progress(state, given))[0],
            running_more=concurrent[1],
            episodes_read=fetched is not None and fetched.episodes is not None,
            still_held=reread.still_held,
            matters_now=reread.matters,
            matters_now_scores=reread.summary_scores,
            matter_members=reread.members,
            meanings=reread.meanings,
            ended=reread.ended,
            person_now=reread.person,
            # ADR-0349 §7:26: a waiting round runs nothing but a message and the stop, so
            # a ticket waits, with the rest of its work, for the rounds after the wait.
            tickets=() if waiting else tickets,
            approvals=self._approval_calls is not None,
            handed=None if state is None else partial(handed_round, state),
            # ADR-0394 §2:3, §2:4: the one keeping every stage of the work decides by.
            keeping=keeping(state, self._cut_mode, say_check=self.say_check_mode),
            # ADR-0412 §4:6: each place it may write into whose audience it no longer covers.
            not_covered=self._not_covered(state, working),
            # ADR-0412 §5:3: the last round's own message the check of a send held.
            message_held=working.held_message,
        )
        try:
            async with asyncio.timeout_at(given.deadline):
                planned = await self._planning.plan(inputs)
                planned = await self._notes_checked(planned, working)
        except TimeoutError:
            raise ModelTimeoutError(_PLANNING_EXPIRED) from None
        if state is not None:
            # ADR-0394 §6:3: the round's blocks, kept as its model was handed them, counted.
            counted_round(
                state,
                planned.blocks,
                briefing=inputs.work is None,
                counting=self._cut_mode is CutMode.COUNT,
            )
        working.planned(
            planned,
            offers_shown=frozenset(one.activation_id for one in offers),
            waiting=bool(waiting),
            effects={
                str(one.capability): one.effect is not CapabilityEffect.NONE for one in offered
            },
        )
        if waiting:
            working.waiting_round_planned = True

    def _in_progress(
        self, state: ActivationState | None, given: PhasePass
    ) -> tuple[tuple[InProgressEntry, ...], int]:
        """The in-progress section, as understanding reads it (ADR-0353 §2:5, ADR-0356 §3:2)."""
        if self._matters is None or state is None:
            return (), 0
        return self._matters.in_progress(state, supply=given.supply)

    async def _shown_now(
        self,
        working: PhaseWorking,
        state: ActivationState | None,
        given: PhasePass,
        stories: PlanningStories | None = None,
    ) -> _Reread:
        """What the work's exchange showed, as the stores and the engine hold it now.

        ADR-0356 §5:5, with ADR-0359 and ADR-0360's news: before each report, each memory
        the exchange named by an ``M`` label is looked up, each matter it showed is read
        again, each running work is read for its meaning, each work it showed running is
        checked for having ended, and the person's profile and pins are read, so the news
        can say what changed. For a work's first round only the member counts are read, and
        each matter shown by a short view, whose whole the briefing's baseline is. A store
        that cannot be read says nothing: no memory is named forgotten, and no matter changed.
        """
        work = working.work
        # The member counts of the matters this round may show, and of those shown, so a
        # member leaving one is news from the briefing on (ADR-0359 §2:2).
        viewed = (
            []
            if stories is None
            else [
                *(one.story_id for one in stories.stories),
                *(view.story_id for one in stories.stories for view in one.inherited),
                *(one.story_id for one in stories.cited),
            ]
        )
        shown_ids = () if work is None else tuple(work.shown.matters)
        members = await self._matter_members(sorted({*viewed, *shown_ids}))
        if work is None:
            # A short view shows a matter's newest notes alone, so each is read whole
            # beside the briefing, where every pending note is its baseline (ADR-0359 §2:2).
            bounded = (
                []
                if stories is None
                else sorted(
                    {
                        *(view.story_id for one in stories.stories for view in one.inherited),
                        *(one.story_id for one in stories.cited),
                    }
                )
            )
            return _Reread(matters=await self._matter_states(bounded), members=members)
        held: frozenset[str] | None = None
        ids = sorted(work.shown.memories)
        if ids:
            try:
                held = frozenset(await self._work_memory().get_history(ids))
            except MemoryStoreError:
                _log.warning("planning_memories_unread", stage="planning")
        matters = await self._matter_states(sorted(work.shown.matters))
        meanings, ended = await self._works_now(work.shown.running, state, given)
        person = await self._person_now(state, given)
        # ADR-0309 §5:10: a record the news shows is held among what the activation was
        # given, so the episode inherits its placement, as any record shown is.
        working.supplied.obtained(record for record in ended.values() if record is not None)
        if person is not None:
            working.supplied.obtained(person.pinned)
        return _Reread(held, matters, meanings, ended, person, members)

    async def _person_now(
        self, state: ActivationState | None, given: PhasePass
    ) -> PersonNow | None:
        """The person's profile and pins as the person-model store holds them (ADR-0360 §4:4).

        One read of the store, with no model call, beside ADR-0338 §7:10's check; the
        block is not reassembled. Each pin is resolved to the current memory its chain
        reaches, each memory once (§4:2), under the slot's rules: none resting on outside
        content, and the pass's audience applied (ADR-0338 §6:4-§6:5); those the slot
        would show are the oldest pins' within its budget (§6:1-§6:2). ``None`` for an
        activation the block does not reach, or a store that could not be read. Every
        read is of the stores bound to the work's sight (ADR-0383 §7:7).

        **Chosen as the block was** (ADR-0410 §2:4): where the voices' ground decides, a
        pinned memory and a field are put in front only where the voices the block was
        chosen by would put them in front, so the news names no other; a pin that still
        reaches a memory they leave out is not told as no longer pinned.

        **Tested at the same start** (ADR-0454 §3:1): each part is put in front only where
        the start test the block took shows it, until understanding's ask has answered
        (§3:2), so no part the start left out is told as news; one left out is withheld,
        never said to be not set. ``PhasePath`` holds no identity store, so each person
        requester is given no trusted entity (§2:4), which leaves out at least what the
        block's assembly did.
        """
        blocks = self._person_blocks
        if blocks is None or state is None or state.person_block is None:
            return None
        person_id = persons_work(state.work_facts, state.held_senders)
        if person_id is None:
            return None
        sight = work_sight()
        try:
            model = await blocks.people(sight).read(person_id)
            if model is None:
                return None
            reached = await blocks.current_ends(
                (pin.memory_id for pin in model.standing_pins), sight=sight
            )
        except PersonModelStoreError, MemoryStoreError:
            _log.warning("planning_person_unread", stage="planning")
            return None
        # ADR-0338 §6:2: the oldest pin first, the store's order breaking a tie in time.
        pins = [
            pin
            for _, pin in sorted(
                enumerate(model.standing_pins), key=lambda one: (one[1].pinned_at, one[0])
            )
        ]
        pinned: dict[str, Memory] = {}
        for pin in pins:
            memory = reached.get(pin.memory_id)
            if memory is not None and not memory.rests_on_outside_content:
                pinned.setdefault(memory.id, memory)
        admitted = admitted_to_understanding(given.supply, list(pinned.values()))
        # ADR-0410 §2:4: the same voices the block was chosen by, before the budget.
        by = shown_chosen_by(state, self._cut_mode)
        chosen = [one for one in admitted if by.shows(Said.of(one))]
        # §6:1-§6:2: the slot stops before the first memory past its budget, and pins come
        # before any style memory, so the pins it would show are this prefix alone.
        shown: list[Memory] = []
        spent = 0
        for memory in chosen:
            spent += len(memory.content)
            if spent > blocks.budget_chars:
                break
            shown.append(memory)
        profile = chosen_profile(model, by, start=start_test(state, trusted=None))
        return PersonNow(
            profile=profile.profile,
            pinned=tuple(shown),
            reached=frozenset(one.id for one in admitted),
            withheld=profile.withheld,
        )

    async def _matter_states(self, story_ids: Sequence[str]) -> dict[str, StorySummaryState | None]:
        """Each story as the store holds it now, or nothing where it cannot be read."""
        if self._story_reads is None or not story_ids:
            return {}
        try:
            # ADR-0383 §7:7: read by the sight the work carries.
            return await self._story_reads.states(story_ids, sight=work_sight())
        except StoryStoreError:
            _log.warning("planning_stories_unreadable", stage="planning")
            return {}

    async def _summary_scores(
        self, states: Mapping[str, StorySummaryState | None], *, deadline: float
    ) -> dict[str, Recorded]:
        """Each re-read summary's version's score, say and level, for the count.

        ADR-0394 §2:1, §6:2, ADR-0395 §5:3. Nothing where none can be read: a summary the
        news shows with none read is counted as no one's, never wider, and as unread.
        """
        if self._story_reads is None or not states:
            return {}
        try:
            return await self._story_reads.summary_scores(
                states, sight=work_sight(), deadline=deadline
            )
        except StoryStoreError:
            _log.warning("planning_stories_unreadable", stage="planning")
            return {}

    async def _matter_members(self, story_ids: Sequence[str]) -> dict[str, int]:
        """How many members each story holds now, where the store can say (ADR-0359 §2:2)."""
        if self._story_reads is None or not story_ids:
            return {}
        try:
            return await self._story_reads.members(story_ids, sight=work_sight())
        except StoryStoreError:
            _log.warning("planning_stories_unreadable", stage="planning")
            return {}

    async def _works_now(
        self, shown: frozenset[str], state: ActivationState | None, given: PhasePass
    ) -> tuple[Mapping[str, str], dict[str, EpisodicMemory | None]]:
        """Each running work's meaning, and each work shown running that has ended (ADR-0360).

        By the concurrent stimuli section's own selection (ADR-0349 §5): a work the
        section shows now is read for its latest meaning, and one the exchange showed that
        the engine no longer runs is read as its frozen episode, under the pass's audience,
        as short-term memory's episodes are (ADR-0282 §2:8), or ``None`` where its episode
        is not yet frozen or the audience does not admit it. Each meaning is read as the
        round's request is rendered (:class:`_RunningMeanings`), so a running work whose
        re-run is found owed before then shows none (ADR-0404 §3:2).
        """
        matters = self._matters
        if matters is None or state is None:
            return {}, {}
        running, _ = matters.in_progress(state, supply=given.supply)
        held: dict[str, ActivationState] = {}
        for entry in running:
            if (running_state := matters.state_of(entry.activation_id)) is not None:
                held[entry.activation_id] = running_state
        meanings = _RunningMeanings(held)
        gone = sorted(one for one in shown if matters.state_of(one) is None)
        if not gone:
            return meanings, {}
        addresses = [episode_address(one) for one in gone]
        try:
            records = await self._work_memory().get_many(addresses)
        except MemoryStoreError:
            # Nothing is established: none is named ended, and each is read again before
            # the next report, so its short view is not lost.
            _log.warning("planning_episodes_unread", stage="planning")
            return meanings, {}
        frozen = [
            record
            for record in records.values()
            if isinstance(record, EpisodicMemory)
            and record.processing_record is not None
            and not record.processing_record.is_open
        ]
        admitted = {record.id: record for record in admitted_to_understanding(given.supply, frozen)}
        ended: dict[str, EpisodicMemory | None] = {}
        for one, address in zip(gone, addresses, strict=True):
            if address in admitted:
                ended[one] = admitted[address]
            elif any(record.id == address for record in frozen):
                # Frozen, and the audience may not be shown it: it ended, and no more.
                ended[one] = None
            # Not yet frozen, or not yet written: read again before the next report.
        return meanings, ended

    async def _wait_on_older(self, state: ActivationState, working: PhaseWorking) -> None:
        """ADR-0349 §7:25-§7:28: wait on an older activation before a round.

        While this activation's offer is open; and, after its waiting round, until each
        activation it waits on has ended.

        The time waited does not count against the pass's deadline: it is moved later by
        it (§7:28). Each older activation's own deadline and round limit bound the wait.
        """
        matters = self._matters
        if matters is None:
            return
        loop = asyncio.get_running_loop()
        began = loop.time()
        if state.offered_to is not None:
            await matters.offer_answered(state)
        if working.waiting_round_planned and matters.waiting_on(state):
            await matters.waited_ended(state)
        if not matters.waiting_on(state):
            # §7:27: from here on, every round is shown what it waited on.
            working.waited = state.waits_on
        waited = loop.time() - began
        if waited > 0 and working.move_deadline is not None:
            working.move_deadline(waited)

    def _waiting(
        self, state: ActivationState | None, working: PhaseWorking
    ) -> tuple[RunningShown, ...]:
        """Where this round is a waiting round, each activation it waits on (§7:26).

        The first round of an activation that waits on work still running once its offer
        is no longer open, each shown as an in-progress entry shows one.
        """
        matters = self._matters
        if matters is None or state is None or working.waiting_round_planned:
            return ()
        shown: list[RunningShown] = []
        for activation_id in matters.waiting_on(state):
            entry = matters.entry(activation_id)
            if entry is not None:
                shown.append(
                    RunningShown(
                        activation_id=entry.activation_id,
                        place=entry.channel,
                        input=entry.input,
                        acted=entry.acted,
                        parties=entry.parties,
                        outside=entry.outside,
                        built_from=entry_built_from(entry),
                    )
                )
        return tuple(shown)

    def _offers_open(self, state: ActivationState | None) -> tuple[OfferShown, ...]:
        """Each offer open to this activation, as its planning is shown it (§7:19)."""
        if self._matters is None or state is None:
            return ()
        shown: list[OfferShown] = []
        for offer in state.offers.values():
            entry = self._matters.entry(offer.offering)
            given = None if entry is None else entry.input
            shown.append(
                OfferShown(
                    activation_id=offer.offering,
                    input=given,
                    meaning=offer.meaning,
                    # Reading 3: what the offer's meaning is built from, the offering
                    # work's entry read when the offer was made and held with it, so an
                    # offering work that has ended since is not shown unread.
                    built_from=None if offer.entry is None else entry_built_from(offer.entry),
                )
            )
        return tuple(shown)

    async def _earlier_work(
        self, state: ActivationState | None, working: PhaseWorking
    ) -> tuple[PeerShown, ...]:
        """The finished work of what this activation took over or waited on (§7:10, §7:27).

        Each read fresh through the peer view from that activation's own episode, so
        what an absorbed activation had taken in reaches the reader from its source.
        """
        matters = self._matters
        if matters is None or state is None:
            return ()
        shown: list[PeerShown] = []
        for activation_id in dict.fromkeys((*state.merged, *working.waited)):
            read = await matters.peer_read(
                activation_id, owner_records=working.owner_records, sight=work_sight()
            )
            running = matters.state_of(activation_id)
            shown.append(
                PeerShown(
                    activation_id=activation_id,
                    view=None if read is None else read[0],
                    ended=running is None or running.stopped,
                    # ADR-0394 §2:1, reading 3: what its view is built from.
                    built_from=None if read is None else BuiltFrom(read[1]),
                )
            )
        return tuple(shown)

    def _running_calls(
        self, state: ActivationState | None, working: PhaseWorking, *, offers: bool
    ) -> frozenset[str]:
        """Which calls on running work this round is offered (§4:6, §6:1, §7:20).

        The stop call where the work carries the user's authority, now or in advance, as
        a task's work carries its author's (ADR-0368 §9:1, §10); the look-up to an
        activation whose author its place establishes, the one viewer running work is
        shown to; and the answer call where an offer is open to it. ADR-0361 §6:4: an
        approval's input is offered by code's link to its asking work, a scheduled task's
        included, which answers it as any offer.
        """
        standing = None if state is None else state.standing
        names: set[str] = set()
        if standing is not None and standing.author is not None:
            names.add(LOOK_UP_ACTIVATION_CAPABILITY)
        if working.authority is not None:
            names.add(STOP_ACTIVATION_CAPABILITY)
        if offers:
            names.add(ANSWER_OFFER_CAPABILITY)
        return frozenset(names)

    async def _person(self, working: PhaseWorking) -> PersonBlock | None:
        """The activation's person block for this round, less what memory no longer holds.

        ADR-0338 §7:3, §7:10: the block assembled before understanding, from which every
        memory the memory store no longer holds is dropped before each round, the first
        included, and the state keeps what is left, so a memory forgotten while the
        activation runs reaches no later request. ``None`` where the activation has no
        block.

        What this round is shown of the block is held on the state beside what
        understanding was shown, and both among what the activation was given, so the
        episode inherits their placement (ADR-0309 §5:10, ADR-0217 §3) whatever is
        dropped later.
        """
        state = active_state()
        blocks = self._person_blocks
        if state is None or state.person_block is None or blocks is None:
            return None
        # ADR-0383 §7:7: through the memory store bound to the work's sight.
        state.person_block = await blocks.still_held(state.person_block, sight=work_sight())
        state.gave_person_memories(state.person_block.memories)
        working.supplied.obtained(state.person_given)
        return state.person_block

    async def _scheduled(self, working: PhaseWorking) -> None:
        """Build the place list for this round, and read the window's task links once.

        ADR-0350 §5:8: the list is built when it is shown, at every round. A task's
        activation writes a message only where its list holds a place (§5:7, §6:7).
        §9:1-§9:2: a place-window item an activation the Task Scheduler started wrote
        links to its task while the Task Scheduler holds it, read through the
        occurrence's pushed mark, and is shown with that task's label.
        """
        scheduling = working.scheduling
        if scheduling is not None:
            scheduling.places, scheduling.targets = await scheduling.build()
            if scheduling.speaks_by_label:
                working.place = replace(working.place, takes_message=bool(scheduling.targets))
        if self._connections is not None:
            # ADR-0364 §3:1: every round of every work is shown its connections.
            trigger = working.trigger
            working.connections, working.connection_targets = await self._connections(
                None if trigger is None else trigger.channel
            )
        if self._task_calls is None or working.task_links is not None:
            return
        linked = {
            item.episode_id.removeprefix("activation:")
            for item in working.place.items
            if item.episode_id is not None and item.author is PlaceAuthor.ASSISTANT
        }
        links: dict[str, str] = {}
        plans = self._work_plans() if linked else None
        for activation_id in sorted(linked):
            assert plans is not None  # noqa: S101 — bound above where anything is linked
            try:
                lineage = await plans.scheduled_lineage(activation_id)
            except PlanningError:
                _log.warning("phase_task_links_unread", stage="planning", reason="store_failed")
                break
            if lineage and activation_id in lineage[-1].activations:
                links[activation_id] = lineage[-1].id
        working.task_links = links
        if links:
            working.place = replace(
                working.place,
                items=tuple(
                    item
                    if item.episode_id is None
                    else replace(
                        item, task_id=links.get(item.episode_id.removeprefix("activation:"))
                    )
                    for item in working.place.items
                ),
            )

    async def _offered(self) -> tuple[ToolDefinition, ...]:
        """The declarations the hub offers planning (ADR-0306 §2:7), the clock apart.

        ADR-0356 §4:3: every capability planning may call, in one fixed order, from the
        hub's start until it stops: the registry's, the person model's calls where they
        are attached, the Task Scheduler's and the calls on running work where each is
        wired, and ``text`` last. A work is offered only those its authority could use
        (ADR-0368 §8:1, :meth:`_narrowed`); a call whose condition does not hold comes
        back refused (:meth:`_not_here`).

        Planning's input carries ``now``, so the clock's call would only spend a round
        on what it has (#2942): it is left out of the offer, and stays registered.
        """
        names = (
            await self._tools.capabilities() if self._capabilities is None else self._capabilities
        )
        if self._person_calls is not None:
            names = (*names, *sorted(PERSON_MODEL_CAPABILITIES - set(names)))
        if self._task_calls is not None:
            names = (*names, *sorted(TASK_SCHEDULER_CAPABILITIES - set(names)))
        if self._matters is not None:
            names = (*names, *sorted(MATTER_CAPABILITIES - set(names)))
        if self._approval_calls is not None:
            names = (*names, *sorted(APPROVAL_CAPABILITIES - set(names)))
        declared = await self._tools.offered(
            [name for name in names if name not in _NOT_OFFERED and name != TEXT_CAPABILITY]
        )
        return (*declared, TEXT_CALL)

    @staticmethod
    def _not_here(  # noqa: PLR0913 — each condition ADR-0356 §4:5 names
        offered: Sequence[ToolDefinition],
        *,
        person: bool,
        scheduling: bool,
        running: frozenset[str],
        standing: bool,
        waiting: bool,
        persons: bool = True,
    ) -> dict[str, str]:
        """Why each capability offered cannot run in this activation, on this round.

        ADR-0356 §4:4-§4:6, each the condition that decided before whether it was
        offered: the person model's calls in an activation that is no person's (ADR-0338
        §2:3); the Task Scheduler's in one ADR-0350 §3:4 does not admit; the calls on
        running work where its author is not established, the stop where its input
        carries no user's authority (ADR-0349 §4:6), and the answer where no offer is
        open (§4:6); and, on a waiting round, every call but a message and the stop
        (§7:26), whose activation the judge checks.
        """
        names = {str(one.capability) for one in offered}
        why: dict[str, str] = {}
        if not person:
            why |= dict.fromkeys(sorted(PERSON_MODEL_CAPABILITIES & names), _NO_PERSON)
        if not scheduling:
            why |= dict.fromkeys(sorted(TASK_SCHEDULER_CAPABILITIES & names), _NO_SPAWN)
        if not persons:
            # ADR-0361 §2:5: any activation that is a person's may ask, whatever caused it.
            why |= dict.fromkeys(sorted(APPROVAL_CAPABILITIES & names), _NO_ONE_TO_ASK)
        for name in sorted((MATTER_CAPABILITIES & names) - running):
            if not standing:
                why[name] = _NO_RUNNING_VIEW
            elif name == STOP_ACTIVATION_CAPABILITY:
                why[name] = _NO_AUTHORITY
            else:
                why[name] = _NO_OFFER
        if waiting:
            for name in sorted(names - {STOP_ACTIVATION_CAPABILITY, TEXT_CAPABILITY}):
                why.setdefault(name, WAITING_ROUND)
        return why

    async def _narrowed(
        self,
        given: PhasePass,
        working: PhaseWorking,
        state: ActivationState | None,
        offered: Sequence[ToolDefinition],
        tickets: Sequence[Ticket],
    ) -> frozenset[str] | None:
        """Narrow what the work is shown to what its authority could use (ADR-0368 §8).

        Each round, the Connections section's connections and what a connections search
        may find, to those its authority could use (§8:2, ADR-0381 §6:3): read from the
        kinds' tables, and the records a grant that asks would read, over the
        connections the hub has, which stay whole for the check (:func:`had_connections`).
        At its first round, the capabilities it is offered (§8:1), which planning then
        keeps for the rest of the work. Whom the check runs for, at what level, and whose
        work it is are read as the authorizer is handed them (ADR-0368 §7). Where no line
        store is wired, nothing is narrowed (the authorizer then leaves every call not done).

        **Once ADR-0397's check decides**, as the work's state reads it, both are weighed
        for the work's ceiling (§5:1, :func:`_ceiling`), never for the check's subject, and
        that ceiling and whose work it is, whom a card would ask, are fixed as its first
        round is briefed (§5:2): a later round reads the tables and tickets again, never a
        fallen level, say or fact. A message into a place
        an input came from, or in a task's work into a place on its place list (ADR-0407
        §8:5, :func:`_task_places`), is weighed under ``send_text``'s ``reply`` kind
        (§6:3, §6:6, ADR-0418 §4:8), in place of ADR-0367 §4:7's exemption; and, in a
        person's work, a message into each connection it may write into that is that
        person's own under its ``to_self`` kind, read now (ADR-0411 §2:3,
        :func:`_a_persons`, :func:`_writable`). And §7:4's count of the
        ceiling's offer is no longer written (§7:4, which counts only while the check does).

        Returns:
            At the first round, the capabilities it could use, by name; ``None`` on a
            later round, and where nothing narrows the offer.
        """
        working.shown_connections = working.connections
        working.could_show = None
        working.tables_read = None
        if self._tables is None:
            return None
        try:
            async with asyncio.timeout_at(given.deadline):
                tables = working.tables_read = await self._tables_now()
                accounts = await self._accounts_acting()
        except TimeoutError:
            raise ModelTimeoutError(_PLANNING_EXPIRED) from None
        subject = working.check_subject(
            None if self._connections is None else had_connections(working.connections)
        )
        own = _own_places(state, working)
        asked = () if working.asked_from is None else working.asked_from.places
        person = None if state is None else persons_work(state.work_facts, state.held_senders)
        decides = state is not None and state.check_decides
        if state is not None and decides:
            if working.ceiling is None:
                # ADR-0418 §4:8: the requesters, as the check reads them, fixed with the
                # ceiling, so a fall after the first round hides nothing (ADR-0392 §4).
                working.ceiling = (
                    _ceiling(state, met=subject.met),
                    person,
                    _requesters(state),
                )
            subject, person, _ = working.ceiling
        persons_own: tuple[str, ...] = ()
        requesters: frozenset[str] = frozenset()
        if working.ceiling is not None and decides:
            # ADR-0411 §2:3, ADR-0418 §4:8: each connection the work may write into that is
            # the own place of a person among its requesters, as the check read them when
            # the ceiling was fixed, is weighed under ``send_text``'s ``to_self``.
            requesters = working.ceiling[2]
            try:
                async with asyncio.timeout_at(given.deadline):
                    owned = (await self._places_owned(_writable(working))).owned
            except TimeoutError:
                raise ModelTimeoutError(_PLANNING_EXPIRED) from None
            persons_own = tuple(place for place, one in owned.items() if one in requesters)
        authority = WorkAuthority(
            tables=tables,
            subject=subject,
            person=person,
            replies=reply_kinds((*own, *asked, *_task_places(working)), persons_own)
            if decides
            else None,
            audience=self._audience,
        )
        # ADR-0381 §6:3: a record is read only where an outcome needs its thing's yes.
        needed = records_it_needs(
            authority,
            working.connections,
            declarations=offered,
            accounts=accounts,
            own=own,
            tickets=tickets,
        )
        try:
            async with asyncio.timeout_at(given.deadline):
                whose = await self._records(needed)
        except TimeoutError:
            raise ModelTimeoutError(_PLANNING_EXPIRED) from None
        could = connections_it_could_use(
            authority,
            working.connections,
            declarations=offered,
            accounts=accounts,
            own=own,
            whose=whose,
            tickets=tickets,
            # ADR-0382 §2:5: in an approval's work, where its request was asked, kept
            # apart from its own places, so what it is offered stays as it is.
            asked=asked,
            # ADR-0418 §4:8: a place a search reaches is weighed as a requester's own
            # where it is one, read through the one reader of it.
            owner_of=self._owner_of if requesters and self._whose_own is not None else None,
            requesters=requesters,
            # ADR-0368 §8:1: whether ``send_text`` is offered is fixed at the first round.
            texts=working.texts_offered,
        )
        working.could_show = could
        working.shown_connections = tuple(
            one for one in working.connections if could.shows(one.place)
        )
        if working.work is not None:
            return None
        usable = capabilities_it_could_use(
            authority, offered, had=working.connections, own_place=bool(own), tickets=tickets
        )
        working.texts_offered = TEXT_CAPABILITY in usable
        working.could_show = replace(could, texts=working.texts_offered)
        if not decides:
            # ADR-0397 §7:4: the ceiling's offer, weighed as this one is, and counted, only
            # while the check counts.
            ceiling_offer_counted(
                state,
                built=usable,
                met=authority.subject.met,
                weigh=None
                if tables is None
                else lambda subject: capabilities_it_could_use(
                    replace(authority, subject=subject),
                    offered,
                    had=working.connections,
                    own_place=bool(own),
                    tickets=tickets,
                ),
            )
        # Counts alone, so how much a filter left out can be read without a briefing.
        _log.info(
            "could_use_narrowed",
            stage="planning",
            capabilities=len({str(one.capability) for one in offered}),
            could_use=len(usable),
            connections=len(working.connections),
            shown=len(working.shown_connections),
        )
        return usable

    async def _tables_now(self) -> tuple[KindTable, ...] | None:
        """The kinds' tables, or ``None`` where they cannot be read.

        A read that fails is logged under a fixed event name with a code-owned reason
        alone, and read as the check not running: no call it reaches could be done.
        """
        if self._tables is None:
            return None
        try:
            return tuple(await self._tables.tables())
        except Exception:  # a fault in the read is the check not running, never a row
            _log.warning("could_use_unread", stage="planning", reason="tables_unread")
            return None

    async def _records(self, needed: Collection[str]) -> dict[str, str]:
        """Whose each of ``needed`` is, by its record (ADR-0381 §6:1, §6:3).

        ``needed`` are the connections on which an outcome needs the yes of whoever the
        call's thing belongs to, the one outcome that reads a record. A record that cannot
        be read is read as none (§5:1), logged under a fixed event name with a code-owned
        reason alone.
        """
        whose: dict[str, str] = {}
        if self._things is None:
            return whose
        for key in sorted(needed):
            try:
                record = await self._things.whose(
                    ThingKey(kind=ThingKind.CONNECTION, identifier=key)
                )
            except ValueError:
                continue
            except Exception:  # §5:1: a record the store cannot read is read as none
                _log.warning("thing_record_unread", stage="planning", reason="store")
                continue
            if record is not None:
                whose[key] = str(record.person)
        return whose

    async def _accounts_acting(self) -> dict[str, str]:
        """Each account kind whose calls carry no thing, and the capability they are made under.

        The search account's is the configured search's, and the forecast provider's the
        configured forecast read's, each read from its own proposal (ADR-0364 §3:3).
        """
        acting: dict[str, str] = {}
        search = await self._tools.search_declaration()
        if search is not None:
            acting[SEARCH_ACCOUNT_KIND] = str(search.capability)
        forecast = await self._tools.forecast_declaration()
        if forecast is not None:
            acting[FORECAST_ACCOUNT_KIND] = str(forecast.capability)
        return acting

    async def _entries(
        self, working: PhaseWorking, started: Sequence[PlanningStory] | None = None
    ) -> None:
        """Append each call's entry whose outcome is now known (ADR-0356 §8:6).

        Recorded as a round is (ADR-0307 §2:4): added to the activation's record and the
        episode extended, a failure a capture failure that holds nothing back. A pass no
        channel admitted has no episode, and records none. ``started`` are the stories
        the next round's report shows beside the last round's first story call done,
        once they are read (:meth:`PhaseWorking.call_entries`).
        """
        state = active_state()
        if state is None:
            return
        entries = working.call_entries(
            self._now(), showed=self._showed_chars, reported=started, cards=self._cards
        )
        if entries:
            state.recorded_calls(entries)
            await _extended(state, self.append)

    async def _notes_checked(self, planned: PlannedRound, working: PhaseWorking) -> PlannedRound:
        """Refuse whole, before authorizing, a move or a split naming a note not held.

        ADR-0307 §5:3-§5:4, §6:5: checked against the stories as they stand now, after
        planning's own check mapped the call's labels to ids. A refused call runs
        nothing, and brings a round as every refused call does; the reason names the
        note by the label planning was shown it under. The store checks again inside
        its transaction, so a note moved away after this still refuses the call.
        """
        if self._story_calls is None or not planned.calls:
            return planned
        notes = {
            one.id: one.label
            for one in (*working.labels.labels, *planned.labels)
            if one.kind is LabelKind.NOTE
        }
        kept = []
        refused = []
        for one in planned.calls:
            reason = await self._story_calls.refusal(
                one.call, sight=work_sight(), owner_records=working.owner_records, labels=notes
            )
            if reason is None:
                kept.append(one)
            else:
                _log.info("planning_call_refused", stage="planning", reason="not_held")
                refused.append(RefusedCall(one.call, reason))
        if not refused:
            return planned
        order = {call.call_id: index for index, call in enumerate(planned.round.calls)}
        return replace(
            planned,
            calls=tuple(kept),
            refused=tuple(
                sorted(
                    (*planned.refused, *refused),
                    key=lambda one: order.get(one.call.call_id, len(order)),
                )
            ),
        )

    async def _found(self, given: PhasePass, working: PhaseWorking) -> Fetched:
        """Both recall runs' kept records, fetched once, before the first round (§3).

        Planning needs the records recall chose, so it fetches their ids itself in one
        read: each record's current version, the audience predicate applied again, and
        an open episode, an id with no record and one the predicate now refuses left
        out (ADR-0282 §2:4-§2:8). What was fetched and what came back missing is held
        in the working set, and every later round is shown the same records.
        """
        if working.found is None:
            ids = tuple(
                dict.fromkeys(
                    item.id
                    for decision in (given.recalled, working.second_recall)
                    if decision is not None
                    for item in decision.result.items
                )
            )
            working.found = await fetch_held(
                self._work_memory(), episode_ids=None, recalled_ids=ids, audience=given.supply
            )
            working.supplied.obtained(working.found.recalled)
            _log.info(
                "stage_fetch",
                stage="planning",
                fetched=len(working.found.fetched),
                missing=len(working.found.missing),
            )
        return working.found

    async def _searched(self, given: PhasePass, working: PhaseWorking) -> None:
        """Each memory search's records for planning, fetched by id once (ADR-0307 §6:6).

        The ids a search kept whose source is not outside are fetched in one read before
        the next round: each record's current version, the audience predicate applied
        again, and an id with no record or one the predicate now refuses left out
        (ADR-0282 §2:4-§2:8). What came back is held under the search's result, and
        every later round is shown the same records; what was fetched and what came
        back missing is held beside it.
        """
        unfetched = working.unfetched_searches()
        if not unfetched:
            return
        ids = tuple(dict.fromkeys(one for kept in unfetched.values() for one in kept))
        fetched = await fetch_held(
            self._work_memory(), episode_ids=None, recalled_ids=ids, audience=given.supply
        )
        working.search_fetches.append(fetched)
        working.supplied.obtained(fetched.recalled)
        _log.info(
            "stage_fetch",
            stage="planning",
            fetched=len(fetched.fetched),
            missing=len(fetched.missing),
        )
        by_id = {one.id: one for one in fetched.recalled if isinstance(one, Memory)}
        for result_id, kept in unfetched.items():
            working.searched[result_id] = tuple(by_id[one] for one in kept if one in by_id)

    async def _stories(self, given: PhasePass, working: PhaseWorking) -> PlanningStories | None:
        """What planning is shown of stories this round, read as the stores stand now.

        Read before every round, so a later round is shown the stories as they stand
        then, under the pass's audience (ADR-0307 §6:1, §6:4).
        """
        if self._story_reads is None:
            return None
        read = await self._story_reads.read(
            working.activation_id,
            # ADR-0383 §7:7: the views are read by the sight the work carries.
            sight=work_sight(),
            understanding=given.understanding,
            audience=given.supply,
            owner_records=working.owner_records,
            # ADR-0394 §6:2: each summary's score is read for the count within it.
            deadline=given.deadline,
        )
        # Held as they are read, whatever becomes of the round (ADR-0309 §5:10).
        working.supplied.obtained(_story_records(read))
        return read

    async def _recall_again(self, given: PhasePass, recall: RecallStage | None) -> StageResult:
        """Recall's second run, on what understanding found (ADR-0308 §2).

        Its cues are the latest understanding's meaning and the gap of each of its unclear
        points (§2:2, ADR-0353 §14:3), and it passes over what the windows hold and every
        record the first run kept (§2:3). The decision is held in the working set and
        carried on the activation's state before the stage returns, so the row that made
        it due does not answer again; understanding never reads it (§2:8). A ``failed`` or
        ``timed_out`` decision is returned ``tolerated`` with its error, and planning
        goes on without it while the pass's deadline holds (§2:7). Past the deadline,
        whatever the run returned is the expiry, as for the first run.

        Raises:
            RuntimeError: If no recall stage is wired, or there is no recorded
                understanding or no window decision, which the rows make impossible.
        """
        working = _working(given)
        understanding = given.understanding
        windows = given.windows
        if recall is None or understanding is None or windows is None:
            msg = "recall's second run follows a recorded understanding (ADR-0308 §2:1)"
            raise RuntimeError(msg)
        first = given.recalled
        kept = () if first is None else tuple(item.id for item in first.result.items)
        recalled = await recall.recall_again(
            understanding.meaning,
            tuple(one.gap for one in understanding.unclear),
            # ADR-0383 §7:7: the second run reads by the sight the work carries.
            sight=work_sight(),
            audience=given.supply,
            deadline=given.deadline,
            passed_over=windows.shared | frozenset(windows.episode_ids or ()) | frozenset(kept),
            cap=self._recall_cap,
        )
        late = _expired(_RECALL_EXPIRED)(given)
        if late is not None:
            recalled = Recalled(
                ActivationRecall(outcome=RecallOutcome.TIMED_OUT, cues=recalled.result.cues),
                error=late,
            )
        # ADR-0308 §4:4: the outside memory records either run kept, which recall's
        # digest reads, are held with the second decision.
        working.recall_outside = _kept_outside(first, recalled)
        working.second_recall = recalled
        if (state := active_state()) is not None:
            state.recall_second_run = recalled.result
        outcome = _RECALL_STAGE_OUTCOMES[recalled.result.outcome]
        if outcome is StageOutcome.DONE:
            return StageResult(StageOutcome.DONE)
        return StageResult(outcome, recalled.error, tolerated=True)

    async def _digest_recall(self, given: PhasePass) -> StageResult:
        """Recall's digest: its outside memory records, read against the meaning (§4:4).

        The digest fetches the held ids with planning's read (ADR-0282 §2:4-§2:8), holds
        what it fetched and what came back missing, and reads every record still resting
        on outside content, both runs' together, against the latest understanding's
        meaning. The decision is held before the stage returns, whatever came of it, so
        ``recall_undigested`` does not answer again. A failed digest is recorded with no
        evidence, planning is told it could not read recall's outside records (§4:13),
        and the stage returns ``failed``, or ``timed_out`` where its deadline passed,
        ``tolerated`` (§4:12). Where no record came back to read, nothing is recorded
        and planning is shown nothing of them, as for any id with no record (§2:6).

        Raises:
            RuntimeError: If there is no recorded understanding, which the rows make
                impossible.
        """
        working = _working(given)
        understanding = given.understanding
        if understanding is None:
            msg = "recall's digest answers a recorded understanding's meaning (ADR-0308 §4:4)"
            raise RuntimeError(msg)
        ids = working.recall_outside

        async def fetch() -> tuple[Memory, ...]:
            fetched = await fetch_held(
                self._work_memory(), episode_ids=None, recalled_ids=ids, audience=given.supply
            )
            working.recall_digest_fetch = fetched
            working.supplied.obtained(fetched.recalled)
            _log.info(
                "stage_fetch",
                stage="digesting",
                fetched=len(fetched.fetched),
                missing=len(fetched.missing),
            )
            # A record whose current version no longer rests on outside content is
            # shown to planning by its fact (§3:3), so it is not read here as well.
            return tuple(
                one
                for one in fetched.recalled
                if isinstance(one, Memory) and one.rests_on_outside_content
            )

        state = active_state()
        shown = _DigestShown(state, "recall")
        try:
            digested = await self._digesting.digest_recall(
                fetch,
                question=understanding.meaning,
                labels=working.labels,
                deadline=self._now() + self._left(given, self._recall_digest_wait),
                handed_to=shown.told,
                # ADR-0394 §2:3: where the mode decides, its model is handed only records
                # not below the cut, decided as the call's records are chosen.
                keeping=keeping(state, self._cut_mode, say_check=self.say_check_mode),
            )
        finally:
            working.recall_digest_decided = True
            shown.counted(counting=self._cut_mode is CutMode.COUNT)
        if digested is None:
            return StageResult(StageOutcome.DONE)
        working.digests.append(digested.digest)
        working.evidence.append(digested_evidence(digested, working.labels.labels))
        if digested.failure is None:
            return StageResult(StageOutcome.DONE)
        if digested.failure == "deadline":
            return StageResult(
                StageOutcome.TIMED_OUT, ModelTimeoutError(_RECALL_DIGEST_FAILED), tolerated=True
            )
        return StageResult(
            StageOutcome.FAILED, _RecallDigestFailedError(_RECALL_DIGEST_FAILED), tolerated=True
        )

    async def _authorize(self, given: PhasePass) -> None:
        """Check the latest round's calls by rule, and its message by its place."""
        working = _working(given)
        state = active_state()
        latest = working.latest
        planned = latest.planned
        calls = [
            CallToAuthorize(
                call=await self._filled(one.call),
                deliberate_repeat=one.deliberate_repeat,
                ticket=one.ticket,
                nested_repeat=one.nested_repeat,
                nested_looking_for=one.nested_looking_for,
                asked_text=self._asked_text(working, one.call),
            )
            for one in planned.calls
            if one.call.name != TEXT_CAPABILITY
        ]
        texts = [
            one.call
            for one in planned.calls
            if one.call.name == TEXT_CAPABILITY and one.ticket is None
        ]
        # ADR-0408 §5:1: a run_approved whose ticket holds a text is taken out of the
        # round's calls as a ``send_text`` is, and filled in from its request.
        ticketed = [
            one
            for one in planned.calls
            if one.call.name == TEXT_CAPABILITY and one.ticket is not None
        ]
        held_tickets = await self._held_tickets(state)
        scheduling = working.scheduling
        places: tuple[str, ...] | None = None
        gone: tuple[str, ...] = ()
        if scheduling is not None and scheduling.speaks_by_label:
            # ADR-0350 §6:7: the place its label resolved to, checked against the list.
            places = tuple(scheduling.targets)
            named = planned.round.place
            place = None if named is None else place_of(named)
            message = None if planned.message is None else RoundMessage(planned.message, place)
            # ADR-0357 §2:4: a ``text`` call goes into the place on the list it names or
            # the tool resolves.
            call_messages = self._text_messages(working, latest, texts)
            # ADR-0408 §3:2: a text a request asks about is ruled as a direct one into its
            # place would be, so its place is read again as a direct text's is.
            asked = [
                one.asked_text.message
                for one in calls
                if one.asked_text is not None and one.asked_text.message is not None
            ]
            if any(
                one.place in scheduling.targets
                for one in (*call_messages, *asked, *([] if message is None else [message]))
            ):
                # §5:8-§5:9: a place gone since the list was built is refused by rule,
                # so the list is read again as it stands now (#3448), inside the
                # phase's deadline as the check itself is.
                try:
                    async with asyncio.timeout_at(given.deadline):
                        gone = await self._gone_since(scheduling)
                except TimeoutError:
                    raise ModelTimeoutError(_AUTHORIZING_EXPIRED) from None
        else:
            target = self._target(working)
            place = None if target is None else target.place
            message = (
                None
                if planned.message is None or place is None
                else RoundMessage(planned.message, place)
            )
            # ADR-0357 §2:4: into the place it names, or the input's where it names none.
            call_messages = self._text_messages(working, latest, texts)
        ticket_messages, ticket_places = await self._ticket_texts(
            given, working, latest, ticketed, held_tickets
        )
        call_messages = _messages_in_round_order(planned, (*call_messages, *ticket_messages))
        if self._audience is not None:
            # ADR-0396 §3:1: each message's audience, its place's, read as it is authorized.
            message = self._heard(message)
            call_messages = tuple(self._heard(one) for one in call_messages)
        # ADR-0411 §2:2: whose own place each message's is, read as it is authorized, the
        # text a request asks about included (ADR-0408 §3:2).
        holders = await self._messages_owned(given, message, (*call_messages, *calls))
        rounds = working.planning_rounds()
        given_round = RoundToAuthorize(
            activation_id=working.activation_id,
            round=planned.round,
            working=WorkingRecord(
                rounds=rounds[:-1],
                labels=working.labels.labels,
                digests=tuple(working.digests),
                fetched_outside=working.fetched_outside,
                fetched_outside_from=tuple(working.fetched_outside_from),
                notes=tuple(working.notes.values()),
            ),
            calls=tuple(calls),
            input_place=None if places is not None else place,
            message=message,
            call_messages=call_messages,
            places=places,
            gone=gone,
            person=None if state is None else persons_work(state.work_facts, state.held_senders),
            # ADR-0418 §6:1, §5:1: the work's requesters, whole, and ADR-0441 §4:1's score:
            # its activation's score with its live stamps, read now, handed to the check
            # alone, whatever the work's facts (ADR-0441 §4:1 has no exception). A work whose
            # facts could not be decided (``record_started``) is marked so: its reply alone
            # is checked, on these, and every other call is not done, as on ``main``.
            requesters=None if state is None else state.requesters,
            score=None if state is None else state.checked_score(),
            undecided=state is not None and state.work_facts is None,
            tickets=frozenset(one.request_id for one in held_tickets),
            input_places=_input_places(state),
            asked_from=working.asked_from,
            check_sink=latest.checks,
            taken_places=() if places is not None else _taken_places(state, place),
            # ADR-0364 §9:3: a work that keeps no list may send a text into any connection
            # it was shown that takes one.
            shown_places=()
            if places is not None
            else tuple(
                one.id
                for one in working.labels.labels
                if one.kind is LabelKind.PLACE and takes_text(one.id)
            ),
            # ADR-0396 §4:2, ADR-0394 §3:3: the mark the work carries as the round is
            # authorized, kept on its state and already met with this round's own blocks
            # (§3:1); a work with no floor carries none, and the check of a send then reads
            # the home's people of the records the work writes (ADR-0393 §4:4).
            mark=None if state is None else state.mark,
            writes_for=None if state is None else home_people(state.home),
            # ADR-0396 §2:1: the connections whose kind reaches the addresses a call names,
            # from the work's Connections section, which lists every account registered.
            reaching_named=None
            if self._connections is None
            else frozenset(one.place for one in working.connections if one.kind.reaches_named),
            card_line=self._card_line,
            ticket_places=ticket_places,
            # ADR-0408 §3:6, §3:7: the places a text that needs a yes may be asked into,
            # of every connection the hub holds, as the Connections section was built.
            card_places=card_places(one.place for one in working.connections),
            task_places=_task_places(working),
            own_places=holders.owned,
            unread_holders=holders.unread,
        )
        try:
            async with asyncio.timeout_at(given.deadline):
                # ADR-0383 §7:7: authorizing's reads are bound to the work's sight.
                decided = await self._authorizing.authorize(given_round, sight=work_sight())
        except TimeoutError:
            raise ModelTimeoutError(_AUTHORIZING_EXPIRED) from None
        latest.authorization = decided
        self._refused_texts(
            working, latest, decided, frozenset(one.call_id or "" for one in ticket_messages)
        )
        looking = {one.call.call_id: one.looking_for for one in planned.calls if one.looking_for}
        latest.looking_for = {
            verdict.decision_id: looking[verdict.call_id]
            for verdict in decided.verdicts
            if verdict.verdict is Verdict.ALLOWED
            and verdict.decision_id is not None
            and verdict.call_id in looking
        }

    def _covers(self, state: ActivationState | None, place: str) -> bool:
        """Whether the work's privacy covers ``place``'s audience (ADR-0412 §5:1, §4:6).

        The check of a send's own test (:func:`inside_the_mark`), read as authorizing reads
        it (ADR-0396 §3:1, §4:2): the place's audience, anyone where none is attached; the
        mark the work carries now, or its home's people where it carries none, and no one
        where no work's state is held, failing closed. Where the check of a send counts, it
        holds nothing back, as built.
        """
        if self.send_check_mode is not SendCheckMode.DECIDE:
            return True
        audience = PeopleSet.anyone() if self._audience is None else self._audience(place)
        if state is None:
            mark = PeopleSet.no_one()
        else:
            mark = home_people(state.home) if state.mark is None else state.mark
        return inside_the_mark(audience, mark)

    def _not_covered(self, state: ActivationState | None, working: PhaseWorking) -> tuple[str, ...]:
        """Each place the work may write into that its privacy no longer covers (§4:6).

        Its own places (ADR-0387 §2), an approval's work's where its request was asked
        among them, and in a task's or an approval's work each place on its list, each
        once, of those a text may go into.
        """
        scheduling = working.scheduling
        places = dict.fromkeys(
            (
                *_own_places(state, working),
                *(() if working.asked_from is None else working.asked_from.places),
                *(
                    scheduling.targets
                    if scheduling is not None and scheduling.speaks_by_label
                    else ()
                ),
            )
        )
        return tuple(
            place for place in places if takes_text(place) and not self._covers(state, place)
        )

    @overload
    def _heard(self, message: RoundMessage) -> RoundMessage: ...

    @overload
    def _heard(self, message: None) -> None: ...

    def _heard(self, message: RoundMessage | None) -> RoundMessage | None:
        """``message`` with its place's audience, read now (ADR-0396 §3:1)."""
        if message is None or message.place is None or self._audience is None:
            return message
        return replace(message, audience=self._audience(message.place))

    def _refused_texts(
        self,
        working: PhaseWorking,
        latest: _Round,
        decided: RoundAuthorization,
        ticket_calls: frozenset[str],
    ) -> None:
        """Hold what came of each ``text`` call authorizing did not allow, saying why.

        ADR-0357 §2:5: a place the message place check does not allow comes back with the
        places it may use. ADR-0408 §5:2-§5:3: a ticket's text names no connection to pick
        again, so it comes back with its reason alone.
        """
        held = working.labels.labels
        for one in decided.call_messages:
            if one.allowed or one.call_id is None:
                continue
            if one.needs_you:
                # ADR-0408 §2:1: it ran nothing, and is asked for by request_approval alone.
                latest.sent[one.call_id] = _Sent(CallOutcomeKind.NEEDS_YOU, reason=one.reason)
                continue
            if one.call_id in ticket_calls:
                latest.sent[one.call_id] = _Sent(CallOutcomeKind.REFUSED, reason=one.reason)
                continue
            latest.sent[one.call_id] = _Sent(
                CallOutcomeKind.REFUSED,
                reason=f"{one.reason or _NOT_ALLOWED_THERE}; {self._may_use(working, held)}",
            )

    async def _ticket_texts(
        self,
        given: PhasePass,
        working: PhaseWorking,
        latest: _Round,
        ticketed: Sequence[PlannedCall],
        held: Sequence[Ticket],
    ) -> tuple[tuple[RoundMessage, ...], tuple[str, ...]]:
        """Each ticket's text as the message it is, and the places of theirs that stand.

        ADR-0408 §5:1: code fills in the words and the place the request records, from
        the request as the plan store holds it now, never from what planning sent beside
        the ticket's label; the ``L`` label in its values is read by no one (§3:5). §5:3:
        its place is read again as it stands now, through the connections a work is shown
        (ADR-0364 §3), a connection disconnected or gone having no writer there. A ticket
        the work no longer holds, or whose call is no text it could send, is handed on
        with nothing filled in, and authorizing says why it is not sent (§5:2).

        Returns:
            The messages, in the order given, and each place among theirs that stands.
        """
        if not ticketed:
            return (), ()
        requests = {one.request_id: one.request for one in held}
        try:
            async with asyncio.timeout_at(given.deadline):
                standing = await self._standing_targets(working)
        except TimeoutError:
            raise ModelTimeoutError(_AUTHORIZING_EXPIRED) from None
        messages: list[RoundMessage] = []
        places: list[str] = []
        for one in ticketed:
            call_id = one.call.call_id
            request_id = str(one.ticket)
            request = requests.get(request_id)
            filled = None if request is None else _ticket_text(request)
            if filled is None:
                messages.append(RoundMessage("", None, call_id, ticket=request_id))
                continue
            text, place, said = filled
            target = standing.get(place) if takes_text(place) else None
            if target is not None:
                places.append(place)
            latest.ticketed[call_id] = _TicketText(
                ticket=request_id, text=text, target=target, said=said
            )
            messages.append(RoundMessage(text, place, call_id, ticket=request_id))
        return tuple(messages), tuple(dict.fromkeys(places))

    async def _standing_targets(self, working: PhaseWorking) -> Mapping[str, PlaceTarget]:
        """Every connection that takes a text message as it stands now, with its writer.

        ADR-0408 §5:3: read afresh, as a work's Connections section is built at every
        round (ADR-0364 §3:2-§3:6): the line's chat only while it is connected, and a
        conversation only while it is held. A path wired with no connections has none.
        """
        if self._connections is None:
            return {}
        trigger = working.trigger
        _, targets = await self._connections(None if trigger is None else trigger.channel)
        return targets

    def _text_messages(
        self, working: PhaseWorking, latest: _Round, texts: Sequence[ProposedCall]
    ) -> tuple[RoundMessage, ...]:
        """Each ``send_text`` call as the message it is, with the place its connection names.

        ADR-0364 §9:1-§9:2, §9:6-§9:9: its arguments checked, its connection resolved from
        its ``L`` label to a connection the work was shown that takes a text message, and
        its words' exact parts read. A connection that takes no text message, or one the
        work was not shown, comes back refused, saying what it may name; words whose exact
        tags do not close come back not done. Neither is checked or written.
        """
        messages: list[RoundMessage] = []
        labels = working.labels.labels
        for call in texts:
            checked = text_arguments(call.arguments)
            if isinstance(checked, str):
                latest.sent[call.call_id] = _Sent(CallOutcomeKind.REFUSED, reason=checked)
                continue
            place = self._text_place(working, checked.connection, labels)
            if isinstance(place, _Nowhere):
                latest.sent[call.call_id] = _Sent(CallOutcomeKind.REFUSED, reason=place.reason)
                continue
            read = exact_words(checked.words)
            if isinstance(read, str):
                latest.sent[call.call_id] = _Sent(CallOutcomeKind.NOT_DONE, reason=read)
                continue
            messages.append(RoundMessage(reworded(read), place, call.call_id))
        return tuple(messages)

    def _asked_text(self, working: PhaseWorking, call: ProposedCall) -> AskedText | None:
        """The ``send_text`` call a ``request_approval`` asks about, read in this work.

        ADR-0408 §3:1: its ``connection``'s ``L`` label resolved as a direct ``send_text``
        call's is (:meth:`_text_place`), and its words' exact parts read (ADR-0364
        §9:6-§9:9), so its card shows the text the send will carry (§4:2); its place's
        audience read now (ADR-0396 §3:1). A label that names no connection the work was
        shown that takes a text message is refused, and words whose exact parts do not
        read are not done, each saying why (§3:2). ``None`` for any other call.
        """
        if call.name != REQUEST_APPROVAL_CAPABILITY:
            return None
        nested = nested_call(call.arguments)
        if nested is None or nested[0] != TEXT_CAPABILITY:
            return None
        checked = text_arguments(nested[1])
        if isinstance(checked, str):
            return AskedText(refused=f"{_THE_CALL_ASKED}{checked}")
        place = self._text_place(working, checked.connection, working.labels.labels)
        if isinstance(place, _Nowhere):
            return AskedText(refused=f"{_THE_CALL_ASKED}{place.reason}")
        read = exact_words(checked.words)
        if isinstance(read, str):
            return AskedText(refused=f"{_THE_CALL_ASKED}{read}", tool_check=True)
        return AskedText(message=self._heard(RoundMessage(reworded(read), place, call.call_id)))

    def _text_place(
        self, working: PhaseWorking, connection: str, labels: Sequence[PlanningLabel]
    ) -> str | _Nowhere:
        """The place a ``send_text`` call's connection names, or why it goes nowhere.

        ADR-0364 §9:2: the ``L`` label names what it named when the work was shown it,
        and it must be a connection that takes a text message. Whether the place may take
        this work's message is the message place check's, after this (ADR-0306 §4:1).
        """
        place = next(
            (one.id for one in labels if one.label == connection and one.kind is LabelKind.PLACE),
            None,
        )
        if place is None:
            return self._nowhere(
                working, labels, f"{connection!r} names no connection you were shown"
            )
        if not takes_text(place):
            return self._nowhere(working, labels, f"{connection!r} takes no text message")
        return place

    def _nowhere(
        self, working: PhaseWorking, labels: Sequence[PlanningLabel], why: str
    ) -> _Nowhere:
        """A ``send_text`` call that can go nowhere: why, and what it may name (§9:2)."""
        return _Nowhere(f"{why}; {self._may_use(working, labels)}")

    def _may_use(self, working: PhaseWorking, labels: Sequence[PlanningLabel]) -> str:
        """The connections a ``send_text`` call may name, as its coming back says them.

        For a work that keeps a list, a task's or an approval's (ADR-0364 §9:4), each place
        on it, by its ``L`` label; for every other, each connection it was shown that
        takes a text message (§9:3).
        """
        held = {one.id: one.label for one in labels if one.kind is LabelKind.PLACE}
        scheduling = working.scheduling
        if scheduling is not None and scheduling.speaks_by_label:
            named = [held[one.place] for one in scheduling.places if one.place in held]
        else:
            named = [label for place, label in held.items() if takes_text(place)]
        if not named:
            return "no connection you were shown takes a text message here"
        return "the connections it may name: " + ", ".join(named)

    @staticmethod
    async def _gone_since(scheduling: Scheduling) -> tuple[str, ...]:
        """The places on the round's list that are gone as the list stands now (§5:8).

        The list is built again, as it is at every round, and left as the round showed it:
        only the check reads the new one.
        """
        now_listed, _ = await scheduling.build()
        held = {one.place for one in now_listed}
        return tuple(one for one in scheduling.targets if one not in held)

    async def _act(self, given: PhasePass) -> None:
        """Run the latest round's allowed calls, and write its message beside them.

        The step is begun here or by digesting, whichever is first, and is told once
        acting has ended, however it ended, so digesting stops waiting for results.
        """
        working = _working(given)
        latest = working.latest
        decided = latest.authorization
        if decided is None:  # pragma: no cover — `round_authorized` answers only once it is
            msg = "acting runs a round authorizing has decided (ADR-0309 §3)"
            raise RuntimeError(msg)
        step = working.step(self._now(), self._wait(given))
        # ADR-0352 §4:1: a round that answers an offer dispatches its answers first and
        # alone, so the wait and the commitment step below are made for them.
        answering = _answering(latest, decided)
        first = decided if answering is None else answering.first
        try:
            state = active_state()
            if state is not None and _commits(latest, first):
                # ADR-0349 §7:12-§7:13: before anything of the round that is not a pure
                # read is dispatched, wait for each newer input that could absorb this
                # activation or offer to it, inside the pass's deadline; a wait that
                # reaches it dispatches nothing, and acting fails with its classified
                # expiry (ADR-0280 §5:1).
                if self._matters is not None and not await self._matters.before_act(
                    state, given.deadline
                ):
                    raise ModelTimeoutError(_ACTING_EXPIRED)
                if given.deadline <= asyncio.get_running_loop().time():
                    raise ModelTimeoutError(_ACTING_EXPIRED)
                # §7:14: the commitment step, with no await before the dispatch.
                withheld = _commitment(state, latest, decided)
                if withheld is not None:
                    latest.acted = withheld
                    _unsent(latest, _HELD_BACK if withheld.set_aside else _STOPPED_UNSENT)
                    return
            if answering is None:
                ran, wrote = await asyncio.gather(
                    self._calls(given, working, decided),
                    self._message(working, latest),
                    return_exceptions=True,
                )
            else:
                ran, wrote = await self._answered_first(given, working, latest, answering)
        finally:
            step.held.put_nowait(None)
        await self._held_acted(working, latest, ran)
        # ADR-0356 §8:6: what came of each call is known now, before any next round.
        await self._entries(working)
        for answer in (ran, wrote):
            if isinstance(answer, BaseException):
                raise answer

    async def _held_acted(
        self, working: PhaseWorking, latest: _Round, ran: ActedRound | BaseException
    ) -> None:
        """Hold what acting made of the round, or, where it raised, what its records hold."""
        if isinstance(ran, ActedRound):
            # Kept even where the message beside it failed: what acting ran happened.
            latest.acted = ran
            # The assertions a remember that needs you would replace were read from the
            # store, and planning is shown them: obtained, so they place what follows
            # (ADR-0309 §5:10, ADR-0321 §5:5).
            working.supplied.obtained(record for one in ran.calls for record in one.replaces)
        elif isinstance(ran, Exception):
            # ADR-0356 §8:6: acting raised, so it handed back no round; each call it
            # finished was handed back as it finished (`_Round.handed`), and one claimed
            # under an effect record still has its outcome there (ADR-0306 §6).
            await self._finished_effects(working, latest)

    async def _finished_effects(self, working: PhaseWorking, latest: _Round) -> None:
        """Hold the outcome each of the round's effect records holds, where acting raised.

        ADR-0356 §8:6, ADR-0306 §6: a call acting finished before a sibling raised has its
        outcome on its effect record, which planning's entry for it is then made from. A
        plan store that cannot be read leaves them unknown, as they are.
        """
        try:
            recorded = await self._work_plans().activation_effects([working.activation_id])
        except Exception as exc:  # the round's own error is the one the stage ends on
            if is_defect(exc):
                log_defect(
                    "phase_effects_unread", exc, stage="acting", activation_id=working.activation_id
                )
            else:
                _log.warning("phase_effects_unread", stage="acting", reason="store_failed")
            return
        round_id = latest.planned.round.id
        latest.finished = {
            one.id: (one.outcome, one.reason)
            for one in recorded
            if one.round == round_id and one.is_call and one.outcome is not None
        }

    async def _answered_first(
        self,
        given: PhasePass,
        working: PhaseWorking,
        latest: _Round,
        answering: _Answering,
    ) -> tuple[ActedRound | BaseException, BaseException | None]:
        """Run a round's answers first and alone, then the rest only where they settled.

        ADR-0352 §4:1-§4:3: each answer call is awaited to its end before any other call
        of the round that is not a pure read, or its message, is dispatched. Where every
        answer came to what it asked, a take to a take or a decline to the decline, the
        rest of the round is dispatched as any round's is. Otherwise, a take refused at
        ``held_input_limit``, an offer withdrawn, an answer refused whole or one
        authorizing did not allow, only the round's pure reads run: every other call is
        not done with the reason, the message is not written, and planning runs a round
        again shown what each answer came to (ADR-0315 §2:1), which counts toward the
        round limit. Where the activation was stopped while its answers ran, nothing more
        of the round is dispatched, as the commitment step dispatches nothing of a
        stopped one's round (ADR-0349 §7:14).

        Returns:
            What acting made of the round, and what the message's write raised, each an
            exception where it raised, as the gather of an ordinary round returns them.
        """
        caller = self._caller(given, working)
        answered = await self._calls(given, working, answering.first, caller=caller)
        state = active_state()
        if state is not None and state.stopped:
            # ADR-0295 §2:1, ADR-0349 §7:14: a stop that landed while the answers ran
            # starts nothing new, so nothing more of the round is dispatched, and the pass
            # ends on the stop; what the answers did happened.
            _log.info("phase_round_not_acted", stage="acting", reason="stopped")
            _unsent(latest, _STOPPED_UNSENT)
            return answered, None
        settled = not answering.refused and all(
            one.call.decision.id in (() if caller is None else caller.as_asked)
            for one in answering.first.allowed
        )
        decided = answering.decided
        if settled:
            ran, wrote = await asyncio.gather(
                self._calls(given, working, replace(decided, allowed=answering.rest)),
                self._message(working, latest),
                return_exceptions=True,
            )
            if isinstance(ran, ActedRound):
                ran = _in_round_order(decided, answered, ran)
            return ran, wrote
        _log.info("phase_round_held_back", stage="acting", reason="offer_not_taken")
        latest.not_taken = True
        because = _not_taken(answering, caller)
        _unsent(latest, because)
        reads = tuple(one for one in answering.rest if is_pure_read(one.call.request.tool))
        read = (
            await self._calls(
                given, working, replace(decided, allowed=reads, message=None, call_messages=())
            )
            if reads
            else ActedRound(round_id=decided.round_id)
        )
        ran_ids = {one.call.decision.id for one in reads}
        held = ActedRound(
            round_id=decided.round_id,
            calls=tuple(
                ActedCall(call=one, outcome=ActedOutcome.NOT_DONE, reason=because)
                for one in authorized_round(
                    replace(
                        decided,
                        allowed=tuple(
                            one for one in answering.rest if one.call.decision.id not in ran_ids
                        ),
                    )
                ).calls
            ),
        )
        return _in_round_order(decided, answered, read, held), None

    async def _calls(
        self,
        given: PhasePass,
        working: PhaseWorking,
        decided: RoundAuthorization,
        *,
        caller: MatterCaller | None = None,
    ) -> ActedRound:
        """Run the round's allowed calls; its tidy-ups run on their own, unawaited.

        **The look-ups** (ADR-0307 §6:6) run inside a scope opened around acting, so
        they read under the pass's audience and its owner-only placement. A story's full
        view a story read read, and what an episode look-up read, is held under its call's
        result as the scope closes, from what acting handed back where it raised.

        **The tidy-up exception** (ADR-0307 §7:2, §8:1). A new round waits for every
        call of the last one but a tidy-up, and neither it nor the activation's end
        waits for one. So the round's allowed tidy-ups are split off and handed to
        acting in a task of their own, which this does not await: acting runs them
        through its own-records seam and awaits each to its end (ADR-0306 §3:3), after
        the activation has ended if need be. What came of one is written to the story's
        version log, never to the episode (§7:1), so no acting decision of it is held.

        **Each other call's outcome is held on the round as acting hands it back**, so
        a call that finished keeps what came of it on its entry where a sibling raised
        or the round was cancelled (ADR-0356 §8:6).
        """
        tidies = tuple(
            one
            for one in decided.allowed
            if str(one.call.request.tool.capability) == TIDY_STORY_CAPABILITY
        )
        if tidies:
            self._start_tidies(working, decided, tidies)
            # ADR-0356 §8:6: a tidy-up that starts has its entry appended when it starts.
            await self._entries(working)
        started = {one.call.decision.id for one in tidies}
        rest = tuple(one for one in decided.allowed if one.call.decision.id not in started)
        if not rest:
            return ActedRound(round_id=decided.round_id)
        authorized = authorized_round(replace(decided, allowed=rest))
        latest = working.latest
        acted_one = latest.acted_one
        if caller is None:
            caller = self._caller(given, working)
        asker = await self._asker(working, decided)
        with (
            spawning(self._spawner(given, working)),
            asking(asker),
            calling(caller),
            self._tools.holding(working.supplied, working.attributions),
        ):
            if self._look_ups is None:
                acted = await self._acting.act(
                    authorized,
                    held=working.held,
                    home=_running_home(),
                    sight=_running_sight(),
                    on_acted=acted_one,
                    scores=_running_scores(),
                )
                self._peers(working, acted, caller)
                return acted
            with self._look_ups.scope(
                audience=given.supply,
                owner_records=working.owner_records,
                # ADR-0383 §6:6, §7:7: each look-up reads by the work's sight as it then
                # stands, so a join that narrows it in the round narrows the next read.
                sight=work_sight,
                older=working.older,
                # ADR-0368 §8:2: a connections search finds only what the work could use.
                shows=None if working.could_show is None else working.could_show.finds,
                # ADR-0394 §5: what of a matter the posture admits, where the cut decides.
                deciding=self._cut_mode is CutMode.DECIDE,
            ) as scope:
                ran: ActedRound | None = None
                try:
                    ran = await self._acting.act(
                        authorized,
                        held=working.held,
                        home=_running_home(),
                        sight=_running_sight(),
                        on_acted=acted_one,
                        scores=_running_scores(),
                    )
                finally:
                    # Every view a story read read, and every record an episode look-up
                    # read, was obtained, whatever became of the round's other calls
                    # (ADR-0309 §5:10).
                    working.supplied.obtained(
                        _story_records(PlanningStories(stories=tuple(scope.views.values())))
                    )
                    working.supplied.obtained(
                        tuple(record for found in scope.found.values() for record in _read(found))
                    )
                    # ADR-0356 §8:6, ADR-0358 §11:2: where acting raised or was cancelled
                    # before handing back the round, each read a call it handed back as
                    # done read is held under its result all the same, so its entry keeps
                    # what it showed.
                    calls = tuple(latest.handed.values()) if ran is None else ran.calls
                    self._pages(working, calls, scope.views)
                    self._looked(working, calls, scope.found)
        self._peers(working, ran, caller)
        return ran

    def _caller(self, given: PhasePass, working: PhaseWorking) -> MatterCaller | None:
        """Who calls on running work in this round, read from the working set (§4:6)."""
        state = active_state()
        if self._matters is None or state is None:
            return None
        latest = working.latest
        return MatterCaller(
            state=state,
            authority=working.authority,
            owner_records=working.owner_records,
            running=working.running_shown(),
            waiting=frozenset(state.waits_on) if latest.waiting else None,
            supply=given.supply,
            concurrent=frozenset() if working.work is None else working.work.shown.running,
        )

    @staticmethod
    def _peers(working: PhaseWorking, acted: ActedRound, caller: MatterCaller | None) -> None:
        """Hold what each call on running work came back with, by its outcome (§4:11).

        A done call's under its result's id, and a refused stop's naming its absorber
        under its decision's id (§4:9).
        """
        if caller is None or not caller.shown:
            return
        for one in acted.calls:
            shown = caller.shown.get(one.call.call.decision.id)
            if shown is None:
                continue
            key = one.result_id if one.result_id is not None else one.call.call.decision.id
            working.peers[key] = shown

    async def _filled(self, call: ProposedCall) -> ProposedCall:
        """``call`` with the arguments the hub fills; a request's nested call's too (§2:3).

        A ``request_approval`` call is ruled by the call it asks about, which is prepared
        as that call would be made directly, so its hub-owned arguments are the hub's.
        """
        nested = nested_call(call.arguments) if call.name == REQUEST_APPROVAL_CAPABILITY else None
        if nested is None:
            return await self._tools.filled(call)
        capability, arguments = nested
        inner = await self._tools.filled(
            ProposedCall(call_id=call.call_id, name=capability, arguments=arguments)
        )
        held = call.arguments.get(CALL_ARGUMENT)
        shaped = dict(held) if isinstance(held, Mapping) else {}
        shaped[ARGUMENTS_KEY] = dict(inner.arguments)
        return ProposedCall(
            call_id=call.call_id,
            name=call.name,
            arguments={**call.arguments, CALL_ARGUMENT: shaped},
        )

    def _cards(self, decision_id: str) -> RecordedDelivery | None:
        """What a ``request_approval`` call's card sent, where and how (ADR-0361 §4:3)."""
        calls = self._approval_calls
        return None if calls is None else calls.card_delivery(decision_id)

    async def _asker(
        self, working: PhaseWorking, decided: RoundAuthorization
    ) -> ApprovalAsker | None:
        """Who calls ``request_approval`` in this round, and what each asks (ADR-0361 §2).

        ``None`` where the Approvals channel is not wired or the activation is no
        person's (§2:5). A pin's or an unpin's call carries its memory's wording, read
        live here for the round that asks (:meth:`_requests_worded`).
        """
        if self._approval_calls is None:
            return None
        state = active_state()
        # ADR-0368 §9:5, ADR-0361 §2:5: only a person's work asks for a yes.
        person = None if state is None else persons_work(state.work_facts, state.held_senders)
        if person is None:
            return None
        requested = {
            str(one.call.decision.id): one.requested
            for one in decided.allowed
            if one.requested is not None
            and str(one.call.request.tool.capability) == REQUEST_APPROVAL_CAPABILITY
        }
        return ApprovalAsker(
            person=person,
            activation_id=working.activation_id,
            round_id=decided.round_id,
            requested=await self._requests_worded(working, requested),
            # ADR-0441 §3:4, §7:1: each request raised to the addressees the check found.
            addressees={
                str(one.call.decision.id): one.addressees
                for one in decided.allowed
                if one.requested is not None
            },
            read_outside=decided.read_outside_content,
            # ADR-0396 §5:3: each card the check of a send holds off the line.
            off_the_line=frozenset(
                str(one.call.decision.id) for one in decided.allowed if one.off_the_line
            ),
        )

    async def _requests_worded(
        self, working: PhaseWorking, requested: Mapping[str, RequestedCall]
    ) -> dict[str, RequestedCall]:
        """Each requested call, a pin's or an unpin's with its memory's wording recorded.

        ADR-0338 §8:6, ADR-0361 §2:11: the card's exact line shows, in place of the
        memory's label, its wording as the store holds it when the asking round is
        recorded, read live here as a question's is (:meth:`_worded`). Only a memory the
        live read returns current is worded so (ADR-0342 §5:1), and only one resting on
        no outside content, since the wording reaches planning with the ticket and the
        approval's input, and planning never reads raw outside content (ADR-0307 §9:2).
        Any other, or one that cannot be read, leaves the call with no wording, and its
        request is not written.
        A wording read is among what the activation obtained (ADR-0309 §5:10).
        """
        named: dict[str, str] = {}
        for decision_id, call in requested.items():
            argument = worded_argument(str(call.tool.capability))
            memory_id = None if argument is None else call.values.get(argument)
            if isinstance(memory_id, str):
                named[decision_id] = memory_id
        if not named:
            return dict(requested)
        held: Mapping[str, MemoryRecord]
        try:
            held = await self._work_memory().get_many(sorted(set(named.values())))
        except MemoryStoreError:
            _log.warning("approval_wording_unread", stage="acting", reason="memory_fault")
            held = {}
        worded = dict(requested)
        for decision_id, memory_id in named.items():
            record = held.get(memory_id)
            if (
                not isinstance(record, Memory)
                or record.status is not MemoryStatus.CURRENT
                or record.rests_on_outside_content
            ):
                continue
            working.supplied.obtained((record,))
            worded[decision_id] = requested[decision_id].model_copy(
                update={"wording": record.content}
            )
        return worded

    @staticmethod
    def _spawner(given: PhasePass, working: PhaseWorking) -> Spawner | None:
        """Who calls the Task Scheduler in this round, read from the working set (§3:4)."""
        scheduling = working.scheduling
        if scheduling is None:
            return None
        state = active_state()
        standing = None if state is None else state.standing
        task = scheduling.task
        # ADR-0368 §6:4, ADR-0418 §5:3: what a task it spawns records of who set it, carried
        # from the work's requesters and inputs and decided nowhere here.
        found = None if state is None else state.requesters
        return Spawner(
            activation_id=working.activation_id,
            person=scheduling.person,
            authority=working.authority,
            # ADR-0418 §5:3, §5:5: a task it spawns stores the work's requesters.
            requesters=(UNKNOWN,) if found is None else found,
            connection=None
            if state is None
            else met_connection(state.trigger, state.joined, task=task),
            set_in=scheduling.set_in,
            places=tuple(one.place for one in scheduling.places),
            carried=() if task is None else tuple(place_of(one) for one in task.places),
            read_outside_content=working.read_outside_content,
            supply=given.supply,
            sees_running=standing is not None and standing.author is not None,
            keeps_list=scheduling.speaks_by_label,
            shown=tuple(one.id for one in working.labels.labels if one.kind is LabelKind.PLACE),
        )

    @staticmethod
    def _pages(
        working: PhaseWorking, calls: Iterable[ActedCall], views: Mapping[str, PlanningStory]
    ) -> None:
        """Hold each story's full view a done story read read, under its call's result.

        A view resting on outside content, a marked summary or note, an episode resting
        on outside content or a marked moment, sets ``fetched_outside``, counted as the
        story views are (ADR-0300 §10:6, ADR-0306 §4:5) and named by what set it; every
        note it shows is held with its mark, which authorizing reads for its ``N`` label.
        """
        for one in calls:
            view = views.get(one.call.call.decision.id)
            if (
                view is None
                or one.outcome is not ActedOutcome.DONE
                or one.result_id is None
                or str(one.call.call.request.tool.capability) != READ_STORY_CAPABILITY
            ):
                continue
            working.pages[one.result_id] = view
            shown = PlanningStories(stories=(view,))
            working.notes.update((note.note_id, note) for note in _shown_notes(shown))
            working.fetched_resting_on_outside(_stories_outside(shown))

    @staticmethod
    def _looked(
        working: PhaseWorking, calls: Iterable[ActedCall], found: Mapping[str, EpisodeLookedUp]
    ) -> None:
        """Hold what each done episode look-up read, under its call's result (ADR-0358 §6).

        An outside episode, an episode with evidence or a marked note, and a marked
        summary shown set ``fetched_outside``, named by what set it, as the story views'
        do (§6:4, ADR-0306 §4:5).
        """
        for one in calls:
            looked = found.get(one.call.call.decision.id)
            if looked is None or one.outcome is not ActedOutcome.DONE or one.result_id is None:
                continue
            working.looked[one.result_id] = looked
            working.fetched_resting_on_outside(_looked_outside(looked))

    def _start_tidies(
        self,
        working: PhaseWorking,
        decided: RoundAuthorization,
        tidies: tuple[AllowedCall, ...],
    ) -> None:
        """Start the round's tidy-ups as work nobody waits on, unless shutdown has begun.

        A tidy-up not started loses nothing: what it would have taken in stays pending
        on the story for a later run (ADR-0300 §5). The work's home and its sight are
        read here, in the work, and carried into the task they run in, which inherits
        no work's state (ADR-0307 §7:2, ADR-0383 §6:8).
        """
        if self._closing():
            _log.info("phase_tidy_up_not_started", stage="acting", reason="closing")
            return
        self._spawn(
            self._tidy(
                working,
                authorized_round(replace(decided, allowed=tidies)),
                home=_running_home(),
                sight=_running_sight(),
                scores=_running_scores(),
                carried=_running_carried(),
                # ADR-0456 §4:1, read here in the work and carried into the task.
                writes=not work_writes_to_no_story(),
            )
        )

    async def _tidy(  # noqa: PLR0913 — the round, and what of the work its tidy-ups carry
        self,
        working: PhaseWorking,
        tidies: AuthorizedRound,
        *,
        home: RecordHome | None,
        sight: Sight | None,
        scores: Callable[[ToolCall, RecordHome, datetime], Score] | None,
        writes: bool,
        carried: Callable[[], Score] | None = None,
    ) -> None:
        """Run the tidy-ups through acting, logging rather than raising what escapes.

        Nobody awaits this coroutine, so an unexpected error is logged here by its class
        alone, never its message, which could carry a story's words (ADR-0275 §8).
        ``home`` and ``sight`` are the work's, read when the tidy-ups start, since they
        run in a context of their own (ADR-0383 §4:1, §7:7): acting claims their effect
        records by the sight, and each tidy-up call reads the story it names through it
        and makes its tidy-up's sight from it (§6:8, :func:`~ai_assistant.orchestration.
        story_calls.tidy_up_asked_by`). ``scores`` is the work's scoring of the effect
        records they are claimed under, read with them (ADR-0393 §4:3), and ``carried`` how
        its activation's score is read for the summary each writes (ADR-0438 §6:1).
        """
        try:
            with tidy_up_asked_by(sight, carried, writes=writes):
                await self._acting.act(
                    tidies, held=working.held, home=home, sight=sight, scores=scores
                )
        except Exception as exc:
            _log.error("phase_tidy_up_crashed", stage="acting", error=type(exc).__name__)

    async def _message(self, working: PhaseWorking, latest: _Round) -> None:
        """Write the round's messages into their places, where each may go (§3:1).

        The round's own message, then each ``text`` call allowed, in the round's order
        (ADR-0356 §7:7-§7:8), each claimed and written as a message is: its words as the
        wording step renders them (ADR-0357 §4), with no exact line after them (ADR-0361
        §8:5). A ticket's text is its request's words into its request's place, claimed
        with its ticket's spend (ADR-0408 §5:1, §5:8).
        """
        decided = latest.authorization
        if decided is None:
            return
        text = latest.planned.message
        verdict = decided.message
        if (
            verdict is not None
            and verdict.allowed
            and verdict.effect_id is not None
            and text is not None
        ):
            # Whether it was recorded decides whether the activation's last message was
            # delivered (ADR-0317 §3:4).
            latest.written = await self._write(
                working,
                text,
                effect_id=verdict.effect_id,
                round_id=latest.planned.round.id,
                place=verdict.place,
            )
        texts = {one.call.call_id: one.call for one in latest.planned.calls}
        for one in decided.call_messages:
            call = texts.get(one.call_id or "")
            if not one.allowed or one.effect_id is None or call is None:
                continue
            ticketed = latest.ticketed.get(call.call_id)
            words = _call_words(call) if ticketed is None else ticketed.text
            if words is None:  # pragma: no cover — checked before
                continue
            try:
                latest.sent[call.call_id] = await self._sent(
                    working,
                    words,
                    effect_id=one.effect_id,
                    round_id=latest.planned.round.id,
                    place=one.place,
                    ticketed=ticketed,
                )
            except _SendRaisedError as raised:
                # The writer raised: whether it wrote is not known, and the stage ends
                # on the writer's own error, as on the round's own message.
                latest.sent[call.call_id] = raised.sent
                cause = raised.__context__
                raise cause if cause is not None else raised from None

    async def _digest(self, given: PhasePass) -> None:
        """Digest each result acting holds as it is held, until acting has ended (§3:3)."""
        working = _working(given)
        latest = working.latest
        step = working.step(self._now(), self._wait(given))
        async with asyncio.TaskGroup() as group:
            while (held := await step.held.get()) is not None:
                question = latest.looking_for.get(held.decision_id)
                if question is None:
                    # No question to answer, so nothing can be read for planning: it
                    # is told it could not read the result (ADR-0308 §4:13).
                    _log.info("digest_failed", stage="digesting", reason="no_question")
                    # Code's notice alone, built from no record (ADR-0394 §2:1).
                    working.evidence.append(
                        DigestedEvidence(
                            result_id=held.result_id, answered=False, built_from=BuiltFrom(())
                        )
                    )
                    continue
                group.create_task(
                    self._digested(working, held, question, step.deadline, given.supply)
                )

    async def _digested(
        self,
        working: PhaseWorking,
        held: HeldResult,
        question: str,
        deadline: datetime,
        audience: TurnSupply,
    ) -> None:
        """Digest one held result against ``question``, as it was held (ADR-0308 §6:1-§6:3).

        A result held as it arrived is read as it arrived. One held by the ids of its
        outside records, a memory search's, is fetched by id inside the digest's
        deadline, the audience predicate applied again (ADR-0282 §2:4-§2:8); where none
        comes back to read, nothing is recorded and planning is told it could not read
        the result.
        """
        # ADR-0394 §3:1: what the digest's model is shown is kept as each call is made, and
        # counted once the digest ends, whatever it comes to, cancelled included.
        shown = _DigestShown(active_state(), held.result_id)
        try:
            digested = await self._digest_held(working, held, question, deadline, audience, shown)
        finally:
            shown.counted(counting=self._cut_mode is CutMode.COUNT)
        if digested is None:
            # Planning is shown code's notice alone, built from no record (ADR-0394 §2:1);
            # what the digest's own model was handed is its run's, counted as it ran.
            working.evidence.append(
                DigestedEvidence(
                    result_id=held.result_id,
                    answered=False,
                    question=question,
                    built_from=BuiltFrom(()),
                )
            )
            return
        working.digests.append(digested.digest)
        working.evidence.append(digested_evidence(digested, working.labels.labels))

    async def _digest_held(  # noqa: PLR0913 — the working set, the result, its question, the deadline, the audience and where what it shows goes
        self,
        working: PhaseWorking,
        held: HeldResult,
        question: str,
        deadline: datetime,
        audience: TurnSupply,
        shown: _DigestShown,
    ) -> Digested | None:
        """The digest of ``held``: as it arrived, or its outside records fetched by id.

        Where the mode decides, its model is handed only what the work's run keeps
        (ADR-0394 §2:4): a fetch's result is kept back only by a work with no sender's
        floor. Where all of it is, nothing is recorded and planning is told it could not
        read the result, as where no record came back.
        """
        records = held.records
        # As the work's state stands when the digest begins: a later join only narrows the
        # cut, below which no more is then kept back.
        kept = keeping(active_state(), self._cut_mode, say_check=self.say_check_mode)
        if records is None:
            return await self._digesting.digest_result(
                held,
                question=question,
                labels=working.labels,
                deadline=deadline,
                attribution=working.attribution(held),
                # Reading 5: what the result's tool is places its people.
                capability=working.result_capability(held.result_id),
                handed_to=shown.told,
                keeping=kept,
            )

        async def fetch() -> tuple[Memory, ...]:
            fetched = await fetch_held(
                self._work_memory(),
                episode_ids=None,
                recalled_ids=records,
                audience=audience,
            )
            working.search_fetches.append(fetched)
            working.supplied.obtained(fetched.recalled)
            _log.info(
                "stage_fetch",
                stage="digesting",
                fetched=len(fetched.fetched),
                missing=len(fetched.missing),
            )
            return tuple(one for one in fetched.recalled if isinstance(one, Memory))

        return await self._digesting.digest_records(
            fetch,
            result_id=held.result_id,
            question=question,
            labels=working.labels,
            deadline=deadline,
            handed_to=shown.told,
            keeping=kept,
        )

    @staticmethod
    def _fitted(target: PlaceTarget, text: str) -> Fitted:
        """``text`` as the place would write it: within its bounds, its writer's to say.

        Raises:
            OversizedValueError: If the writer finds no non-blank prefix that fits.
        """
        return target.writer.fitted(text)

    def _target(self, working: PhaseWorking, place: str | None = None) -> PlaceTarget | None:
        """The place the activation's messages go into, and its writer, or ``None``.

        For an activation the Task Scheduler started, the place on its list ``place``
        names, or ``None`` where it names none on the list (ADR-0350 §6:7). For any other,
        a place an input it took by a take came from, where ``place`` names one on its
        list (ADR-0361 §7:3). Otherwise the working set's own target, as the Telegram
        line's chat; its conversation, through this path's chat writer; and ``None``
        where the place takes no message, an event's (ADR-0307 §3:8).
        """
        scheduling = working.scheduling
        if scheduling is not None and scheduling.speaks_by_label:
            return None if place is None else scheduling.targets.get(place)
        own: PlaceTarget | None = working.target
        if own is None and working.conversation_id is not None:
            own = PlaceTarget(
                channel=conversation_channel(working.conversation_id),
                writer=_ConversationWriter(self._writer, working.conversation_id),
            )
        own_place = None if own is None else own.place
        if place is not None and place in _taken_places(active_state(), own_place):
            # ADR-0361 §7:3: a place an input taken by a take came from, on its list; one
            # gone since goes nowhere, never into another place.
            return None if scheduling is None else scheduling.targets.get(place)
        if place is not None and place != own_place:
            # ADR-0364 §9:3: any connection the work was shown that takes a text message.
            # A conversation the work was shown outside the hub's recent ones, such as one
            # `search_connections` found, is written as its own is; whether it is still
            # there is its writer's to say when the message is delivered.
            listed = working.connection_targets.get(place)
            if listed is not None:
                return listed
            channel = place_channel(place)
            if channel is None or channel != conversation_channel(channel.instance_id):
                return None
            return PlaceTarget(
                channel=channel, writer=_ConversationWriter(self._writer, channel.instance_id)
            )
        return own

    # --- the place ---

    async def _write(  # noqa: PLR0913 — ADR-0395 §3 adds whether the code ships the text
        self,
        working: PhaseWorking,
        text: str,
        *,
        effect_id: str,
        round_id: str | None,
        place: str | None = None,
        shipped: bool = False,
    ) -> bool:
        """Claim, write and finish one message into the input's place (ADR-0306 §5:3-§5:5).

        The place's writer says what came of it (:class:`Delivery`): done at a position,
        not done with why, or unknown. Whatever of it the place now holds is what the
        episode records the activation sent, a message cut short between parts
        included, whatever becomes of the record's finish (ADR-0284 §4:1). ``shipped``
        says the text is one the code ships, as :attr:`Fitted.shipped` reads it.

        Returns:
            Whether the medium recorded it whole.
        """
        wrote = await self._written(
            working, text, effect_id=effect_id, round_id=round_id, place=place, shipped=shipped
        )
        return isinstance(wrote, tuple) and wrote[0].outcome is ToolOutcome.SUCCEEDED

    async def _sent(  # noqa: PLR0913 — the words, their record, their place, and the ticket they run under
        self,
        working: PhaseWorking,
        words: str,
        *,
        effect_id: str,
        round_id: str,
        place: str | None,
        ticketed: _TicketText | None = None,
    ) -> _Sent:
        """Write one ``text`` call's words, and say what came of it (ADR-0356 §7:8, §8:4).

        Claimed, written and finished as any message is (:meth:`_written`): its entry
        holds the words the place took, or tried to, where they went and how. A call
        whose write never reached the place sent nothing, and holds no delivery. A
        ticket's text whose claim the ticket refused sent nothing either, and comes back
        as a ticket's call so refused does (ADR-0408 §5:8, ADR-0361 §5:5).
        """
        attempted: list[_Attempt] = []
        try:
            wrote = await self._written(
                working,
                words,
                effect_id=effect_id,
                round_id=round_id,
                place=place,
                attempted=attempted,
                ticketed=ticketed,
            )
        except Exception:
            # ADR-0356 §8:4: where the send was attempted, what it tried to send and where
            # are kept, its status unknown; the stage ends on the error, as on the round's
            # own message.
            raise _SendRaisedError(_raised_send(attempted)) from None
        if wrote is None:
            return _Sent(CallOutcomeKind.NOT_DONE, reason=_GONE)
        if isinstance(wrote, str):
            return _Sent(CallOutcomeKind.REFUSED, reason=wrote)
        delivered, fitted, channel = wrote
        return _sent_of(delivered, fitted, channel)

    async def _written(  # noqa: PLR0913 — the message, its record, its place, who is told it was tried, and its ticket
        self,
        working: PhaseWorking,
        text: str,
        *,
        effect_id: str,
        round_id: str | None,
        place: str | None = None,
        attempted: list[_Attempt] | None = None,
        shipped: bool = False,
        ticketed: _TicketText | None = None,
    ) -> tuple[Delivery, str, ChannelIdentity] | str | None:
        """Claim, write and finish one message, and say what came of it and where.

        ``attempted``, where given, is told the text and the place's channel just before
        the place's writer is reached, and what the writer said once it returns, so a
        caller whose write or whose record's finish raised knows what was tried and how
        it went. ``ticketed``, for a ticket's text, names the place it goes into, as it
        stood when the round was authorized, whatever the work's list holds (ADR-0408
        §5:3), and its record carries the ticket, claimed with the ticket's spend in one
        step (§5:8, §6:2).

        Returns:
            What the place's writer said, the text it was handed, and the place's
            channel; why nothing was written, where a ticket's claim answered that the
            ticket cannot run; ``None`` where it went nowhere: no place, or a claim the
            stop refused.
        """
        target = self._target(working, place) if ticketed is None else ticketed.target
        if target is None:
            return None
        fitted = replace(
            self._fitted(target, text),
            shipped=shipped,
            audience=None if self._audience is None else self._audience(target.place),
            said=None if ticketed is None else ticketed.said,
            on_a_yes=ticketed is not None,
        )
        home = _work_home()
        if not home_may_be_written(home):
            # ADR-0383 §2:3, ADR-0386 §6: the claim refuses this home before anything is
            # written, so it is known that nothing was claimed or sent: not done, never
            # unknown, and the place's writer is not reached.
            return _unwritten(fitted, target.channel, attempted)
        claimed_at = self._now()
        effect = ActivationEffect(
            id=effect_id,
            activation_id=working.activation_id,
            # ADR-0417 §6's plans row: the work's score when the message is claimed, its
            # mark's reach once that is kept and its home's people's while not, and the
            # hub's stamp; the home is derived from it. A ticket's text's record among them,
            # taking the activation's score in as every effect record does (ADR-0438 §3:1,
            # §4:2's note).
            score=with_hubs_stamp(_work_written().at(_work_score_at(home, claimed_at))),
            round=round_id,
            place=target.place,
            claimed_at=claimed_at,
            # ADR-0408 §5:8, §6:1: a ticket's text's record names the request it spends.
            ticket=None if ticketed is None else ticketed.ticket,
            # ADR-0420 §6:12: the words it is to send, as the place's writer is handed
            # them, which a line chat's window shows the line from.
            text=fitted.text,
        )
        if not score_may_be_stored(effect.score):
            # ADR-0417 §10:2: the claim refuses this score before anything is written, as
            # it refused the work's home: not done, never unknown.
            return _unwritten(fitted, target.channel, attempted)
        # ADR-0383 §7:4, §7:5: the message's record is the work's own, written through the
        # plan store bound to its sight.
        plans = self._work_plans()
        try:
            unclaimed = await _claimed(plans, effect)
        except ClaimStopped:
            _log.info("phase_message_unwritten", stage="acting", reason="stopped")
            return None
        if unclaimed is not None:
            return unclaimed
        attempt = _Attempt(words=fitted.text, went=target.channel)
        if attempted is not None:
            attempted.append(attempt)
        try:
            delivered = await target.writer.deliver(fitted, effect_id=effect_id)
        except Exception:
            # Whatever the writer raised, whether it wrote is not known; the record is
            # finished so, and the stage ends on the error.
            await plans.finish_activation_effect(effect_id, ToolOutcome.INDETERMINATE)
            raise
        attempt.delivery = delivered
        if delivered.written is not None:
            working.messages.append(delivered.written)
        await plans.finish_activation_effect(
            effect_id,
            delivered.outcome,
            reason=delivered.reason,
            position=delivered.position,
        )
        return delivered, fitted.text, target.channel

    async def _couldnt_finish(
        self, working: PhaseWorking, state: ActivationState | None = None
    ) -> None:
        """Write the fixed *couldn't finish* message, listing the effects that happened.

        Written only where ADR-0317 §3:2-§3:4 name a case, which :meth:`run` and
        :meth:`unbegun` decide. The effects are read from the activation's durable
        effect records, each call done whose record says so, so a call that finished is
        listed whatever became of the step it ran in (ADR-0317 §3:1). Claimed under a
        record naming no round (ADR-0307 §10). It never raises but for a cancellation:
        a pass that failed is already ending on its own error. Where the place takes no
        message, an event's, nothing is written and nothing read (ADR-0307 §3:8,
        ADR-0309 §5:6).
        """
        scheduling = working.scheduling
        places: tuple[str | None, ...]
        if scheduling is not None and scheduling.speaks_by_label:
            # ADR-0350 §6:7: into each suggested place on the list, or nowhere.
            places = tuple(one.place for one in scheduling.places if one.suggested)
        else:
            places = (None,) if self._target(working) is not None else ()
        if not places:
            return
        # ADR-0412 §5:4: it passes the check of a send as any message does, so a place whose
        # audience the work's privacy does not cover is not written into, and nothing is
        # written in its stead.
        target = self._target(working)
        default = None if target is None else target.place
        held = {
            one
            for one in places
            if (where := default if one is None else one) is not None
            and not self._covers(state, where)
        }
        if held:
            _log.info("couldnt_finish_held", stage="end", reason="beyond_the_mark")
            places = tuple(one for one in places if one not in held)
        if not places:
            return
        effects = await self._effects(working)
        text = couldnt_finish_text(effects)
        for place in places:
            await self._couldnt_finish_into(working, text, place)

    async def _couldnt_finish_into(
        self, working: PhaseWorking, text: str, place: str | None
    ) -> None:
        """Write the fixed *couldn't finish* message into one place, never raising."""
        try:
            # ADR-0395 §3: the fixed text and the effects it lists, by capability and
            # outcome, are text the code ships and values it sets: written by hub code
            # inside the activation, it takes the activation's score and the hub's stamp
            # (ADR-0417 §6's row, :attr:`Fitted.shipped`).
            await self._write(
                working,
                text,
                effect_id=self._new_effect_id(),
                round_id=None,
                place=place,
                shipped=True,
            )
        except Exception as exc:  # the pass is ending on its own error, or on the round limit
            if is_defect(exc):
                log_defect(
                    "phase_message_unwritten",
                    exc,
                    stage="end",
                    activation_id=working.activation_id,
                )
            else:
                _log.warning("phase_message_unwritten", stage="end", reason="couldnt_finish_failed")

    async def _effects(self, working: PhaseWorking) -> tuple[str, ...]:
        """The calls that happened, and those whose outcome is unknown, as listed.

        Read from the durable effect records; where they cannot be read, from what
        acting decided on this pass, which is what is known (ADR-0317 §3:1). An unknown
        outcome is listed as unknown, never as done (ADR-0307 §3:4-§3:5, ADR-0306 §5).
        """
        try:
            recorded = await self._work_plans().activation_effects([working.activation_id])
        except Exception as exc:  # the store is down: list what this pass's working set knows
            if is_defect(exc):
                log_defect(
                    "phase_effects_unread", exc, stage="end", activation_id=working.activation_id
                )
            else:
                _log.warning("phase_effects_unread", stage="end", reason="store_failed")
            return tuple(
                _listed(one.call.call.request.tool.capability, _ACTED_OUTCOMES[one.outcome])
                for each in working.acted_rounds()
                for one in each.calls
                if one.outcome in _ACTED_OUTCOMES
                and one.call.call.request.tool.effect is not CapabilityEffect.NONE
            )
        return tuple(
            _listed(one.capability, one.outcome)
            for one in recorded
            if one.capability is not None
            and one.outcome in {ToolOutcome.SUCCEEDED, ToolOutcome.INDETERMINATE}
        )


class _RecallDigestFailedError(ToleratedStageError):
    """Recall's digest failed: carried on its stage's tolerated ``failed`` result.

    Never re-raised while the pass's deadline holds; the digest is recorded with no
    evidence and planning is told it could not read recall's outside records
    (ADR-0308 §4:12-§4:13).
    """
