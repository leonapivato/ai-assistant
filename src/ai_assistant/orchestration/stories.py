"""The engine's side of the story surface (ADR-0289 §4).

Six things the engine adds to the story store, and nothing else:

* **The existence check** (:func:`unknown_activation`). Before a create or a link
  naming an activation member, each activation's record is read at
  ``activation:<activation_id>`` through ``MemoryStore.get``, and the write is
  refused where none is there. An open episode is a record there (ADR-0286 §6), so a
  running activation can be linked. A merge, a split or a move (ADR-0300 §3:14)
  checks nothing: each moves members a story already holds, so an activation whose
  episode has since been forgotten moves with the rest. The story store itself reads
  no other store (§1).
* **The home check** (:func:`of_another_home`, ADR-0383 §4:7). A story and the episode
  it names as a member are in two store files, so the code that writes the name refuses
  an activation member whose episode is held and of another home than the story's. An
  episode with no record is passed over, so the rule above still holds for a merge, a
  split or a move.
* **The created story's score** (:func:`created_story`, ADR-0443 §3:1). A story the
  owner creates is checked and scored from one read of its member episodes: the command's
  own stamp taken together with the score of each, as ADR-0417 §6's ``StoryHeader`` row gives a
  header "the scores of the records it was made from"; a story member's privacy is the
  story store's to narrow by, in its own file.
* **The resolved view** (:func:`resolved_view`). Each activation member is resolved
  to its episode's ``EpisodeSummary``, or marked forgotten where no record is there
  any more; each story member to its id and its current member count, one level deep.
* **The payload fit** (:func:`fitted`). A page too large for the contract's payload
  limit is re-read at a smaller page size, so the caller gets the largest page that
  fits with a cursor resuming after it, rather than a refusal.
* **The owner's summary** (:func:`owner_summary`, ADR-0303 §10:2). A story's summary
  and its mark, and its newest notes with whether each is pending, under ADR-0304 §4's
  minimum for the owner as reader: decided by
  :mod:`~ai_assistant.orchestration.story_privacy`, the one statement of that rule.

Shared by :class:`~ai_assistant.orchestration.engine.Engine` and the canonical fake
engine, so the two cannot answer one call two ways. No stage, phase, rule or prompt
reads the surface's checks, views or fits (§4): what understanding is shown of a story,
and what its stage writes, are :mod:`~ai_assistant.orchestration.story_links`' (ADR-0300
§6), which shares only :func:`episode_address`, the one spelling of an episode's address.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from ai_assistant.core.episode_encoding import summary_of
from ai_assistant.core.errors import StoryStoreError
from ai_assistant.core.types import (
    MAX_STORY_PAGE,
    EpisodicMemory,
    Placement,
    StoryMember,
    StoryMemberKind,
    StoryMemberView,
    StoryRefusal,
    StoryRefusalReason,
    StorySummaryView,
    StorySummaryViewNote,
    StoryView,
    scores_together,
)
from ai_assistant.orchestration.payloads import canonical_payload, check_payload
from ai_assistant.orchestration.story_privacy import SummaryVisibility

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from ai_assistant.core.protocols import MemoryStore, StoryStore
    from ai_assistant.core.types import (
        RecordHome,
        Score,
        StoryNote,
        StorySummaryState,
    )
    from ai_assistant.orchestration.bound_stores import Bound


async def summary_score(state: StorySummaryState, stories: Bound[StoryStore]) -> Placement:
    """The score of what a reader of ``state`` is shown of a story (ADR-0393 §4:3).

    A summary is the text of the version that wrote it, which carries its score; a kept
    summary carries none of its own. So a producer shown a story's summary meets in that
    version's score, read by its number through ``stories``, the store bound to the
    producer's sight, with the story's own. A story with no summary, or one whose version
    the read does not give back, is scored by its header alone.

    Args:
        state: The story's summary state, as the producer read it.
        stories: The story store bound to the producer's sight.

    Returns:
        The meet of the story's score and its summary version's.

    Raises:
        StoryStoreError: If the store cannot be read.
    """
    scores = [state.story.placement]
    summary = state.summary
    if summary is not None:
        page = await stories.summary_versions(
            state.story.story_id, cursor=summary.version - 1, limit=1
        )
        scores.extend(
            one.placement
            for one in (() if page is None else page.versions)
            if one.version == summary.version
        )
    return Placement.narrowest_of(scores)


def episode_address(activation_id: str) -> str:
    """The address of an activation's episode (ADR-0283 §2)."""
    return f"activation:{activation_id}"


