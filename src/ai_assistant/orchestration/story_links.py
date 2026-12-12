"""Understanding links an activation to stories (ADR-0300 §6).

Two orchestration-local pieces, neither a Protocol, of the kind the windows stage and
recall are.

**The candidates** (:class:`StoryCandidates`, §6:1-§6:4). Before the understanding
stage renders, the understanding phase assembles up to
``UNDERSTANDING_STORY_CANDIDATES`` candidate stories (ADR-0303 §7:9): first the stories
of the activations the place window's items link to, newest item first; then the
stories the episode window's episodes belong to, in the window's order, each looked up
with ``StoryStore.stories_of``; then the stories recall's kept episodes belong to, which
a caller hands in already in ADR-0300 §6:1's order. A story already a candidate is not
repeated. Each candidate
is read as a **short view**: the first lines of its summary and the summary's mark,
its newest pending notes and its latest episodes by occurrence, the episodes fetched
with ``MemoryStore.get_many`` under ADR-0282 §2:6-§2:8. The summary and notes are kept
under ADR-0304 §4's minimum (:mod:`~ai_assistant.orchestration.story_privacy`): each
note, and the summary, is shown only where the pass's audience admits a record placed
for the owner alone (ADR-0303 §3:9, ADR-0304 §4:1); otherwise the view says the summary
was withheld (§4:2), and says nothing about notes (ADR-0305 §4). Nothing behind a
summary is read to decide it (§4:3). A
``StoryStoreError`` leaves no candidates, and the decision says the stories could not be
read. The same reads give planning the short views it is shown
(:meth:`StoryCandidates.short_views`, ADR-0307 §6:1): those of the stories a story the
activation belongs to is part of, and of a story understanding cited, under the same
minimum; planning renders them itself, since no phase module imports another.

**The story-links stage** (:class:`StoryLinksStage`, §6:12-§6:14). Once understanding
is a recorded version, the stage writes its links through the story store with the
actor ``understanding`` and the activation as trigger: the activation is linked into
each linked story, following a story merged since to the story it was merged into; it
is linked into every story a linked earlier episode belongs to by then; and the earlier
episodes that belong to no story by then start one new story, holding them and the
activation. One activation's links are recorded at a time, so two activations linking
the same unstoried episode start one story, not two. It is failure-tolerant: a
``StoryStoreError``, or a ``MemoryStoreError`` reading the earlier episodes' homes,
records the decision ``failed``. A link into a standing story of another home than the
activation's, which its work gives, and a start holding an earlier episode of another
home, write nothing and are recorded as ``another_home`` refusals (ADR-0383 §4:7): a
story names an episode in another store file, so the stage is the writer that refuses
it. A start holding an earlier episode with no record, one the work's sight does not see
included, writes nothing and is recorded as an ``unknown_activation`` refusal (§4:8).
What it records is bookkeeping, as
the hub records understanding's own record, and not an action planning chooses (§6:14).

Neither is saved with the episode (§12:3): the candidates are the understanding phase's
part of the working episode, the decision the stage's, and both live for the pass.

**Through the work's sight** (ADR-0383 §7:7, §9:1). Each holds
:class:`~ai_assistant.orchestration.bound_stores.BoundStores` and no store, and every read
and write it makes for a pass is of the stores bound to the sight that pass carries, which
it is handed and never makes (§9:2). So a story or an episode the sight does not see is
one the stores do not hold: it is no candidate and no view, a link naming it is refused
as naming a story never written is, and a start holding it judges it as one with no
record (§7:2, §8:2). In the counting build each read answers as the unbound store does and
writes its count (§11:1).

**It logs stage and code-owned counts only** — no story id, no note, no line and no
episode content (ADR-0275 §8).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING

import structlog

from ai_assistant.core.errors import MemoryStoreError, StoryStoreError
from ai_assistant.core.types import (
    MAX_STORY_PAGE,
    EpisodicMemory,
    IdentityKind,
    PeopleSet,
    StageOutcome,
    StoryActor,
    StoryMember,
    StoryMemberKind,
    StoryRefusal,
    StoryRefusalReason,
    Unknown,
    converted_score,
    derived_home,
    identity_kind,
    rule_score,
    scores_together,
)
from ai_assistant.orchestration.disclosure import admits_owner_placed, admitted_to_understanding
from ai_assistant.orchestration.episode_reads import without_open_episodes
from ai_assistant.orchestration.read_allowance import reads_until
from ai_assistant.orchestration.said import Recorded
from ai_assistant.orchestration.stories import (
    episode_address,
    of_another_home,
    unknown_activation,
)
from ai_assistant.orchestration.story_privacy import (
    PostureVisibility,
    SummaryVisibility,
    activation_of,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from ai_assistant.core.protocols import MemoryStore, StoryStore
    from ai_assistant.core.types import (
        InputSender,
        LevelField,
        Placement,
        RecordHome,
        SayField,
        Score,
        Sight,
        Speaker,
        StoryNote,
        StorySummaryLine,
        StorySummaryState,
    )
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores
    from ai_assistant.orchestration.disclosure import TurnSupply
    from ai_assistant.orchestration.story_privacy import StoryVisibility

__all__ = [
    "Candidates",
    "ShortView",
    "StoryCandidates",
    "StoryLinksDecision",
    "StoryLinksStage",
    "admitted_episodes",
    "summary_score",
]

_log = structlog.get_logger(__name__)


# --- the candidates --------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ShortView:
    """One candidate story as understanding is shown it (ADR-0300 §6:2, §6:3).

    Attributes:
        story_id: The candidate story.
        lines: The first lines of its summary, in order, where the summary may
            be shown; empty where no summary has been written or it may not be shown.
        notes: Its newest pending notes that may be shown, newest first.
        episodes: Its latest episodes by occurrence among those fetched and admitted,
            newest first.
        outside: The summary's mark (ADR-0303 §3:4), wherever the summary is shown (§3:8).
        withheld: A summary has been written and was withheld from this reader, since
            a record placed for the owner alone may not be shown to it (ADR-0304 §4:1,
            §4:2): the view carries neither its lines nor its mark, and the reader is
            told.
        notes_withheld: No note may be shown to this reader, since a record placed
            for the owner alone may not be (ADR-0303 §3:9): the view carries none,
            and renders nothing about its notes — neither that it has none nor that
            any was withheld (ADR-0305 §4).
        written: A summary has been written, whether or not it is shown, so a reader
            can tell a summary of no line from one not written yet.
        summary_version: The version that wrote its summary, or ``None`` where none has
            been written, by which a call whose result showed it keeps it (ADR-0358
            §11:2).
        summary_score: The score, say and level of the version that wrote its summary
            (ADR-0393 §4:1, ADR-0395 §4:1), what its lines are read from, so its people
            are the meet of it and of its notes' and episodes' scores (ADR-0394 §2:1), and
            its say and level theirs taken together and the lowest (ADR-0395 §5:3); unread
            where that version could not be read, and ``None`` where none has been written
            or it was read with no allowance (:meth:`StoryCandidates.short_views`'
            ``scored_until``).
        header_score: The score of the story's own record (ADR-0393 §4:1), by which
            planning's deciding filter shows the view at all (ADR-0394 §2:3); ``None``
            where it was not carried.
        story_score: The story's own record's score as the view read it, which the
            ``story`` referent naming it keeps (ADR-0417 §6:2, §4:14); ``None`` where it
            was not carried.
    """

    story_id: str
    lines: tuple[StorySummaryLine, ...]
    notes: tuple[StoryNote, ...]
    episodes: tuple[EpisodicMemory, ...]
    outside: bool = False
    withheld: bool = False
    notes_withheld: bool = False
    written: bool = False
    summary_version: int | None = None
    summary_score: Recorded | None = None
    header_score: PeopleSet | None = None
    story_score: Score | None = None


@dataclass(frozen=True, slots=True)
class Candidates:
    """The understanding phase's candidate stories for one pass (ADR-0300 §6:1-§6:4).

    Attributes:
        views: The candidates' short views, in §6:1's order.
        unreadable: A story-store read raised ``StoryStoreError``, so there are no
            candidates and the section says the stories could not be read (§6:4).
        fetched: The ids the views were fetched for — the latest episodes chosen — in
            order, each once (ADR-0282 §2:7). Each
            was admitted for the pass when it was chosen, so no id the audience
            predicate refuses enters here (§2:8).
        missing: The fetched ids that came back with no episode, an open one, or one
            the predicate refused on the second application (§2:6, §2:8).
    """

    views: tuple[ShortView, ...] = ()
    unreadable: bool = False
    fetched: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class _Read:
    """What the store answered for one candidate, before the episodes are fetched.

    ``written`` says whether a summary has been written for it.
    """

    story_id: str
    lines: tuple[StorySummaryLine, ...]
    outside: bool
    notes: tuple[StoryNote, ...]
    members: tuple[str, ...]
    written: bool
    summary_version: int | None = None
    summary_score: Recorded | None = None
    header_score: PeopleSet | None = None
    story_score: Score | None = None

    def addresses(self) -> list[str]:
        """The episodes this view's choice of episodes reads, in link order."""
        return [episode_address(member) for member in self.members]

    def latest(self, admitted: dict[str, EpisodicMemory], *, episodes: int) -> tuple[str, ...]:
        """The ids of the latest ``episodes`` members by occurrence, among those admitted.

        ``(occurred_at, id)`` descending, ADR-0276 §4's recency order, and never link
        order, which a merge or a move makes say nothing about time (ADR-0289 §3: a
        merge appends the absorbed story's members).
        """
        held = [
            record
            for activation in self.members
            if (record := admitted.get(episode_address(activation))) is not None
        ]
        held.sort(key=lambda record: (record.occurred_at, record.id), reverse=True)
        return tuple(record.id for record in held[:episodes])

    def view(
        self,
        visibility: StoryVisibility,
        latest: tuple[str, ...],
        fetched: dict[str, EpisodicMemory],
    ) -> ShortView:
        """The short view: summary and notes under ADR-0304 §4's minimum, its latest as fetched."""
        shown = self.written and visibility.summary()
        return ShortView(
            story_id=self.story_id,
            lines=self.lines if shown else (),
            outside=self.outside and shown,
            withheld=self.written and not shown,
            notes=tuple(note for note in self.notes if visibility.note(note)),
            # ADR-0305 §4: the question that withholds every note on this pass (§3:9),
            # asked once, so a pass that may not be shown notes is told nothing of them.
            notes_withheld=not visibility.notes_shown,
            episodes=tuple(record for id_ in latest if (record := fetched.get(id_)) is not None),
            written=self.written,
            summary_version=self.summary_version,
            summary_score=self.summary_score,
            header_score=self.header_score,
            story_score=self.story_score,
        )


