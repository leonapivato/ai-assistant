"""Each block's people, a work's cut, and the count of what the cut would keep back.

ADR-0394's reading side, as far as its first pass (§10's second item, its first part): no
Protocol, no model, and no ``core`` change (§9). Everything here is orchestration's.

**A block's people** (§2:1) are decided in one place, :func:`people_of`, from the source a
block is rendered from: for a stored record, its score; for a work's input, the audience
labels recorded on it (ADR-0393 §5:1, §5:2), which a message the input brought with it, a
channel's supplied context or a quoted message, shares, since it is that input; for a
message shown from a place's window, the label recorded on it as its score, or for a
line's message built from an episode, the label its input recorded or the episode's
score; for a view code builds from records, the meet of theirs; for another work's entry,
the meet of what the entry is built from, its inputs' labels and its episode's score as it
stands (the coordinator's reading 3); and for outside text, a record a tool or a reader
minted, which no store holds, and the marker code leaves of a deleted message, anyone.
For an offer shown to the work it was made to, and for the view an answer to it comes
back with, the entry is the one read when the offer was made, in the step that fixed the
meaning both show: neither shows anything of the offering work newer than that step, so
what the work read afterwards is not charged to the answering one, and a work that has
ended since is not shown unread (``Offer.entry``, the coordinator's ruling on #4126).
A block's **kind** (:class:`BlockKind`) is the kind of record its count names.

Each stage that renders for a model lists its run's blocks in a :class:`BlockList`, record
by record, from what the run is handed, before it renders: the understanding stage's is
:func:`~ai_assistant.orchestration.understanding.understanding_blocks`. This module is no
phase module's and imports none, so every phase may list its blocks here (ADR-0309 §2:3).

**The cut** (§4:1) is taken once a work's first pass's understanding is recorded
(:func:`take_cut`). On the audience's side it is the work's floor, its starting privacy,
and no story link narrows it (ADR-0412 §3:3); its links are read for its say and level
alone. It is kept on the activation's state, which meets it with each later join's label.
Every run, the first pass's included, is bounded by it or by the floor (:func:`keeping`,
ADR-0412 §3:2), and a work re-runs on the voices' ground and understanding's ask alone
(§3:4, §4:3, :func:`ask_answers`).

**The mark** (§3:1 to §3:3) is kept on the activation's state from each run's blocks:
a run's **shown** is the meet of its blocks' people (:attr:`RunBlocks.shown`), and the
mark is the work's floor, which each join meets with its input's label, met with the
shown of every run that counts. An understanding run's blocks are kept as its model is
handed them (:func:`handed_understanding`), a planning round's as it returns, before its
calls are authorized (:func:`counted_round`). Nothing here writes a shown or a mark.

**A block's say and level** (ADR-0395 §5:3) are decided beside its people, by
:func:`said_of` from the same source, and kept on the block; the activation's state folds
them over the runs that count for it (ADR-0395 §5:1), a digest's not among them
(:attr:`RunBlocks.counts_for_said`), as its mark meets every run's people.

**The voices' ground** (ADR-0398 §4, ADR-0407 §9:1 as ADR-0409 §2 has it) is taken with
the cut, in the same reads: each linked episode's say and level (:attr:`TakenCut.linked`),
which the activation's state takes with its own inputs' and its sureness as they stand, all
in one call to the one fold
(:attr:`~ai_assistant.orchestration.activation_state.ActivationState.cut_said`). A block is
below the cut on its **people limb** where its say names a person or holds a stranger the
cut's does not (:func:`say_below`), and on its **strength limb** where it names a person at
a strength below the cut's level (:func:`strength_below`, ADR-0409 §2:4): a block naming no
person, carrying no voice or whose level lowers nothing is below no strength, and nothing
is below a cut whose level is not a strength (§2:3). Where the cut's voices hold anyone's
voice, the lowest, nothing is below it on either limb, and nothing re-runs on that ground
(:func:`holds_anyones_voice`, ADR-0406 §2:1 to §2:3): a work sheds only what would lower
it. ADR-0398 adds no mode: the ground
decides where this mode and ADR-0397 §7:1's both decide (§6:1), which code reads once, as
the cut is taken, from this mode and the work's one reading of the check's
(:attr:`TakenCut.grounds_decide`). There the re-run is owed on any ground
(:meth:`TakenCut.below_on`), once whichever apply, and writes one event naming them
(:func:`grounds_reran`, ADR-0398 §4:7); and every run after the cut keeps back a block
below it on any (:class:`Keeping`). In every other build the voices' ground counts, and
decides nothing (§6:2): code writes two events of it (:func:`grounds_cut_counted`,
:func:`grounds_run_counted`), and only there (§6:3, ADR-0409 §7).

**The mode** (:class:`CutMode`, §6:1) is one value of orchestration's, beside
``SightMode``, ADR-0393 §7:1's mode and ADR-0396 §9:1's ``SendCheckMode`` and apart from
each, fixed at construction by the composition root and read from no setting or running
act. While it counts (§6:2), every stage puts in front of a work what it puts today, and
code writes §6:3's two events (:func:`cut_counted`, :func:`run_counted`), in codes and
numbers alone (§6:4).

**A work with a sender** for §2:2 and §2:4 is read in one place, :func:`has_a_sender`,
by this mode and ADR-0397 §7:1's together: from that check's switch, in a build in which
this mode decides too, a task's work whose author in advance is a person is one, as
ADR-0398 §5:1 has it; in every other build a work whose inputs hold no sender has none.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.core.errors import MemoryStoreError, StoryStoreError
from ai_assistant.core.types import (
    MAX_STORY_PAGE,
    UNKNOWN,
    CapabilityResult,
    DeletedMessage,
    EpisodicMemory,
    JoinedInput,
    Memory,
    PeopleSet,
    Profile,
    RecordedChannelTrigger,
    Say,
    Score,
    SemanticMemory,
    Stamp,
    StoryMemberKind,
    StoryNote,
    Sureness,
    TranscriptMessage,
    Viewers,
    converted_score,
    labels_floor,
    people_meet,
    score_of,
    scores_together,
)
from ai_assistant.orchestration.approvals import Ticket
from ai_assistant.orchestration.matters import InProgressEntry
from ai_assistant.orchestration.read_allowance import reads_until
from ai_assistant.orchestration.said import (
    NOTHING,
    UNREAD,
    UNRULED,
    Recorded,
    Said,
    SaidKind,
    level_kind,
    said_counted,
    said_together,
    say_kind,
)
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.orchestration.stories import episode_address
from ai_assistant.orchestration.story_links import ShortView
from ai_assistant.orchestration.story_privacy import activation_of
from ai_assistant.orchestration.work_facts import carries_in_advance, persons_work

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence

    from ai_assistant.core.protocols import MemoryStore, StoryStore
    from ai_assistant.core.types import (
        ActivationUnderstanding,
        LevelField,
        SayField,
        Sight,
        StoryMember,
    )
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.bound_stores import Bound

__all__ = [
    "CUT_COUNTED",
    "GROUNDS_CUT_COUNTED",
    "GROUNDS_RERAN",
    "GROUNDS_RUN_COUNTED",
    "RAW_RESULT_CLASS",
    "RAW_RESULT_DECLARES",
    "RUN_COUNTED",
    "RUN_DECIDED",
    "SAID_KINDS",
    "Block",
    "BlockKind",
    "BlockList",
    "BlockSource",
    "BuiltFrom",
    "ChosenBy",
    "CutMode",
    "Findings",
    "HeldSource",
    "Keeping",
    "PeopleKind",
    "RawResult",
    "RerunGround",
    "ResultClass",
    "RunBlocks",
    "TakenCut",
    "ask_answers",
    "below",
    "converted_contribution",
    "counted_digest",
    "counted_round",
    "counted_run",
    "cut_counted",
    "entry_built_from",
    "fetch_kept_back",
    "findings_said",
    "grounds_cut_counted",
    "grounds_reran",
    "grounds_run_counted",
    "handed_digest",
    "handed_round",
    "handed_understanding",
    "has_a_sender",
    "holds_anyones_voice",
    "keeping",
    "kept_back",
    "kept_back_on_say",
    "kept_back_on_strength",
    "people_kind",
    "people_of",
    "run_counted",
    "run_decided",
    "said_frozen",
    "said_of",
    "say_below",
    "score_of_block",
    "shown_chosen_by",
    "strength_below",
    "take_cut",
]

_log = structlog.get_logger(__name__)

#: §6:3's event when code takes a work's cut, while the mode counts.
CUT_COUNTED: Final = "reading_cut_counted"
#: §6:3's event at each later run, and at a first run of a work with no sender (§2:2).
RUN_COUNTED: Final = "reading_run_counted"

#: The event a run writes where the mode decides: how many blocks its cut kept back from
#: it, by kind (ADR-0394 §2:3), in codes and numbers alone (§6:4).
RUN_DECIDED: Final = "reading_run_decided"

#: ADR-0398 §6:3's event when code takes a work's cut: its say and level, and how many
#: blocks of its first pass were below it on each limb of the voices' ground, by kind
#: (ADR-0409 §7:1).
GROUNDS_CUT_COUNTED: Final = "reading_grounds_cut_counted"
#: ADR-0398 §6:3's event at each later run: how many of its blocks each limb would have
#: kept from it, by kind.
GROUNDS_RUN_COUNTED: Final = "reading_grounds_run_counted"
#: The coordinator's ruling R2 on ADR-0398 §4:7, where the voices' ground decides: one
#: event when a work re-runs, naming the grounds on which it did, in codes alone.
GROUNDS_RERAN: Final = "reading_grounds_reran"

#: What a keeping decides by once a work looks narrower: its sight alone (ADR-0412 §4:3).
_SIGHT: Final = "sight"

#: How many stories one cut reads, at most, walking its links' story members: a walk
#: that would read more is not read on, and narrows the cut as one that could not be.
STORY_WALK_LIMIT: Final = 256

#: The stages whose runs this build counts.
_UNDERSTANDING: Final = "understanding"
_PLANNING: Final = "planning"
_DIGESTING: Final = "digesting"


class CutMode(StrEnum):
    """Whether ADR-0394's reads decide or only count (§6:1).

    A value the engine's construction fixes, set by the composition root, and read from
    no ``Settings`` field and no running act. Closed, **added to and never renamed**.
    """

    COUNT = "count"
    """Every stage puts in front of a work what it puts today; the cut and its blocks are
    counted (§6:2, §6:3)."""
    DECIDE = "decide"
    """§2's bounds decide what is put in front, and ``rerun_due`` answers (§6:5)."""


class RerunGround(StrEnum):
    """A ground on which a block is below a work's cut, as :data:`GROUNDS_RERAN` names it.

    Closed, **added to and never renamed**.
    """

    AUDIENCE = "audience"
    """Its people do not take in the cut's (ADR-0372 §6:4, ADR-0394 §4:3). Retired by
    ADR-0412 §3:4: no work re-runs on it, and no event names it."""
    SAY = "say"
    """Its say names a person, or holds a stranger, the cut's does not (ADR-0398 §4:2)."""
    LEVEL = "level"
    """It names a person at a strength below the cut's level (ADR-0409 §2:1, §2:4)."""
    ASK = "ask"
    """Not a block's ground but understanding's: its first run asked to look narrower, in
    a work where the ask answers (ADR-0412 §4:3, :func:`ask_answers`)."""


