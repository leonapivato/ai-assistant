"""The canonical ``StoryStore`` fake (ADR-0289 §1, ADR-0300 §3, ADR-0303 §§2-8).

The triad's third artifact. A non-persistent store over dictionaries, holding every
clause the SQLite store holds and refusing everything it refuses, so a consumer
verified against this one is verified against the contract rather than against a
convenience: the clean view and the change log, the five membership reads, merge,
split and move with their exceptions and the notes they carry, logged on both stories
by a split or a move (ADR-0304 §9), a move of notes alone, the loop refusal,
each story's notes and summary — its summary with its mark, its version log, every
summary a later write replaced, kept and read by its version (ADR-0347 §2), and what
is pending on it — and the decisions on flags, written as ``decided`` lines
with the change they record (ADR-0302 §§2-4), ``left`` or ``not_applied`` where none
changed (ADR-0303 §8), and a summary write refused over what its story does not hold
(ADR-0302 §7). Each story, note and summary version carries one score (ADR-0417 §6's
rows), the one its minting write hands it, refused with ``ValueError`` before any check or
write where ``checked_stamps`` refuses it, as the durable store refuses it: a summary
version takes its draft's with those of each note it takes in, each version its run read
and the version it replaces. A story's score is its creating write's (ruling A7, ADR-0433):
a later write adds no speaker, narrowing its privacy alone with ``narrowed_to``, as the
durable store does: a split's new story takes its source's narrowed to the split's rule's
privacy, a merge's target is narrowed to the absorbed story's privacy, a story given a
story member to the member's, each story holding a narrowed story narrowed in turn
(ADR-0390 §5:5), and every other write that changes a story to its rule's privacy; a
note's write leaves its story's score as it is. A story's home, and every built
field, is derived from its score (§9:2). A write naming a story of another home than the
story it mints or writes, as a member or as the other side of a merge or a move, is
refused ``another_home`` and writes nothing (ADR-0383 §4:7).

**Bound to a sight** (ADR-0383 §7), a fake is a copy sharing this one's records by
reference, with the sight set; it withholds, whatever mode it was built in (ADR-0420
§6:10). A story is held where its sight sees it by its score's stamps (ADR-0420 §6:7), with
every note, summary, version, log line and member of it (§3:2), and a story it does not
hold answers every member as one never written, as the durable store does. A ``covers``
bound among the sight's bounds is decided by the same predicate as every other, for a
story and for each note and version by its own stamps (ADR-0442 §10:2; ADR-0455 §3:4).
A version it does not hold took nothing in for it, so a held note or episode only such a
version took in is pending for it, as the durable store reads it (ADR-0452 §2:2).

**Atomic by construction.** Every write computes its refusal and applies its changes
with no ``await`` in between, so on one event loop a write is never interleaved with
another — the property the durable store buys with one transaction. A merge whose
result would close a loop is applied to a copy and discarded, so a refused write
leaves nothing behind.

**One counter for the notes' and the summary's records**, as the durable store keeps: a note's
identity, a version's, and the moment a note or an activation member became pending
on a story are drawn from it, and a summary read reports it as its ``as_of``, as
:meth:`FakeStoryStore.position` does without naming a story (ADR-0347 §2:5).
"""

from __future__ import annotations

import copy
import functools
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, final
from uuid import uuid4

from pydantic import TypeAdapter

from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.errors import StoryStoreError
from ai_assistant.core.types import (
    DEFAULT_PAGE_SIZE,
    STORY_ID_PREFIX,
    STORY_SUMMARY_CAP_CHARS,
    ExportedStory,
    Identifier,
    RecordHome,
    Score,
    SightMode,
    StoryActor,
    StoryChange,
    StoryDecision,
    StoryEntry,
    StoryExport,
    StoryFirstNote,
    StoryFlagName,
    StoryHeader,
    StoryLogLine,
    StoryLogPage,
    StoryMember,
    StoryMemberKind,
    StoryNote,
    StoryNoteAuthor,
    StoryNoteId,
    StoryNoteList,
    StoryNoteOutcome,
    StoryOutcome,
    StoryPage,
    StoryRefusal,
    StoryRefusalReason,
    StorySummary,
    StorySummaryDraft,
    StorySummaryOutcome,
    StorySummaryRefusal,
    StorySummaryRefusalReason,
    StorySummaryState,
    StorySummaryVersion,
    StorySummaryVersionList,
    StoryViewPage,
    check_story_as_of,
    check_story_page,
    check_story_version,
    checked_stamps,
    derived_home,
    home_may_be_written,
    narrowed_to,
    narrowed_to_the_meet,
    privacy_of,
    scores_together,
    story_members,
    story_note_ids,
)
from ai_assistant.testing.scores import home_stamps

if TYPE_CHECKING:
    from collections.abc import Callable

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.types import Sight, Viewers

__all__ = ["FakeStoryStore"]


_IDENTIFIER: TypeAdapter[str] = TypeAdapter(Identifier)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _checked_id(value: object) -> str:
    if not isinstance(value, str):
        msg = f"a story id must be a string, got {type(value).__name__}"
        raise ValueError(msg)
    return _IDENTIFIER.validate_python(value)


def _checked_write(actor: object, trigger: object) -> tuple[StoryActor, str | None]:
    if not isinstance(actor, str):
        msg = f"a story actor must be a StoryActor, got {type(actor).__name__}"
        raise ValueError(msg)
    return StoryActor(actor), None if trigger is None else _checked_id(trigger)


def _unique[T](items: Sequence[T]) -> list[T]:
    return list(dict.fromkeys(items))


def _story_members(members: Sequence[StoryMember]) -> list[str]:
    """The stories ``members`` names as members, each once, in the order given."""
    return _unique([one.id for one in members if one.kind is StoryMemberKind.STORY])


def _checked_score(score: object) -> Score:
    """A score a write may store (ADR-0417 §10:1), else this store's ``ValueError``."""
    try:
        return checked_stamps(score)
    except TypeError as exc:
        raise ValueError(str(exc)) from exc


def _minting_score(score: object) -> Score:
    """A create's score, refused where it derives a home no write may carry (§6:2)."""
    checked = _checked_score(score)
    home = derived_home(checked)
    if not home_may_be_written(home):
        msg = f"a {home.kind} home is one no write may carry (ADR-0383 §2:3)"
        raise ValueError(msg)
    return checked


def _answers(answers: object) -> StoryFlagName | None:
    """Snapshot the flag a write answers by revalidation, or ``None`` for none."""
    if answers is None:
        return None
    if not isinstance(answers, StoryFlagName):
        msg = f"a write answers a StoryFlagName, got {type(answers).__name__}"
        raise ValueError(msg)
    return StoryFlagName.model_validate(answers.model_dump())


def _grouping(members: Sequence[StoryMember], answers: StoryFlagName | None) -> None:
    """Refuse an activation member on a create or a link answering a flag (ADR-0302 §4:3)."""
    if answers is not None and any(m.kind is not StoryMemberKind.STORY for m in members):
        msg = "a create or a link answering a flag names story members only"
        raise ValueError(msg)


# The notes' and the summary's argument checks and the cap rule, held here as the
# durable store holds its own: they are the contract's admission rules, not semantics
# intrinsic to the types (ADR-0016 §2), and the conformance suite keeps the two copies
# in step.


@dataclass(frozen=True, slots=True)
class _NoteArgs:
    """A note an append or a create writes, checked, before the store gives it its id."""

    text: str
    author: StoryNoteAuthor
    written_during: str | None
    outside: bool
    score: Score


def _note_args(
    text: object,
    *,
    author: object,
    written_during: object,
    outside: object,
    score: object,
) -> _NoteArgs:
    """Check a note an append writes; nothing writes one as ``tidy_up`` (ADR-0303 §2:1).

    Nor a score ``checked_stamps`` refuses (ADR-0417 §10:1).
    """
    checked_score = _checked_score(score)
    if not isinstance(author, str):
        msg = f"a note's author must be a StoryNoteAuthor, got {type(author).__name__}"
        raise ValueError(msg)
    if StoryNoteAuthor(author) is StoryNoteAuthor.TIDY_UP:
        msg = "the tidy-up writes no note"
        raise ValueError(msg)
    checked = StoryNote(
        note_id=1,
        text=text,  # type: ignore[arg-type]  # validated by the model, which is the point
        author=StoryNoteAuthor(author),
        written_during=written_during,  # type: ignore[arg-type]  # validated by the model
        outside=outside,  # type: ignore[arg-type]  # validated by the model
        written_at=datetime(1970, 1, 1, tzinfo=UTC),
        score=checked_score,
    )
    return _NoteArgs(
        text=checked.text,
        author=checked.author,
        written_during=checked.written_during,
        outside=checked.outside,
        score=checked_score,
    )