class StoryCandidates:
    """Assemble understanding's candidate stories and their short views (ADR-0300 §6).

    It holds the holder that binds the story store and the memory store for a pass
    (ADR-0383 §9:1), and the four composition-root numbers. It reads the stories of what
    the windows and recall already chose, and the records of those stories, through the
    stores bound to the sight it is handed; it searches nothing and calls no model.
    """

    def __init__(
        self,
        *,
        stores: BoundStores,
        limit: int,
        lines: int,
        notes: int,
        episodes: int,
    ) -> None:
        """Wire the assembler to its stores and its bounds.

        Args:
            stores: The holder giving the story store the candidates are read from and
                the memory store their episodes are fetched from, each bound to a
                pass's sight (ADR-0383 §7:7).
            limit: ``UNDERSTANDING_STORY_CANDIDATES`` (§6:1).
            lines: How many of a summary's first lines a short view takes (§6:2).
            notes: How many of the newest pending notes it takes, at most two.
            episodes: How many of the latest episodes it takes, at most two.

        Raises:
            ValueError: If a bound is below 1, or ``notes`` or ``episodes`` above two.
        """
        if min(limit, lines, notes, episodes) < 1:
            msg = "the candidates' bounds are each at least 1 (ADR-0300 §6:1, §6:2)"
            raise ValueError(msg)
        if max(notes, episodes) > 2:  # noqa: PLR2004 — §6:2's "at most two"
            msg = "a short view takes at most two entries and two episodes (ADR-0300 §6:2)"
            raise ValueError(msg)
        self._stores = stores
        self._limit = limit
        self._lines = lines
        self._notes = notes
        self._episodes = episodes

    async def assemble(  # noqa: PLR0913 — the window, the sight, the audience, recall's and the place's stories, the deadline and the mode
        self,
        window: Sequence[EpisodicMemory],
        *,
        sight: Sight,
        audience: TurnSupply,
        recalled: Sequence[str] = (),
        place: Sequence[str] = (),
        deadline: float | None = None,
        deciding: bool = False,
    ) -> Candidates:
        """The candidates for one pass, each read as a short view.

        Args:
            window: The episode window's records as the understanding phase fetched
                them, in the window's order: already admitted for the pass.
            sight: The sight the pass carries, which binds every read (ADR-0383 §7:7).
            audience: The pass's audience posture, which decides what of each view
                may be shown (§6:3, ADR-0303 §3:9, ADR-0304 §4).
            recalled: The stories recall's kept episodes belong to, already in §6:1's
                order — the item with the higher recorded search score first, as
                :meth:`~ai_assistant.orchestration.recall.Recalled.stories` gives them.
                They join after the window's (§7).
            place: The activations the place window's items link to, newest item
                first, as
                :func:`~ai_assistant.orchestration.understanding.place_window_links`
                gives them. Their stories come first (ADR-0303 §7:9).
            deadline: The pass's deadline on the running loop's clock, which bounds the
                counting read of each summary version's score (ADR-0394 §6:2); ``None``
                where none is handed.
            deciding: Whether the engine's cut mode decides (ADR-0394 §6:5): then what of
                each view the posture admits is :class:`PostureVisibility`'s, and
                :func:`~ai_assistant.orchestration.disclosure.admits_owner_placed` is not
                read (§5's rows for it and for ``SummaryVisibility``).

        Returns:
            The candidates, or none with ``unreadable`` set where a story-store read
            raised ``StoryStoreError``.

        Raises:
            MemoryStoreError: If the episodes cannot be fetched, as the window's own
                fetch would.
        """
        stories = self._stores.stories(sight)
        # ADR-0394 §6:2: one allowance for every score this assembly reads for the count.
        until = reads_until(deadline)
        try:
            chosen = await self._chosen(stories, place, window, recalled)
            reads = [
                read
                for story_id in chosen
                if (read := await self._read(stories, story_id, scored=True, until=until))
            ]
        except StoryStoreError:
            _log.warning("story_candidates_unreadable", stage="understanding")
            return Candidates(unreadable=True)
        # ADR-0304 §4: one question about the reader decides every note and the summary,
        # while the cut counts; where it decides, the posture's half alone, the cut's being
        # the deciding filter's as understanding renders (ADR-0394 §5).
        visibility: StoryVisibility = (
            PostureVisibility(audience=audience)
            if deciding
            else SummaryVisibility(owner_records=admits_owner_placed(audience))
        )
        views, fetched, held = await self._viewed(
            self._stores.memory(sight), reads, audience, visibility
        )
        _log.info(
            "story_candidates",
            stage="understanding",
            candidates=len(views),
            fetched=len(fetched),
        )
        return Candidates(
            views=views,
            fetched=fetched,
            missing=tuple(id_ for id_ in fetched if id_ not in held),
        )

    async def short_views(
        self,
        story_ids: Sequence[str],
        *,
        sight: Sight,
        audience: TurnSupply,
        visibility: StoryVisibility,
        scored_until: float | None = None,
    ) -> tuple[ShortView, ...]:
        """The named stories as short views, for a reader other than understanding.

        Read exactly as a candidate is (§6:2): the first lines of its summary and its
        mark, its newest pending notes and its latest episodes by occurrence, fetched
        and admitted under ADR-0282 §2:6-§2:8, the summary and notes under ADR-0304
        §4's minimum as ``visibility`` answers it. Planning is shown these for the
        stories a story it belongs to is part of, and for a story understanding cited
        (ADR-0307 §6:1). A story the store does not hold is left out, and each story is
        read once, in the order named.

        Args:
            story_ids: The stories, in the order they are shown.
            sight: The sight the reader's pass carries, which binds every read
                (ADR-0383 §7:7): a story it does not see is one the store does not hold.
            audience: The pass's audience posture, which admits the episodes.
            visibility: Whether the reader may be shown the summary and the notes.
            scored_until: Where each summary version's score is read for the count
                (ADR-0394 §2:1), when those reads stop, on the running loop's clock, as
                :func:`~ai_assistant.orchestration.read_allowance.reads_until` gave it
                (§6:2); ``None`` reads none. Planning's views, the cited and the
                inherited, are each read so; a score not read is no one's, so where the
                mode decides the view's summary is withheld (§2:3).

        Returns:
            The short views, in the order named.

        Raises:
            StoryStoreError: If the story store cannot be read.
            MemoryStoreError: If the episodes cannot be fetched.
        """
        stories = self._stores.stories(sight)
        reads = [
            read
            for story_id in dict.fromkeys(story_ids)
            if (
                read := await self._read(
                    stories, story_id, scored=scored_until is not None, until=scored_until
                )
            )
        ]
        views, _, _ = await self._viewed(self._stores.memory(sight), reads, audience, visibility)
        return views

    async def _viewed(
        self,
        memory: Bound[MemoryStore],
        reads: Sequence[_Read],
        audience: TurnSupply,
        visibility: StoryVisibility,
    ) -> tuple[tuple[ShortView, ...], tuple[str, ...], dict[str, EpisodicMemory]]:
        """The short views of ``reads``, with the ids fetched for them and what came back.

        ADR-0282 §2:5, §2:8: the reads that choose, and only admitted ids chosen. Every
        member is read once, through the audience predicate, to choose which members are
        the latest; nothing refused is chosen or recorded. §2:6-§2:8: the chosen ids are
        then fetched for their current versions, the predicate applied again.
        """
        chosen_from = await admitted_episodes(
            memory,
            dict.fromkeys(address for read in reads for address in read.addresses()),
            audience,
        )
        latest = [read.latest(chosen_from, episodes=self._episodes) for read in reads]
        fetched = tuple(dict.fromkeys(id_ for ids in latest for id_ in ids))
        held = await admitted_episodes(memory, fetched, audience)
        views = tuple(
            read.view(visibility, ids, held) for read, ids in zip(reads, latest, strict=True)
        )
        return views, fetched, held

    async def _chosen(
        self,
        stories: Bound[StoryStore],
        place: Sequence[str],
        window: Sequence[EpisodicMemory],
        recalled: Sequence[str],
    ) -> list[str]:
        """ADR-0303 §7:9's order: the place window's, the episode window's, recall's, once.

        An activation still running may be linked (§7:7), so a place-window item's is
        looked up as any other.
        """
        chosen: dict[str, None] = {}
        windowed = (activation_of(record) for record in window)
        activations = dict.fromkeys([*place, *(one for one in windowed if one is not None)])
        for activation in activations:
            if len(chosen) >= self._limit:
                break
            member = StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation)
            for header in await stories.stories_of(member):
                chosen.setdefault(header.story_id)
        for story_id in recalled:
            chosen.setdefault(story_id)
        return list(chosen)[: self._limit]

    async def _read(
        self,
        stories: Bound[StoryStore],
        story_id: str,
        *,
        scored: bool = False,
        until: float | None = None,
    ) -> _Read | None:
        """One candidate's summary's first lines and its mark, its notes and members."""
        state = await stories.current_summary(story_id)
        if state is None:
            return None
        summary = state.summary
        newest = tuple(reversed(state.pending_notes[-self._notes :]))
        return _Read(
            story_id=story_id,
            lines=() if summary is None else summary.lines[: self._lines],
            outside=summary is not None and summary.outside,
            notes=newest,
            members=await self._members(stories, story_id, state),
            written=summary is not None,
            summary_version=None if summary is None else summary.version,
            # ADR-0394 §2:1: read where the reader reads its views scored, within the
            # allowance it was given.
            summary_score=None
            if summary is None or not scored
            else await summary_score(stories, story_id, summary.version, until=until),
            header_score=state.story.placement.reach,
            # ADR-0417 §6:2: the story's own record's score as read here.
            story_score=state.story.score,
        )

    async def _members(
        self, stories: Bound[StoryStore], story_id: str, state: StorySummaryState
    ) -> tuple[str, ...]:
        """The story's activation members, every one: its latest are chosen by occurrence.

        Link order says nothing about when an episode occurred once a merge or a move
        has appended older members (ADR-0289 §3), so the whole membership is read and
        the episodes' own instants decide which are the latest.
        """
        if state.story.merged_into is not None:
            return ()
        # Each once: a member unlinked and linked again while the pages are read comes
        # back at its new position on a later page.
        members: dict[str, None] = {}
        cursor: int | None = None
        while True:
            page = await stories.view(story_id, cursor=cursor, limit=MAX_STORY_PAGE)
            if page is None:
                break
            members |= dict.fromkeys(
                entry.member.id
                for entry in page.entries
                if entry.member.kind is StoryMemberKind.ACTIVATION
            )
            if page.next_cursor is None or page.next_cursor == cursor:
                break
            cursor = page.next_cursor
        return tuple(members)


