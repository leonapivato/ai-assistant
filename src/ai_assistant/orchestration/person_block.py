"""The person block: who an activation is for, and what the models are shown of them.

ADR-0338 §2, §6 and §7, built against :class:`~ai_assistant.core.protocols.PersonModelStore`
and the memory store, with no model call. This module decides *what* the block holds;
understanding and planning each render it into their own data (§7:6), so neither phase
module reads a store for it.

**Whose activation it is** (§2:2-§2:4) is read from the work's three facts, never from
its content (ADR-0292 §5:8) nor from the channel type it came by: a person's where it is
for that person, has no unidentified sender and carries the authority of no more than
one person (ADR-0368 §9:5, :func:`~ai_assistant.orchestration.work_facts.persons_work`),
which the caller reads and hands :meth:`PersonBlocks.assemble`; no person's otherwise,
and then no block is assembled (§2:3). A forward is its forwarder's input, so its work
is its forwarder's (§2:4).

**What the block holds** (§6, §7:1, §7:9). The person's five fields; the kept-in-mind
slot — their pinned memories, oldest pin first, then the memories marked as how they
want to be spoken to, the most recently marked first, each memory once, a pin or mark
showing its chain's current end alone (§4:8, §5:3; ADR-0342 §5:2-§5:5), never a retired
memory as current (ADR-0342 §5:1) — within a character budget
over the wordings it shows, stopping before the first that would exceed it and counting
what it left out (§6:1-§6:2); and their pending suggestions that rest on no outside
content, newest first, up to a count, a pin suggestion's memory only where it is
current. No memory resting on outside content enters the slot (§6:4), and the record
rule (ADR-0217 §2) is applied to the slot's memories and a pin suggestion's, here, as
:func:`~ai_assistant.orchestration.disclosure.admitted_to_understanding` applies it to
recall's records (§6:5). A pin or mark whose memory the store no longer holds is shown
nowhere (§4:10).

**Chosen by the voices of the work's own inputs** (ADR-0410 §2, §3). Where the voices'
ground decides, each field of the profile, each memory of the slot and each pending
suggestion, a pin suggestion's memory with it, is put in front only where it is below none
of the voices the work's own inputs held as the block was assembled, with its sureness and
no link's (:class:`~ai_assistant.orchestration.cut.ChosenBy`), before the slot's budget is
spent: the profile field by field, at each field's latest logged change
(:func:`field_said`), a view of the fields kept counting at their fold
(:func:`chosen_profile`). Where it counts, every item is handed as built, and the block's
event counts what would have been left out.

**A part of the profile is tested at the start** (ADR-0420 §9:5; ADR-0454 §2, §3; ADR-0453
§3:4). Beside the voices, a part is put in front at a work's start only where ADR-0420 §10:4's
test passes for every stamp of its score, against the work's start, its starting privacy, its
requesters and their trust marks (:class:`StartTest`), and passes so without the requesters'
live stamps too, whatever the mode the engine was built in. Every reader of the chosen profile
takes it against the same start: the block's assembly, the name of the person whose place a
work that is no person's is at, and planning's re-read for news. A part it leaves out is said
nothing of, as a field the voices leave out is (ADR-0410 §2:6). Its verdict is held on the one
block the work assembles and lifted there once understanding's ask has answered for the work
(:meth:`PersonBlock.lifted`), so each run is shown, and scores, the profile it is shown
(ADR-0454 §3:3). Pins, style marks and suggestions are not tested (§2:3).

**A chain is walked live read first** (ADR-0342 §5:3). At each memory, a live read
(``get_many``) that returns it current ends the walk there, at the chain's current end;
only where it does not is the memory read through the history read (``get_history``),
after that live read, and the walk goes on to the successor the latest operation naming
one names (§5:2). The history read only says where to look next: whether a memory is
current is the live read's answer alone (ADR-0342 §4:4, §5:1).

**Once per activation, before understanding** (§7:1), and the same block reaches every
planning round, less what :func:`still_held` drops before each one: a memory the memory
store no longer holds (§7:10), which is one the history read no longer returns
(ADR-0342 §5:4).

**A store that cannot be read gives no block**, and the activation goes on without one:
the fault is logged under a fixed event name with a code-owned reason, and never a
field's value or a memory's words (ADR-0275 §8).

**A work's reads and writes go through its sight** (ADR-0383 §7:5, §7:7, §9:1). The
block's assembly, the check before each planning round, a pin or an unpin a work's call
makes, and the person-model store a work reads or writes otherwise, are each of the
stores the composition root's :class:`~ai_assistant.orchestration.bound_stores.BoundStores`
binds to the sight the work carries, handed to each call and never made here (§9:2): a
person, or a memory, its sight does not see is one the store does not hold (§7:2, §8:2).
The owner's panel is the owner's own act (ADR-0385 §3:1): the engine reads and writes it
through :meth:`PersonBlocks.bound`, these blocks over the two stores bound to the owner's
sight. What reads unbound is :attr:`PersonBlocks.store`, handed to the zone picker the Task
Scheduler sensor's push reads (ADR-0383 §7:8), and the calls with no sight of blocks never
bound, which the canonical fake engine makes over its fakes.
"""

from __future__ import annotations

import asyncio
import copy
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import structlog

from ai_assistant.core.errors import MemoryStoreError, PersonModelStoreError
from ai_assistant.core.types import (
    UNKNOWN,
    IdentityKind,
    Memory,
    MemoryStatus,
    PersonModelWriteKind,
    ProfileField,
    RecordHome,
    SuggestionKind,
    identity_kind,
)
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.disclosure import admitted_to_understanding
from ai_assistant.orchestration.said import UNREAD, Recorded, Said
from ai_assistant.orchestration.start_check import score_changes_nothing_at_start

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
    from datetime import datetime

    from ai_assistant.core.protocols import MemoryStore, PersonModelStore
    from ai_assistant.core.types import (
        MemoryRecord,
        PersonModel,
        PersonModelAct,
        PersonModelWrite,
        PersonSuggestion,
        Pin,
        Profile,
        Score,
        Sight,
        Speaker,
        StyleMark,
        Viewers,
    )
    from ai_assistant.orchestration.activation_state import ActivationState
    from ai_assistant.orchestration.bound_stores import Bound
    from ai_assistant.orchestration.cut import ChosenBy
    from ai_assistant.orchestration.disclosure import TurnSupply