class BlockKind(StrEnum):
    """The kind of record a block is, as §6:3's counts name it.

    Closed, **added to and never renamed**: a later build adds the kinds its stages render.
    """

    INPUT = "input"
    """One of the work's own inputs, with everything it brought: never below its cut
    (§2:3)."""
    MESSAGE = "message"
    """A message shown from a place's window."""
    EPISODE = "episode"
    """A stored episode."""
    MEMORY = "memory"
    """A stored memory, or a record a tool or a reader minted, which no store holds."""
    MATTER = "matter"
    """A story's short view: a view code builds from its summary, notes and episodes."""
    WORK = "work"
    """Another work's in-progress entry."""
    PROFILE = "profile"
    """A person's profile, or a field of it."""
    NOTE = "note"
    """A story's note."""
    SUMMARY = "summary"
    """A story's summary, as the version that wrote it is scored."""
    STANDING = "standing"
    """Where a story's matter stands: a view code builds from its episodes and effects."""
    TICKET = "ticket"
    """An approval's outcome a work holds, its request's ticket."""
    SUGGESTION = "suggestion"
    """A pending suggestion about the person the system noticed."""
    RESULT = "result"
    """A call's result as the tool returned it."""
    EVIDENCE = "evidence"
    """A model's digest of records or a result, shown as evidence."""
    TASK = "task"
    """A call's listing of scheduled tasks and works."""


#: The kinds of block no bound store returns (ADR-0449's Words): another work's entry or an
#: offer's view, a call's result as the tool returned it, and a digest's findings. The
#: floor keeping's people limb and its fetch floor stay over these alone (ADR-0449 §5:1),
#: and are removed over every kind a bound store returns, whose records the work's
#: ``covers`` bound already holds to (§5:2, ADR-0457 §7's table): "the list of kinds
#: decides". A ``task`` block is a bound store's in part, and the keeping stays over its
#: live part alone (:attr:`Block.live`, ADR-0457 §7:4).
NO_BOUND_STORE: Final[frozenset[BlockKind]] = frozenset(
    {BlockKind.WORK, BlockKind.RESULT, BlockKind.EVIDENCE}
)


class PeopleKind(StrEnum):
    """A people set's kind, as §6:3's events name a floor and a cut."""

    ANYONE = "anyone"
    OWNER = "owner"
    NO_ONE = "no_one"
    NAMED = "named"
    """Any other named set, which no write of this milestone carries (ADR-0393 §2:3)."""


@dataclass(frozen=True, slots=True)
class Block:
    """One block a run puts in front of its model: its kind of record and its people.

    ``fetched`` marks what a fetch returned, a call's result or its digest (§2:4): the cut
    never keeps it back, and a work with no sender's floor does.

    ``said`` is its say and level (ADR-0395 §5:3), :func:`said_of`'s, and ``lowers`` the
    kind ADR-0395 §6:2's event counts it under where that is not its own kind of record:
    findings, or a source's text shown by no rule (:attr:`said_as`). A block a run is
    handed is listed by :class:`BlockList`, which sets both; one built only to decide
    whether it is kept, as :meth:`Keeping.keeps_source` builds it, carries the defaults
    and is never folded.

    ``score`` is its contribution to the activation's score (ADR-0438 §2:3),
    :func:`score_of_block`'s, set by :class:`BlockList` beside its people and its say. It
    takes no part in a block's equality, which stays its people's, say's and kinds' as
    built. A block built with none, as one built only to decide whether it is kept is,
    contributes the conversion of the people and the say and level it was built with
    (:attr:`contribution`).

    ``live`` is, for a ``task`` block alone, the people of its live part, built from the
    engine's live states: a listing's running entries and a stop's account's running and
    starting activations (ADR-0457 §7:4). The floor keeping tests those people alone for
    such a block, and keeps it back whole where they fail; ``None`` where it has no live
    part. Like ``score``, it takes no part in a block's equality.
    """

    kind: BlockKind
    people: PeopleSet
    fetched: bool = False
    said: Said = NOTHING
    lowers: str | None = None
    score: Score | None = field(default=None, compare=False, repr=False)
    live: PeopleSet | None = field(default=None, compare=False, repr=False)

    @property
    def said_as(self) -> str:
        """The kind ADR-0395 §6:2's event counts the block under: its own, or ``lowers``."""
        return self.kind.value if self.lowers is None else self.lowers

    @property
    def contribution(self) -> Score:
        """What the block contributes to the activation's score (ADR-0438 §2:3).

        Its :attr:`score` where it was listed with one; otherwise ADR-0417 §9's conversion
        of the people and the say and level it holds, as a block rendered from no source
        holding a score contributes (:func:`converted_contribution`).
        """
        return converted_contribution(self.people, self.said) if self.score is None else self.score


type HeldSource = (
    RecordedChannelTrigger
    | JoinedInput
    | EpisodicMemory
    | Memory
    | SemanticMemory
    | TranscriptMessage
    | DeletedMessage
    | StoryNote
    | Profile
    | ShortView
    | InProgressEntry
    | Ticket
    | BuiltFrom
    | Findings
    | RawResult
    | Recorded
)
"""What a block a run is handed is rendered from: :func:`people_of` decides its people and
:func:`said_of` its say and level, each from the same source.

A :class:`~ai_assistant.orchestration.said.Recorded` is a record's people, say and level
as the reader that built the shape it is rendered from recorded them from the record it
read, as a line's window records each message's
(:class:`~ai_assistant.orchestration.understanding.LineMessage`): that reader read the
record, and the record's rule is these functions'. A :class:`BuiltFrom` is a view or a
result code builds from records, each record it is built from as its reader recorded it;
:class:`Findings` a digest's findings, which planning is shown as evidence."""

type BlockSource = HeldSource | PeopleSet
"""What a block is decided from: a held source, or, for a record a stage decides whether
to show and holds as no block, its people alone, as a story's header's score."""


@dataclass(frozen=True, slots=True)
class RawResult:
    """A call's result as the tool it ran returned it, named by that tool's capability.

    Its people are reading 5's, as the coordinator ruled them (2026-11-30), by the
    capability alone: :data:`RAW_RESULT_CLASS`.
    """

    capability: str


class ResultClass(StrEnum):
    """Which of reading 5's limbs a tool's raw result falls under."""

    PERSONS_ACCOUNT = "persons_account"
    """Read through a person's own account, holding their data: its home's people."""
    OUTSIDE = "outside"
    """A provider reached with a hub-wide key, returning public content: anyone."""
    BUILT_FROM_RECORDS = "built_from_records"
    """Built by code from records: their meet, carried by its own block, never raw."""
    OWN_OUTCOME = "own_outcome"
    """Code's own outcome, carrying no record's text: anyone."""


#: Reading 5 for each capability whose result planning may be shown as returned. A
#: capability not here is placed by no ruling, and its result counts as no one's.
RAW_RESULT_CLASS: Final[Mapping[str, ResultClass]] = {
    # Providers reached with a hub-wide key, returning public content (the ruling).
    "search_web": ResultClass.OUTSIDE,
    "read_forecast": ResultClass.OUTSIDE,
    # Through no connection: the booking provider, by the hub's own key.
    "booking_availability": ResultClass.OUTSIDE,
    "book_stay": ResultClass.OUTSIDE,
    # Code's own outcome: the time, a delivery, a card's words, a word saying what was
    # done, a look-up's marker; none carries a record's text.
    "report_current_time": ResultClass.OWN_OUTCOME,
    "send_email": ResultClass.OWN_OUTCOME,
    "send_text": ResultClass.OWN_OUTCOME,
    "request_approval": ResultClass.OWN_OUTCOME,
    "pin_memory": ResultClass.OWN_OUTCOME,
    "unpin_memory": ResultClass.OWN_OUTCOME,
    "set_profile_field": ResultClass.OWN_OUTCOME,
    "note_matter": ResultClass.OWN_OUTCOME,
    "add_to_matter": ResultClass.OWN_OUTCOME,
    "remove_from_matter": ResultClass.OWN_OUTCOME,
    "merge_matters": ResultClass.OWN_OUTCOME,
    "move_to_matter": ResultClass.OWN_OUTCOME,
    "split_matter": ResultClass.OWN_OUTCOME,
    "start_matter": ResultClass.OWN_OUTCOME,
    "tidy_matter": ResultClass.OWN_OUTCOME,
    "group_matters": ResultClass.OWN_OUTCOME,
    # Built by code from records: each shows its records through a block of its own.
    "search_memories": ResultClass.BUILT_FROM_RECORDS,
    "search_episodes": ResultClass.BUILT_FROM_RECORDS,
    "read_episode": ResultClass.BUILT_FROM_RECORDS,
    "read_matter": ResultClass.BUILT_FROM_RECORDS,
    "read_origin_history": ResultClass.BUILT_FROM_RECORDS,
    "search_connections": ResultClass.BUILT_FROM_RECORDS,
    "look_up_activation": ResultClass.BUILT_FROM_RECORDS,
    "stop_work": ResultClass.BUILT_FROM_RECORDS,
    "answer_offer": ResultClass.BUILT_FROM_RECORDS,
    "list_tasks": ResultClass.BUILT_FROM_RECORDS,
    "spawn_task": ResultClass.BUILT_FROM_RECORDS,
    "cancel_task": ResultClass.BUILT_FROM_RECORDS,
    "remember_fact": ResultClass.BUILT_FROM_RECORDS,
    "reread_result": ResultClass.BUILT_FROM_RECORDS,
}

_NO_OUTSIDE: Final = CapabilityResult.NO_OUTSIDE_TEXT
_NO_RESULT: Final = CapabilityResult.NONE
_MAY_CARRY: Final = CapabilityResult.MAY_CARRY_OUTSIDE_TEXT

#: What each capability :data:`RAW_RESULT_CLASS` places declares its result may hold
#: (ADR-0306 §2), copied from its own declaration, which a test holds this table to: the
#: say and level of its result shown raw are read from it (ADR-0395 §5:3). A capability
#: not here has no live declaration, and its result shown raw counts as unread.
RAW_RESULT_DECLARES: Final[Mapping[str, CapabilityResult]] = {
    "search_web": _MAY_CARRY,
    "read_forecast": _MAY_CARRY,
    "booking_availability": _NO_OUTSIDE,
    "book_stay": _NO_OUTSIDE,
    "report_current_time": _NO_OUTSIDE,
    "send_email": _NO_OUTSIDE,
    "send_text": _NO_OUTSIDE,
    "request_approval": _NO_OUTSIDE,
    "pin_memory": _NO_OUTSIDE,
    "unpin_memory": _NO_OUTSIDE,
    "set_profile_field": _NO_OUTSIDE,
    "note_matter": _NO_RESULT,
    "add_to_matter": _NO_RESULT,
    "remove_from_matter": _NO_RESULT,
    "merge_matters": _NO_RESULT,
    "move_to_matter": _NO_RESULT,
    "split_matter": _NO_RESULT,
    "start_matter": _NO_RESULT,
    "tidy_matter": _NO_RESULT,
    "group_matters": _NO_RESULT,
    "search_memories": _MAY_CARRY,
    "search_episodes": _NO_OUTSIDE,
    "read_episode": _NO_OUTSIDE,
    "read_matter": _NO_OUTSIDE,
    "read_origin_history": _NO_OUTSIDE,
    "search_connections": _NO_OUTSIDE,
    "stop_work": _NO_OUTSIDE,
    "answer_offer": _NO_OUTSIDE,
    "list_tasks": _NO_OUTSIDE,
    "spawn_task": _NO_OUTSIDE,
    "cancel_task": _NO_OUTSIDE,
    "reread_result": _MAY_CARRY,
}