async def summary_score(
    stories: Bound[StoryStore], story_id: str, version: int, *, until: float | None
) -> Recorded:
    """The score, say and level of the summary version ``version`` of ``story_id`` wrote.

    ADR-0393 §4:1's score and ADR-0395 §4:1's say and level, which the version carries and
    the summary it wrote shows (ADR-0395 §5:3).

    One read of the story's version log, of that version alone: its page resumes after the
    version before it, as a page's ``next_cursor`` names the version to resume after. It
    decides nothing a short view shows, so it stops at ``until``, which
    :func:`~ai_assistant.orchestration.read_allowance.reads_until` gave the reader once for
    every score it reads: a read that fails, runs past that or is not begun for want of
    time (``until`` ``None``), or a version the log does not give back, is no one, never
    wider, and unread, a stranger's at none, never more (ADR-0395 §5:3); and the view is
    read as before.
    """
    try:
        # A read is begun only within the allowance: an expired timeout cancels at the next
        # suspension, after a store that absorbs cancellation has run the read whole.
        if until is None or until <= asyncio.get_running_loop().time():
            raise TimeoutError
        async with asyncio.timeout_at(until):
            page = await stories.summary_versions(story_id, cursor=version - 1, limit=1)
    except StoryStoreError, TimeoutError:
        _log.warning("story_version_score_unread", stage="counting")
        return Recorded.unread()
    if page is not None:
        for one in page.versions:
            if one.version == version:
                return Recorded.of(one)
    return Recorded.unread()