def _first_notes(notes: object) -> tuple[_NoteArgs, ...]:
    """Check a create's first notes, each as :func:`_note_args` checks an append's.

    Raises:
        ValueError: If ``notes`` is a string or not a sequence, holds anything that is
            not a :class:`StoryFirstNote`, or holds a note an append would refuse.
    """
    if isinstance(notes, str | bytes) or not isinstance(notes, Sequence):
        msg = "a story's first notes must be a sequence of StoryFirstNote"
        raise ValueError(msg)
    checked: list[_NoteArgs] = []
    for note in notes:
        if not isinstance(note, StoryFirstNote):
            msg = f"a story's first note must be a StoryFirstNote, got {type(note).__name__}"
            raise ValueError(msg)
        # Read as any other field is: one built round validation, with none, is refused
        # as a score no write may store.
        checked.append(
            _note_args(
                note.text,
                author=note.author,
                written_during=note.written_during,
                outside=note.outside,
                score=note.__dict__.get("score"),
            )
        )
    return tuple(checked)


def _summary_draft(story_id: str, draft: object) -> StorySummaryDraft:
    """Snapshot a summary write's draft, refusing a flag or a summary read naming its story."""
    if not isinstance(draft, StorySummaryDraft):
        msg = f"a summary write takes a StorySummaryDraft, got {type(draft).__name__}"
        raise ValueError(msg)
    _checked_score(draft.__dict__.get("score"))
    snapshot = StorySummaryDraft.model_validate(draft.model_dump())
    if any(flag.story == story_id for flag in snapshot.flags):
        msg = "a flag names another story, never the one whose summary it is raised on"
        raise ValueError(msg)
    if any(read.story == story_id for read in snapshot.read_pages):
        msg = "a summary version read is another story's, never the one whose summary is written"
        raise ValueError(msg)
    return snapshot


def _leave_outcome(outcome: object) -> StoryDecision:
    """The outcome a ``leave_flag`` records: ``left`` or ``not_applied`` (ADR-0303 §8)."""
    if not isinstance(outcome, str):
        msg = f"a decision's outcome must be a StoryDecision, got {type(outcome).__name__}"
        raise ValueError(msg)
    checked = StoryDecision(outcome)
    if checked not in {StoryDecision.LEFT, StoryDecision.NOT_APPLIED}:
        msg = "leave_flag records left or not_applied, the outcomes that change no story"
        raise ValueError(msg)
    return checked


def _move_members(source: str, target: str, members: object) -> tuple[StoryMember, ...]:
    """Snapshot a move's members: activation members, between two stories."""
    if source == target:
        msg = "a move is from one story to another"
        raise ValueError(msg)
    named = story_members(members)
    if any(member.kind is not StoryMemberKind.ACTIVATION for member in named):
        msg = "a move carries activation members only"
        raise ValueError(msg)
    return named


def _note_not_held(
    source: str, actor: StoryActor, named: Sequence[int], carried: Sequence[int]
) -> StoryRefusal | None:
    """Refuse a planning split or move naming a note ``source`` does not hold (ADR-0307 §5:4)."""
    if actor is not StoryActor.PLANNING or len(carried) == len(set(named)):
        return None
    return StoryRefusal(reason=StoryRefusalReason.NOTE_NOT_HELD, story_id=source)


def _notes_refusal(
    source: str,
    actor: StoryActor,
    named: Sequence[int],
    carried: Sequence[int],
    *,
    members: Sequence[StoryMember],
) -> StoryRefusal | None:
    """A move's refusal over the notes it names: ``note_not_held``, then ``no_notes``.

    ADR-0307 §5:4 refuses a planning move naming a note the story does not hold;
    ADR-0304 §9:3 refuses a note move whose story holds none of the notes it names.
    """
    if refused := _note_not_held(source, actor, named, carried):
        return refused
    if not members and not carried:
        return StoryRefusal(reason=StoryRefusalReason.NO_NOTES, story_id=source)
    return None


def _summary_size(draft: StorySummaryDraft) -> int:
    """The characters counted against the cap: every line (ADR-0303 §4:5)."""
    return sum(len(line.text) for line in draft.lines)


@dataclass
class _Story:
    """One story's own record: its header fields and its ordered entries.

    ``pending`` holds its activation members pending on it, by activation id, with
    the counter's reading when each became pending.
    """

    created_seq: int
    created_at: datetime
    score: Score
    merged_into: str | None = None
    entries: dict[StoryMember, StoryEntry] = field(default_factory=dict)
    pending: dict[str, int] = field(default_factory=dict)

    @property
    def home(self) -> RecordHome:
        """The home its score derives (ADR-0417 §9:2)."""
        return derived_home(self.score)


@dataclass
class _Held:
    """A note, the story holding it, and since when it is pending there, if it is."""

    note: StoryNote
    story_id: str
    pending_since: int | None


@dataclass
class _State:
    """Everything the store holds, copied whole for a write that may be refused."""

    sequence: int = 0
    tick: int = 0
    stories: dict[str, _Story] = field(default_factory=dict)
    log: list[StoryLogLine] = field(default_factory=list)
    notes: dict[int, _Held] = field(default_factory=dict)
    summaries: dict[str, StorySummary] = field(default_factory=dict)
    #: Every summary written, the current ones included, by the version that wrote it,
    #: with its story (ADR-0347 §2): never changed and never removed.
    kept: dict[int, tuple[str, StorySummary]] = field(default_factory=dict)
    versions: list[tuple[str, StorySummaryVersion]] = field(default_factory=list)


@dataclass
class _Shared:
    """The state every binding of one fake reads and writes, by reference.

    A merge replaces the state whole once it has applied to a copy, so the bindings
    share this holder rather than the state itself.
    """

    state: _State


def _changing_score(score: object) -> Score | None:
    """The score a changing write's rule gives, checked, or ``None`` where it gives none."""
    return None if score is None else _checked_score(score)


def _narrow_each(state: _State, score: Score | None, *stories: str) -> None:
    """Narrow each story named to ``score``'s privacy, where a changing write gives one."""
    if score is not None:
        viewers = privacy_of(score)
        for story_id in stories:
            _narrow(state, story_id, viewers)


def _narrow(state: _State, story_id: str, viewers: Viewers) -> None:
    """Narrow ``story_id``'s privacy to ``viewers``, and each story that names it.

    Ruling A7, ADR-0390 §5:5, as the durable store narrows: a stamp under each speaker the
    story already holds (``narrowed_to``), no speaker added, so its derived home stays;
    each story holding a narrowed story is narrowed to that story's privacy, and so on up.
    A narrowing that adds a stamp is kept, its privacy unchanged included (ADR-0433 §2:1);
    one that adds none changes nothing further.
    """
    pending = [(story_id, viewers)]
    while pending:
        current, narrower = pending.pop()
        story = state.stories.get(current)
        if story is None:
            continue
        narrowed = narrowed_to(story.score, narrower)
        if narrowed == story.score:
            continue
        privacy = privacy_of(narrowed)
        story.score = narrowed
        held = StoryMember(kind=StoryMemberKind.STORY, id=current)
        pending.extend(
            (holder, privacy) for holder, one in state.stories.items() if held in one.entries
        )


def _written_from(
    state: _State, story_id: str, draft: StorySummaryDraft
) -> list[StoryNote | StorySummaryVersion]:
    """The records a summary version is written from (ADR-0417 §6's row).

    Each note the draft names as taken in that the story holds, each summary version it
    names as read, and the story's newest version, the one the write replaces: whose
    scores it takes with its draft's.
    """
    held: list[StoryNote | StorySummaryVersion] = [
        one.note
        for note_id in _unique(draft.took_in_notes)
        if (one := state.notes.get(note_id)) is not None and one.story_id == story_id
    ]
    read = {(one.story, one.version) for one in draft.read_pages}
    own = [version for sid, version in state.versions if sid == story_id]
    if own:
        read.add((story_id, max(one.version for one in own)))
    held.extend(v for sid, v in state.versions if (sid, v.version) in read)
    return held