async def unknown_activation(
    memory: Bound[MemoryStore], members: Sequence[StoryMember]
) -> StoryRefusal | None:
    """Refuse the first activation member with no record at its episode's address.

    Read through :meth:`~ai_assistant.core.protocols.MemoryStore.get_many`, which
    never disagrees with ``get`` (ADR-0086 §6), so a whole member list is judged
    against one state of the memory store.

    Args:
        memory: The memory store, bound to the sight of the work or the owner's act that
            makes the write (ADR-0383 §7:7, ADR-0385 §3:1): an episode it does not see
            is one with no record.
        members: The members a create or a link names.

    Returns:
        A ``unknown_activation`` refusal naming the first member with no record, or
        ``None`` where every activation member has one.
    """
    activations = [member for member in members if member.kind is StoryMemberKind.ACTIVATION]
    if not activations:
        return None
    found = await memory.get_many([episode_address(member.id) for member in activations])
    for member in activations:
        if not isinstance(found.get(episode_address(member.id)), EpisodicMemory):
            return StoryRefusal(reason=StoryRefusalReason.UNKNOWN_ACTIVATION, member=member)
    return None


async def of_another_home(
    memory: Bound[MemoryStore], members: Sequence[StoryMember], home: RecordHome
) -> StoryMember | None:
    """The first activation member whose episode is held and of another home than ``home``.

    A story names an episode as a member, and the two are in two store files, so the
    code that writes the name is the writer that refuses a member of another home
    (ADR-0383 §4:7, its third item and its last sentence). ``home`` is the home of the
    story the member would be written into: the home a story being minted is created
    with, or the stored home of the story linked, moved to or split from.

    Only an episode the memory store holds is judged: one with no record is passed
    over, so that a merge, a split or a move still carries an activation whose episode
    has since been forgotten (ADR-0289 §4:3), and a create or a link refuses one with no
    record through :func:`unknown_activation`, as it did. Read through
    :meth:`~ai_assistant.core.protocols.MemoryStore.get_many`, so a whole member list is
    judged against one state of the memory store.

    Args:
        memory: The memory store the episodes are read from, bound to the writer's sight.
        members: The members the write names; story members are the story store's to
            judge, in its own file.
        home: The home of the story the members would be written into.

    Returns:
        The first activation member of another home, or ``None``.
    """
    activations = [member for member in members if member.kind is StoryMemberKind.ACTIVATION]
    if not activations:
        return None
    found = await memory.get_many([episode_address(member.id) for member in activations])
    for member in activations:
        record = found.get(episode_address(member.id))
        if isinstance(record, EpisodicMemory) and record.home != home:
            return member
    return None


async def created_story(
    memory: Bound[MemoryStore],
    members: Sequence[StoryMember],
    stamp: Score,
    *,
    home: RecordHome | None,
) -> Score | StoryRefusal:
    """A create's checks and the score of the story it mints, from one read (ADR-0443 §3:1).

    Every activation member's episode is read once, through
    :meth:`~ai_assistant.core.protocols.MemoryStore.get_many`, and that one snapshot is
    what the create is judged and scored by: the first member with no record there is
    refused ``unknown_activation``, as :func:`unknown_activation` refuses it; where
    ``home`` is given, a member whose episode is of another home is refused
    ``another_home`` (ADR-0383 §4:7), as :func:`of_another_home` finds it; and otherwise
    the story's score is the command's own stamp taken together with the score of each
    member's episode (ADR-0417 §6's ``StoryHeader`` row, ADR-0420 §9:1's "a story's
    records'"). **One read, not one per question**: an episode forgotten between a check
    and a second read would otherwise pass the check and drop its score, minting the
    story wider than the episode it holds (the review's adversarial 1 on tree
    ``992f6121c397``). A story member adds nothing here; the story store narrows the story
    it mints to that member's privacy (ADR-0390 §5:5).

    Args:
        memory: The memory store, bound to the owner's sight.
        members: The members the create names.
        stamp: The command's own stamp, as one score.
        home: The home of the story minted, whose members' episodes must share it; or
            ``None`` for a caller that leaves the home to the store.

    Returns:
        The score the story is minted with, or the refusal.
    """
    activations = [member for member in members if member.kind is StoryMemberKind.ACTIVATION]
    if not activations:
        return stamp
    found = await memory.get_many([episode_address(member.id) for member in activations])
    episodes: list[EpisodicMemory] = []
    for member in activations:
        record = found.get(episode_address(member.id))
        if not isinstance(record, EpisodicMemory):
            return StoryRefusal(reason=StoryRefusalReason.UNKNOWN_ACTIVATION, member=member)
        episodes.append(record)
    if home is not None and any(one.home != home for one in episodes):
        return StoryRefusal(reason=StoryRefusalReason.ANOTHER_HOME)
    score = stamp
    for one in episodes:
        score = scores_together(score, one.score)
    return score