async def admitted_episodes(
    memory: Bound[MemoryStore], addresses: Iterable[str], audience: TurnSupply
) -> dict[str, EpisodicMemory]:
    """The frozen episodes at ``addresses`` the audience admits, by address.

    One ``MemoryStore.get_many``, an open episode left out (ADR-0286 §6) and the
    audience predicate applied (ADR-0282 §2:8), so a reader is shown only what its pass
    may be shown. ``memory`` is bound to the reader's sight (ADR-0383 §7:7), so an
    episode the sight does not see is left out as one with no record is.

    Raises:
        MemoryStoreError: If the episodes cannot be read.
    """
    wanted = list(addresses)
    if not wanted:
        return {}
    found = without_open_episodes(await memory.get_many(wanted))
    episodes = [
        record for address in wanted if isinstance(record := found.get(address), EpisodicMemory)
    ]
    return {record.id: record for record in admitted_to_understanding(audience, episodes)}


# --- the story-links stage ------------------------------------------------------


@dataclass(frozen=True, slots=True)
class StoryLinksDecision:
    """The story-links stage's decision for one pass (ADR-0300 §6:10, §6:13).

    Present once the stage has made it, a failed one included, so the rule that made
    it due does not answer again. It is never saved with the episode (§12:3): the
    links are kept in the understanding record and in the story store's change log.

    Attributes:
        outcome: ``done``, or ``failed`` where the story store or the memory store
            raised.
        linked: The stories the activation was linked into, in the order linked,
            each once, a story it already belonged to included.
        started: The story the rule start minted, where it started one.
        refused: The refusals the store answered, each an outcome rather than an
            error: what the store refused, it wrote nothing for.
        error: The ``StoryStoreError`` or ``MemoryStoreError`` a ``failed`` decision
            carries; never recorded.
    """

    outcome: StageOutcome
    linked: tuple[str, ...] = ()
    started: str | None = None
    refused: tuple[StoryRefusal, ...] = ()
    error: StoryStoreError | MemoryStoreError | None = None