def _not_held(
    state: _State,
    story_id: str,
    draft: StorySummaryDraft,
    sees: Callable[[StoryNote], bool],
) -> StorySummaryRefusal | None:
    """The first thing a draft takes in that its story does not hold (ADR-0302 §7).

    The episodes taken in, then the notes taken in, each against what the story holds
    as the write runs.
    """
    entries = state.stories[story_id].entries
    for activation in draft.took_in_episodes:
        if StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation) not in entries:
            return StorySummaryRefusal(
                reason=StorySummaryRefusalReason.NOT_HELD, story_id=story_id, activation=activation
            )
    for note_id in draft.took_in_notes:
        held = state.notes.get(note_id)
        # ADR-0452 §2:3: a note ``sees`` does not see is not held, in the same one pass,
        # so the note named is the first not held, as the durable store names it.
        if held is None or held.story_id != story_id or not sees(held.note):
            return StorySummaryRefusal(
                reason=StorySummaryRefusalReason.NOT_HELD, story_id=story_id, note=note_id
            )
    return None


def _draft_home_refusal(
    state: _State, story_id: str, draft: StorySummaryDraft
) -> StorySummaryRefusal | None:
    """A story of another home than ``story_id`` the draft names (ADR-0383 §4:7).

    The flags' stories first, then the summary versions read, each already found held;
    each named story's own home is compared, never followed through its merges.
    """
    home = state.stories[story_id].home
    named = [flag.story for flag in draft.flags if flag.story is not None]
    for other in [*named, *(read.story for read in draft.read_pages)]:
        if state.stories[other].home != home:
            return StorySummaryRefusal(
                reason=StorySummaryRefusalReason.ANOTHER_HOME, story_id=other
            )
    return None


@dataclass(frozen=True)
class _Stamp:
    actor: StoryActor
    trigger: str | None
    at: datetime


class _Refused(Exception):  # noqa: N818 — a control-flow signal, not an error a caller sees
    def __init__(self, refusal: StoryRefusal) -> None:
        super().__init__(refusal.reason.value)
        self.refusal = refusal


def _tick(state: _State) -> int:
    state.tick += 1
    return state.tick