def _raw_result_people(capability: str) -> PeopleSet:
    """A raw result's people, reading 5's, by its capability's class (§2:1)."""
    match RAW_RESULT_CLASS.get(capability):
        case ResultClass.OUTSIDE | ResultClass.OWN_OUTCOME:
            return PeopleSet.anyone()
        case ResultClass.PERSONS_ACCOUNT:
            # The owner's account, the one person this milestone admits (ADR-0394 §1:2).
            return PeopleSet.owner()
        case ResultClass.BUILT_FROM_RECORDS | None:
            # Shown raw only where its records were not: never wider than none of them.
            return PeopleSet.no_one()


@dataclass(frozen=True, slots=True)
class BuiltFrom:
    """A view or a result code builds from records, by the people, say and level of each.

    Its people are their meet (ADR-0394 §2:1), and its say and level theirs taken together
    and the lowest (ADR-0395 §5:3): a shape planning is shown, built by the phases from the
    records it is read from, carries each one here, and :func:`people_of` and
    :func:`said_of` alone fold them. Built from nothing, it is anyone's, adds no one and
    lowers nothing.

    Attributes:
        parts: Each record it is built from, as its reader recorded it: a stored record's
            score, say and level; an input's label, say and level; a value code set, as
            adding no one and lowering nothing.
    """

    parts: tuple[Recorded, ...] = ()

    @property
    def people(self) -> tuple[PeopleSet, ...]:
        """The people of each record it is built from."""
        return tuple(one.people for one in self.parts)


def entry_built_from(entry: InProgressEntry) -> BuiltFrom:
    """What another work's in-progress entry is built from, as a view built on it carries.

    Its inputs' labels and its episode's score (the coordinator's reading 3), and its
    inputs' and its episode's say and level (ADR-0395 §5:3), as the entry recorded them.
    """
    return BuiltFrom(
        (
            *(Recorded(people=label, said=NOTHING) for label in entry.labels),
            *(() if entry.score is None else (Recorded(people=entry.score, said=NOTHING),)),
            Recorded(people=PeopleSet.anyone(), said=UNREAD if entry.said is None else entry.said),
        )
    )


@dataclass(frozen=True, slots=True)
class Findings:
    """A digest's findings, as a later run of the work is shown them (ADR-0395 §5:2).

    Its people are those of what the digest read (ADR-0394 §2:1, the coordinator's
    reading 1), and its say and level the voices of the text it was written from, taken
    together (ADR-0407 §4:4, :func:`findings_said`): anyone's where that text is a
    source's, and the records' own where it is the hub's. Set by code from what the digest
    read, never by a model, so no model's summary takes a voice out (ADR-0371 §4:4).

    Attributes:
        built_from: What the digest read.
    """

    built_from: BuiltFrom


def _meet(sets: Iterable[PeopleSet]) -> PeopleSet:
    """The meet of ``sets``: anyone where there are none."""
    met = PeopleSet.anyone()
    for one in sets:
        met = people_meet(met, one)
    return met


def _labelled(labels: Sequence[PeopleSet]) -> PeopleSet:
    """An input's people: the meet of its labels, anyone where it records none.

    An input is never below its work's cut (§2:3), whatever this answers.
    """
    floor = labels_floor(labels)
    return PeopleSet.anyone() if floor is None else floor


def _shown_summary(view: ShortView) -> Recorded | None:
    """What a short view's summary is read from, where it shows one and it was read."""
    return None if not view.lines else view.summary_score


def _entry_score(entry: InProgressEntry) -> tuple[PeopleSet, ...]:
    """An entry's episode's score, where its episode was written."""
    return () if entry.score is None else (entry.score,)


def people_of(source: BlockSource) -> PeopleSet:  # noqa: C901, PLR0911 — one case per kind of source §2:1 names
    """A block's people, decided from the source it is rendered from (§2:1): the one place.

    Args:
        source: The record, input, view or entry the block is rendered from.

    Returns:
        Who may see it.
    """
    match source:
        case RecordedChannelTrigger() | JoinedInput():
            return _labelled(source.labels)
        case SemanticMemory() | DeletedMessage():
            # A minted record, held by no store and so with no home, counts as outside
            # text (the coordinator's ruling, 2026-11-29); a deleted message's marker is
            # code's, carrying none of the message.
            return PeopleSet.anyone()
        case EpisodicMemory() | Memory() | TranscriptMessage() | StoryNote() | Profile():
            return source.placement.reach
        case PeopleSet():
            return source
        case Recorded():
            return source.people
        case Findings():
            return people_of(source.built_from)
        case ShortView():
            return _meet(
                (
                    *(() if (summary := _shown_summary(source)) is None else (summary.people,)),
                    *(people_of(note) for note in source.notes),
                    *(people_of(record) for record in source.episodes),
                )
            )
        case InProgressEntry():
            return _meet((*source.labels, *_entry_score(source)))
        case Ticket():
            # §2:1: an approval's outcome's people are the mark its request records.
            return source.request.mark
        case BuiltFrom():
            return _meet(source.people)
        case RawResult():
            return _raw_result_people(source.capability)


def _raw_result_said(capability: str) -> Said:
    """A raw result's say and level, by what its capability declares (ADR-0395 §5:3).

    The coordinator's ruling of 2026-12-01, under the owner's delegation: a result whose
    capability declares it holds no outside text, or nothing planning reads (ADR-0306 §2),
    is a typed value or a value code sets, adding no one and lowering nothing (§3's row,
    ADR-0371 §3:2); one that may carry outside text, shown raw, is a source's text shown
    by no rule of ADR-0371 §3, a stranger's at none. A result built from records is shown
    raw only where its records were not, and a capability placed by no ruling or with no
    declaration here is no one's: their say and level are not read, and count as unread.
    """
    placed = RAW_RESULT_CLASS.get(capability)
    declared = RAW_RESULT_DECLARES.get(capability)
    if placed is None or placed is ResultClass.BUILT_FROM_RECORDS or declared is None:
        return UNREAD
    if declared is CapabilityResult.MAY_CARRY_OUTSIDE_TEXT:
        return UNRULED
    return NOTHING


def findings_said(built_from: BuiltFrom) -> Said:
    """A digest's findings' say and level: the voices of what it read (ADR-0407 §4:4).

    Every record the digest's model was handed, taken together by the one fold (§5:2),
    each as the digest's reader recorded it (:func:`said_of`): a page or a fetched result
    shown raw is a source's text, anyone's voice (:data:`UNRULED`), or one whose say was
    not read, counted as anyone's (:data:`UNREAD`); a memory record read by recall's
    digest or a look-up's carries its own say and level. Findings recording nothing they
    were written from are text no person is established for, so anyone's, never nothing.

    Args:
        built_from: What the digest read.

    Returns:
        Their say and level.
    """
    if not built_from.parts:
        return UNREAD
    return said_together(one.said for one in built_from.parts)


def said_of(source: HeldSource) -> Said:  # noqa: PLR0911 — one return per kind of source §5:3 names
    """A block's say and level, decided from the source it is rendered from (ADR-0395 §5:3).

    The sibling of :func:`people_of`, and the one place they are decided: for a stored
    record or an input, those recorded on it (§3, §4); for a view or a result code builds
    from records, theirs taken together; for findings, the voices of what the digest read
    (ADR-0407 §4:4, :func:`findings_said`); and for a typed value, a value code sets, text
    the code ships and a source's text shown by no rule, §3's rows.

    Args:
        source: The record, input, view or entry the block is rendered from.

    Returns:
        Its say and level.
    """
    match source:
        case (
            RecordedChannelTrigger()
            | JoinedInput()
            | EpisodicMemory()
            | Memory()
            | TranscriptMessage()
            | StoryNote()
            | Profile()
        ):
            return Said.of(source)
        case SemanticMemory():
            # A fact a tool or a reader minted as an activation's supply, which no store
            # holds and no rule of ADR-0371 §3 lets a model read directly.
            return UNRULED
        case DeletedMessage() | Ticket():
            # A deleted message's marker is code's, and a ticket a value code sets (§3's
            # row for them): neither adds anyone or lowers anything. A tap's outcome
            # counts by the input that brings it, its tapper's (ADR-0402 §3:1).
            return NOTHING
        case Recorded():
            return source.said
        case ShortView():
            return said_together(
                (
                    *(() if (summary := _shown_summary(source)) is None else (summary.said,)),
                    *(Said.of(note) for note in source.notes),
                    *(Said.of(record) for record in source.episodes),
                )
            )
        case InProgressEntry():
            return UNREAD if source.said is None else source.said
        case BuiltFrom():
            return said_together(one.said for one in source.parts)
        case Findings():
            return findings_said(source.built_from)
        case RawResult():
            return _raw_result_said(source.capability)


#: What a block contributes where its people and say convert to no stamp, which no built
#: writer gives a block (a people set naming a group, ADR-0393 §2:3; a level no built
#: field holds, ADR-0417 §2:2): anyone's voice that no one may see, as a block whose
#: score could not be read is no one's (:data:`~ai_assistant.orchestration.said.UNREAD`).
_UNCONVERTED: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.no_one()))


def converted_contribution(people: PeopleSet, said: Said) -> Score:
    """ADR-0417 §9's conversion of a block's people, say and level (ADR-0438 §2:3).

    What a block rendered from no source holding a score contributes to the activation's
    score: its say and level converted with its people as the reach, so a block adding no
    one is a hold of the hub's at its people. Where they convert to no stamp, which no
    built writer gives a block, :data:`_UNCONVERTED`, never wider than the block.

    Args:
        people: The block's people (:func:`people_of`).
        said: Its say and level (:func:`said_of`).

    Returns:
        Its contribution.
    """
    try:
        return converted_score(said.say, said.level, score_of(people, at=None))
    except TypeError, ValueError:
        _log.warning("block_contribution_unconverted", stage="cut")
        return _UNCONVERTED