__all__ = [
    "KEPT_IN_MIND_CHARS",
    "PLANNING_SUGGESTIONS",
    "ChosenProfile",
    "KeptInMind",
    "PersonBlock",
    "PersonBlocks",
    "PinRefusal",
    "Pinned",
    "ShownSuggestion",
    "StartTest",
    "Unpinned",
    "chosen_profile",
    "field_said",
    "person_requesters",
    "person_zone",
    "start_test",
    "still_held",
]

_log = structlog.get_logger(__name__)

#: ADR-0338 §6:1's budget: the kept-in-mind slot's character bound, measured over the
#: wordings it shows, about 400 tokens. A composition-root constant: the root hands it to
#: :class:`PersonBlocks`.
KEPT_IN_MIND_CHARS: Final = 1600

#: ADR-0338 §7:3's count: how many pending suggestions planning is shown at most, newest
#: first. A composition-root constant, handed to :class:`PersonBlocks`.
PLANNING_SUGGESTIONS: Final = 5


def person_zone(profile: Profile | None, *, stage: str) -> ZoneInfo | None:
    """The person's own zone, or ``None`` where ``Settings.timezone`` governs (ADR-0338 §3:6).

    The one reading of a profile's zone, for every read of time code makes for a person:
    planning's current time (ADR-0307 §6:1) and the quiet windows (ADR-0130 §6:4). Each
    caller holds the hub's default and uses it where this answers ``None``: where the
    profile sets no zone, or there is no profile to read, as for an activation that is no
    person's (§2:3). The store validates a zone on every write (§3:2), so one that does
    not resolve is a store's defect: it is logged under a fixed event name, never with
    the value, and the hub's zone governs.

    Args:
        profile: The person's profile, or ``None`` where there is none to read.
        stage: The caller, named in the log entry of a zone that does not resolve.

    Returns:
        The person's zone; ``None`` where the hub's default governs.
    """
    held = None if profile is None else profile.time_zone
    if held is None:
        return None
    try:
        return ZoneInfo(held)
    except ZoneInfoNotFoundError, ValueError:
        _log.warning("person_zone_unresolved", stage=stage, reason="person_zone")
        return None


def field_said(model: PersonModel) -> dict[ProfileField, Said]:
    """Each field holding a value, at its latest logged change's say and level (ADR-0410 §3:1).

    The change log is in the order written, so a field's last entry is its latest; a field
    holding a value no logged change set is read at the profile's own say and level, and a
    field holding none is absent: it is shown as built (ADR-0338 §3:9).

    Args:
        model: The person's model as the store read it.

    Returns:
        Each field holding a value, with its say and level.
    """
    latest = {change.field: change for change in model.changes}
    profile = model.profile
    said: dict[ProfileField, Said] = {}
    for one in ProfileField:
        if profile.value(one) is None:
            continue
        change = latest.get(one)
        said[one] = Said.of(profile if change is None else change)
    return said


@dataclass(frozen=True, slots=True)
class StartTest:
    """ADR-0420 §9:5's test of a part of a profile, as a work's start hands it.

    ADR-0454 §2:2: a part is put in front at the start only where ADR-0420 §10:4's test passes
    for every stamp of its score, against the work's start, its starting privacy, its
    requesters and their trust marks (:func:`score_changes_nothing_at_start`). ADR-0453 §3:4:
    and not only because the start holds its speaker by a requester's live stamp, so it is
    tested against the start without those stamps too, which is the trigger's score. A stamp
    added to the start can only let a stamp pass, so the second reading decides wherever the
    two differ (ADR-0453 §3's note), and neither moves any score.

    Attributes:
        start: The work's start (``ActivationState.start_score``): its trigger's score with
            its requesters' live stamps.
        trigger: The start without the live stamps: its trigger's score as admitted.
        start_privacy: The work's starting privacy (``ActivationState.starting_privacy``).
        requesters: The work's requesters, each once in their one order.
        trusted: For each person requester, and for no one else, the entities they mark
            trusted, as read where they can be, and none where they cannot (§2:4).
    """

    start: Score
    trigger: Score
    start_privacy: Viewers
    requesters: tuple[Speaker, ...]
    trusted: Mapping[str, frozenset[str]]

    def shows(self, score: Score) -> bool:
        """Whether a part scored ``score`` is put in front at the start (§2:2; ADR-0453 §3:4)."""
        return all(
            score_changes_nothing_at_start(
                score,
                start=start,
                starting_privacy=self.start_privacy,
                requesters=self.requesters,
                trusted=self.trusted,
            )
            for start in (self.start, self.trigger)
        )


def person_requesters(requesters: Sequence[Speaker] | None) -> tuple[str, ...]:
    """The person requesters among ``requesters``, each once, in their order (ADR-0418 §6:4).

    Those whose trust marks the start test is handed (ADR-0454 §2:4).
    """
    return tuple(
        one
        for one in requesters or ()
        if isinstance(one, str) and identity_kind(one) is IdentityKind.PERSON
    )