@final
class FakeStoryStore:
    """A non-persistent, conforming ``StoryStore`` test double.

    Structurally implements :class:`~ai_assistant.core.protocols.StoryStore`.
    """

    def __init__(
        self,
        *,
        now: Clock = _utcnow,
        new_id: Callable[[], str] = lambda: uuid4().hex,
        sight_mode: SightMode = SightMode.COUNT,  # noqa: ARG002 — read by nothing (ADR-0420 §6:10)
    ) -> None:
        """Build an empty store.

        Args:
            now: The clock every change is stamped with, guarded as the durable
                store's is.
            new_id: The source a minted story id's suffix is drawn from.
            sight_mode: Read by nothing from ADR-0420's PI-a (§6:10): one bound to a
                sight withholds, whatever it is; the last lane removes it.
        """
        self._clock = checked_clock(now, owner="FakeStoryStore")
        self._new_id = new_id
        self._sight: Sight | None = None
        self._shared = _Shared(state=_State())

    @property
    def _state(self) -> _State:
        return self._shared.state

    @_state.setter
    def _state(self, state: _State) -> None:
        self._shared.state = state

    # --- a sight (ADR-0383 §7, §8, §11) ----------------------------------------

    def bound(self, sight: Sight) -> FakeStoryStore:
        """This fake, bound to ``sight`` (ADR-0383 §7:1); the Protocol states the rest.

        A shallow copy sharing every piece of this fake's state by reference, with the
        sight set: the meet of the one it was already bound to, where it was (§6:6).

        It withholds, whatever mode it was built in (ADR-0420 §6:10).

        Raises:
            ValueError: If this fake is already bound to a sight of another reader or
                activation.
        """
        view = copy.copy(self)
        view._sight = sight if self._sight is None else self._sight.meet(sight)
        return view

    def set_story_home(self, story_id: Identifier, home: RecordHome) -> None:
        """Give a stored story a score deriving another home, writing nothing else: **test-only**.

        It stands in for a file written before the store refused a name across homes
        (ADR-0383 §4:7), such as a flag whose stories span two homes, which no write of
        the Protocol can make, since no write changes a story's home (§4:6). No
        production code calls it; it is no member of the Protocol.

        Raises:
            KeyError: If the fake stores no story ``story_id``.
        """
        self._state.stories[story_id].score = home_stamps(home)

    def _withholds(self) -> bool:
        return self._sight is not None

    def _holds(self, story: _Story) -> bool:
        """Whether this fake, as bound, holds ``story`` (§7:2, §3:2).

        By its score's stamps (ADR-0420 §6:7); its log lines and member entries with it
        (ADR-0442 §9:5), and a note or a version only where :meth:`_sees_note` or
        :meth:`_sees_version` also holds.
        """
        if self._sight is None:
            return True
        return self._sight.sees(story.score)

    def _sees_note(self, note: StoryNote, story_id: str) -> bool:
        """Whether this fake, as bound, sees a held story's note by its own stamps.

        A note carries a score of its own (ADR-0417 §6), seen as every stamped record is
        (ADR-0452 §2:1; ADR-0420 §6:7, §11:2); no store records a note as made by an
        activation (ADR-0383 §7:4). Under ``export_domain``'s domain bound it goes with
        its story, by the story's derived home (ADR-0456 §2:1, ``Sight.sees_carried``).
        """
        if self._sight is None:
            return True
        return self._sight.sees_carried(note.score, self._story_home(story_id))

    def _story_home(self, story_id: str) -> RecordHome | None:
        """The home a story's score derives, which a carried record is placed by."""
        story = self._state.stories.get(story_id)
        if story is None:
            return None
        try:
            return derived_home(story.score)
        except ValueError:
            return None

    def _sees_version(self, story_id: str, version: int) -> bool:
        """Whether this fake, as bound, sees a held story's version, and the summary it wrote.

        By the version's own score (ADR-0417 §6, ADR-0420 §6:7); a summary is its version's
        text and holds none. A summary no version records is held by no bound fake
        (ADR-0452 §2:1). Under ``export_domain``'s domain bound, by its story's derived
        home (ADR-0456 §2:1).
        """
        if self._sight is None:
            return True
        sight = self._sight
        home = self._story_home(story_id)
        return any(
            sid == story_id and one.version == version and sight.sees_carried(one.score, home)
            for sid, one in self._state.versions
        )

    def _pending(
        self,
        state: _State,
        story_id: str,
        stored: bool,
        *,
        note: int | None = None,
        episode: str | None = None,
    ) -> bool:
        """Whether a held note or activation member is pending on ``story_id``, as read here.

        ``stored`` is whether it is pending store-wide. Unbound, that alone, as the durable
        store reads its column. Bound, a version the sight does not hold is one never
        written (ADR-0452 §2:2), so it took nothing in for that sight: the record is
        pending where ``stored`` says so, and also where the version that took in its
        present stay, the newest of the story's versions naming it, is not one the sight
        holds, or where no version names it (ADR-0300 §3:8).
        """
        if stored or self._sight is None:
            return stored
        took = [
            one.version
            for sid, one in state.versions
            if sid == story_id
            and (note in one.took_in_notes if note is not None else episode in one.took_in_episodes)
        ]
        return not took or not self._sees_version(story_id, max(took))

    def _story(self, state: _State, story_id: str) -> _Story | None:
        """The story ``story_id`` names where this fake, as bound, holds it; else ``None``."""
        story = state.stories.get(story_id)
        return story if story is not None and self._holds(story) else None

    # --- internals -----------------------------------------------------------

    def _now(self) -> datetime:
        try:
            return self._clock()
        except ClockReadingError as exc:
            raise StoryStoreError(str(exc)) from exc

    def _stamp(self, actor: StoryActor, trigger: str | None) -> _Stamp:
        return _Stamp(actor=actor, trigger=trigger, at=self._now())

    @staticmethod
    def _header_of(story_id: str, story: _Story) -> StoryHeader:
        return StoryHeader(
            story_id=story_id,
            created_at=story.created_at,
            merged_into=story.merged_into,
            score=story.score,
        )

    def _story_refusal(self, state: _State, story_id: str) -> StoryRefusal | None:
        story = self._story(state, story_id)
        if story is None:
            return StoryRefusal(reason=StoryRefusalReason.UNKNOWN_STORY, story_id=story_id)
        if story.merged_into is not None:
            return StoryRefusal(
                reason=StoryRefusalReason.MERGED_STORY,
                story_id=story_id,
                merged_into=story.merged_into,
            )
        return None

    def _members_refusal(
        self, state: _State, members: Sequence[StoryMember]
    ) -> StoryRefusal | None:
        for member in members:
            if member.kind is StoryMemberKind.STORY and (
                refused := self._story_refusal(state, member.id)
            ):
                return refused
        return None

    @staticmethod
    def _home_refusal(state: _State, home: RecordHome, named: Sequence[str]) -> StoryRefusal | None:
        """Refuse a write naming a story of another home than ``home`` (ADR-0383 §4:7)."""
        for story_id in named:
            if state.stories[story_id].home != home:
                return StoryRefusal(reason=StoryRefusalReason.ANOTHER_HOME, story_id=story_id)
        return None

    def _beside_refusal(
        self, state: _State, story_id: str, named: Sequence[str]
    ) -> StoryRefusal | None:
        """:meth:`_home_refusal` against the home of ``story_id``, the story written to."""
        return self._home_refusal(state, state.stories[story_id].home, named)

    def _merge_home_refusal(self, state: _State, absorbed: str, target: str) -> StoryRefusal | None:
        """Refuse a merge whose writes would name a story of another home (ADR-0383 §4:7).

        Each story member of the absorbed story the target would gain, and every story
        holding the absorbed one, which the merge changes, is to be of the target's
        home, as the durable store checks.
        """
        target_member = StoryMember(kind=StoryMemberKind.STORY, id=target)
        absorbed_member = StoryMember(kind=StoryMemberKind.STORY, id=absorbed)
        held = state.stories[target].entries
        gained = [
            member.id
            for member in state.stories[absorbed].entries
            if member.kind is StoryMemberKind.STORY
            and member != target_member
            and member not in held
        ]
        changed = [
            holder
            for holder, story in state.stories.items()
            if absorbed_member in story.entries and holder != target
        ]
        # A story it does not hold is never named: the merge is refused as a write to a
        # story it does not hold, naming the absorbed one (ADR-0383 §4:8, §7:5).
        if not all(self._story(state, story_id) for story_id in [*gained, *changed]):
            return StoryRefusal(reason=StoryRefusalReason.UNKNOWN_STORY, story_id=absorbed)
        return self._beside_refusal(state, target, [*gained, *changed])

    @staticmethod
    def _children(state: _State, story_id: str) -> list[str]:
        return [
            member.id
            for member in state.stories[story_id].entries
            if member.kind is StoryMemberKind.STORY
        ]

    def _path_down(self, state: _State, start: str, target: str) -> list[str] | None:
        """A shortest chain of stories from ``start`` down to ``target``, or ``None``.

        Withholding, down through stories this fake holds alone (ADR-0383 §7:2).
        """
        parents: dict[str, str | None] = {start: None}
        queue = deque([start])
        while queue:
            current = queue.popleft()
            if current == target:
                chain = [current]
                while (above := parents[chain[-1]]) is not None:
                    chain.append(above)
                return chain[::-1]
            if self._story(state, current) is None:
                continue
            for child in self._children(state, current):
                if child not in parents:
                    parents[child] = current
                    queue.append(child)
        return None

    @staticmethod
    def _append(  # noqa: PLR0913 — the state, the line's story and change, and its fields
        state: _State,
        story_id: str,
        change: StoryChange,
        stamp: _Stamp,
        *,
        member: StoryMember | None = None,
        other: str | None = None,
        decision: tuple[StoryFlagName, StoryDecision] | None = None,
        note: int | None = None,
    ) -> int:
        state.sequence += 1
        state.log.append(
            StoryLogLine(
                sequence=state.sequence,
                story_id=story_id,
                change=change,
                member=member,
                other_story=other,
                actor=stamp.actor,
                trigger=stamp.trigger,
                at=stamp.at,
                answers=None if decision is None else decision[0],
                outcome=None if decision is None else decision[1],
                note=note,
            )
        )
        return state.sequence

    # --- decisions on flags (ADR-0302 §§2-4) ---------------------------------

    @staticmethod
    def _followed(state: _State, story_id: str) -> str:
        """The story ``story_id`` was merged into, through every merge, or itself."""
        seen = {story_id}
        while (onward := state.stories[story_id].merged_into) is not None:
            if onward in seen:  # pragma: no cover — a merged story is never merged into
                msg = f"story {story_id!r} is merged into a chain that loops"
                raise StoryStoreError(msg)
            seen.add(onward)
            story_id = onward
        return story_id

    def _flag_refusal(self, state: _State, flag: StoryFlagName) -> StoryRefusal | None:
        """``unknown_flag``, then ``already_decided`` (ADR-0302 §4:4, §4:5).

        A flag named by an activation is never held (ADR-0303 §8).
        """
        if flag.activation is not None:
            held = False
        else:
            held = any(
                story_id == flag.story
                and version.version == flag.version
                and flag.flag in version.flags
                and self._sees_version(story_id, version.version)
                for story_id, version in state.versions
            ) and self._flag_seen(state, flag)
        if not held:
            return StoryRefusal(reason=StoryRefusalReason.UNKNOWN_FLAG, flag=flag)
        if any(line.change is StoryChange.DECIDED and line.answers == flag for line in state.log):
            return StoryRefusal(reason=StoryRefusalReason.ALREADY_DECIDED, flag=flag)
        return None

    def _flag_seen(self, state: _State, flag: StoryFlagName) -> bool:
        """Whether every story a recorded flag names or concerns is one this fake holds.

        Withholding, a flag concerning a story it does not hold is one never raised
        (ADR-0383 §4:8, §8:2), as the durable store answers it.
        """
        if not self._withholds():
            return True
        named = [one for one in (flag.story, flag.flag.story if flag.flag else None) if one]
        if not all(self._story(state, story_id) for story_id in named):
            return False
        return all(self._story(state, story_id) for story_id in self._concerned(state, flag))

    def _concerned(self, state: _State, flag: StoryFlagName) -> list[str]:
        """The stories a held flag concerns, followed through merges, each once (§2:3)."""
        assert flag.story is not None  # noqa: S101 — a held flag is a tidy-up's (§8)
        assert flag.flag is not None  # noqa: S101 — a held flag is a tidy-up's (§8)
        raised = [flag.story] if flag.flag.story is None else [flag.story, flag.flag.story]
        return _unique([self._followed(state, story_id) for story_id in raised])

    def _answer_refusal(
        self, state: _State, flag: StoryFlagName, home: RecordHome | None = None
    ) -> StoryRefusal | None:
        """``unknown_flag``, ``already_decided``, then a story it concerns of another home.

        ``home`` is the write's own; ``None``, for a decision changing no story, the
        home of the first story the flag concerns (ADR-0383 §3:2, §4:7), as the durable
        store judges it; then the stories the flag names as recorded, which each
        ``decided`` line carries.
        """
        if refused := self._flag_refusal(state, flag):
            return refused
        concerned = self._concerned(state, flag)
        own = state.stories[concerned[0]].home if home is None else home
        named = [one for one in (flag.story, flag.flag.story if flag.flag else None) if one]
        return self._home_refusal(state, own, _unique([*concerned, *named]))

    def _decide(
        self,
        state: _State,
        flag: StoryFlagName,
        outcome: StoryDecision,
        stamp: _Stamp,
        score: Score | None = None,
    ) -> list[str]:
        """Write one ``decided`` line on each story the flag concerns (§3:4).

        Each story written on takes the meet with ``score``, where one is (ADR-0393 §4:5).
        """
        decided = _Stamp(actor=stamp.actor, trigger=None, at=stamp.at)
        concerned = self._concerned(state, flag)
        for story_id in concerned:
            self._append(state, story_id, StoryChange.DECIDED, decided, decision=(flag, outcome))
        _narrow_each(state, score, *concerned)
        return concerned

    def _add(self, state: _State, story_id: str, member: StoryMember, stamp: _Stamp) -> None:
        position = self._append(state, story_id, StoryChange.ADDED, stamp, member=member)
        story = state.stories[story_id]
        story.entries[member] = StoryEntry(
            position=position, member=member, linked_at=stamp.at, actor=stamp.actor
        )
        if member.kind is StoryMemberKind.ACTIVATION:
            story.pending[member.id] = _tick(state)
        elif (named := state.stories.get(member.id)) is not None:
            # ADR-0390 §5:5: adding a name narrows the naming story to the named one's privacy.
            _narrow(state, story_id, privacy_of(named.score))

    def _remove(self, state: _State, story_id: str, member: StoryMember, stamp: _Stamp) -> None:
        story = state.stories[story_id]
        del story.entries[member]
        if member.kind is StoryMemberKind.ACTIVATION:
            story.pending.pop(member.id, None)
        self._append(state, story_id, StoryChange.REMOVED, stamp, member=member)

    @staticmethod
    def _carry(state: _State, note_ids: Sequence[int], to: str) -> None:
        """Move notes to story ``to``, each pending there from now (ADR-0300 §3:8)."""
        for note_id in note_ids:
            held = state.notes[note_id]
            held.story_id = to
            held.pending_since = _tick(state)

    def _carry_logged(
        self, state: _State, note_ids: Sequence[int], source: str, target: str, stamp: _Stamp
    ) -> int:
        """Carry notes a split or a move names, logging each on both stories (ADR-0304 §9:6).

        Each note is logged ``note_moved_out`` on ``source`` and ``note_moved_in`` on
        ``target``, in note order, and returns how many lines that appended.
        """
        for note_id in note_ids:
            self._append(
                state, source, StoryChange.NOTE_MOVED_OUT, stamp, other=target, note=note_id
            )
            self._append(
                state, target, StoryChange.NOTE_MOVED_IN, stamp, other=source, note=note_id
            )
        self._carry(state, note_ids, target)
        return 2 * len(note_ids)

    def _named_notes(self, state: _State, story_id: str, named: Sequence[int]) -> list[int]:
        """The notes named that ``story_id`` holds, whoever wrote them (ADR-0303 §6:2).

        Bound, a note this fake does not see by its own stamps is one it does not hold
        (ADR-0452 §2:4), as the durable store answers it.
        """
        return sorted(
            note_id
            for note_id in set(named)
            if (held := state.notes.get(note_id)) is not None
            and held.story_id == story_id
            and self._sees_note(held.note, held.story_id)
        )

    def _unheld_notes_refusal(self, state: _State, absorbed: str) -> StoryRefusal | None:
        """``unknown_story`` naming ``absorbed`` where it carries a note this fake does not see.

        A merge carries every note of the absorbed story, so it would change one the
        bound fake does not give back (ADR-0452 §2:4), as the durable store refuses it.
        """
        if any(
            held.story_id == absorbed and not self._sees_note(held.note, held.story_id)
            for held in state.notes.values()
        ):
            return StoryRefusal(reason=StoryRefusalReason.UNKNOWN_STORY, story_id=absorbed)
        return None

    def _mint(self, state: _State, stamp: _Stamp, score: Score) -> str:
        suffix = self._new_id()
        if type(suffix) is not str or not suffix.strip():
            msg = f"the story id source returned an unusable id: {suffix!r}"
            raise StoryStoreError(msg)
        story_id = _checked_id(STORY_ID_PREFIX + suffix.strip())
        if story_id in state.stories:
            msg = f"the story id source minted {story_id!r}, which the store already holds"
            raise StoryStoreError(msg)
        sequence = self._append(state, story_id, StoryChange.CREATED, stamp)
        state.stories[story_id] = _Story(created_seq=sequence, created_at=stamp.at, score=score)
        return story_id

    # --- writes --------------------------------------------------------------

    async def create(  # noqa: PLR0913 — ADR-0388 §3:3 adds the first notes as a keyword
        self,
        members: Sequence[StoryMember],
        *,
        score: Score,
        actor: StoryActor,
        trigger: Identifier | None = None,
        answers: StoryFlagName | None = None,
        notes: Sequence[StoryFirstNote] = (),
    ) -> StoryOutcome:
        """Mint a story holding ``members``, scored ``score``, with its first ``notes``.

        ADR-0289 §3, ADR-0386 §2:2, ADR-0388 §3:3, ADR-0417 §6; the Protocol states the
        rest.
        """
        score = _minting_score(score)
        checked_home = derived_home(score)
        named = story_members(members)
        checked_actor, checked_trigger = _checked_write(actor, trigger)
        flag = _answers(answers)
        _grouping(named, flag)
        first_notes = _first_notes(notes)
        if not named:
            return StoryOutcome(refusal=StoryRefusal(reason=StoryRefusalReason.NO_MEMBERS))
        state = self._state
        if refused := self._members_refusal(state, named) or self._home_refusal(
            state, checked_home, _story_members(named)
        ):
            return StoryOutcome(refusal=refused)
        if flag is not None and (refused := self._answer_refusal(state, flag, checked_home)):
            return StoryOutcome(refusal=refused)
        stamp = self._stamp(checked_actor, checked_trigger)
        story_id = self._mint(state, stamp, score)
        unique = _unique(named)
        for member in unique:
            self._add(state, story_id, member, stamp)
        decided = (
            [] if flag is None else self._decide(state, flag, StoryDecision.GROUPED, stamp, score)
        )
        # The first notes, after the members, each as an append writes one to the story
        # just minted (ADR-0388 §3:3), whatever the sight sees (§3:2), and no log line.
        for note in first_notes:
            self._write_note(state, story_id, note, stamp.at)
        return StoryOutcome(story_id=story_id, logged=1 + len(unique) + len(decided))

    async def link(  # noqa: PLR0913 — ADR-0393 §4:5 adds the score its rule gives
        self,
        story_id: Identifier,
        members: Sequence[StoryMember],
        *,
        actor: StoryActor,
        trigger: Identifier | None = None,
        answers: StoryFlagName | None = None,
        score: Score | None = None,
    ) -> StoryOutcome:
        """Add ``members`` to a story (ADR-0289 §3, ADR-0302 §4, ADR-0393 §4:5)."""
        target = _checked_id(story_id)
        named = story_members(members)
        checked_actor, checked_trigger = _checked_write(actor, trigger)
        flag = _answers(answers)
        _grouping(named, flag)
        score = _changing_score(score)
        if not named:
            return StoryOutcome(refusal=StoryRefusal(reason=StoryRefusalReason.NO_MEMBERS))
        state = self._state
        if refused := (
            self._story_refusal(state, target)
            or self._members_refusal(state, named)
            or self._beside_refusal(state, target, _story_members(named))
        ):
            return StoryOutcome(refusal=refused)
        held = state.stories[target].entries
        fresh = [member for member in _unique(named) if member not in held]
        for member in fresh:
            if member.kind is StoryMemberKind.STORY:
                chain = self._path_down(state, member.id, target)
                if chain is not None:
                    return StoryOutcome(
                        refusal=StoryRefusal(
                            reason=StoryRefusalReason.LOOP,
                            story_id=target,
                            loop=(target, *chain[:-1]),
                        )
                    )
        if flag is not None and (
            refused := self._answer_refusal(state, flag, state.stories[target].home)
        ):
            return StoryOutcome(refusal=refused)
        stamp = self._stamp(checked_actor, checked_trigger)
        for member in fresh:
            self._add(state, target, member, stamp)
        _narrow_each(state, score, target)
        decided = (
            [] if flag is None else self._decide(state, flag, StoryDecision.GROUPED, stamp, score)
        )
        return StoryOutcome(story_id=target, logged=len(fresh) + len(decided))

    async def unlink(
        self,
        story_id: Identifier,
        members: Sequence[StoryMember],
        *,
        actor: StoryActor,
        trigger: Identifier | None = None,
        score: Score | None = None,
    ) -> StoryOutcome:
        """Remove ``members`` from a story (ADR-0289 §3, ADR-0393 §4:5)."""
        target = _checked_id(story_id)
        named = story_members(members)
        checked_actor, checked_trigger = _checked_write(actor, trigger)
        score = _changing_score(score)
        if not named:
            return StoryOutcome(refusal=StoryRefusal(reason=StoryRefusalReason.NO_MEMBERS))
        state = self._state
        if refused := self._story_refusal(state, target) or self._members_refusal(state, named):
            return StoryOutcome(refusal=refused)
        held = state.stories[target].entries
        present = [member for member in _unique(named) if member in held]
        stamp = self._stamp(checked_actor, checked_trigger)
        for member in present:
            self._remove(state, target, member, stamp)
        _narrow_each(state, score, target)
        return StoryOutcome(story_id=target, logged=len(present))

    async def merge(  # noqa: PLR0913 — ADR-0393 §4:5 adds the score its rule gives
        self,
        story_id: Identifier,
        into: Identifier,
        *,
        actor: StoryActor,
        trigger: Identifier | None = None,
        answers: StoryFlagName | None = None,
        score: Score | None = None,
    ) -> StoryOutcome:
        """Merge story ``story_id`` into story ``into`` (ADR-0289 §3, ADR-0300 §3)."""
        absorbed = _checked_id(story_id)
        target = _checked_id(into)
        checked_actor, checked_trigger = _checked_write(actor, trigger)
        flag = _answers(answers)
        score = _changing_score(score)
        # A merge moves every member and note of the absorbed story into the target.
        if refused := (
            self._story_refusal(self._state, absorbed)
            or self._unheld_notes_refusal(self._state, absorbed)
            or self._story_refusal(self._state, target)
            or self._beside_refusal(self._state, absorbed, [target])
            or self._merge_home_refusal(self._state, absorbed, target)
        ):
            return StoryOutcome(refusal=refused)
        if absorbed == target:
            return StoryOutcome(
                refusal=StoryRefusal(reason=StoryRefusalReason.SELF_MERGE, story_id=absorbed)
            )
        # The flag is read off the records before the merge writes anything, and
        # reported only after the merge's own loop check (ADR-0302 §4:5); the homes of
        # the stories it concerns are judged then too.
        flag_refused = (
            None
            if flag is None
            else self._answer_refusal(self._state, flag, self._state.stories[target].home)
        )
        stamp = self._stamp(checked_actor, checked_trigger)
        # Applied to a copy and kept only if no loop closed, so a refusal writes nothing.
        state = copy.deepcopy(self._state)
        try:
            logged = self._merge_writes(state, absorbed, target, stamp)
            # ADR-0393 §4:5: each story the write changes takes the meet.
            _narrow_each(state, score, target, absorbed)
        except _Refused as refused_merge:
            return StoryOutcome(refusal=refused_merge.refusal)
        if flag_refused is not None:
            return StoryOutcome(refusal=flag_refused)
        if flag is not None:
            logged += len(self._decide(state, flag, StoryDecision.MERGED, stamp, score))
        self._state = state
        return StoryOutcome(story_id=target, logged=logged)

    def _merge_writes(self, state: _State, absorbed: str, target: str, stamp: _Stamp) -> int:
        self._append(state, absorbed, StoryChange.MERGED_INTO, stamp, other=target)
        self._append(state, target, StoryChange.ABSORBED, stamp, other=absorbed)
        logged = 2
        target_member = StoryMember(kind=StoryMemberKind.STORY, id=target)
        for member in list(state.stories[absorbed].entries):
            self._remove(state, absorbed, member, stamp)
            logged += 1
            if member == target_member or member in state.stories[target].entries:
                continue
            self._add(state, target, member, stamp)
            logged += 1
        absorbed_member = StoryMember(kind=StoryMemberKind.STORY, id=absorbed)
        holders = sorted(
            (
                (story.entries[absorbed_member].position, holder)
                for holder, story in state.stories.items()
                if absorbed_member in story.entries
            ),
        )
        for _, holder in holders:
            self._remove(state, holder, absorbed_member, stamp)
            logged += 1
            if holder == target or target_member in state.stories[holder].entries:
                continue
            self._add(state, holder, target_member, stamp)
            logged += 1
        state.stories[absorbed].merged_into = target
        # The target folds the absorbed story in: it is narrowed to the absorbed story's
        # privacy, and every story naming the target narrows with it (ADR-0390 §5:5).
        _narrow(state, target, privacy_of(state.stories[absorbed].score))
        # The absorbed story's notes go with it (ADR-0300 §3:12).
        self._carry(
            state,
            sorted(note_id for note_id, held in state.notes.items() if held.story_id == absorbed),
            target,
        )
        for child in self._children(state, target):
            chain = self._path_down(state, child, target)
            if chain is not None:
                raise _Refused(
                    StoryRefusal(
                        reason=StoryRefusalReason.LOOP,
                        story_id=target,
                        loop=(target, *chain[:-1]),
                    )
                )
        return logged

    async def split(  # noqa: PLR0913 — ADR-0302 §4:2 adds ``answers`` as a keyword to this operation
        self,
        story_id: Identifier,
        members: Sequence[StoryMember],
        *,
        score: Score,
        actor: StoryActor,
        trigger: Identifier | None = None,
        notes: Sequence[StoryNoteId] = (),
        answers: StoryFlagName | None = None,
    ) -> StoryOutcome:
        """Move a non-empty subset of a story's members into a new story (ADR-0289 §3)."""
        source = _checked_id(story_id)
        named = story_members(members)
        score = _checked_score(score)
        checked_actor, checked_trigger = _checked_write(actor, trigger)
        named_notes = story_note_ids(notes)
        flag = _answers(answers)
        if not named:
            return StoryOutcome(refusal=StoryRefusal(reason=StoryRefusalReason.NO_MEMBERS))
        state = self._state
        # The story a split mints takes the home of the story split (ADR-0386 §2:3).
        if refused := (
            self._story_refusal(state, source)
            or self._members_refusal(state, named)
            or self._beside_refusal(state, source, _story_members(named))
        ):
            return StoryOutcome(refusal=refused)
        held = state.stories[source].entries
        for member in named:
            if member not in held:
                return StoryOutcome(
                    refusal=StoryRefusal(
                        reason=StoryRefusalReason.NOT_A_MEMBER, story_id=source, member=member
                    )
                )
        moving = set(named)
        moved = [member for member in held if member in moving]
        carried = self._named_notes(state, source, named_notes)
        if refused := _note_not_held(source, checked_actor, named_notes, carried):
            return StoryOutcome(refusal=refused)
        if flag is not None and (
            refused := self._answer_refusal(state, flag, state.stories[source].home)
        ):
            return StoryOutcome(refusal=refused)
        stamp = self._stamp(checked_actor, checked_trigger)
        # The story a split mints takes its source's score narrowed to the privacy of the
        # split's rule's exactly, so its source's home (ADR-0386 §2:3), adding no voice
        # (ADR-0436 §4:1, `narrowed_to_the_meet`).
        narrower = privacy_of(score)
        split_off = self._mint(
            state, stamp, narrowed_to_the_meet(state.stories[source].score, narrower)
        )
        # The story split is changed by the write too, so it is narrowed alike.
        _narrow(state, source, narrower)
        self._append(state, source, StoryChange.SPLIT_OFF, stamp, other=split_off)
        self._append(state, split_off, StoryChange.SPLIT_OFF, stamp, other=source)
        for member in moved:
            self._remove(state, source, member, stamp)
            self._add(state, split_off, member, stamp)
        noted = self._carry_logged(state, carried, source, split_off, stamp)
        decided = (
            [] if flag is None else self._decide(state, flag, StoryDecision.SPLIT, stamp, score)
        )
        return StoryOutcome(story_id=split_off, logged=3 + 2 * len(moved) + noted + len(decided))

    async def move(  # noqa: PLR0913 — ADR-0302 §4:2 and ADR-0303 §6:2 add keywords to this operation
        self,
        story_id: Identifier,
        to: Identifier,
        members: Sequence[StoryMember] = (),
        *,
        actor: StoryActor,
        trigger: Identifier | None = None,
        notes: Sequence[StoryNoteId] = (),
        answers: StoryFlagName | None = None,
        score: Score | None = None,
    ) -> StoryOutcome:
        """Move activation members, notes, or both (ADR-0300 §3, ADR-0303 §6, ADR-0304 §9)."""
        source = _checked_id(story_id)
        target = _checked_id(to)
        named = _move_members(source, target, members)
        checked_actor, checked_trigger = _checked_write(actor, trigger)
        named_notes = story_note_ids(notes)
        flag = _answers(answers)
        score = _changing_score(score)
        # A move naming no member is a note move where it names a note (ADR-0304 §9:1-§9:2).
        if not named and not named_notes:
            return StoryOutcome(refusal=StoryRefusal(reason=StoryRefusalReason.NO_MEMBERS))
        state = self._state
        # A move puts members and notes of one story into the other (ADR-0383 §4:7).
        if refused := (
            self._story_refusal(state, source)
            or self._story_refusal(state, target)
            or self._beside_refusal(state, source, [target])
        ):
            return StoryOutcome(refusal=refused)
        held = state.stories[source].entries
        for member in named:
            if member not in held:
                return StoryOutcome(
                    refusal=StoryRefusal(
                        reason=StoryRefusalReason.NOT_A_MEMBER, story_id=source, member=member
                    )
                )
        moving = set(named)
        moved = [member for member in held if member in moving]
        carried = self._named_notes(state, source, named_notes)
        if refused := _notes_refusal(source, checked_actor, named_notes, carried, members=named):
            return StoryOutcome(refusal=refused)
        if flag is not None and (
            refused := self._answer_refusal(state, flag, state.stories[source].home)
        ):
            return StoryOutcome(refusal=refused)
        stamp = self._stamp(checked_actor, checked_trigger)
        logged = 0
        for member in moved:
            self._remove(state, source, member, stamp)
            logged += 1
            if member in state.stories[target].entries:
                continue
            self._add(state, target, member, stamp)
            logged += 1
        logged += self._carry_logged(state, carried, source, target, stamp)
        # ADR-0393 §4:5: each story the write changes takes the meet.
        _narrow_each(state, score, source, target)
        if flag is not None:
            logged += len(self._decide(state, flag, StoryDecision.MOVED, stamp, score))
        return StoryOutcome(story_id=target, logged=logged)

    async def leave_flag(
        self,
        flag: StoryFlagName,
        *,
        actor: StoryActor,
        outcome: StoryDecision = StoryDecision.LEFT,
        score: Score | None = None,
    ) -> StoryOutcome:
        """Record a decision on a flag that changed no story (ADR-0302 §4:1, ADR-0303 §8)."""
        checked = _answers(flag)
        if checked is None:
            msg = "leave_flag takes the flag it decides"
            raise ValueError(msg)
        checked_actor, _ = _checked_write(actor, None)
        recorded = _leave_outcome(outcome)
        score = _changing_score(score)
        state = self._state
        if refused := self._answer_refusal(state, checked):
            return StoryOutcome(refusal=refused)
        decided = self._decide(state, checked, recorded, self._stamp(checked_actor, None), score)
        return StoryOutcome(story_id=decided[0], logged=len(decided))

    # --- the notes and the summary: writes (ADR-0300 §3) ----------------------

    def _summary_refusal(self, story_id: str) -> StorySummaryRefusal | None:
        story = self._story(self._state, story_id)
        if story is None:
            return StorySummaryRefusal(
                reason=StorySummaryRefusalReason.UNKNOWN_STORY, story_id=story_id
            )
        if story.merged_into is not None:
            return StorySummaryRefusal(
                reason=StorySummaryRefusalReason.MERGED_STORY,
                story_id=story_id,
                merged_into=story.merged_into,
            )
        return None

    async def append_note(  # noqa: PLR0913 — ADR-0417 §6 gives the note its score as a keyword
        self,
        story_id: Identifier,
        text: str,
        *,
        author: StoryNoteAuthor,
        score: Score,
        written_during: Identifier | None = None,
        outside: bool = False,
    ) -> StoryNoteOutcome:
        """Write a note to a story, pending there (ADR-0303 §2, §4:7, ADR-0417 §6)."""
        target = _checked_id(story_id)
        checked = _note_args(
            text,
            author=author,
            written_during=written_during,
            outside=outside,
            score=score,
        )
        if refused := self._summary_refusal(target):
            return StoryNoteOutcome(refusal=refused)
        at = self._now()
        note = self._write_note(self._state, target, checked, at)
        return StoryNoteOutcome(note=note)

    @staticmethod
    def _write_note(state: _State, story_id: str, note: _NoteArgs, at: datetime) -> StoryNote:
        """Write one note to a story found standing, pending there, and return it."""
        written = StoryNote(
            note_id=_tick(state),
            text=note.text,
            author=note.author,
            written_during=note.written_during,
            outside=note.outside,
            written_at=at,
            score=note.score,
        )
        state.notes[written.note_id] = _Held(
            note=written, story_id=story_id, pending_since=written.note_id
        )
        return written

    async def write_summary(
        self,
        story_id: Identifier,
        draft: StorySummaryDraft,
        *,
        as_of: int,
    ) -> StorySummaryOutcome:
        """Write a new summary and its version, and no note (ADR-0303 §4)."""
        target = _checked_id(story_id)
        checked = _summary_draft(target, draft)
        basis = check_story_as_of(as_of)
        if refused := self._summary_refusal(target):
            return StorySummaryOutcome(refusal=refused)
        state = self._state
        if basis > state.tick:
            msg = "a summary's as_of is one no read of this store has returned"
            raise ValueError(msg)
        if refused := self._draft_refusal(state, target, checked, basis):
            return StorySummaryOutcome(refusal=refused)
        at = self._now()
        return StorySummaryOutcome(version=self._summary_writes(state, target, checked, basis, at))

    def _draft_refusal(
        self, state: _State, story_id: str, draft: StorySummaryDraft, as_of: int
    ) -> StorySummaryRefusal | None:
        """The summary's refusals after the story's own, in ADR-0303 §4:4's order."""
        if any(sid == story_id and v.version > as_of for sid, v in state.versions):
            return StorySummaryRefusal(
                reason=StorySummaryRefusalReason.SUMMARY_MOVED_ON, story_id=story_id
            )
        for flag in draft.flags:
            if flag.story is not None and self._story(state, flag.story) is None:
                return StorySummaryRefusal(
                    reason=StorySummaryRefusalReason.UNKNOWN_STORY, story_id=flag.story
                )
        for read in draft.read_pages:
            if self._story(state, read.story) is None:
                return StorySummaryRefusal(
                    reason=StorySummaryRefusalReason.UNKNOWN_STORY, story_id=read.story
                )
            if not any(
                sid == read.story
                and v.version == read.version
                and self._sees_version(sid, v.version)
                for sid, v in state.versions
            ):
                msg = "a summary version read names a version its story's log does not hold"
                raise ValueError(msg)
        if refused := (
            _draft_home_refusal(state, story_id, draft)
            or _not_held(state, story_id, draft, lambda note: self._sees_note(note, story_id))
        ):
            return refused
        if _summary_size(draft) > STORY_SUMMARY_CAP_CHARS:
            return StorySummaryRefusal(reason=StorySummaryRefusalReason.OVER_CAP, story_id=story_id)
        return None

    @staticmethod
    def _summary_writes(
        state: _State, story_id: str, draft: StorySummaryDraft, as_of: int, at: datetime
    ) -> StorySummaryVersion:
        written_from = _written_from(state, story_id, draft)
        took_notes: list[int] = []
        for note_id in _unique(draft.took_in_notes):
            held = state.notes.get(note_id)
            if (
                held is not None
                and held.story_id == story_id
                and held.pending_since is not None
                and held.pending_since <= as_of
            ):
                held.pending_since = None
                took_notes.append(note_id)
        pending = state.stories[story_id].pending
        took_episodes: list[str] = []
        for activation in _unique(draft.took_in_episodes):
            since = pending.get(activation)
            if since is not None and since <= as_of:
                del pending[activation]
                took_episodes.append(activation)
        version = StorySummaryVersion(
            version=_tick(state),
            written_at=at,
            took_in_notes=tuple(took_notes),
            took_in_episodes=tuple(took_episodes),
            read_pages=tuple(_unique(draft.read_pages)),
            flags=draft.flags,
            outside=draft.outside,
            score=functools.reduce(
                scores_together, (one.score for one in written_from), draft.score
            ),
        )
        state.versions.append((story_id, version))
        summary = StorySummary(
            version=version.version, written_at=at, lines=draft.lines, outside=draft.outside
        )
        state.summaries[story_id] = summary
        state.kept[version.version] = (story_id, summary)
        return version

    # --- reads ---------------------------------------------------------------

    async def header(self, story_id: Identifier) -> StoryHeader | None:
        """Read a story's header (ADR-0289 §3)."""
        target = _checked_id(story_id)
        story = self._story(self._state, target)
        return None if story is None else self._header_of(target, story)

    async def view(
        self,
        story_id: Identifier,
        *,
        cursor: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> StoryViewPage | None:
        """Read a page of a story's clean view, in link order (ADR-0289 §3)."""
        target = _checked_id(story_id)
        check_story_page(cursor, limit)
        story = self._story(self._state, target)
        if story is None:
            return None
        after = -1 if cursor is None else cursor
        ordered = sorted(story.entries.values(), key=lambda entry: entry.position)
        rest = [entry for entry in ordered if entry.position > after]
        page = rest[:limit]
        return StoryViewPage(
            story=self._header_of(target, story),
            member_count=len(ordered),
            entries=tuple(page),
            next_cursor=page[-1].position if len(rest) > limit else None,
        )

    async def log(
        self,
        story_id: Identifier,
        *,
        cursor: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> StoryLogPage | None:
        """Read a page of a story's change log, in sequence order (ADR-0289 §3)."""
        target = _checked_id(story_id)
        check_story_page(cursor, limit)
        story = self._story(self._state, target)
        if story is None:
            return None
        after = -1 if cursor is None else cursor
        rest = [
            line for line in self._state.log if line.story_id == target and line.sequence > after
        ]
        page = rest[:limit]
        return StoryLogPage(
            story=self._header_of(target, story),
            lines=tuple(page),
            next_cursor=page[-1].sequence if len(rest) > limit else None,
        )

    async def stories(
        self,
        *,
        cursor: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> StoryPage:
        """Read a page of every story the store holds, newest first (ADR-0289 §3)."""
        check_story_page(cursor, limit)
        ordered = sorted(
            (
                (story_id, story)
                for story_id, story in self._state.stories.items()
                if self._holds(story)
            ),
            key=lambda item: item[1].created_seq,
            reverse=True,
        )
        rest = [item for item in ordered if cursor is None or item[1].created_seq < cursor]
        page = rest[:limit]
        return StoryPage(
            stories=tuple(self._header_of(story_id, story) for story_id, story in page),
            next_cursor=page[-1][1].created_seq if len(rest) > limit else None,
        )

    async def stories_of(self, member: StoryMember) -> tuple[StoryHeader, ...]:
        """Read the stories ``member`` belongs to directly, newest first (ADR-0289 §3)."""
        (named,) = story_members((member,))
        holding = sorted(
            (
                (story_id, story)
                for story_id, story in self._state.stories.items()
                if named in story.entries and self._holds(story)
            ),
            key=lambda item: item[1].created_seq,
            reverse=True,
        )
        return tuple(self._header_of(story_id, story) for story_id, story in holding)

    # --- the notes and the summary: reads (ADR-0300 §3) -----------------------

    async def current_summary(self, story_id: Identifier) -> StorySummaryState | None:
        """Read a story's summary with the notes and episodes pending on it."""
        target = _checked_id(story_id)
        state = self._state
        story = self._story(state, target)
        if story is None:
            return None
        # What is pending is read against the versions the sight holds (ADR-0452 §2:2).
        notes = sorted(
            (
                held.note
                for held in state.notes.values()
                if held.story_id == target
                and self._pending(
                    state, target, held.pending_since is not None, note=held.note.note_id
                )
                and self._sees_note(held.note, held.story_id)
            ),
            key=lambda note: note.note_id,
        )
        # A version the sight does not see is one never written: the newest one held.
        kept = [
            summary
            for owner, summary in state.kept.values()
            if owner == target and self._sees_version(target, summary.version)
        ]
        episodes = [
            entry.member.id
            for entry in sorted(story.entries.values(), key=lambda entry: entry.position)
            if entry.member.kind is StoryMemberKind.ACTIVATION
            and self._pending(
                state, target, entry.member.id in story.pending, episode=entry.member.id
            )
        ]
        return StorySummaryState(
            story=self._header_of(target, story),
            summary=max(kept, key=lambda one: one.version) if kept else None,
            pending_notes=tuple(notes),
            pending_episodes=tuple(episodes),
            as_of=state.tick,
        )

    async def notes(
        self,
        story_id: Identifier,
        *,
        cursor: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> StoryNoteList | None:
        """Read a page of the notes a story holds, in the order they were written."""
        target = _checked_id(story_id)
        check_story_page(cursor, limit)
        story = self._story(self._state, target)
        if story is None:
            return None
        after = -1 if cursor is None else cursor
        rest = sorted(
            (
                held.note
                for held in self._state.notes.values()
                if held.story_id == target
                and held.note.note_id > after
                and self._sees_note(held.note, held.story_id)
            ),
            key=lambda note: note.note_id,
        )
        page = rest[:limit]
        return StoryNoteList(
            story=self._header_of(target, story),
            notes=tuple(page),
            next_cursor=page[-1].note_id if len(rest) > limit else None,
        )

    async def summary_versions(
        self,
        story_id: Identifier,
        *,
        cursor: int | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> StorySummaryVersionList | None:
        """Read a page of a story's version log, oldest first."""
        target = _checked_id(story_id)
        check_story_page(cursor, limit)
        story = self._story(self._state, target)
        if story is None:
            return None
        after = -1 if cursor is None else cursor
        rest = [
            version
            for sid, version in self._state.versions
            if sid == target
            and version.version > after
            and self._sees_version(target, version.version)
        ]
        page = rest[:limit]
        return StorySummaryVersionList(
            story=self._header_of(target, story),
            versions=tuple(page),
            next_cursor=page[-1].version if len(rest) > limit else None,
        )

    async def summary_at(self, story_id: Identifier, version: int) -> StorySummary | None:
        """Read the summary a version of a story wrote, as it was written (ADR-0347 §2:4)."""
        target = _checked_id(story_id)
        wanted = check_story_version(version)
        kept = self._state.kept.get(wanted)
        story = self._story(self._state, target)
        if (
            kept is None
            or kept[0] != target
            or story is None
            or not self._sees_version(target, wanted)
        ):
            return None
        return kept[1]

    async def position(self) -> int:
        """Read where the store's one sequence stands (ADR-0347 §2:5).

        A store-wide figure that counts writes, alike bound or not (ADR-0383 §8:5).
        """
        return self._state.tick

    # --- the export (ADR-0385 §6:4, §11) ---------------------------------------

    async def export(self) -> StoryExport:
        """Read every story this fake holds, whole, for its export (ADR-0385 §11).

        The stories in :meth:`stories`'s order, each with every part of it as that
        part's read gives it, and nothing store-wide (ADR-0383 §8:5).
        """
        state = self._state
        held = sorted(
            ((story_id, story) for story_id, story in state.stories.items() if self._holds(story)),
            key=lambda item: item[1].created_seq,
            reverse=True,
        )
        return StoryExport(
            stories=tuple(self._exported(state, story_id, story) for story_id, story in held)
        )

    def _exported(self, state: _State, story_id: str, story: _Story) -> ExportedStory:
        """One story whole: each part in the order its read gives it."""
        kept = sorted(
            (
                summary
                for owner, summary in state.kept.values()
                if owner == story_id and self._sees_version(story_id, summary.version)
            ),
            key=lambda summary: summary.version,
        )
        return ExportedStory(
            story=self._header_of(story_id, story),
            members=tuple(sorted(story.entries.values(), key=lambda entry: entry.position)),
            log=tuple(line for line in state.log if line.story_id == story_id),
            notes=tuple(
                sorted(
                    (
                        held.note
                        for held in state.notes.values()
                        if held.story_id == story_id and self._sees_note(held.note, held.story_id)
                    ),
                    key=lambda note: note.note_id,
                )
            ),
            versions=tuple(
                version
                for owner, version in state.versions
                if owner == story_id and self._sees_version(story_id, version.version)
            ),
            summaries=tuple(kept),
        )