async def resolved_view(
    stories: Bound[StoryStore],
    memory: Bound[MemoryStore],
    story_id: str,
    *,
    cursor: int | None,
    limit: int,
) -> StoryView | None:
    """Read one page of a story's view and resolve its members (ADR-0289 §4).

    Both stores are bound to the owner's sight (ADR-0385 §4:1), so an episode it does not
    see resolves as forgotten, as one with no record does.

    Raises:
        StoryStoreError: If the story store cannot be read, or holds a story member
            it cannot read back — a store that contradicts itself.
        MemoryStoreError: If an activation's record cannot be read.
    """
    page = await stories.view(story_id, cursor=cursor, limit=limit)
    if page is None:
        return None
    addresses = [
        episode_address(entry.member.id)
        for entry in page.entries
        if entry.member.kind is StoryMemberKind.ACTIVATION
    ]
    found = await memory.get_many(addresses) if addresses else {}
    members: list[StoryMemberView] = []
    for entry in page.entries:
        if entry.member.kind is StoryMemberKind.ACTIVATION:
            record = found.get(episode_address(entry.member.id))
            episode = summary_of(record) if isinstance(record, EpisodicMemory) else None
            count = None
        else:
            inner = await stories.view(entry.member.id, limit=1)
            if inner is None:
                msg = f"story {story_id!r} holds story {entry.member.id!r}, which it cannot read"
                raise StoryStoreError(msg)
            episode = None
            count = inner.member_count
        members.append(
            StoryMemberView(
                position=entry.position,
                member=entry.member,
                linked_at=entry.linked_at,
                actor=entry.actor,
                episode=episode,
                forgotten=entry.member.kind is StoryMemberKind.ACTIVATION and episode is None,
                member_count=count,
            )
        )
    return StoryView(
        story=page.story,
        member_count=page.member_count,
        members=tuple(members),
        next_cursor=page.next_cursor,
    )


#: How many of a story's notes the owner's summary view lists, newest first, where its
#: caller names no bound (ADR-0303 §10:2). The composition root wires its own constant,
#: ``STORY_SUMMARY_VIEW_NOTES``, into the engine; this is the default the canonical fake
#: engine and an engine built without one read.
DEFAULT_STORY_SUMMARY_VIEW_NOTES: Final = 20

#: How many times the owner's summary is read before the reads are given up as never
#: agreeing. Each attempt brackets the notes between two reads of the summary's state, and
#: one that a write lands inside is read again. The window is a few reads long, so a
#: store written inside it this many times running is answered with the store error the
#: read already declares, rather than with a view no one read.
_SUMMARY_READS: Final = 5


#: The owner reading directly may be shown every record placed for the owner alone, so
#: every note and the summary (ADR-0303 §3:9, ADR-0304 §4:1).
_OWNER: Final = SummaryVisibility(owner_records=True)