def start_test(
    state: ActivationState, *, trusted: Mapping[str, Collection[str]] | None
) -> StartTest | None:
    """The test a reader of the chosen profile takes at ``state``'s start, or ``None``.

    ``None`` once understanding's ask has answered for the work, from its re-run's beginning,
    as the keeping's bound is lifted (ADR-0454 §3:2, ADR-0420 §6:5): from then its later
    passes and its re-reads are shown each part its sight holds. Read from a stage alone, once
    the work's turn has set its senders' reads (``ActivationState.start_score``).

    Args:
        state: The work's activation state.
        trusted: Each person requester's trusted entities as the identity store reads them,
            where the caller holds that store and the read did not fail; ``None`` where it
            holds none or the read failed, and each person requester is then given no
            trusted entity (ADR-0454 §2:4). A person requester missing from it is given
            none; no one else is named.

    Returns:
        The test, or ``None``.
    """
    if state.looks_narrower:
        return None
    requesters = state.requesters or (UNKNOWN,)
    held = {} if trusted is None else trusted
    return StartTest(
        start=state.start_score,
        trigger=state.trigger.score,
        start_privacy=state.starting_privacy,
        requesters=requesters,
        trusted={one: frozenset(held.get(one, ())) for one in person_requesters(requesters)},
    )


@dataclass(frozen=True, slots=True)
class ChosenProfile:
    """A profile as a work is shown it without asking, field by field (ADR-0410 §3).

    Attributes:
        profile: The profile handed. As the store holds it where no field it shows is left
            out, or where the voices' ground counts and the start test leaves none out;
            otherwise a view of the fields it shows, each other cleared, at their says and
            levels taken together by the one fold (§3:2). The stored profile is untouched
            (§3:3).
        withheld: The fields left out, by the voices or by the start test, which a stage
            never says are not set (§2:6; ADR-0454 §4:1).
        out: How many fields the voices left out, or would leave out where their ground
            counts (§6:1).
        at_start: The fields ADR-0420 §9:5's test left out at the start (ADR-0454 §2:2),
            among ``withheld``.
        chosen: The view the voices alone put in front, before the start test, where it
            left a field out: what the work is shown once understanding's ask has answered
            (ADR-0454 §3:2); ``None`` where it left none out.
    """

    profile: Profile
    withheld: frozenset[ProfileField] = frozenset()
    out: int = 0
    at_start: frozenset[ProfileField] = frozenset()
    chosen: Profile | None = None


def chosen_profile(
    model: PersonModel,
    by: ChosenBy | None,
    *,
    shows: frozenset[ProfileField] = frozenset(ProfileField),
    start: StartTest | None = None,
) -> ChosenProfile:
    """The profile ``by`` and ``start`` put in front, its fields chosen one by one.

    ADR-0410 §2:2, §3: each field of ``shows`` holding a value is put in front only where its
    say and level (:func:`field_said`) are below none of the voices ``by`` holds. Where the
    voices' ground decides, each left out is cleared, and the view counts at the fields it
    shows (§3:2); where it counts, the profile is handed as built and the fields that would
    be left out are counted (§2:8, §6:1).

    ADR-0454 §2:2, §2:5: beside it, each field of ``shows`` the voices put in front is put in
    front only where ``start`` shows its part (:meth:`StartTest.shows`), whatever the mode;
    each it does not is cleared from the view and withheld, never said to be not set (§4:1).

    Args:
        model: The person's model as the store read it.
        by: The voices the work's items are chosen by; ``None`` chooses nothing, as built.
        shows: The fields the stage shows: every field for a person block; the name alone
            for the name of the person whose place a work that is no person's is at
            (ADR-0375 §6:3), whose view then shows the name alone.
        start: The start test every reader of the chosen profile takes (ADR-0454 §3:1);
            ``None`` tests nothing: a reader with no work's start, or once understanding's
            ask has answered (:func:`start_test`).

    Returns:
        The profile handed, the fields left out, how many the voices left out, and those
        the start test left out.
    """
    voiced = _voiced_profile(model, by, shows)
    if start is None:
        return voiced
    view = voiced.profile
    tested = frozenset(
        one.field for one in view.parts if one.field in shows and not start.shows(one.score)
    )
    if not tested:
        return voiced
    return ChosenProfile(
        profile=view.without(tested),
        withheld=voiced.withheld | tested,
        out=voiced.out,
        at_start=tested,
        chosen=view,
    )


def _voiced_profile(
    model: PersonModel, by: ChosenBy | None, shows: frozenset[ProfileField]
) -> ChosenProfile:
    """The profile ``by`` puts in front, as :func:`chosen_profile` reads the voices."""
    profile = model.profile
    if by is None:
        return ChosenProfile(profile=profile)
    said = {one: held for one, held in field_said(model).items() if one in shows}
    out = frozenset(one for one, held in said.items() if not by.puts_in_front(held))
    if not by.decides or (not out and shows == frozenset(ProfileField)):
        return ChosenProfile(profile=profile, out=len(out))
    # The view leaves out each field not shown and its part, so its score, and the say and
    # level derived from it, are the shown fields' alone (ADR-0419 §2, ADR-0417 §9:2).
    view = profile.without(one for one in ProfileField if one not in said or one in out)
    return ChosenProfile(profile=view, withheld=out, out=len(out))


@dataclass(frozen=True, slots=True)
class KeptInMind:
    """One memory of the kept-in-mind slot, and why it is there (ADR-0338 §6:2).

    Attributes:
        memory: The memory shown: the pinned or marked one, or the current successor
            its chain reached (§4:8).
        pinned: ``True`` for a pinned memory, ``False`` for a style memory.
    """

    memory: Memory
    pinned: bool


@dataclass(frozen=True, slots=True)
class ShownSuggestion:
    """A pending suggestion planning is shown (ADR-0338 §7:3, §7:9).

    Attributes:
        kind: What it proposes.
        field: A field suggestion's field.
        value: A field suggestion's value.
        memory: A pin suggestion's memory, as the memory store holds it.
        recorded_at: When it was recorded.
        score: The suggestion record's score (ADR-0393 §4:1), say and level (ADR-0395
            §4:1), the people, say and level of the block showing it (ADR-0394 §2:1,
            ADR-0395 §5:3); ``None`` for one built without them.
        id: The suggestion record's id, which names its block; ``None`` for one built
            without it.
    """

    kind: SuggestionKind
    recorded_at: datetime
    field: ProfileField | None = None
    value: str | None = None
    memory: Memory | None = None
    score: Recorded | None = None
    id: str | None = None