def _started_score(built: Score, carried: Score | None) -> Score:
    """A story the links stage starts carries (ADR-0438 §3:1): ``built``, with ``carried``."""
    return built if carried is None else scores_together(carried, built)


class StoryLinksStage:
    """Record an understanding's story links in the story store (ADR-0300 §6:12).

    It holds the holder that binds the story store, and the memory store it reads the
    homes of the earlier episodes a start would hold from (ADR-0383 §4:7), to the sight
    each run is handed (§7:7, §9:1); what it writes, it writes through the bound story
    store with the actor ``understanding`` and the activation as trigger (ADR-0289 §4:4 as
    ADR-0300 supersedes it).

    **A story the sight does not see is one never written** (§7:5, §8:2). A link naming
    one is refused by the bound store as a link into a story it does not hold, and an
    earlier episode it does not see belongs to no story it holds and is judged as one
    with no record.

    **A start holding an episode of another home, or one with no record, starts
    nothing.** The earlier episodes a start would hold are named by understanding's
    output, its ``story_links``, not picked by the stage. One with no record in the bound
    memory store, one the sight does not see included, is refused as
    ``unknown_activation``, as a story call refuses one, so the start can neither write
    an episode of another home it cannot judge nor tell the work that one exists (§4:7,
    §4:8); one held and of another home than the story's, the activation's own episode
    among them, is refused as ``another_home``. Either way nothing of the start is
    written.

    **One activation's links are recorded at a time.** "The earlier episodes that
    belong to no story by then" (§6:12) is a read and then a create, two transactions;
    two activations linking the same unstoried episode at once would each read *none*
    and start two stories where the rule starts one. The stage holds one lock across
    each run, so the second reads the story the first started and links into it. The
    hub is one resident process per data directory, so a lock in the process is the
    whole of the serialization the rule needs.
    """

    def __init__(self, *, stores: BoundStores) -> None:
        """Wire the stage to the holder of the stores it writes and reads.

        Args:
            stores: The holder giving the story store the engine surface writes too, and
                the memory store the earlier episodes' homes are read from, each bound
                to a run's sight (ADR-0383 §7:7).
        """
        self._stores = stores
        self._serial = asyncio.Lock()

    async def record(  # noqa: PLR0913 — ADR-0417 §6 adds the work's say and level
        self,
        links: Sequence[StoryMember],
        *,
        sight: Sight,
        activation_id: str,
        home: RecordHome,
        placement: Placement,
        said: tuple[SayField, LevelField],
        senders: Sequence[InputSender],
        requesters: Sequence[Speaker],
        facts_recorded: bool,
        carried: Score | None = None,
    ) -> StoryLinksDecision:
        """Write the links of one activation's latest recorded understanding.

        Args:
            links: The understanding's ``story_links``, in proposal order.
            sight: The sight the activation's pass carries, which binds every read and
                write the run makes (ADR-0383 §7:5, §7:7).
            activation_id: The activation the understanding is of.
            home: The home the activation's captured episode derives, which a link
                naming it is judged against (ADR-0383 §4:7, ADR-0431 §2:1,
                ``ActivationState.episode_home``).
            placement: The placement a record the work writes takes: its home's people
                while ADR-0393 §4:4 holds (``ActivationState.score_for``). A story the
                run changes takes it by the rule's score (:func:`rule_score`).
            said: The work's say and level when written (``ActivationState.said_now``):
                a story the run starts carries the work's score, §9's conversion of the
                two with ``placement`` (ADR-0417 §6's row), its home derived from it.
            carried: The activation's score as a write the work makes takes it in, read
                with ``said`` (``ActivationState.carried_score``): a story the run starts
                and its note carry it beside the work's score (ADR-0438 §3:1). ``None``
                for a caller holding no work, whose writes are scored as built.
            senders: Every sender of every input the work holds (``held_senders``).
            requesters: The work's requesters (``ActivationState.requesters``).
            facts_recorded: Whether the work's facts were recorded. With ``senders``
                and ``requesters``, required: they decide whether the run writes to no
                story (:func:`links_nothing`).

        Returns:
            The decision: ``done`` with what was linked, started and refused, or
            ``failed`` carrying the ``StoryStoreError`` or ``MemoryStoreError`` a store
            raised. Writes made before a failure stand, each its own transaction.
        """
        bound = self._stores.stories(sight)
        writes = _Writes(
            bound,
            self._stores.memory(sight),
            activation_id,
            home,
            _started_score(converted_score(*said, placement), carried),
            rule_score(placement),
            links=not (
                guarded := links_nothing(senders, requesters, facts_recorded=facts_recorded)
            ),
        )
        try:
            async with self._serial:
                unstoried: list[StoryMember] = []
                for member in links:
                    if member.kind is StoryMemberKind.STORY:
                        await writes.link(member.id)
                        continue
                    # :func:`links_nothing`: as on ``main``, where such a work held no
                    # story an episode is in, the episode is taken as in none.
                    stories = () if guarded else await bound.stories_of(member)
                    if not stories:
                        unstoried.append(member)
                    for header in stories:
                        await writes.link(header.story_id)
                if unstoried:
                    await writes.start(unstoried)
        except (StoryStoreError, MemoryStoreError) as exc:
            _log.warning("story_links_failed", stage="story_links")
            return writes.decision(StageOutcome.FAILED, error=exc)
        _log.info(
            "story_links",
            stage="story_links",
            links=len(links),
            linked=len(writes.linked),
            started=writes.started is not None,
            refused=len(writes.refused),
        )
        return writes.decision(StageOutcome.DONE)