def score_of_block(source: BlockSource) -> Score:
    """A block's contribution to the activation's score (ADR-0438 §2:3): the one place.

    The sibling of :func:`people_of` and :func:`said_of`, decided from the same source:
    the source's own score where the build reads its people and say from that score, an
    input or a stored record (``RecordedChannelTrigger``, ``JoinedInput``,
    ``EpisodicMemory``, ``Memory``, ``TranscriptMessage``, ``StoryNote``, ``Profile``);
    for every other source, a view, an entry, a ticket, a result, findings, a recorded
    reading, a minted fact or a deleted message's marker, ADR-0417 §9's conversion of the
    people and the say and level the build gives it (:func:`converted_contribution`),
    until a lane gives that source the score its reader read (§2:4). A source that is
    its people alone, as :func:`people_of` takes one, adds no one and lowers nothing: a
    hold of the hub's at those people.

    Args:
        source: The record, input, view or entry the block is rendered from.

    Returns:
        Its contribution.
    """
    match source:
        case (
            RecordedChannelTrigger()
            | JoinedInput()
            | EpisodicMemory()
            | Memory()
            | TranscriptMessage()
            | StoryNote()
            | Profile()
        ):
            return source.score
        case PeopleSet():
            return converted_contribution(source, NOTHING)
        case _:
            return converted_contribution(people_of(source), said_of(source))


def _lowers(source: HeldSource) -> str | None:
    """The kind §6:2's event counts a block under where it is not its kind of record."""
    if isinstance(source, Findings):
        return SaidKind.FINDINGS.value
    if isinstance(source, SemanticMemory) or (
        isinstance(source, RawResult) and _raw_result_said(source.capability) is UNRULED
    ):
        return SaidKind.UNRULED.value
    return None


def below(people: PeopleSet, bound: PeopleSet) -> bool:
    """Whether a block of ``people`` is below ``bound`` (ADR-0372 §6:4).

    It is below where its people do not take in everyone in ``bound``, read through the
    people set's one meet (ADR-0393 §2:2): not below where the meet is ``bound`` itself.
    """
    return people_meet(bound, people) != bound


def _floor_tested(block: Block) -> PeopleSet | None:
    """The people the floor keeping tests ``block`` by, or ``None`` where it tests none.

    A block of a kind no bound store returns (:data:`NO_BOUND_STORE`) by its own people,
    as built (ADR-0449 §5:1); a ``task`` block by its live part's alone (ADR-0457 §7:4);
    and a block of every other kind by none: the work's ``covers`` bound holds what a bound
    store returns, and the people limb and fetch floor are removed over it (ADR-0449 §5:2).
    """
    if block.kind in NO_BOUND_STORE:
        return block.people
    if block.kind is BlockKind.TASK:
        return block.live
    return None


def kept_back(block: Block, bound: PeopleSet) -> bool:
    """Whether the cut ``bound`` would keep ``block`` back.

    Below it, and neither the work's own input (§2:3) nor what a fetch returned, which
    nothing leaves out for being below the cut (§2:4). Tested over a kind no bound store
    returns, and a ``task`` block's live part, alone (:func:`_floor_tested`, ADR-0449 §5,
    ADR-0457 §7:4): a block of any other kind is never kept back by it, nor counted.
    """
    people = _floor_tested(block)
    return (
        block.kind is not BlockKind.INPUT
        and not block.fetched
        and people is not None
        and below(people, bound)
    )


def fetch_kept_back(block: Block, floor: PeopleSet) -> bool:
    """Whether a work with no sender's ``floor`` would keep back what a fetch returned (§2:4).

    Over a kind no bound store returns, and a ``task`` block's live part, alone
    (:func:`_floor_tested`; ADR-0449 §5:1, §5:2; ADR-0457 §7:4).
    """
    people = _floor_tested(block)
    return block.fetched and people is not None and below(people, floor)


def say_below(say: SayField, cut: SayField) -> bool:
    """Whether a block's ``say`` is below the cut's on the say's ground (ADR-0398 §4:2).

    Below where it names a person, or holds a stranger, that the cut's say does not
    (ADR-0391 §8:3). A block that adds no one is below no say; where the cut's say holds
    none, every say is below it.
    """
    if not isinstance(say, Say):
        return False
    if not isinstance(cut, Say):
        return True
    return bool(set(say.people) - set(cut.people)) or (say.stranger and not cut.stranger)


def holds_anyones_voice(said: Said) -> bool:
    """Whether voices ``said`` holds anyone's voice, the lowest (ADR-0406 §2:1).

    Read off its say holding a stranger (``Say.stranger``). Where a cut's voices hold it,
    nothing is below the cut on the voices' ground, on any limb: another person's words,
    the same person's at any strength and more of anyone's each lower nothing (ADR-0407
    §2:3), so nothing is shed and nothing re-runs on that ground. Where they hold none, the
    voices' ground stands as ADR-0409 §2 has it (ADR-0406 §2:2).

    Args:
        said: A cut's say and level, or the own inputs' voices an item is chosen by.

    Returns:
        Whether they hold anyone's voice.
    """
    say = said.say
    return isinstance(say, Say) and say.stranger


def kept_back_on_say(block: Block, cut: SayField) -> bool:
    """Whether the cut's say would keep ``block`` back (ADR-0398 §4:2, §4:6).

    Below it, and neither the work's own input (ADR-0394 §2:3) nor what a fetch returned,
    which stays a fetch (ADR-0394 §2:4), as :func:`kept_back` has the audience's.
    """
    return _below_any_cut(block) and say_below(block.said.say, cut)


def strength_below(said: Said, cut: LevelField) -> bool:
    """Whether a block is below the cut on the voices' ground's strength limb (ADR-0409 §2).

    Read as ADR-0409 §2:4 has it while no writer records a strength per person: below
    where the block names a person and its level is a strength below the cut's level
    ``cut`` (§2:1). Never as ``level_below`` was (§2:3): a block naming no person, anyone's
    voice alone at ``none`` among them, is below no strength, being the people limb's; a
    block carrying no voice, or whose level lowers nothing, is below no strength; and where
    the cut's level is not a strength, as where every text of its own inputs, its sureness
    and its links lowers nothing, nothing is below it on strength.

    Args:
        said: The block's say and level.
        cut: The cut's level as it stands.

    Returns:
        Whether the block is below the cut's strength.
    """
    say = said.say
    level = said.level
    if not isinstance(say, Say) or not say.people:
        return False
    if not isinstance(level, Sureness) or not isinstance(cut, Sureness):
        return False
    return level < cut


def kept_back_on_strength(block: Block, cut: LevelField) -> bool:
    """Whether the cut's level would keep ``block`` back (ADR-0409 §2:1, §2:5).

    Below it on the strength limb (:func:`strength_below`), and neither the work's own
    input nor what a fetch returned, as :func:`kept_back_on_say`.
    """
    return _below_any_cut(block) and strength_below(block.said, cut)


def _below_any_cut(block: Block) -> bool:
    """Whether ``block`` may be below a cut on any ground: no input, and nothing fetched."""
    return block.kind is not BlockKind.INPUT and not block.fetched


def people_kind(people: PeopleSet | None) -> str:
    """A people set's kind, as an event names it, or ``unset`` for none."""
    if people is None:
        return "unset"
    if people.is_anyone:
        return PeopleKind.ANYONE.value
    if people.is_no_one:
        return PeopleKind.NO_ONE.value
    if people == PeopleSet.owner():
        return PeopleKind.OWNER.value
    return PeopleKind.NAMED.value


# --- the blocks of a run --------------------------------------------------------------


class BlockList:
    """The blocks of one run, each record once, in the order a stage meets them.

    A stage that renders for a model adds each record it puts in front of it before it
    renders, under a key naming the record, so a record shown twice is one block; its
    people are :func:`people_of`'s, and its say and level :func:`said_of`'s.
    """

    def __init__(self) -> None:
        """Hold no block yet."""
        self._held: dict[object, Block] = {}

    def add(
        self,
        key: object,
        kind: BlockKind,
        source: HeldSource,
        *,
        fetched: bool = False,
        live: PeopleSet | None = None,
    ) -> None:
        """Hold the block ``source`` is rendered from under ``key``, once.

        A record rendered again under the same key, from a later view of it, stays one
        block whose people are the meet of every view's (§2:1, §3:2): what a run put in
        front of its model is never counted as wider than any view of it shown. Its say and
        level are every view's taken together and the lowest, so neither is counted as
        more than any view of it carried (ADR-0395 §5:3), and its contribution to the
        activation's score every view's taken together (ADR-0438 §2:3).

        Args:
            key: What names the record, the same wherever it is shown.
            kind: Its kind of record.
            source: What it is rendered from.
            fetched: Whether a fetch returned it (§2:4).
            live: For a ``task`` block, the people of its live part (:attr:`Block.live`).
        """
        people = people_of(source)
        said = said_of(source)
        score = score_of_block(source)
        held = self._held.get(key)
        if held is None:
            self._held[key] = Block(
                kind=kind,
                people=people,
                fetched=fetched,
                said=said,
                lowers=_lowers(source),
                score=score,
                live=live,
            )
            return
        joined = held.said.taken_with(said)
        scored = scores_together(held.contribution, score)
        if people != held.people or joined != held.said or scored != held.score:
            self._held[key] = replace(
                held, people=people_meet(held.people, people), said=joined, score=scored
            )

    @property
    def blocks(self) -> tuple[Block, ...]:
        """The blocks held, in the order added."""
        return tuple(self._held.values())


# --- the cut ------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class RunBlocks:
    """One run's blocks, as the activation's state keeps them for the keeping (§3:1).

    A run is a run of a stage whose model is shown a rendering: an understanding version,
    a planning round, a digest. The activation's state meets the work's mark with each
    run's :attr:`shown` once it keeps the run (§3:1, §3:2,
    :attr:`~ai_assistant.orchestration.activation_state.ActivationState.mark`); a planning
    round's call results and a digest's records join the same list as their own blocks.

    Attributes:
        stage: The stage that ran.
        run: Which run: an understanding version's number, a round's id.
        blocks: What its rendering put in front of its model, each record once.
    """

    stage: str
    run: str
    blocks: tuple[Block, ...]

    @property
    def counts_for_said(self) -> bool:
        """Whether the run counts toward the work's say and level (ADR-0395 §5:1, §5:2).

        Every run that counts toward the mark does, save a digest's: a digest's run is
        separate work, and what its model is shown changes neither (§5:2), though the mark
        still meets it (ADR-0394 §3:1). Its findings count when a later run of the work is
        shown them. The one place the two folds part.
        """
        return self.stage != _DIGESTING

    @property
    def shown(self) -> PeopleSet:
        """The run's shown (§3:2): the meet of the people of every block it put in front.

        Each block's people are :func:`people_of`'s, decided when the block was listed; a
        run that put no block in front is anyone's. A value alone: nothing writes it here.
        """
        return _meet(one.people for one in self.blocks)