@dataclass(frozen=True, slots=True)
class PersonBlock:
    """One activation's person block (ADR-0338 §7:1).

    Attributes:
        person_id: Whose.
        profile: Their five fields, each set or not.
        kept: The kept-in-mind slot, in its order: the pinned memories, then the style
            memories.
        left_out: How many memories the budget left out of the slot (§6:2).
        suggestions: The pending suggestions planning is shown, newest first.
        withheld: The fields of the profile the voices of the work's own inputs left out
            (ADR-0410 §3:1), and those the start test left out (:attr:`at_start`), each
            cleared in :attr:`profile`: no stage says such a field is not set (§2:6;
            ADR-0454 §4:1). Empty where nothing was left out.
        slot_withheld: Whether the voices left a memory of the slot out, so no stage says
            the person keeps or pinned nothing (§2:6). ``False`` where they count.
        at_start: The fields ADR-0420 §9:5's test left out at the work's start (ADR-0454
            §2:2), each cleared in :attr:`profile` and among :attr:`withheld`: the test's
            verdict, held on the one block the work assembles (§3:2).
        chosen: The profile the voices alone put in front, which :meth:`lifted` shows;
            ``None`` where the start test left nothing out.
    """

    person_id: str
    profile: Profile
    kept: tuple[KeptInMind, ...] = ()
    left_out: int = 0
    suggestions: tuple[ShownSuggestion, ...] = ()
    withheld: frozenset[ProfileField] = frozenset()
    slot_withheld: bool = False
    at_start: frozenset[ProfileField] = frozenset()
    chosen: Profile | None = None

    def lifted(self) -> PersonBlock:
        """This block with the start test's verdict lifted (ADR-0454 §3:2).

        Once understanding's ask has answered for the work, its later passes and re-reads
        are shown each part its sight holds: the profile the voices put in front, their
        choice as made (ADR-0410 §2:3), and only what they left out withheld. The block
        itself, where nothing was left out at the start.
        """
        if self.chosen is None:
            return self
        return replace(
            self,
            profile=self.chosen,
            withheld=self.withheld - self.at_start,
            at_start=frozenset(),
            chosen=None,
        )

    @property
    def pinned(self) -> tuple[Memory, ...]:
        """The slot's pinned memories: what understanding is shown of it (§7:2)."""
        return tuple(one.memory for one in self.kept if one.pinned)

    @property
    def memories(self) -> tuple[Memory, ...]:
        """Every memory the block shows, in the slot or with a pin suggestion."""
        return (
            *(one.memory for one in self.kept),
            *(one.memory for one in self.suggestions if one.memory is not None),
        )

    @property
    def memory_ids(self) -> frozenset[str]:
        """Every memory the block shows, in the slot or with a pin suggestion."""
        return frozenset(
            {one.memory.id for one in self.kept}
            | {one.memory.id for one in self.suggestions if one.memory is not None}
        )


class PinRefusal(StrEnum):
    """Why a pin was refused before any write (ADR-0338 §4:2, §6:3)."""

    NOT_CURRENT = "not_current"
    """Only a current memory may be pinned (§4:2), and only one of the person's domain
    (ADR-0383 §4:7, §5:2): a memory of another home answers as one not held does."""
    OVER_BUDGET = "over_budget"
    """The pins' wordings, with the new one's, would exceed the slot's budget (§6:3)."""
    UNKNOWN_PERSON = "unknown_person"
    """The person-model store holds no such person."""


@dataclass(frozen=True, slots=True)
class Pinned:
    """What :meth:`PersonBlocks.pin` did: the store's write, or why it was refused first.

    Attributes:
        write: The store's write: ``written``, ``unchanged`` or its own refusal.
        refused: Why the pin was refused before any write.
    """

    write: PersonModelWrite | None = None
    refused: PinRefusal | None = None


@dataclass(frozen=True, slots=True)
class Unpinned:
    """What :meth:`PersonBlocks.unpin` did (ADR-0338 §4:7).

    Attributes:
        showing: How many standing pins showed the memory.
        removed: How many of them were removed.
        refused: The store's refusal that stopped the removal, where one did.
        faulted: Whether a store fault stopped it after a pin was removed.
        unknown_person: Whether the store holds no such person.
    """

    showing: int = 0
    removed: int = 0
    refused: PersonModelWrite | None = None
    faulted: bool = False
    unknown_person: bool = False


