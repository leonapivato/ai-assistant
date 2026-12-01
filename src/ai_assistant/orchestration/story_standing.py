"""Where a matter stands, worked out from the records for one reader (ADR-0300 §8).

No record stores where a matter stands (ADR-0300 §2:1). Each time a reader needs it,
:func:`story_standing` assembles it from the story store's clean view and the
episodes its members name:

* **What was done** (``done``), from the effect records of the story's current
  episodes (ADR-0306 §6), read with ``PlanStore.activation_effects`` for the episodes
  the reader is shown: each call's record, unknown first, then not done, then done, and
  most recent first within each. A record still carrying no outcome is unknown, never
  done (ADR-0306 §5:5). A message's record is not listed: what was done is what the
  activations' calls did, and the messages they wrote are their episodes' own. Where no
  plan store is handed in, as on the canonical fake engine, which holds none, nothing
  is listed.
* **When things happened** (``recent`` and ``earlier``), a short timeline of the
  member episodes by each episode's own instant and latest understood meaning, most
  recent first, the newest :data:`~ai_assistant.core.types.STORY_STANDING_RECENT`
  one by one and the older ones summarised as counts.
* **The related matters** (``related``), the stories the story is part of, read
  with ``StoryStore.stories_of``, then the stories it contains, its story members,
  each by its id and member count, one level deep (ADR-0289 §4:5).

**Per reader** (§8, §11). Nothing is stored per view, so the reader is an argument
and each episode is shown only where it may be shown to that reader:

* :data:`OWNER_READER`, the owner reading directly through the story commands, is
  shown every live episode, an open one marked in progress: the owner's direct
  inspection reads every record, outside the eligibility filters of automatic
  model-facing reads (ADR-0275 §7, §10).
* A model-facing reader within an activation pass, planning once the phases build
  it, is named by that pass's audience posture, a
  :data:`~ai_assistant.orchestration.disclosure.TurnSupply`. It is shown an episode
  only where the pass's audience admits it, by the predicate every phase applies to
  what it reads (ADR-0282 §2:8), and never an open one, which is never a model input
  (ADR-0286 §6). An episode not shown is not counted either.

An **outside episode** is marked (ADR-0303 §3:2, §3:8): one holding an input that is
outside, read by its parties with its relay mark (ADR-0351 §5:1, §5:7, §8:3), or whose
activation's record of what it read shows outside content.

**Under ADR-0303 §3's privacy default.** Where a matter stands carries no summary and no
note: it is worked out from the records, and the summary is the story summary view's
(:func:`~ai_assistant.orchestration.stories.owner_summary`). So §3:9-§3:12, which decide
a note and a summary, have nothing of it to withhold, and what it shows each reader is
exactly the episodes that reader may be shown, by the rule above. No episode it shows
decides whether a summary is shown either: nothing behind a summary does (ADR-0304 §4:3).

This module is apart from :mod:`ai_assistant.orchestration.stories`, which is the
engine's own story surface and documents that no stage reads it: planning reads
where a matter stands (§8's table, §10), and the engine's story commands will read
it too, so both take it from here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from ai_assistant.core.errors import StoryStoreError
from ai_assistant.core.types import (
    MAX_STORY_PAGE,
    STORY_STANDING_RECENT,
    EpisodicMemory,
    StoryEffectState,
    StoryEntry,
    StoryMember,
    StoryMemberKind,
    StoryRelated,
    StoryRelation,
    StoryStanding,
    StoryStandingEarlier,
    StoryStandingEffect,
    StoryStandingEpisode,
    ToolOutcome,
    rests_on_recorded_external_content,
)
from ai_assistant.orchestration.disclosure import TurnSupply, admitted_to_understanding
from ai_assistant.orchestration.episode_reads import without_open_episodes
from ai_assistant.orchestration.outside_content import holds_outside
from ai_assistant.orchestration.said import NOTHING, Recorded
from ai_assistant.orchestration.stories import episode_address

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from ai_assistant.core.protocols import MemoryStore, PlanStore, StoryStore
    from ai_assistant.core.types import ActivationEffect, MemoryRecord, PeopleSet, StoryHeader
    from ai_assistant.orchestration.bound_stores import Bound


@final
@dataclass(frozen=True, slots=True)
class OwnerReader:
    """The owner, reading where a matter stands directly (ADR-0300 §8's table).

    Shown every live episode a story holds, an open one marked in progress, as the
    owner's direct inspection reads every record (ADR-0275 §7, §10).
    """


#: The one owner reader.
OWNER_READER: Final = OwnerReader()

#: Who is reading where a matter stands: the owner directly, or a model-facing reader
#: within an activation pass, named by that pass's audience posture (ADR-0300 §8, §11).
type StandingReader = OwnerReader | TurnSupply

#: What an effect record's outcome makes of the thing done (ADR-0306 §6): ``succeeded``
#: is done, ``failed`` not done and ``indeterminate`` unknown. A record with no outcome
#: yet is unknown too.
_EFFECT_STATES: Final = {
    ToolOutcome.SUCCEEDED: StoryEffectState.DONE,
    ToolOutcome.FAILED: StoryEffectState.NOT_DONE,
    ToolOutcome.INDETERMINATE: StoryEffectState.UNKNOWN,
}

#: The order ADR-0300 §8:1 lists what was done in, by state.
_EFFECT_RANK: Final = {
    StoryEffectState.UNKNOWN: 0,
    StoryEffectState.NOT_DONE: 1,
    StoryEffectState.DONE: 2,
}


async def story_standing(
    stories: Bound[StoryStore],
    memory: Bound[MemoryStore],
    story_id: str,
    *,
    reader: StandingReader,
    plans: Bound[PlanStore] | None = None,
) -> StoryStanding | None:
    """Assemble where a story's matter stands, for one reader (ADR-0300 §8:1).

    The clean view is read page by page, then every activation member's episode with
    one ``MemoryStore.get_many``, then the stories the story is part of. A story
    written between those reads is read as it stood at each, and nothing here is one
    snapshot of both stores; nothing needs to be, since nothing is stored from it.
    Each member and each related story is shown once all the same, as the latest
    read saw it: a member unlinked and linked again between two pages is kept at its
    later entry, and a story the reverse lookup names as one the story is part of is
    not also listed as one it contains.

    Every store is bound to the reader's sight: a work's (ADR-0383 §7:7), or the
    owner's for the owner's own act (ADR-0385 §3:1), so a record that sight does not see
    is not there to show.

    Args:
        stories: The story store.
        memory: The memory store holding the members' episodes.
        story_id: The story to read.
        reader: Who is reading, which decides the episodes shown.
        plans: The plan store holding the effect records, or ``None`` where there is
            none to read, which lists nothing done.

    Returns:
        Where the matter stands, or ``None`` where the store holds no such story. A
        merged story's carries its header alone, naming where it went.

    Raises:
        ValueError: If ``story_id`` is malformed.
        StoryStoreError: If the story store cannot be read, or holds a story member
            it cannot read back.
        MemoryStoreError: If an episode cannot be read.
        PlanningError: If the effect records cannot be read.
    """
    read = await story_standing_scored(stories, memory, story_id, reader=reader, plans=plans)
    return None if read is None else read[0]


async def story_standing_scored(  # noqa: PLR0913 — the two stores, the story, the reader, the effects and what is kept
    stories: Bound[StoryStore],
    memory: Bound[MemoryStore],
    story_id: str,
    *,
    reader: StandingReader,
    plans: Bound[PlanStore] | None = None,
    keeps: Callable[[PeopleSet], bool] | None = None,
) -> tuple[StoryStanding, tuple[Recorded, ...]] | None:
    """:func:`story_standing`'s read, with each record it is built from.

    The score of the story's header, of each episode it shows, of each effect record it
    lists and of each related story's header, whose relation and member count it shows
    (ADR-0394 §2:1): a view code builds from records, whose people are their meet; and the
    say and level of each episode, a header and an effect record carrying neither
    (ADR-0395 §4:1, §5:3). A merged story's standing, naming where it went, is built from
    its header alone.

    With ``keeps``, the view is built from the records it keeps alone, decided record
    by record before anything is built from them (ADR-0394 §2:3): an episode, an effect
    record or a related story whose score it refuses is left out, and the timeline's
    counts are made over those kept.

    Raises:
        As :func:`story_standing`.
    """
    page = await stories.view(story_id, limit=MAX_STORY_PAGE)
    if page is None:
        return None
    if page.story.merged_into is not None:
        return StoryStanding(story=page.story), (_header(page.story),)
    entries: dict[StoryMember, StoryEntry] = {}
    _keep_latest(entries, page.entries)
    cursor = page.next_cursor
    while cursor is not None:
        more = await stories.view(story_id, cursor=cursor, limit=MAX_STORY_PAGE)
        if more is None:
            break
        _keep_latest(entries, more.entries)
        cursor = more.next_cursor
    members = list(entries.values())
    shown = await _shown(memory, members, reader)
    if keeps is not None:
        shown = [(record, entry) for record, entry in shown if keeps(record.placement.reach)]
    recent, earlier = _timeline(shown)
    done, effects = await _done(plans, shown, keeps)
    related, headers = await _related(stories, page.story, members, keeps)
    standing = StoryStanding(
        story=page.story,
        done=done,
        recent=recent,
        earlier=earlier,
        related=related,
    )
    return standing, (
        _header(page.story),
        *(Recorded.of(record) for record, _ in shown),
        *(Recorded(people=one.placement.reach, said=NOTHING) for one in effects),
        *(_header(header) for header in headers),
    )


def _header(header: StoryHeader) -> Recorded:
    """A story's header as a standing is built from it: its score, carrying no say or level."""
    return Recorded(people=header.placement.reach, said=NOTHING)


def _keep_latest(entries: dict[StoryMember, StoryEntry], page: Sequence[StoryEntry]) -> None:
    """Add a page's entries in link order, a member read twice kept at its later entry."""
    for entry in page:
        entries.pop(entry.member, None)
        entries[entry.member] = entry


async def _shown(
    memory: Bound[MemoryStore], entries: Sequence[StoryEntry], reader: StandingReader
) -> list[tuple[EpisodicMemory, StoryEntry]]:
    """The episodes of ``entries``' activation members this reader may be shown.

    Each is paired with its member's entry, which names the activation and whose
    position breaks a tie between two episodes of one instant in favour of the one
    linked later.
    """
    members = {
        episode_address(entry.member.id): entry
        for entry in entries
        if entry.member.kind is StoryMemberKind.ACTIVATION
    }
    if not members:
        return []
    found: Mapping[str, MemoryRecord] = await memory.get_many(list(members))
    if not isinstance(reader, OwnerReader):
        found = without_open_episodes(found)
    episodes = [
        record for address in members if isinstance(record := found.get(address), EpisodicMemory)
    ]
    if not isinstance(reader, OwnerReader):
        episodes = list(admitted_to_understanding(reader, episodes))
    return [(record, members[record.id]) for record in episodes]


async def _done(
    plans: Bound[PlanStore] | None,
    shown: Sequence[tuple[EpisodicMemory, StoryEntry]],
    keeps: Callable[[PeopleSet], bool] | None = None,
) -> tuple[tuple[StoryStandingEffect, ...], tuple[ActivationEffect, ...]]:
    """What was done, from the effect records of the episodes shown (ADR-0300 §8:1).

    Only the episodes this reader is shown are read, so a reader is never told of an
    effect of an episode it may not be shown. Each call's record is listed, by the
    activation that made it, never a story (§8:2), and when it was claimed; unknown
    first, then not done, then done, the most recently claimed first within each.
    """
    if plans is None or not shown:
        return (), ()
    recorded: Sequence[ActivationEffect] = await plans.activation_effects(
        [entry.member.id for _, entry in shown]
    )
    if keeps is not None:
        recorded = [one for one in recorded if keeps(one.placement.reach)]
    effects = [
        StoryStandingEffect(
            activation_id=one.activation_id,
            state=(
                StoryEffectState.UNKNOWN if one.outcome is None else _EFFECT_STATES[one.outcome]
            ),
            at=one.claimed_at,
        )
        for one in recorded
        if one.is_call
    ]
    ordered = sorted(enumerate(effects), key=lambda pair: (_EFFECT_RANK[pair[1].state], -pair[0]))
    return tuple(effect for _, effect in ordered), tuple(one for one in recorded if one.is_call)


def _timeline(
    shown: Sequence[tuple[EpisodicMemory, StoryEntry]],
) -> tuple[tuple[StoryStandingEpisode, ...], StoryStandingEarlier | None]:
    """The newest episodes one by one, most recent first, and the rest as counts."""
    ordered = sorted(shown, key=lambda pair: (pair[0].occurred_at, pair[1].position), reverse=True)
    recent = tuple(
        _moment(record, entry.member.id) for record, entry in ordered[:STORY_STANDING_RECENT]
    )
    older = [record.occurred_at for record, _ in ordered[STORY_STANDING_RECENT:]]
    if not older:
        return recent, None
    return recent, StoryStandingEarlier(episodes=len(older), first_at=older[-1], last_at=older[0])


def _moment(record: EpisodicMemory, activation_id: str) -> StoryStandingEpisode:
    """One episode as the timeline shows it: its instant, its meaning and its marks.

    Reads the fields ADR-0284 §8:1's projection carries for these facts, the latest
    understanding's ``meaning``, its inputs' parties and relay marks, and the record's
    ``derived_from_external``, and no input, response or ``content``. The view is
    data for a reader, not a rendering: a reader that renders it into a prompt
    renders the meaning as quoted source data (ADR-0098 §2), marked where it is
    marked.
    """
    external = rests_on_recorded_external_content(record.provenance)
    processing = record.processing_record
    if processing is None:
        return StoryStandingEpisode(
            activation_id=activation_id,
            occurred_at=record.occurred_at,
            meaning=None,
            in_progress=False,
            outside=external,
        )
    latest = processing.understanding[-1] if processing.understanding else None
    return StoryStandingEpisode(
        activation_id=activation_id,
        occurred_at=record.occurred_at,
        meaning=None if latest is None else latest.meaning,
        in_progress=processing.is_open,
        # ADR-0351 §5:1, §5:13, §8:5: outside where any input it holds is, each read with
        # its relay mark.
        outside=holds_outside(processing.trigger, processing.understanding, processing.joined)
        or external,
    )


async def _related(
    stories: Bound[StoryStore],
    story: StoryHeader,
    entries: Sequence[StoryEntry],
    keeps: Callable[[PeopleSet], bool] | None = None,
) -> tuple[tuple[StoryRelated, ...], tuple[StoryHeader, ...]]:
    """The stories ``story`` is part of, newest first, then those it contains, in link order.

    With each related story's header, as read, whose relation and member count it shows.

    The reverse lookup is read after ``entries``, so where a story was moved from
    inside ``story`` to around it between the two reads, the later read decides and
    it is listed once, as a story ``story`` is part of.
    """
    related: list[StoryRelated] = []
    headers: list[StoryHeader] = []
    member = StoryMember(kind=StoryMemberKind.STORY, id=story.story_id)
    for parent in await stories.stories_of(member):
        count, header = await _member_count(stories, parent.story_id, story.story_id)
        if keeps is not None and not (
            keeps(parent.placement.reach) and keeps(header.placement.reach)
        ):
            continue
        headers.extend((parent, header))
        related.append(
            StoryRelated(
                relation=StoryRelation.PART_OF, story_id=parent.story_id, member_count=count
            )
        )
    parents = {item.story_id for item in related}
    for entry in entries:
        if entry.member.kind is StoryMemberKind.STORY and entry.member.id not in parents:
            count, header = await _member_count(stories, entry.member.id, story.story_id)
            if keeps is not None and not keeps(header.placement.reach):
                continue
            headers.append(header)
            related.append(
                StoryRelated(
                    relation=StoryRelation.CONTAINS, story_id=entry.member.id, member_count=count
                )
            )
    return tuple(related), tuple(headers)


async def _member_count(
    stories: Bound[StoryStore], related_id: str, story_id: str
) -> tuple[int, StoryHeader]:
    """A related story's current member count, read as ADR-0289 §4:5 reads a story member's.

    With its header, as the view read it.

    Raises:
        StoryStoreError: If the store names a related story it cannot read back.
    """
    view = await stories.view(related_id, limit=1)
    if view is None:
        msg = f"story {story_id!r} is related to story {related_id!r}, which it cannot read"
        raise StoryStoreError(msg)
    return view.member_count, view.story