def links_nothing(
    senders: Iterable[InputSender], requesters: Iterable[Speaker], *, facts_recorded: bool
) -> bool:
    """Whether a work writes to no stored story: an A1 or an A3 work's, or one with no facts.

    Where any sender is unidentified (ADR-0442 §14's row A1) or an entity (row A3), any
    requester is an entity, the hub among them, or the work's facts were not recorded
    (ADR-0452 §5): the decision that records it. A requester that is Unknown, an event's
    or a task's whose stored requesters are Unknown (row A2), is not by itself one. Rows
    A1 and A3 record what such a work now **holds**, a story of anyone among it
    (ADR-0452 §2:1), and no row records that it may also **write** to such a story, a
    member, a start or a note, which would add to it and could narrow it (ADR-0433 §2:2):
    ``main``'s withholding store refused each, the story held by no home its sight saw.
    So this guard keeps that unlisted outcome at ``main``'s, the coordinator's ruling,
    until a decision lists it, at this stage (a link and a start naming an earlier
    episode) and at planning's writing story calls (``StoryCalls``), each answered in
    the words ``main`` answered it. A start holding the work's own episode alone, which
    ``main`` wrote (ADR-0383 §7:4), stays. An event's work (row A2) is not guarded and
    stays as ADR-0448 §2 records it.

    Args:
        senders: Every sender of every input the work holds.
        requesters: The work's requesters.
        facts_recorded: Whether the work's facts were recorded.

    Returns:
        Whether its run links nothing.
    """
    if not facts_recorded:
        return True
    if any(
        isinstance(one.speaker, Unknown) or identity_kind(one.speaker) is not IdentityKind.PERSON
        for one in senders
    ):
        return True
    return any(
        not isinstance(one, Unknown) and identity_kind(one) is not IdentityKind.PERSON
        for one in requesters
    )