@dataclass(frozen=True, slots=True)
class TakenCut:
    """A work's cut as code took it, once its first pass's understanding was recorded.

    Attributes:
        people: The cut as taken: its floor, which no link narrows (ADR-0412 §3:3).
        links: How many members the first pass's version named.
        unread: How many of them could not be read, as the count's event reports them.
        first_pass: The blocks of its first pass's understanding run.
        linked: What its links gave the cut's say and level (ADR-0398 §4:2 to §4:4,
            ADR-0409 §2:2): each member's episode's say and level, or a story's activation
            members' episodes', through its story members, each episode once, in the order
            reached; a member not given back, and a link that could not be read, add none.
            Kept apart, not folded here: the one fold is not associative over texts
            naming no person (ADR-0407 §5:2), so the cut folds them in the same call as
            its own inputs and sureness, and no voice-free level is lost.
        unread_said: How many links added nothing to its say and level for not being
            read: each story link whose own walk was not read whole, or every link where
            the reads failed.
        grounds_decide: Whether the voices' ground decides for this work: this mode and
            the check's both decide (ADR-0398 §6:1, ADR-0409 §7:2), read once, as the cut
            is taken (:func:`counted_run`), from the engine's mode and the work's one
            reading of the check's. ``False`` in every other build, where it counts (§6:2).
    """

    people: PeopleSet
    links: int
    unread: int
    first_pass: tuple[Block, ...]
    linked: tuple[Said, ...] = ()
    unread_said: int = 0
    grounds_decide: bool = False

    def first_pass_below(self, cut: PeopleSet) -> bool:
        """Whether its first pass was put in front of a block below ``cut`` (§4:3).

        As the floor keeping reads it (:func:`kept_back`): over the kinds no bound store
        returns and a ``task`` block's live part alone (ADR-0457 §2:1).
        """
        return any(kept_back(one, cut) for one in self.first_pass)

    def below_on(self, said: Said | None, *, asked: bool = False) -> tuple[RerunGround, ...]:
        """Each ground on which the work's re-run is owed, from its first pass.

        Where the voices' ground decides (:attr:`grounds_decide`), its people limb's
        (``say``) and its strength limb's (``level``), where the first pass was shown a
        block below ``said``, the cut's say and level as they stand (ADR-0398 §4:6,
        ADR-0409 §2:1); then understanding's ask (``ask``), where it asked and the ask
        answers (ADR-0412 §4:3). In that order, each once: the work re-runs once whichever
        apply (ADR-0409 §2:5, ADR-0412 §4:5). The audience's ground retires (ADR-0412
        §3:4): a block below the work's starting privacy is no ground. Where the cut's
        voices hold anyone's voice (:func:`holds_anyones_voice`), no block is below it on
        the voices' ground and neither limb is a ground (ADR-0406 §2:1); a join that brings
        anyone's voice in takes either away, and makes nothing re-run (§2:3).

        Args:
            said: The cut's say and level as they stand; ``None`` where not taken.
            asked: Whether understanding's first run asked to look narrower, where the
                ask answers.

        Returns:
            The grounds, none where none answers.
        """
        grounds: list[RerunGround] = []
        if self.grounds_decide and said is not None and not holds_anyones_voice(said):
            if any(kept_back_on_say(one, said.say) for one in self.first_pass):
                grounds.append(RerunGround.SAY)
            if any(kept_back_on_strength(one, said.level) for one in self.first_pass):
                grounds.append(RerunGround.LEVEL)
        if asked:
            grounds.append(RerunGround.ASK)
        return tuple(grounds)


async def take_cut(  # noqa: PLR0913 — the floor, the links, the run's blocks, the two stores and the deadline
    floor: PeopleSet,
    links: Sequence[StoryMember],
    *,
    first_pass: Sequence[Block],
    stories: Bound[StoryStore] | None,
    memory: Bound[MemoryStore],
    deadline: float | None = None,
) -> TakenCut:
    """A work's cut: its floor, and what its first pass's links give its say and level.

    On the audience's side the cut is the work's starting privacy, its floor, and nothing
    a story link names narrows it: no story's audience and no linked episode's score is
    read for it (ADR-0412 §3:3, superseding ADR-0394 §4:1).

    The links are read for what they add to the cut's say and level alone (ADR-0398 §4:4,
    ADR-0409 §2:2, :attr:`TakenCut.linked`), each as it stands through the work's bound
    stores; a member a bound store does not give back adds nothing. The reads stop where
    :func:`~ai_assistant.orchestration.read_allowance.reads_until` says, so they never
    spend the time the stages after them need. A link that could not be read, a story walk
    past :data:`STORY_WALK_LIMIT` and a story link where no story store is wired add no
    one and lower nothing, as one not given back: the cut's say and level stay as the
    work's own inputs make them, so on neither limb is a block counted as not below them
    for what could not be read; none of them fails the pass.

    Args:
        floor: The work's floor as it stands.
        links: The members the first pass's version names in ``story_links``.
        first_pass: The blocks of its first pass's understanding run.
        stories: The story store, bound to the work's sight; ``None`` where none is wired.
        memory: The memory store, bound to the work's sight.
        deadline: The pass's deadline on the running loop's clock; ``None`` for none.

    Returns:
        The cut as taken.
    """
    members = tuple(links)
    if not members:
        # With no link, nothing is read for the cut.
        return TakenCut(people=floor, links=0, unread=0, first_pass=tuple(first_pass))
    until = reads_until(deadline)
    try:
        if until is None:
            raise TimeoutError
        async with asyncio.timeout_at(until):
            read = await _linked_said(members, stories=stories, memory=memory)
    except StoryStoreError, MemoryStoreError, TimeoutError:
        _log.warning("reading_cut_unread", stage="understanding")
        read = _Linked(unread=len(members), said=(), unread_said=len(members))
    return TakenCut(
        # ADR-0412 §3:3: no link narrows the cut's audience.
        people=floor,
        links=len(members),
        unread=read.unread,
        first_pass=tuple(first_pass),
        linked=read.said,
        unread_said=read.unread_said,
    )


@dataclass(frozen=True, slots=True)
class _Linked:
    """What a cut's links gave its say and level, and how many were not read.

    ``unread`` is how many links could not be read as the count's event reports them;
    ``unread_said`` how many added nothing to the say and level for not being read.
    """

    unread: int
    said: tuple[Said, ...]
    unread_said: int


async def _linked_said(
    links: Sequence[StoryMember],
    *,
    stories: Bound[StoryStore] | None,
    memory: Bound[MemoryStore],
) -> _Linked:
    """Each link's say and level, and what was not read (ADR-0398 §4:4, ADR-0409 §2:2).

    Every episode reached through a link: the links' own activations and each activation
    member of each story reached, following story members and a merge to its target, each
    episode once, kept apart for the cut's one fold (ADR-0407 §5:2), so an episode holding
    anyone's voice alone adds a stranger and lowers no level a person is named at. Each
    story link counts by itself: one whose own walk could not be read whole adds no one and
    lowers nothing, and is counted unread for them, while every link read whole adds its
    own. No episode's score is read for the cut (ADR-0412 §3:3).

    Raises:
        StoryStoreError: If the story store cannot be read.
        MemoryStoreError: If the memory store cannot be read.
    """
    activations = [one.id for one in links if one.kind is StoryMemberKind.ACTIVATION]
    named = [one.id for one in links if one.kind is StoryMemberKind.STORY]
    unread = 0
    unread_said = 0
    if named:
        if stories is None:
            unread = unread_said = len(named)
        else:
            walked = await _story_activations(stories, named)
            for reached in walked.values():
                activations.extend(reached or ())
            unread_said = sum(1 for one in named if walked[one] is None)
            if unread_said:
                unread = len(named)
    episodes = await _episode_scores(memory, activations)
    said = tuple(episodes[one].said for one in dict.fromkeys(activations) if one in episodes)
    return _Linked(unread=unread, said=said, unread_said=unread_said)


async def _story_activations(
    stories: Bound[StoryStore], named: Sequence[str]
) -> Mapping[str, tuple[str, ...] | None]:
    """Every activation member of each story ``named`` and of each story it reaches.

    For each story named, its own walk: every activation reached through it, or ``None``
    where its walk could not be read whole within :data:`STORY_WALK_LIMIT`. The walks
    share their reads: each story is read whole, page by page, once, and no more than the
    limit's number of stories are read for them all; a walk that needs one more is not
    read whole, and a later walk may still be, from the stories already read. A story the
    bound store does not give back is left out, as one gone; a merged story is read as
    the story it was merged into.

    Returns:
        Each story named, and what its walk reached.

    Raises:
        StoryStoreError: If the store cannot be read.
    """
    held: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {}
    walked: dict[str, tuple[str, ...] | None] = {}
    for root in dict.fromkeys(named):
        walked[root] = await _story_walk(stories, root, held)
    return walked


async def _story_walk(
    stories: Bound[StoryStore],
    root: str,
    held: dict[str, tuple[tuple[str, ...], tuple[str, ...]]],
) -> tuple[str, ...] | None:
    """The activations reached through ``root``, or ``None`` past the walk's limit.

    ``held`` is every story read so far, by id: its activation members, and the stories
    it leads to (its story members, or the story it was merged into).

    Raises:
        StoryStoreError: If the store cannot be read.
    """
    queue = [root]
    seen: set[str] = set()
    found: dict[str, None] = {}
    while queue:
        story_id = queue.pop(0)
        if story_id in seen:
            continue
        seen.add(story_id)
        if story_id not in held:
            if len(held) >= STORY_WALK_LIMIT:
                return None
            held[story_id] = await _story_read(stories, story_id)
        members, leads = held[story_id]
        for one in members:
            found.setdefault(one)
        queue.extend(leads)
    return tuple(found)