async def owner_summary(
    stories: Bound[StoryStore],
    story_id: str,
    *,
    notes: int = DEFAULT_STORY_SUMMARY_VIEW_NOTES,
) -> StorySummaryView | None:
    """Read a story's summary as the owner is shown it (ADR-0303 §10:2).

    The summary and what is pending on it are one read of the story store; the
    story's notes are then read page by page, and the newest ``notes`` of them listed,
    each with whether it is pending. The notes are read between two reads of the summary's
    state, and the view is built only where the two are the same read, ``as_of``
    included: every write that adds, carries or takes in a note advances the counter
    ``as_of`` reports (ADR-0300 §3:8), so two reads naming one ``as_of`` bracket a
    listing no such write landed inside, and each note listed is shown pending exactly
    as it stood. A write to another story advances it too, and costs a read again, not
    a wrong answer.

    **Under ADR-0304 §4's minimum, for the owner as reader.** The owner may be shown a
    record placed for the owner alone, so every note is shown (ADR-0303 §3:9) and so is
    the summary (ADR-0304 §4:1), whatever stands behind it (§4:3): no version log is
    walked and no episode is looked up, so no memory store is read.

    Returns:
        The summary, or ``None`` where the store holds no such story. A merged story's
        carries its header alone.

    Raises:
        StoryStoreError: If the story store cannot be read, or the story was written
            between every one of :data:`_SUMMARY_READS` bracketed reads.
    """
    for _ in range(_SUMMARY_READS):
        state = await stories.current_summary(story_id)
        if state is None:
            return None
        if state.story.merged_into is not None:
            return StorySummaryView(story=state.story)
        held = await _all_notes(stories, story_id)
        if await stories.current_summary(story_id) == state:
            return _summary_view(state, held, notes=notes)
    msg = "the story was written while its summary was read, every time it was read"
    raise StoryStoreError(msg)


def _summary_view(
    state: StorySummaryState, held: list[StoryNote], *, notes: int
) -> StorySummaryView:
    """The owner's view of a summary read as ``state`` stood, with every note it held."""
    summary = state.summary
    shown = summary is not None and _OWNER.summary()
    newest = [note for note in reversed(held) if _OWNER.note(note)][:notes]
    pending = {note.note_id for note in state.pending_notes}
    return StorySummaryView(
        story=state.story,
        version=None if summary is None else summary.version,
        tidied_at=None if summary is None else summary.written_at,
        lines=summary.lines if shown and summary is not None else (),
        outside=summary.outside if shown and summary is not None else False,
        withheld=summary is not None and not shown,
        notes=tuple(
            StorySummaryViewNote(note=note, pending=note.note_id in pending) for note in newest
        ),
        more_notes=max(0, len(held) - len(newest)),
    )


async def _all_notes(stories: Bound[StoryStore], story_id: str) -> list[StoryNote]:
    """Every note the story holds, in the order they were written, read page by page."""
    found: list[StoryNote] = []
    cursor: int | None = None
    while True:
        listed = await stories.notes(story_id, cursor=cursor, limit=MAX_STORY_PAGE)
        if listed is None:
            return found
        found.extend(listed.notes)
        following = listed.next_cursor
        if following is None or following == cursor:
            return found
        cursor = following


async def fitted[P](
    read: Callable[[int], Awaitable[P | None]],
    limit: int,
    *,
    max_bytes: int,
    subject: str,
) -> P | None:
    """The largest page ``read`` returns at or below ``limit`` that fits the payload limit.

    The page at ``limit`` is returned as it is where it fits. Otherwise smaller page
    sizes are read by bisection and the largest that fits is returned, carrying the
    cursor the store gave it — so the caller resumes after the last item it was
    handed and loses nothing. Where not even one item fits, the oversized page earns
    the ordinary structured size refusal.

    Raises:
        OversizedValueError: If a page of one item does not fit.
    """
    page = await read(limit)
    if page is None or len(canonical_payload(page)) <= max_bytes:
        return page
    best: P | None = None
    low, high = 1, limit - 1
    while low <= high:
        size = (low + high) // 2
        candidate = await read(size)
        if candidate is None:
            return None
        if len(canonical_payload(candidate)) <= max_bytes:
            best = candidate
            low = size + 1
        else:
            high = size - 1
    if best is None:
        check_payload(page, max_bytes=max_bytes, subject=subject)
        msg = "an oversized page was unexpectedly admitted"
        raise AssertionError(msg)
    return best