class _Writes:
    """One stage run's writes, and what they did."""

    def __init__(  # noqa: PLR0913 — the stores, the activation, its home and two scores
        self,
        stories: Bound[StoryStore],
        memory: Bound[MemoryStore],
        activation_id: str,
        home: RecordHome,
        minting: Score,
        changing: Score,
        *,
        links: bool = True,
    ) -> None:
        self._stories = stories
        self._links = links
        self._memory = memory
        self._trigger = activation_id
        self._home = home
        self._minting = minting
        self._changing = changing
        self._activation = StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation_id)
        self.linked: dict[str, None] = {}
        self.started: str | None = None
        self.refused: list[StoryRefusal] = []

    async def link(self, story_id: str) -> None:
        """Link the activation into ``story_id``, following a merge to where it went.

        Every merge is followed, however long the chain: a merged story is never written
        and never a merge target, so a chain ends at a story that is not merged. A
        target named twice is a store contradicting itself, and its refusal is recorded
        rather than followed for ever.
        """
        if not self._links:
            # :func:`links_nothing`: refused as a link to a story never written, as the
            # withholding store refused it on ``main``.
            self.refused.append(
                StoryRefusal(reason=StoryRefusalReason.UNKNOWN_STORY, story_id=story_id)
            )
            return
        target = story_id
        followed: set[str] = set()
        refusal: StoryRefusal | None = None
        while target not in followed:
            followed.add(target)
            if await self._of_another_home(target):
                self.refused.append(
                    StoryRefusal(reason=StoryRefusalReason.ANOTHER_HOME, story_id=target)
                )
                return
            outcome = await self._stories.link(
                target,
                [self._activation],
                actor=StoryActor.UNDERSTANDING,
                trigger=self._trigger,
                # ADR-0417 §4:5: a story the work changes takes the score its rule gives.
                score=self._changing,
            )
            refusal = outcome.refusal
            if refusal is None:
                assert outcome.story_id is not None  # noqa: S101 — an applied write names its story
                self.linked.setdefault(outcome.story_id)
                return
            if refusal.reason is not StoryRefusalReason.MERGED_STORY or refusal.merged_into is None:
                self.refused.append(refusal)
                return
            target = refusal.merged_into
        if refusal is not None:
            self.refused.append(refusal)

    async def _of_another_home(self, story_id: str) -> bool:
        """Whether ``story_id`` is a standing story of another home than this activation's.

        The activation's episode has the home its score derives (ADR-0431 §2:1), which
        this run was handed, and a story names that episode in another store file, so the
        stage, the code that writes the name, refuses the link (§4:7) and writes nothing.
        A story not there, or merged, is left to the store's own refusal, which the link
        loop reads and follows; a merge never joins two homes, so the story it went into
        is judged when the loop reaches it.
        """
        header = await self._stories.header(story_id)
        return header is not None and header.merged_into is None and header.home != self._home

    async def start(self, members: Sequence[StoryMember]) -> None:
        """Start one story holding the earlier episodes in no story, and the activation.

        Refused, with nothing written, where an earlier episode the start would hold has
        no record in the memory store bound to the run's sight, ``unknown_activation`` as
        a story call refuses one (ADR-0289 §4); or where one held is of another home than
        the story's, the one its minting score derives (ADR-0417 §9), which need not be
        the work's, ``another_home`` (ADR-0383 §4:7). An earlier episode the sight
        does not see is one with no record (§8:2), so a start never writes one of another
        home it cannot judge, and its refusal is the one a never-written episode gets
        (§4:8). The activation's own episode is judged too, by the home it derives as
        this run was handed it (``ActivationState.episode_home``), not read back: an
        episode written before a join lowered its work to none keeps the owner's stamp
        and its home (ADR-0435 §3:2, ADR-0431 §2:4) while the story's minting score may
        derive the shared things, and a story holding it would name a record of another
        home (ADR-0383 §4:7, ADR-0431 §2:4); refused ``another_home`` before anything is
        read or written.
        """
        if self._home != derived_home(self._minting):
            # ADR-0383 §4:7, ADR-0431 §2:4: the story would name this activation's own
            # episode, of another home than the one the story's score derives.
            self.refused.append(StoryRefusal(reason=StoryRefusalReason.ANOTHER_HOME))
            return
        earlier = [member for member in members if member != self._activation]
        if not self._links and earlier:
            # :func:`links_nothing`: refused as ``main`` refused it, the earlier episode
            # one with no record for a sight that held none of anyone's.
            self.refused.append(
                StoryRefusal(reason=StoryRefusalReason.UNKNOWN_ACTIVATION, member=earlier[0])
            )
            return
        if (unknown := await unknown_activation(self._memory, earlier)) is not None:
            self.refused.append(unknown)
            return
        # ADR-0383 §4:7: the members are of the story's home, the one its minting score
        # derives (ADR-0417 §9), which need not be the work's.
        if await of_another_home(self._memory, members, derived_home(self._minting)) is not None:
            self.refused.append(StoryRefusal(reason=StoryRefusalReason.ANOTHER_HOME))
            return
        outcome = await self._stories.create(
            [*members, self._activation],
            score=self._minting,
            actor=StoryActor.UNDERSTANDING,
            trigger=self._trigger,
        )
        if outcome.refusal is not None:
            self.refused.append(outcome.refusal)
            return
        self.started = outcome.story_id

    def decision(
        self, outcome: StageOutcome, *, error: StoryStoreError | MemoryStoreError | None = None
    ) -> StoryLinksDecision:
        """What the run did, as the stage's decision."""
        return StoryLinksDecision(
            outcome=outcome,
            linked=tuple(self.linked),
            started=self.started,
            refused=tuple(self.refused),
            error=error,
        )