class PersonBlocks:
    """Assemble an activation's person block, with no model call (ADR-0338 §7:1).

    **Bound for a work and for the owner's panel** (ADR-0383 §7:7, §9:1; ADR-0385 §3:1).
    Every call that takes a ``sight`` reads and writes the stores the holder binds to it:
    the block's assembly, :meth:`still_held`, :meth:`people`, and a pin, an unpin or a walk
    a work makes. The owner's panel reads and writes through :meth:`bound`, these blocks
    over the same two stores bound to the owner's sight, so its calls with no sight, and
    its :attr:`store` and :attr:`memory`, are bound. On blocks never bound, those are the
    unbound stores: the person-model store the zone picker of the Task Scheduler sensor's
    push reads (ADR-0383 §7:8), and the canonical fake engine's panel over its fakes.
    """

    def __init__(
        self,
        *,
        store: PersonModelStore,
        memory: MemoryStore,
        budget_chars: int = KEPT_IN_MIND_CHARS,
        suggestions: int = PLANNING_SUGGESTIONS,
        stores: BoundStores | None = None,
    ) -> None:
        """Wire the assembly to the two stores it reads and its two bounds.

        Args:
            store: The person-model store.
            memory: The memory store the slot's memories are read from.
            budget_chars: ``KEPT_IN_MIND_CHARS``, §6:1's budget.
            suggestions: ``PLANNING_SUGGESTIONS``, §7:3's count.
            stores: The holder that binds stores for a pass, over these same two stores,
                which a work's calls read through (ADR-0383 §9:1); ``None`` builds one
                over ``store`` and ``memory``, which binds them alike.

        Raises:
            ValueError: If ``budget_chars`` is below 1 or ``suggestions`` below 0.
        """
        if budget_chars < 1:
            msg = "the kept-in-mind slot's budget is at least one character (ADR-0338 §6:1)"
            raise ValueError(msg)
        if suggestions < 0:
            msg = "planning is shown no fewer than no suggestions (ADR-0338 §7:3)"
            raise ValueError(msg)
        self._store = store
        self._memory = memory
        self._stores = stores if stores is not None else BoundStores(memory=memory, people=store)
        self._budget = budget_chars
        self._suggestions = suggestions
        self._pinning: dict[str, asyncio.Lock] = {}

    def bound(self, sight: Sight) -> PersonBlocks:
        """These blocks, every read and write of theirs through stores bound to ``sight``.

        The owner's panel's (ADR-0385 §3:1, §4:1): its :attr:`store` and :attr:`memory`,
        and each call it makes with no sight, read and write the person-model store and
        the memory store the holder binds to ``sight``, so a person or a memory that sight
        does not see is one not held (ADR-0383 §8:2). A copy sharing the holder, the bounds
        and the pinning locks by reference, so a pin on the panel and a pin a work makes
        are still checked under one lock per person.

        Args:
            sight: The owner's sight, made for the one act these blocks serve.

        Returns:
            The bound blocks.
        """
        view = copy.copy(self)
        view._store = self._stores.people(sight)
        view._memory = self._stores.memory(sight)
        return view

    @property
    def store(self) -> PersonModelStore:
        """The person-model store: bound where :meth:`bound` made these blocks.

        Unbound otherwise: what the zone picker of the Task Scheduler sensor's push reads
        (ADR-0383 §7:8). A work reads and writes it through :meth:`people` (§7:5, §7:7).
        """
        return self._store

    @property
    def memory(self) -> MemoryStore:
        """The memory store the slot's memories are read from.

        Bound where :meth:`bound` made these blocks, the owner's panel's.
        """
        return self._memory

    def people(self, sight: Sight) -> Bound[PersonModelStore]:
        """The person-model store bound to ``sight``, a work's (ADR-0383 §7:5, §7:7).

        What a work reads of the person model, and the field a work's ``set_profile``
        writes, through the holder: a person its sight does not see is one the store
        does not hold, read ``None`` and written ``unknown_person``.
        """
        return self._stores.people(sight)

    def _stores_for(self, sight: Sight | None) -> tuple[PersonModelStore, MemoryStore]:
        """The two stores bound to a work's ``sight``; with none, the two these blocks hold.

        Those are the owner's sight's where :meth:`bound` made these blocks.
        """
        if sight is None:
            return self._store, self._memory
        return self._stores.people(sight), self._stores.memory(sight)

    @property
    def budget_chars(self) -> int:
        """The kept-in-mind slot's budget, which a pin is checked against (ADR-0338 §6:3)."""
        return self._budget

    async def pin(
        self,
        person_id: str,
        memory_id: str,
        *,
        act: PersonModelAct,
        score: Score,
        sight: Sight | None = None,
    ) -> Pinned:
        """Pin a current memory where the pins' wordings stay within the budget (§4:2, §6:3).

        The one place a pin is checked and written, for every caller: planning's ``pin``
        under the person's yes, and the panel's (§8:2). The store leaves both checks to
        its caller, against the memory store, before the write (§4:2, §6:3):

        - the memory is read live, and pinned only where it is current;
        - and only where it is of the person's domain: the person-model store holds a pin
          keyed by its person, whose domain is the pin's home (ADR-0383 §5:2), and it
          names the memory in another store file, so this is the writer that refuses a
          memory of another home (§4:7), with nothing written, answering as for a memory
          it does not hold;
        - the wordings of the memories the person's standing pins show in the slot, each
          once, at its chain's current end and not resting on outside content (§4:8,
          §6:4), together with the new one's where it is not among them already, must
          stay within the slot's budget.

        The read, the checks and the write are made under one lock per person, so two
        pins checked at once cannot both pass a budget only one of them fits. The hub is
        one process per data directory, so the lock serializes every caller through this
        assembly. A write the store makes accepts any pending pin suggestion of that
        memory in the same step (§8:8).

        Args:
            person_id: Whose pin.
            memory_id: The memory, by id.
            act: Who pinned it, and how: on the panel, or by a yes.
            score: The pin's score, the act's or the writing work's (ADR-0417 §6's
                ``Pin`` row). The memory it names bounds none of it (ADR-0392 §7:1).
            sight: The sight of the work whose call pins it, which binds every read
                and the write (ADR-0383 §7:5, §7:7): a memory it does not see is one
                not held, refused ``not_current``, and a person it does not see is
                ``unknown_person``. ``None`` for the owner's own act on the panel,
                which reads through the stores of :meth:`bound` blocks.

        Returns:
            The store's write, or why the pin was refused before any write.

        Raises:
            PersonModelStoreError: If the person-model store cannot be read or written.
            MemoryStoreError: If the memory store cannot be read.
            ValueError: If ``memory_id`` is blank.
        """
        people, memory = self._stores_for(sight)
        async with self._pinning.setdefault(person_id, asyncio.Lock()):
            live = await memory.get_many([memory_id])
            record = live.get(memory_id)
            if not isinstance(record, Memory) or record.status is not MemoryStatus.CURRENT:
                return Pinned(refused=PinRefusal.NOT_CURRENT)
            model = await people.read(person_id)
            if model is None:
                return Pinned(refused=PinRefusal.UNKNOWN_PERSON)
            if record.home != RecordHome.person(person_id):
                _log.info("person_pin_refused", stage="person_block", reason="another_home")
                return Pinned(refused=PinRefusal.NOT_CURRENT)
            ends = await self._reached(memory, (pin.memory_id for pin in model.standing_pins))
            shown = {end.id: end for end in ends.values() if not end.rests_on_outside_content}
            shown.setdefault(record.id, record)
            if sum(len(one.content) for one in shown.values()) > self._budget:
                return Pinned(refused=PinRefusal.OVER_BUDGET)
            return Pinned(write=await people.add_pin(person_id, memory_id, act=act, score=score))

    async def unpin(
        self,
        person_id: str,
        memory_id: str,
        *,
        score: Score | None = None,
        sight: Sight | None = None,
    ) -> Unpinned:
        """Remove every standing pin that shows the memory, erasing nothing (§4:7).

        The one place an unpin is resolved and written, for every caller. A memory a pin
        shows is the one it was made on or the current successor its chain reached
        (§4:8), so every standing pin whose memory, or whose chain's current end, is
        ``memory_id`` is removed, under the person's pinning lock. Where one cannot be
        removed after another was, the removal stops there and says how far it got.

        Args:
            person_id: Whose pins.
            memory_id: The memory, by id.
            score: The unpinning write's score, which each pin removed takes with its own
                (ADR-0417 §4:5); ``None`` for nothing added.
            sight: The sight of the work whose call unpins it, which binds every read
                and write (ADR-0383 §7:5, §7:7); ``None`` for the owner's own act on the
                panel, through the stores of :meth:`bound` blocks.

        Returns:
            How many pins showed the memory, how many were removed, and the store's
            refusal or fault that stopped it, where one did.

        Raises:
            PersonModelStoreError: If the person-model store cannot be read, or fails
                before any pin is removed.
            MemoryStoreError: If the memory store cannot be read.
        """
        people, memory = self._stores_for(sight)
        async with self._pinning.setdefault(person_id, asyncio.Lock()):
            model = await people.read(person_id)
            if model is None:
                return Unpinned(unknown_person=True)
            standing = model.standing_pins
            ends = await self._reached(memory, (pin.memory_id for pin in standing))
            showing = [
                pin
                for pin in standing
                if pin.memory_id == memory_id
                or (pin.memory_id in ends and ends[pin.memory_id].id == memory_id)
            ]
            for removed, pin in enumerate(showing):
                try:
                    written = await people.remove_pin(person_id, pin.id, score=score)
                except PersonModelStoreError:
                    if not removed:
                        raise
                    return Unpinned(showing=len(showing), removed=removed, faulted=True)
                if written.kind is PersonModelWriteKind.REFUSED:
                    return Unpinned(showing=len(showing), removed=removed, refused=written)
            return Unpinned(showing=len(showing), removed=len(showing))

    async def current_ends(
        self, memory_ids: Iterable[str], *, sight: Sight | None = None
    ) -> dict[str, Memory]:
        """Each memory's chain's current end, where it has one (ADR-0338 §4:8).

        What a pin or a mark on each of ``memory_ids`` shows, walked as the block walks
        it (ADR-0342 §5:2-§5:3), keyed by the memory the pin or mark was made on. A
        chain that reaches no current memory, or a memory the store no longer holds, is
        absent.

        Args:
            memory_ids: The memories pins or marks were made on.
            sight: The sight of the work that walks them, which binds every read
                (ADR-0383 §7:7); ``None`` for the owner's panel, through the stores of
                :meth:`bound` blocks.

        Returns:
            Each one's current end, by the memory it starts from.

        Raises:
            MemoryStoreError: If the memory store cannot be read.
        """
        return await self._reached(self._stores_for(sight)[1], memory_ids)

    async def still_held(self, block: PersonBlock, *, sight: Sight) -> PersonBlock:
        """:func:`still_held`, over the memory store bound to the work's ``sight`` (§7:10).

        Args:
            block: The work's block, as it stood before this round.
            sight: The sight the work carries (ADR-0383 §7:7).

        Returns:
            The block, its slot and its pin suggestions those still held.
        """
        return await still_held(block, self._stores.memory(sight))

    async def assemble(
        self,
        person_id: str | None,
        *,
        supply: TurnSupply,
        sight: Sight,
        chosen_by: ChosenBy | None = None,
        start: StartTest | None = None,
    ) -> PersonBlock | None:
        """The block for ``person_id``, or ``None`` where there is none to give.

        **Chosen by the voices of the work's own inputs** (ADR-0410 §2:2, §3): each field
        of the profile, each memory of the slot and each pending suggestion, a pin
        suggestion's memory with it, is put in front only where it is below none of
        ``chosen_by``'s voices; chosen once, here, before the slot's budget is spent and
        the suggestions counted, so an item left out takes no room (§2:3). Where the
        voices' ground counts, every item is handed as built, and the event counts what
        would be left out (§2:8, §6:1).

        Args:
            person_id: The activation's person, as
                :func:`~ai_assistant.orchestration.work_facts.persons_work` read it;
                ``None`` for an activation that is no person's, which is given no block
                (§2:3).
            supply: The pass's audience posture, whose predicate the slot's memories
                and a pin suggestion's pass (§6:5).
            sight: The sight the work carries, which binds every read the assembly
                makes (ADR-0383 §7:7): a person it does not see is one the store does
                not hold, and a memory it does not see is shown nowhere (§8:2).
            chosen_by: The voices the block's items are chosen by, fixed on the work's
                state (:func:`~ai_assistant.orchestration.cut.shown_chosen_by`); ``None``
                chooses nothing, and the event counts nothing of them.
            start: The start test each part of the profile takes beside the voices
                (ADR-0454 §2:2, :func:`start_test`); its verdict is held on the block
                (:attr:`PersonBlock.at_start`). ``None`` tests nothing.

        Returns:
            The block; ``None`` for no person, a person the store does not hold, or a
            store that could not be read.
        """
        if person_id is None:
            return None
        people, memory = self._stores_for(sight)
        try:
            model = await people.read(person_id)
            if model is None:
                _log.warning("person_block_unread", stage="person_block", reason="no_person")
                return None
            block, out = await self._assembled(model, supply, memory, chosen_by, start)
        except PersonModelStoreError:
            _log.warning("person_block_unread", stage="person_block", reason="store_fault")
            return None
        except MemoryStoreError:
            _log.warning("person_block_unread", stage="person_block", reason="memory_fault")
            return None
        # ADR-0410 §6:1: how many items the voices left out, by kind, or would leave out
        # where their ground counts (``count``), in numbers alone; ``none`` where no
        # voices were handed, and nothing was chosen.
        _log.info(
            "person_block",
            stage="person_block",
            pinned=len(block.pinned),
            kept=len(block.kept),
            left_out=block.left_out,
            suggestions=len(block.suggestions),
            voices="none" if chosen_by is None else "decide" if chosen_by.decides else "count",
            voices_left_out_fields=out.fields,
            voices_left_out_memories=out.memories,
            voices_left_out_suggestions=out.suggestions,
            start_left_out_fields=len(block.at_start),
        )
        return block

    async def _assembled(
        self,
        model: PersonModel,
        supply: TurnSupply,
        store: Bound[MemoryStore],
        by: ChosenBy | None,
        tested: StartTest | None = None,
    ) -> tuple[PersonBlock, _ChosenOut]:
        # The store reads each in the order made, so its position breaks a tie in time:
        # oldest pin first, and the most recent mark and suggestion first (§6:2, §7:3).
        pins = [pin for _, pin in sorted(enumerate(model.standing_pins), key=_made(_pinned))]
        marks = [
            mark
            for _, mark in sorted(enumerate(model.standing_marks), key=_made(_marked), reverse=True)
        ]
        pending = [
            one
            for _, one in sorted(enumerate(model.suggestions), key=_made(_recorded), reverse=True)
        ]
        suggested = [
            one.proposed.memory_id
            for one in pending
            if one.proposed.kind is SuggestionKind.PIN and one.proposed.memory_id is not None
        ]
        reached = await self._reached(
            store, [*(pin.memory_id for pin in pins), *(mark.memory_id for mark in marks)]
        )
        held = await store.get_many(list(dict.fromkeys(suggested))) if suggested else {}
        candidates: list[KeptInMind] = []
        seen: set[str] = set()
        for start, pinned in [
            *((pin.memory_id, True) for pin in pins),
            *((mark.memory_id, False) for mark in marks),
        ]:
            memory = reached.get(start)
            if memory is None or memory.id in seen or memory.rests_on_outside_content:
                continue
            seen.add(memory.id)
            candidates.append(KeptInMind(memory=memory, pinned=pinned))
        admitted = {
            one.id for one in admitted_to_understanding(supply, [one.memory for one in candidates])
        }
        slot = [one for one in candidates if one.memory.id in admitted]
        # ADR-0410 §2:2, §2:3: chosen before the budget is spent, so one left out takes no
        # room; where the voices' ground counts, every one is handed and counted.
        chosen = [one for one in slot if _shows(by, Said.of(one.memory))]
        kept, left_out = self._budgeted(chosen if by is None or by.decides else slot)
        profile = chosen_profile(model, by, start=tested)
        suggestions, suggestions_out = self._shown(pending, held, supply, by)
        block = PersonBlock(
            person_id=model.person.id,
            profile=profile.profile,
            kept=kept,
            left_out=left_out,
            suggestions=suggestions,
            withheld=profile.withheld,
            slot_withheld=by is not None and by.decides and len(chosen) < len(slot),
            at_start=profile.at_start,
            chosen=profile.chosen,
        )
        return block, _ChosenOut(
            fields=profile.out, memories=len(slot) - len(chosen), suggestions=suggestions_out
        )

    def _budgeted(self, candidates: Sequence[KeptInMind]) -> tuple[tuple[KeptInMind, ...], int]:
        """The slot within the budget, and how many it left out (ADR-0338 §6:1-§6:2)."""
        spent = 0
        for index, one in enumerate(candidates):
            spent += len(one.memory.content)
            if spent > self._budget:
                return tuple(candidates[:index]), len(candidates) - index
        return tuple(candidates), 0

    def _shown(
        self,
        pending: Sequence[PersonSuggestion],
        held: Mapping[str, MemoryRecord],
        supply: TurnSupply,
        by: ChosenBy | None,
    ) -> tuple[tuple[ShownSuggestion, ...], int]:
        """The pending suggestions §7:9 admits, newest first, up to the count (§7:3).

        Each chosen by ``by`` before it is counted (ADR-0410 §2:2, §2:3), a pin
        suggestion's memory with it; with how many admitted it left out, or would where
        the voices' ground counts.
        """
        admitted: list[ShownSuggestion] = []
        for one in pending:
            proposed = one.proposed
            if proposed.kind is SuggestionKind.FIELD:
                if proposed.rests_on_outside_content:
                    continue
                admitted.append(
                    ShownSuggestion(
                        kind=proposed.kind,
                        recorded_at=one.recorded_at,
                        field=proposed.field,
                        value=proposed.value,
                        score=Recorded.of(one),
                        id=one.id,
                    )
                )
                continue
            record = held.get(proposed.memory_id or "")
            if (
                not isinstance(record, Memory)
                or record.status is not MemoryStatus.CURRENT
                or record.rests_on_outside_content
                or not admitted_to_understanding(supply, [record])
            ):
                continue
            admitted.append(
                ShownSuggestion(
                    kind=proposed.kind,
                    recorded_at=one.recorded_at,
                    memory=record,
                    score=Recorded.of(one),
                    id=one.id,
                )
            )
        chosen = [one for one in admitted if _suggestion_shows(by, one)]
        handed = chosen if by is None or by.decides else admitted
        return tuple(handed[: self._suggestions]), len(admitted) - len(chosen)

    @staticmethod
    async def _reached(memory: MemoryStore, starts: Iterable[str]) -> dict[str, Memory]:
        """Each start's chain's current end, where it has one (ADR-0342 §5:2-§5:3).

        A pin or mark on a memory that is ended or wrong and names a successor shows the
        successor, followed to a current memory; a chain that reaches no current memory,
        or a memory the store no longer holds, shows nothing (ADR-0338 §4:8, §4:10).

        At each memory a chain reaches, the live read is asked first, and where it
        returns the memory current, the walk ends there. Only the memories it does not
        return are read through the history read, made after it, so a memory retired
        between the two is read retired and its successor is followed rather than lost
        (ADR-0342 §5:3's order). The walk ends with no current memory where the history
        read omits the memory, where its record names no successor, or where the
        successor is one this chain has already reached, and at no other length: each
        step adds a memory the chain had not reached, so the walk ends however long the
        chain. The chains are walked together: one live read per step, and one history
        read where that live read missed.

        A live read returning a memory whose status is not current, a state the writer
        never builds (a retired memory's window is closed, ADR-0328 §3:4, §5:9), is
        taken as a miss, so even then no retired memory is shown as current (ADR-0342
        §5:1). ``memory`` is the store bound to a work's sight, or the one the owner's
        panel's :meth:`PersonBlocks.bound` blocks hold (:meth:`PersonBlocks.current_ends`).
        """
        at = {start: start for start in dict.fromkeys(starts)}
        reached: dict[str, Memory] = {}
        visited: dict[str, set[str]] = {start: {start} for start in at}
        while at:
            live = await memory.get_many(list(dict.fromkeys(at.values())))
            missed: dict[str, str] = {}
            for start, memory_id in at.items():
                record = live.get(memory_id)
                if isinstance(record, Memory) and record.status is MemoryStatus.CURRENT:
                    reached[start] = record
                else:
                    missed[start] = memory_id
            if not missed:
                break
            history = await memory.get_history(list(dict.fromkeys(missed.values())))
            following: dict[str, str] = {}
            for start, memory_id in missed.items():
                retired = history.get(memory_id)
                if retired is None:
                    continue
                successor = _successor(retired)
                if successor is None or successor in visited[start]:
                    continue
                visited[start].add(successor)
                following[start] = successor
            at = following
        return reached