async def _story_read(
    stories: Bound[StoryStore], story_id: str
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """One story read whole: its activation members, and the stories it leads to.

    Nothing for a story the bound store does not give back; for a merged story, only the
    story it was merged into.

    Raises:
        StoryStoreError: If the store cannot be read.
    """
    members: list[str] = []
    leads: list[str] = []
    cursor: int | None = None
    while True:
        page = await stories.view(story_id, cursor=cursor, limit=MAX_STORY_PAGE)
        if page is None:
            break
        if page.story.merged_into is not None:
            leads.append(page.story.merged_into)
            break
        for entry in page.entries:
            if entry.member.kind is StoryMemberKind.ACTIVATION:
                members.append(entry.member.id)
            else:
                leads.append(entry.member.id)
        if page.next_cursor is None or page.next_cursor == cursor:
            break
        cursor = page.next_cursor
    return tuple(members), tuple(leads)


async def _episode_scores(
    memory: Bound[MemoryStore], activations: Sequence[str]
) -> Mapping[str, Recorded]:
    """Each activation's episode's score, say and level as they stand, for those given back.

    Raises:
        MemoryStoreError: If the store cannot be read.
    """
    wanted = list(dict.fromkeys(activations))
    if not wanted:
        return {}
    found = await memory.get_many([episode_address(one) for one in wanted])
    scores: dict[str, Recorded] = {}
    for activation_id in wanted:
        record = found.get(episode_address(activation_id))
        if isinstance(record, EpisodicMemory) and activation_of(record) == activation_id:
            scores[activation_id] = Recorded.of(record)
    return scores


# --- the count ----------------------------------------------------------------------


def _by_kind(
    blocks: Iterable[Block], bound: PeopleSet, *, fetches: bool = False
) -> tuple[tuple[str, int], ...]:
    """How many of ``blocks`` ``bound`` would keep back, by kind, every kind named.

    The cut's, or with ``fetches`` a floor's of what a fetch returned; over the kinds no
    bound store returns and a ``task`` block's live part alone, a count of every other kind
    being zero (ADR-0457 §2:1). Pairs of a kind's
    code and its count, never a mapping keyed by kind: the hub log's redaction masks every
    value under a key naming a message or a memory, a count included, so a kind is
    carried as a value.
    """
    keeps = fetch_kept_back if fetches else kept_back
    kept = Counter(one.kind.value for one in blocks if keeps(one, bound))
    return tuple((kind.value, kept.get(kind.value, 0)) for kind in BlockKind)


def cut_counted(
    taken: TakenCut, *, floor: PeopleSet, sight: Sight, sender: bool, stage: str
) -> None:
    """Write §6:3's event when code takes a work's cut, while the mode counts.

    In codes and numbers alone (§6:4): the floor's and the cut's kinds, how many links the
    first pass named and how many could not be read, whether the work would have re-run
    (its first pass was put in front of a block below its cut, §4:3), how many blocks of
    its first pass were below the cut, by kind, each over the kinds the floor keeping
    still tests (:func:`kept_back`, ADR-0457 §2:1), whether the work has a sender, and the
    work's kind and bounds as ADR-0383 §11:2 codes them. No text, no person's words and
    no identifier, and to the hub's log alone.
    """
    _log.info(
        CUT_COUNTED,
        stage=stage,
        floor=people_kind(floor),
        cut=people_kind(taken.people),
        links=taken.links,
        unread=taken.unread,
        would_rerun=taken.first_pass_below(taken.people),
        blocks=len(taken.first_pass),
        below=_by_kind(taken.first_pass, taken.people),
        sender=sender,
        reader=sight.reader.value,
        bounds=list(sight.codes),
    )


def run_counted(  # noqa: PLR0913 — the run's blocks, its bound and which, the sight, the stage and the fetches
    blocks: Sequence[Block],
    *,
    bound: PeopleSet,
    against: str,
    sight: Sight,
    stage: str,
    fetches: bool = False,
) -> None:
    """Write §6:3's event at a run, while the mode counts.

    How many of the run's blocks the cut, or on a first pass of a work with no sender
    its floor (§2:2), would have kept from it, by kind, over the kinds the floor keeping
    still tests (ADR-0457 §2:1); in codes and numbers alone (§6:4).

    Args:
        blocks: The run's blocks.
        bound: The cut as it stands, or the floor.
        against: ``cut`` or ``floor``: which ``bound`` is.
        sight: The work's sight, whose kind and bounds the event codes.
        stage: The stage of the run.
        fetches: Whether it counts what fetches returned against a work with no sender's
            floor (§2:4), rather than the run's blocks against ``bound`` as its cut.
    """
    _log.info(
        RUN_COUNTED,
        stage=stage,
        against=against,
        bound=people_kind(bound),
        blocks=len(blocks),
        kept=_by_kind(blocks, bound, fetches=fetches),
        reader=sight.reader.value,
        bounds=list(sight.codes),
    )


def _kinds_where(
    blocks: Iterable[Block], keeps: Callable[[Block], bool]
) -> tuple[tuple[str, int], ...]:
    """How many of ``blocks`` ``keeps`` holds, by kind, every kind named, as pairs."""
    kept = Counter(one.kind.value for one in blocks if keeps(one))
    return tuple((kind.value, kept.get(kind.value, 0)) for kind in BlockKind)


def grounds_cut_counted(state: ActivationState, *, stage: str) -> None:
    """Write ADR-0398 §6:3's event when code takes a work's cut, while the voices' ground counts.

    In codes and numbers alone (§6:5): the work's kind and bounds as ADR-0383 §11:2 codes
    them; the cut's say's kind and its level (``cut_level``); how many links its first
    pass named and how many could not be read; how many blocks of its first pass were
    below the cut on the people limb (``say_below``) and on the strength limb
    (``level_below``), by kind (ADR-0409 §7:1); and whether the work would have re-run on
    either where the audience alone would not have had it re-run, the audience's read as
    the floor keeping reads it (:meth:`TakenCut.first_pass_below`, ADR-0457 §2:1); the
    limbs over every kind (§2:2). Nothing reads it, and
    nothing decides on it (§6:2). Written for a work whose cut is taken and that has a
    sight, only while the ground counts (§6:3): nothing where it decides
    (:attr:`TakenCut.grounds_decide`), and nothing otherwise. Each limb is counted as
    ADR-0409 §7:1 has it, a cut holding anyone's voice among them: ADR-0406 changes what
    decides (§2) and no count (§8:1).

    Args:
        state: The work's activation state, its cut just taken.
        stage: The stage whose run took it.
    """
    taken = state.taken_cut
    said = state.cut_said
    cut = state.cut
    sight = state.sight
    if taken is None or said is None or cut is None or sight is None or taken.grounds_decide:
        return
    first = taken.first_pass

    def on_say(one: Block) -> bool:
        return kept_back_on_say(one, said.say)

    def on_level(one: Block) -> bool:
        return kept_back_on_strength(one, said.level)

    on_either = any(on_say(one) or on_level(one) for one in first)
    _log.info(
        GROUNDS_CUT_COUNTED,
        stage=stage,
        say=say_kind(said.say),
        cut_level=level_kind(said.level),
        links=taken.links,
        unread=taken.unread_said,
        blocks=len(first),
        say_below=_kinds_where(first, on_say),
        level_below=_kinds_where(first, on_level),
        rerun_beyond_audience=on_either and not taken.first_pass_below(cut),
        reader=sight.reader.value,
        bounds=list(sight.codes),
    )


def grounds_run_counted(state: ActivationState, blocks: Sequence[Block], *, stage: str) -> None:
    """Write ADR-0398 §6:3's event at a run after the cut, while the voices' ground counts.

    How many of the run's blocks the ground would have kept from it, by kind: on its
    people limb (``say_kept``), on its strength limb (``level_kept``), and on either
    (``kept``, ADR-0409 §7:1); with the cut's say's kind and its level as they stand, and
    the work's kind and bounds. Codes and numbers alone (§6:5). Written once the cut is
    taken, for a work with a sight, only while the ground counts (§6:3): nothing where it
    decides (:attr:`TakenCut.grounds_decide`), and nothing otherwise. Counted as
    :func:`grounds_cut_counted` counts, ADR-0406 §2 deciding nothing here (§8:1).

    Args:
        state: The work's activation state.
        blocks: The run's blocks, as the audience's count of it takes them.
        stage: The stage of the run.
    """
    taken = state.taken_cut
    said = state.cut_said
    sight = state.sight
    if said is None or sight is None or taken is None or taken.grounds_decide:
        return
    held = tuple(blocks)

    def on_say(one: Block) -> bool:
        return kept_back_on_say(one, said.say)

    def on_level(one: Block) -> bool:
        return kept_back_on_strength(one, said.level)

    _log.info(
        GROUNDS_RUN_COUNTED,
        stage=stage,
        say=say_kind(said.say),
        cut_level=level_kind(said.level),
        blocks=len(held),
        say_kept=_kinds_where(held, on_say),
        level_kept=_kinds_where(held, on_level),
        kept=_kinds_where(held, lambda one: on_say(one) or on_level(one)),
        reader=sight.reader.value,
        bounds=list(sight.codes),
    )


def grounds_reran(state: ActivationState | None) -> None:
    """Write the one event of a work's re-run, naming its grounds (ADR-0398 §4:7).

    The coordinator's ruling R2, with understanding's ask among the grounds (ADR-0412
    §12:3). Written as its re-run begins, read before it does, while the grounds it is
    owed on stand (:attr:`~ai_assistant.orchestration.activation_state.
    ActivationState.rerun_grounds`): each limb of the voices' ground that put its first
    pass in front of a block below its cut, ``level`` among them (ADR-0409 §7:1), and
    ``ask`` where understanding asked to look narrower, as codes (:class:`RerunGround`),
    in the family of §6:3's event, with the cut's say's kind and its level, and the work's
    kind and bounds as ADR-0383 §11:2 codes them. No record's text, no person's words and
    no identifier, to the hub's log alone (§6:4); the episode records nothing of it beyond
    ADR-0394 §4:6's ``rerun`` (§4:7). The level is carried under ``cut_level``, as §6:3's
    events carry it: ``level`` is the log's own key. Nothing for a work that owes no
    re-run, as where the voices' ground counts and understanding did not ask (§6:2), for
    a work whose cut is not taken, its re-run begun included, for one with no sight, which
    takes no cut, or for a pass no channel admitted.

    Args:
        state: The work's activation state, its re-run about to begin; ``None`` for a pass
            no channel admitted.
    """
    if state is None:
        return
    said = state.cut_said
    if state.taken_cut is None or said is None:
        return
    grounds = state.rerun_grounds
    sight = state.sight
    if not grounds or sight is None:
        return
    _log.info(
        GROUNDS_RERAN,
        grounds=[one.value for one in grounds],
        say=say_kind(said.say),
        cut_level=level_kind(said.level),
        reader=sight.reader.value,
        bounds=list(sight.codes),
    )


def run_decided(
    kept_back: Iterable[BlockKind],
    *,
    stage: str,
    against: str | None = None,
    bound: PeopleSet | None = None,
    blocks: int | None = None,
) -> None:
    """Write the deciding mode's event at a run: what its cut kept back, by kind.

    Every kind named, its count of blocks left out of the run's rendering (ADR-0394
    §2:3); no record, no person and no identifier (§6:4). Pairs of a kind's code and its
    count, as :func:`run_counted`'s are. One event for every stage: a stage that knows
    which bound it decided by, its kind, and how many blocks the run was handed adds
    them, and each it does not know is left out of the event.

    Args:
        kept_back: The kind of each block kept back, once each.
        stage: The stage of the run.
        against: ``cut`` or ``floor``: which bound the run decided by.
        bound: That bound, written as its kind.
        blocks: How many blocks the run was handed.
    """
    kept = Counter(kind.value for kind in kept_back)
    known: dict[str, object] = {}
    if against is not None:
        known["against"] = against
    if bound is not None:
        known["bound"] = people_kind(bound)
    if blocks is not None:
        known["blocks"] = blocks
    _log.info(
        RUN_DECIDED,
        stage=stage,
        **known,
        kept_back=tuple((kind.value, kept.get(kind.value, 0)) for kind in BlockKind),
    )


#: Every kind ADR-0395 §6:2's event counts what lowered a work's say or level by, in order:
#: an input, forwarded words, a relay mark, findings and a source's text shown by no rule
#: (:class:`~ai_assistant.orchestration.said.SaidKind`), then each stored record's kind.
SAID_KINDS: Final[tuple[str, ...]] = tuple(
    dict.fromkeys((*(one.value for one in SaidKind), *(one.value for one in BlockKind)))
)


def said_frozen(state: ActivationState) -> None:
    """Write ADR-0395 §6:2's event as the work's episode freezes, once for each freeze.

    The work's say and level as its fold holds them then, its sureness, and how many of
    its steps lowered each, by every kind of :data:`SAID_KINDS`; codes and numbers alone,
    to the hub's log alone (§6:4). Written whatever either mode is: nothing decides on it.

    Args:
        state: The work's activation state, as its episode freezes.
    """
    said_counted(state.said_fold, sureness=state.sureness, sight=state.sight, kinds=SAID_KINDS)


def handed_understanding(state: ActivationState, version: int, blocks: Sequence[Block]) -> None:
    """Keep an understanding run's blocks as its model is handed its rendering (§3:1).

    Kept before the stage's completion is asked, so the mark has met them by the time the
    model is shown them, whether or not the run then records a version; the cut, taken
    once a version is recorded, reads the same blocks (:func:`counted_run`).

    Args:
        state: The work's activation state.
        version: The version the run would record.
        blocks: The blocks its rendering puts in front of its model.
    """
    state.ran(RunBlocks(stage=_UNDERSTANDING, run=str(version), blocks=tuple(blocks)))


async def counted_run(  # noqa: PLR0913 — the work, its version, its run's blocks, the mode, the two stores and the deadline
    state: ActivationState,
    recorded: ActivationUnderstanding,
    blocks: Sequence[Block],
    *,
    counting: bool,
    stories: Bound[StoryStore] | None,
    memory: Bound[MemoryStore],
    deadline: float | None = None,
) -> None:
    """Take a work's cut at its first pass, and count an understanding run (§4:1, §6:3).

    The run's blocks are kept already, as its model was handed them
    (:func:`handed_understanding`). Once the first pass's understanding is recorded, its
    version 1, the cut is taken on the activation's state (:func:`take_cut`) from the
    same blocks; while the mode counts, :func:`cut_counted`
    is written, and for a work with no sender the run's count against its floor (§2:2,
    :func:`run_counted`). Each later run is counted against the cut as it stands. While
    the voices' ground counts, the cut's say and level are counted too:
    :func:`grounds_cut_counted` as the cut is taken, and :func:`grounds_run_counted` at each
    later run (ADR-0398 §6:3, ADR-0409 §7:1). Whether it decides is read here,
    once, as the cut is taken (:attr:`TakenCut.grounds_decide`): where this mode and the
    work's reading of the check's both decide (§6:1). Nothing here changes what any stage
    renders, and nothing fails the pass. A work with no floor, as a pass built with no
    labels has, or with no sight, takes no cut and counts nothing.

    Args:
        state: The work's activation state.
        recorded: The understanding version the run recorded.
        blocks: The run's blocks.
        counting: Whether the mode counts (§6:2): only then are its events written, and
            only where it decides may the voices' ground decide.
        stories: The story store, bound to the work's sight; ``None`` where none is wired.
        memory: The memory store, bound to the work's sight.
        deadline: The pass's deadline on the running loop's clock; ``None`` for none.
    """
    sight = state.sight
    if sight is None:
        return
    if state.taken_cut is None:
        floor = state.floor
        if floor is None or recorded.version != 1:
            return
        taken = await take_cut(
            floor,
            recorded.story_links,
            first_pass=blocks,
            stories=stories,
            memory=memory,
            deadline=deadline,
        )
        # ADR-0398 §6:1, ADR-0409 §7:2: the voices' ground decides where this mode and the
        # check's both do.
        state.take_cut(replace(taken, grounds_decide=not counting and state.check_decides))
        if counting:
            # ADR-0398 §6:1, §6:2: while the cut counts, a task's work stays one with no
            # sender, whatever the check's mode.
            sender = has_a_sender(state, cut=CutMode.COUNT, say_check=SayCheckMode.COUNT)
            cut_counted(taken, floor=floor, sight=sight, sender=sender, stage=_UNDERSTANDING)
            if not sender:
                run_counted(blocks, bound=floor, against="floor", sight=sight, stage=_UNDERSTANDING)
        grounds_cut_counted(state, stage=_UNDERSTANDING)
        return
    cut = state.cut
    if counting and cut is not None:
        run_counted(blocks, bound=cut, against="cut", sight=sight, stage=_UNDERSTANDING)
    grounds_run_counted(state, blocks, stage=_UNDERSTANDING)


def handed_round(state: ActivationState, run: str, blocks: Sequence[Block]) -> None:
    """Keep a planning round's blocks as its model is handed its rendering (§3:1).

    Planning hands them over just before its completer is asked, so the mark meets what
    the round put in front of its model whatever the round then comes to: one that
    fails, times out or is cancelled has met it too. Kept whatever the mode; the round
    is counted when it returns (:func:`counted_round`).

    Args:
        state: The work's activation state.
        run: The round's id.
        blocks: The blocks its rendering added.
    """
    state.ran(RunBlocks(stage=_PLANNING, run=run, blocks=tuple(blocks)))


def counted_round(
    state: ActivationState, blocks: Sequence[Block], *, briefing: bool, counting: bool
) -> None:
    """Count a planning round's blocks against the cut as the round returns (§6:3).

    The round's blocks are what its rendering added: the briefing's on a work's first
    round, and on each later round what its report adds, since the exchange it is handed
    holds every earlier round's rendering unchanged (the coordinator's reading 6). Where a
    join has narrowed the cut since the briefing was last counted, the briefing's blocks
    are counted again with the round's. Counted only while the mode counts, and only once
    the cut is taken; the voices' ground while it counts, once it is
    (:func:`grounds_run_counted`).

    The blocks are kept on the state as the round's model is handed them
    (:func:`handed_round`), not here, so they are kept once.

    Args:
        state: The work's activation state.
        blocks: The blocks its rendering added.
        briefing: Whether it rendered the briefing, the work's first round.
        counting: Whether the mode counts (§6:2).
    """
    sight = state.sight
    cut = state.cut
    if sight is None or cut is None:
        return
    counted = tuple(blocks)
    if briefing:
        state.briefing = (tuple(blocks), cut)
    elif state.briefing is not None:
        held, counted_at = state.briefing
        if cut != counted_at:
            # A join narrowed the cut since the briefing was counted: count it again.
            counted = (*held, *counted)
            state.briefing = (held, cut)
    if counting:
        run_counted(counted, bound=cut, against="cut", sight=sight, stage=_PLANNING)
        _fetches_counted(state, blocks, stage=_PLANNING)
    # ADR-0398 §6:3: the voices' ground counts while it does not decide, of what the round's
    # rendering added; a join only widens the cut's say and lowers its level, so the
    # briefing's blocks are never below them anew.
    grounds_run_counted(state, blocks, stage=_PLANNING)


def handed_digest(state: ActivationState, run: str, blocks: Sequence[Block]) -> None:
    """Keep what a digest's model is handed, as it is handed (§3:1).

    A digest is a run of its own, kept part by part: each call's records are kept the
    moment the call is made, so the mark meets them while the model reads them, whatever
    the digest then comes to.

    Args:
        state: The work's activation state.
        run: Which digest: the result's id, or ``recall``.
        blocks: What the call put in front of its model that the digest had not before.
    """
    if blocks:
        state.ran(RunBlocks(stage=_DIGESTING, run=run, blocks=tuple(blocks)))


def counted_digest(state: ActivationState, blocks: Sequence[Block], *, counting: bool) -> None:
    """Count what a digest's model was shown against the cut (§6:3), once it ends.

    Counted as a planning round's are, once the cut is taken, the voices' ground while it
    counts (:func:`grounds_run_counted`). A result's digest reads
    what a fetch returned, which the cut never keeps back (§2:4), and a work with no
    sender's floor does; recall's digest reads what recall kept, which the cut would.

    Args:
        state: The work's activation state.
        blocks: Everything it put in front of its model.
        counting: Whether the mode counts (§6:2).
    """
    sight = state.sight
    cut = state.cut
    if sight is None or cut is None:
        return
    if counting:
        run_counted(blocks, bound=cut, against="cut", sight=sight, stage=_DIGESTING)
        _fetches_counted(state, blocks, stage=_DIGESTING)
    # ADR-0398 §6:3: the voices' ground counts while it does not decide.
    grounds_run_counted(state, blocks, stage=_DIGESTING)


def _fetches_counted(state: ActivationState, blocks: Sequence[Block], *, stage: str) -> None:
    """For a work with no sender, what its floor would keep back of what fetches returned.

    §2:4: such a work fetches only what is not below its floor. Written where the run
    holds anything a fetch returned, and nothing for a work with a sender.
    """
    sight = state.sight
    floor = state.floor
    fetched = [one for one in blocks if one.fetched]
    if sight is None or floor is None or not fetched:
        return
    # Counted only while the cut counts, when a task's work stays one with no sender
    # (ADR-0398 §6:1, §6:2), whatever the check's mode.
    if has_a_sender(state, cut=CutMode.COUNT, say_check=SayCheckMode.COUNT):
        return
    run_counted(fetched, bound=floor, against="floor", sight=sight, stage=stage, fetches=True)


# --- the deciding filter: what a run keeps back (§2:2 to §2:4) ----------------------------


@dataclass(frozen=True, slots=True)
class Keeping:
    """What a work's run keeps back where the mode decides (§2:2 to §2:4).

    A block below :attr:`bound` is kept back, but the work's own inputs, never below it
    (§2:3), and what a fetch returned, which nothing leaves out for being below the cut
    (§2:4); what a fetch returned below :attr:`fetch_floor` is kept back, a work with no
    sender's floor (§2:4). Both limbs test a block of a kind no bound store returns, and a
    ``task`` block's live part, alone (:func:`kept_back`, :func:`fetch_kept_back`;
    ADR-0449 §5, ADR-0457 §7:4): what a bound store returns is held to the work's
    ``covers`` bound by the store itself. Where the voices' ground decides, a block below
    the cut's say and level (:attr:`said`) on either limb is kept back too, with the same
    two exceptions
    (ADR-0398 §4:6, ADR-0409 §2:5); what a work is shown without asking among them, with no
    block exempt (ADR-0409 §3:1). Where the cut's voices as they stand hold anyone's voice,
    a join's among them, no block is below them on that ground (ADR-0406 §2:1, §2:3). A
    stage decides each record against it before it renders.

    Attributes:
        bound: The cut as it stands; on a first pass of a work with no sender, its floor.
        against: ``cut`` or ``floor``: which :attr:`bound` is.
        fetch_floor: A work with no sender's floor; ``None`` for a work with a sender.
        said: The cut's say and level as they stand, where the voices' ground decides;
            ``None`` where it does not, or the bound is a floor.
    """

    bound: PeopleSet
    against: str
    fetch_floor: PeopleSet | None = None
    said: Said | None = None

    def keeps(self, block: Block) -> bool:
        """Whether ``block`` is put in front of the run: kept back on no ground."""
        if kept_back(block, self.bound):
            return False
        said = self.said
        if (
            said is not None
            and not holds_anyones_voice(said)
            and (kept_back_on_say(block, said.say) or kept_back_on_strength(block, said.level))
        ):
            return False
        return self.fetch_floor is None or not fetch_kept_back(block, self.fetch_floor)

    def keeps_source(
        self,
        kind: BlockKind,
        source: BlockSource,
        *,
        fetched: bool = False,
        live: PeopleSet | None = None,
    ) -> bool:
        """Whether the block ``source`` is rendered from is put in front of the run.

        Its people are :func:`people_of`'s, and its say and level :func:`said_of`'s, as a
        :class:`BlockList` lists it; a source that is a people set alone, as a story's
        header's score, adds no one and lowers nothing. ``live`` is a ``task`` block's live
        part's people (:attr:`Block.live`).
        """
        said = NOTHING if isinstance(source, PeopleSet) else said_of(source)
        return self.keeps(
            Block(kind=kind, people=people_of(source), fetched=fetched, said=said, live=live)
        )

    def decided(self, kept_back: Iterable[BlockKind], *, stage: str, blocks: int) -> None:
        """Write the deciding mode's one event for a run bounded by this keeping.

        :func:`run_decided`, with which bound the run decided by, its kind, and how many
        blocks the run was handed (§6:4).

        Args:
            kept_back: The kind of each record kept back, once each.
            stage: The stage of the run.
            blocks: How many blocks the run was handed.
        """
        run_decided(kept_back, stage=stage, against=self.against, bound=self.bound, blocks=blocks)


def has_a_sender(state: ActivationState, *, cut: CutMode, say_check: SayCheckMode) -> bool:
    """Whether a work is one with a sender for ADR-0394 §2:2 and §2:4: the one reading.

    Every site that asks it for the floor's keeping asks here: :func:`keeping`, which every
    stage's run and fetch is bounded by, the count's ``sender`` (:func:`counted_run`) and
    the count of what fetches returned against a floor. A work whose inputs hold a sender
    (:attr:`ActivationState.held_senders`) is one, in every build.

    ADR-0398 §5:1: from the check decision's switch, in a build in which the cut's mode
    decides too (§6:1), a task's work and a standing rule's whose author in advance is a
    person is one as well. It is told from what the work's facts record, not from a
    second reading of its task: they carry that person's authority in advance
    (:func:`~ai_assistant.orchestration.work_facts.carries_in_advance`, ADR-0368 §6:1),
    which only a task's occurrence whose task records a person starts with (ADR-0383
    §6:4). A task's work whose author is the assistant, whose facts carry no authority, an
    approval's outcome's and an event's stay works with no sender (ADR-0398 §5:3, ADR-0383
    §6:5), and so does a work whose facts could not be recorded, which fails closed. While
    either mode counts, a work whose inputs hold no sender is one with none, as built
    (ADR-0398 §6:2).

    Args:
        state: The work's activation state.
        cut: The engine's mode for ADR-0394's reads (§6:1).
        say_check: The mode of ADR-0397's check (§7:1), whose switch is ADR-0398's.

    Returns:
        Whether it is a work with a sender for those two clauses.
    """
    if state.held_senders:
        return True
    return (
        cut is CutMode.DECIDE
        and say_check is SayCheckMode.DECIDE
        and carries_in_advance(state.work_facts)
    )


def keeping(
    state: ActivationState | None, mode: CutMode, *, say_check: SayCheckMode
) -> Keeping | None:
    """What a run of the work keeps back as it stands now, or ``None`` where it keeps nothing.

    Only where the mode decides (§6:5); while it counts every stage puts in front what it
    puts today (§6:2). Every run, the first pass's included, is bounded by the work's
    starting privacy (ADR-0412 §3:2, superseding ADR-0394 §2:2): its floor before the cut
    is taken, and the cut as it stands after, which is that floor met with each later join
    (§3:3). A work's own inputs and what a fetch returned are never kept back by it
    (:func:`kept_back`); a work with no sender's fetches are bounded by its floor too
    (§2:4, ADR-0412 §4:2). From PI-b3b both limbs bound only the blocks no bound store
    returns and a ``task`` block's live part (ADR-0449 §5, ADR-0457 §7:4); every other
    block is held to the work's ``covers`` bound by the store bound to its sight (ADR-0449
    §4:1), and the voices' limb stays over every kind (§5:2). Which work has a sender is
    :func:`has_a_sender`'s to say, by both modes: one whose inputs hold none, a task's
    occurrence, an approval's outcome, an
    event, is one with no sender, save, from the check's switch, a task's work whose author
    in advance is a person (ADR-0398 §5:1). A work with no floor, as a pass built with no
    labels has, takes no cut and keeps nothing back, as it counts nothing. Before the cut,
    a person's work whose starting privacy takes in no one but that person, as in their
    own private place at its default privacy, keeps nothing back: that privacy admits
    everything the person may see (ADR-0412 §3, §12), so it is put in front of what it was
    before.

    Once a work's re-run on understanding's ask has begun (ADR-0412 §4:3), its second pass
    and every later stage is bounded by no starting privacy, only by what its sight
    admits, which the stores bound to that sight already hold to: the keeping's bound is
    no one, below which nothing is (``against`` ``sight``). Where the voices' ground
    decides for the work, as read once when its cut was taken
    (:attr:`TakenCut.grounds_decide`), every run after the cut is bounded by the cut's say
    and level as they stand too (ADR-0398 §4:6, ADR-0409 §2:5), the second pass after an
    ask included (ADR-0412 §4:5), so it is put in front of no block below the cut on that
    ground.

    Args:
        state: The work's activation state, or ``None`` for a pass no channel admitted.
        mode: The engine's mode.
        say_check: The mode of ADR-0397's check, the one its authorizer was built with.

    Returns:
        The keeping, or ``None``.
    """
    if mode is not CutMode.DECIDE or state is None:
        return None
    floor = state.floor
    if floor is None:
        return None
    sender = has_a_sender(state, cut=mode, say_check=say_check)
    fetch_floor = None if sender else floor
    cut = state.cut
    taken = state.taken_cut
    if cut is not None and taken is not None:
        said = state.cut_said if taken.grounds_decide else None
        if state.looks_narrower:
            # ADR-0412 §4:3, §4:5: the work's sight alone, and the voices' ground.
            return Keeping(
                bound=PeopleSet.no_one(), against=_SIGHT, fetch_floor=fetch_floor, said=said
            )
        return Keeping(bound=cut, against="cut", fetch_floor=fetch_floor, said=said)
    limit = _persons_limit(state)
    if sender and limit is not None and not below(limit, floor):
        # ADR-0412 §3's last paragraph, §12: a person's work whose starting privacy takes in
        # no one but that person admits everything the person may see, as their own private
        # place at its default privacy does: there is nothing to keep back.
        return None
    return Keeping(bound=floor, against="floor", fetch_floor=fetch_floor)


def _persons_limit(state: ActivationState) -> PeopleSet | None:
    """A person's work's limit as a people set (ADR-0412 §4:2): that person alone.

    ``None`` for a work that is no person's
    (:func:`~ai_assistant.orchestration.work_facts.persons_work`), an unidentified
    sender's among them.
    """
    person = persons_work(state.work_facts, state.held_senders)
    return None if person is None else PeopleSet.named(people=(person,))


def ask_answers(state: ActivationState, mode: CutMode, *, say_check: SayCheckMode) -> bool:
    """Whether understanding's ask makes ``state``'s work re-run (ADR-0412 §4:3).

    Where the mode decides, in a person's work
    (:func:`~ai_assistant.orchestration.work_facts.persons_work`) with a sender
    (:func:`has_a_sender`), whose starting privacy is anyone or names a person other than
    that person: one that would keep back a record that person alone may see. Read as the
    work's first pass's understanding is recorded, against its floor then. Anywhere else,
    an unidentified sender's work, a work with no sender, a person's own private place at
    its default privacy among them, the ask is read and nothing re-runs, and a work with
    no sender never becomes more private than it starts (§4:2).

    Args:
        state: The work's activation state.
        mode: The engine's mode for ADR-0394's reads.
        say_check: The mode of ADR-0397's check, the one its authorizer was built with.

    Returns:
        Whether the ask answers.
    """
    floor = state.floor
    if mode is not CutMode.DECIDE or floor is None or state.sight is None:
        return False
    limit = _persons_limit(state)
    if limit is None or not has_a_sender(state, cut=mode, say_check=say_check):
        return False
    return below(limit, floor)


# --- what a work is shown without asking (ADR-0410 §2) -----------------------------------


@dataclass(frozen=True, slots=True)
class ChosenBy:
    """The voices what a work is shown without asking is chosen by (ADR-0410 §2:2).

    The voices of the work's own inputs it holds as the choice is made, taken together
    with its sureness, and no link's (the state's ``own_said``): fixed once on the work's
    state (:func:`shown_chosen_by`), so every run of it reads one choice, and neither a
    later join nor a story link adds an item back (§2:3). An item is put in front only
    where it is below none of them on either limb of the voices' ground, read as the cut's
    are (:func:`say_below`, :func:`strength_below`); where they hold anyone's voice, no
    item is below them (ADR-0406 §2:4). The work's starting privacy still decides whether
    an item is put in front (ADR-0412 §3:5), by its own read, not here.

    Attributes:
        said: The own inputs' say and level, with the work's sureness.
        decides: Whether the voices' ground decides for the work (ADR-0409 §7:2): only
            then is an item left out; where it counts, every item is handed as built and
            what would be left out is counted (ADR-0410 §2:8, §6:1).
    """

    said: Said
    decides: bool

    def puts_in_front(self, said: Said) -> bool:
        """Whether an item of ``said`` is below none of the voices, on either limb (§2:2).

        Every item is, where the voices hold anyone's voice (ADR-0406 §2:4).
        """
        if holds_anyones_voice(self.said):
            return True
        return not (say_below(said.say, self.said.say) or strength_below(said, self.said.level))

    def shows(self, said: Said) -> bool:
        """Whether an item of ``said`` is handed: always, where the voices' ground counts."""
        return not self.decides or self.puts_in_front(said)


def shown_chosen_by(state: ActivationState, mode: CutMode) -> ChosenBy:
    """The voices what ``state``'s work is shown without asking is chosen by, fixed once.

    Read at the first ask, which is the person block's assembly, before the work's first
    understanding run (ADR-0410 §2:2, ADR-0338 §7:1), or, in a work that is no person's,
    the name of the person whose place it is as that run is built; kept on the state, so
    every later read takes the same voices (§2:3, §2:4). The ground decides where it
    would decide at the cut (:attr:`TakenCut.grounds_decide`): this mode and the work's
    reading of the check's both decide (ADR-0409 §7:2), for a work that would take a cut,
    one with a floor and a sight.

    Args:
        state: The work's activation state.
        mode: The engine's mode for ADR-0394's reads.

    Returns:
        The voices, as first read.
    """
    held = state.shown_chosen_by
    if held is None:
        held = ChosenBy(
            said=state.own_said,
            decides=mode is CutMode.DECIDE
            and state.check_decides
            and state.floor is not None
            and state.sight is not None,
        )
        state.shown_chosen_by = held
    return held