@dataclass(frozen=True, slots=True)
class _ChosenOut:
    """How many items of each kind the voices left out, or would (ADR-0410 §6:1)."""

    fields: int = 0
    memories: int = 0
    suggestions: int = 0


def _shows(by: ChosenBy | None, said: Said) -> bool:
    """Whether ``by`` puts an item of ``said`` in front: every item, where it is ``None``.

    Read for what would be left out whatever the mode; the caller hands every item where
    the voices' ground counts.
    """
    return by is None or by.puts_in_front(said)


def _suggestion_shows(by: ChosenBy | None, one: ShownSuggestion) -> bool:
    """Whether ``by`` puts a suggestion in front: it, and a pin suggestion's memory with it."""
    score = one.score
    return _shows(by, UNREAD if score is None else score.said) and (
        one.memory is None or _shows(by, Said.of(one.memory))
    )


def _made[R](when: Callable[[R], datetime]) -> Callable[[tuple[int, R]], tuple[datetime, int]]:
    """A sort key: a record's instant, then its place in the order the store made it."""
    return lambda pair: (when(pair[1]), pair[0])


def _pinned(pin: Pin) -> datetime:
    return pin.pinned_at


def _marked(mark: StyleMark) -> datetime:
    return mark.marked_at


def _recorded(suggestion: PersonSuggestion) -> datetime:
    return suggestion.recorded_at


def _successor(record: Memory) -> str | None:
    """The successor the latest operation in the memory's log naming one names (ADR-0342 §5:2).

    A memory may be retired twice, ended and later marked wrong (ADR-0328 §5:7), and
    each may name a successor or none: the latest that names one governs, so a later
    retirement naming none leaves an earlier one's successor standing.
    """
    for operation in reversed(record.operations):
        if operation.successor is not None:
            return operation.successor
    return None


async def still_held(block: PersonBlock, memory: Bound[MemoryStore]) -> PersonBlock:
    """The block less every memory the memory store no longer holds (ADR-0338 §7:10).

    Read before each planning round, the first included, so a memory forgotten while
    the activation runs reaches no later request. The store holds a memory exactly
    where the history read returns it (ADR-0342 §5:4), so a memory forgotten or past
    its ``expires_at`` is dropped, and one retired since the block was assembled is
    not: the block is assembled once (§7:1), and this check walks no chain. A memory
    store that cannot be read leaves the block's fields and no memory of it, so nothing
    forgotten can slip through a failed check.

    Args:
        block: The activation's block, as it stood before this round.
        memory: The memory store bound to the work's sight (ADR-0383 §7:7), which
            :meth:`PersonBlocks.still_held` hands it.

    Returns:
        The block, its slot and its pin suggestions those still held.
    """
    ids = sorted(block.memory_ids)
    if not ids:
        return block
    try:
        held = set(await memory.get_history(ids))
    except MemoryStoreError:
        _log.warning("person_block_unread", stage="person_block", reason="memory_fault")
        held = set()
    if held.issuperset(ids):
        return block
    return replace(
        block,
        kept=tuple(one for one in block.kept if one.memory.id in held),
        suggestions=tuple(
            one for one in block.suggestions if one.memory is None or one.memory.id in held
        ),
    )
