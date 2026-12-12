"""Planning's story calls that write, from a start to a grouping.

Start, note, link, unlink, tidy-up, move, merge, split and group: ADR-0300 §10:2-§10:6,
ADR-0303 §9:1-§9:4, ADR-0306 §3, ADR-0307 §5. Planning chooses each of these calls,
authorizing checks it by rule, and acting runs it (ADR-0300 §10:5). Each is an
**inside action** (ADR-0292 §12:1): its effect is the assistant's own records, it never
leaves the hub, it returns nothing and its outcome is never unknown. Acting reaches the
runner, :class:`StoryCalls`, through its own-records seam and never through
``ToolInvoker`` (ADR-0306 §3:3).

**Three parts, one module**, as :mod:`~ai_assistant.orchestration.remembering` is: the
declarations (:data:`STORY_CALLS`), which of their arguments name things by label
(:data:`STORY_LABEL_ARGUMENTS`), and the runner, which also makes the hub's check of a
move or a split before it is authorized (:meth:`StoryCalls.refusal`). The read of a
story's page is a later lane's.

| Call | Takes | Safe to repeat |
| --- | --- | --- |
| :data:`START_STORY` | its first notes; optionally the story it sits inside | No |
| :data:`NOTE_STORY` | a story, and the note | Yes |
| :data:`LINK_STORY` | a story, and this activation, an activation or a story | Yes |
| :data:`UNLINK_STORY` | a story, and this activation, an activation or a story it holds | Yes |
| :data:`TIDY_STORY` | a story | Yes |
| :data:`MOVE_STORY` | the story moved from, the story moved to, episodes, notes | Yes |
| :data:`MERGE_STORY` | the story absorbed, and the story it joins | Yes |
| :data:`SPLIT_STORY` | the story, the episodes and stories that leave, notes | Yes |
| :data:`GROUP_STORY` | the stories grouped; optionally the larger story's first notes | No |

**Stories are named by label** (ADR-0307 §5). Planning writes an ``S`` label where a
call names a story and an ``E`` label where it names another activation, by its
episode; planning's own check maps each to the id it names before authorizing, and
refuses whole a call naming a label it was never shown (§5:3), so the runner is handed
ids. A link or an unlink naming neither a story nor an episode names this activation.
The notes a move or a split carries are named by the ``N`` labels planning's story view
renders (ADR-0303 §9:4, ADR-0307 §5:5), each the note's id as text.

**A move or a split naming a note not held is refused whole, twice over** (ADR-0307
§5:3-§5:4). Before authorizing, :meth:`StoryCalls.refusal` checks each note it names
against the story it moves from as the stories stand then, and the phases' glue refuses
the call with the reason, so it runs nothing and brings a round. Then the store refuses
such a call again inside its own transaction (``note_not_held``), since the call's actor
is ``planning``, so a note moved away between the two, by another call of the round or by
the matters pass, still refuses the whole call. **On a pass that may not show a record
placed for the owner alone, a move or a split carries members only** (§6:5): the same
check refuses one naming notes, with the reason, and planning may make it again without
them.

**What the hub fills** (ADR-0254 §3, ADR-0306 §2:10). Under the names remembering gives
them, so authorizing fills them as it fills remembering's: ``episode``, the address of
this activation's episode, which every call takes; and
``rests_on_outside_content``, whether this activation's record says it has read outside
content when the round was authorized (ADR-0306 §4:5), which a call writing a note
takes. Authorizing computes it from :mod:`~ai_assistant.orchestration.outside_content`'s
rules, the one place outside content is counted, and it is the **note's mark**: a note
planning writes in an activation that has read outside content is marked, by the hub's
record and never by planning's judgment (ADR-0303 §3:1, §9:3). The duplicate backstop
never compares either (ADR-0306 §2:10), so two identical starts are one start's values.

**Start is not safe to repeat** (ADR-0306 §3:1). Its call gets an effect record, and
acting's duplicate backstop refuses a second identical start in the matter as already
done (§5:9). **It makes the story and its first notes in one write** (ADR-0388 §3:1):
one create through the work's bound story store, the story holding this activation as
its member (ADR-0300 §10:3) and carrying its notes, after which it reads nothing of the
story back; where it names one, it then links the story into the story it sits inside,
which it read first, so a work that does not see the home its story lands in names
none. Everything it names is checked first, so a start naming a story that is not there
starts nothing. **A start is not reported not done once its story exists**: where its
place cannot then be written, the runner raises :class:`StartUnfinishedError` and acting
leaves its effect record unfinished, which the backstop counts as done and nobody
reports as done (§5:6, §5:11). A first note refused refuses the start, and nothing is
written; it is answered as one refused when it was written after the story, unfinished,
so what the work is told of it is what it was told before the two were one write.

**Merged stories are followed, never written** (ADR-0289 §3). A story a call names that
has been merged since planning was shown it is followed to the story it was merged into,
whose members and notes it now holds; a member story a split or a group names is followed
too. **The story a merge absorbs is the exception**: it is named as it is, so a merge
repeated after the first, or naming a story merged elsewhere since, is refused by the
store as ``merged_story`` and changes nothing (ADR-0303 §9's table), rather than merging
whatever that story went into.

**A group starts a story, as a start does** (ADR-0303 §9). It is not safe to repeat, so
acting's backstop refuses a second identical grouping as already done; it creates the
larger story holding the stories named, then writes its first notes, and once that story
exists it is never reported not done (:class:`StartUnfinishedError`). A split starts one
too, in the store's one transaction, so nothing of it can be left half written.

**The tidy-up** (ADR-0307 §7, ADR-0300 §10:4) runs :class:`~ai_assistant.orchestration.
story_tidy_up.StoryTidyUp` on the story, and its outcome is what that operation wrote to
the story's version log, never the episode. That nothing waits for it, the next round
and the activation's end included, is the phases' glue's to keep: it starts this call
on its own and does not await it (ADR-0306 §3:3, ADR-0307 §7:2).

**Who wrote it, and on whose behalf.** Every write is made with the actor ``planning``
and this activation as its trigger (ADR-0300 §3:15), and every note by the author
``planning``, recording the activation it was written during (ADR-0303 §4:7, §9:3).

**Where a story it starts lands** (ADR-0383 §4:1, ADR-0386 §2:2). A start and a group
mint a story, which takes the home whom this activation's work is for gives, read off the
work's state as it stands (``ActivationState.home``), as its episode's is; a call run
outside any work has no home to carry and starts nothing. A split's new story takes the
home of the story it is split from, in the store, and no other call sets one.

**An episode of another home is never written into a story** (ADR-0383 §4:7). A story
names an episode in another store file, so this runner, the code that writes the name,
refuses a start, a link, a move or a split that would put an activation member whose
episode is held and of another home into a story: the story started (this work's home),
the story linked to, the story moved to, or the story split from, whose home the new
story takes. Nothing is written, and planning is told so in code-owned words. An episode
with no record is passed over, so a move or a split still carries one forgotten since,
and a start or a link still refuses one with no record as it did. A story member of
another home is the story store's to refuse, in its own file.

**Planning still writes on an owner-only pass.** On a pass that may not show a record
placed for the owner alone, planning can still write notes and change stories (ADR-0307
§6:5); only a move or a split is held to members alone there, as above.

**Through the work's sight** (ADR-0383 §7:5, §7:7, §9:1). Every call, and the hub's check
before authorizing, reads and writes through the stores
:class:`~ai_assistant.orchestration.bound_stores.BoundStores` binds to the sight of the
work it runs in, read off that work and never made (§9:2). A story or an episode that
sight does not see is one the stores do not hold: a call naming it is told what a call
naming one never written is told (§8:2), and a write changing a story the bound store
does not give back is refused as one to a story it does not hold (§7:5). A call run
outside any work has no sight, reads nothing and is not done.

**The tidy-up a work asks for** (ADR-0383 §6:8, ADR-0384 §6). It runs in a task of its
own that inherits no work's state (ADR-0307 §7:2), so the phases' glue carries the
asking work's sight into that task (:func:`tidy_up_asked_by`), and the call reads the
story it names and this activation's episode through the stores bound to that sight. A
story the work does not see is not there, as for every other call. The tidy-up itself
reads by the sight made here, once, from the work's
(:meth:`~ai_assistant.core.types.Sight.of_tidy_up`): that work's sight whole, as every
read of the work does, with no one-domain bound for the story's home (ADR-0416 §4:5,
ADR-0442 §8:1).

**It logs stage and code-owned reason only**, never a note or a story (ADR-0275 §8).
"""

from __future__ import annotations

import contextlib
import contextvars
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.core.errors import MemoryStoreError, StoryStoreError
from ai_assistant.core.types import (
    MAX_STORY_PAGE,
    SOLE_KIND,
    STORY_NOTE_MAX_CHARS,
    CapabilityEffect,
    CapabilityResult,
    CostBasis,
    DataTier,
    EpisodicMemory,
    Idempotency,
    LabelKind,
    Reversibility,
    RiskLevel,
    Sight,
    StoryActor,
    StoryFirstNote,
    StoryMember,
    StoryMemberKind,
    StoryNoteAuthor,
    ToolCost,
    ToolDefinition,
    ToolFailure,
    ToolFailureKind,
    ToolOutcome,
    ToolResult,
    derived_home,
    home_may_be_written,
    rule_score,
)
from ai_assistant.orchestration.activation_state import active_state, work_sight
from ai_assistant.orchestration.remembering import EPISODE_ARGUMENT, OUTSIDE_CONTENT_ARGUMENT
from ai_assistant.orchestration.stories import (
    episode_address,
    of_another_home,
    unknown_activation,
)
from ai_assistant.orchestration.story_links import links_nothing
from ai_assistant.orchestration.story_tidy_up import TidyUpResult

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping, Sequence

    from ai_assistant.core.protocols import MemoryStore, StoryStore
    from ai_assistant.core.types import (
        FrozenJson,
        Placement,
        ProposedCall,
        RecordHome,
        Score,
        StoryHeader,
        StoryOutcome,
        ToolCall,
    )
    from ai_assistant.orchestration.activation_state import WriteScore
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores
    from ai_assistant.orchestration.story_tidy_up import StoryTidyUp

__all__ = [
    "EPISODES_ARGUMENT",
    "GROUP_STORY",
    "GROUP_STORY_CAPABILITY",
    "INSIDE_ARGUMENT",
    "INTO_ARGUMENT",
    "LINK_STORY",
    "LINK_STORY_CAPABILITY",
    "MEMBER_ARGUMENT",
    "MEMBER_EPISODE_ARGUMENT",
    "MEMBER_SPLIT",
    "MEMBER_STORY_ARGUMENT",
    "MEMBER_WRITTEN",
    "MERGE_STORY",
    "MERGE_STORY_CAPABILITY",
    "MOVE_STORY",
    "MOVE_STORY_CAPABILITY",
    "NOTES_ARGUMENT",
    "NOTE_ARGUMENT",
    "NOTE_STORY",
    "NOTE_STORY_CAPABILITY",
    "SPLIT_STORY",
    "SPLIT_STORY_CAPABILITY",
    "START_NOTES_MAX",
    "START_STORY",
    "START_STORY_CAPABILITY",
    "STORIES_ARGUMENT",
    "STORY_ARGUMENT",
    "STORY_CALLS",
    "STORY_CALL_CAPABILITIES",
    "STORY_LABEL_ARGUMENTS",
    "TIDY_STORY",
    "TIDY_STORY_CAPABILITY",
    "TO_ARGUMENT",
    "UNLINK_STORY",
    "UNLINK_STORY_CAPABILITY",
    "StartUnfinishedError",
    "StoryCalls",
    "tidy_up_asked_by",
    "work_writes_to_no_story",
]

_log = structlog.get_logger(__name__)

#: The sight of the work that asked for the tidy-up running here (ADR-0383 §6:8), carried
#: into the task the tidy-up runs in, which inherits no work's state (ADR-0307 §7:2).
#: Read by the tidy-up call alone, and set by nothing but :func:`tidy_up_asked_by`.
_TIDY_UP_ASKED_BY: Final[contextvars.ContextVar[Sight | None]] = contextvars.ContextVar(
    "tidy_up_asked_by", default=None
)

#: The asking work's activation's score as a write it makes takes it in, read when the
#: summary is written (ADR-0438 §6:1), carried beside its sight by :func:`tidy_up_asked_by`.
_TIDY_UP_CARRIED: Final[contextvars.ContextVar[Callable[[], Score] | None]] = (
    contextvars.ContextVar("tidy_up_carried", default=None)
)

#: Whether the asking work may write to a story, read in it when its tidy-ups start
#: (:func:`work_writes_to_no_story`, ADR-0456 §4:1), carried beside its sight by
#: :func:`tidy_up_asked_by`. ``False`` makes the tidy-up's story one not there.
_TIDY_UP_WRITES: Final[contextvars.ContextVar[bool]] = contextvars.ContextVar(
    "tidy_up_writes", default=False
)


@contextlib.contextmanager
def tidy_up_asked_by(
    sight: Sight | None, carried: Callable[[], Score] | None = None, *, writes: bool
) -> Iterator[None]:
    """Run a work's tidy-up calls here under the sight of the work that asked for them.

    The phases' glue starts a round's tidy-ups in a task of its own, in a fresh context,
    so no work's state reaches them (ADR-0307 §7:2); it carries the asking work's sight,
    as that work held it when the tidy-ups started, into that task by this, and the
    tidy-up call reads it (ADR-0384 §6:1). It carries the sight, how the work's score is
    read and whether the work may write to a story, nothing else, and makes no sight
    (ADR-0383 §9:2).

    It carries beside it ``carried``, how the asking work's activation's score is read as
    a write the work makes takes it in, which the summary the tidy-up writes carries, as
    that work's write (ADR-0438 §6:1, ADR-0416 §4:5); it reads the work's state and makes
    nothing of it.

    Args:
        sight: The asking work's sight, or ``None`` where no work was running, where a
            tidy-up call is then not done.
        carried: The asking work's ``ActivationState.carried_score``, or ``None`` where no
            work was running.
        writes: Whether the asking work may write to a story, read in it when its
            tidy-ups started (``not`` :func:`work_writes_to_no_story`); required, so
            no caller carries a sight without the guard ADR-0456 §4:1 reads beside it.
    """
    token = _TIDY_UP_ASKED_BY.set(sight)
    carried_token = _TIDY_UP_CARRIED.set(carried)
    writes_token = _TIDY_UP_WRITES.set(writes)
    try:
        yield
    finally:
        _TIDY_UP_WRITES.reset(writes_token)
        _TIDY_UP_CARRIED.reset(carried_token)
        _TIDY_UP_ASKED_BY.reset(token)


#: The capabilities, renamed by ADR-0364 §8:1: "story" is "matter" wherever planning sees
#: it. Each declaration keeps its id, the name it was first declared under (:data:`_IDS`).
START_STORY_CAPABILITY: Final = "start_matter"
NOTE_STORY_CAPABILITY: Final = "note_matter"
LINK_STORY_CAPABILITY: Final = "add_to_matter"
UNLINK_STORY_CAPABILITY: Final = "remove_from_matter"
TIDY_STORY_CAPABILITY: Final = "tidy_matter"
MOVE_STORY_CAPABILITY: Final = "move_to_matter"
MERGE_STORY_CAPABILITY: Final = "merge_matters"
SPLIT_STORY_CAPABILITY: Final = "split_matter"
GROUP_STORY_CAPABILITY: Final = "group_matters"

#: Each declaration's id: its capability's name before ADR-0364 §8:1 renamed it.
_IDS: Final[Mapping[str, str]] = {
    START_STORY_CAPABILITY: "start_story",
    NOTE_STORY_CAPABILITY: "note_story",
    LINK_STORY_CAPABILITY: "link_story",
    UNLINK_STORY_CAPABILITY: "unlink_story",
    TIDY_STORY_CAPABILITY: "tidy_story",
    MOVE_STORY_CAPABILITY: "move_story",
    MERGE_STORY_CAPABILITY: "merge_stories",
    SPLIT_STORY_CAPABILITY: "split_story",
    GROUP_STORY_CAPABILITY: "group_stories",
}

#: The argument naming the matter a call writes to, by its ``S`` label (ADR-0364 §8:2).
STORY_ARGUMENT: Final = "matter"

#: A note call's note.
NOTE_ARGUMENT: Final = "note"

#: A start's or a group's first notes, as text; the notes a move or a split carries,
#: by their ``N`` labels.
NOTES_ARGUMENT: Final = "notes"

#: The story a move goes to, by its ``S`` label.
TO_ARGUMENT: Final = "to"

#: The story a merge joins, by its ``S`` label.
INTO_ARGUMENT: Final = "into"

#: The activations a move or a split carries, by their episodes' ``E`` labels.
EPISODES_ARGUMENT: Final = "episodes"

#: The member matters a split carries, or the matters a group puts under a new one, by
#: their ``S`` labels.
STORIES_ARGUMENT: Final = "matters"

#: The story a start sits inside, by its ``S`` label.
INSIDE_ARGUMENT: Final = "inside"

#: The member an add or a remove names, a matter by its ``S`` label or an activation by
#: its episode's ``E`` label, its label saying which; left out, this work (ADR-0364 §8:2).
MEMBER_ARGUMENT: Final = "member"

#: The member as the runner reads it, once planning's check has read its label: a matter,
#: by its id, or an activation, by its episode's. The hub fills them, from ``member``.
MEMBER_STORY_ARGUMENT: Final = "member_story"
MEMBER_EPISODE_ARGUMENT: Final = "member_episode"

#: ADR-0364 §8:2: where planning's check puts ``member``'s id, by the kind its label names.
#: ADR-0364 §8:2: planning names one member as ``member``; its check writes the id that
#: label names into the argument its kind is read by, which the offer leaves out and the
#: model never names. The member is planning's choice, so the call's identity holds it.
MEMBER_SPLIT: Final[Mapping[str, Mapping[LabelKind, str]]] = {
    MEMBER_ARGUMENT: {
        LabelKind.STORY: MEMBER_STORY_ARGUMENT,
        LabelKind.EPISODE: MEMBER_EPISODE_ARGUMENT,
    },
}

#: The arguments :data:`MEMBER_SPLIT` writes into, which the offer leaves out.
MEMBER_WRITTEN: Final = frozenset(
    target for split in MEMBER_SPLIT.values() for target in split.values()
)

#: The most first notes one start carries. The page's tidy-up condenses them, so this
#: bounds one call rather than the page; several matters are several starts.
START_NOTES_MAX: Final = 8

_EPISODE_PREFIX: Final = episode_address("")

_NOTE_SCHEMA: Final[dict[str, FrozenJson]] = {
    "type": "string",
    "minLength": 1,
    "maxLength": STORY_NOTE_MAX_CHARS,
}

_STORY_SCHEMA: Final[dict[str, FrozenJson]] = {
    "type": "string",
    "minLength": 1,
    "description": "The matter, by S label.",
}


def _labels(description: str, *, min_items: int = 0) -> dict[str, FrozenJson]:
    """An argument naming several things by their labels."""
    schema: dict[str, FrozenJson] = {
        "type": "array",
        "items": {"type": "string", "minLength": 1},
        "uniqueItems": True,
        "description": description,
    }
    if min_items:
        schema["minItems"] = min_items
    return schema


_CARRIED_NOTES: Final = _labels(
    "The notes that go, by N label, each on the matter they leave. Left out: none, so every "
    "note stays."
)


def _declared(  # noqa: PLR0913 — one keyword per property a story call varies
    capability: str,
    description: str,
    *,
    properties: Mapping[str, FrozenJson],
    required: tuple[str, ...],
    system_supplied: tuple[str, ...],
    safe_to_repeat: bool,
    idempotency: Idempotency,
) -> ToolDefinition:
    """One story call's declaration, the class's five properties as ADR-0306 §3:1 rules.

    - ``effect=OWN_RECORDS``, ``leaves_hub=False``, ``result=NONE`` and
      ``outcome_can_be_unknown=False``: §3:1, for every story call that writes.
    - ``side_effecting=True`` with ``writes=(PERSONAL,)``: it writes the assistant's
      records of the user's matters, which ADR-0306 §2:5 requires of an effect that is
      not none; ``reads=(PERSONAL,)`` for the stories it reads first.
    - ``reversibility=RECOVERABLE``: a story change can be undone by another change,
      and a note is never removed.
    - ``risk_level=LOW``, ``discloses=()``, ``cost=FREE``: nothing leaves the device and
      nothing is spent.
    """
    schema: dict[str, FrozenJson] = {
        "type": "object",
        "properties": dict(properties),
        "additionalProperties": False,
    }
    if required:
        schema["required"] = list(required)
    return ToolDefinition(
        id=_IDS[capability],
        capability=capability,
        description=description,
        risk_level=RiskLevel.LOW,
        reversibility=Reversibility.RECOVERABLE,
        side_effecting=True,
        reads=(DataTier.PERSONAL,),
        writes=(DataTier.PERSONAL,),
        discloses=(),
        cost=ToolCost(basis=CostBasis.FREE),
        idempotency=idempotency,
        effect=CapabilityEffect.OWN_RECORDS,
        leaves_hub=False,
        result=CapabilityResult.NONE,
        outcome_can_be_unknown=False,
        safe_to_repeat=safe_to_repeat,
        kinds=(SOLE_KIND,),
        system_supplied=system_supplied,
        parameters_schema=schema,
    )


_EPISODE_FILLED: Final[dict[str, FrozenJson]] = {"type": "string", "minLength": 1}
_MARK_FILLED: Final[dict[str, FrozenJson]] = {"type": "boolean"}

_ADD_PROPERTIES: Final[dict[str, FrozenJson]] = {
    STORY_ARGUMENT: _STORY_SCHEMA,
    MEMBER_ARGUMENT: {
        "type": "string",
        "minLength": 1,
        "description": (
            "What to add: an episode by its E label, or a matter by its S label. Left out: "
            "this work."
        ),
    },
    MEMBER_STORY_ARGUMENT: {"type": "string", "minLength": 1},
    MEMBER_EPISODE_ARGUMENT: {"type": "string", "minLength": 1},
    EPISODE_ARGUMENT: _EPISODE_FILLED,
}

_REMOVE_PROPERTIES: Final[dict[str, FrozenJson]] = {
    STORY_ARGUMENT: _STORY_SCHEMA,
    MEMBER_ARGUMENT: {
        "type": "string",
        "minLength": 1,
        "description": (
            "What to remove: an episode by its E label, or a matter by its S label. Left out: "
            "this work."
        ),
    },
    MEMBER_STORY_ARGUMENT: {"type": "string", "minLength": 1},
    MEMBER_EPISODE_ARGUMENT: {"type": "string", "minLength": 1},
    EPISODE_ARGUMENT: _EPISODE_FILLED,
}

START_STORY: Final = _declared(
    START_STORY_CAPABILITY,
    (
        "Start a matter, with its first notes, when something is taken up that will come up "
        "again.\n"
        "\n"
        "This work joins it. Name the larger matter it sits inside, where it was framed so.\n"
        "\n"
        "outcome: done | not done | unknown | refused\n"
        "because: why, with not done, unknown or refused\n"
        "matters: with done, the new matter, as matters are shown"
    ),
    properties={
        NOTES_ARGUMENT: {
            "type": "array",
            "items": _NOTE_SCHEMA,
            "minItems": 1,
            "maxItems": START_NOTES_MAX,
            "description": "Its first notes: what the matter is, and what is open.",
        },
        INSIDE_ARGUMENT: {
            "type": "string",
            "minLength": 1,
            "description": "The larger matter it sits inside, by S label. Left out: none.",
        },
        EPISODE_ARGUMENT: _EPISODE_FILLED,
        OUTSIDE_CONTENT_ARGUMENT: _MARK_FILLED,
    },
    required=(NOTES_ARGUMENT, EPISODE_ARGUMENT, OUTSIDE_CONTENT_ARGUMENT),
    system_supplied=(EPISODE_ARGUMENT, OUTSIDE_CONTENT_ARGUMENT),
    safe_to_repeat=False,
    idempotency=Idempotency.NONE,
)
"""Start a matter (ADR-0300 §10:3): not safe to repeat, so acting's backstop refuses a
second identical start in the matter as already done (ADR-0306 §3:1, §5:9). Its first
notes are one text since ADR-0364 §8:2's agreed declaration."""

NOTE_STORY: Final = _declared(
    NOTE_STORY_CAPABILITY,
    (
        "Write a note on a matter.\n"
        "\n"
        "Note what its records can't show and the matter needs, such as what is open, what you "
        "are waiting on, who will do what, why something was decided, or what comes next. Your "
        "notes outside a call stay with this episode and never reach a matter.\n"
        "\n"
        "outcome: done | not done | unknown | refused\n"
        "because: why, with not done, unknown or refused"
    ),
    properties={
        STORY_ARGUMENT: _STORY_SCHEMA,
        NOTE_ARGUMENT: {**_NOTE_SCHEMA, "description": "The note, as it should read later."},
        EPISODE_ARGUMENT: _EPISODE_FILLED,
        OUTSIDE_CONTENT_ARGUMENT: _MARK_FILLED,
    },
    required=(STORY_ARGUMENT, NOTE_ARGUMENT, EPISODE_ARGUMENT, OUTSIDE_CONTENT_ARGUMENT),
    system_supplied=(EPISODE_ARGUMENT, OUTSIDE_CONTENT_ARGUMENT),
    safe_to_repeat=True,
    idempotency=Idempotency.NONE,
)
"""Write a note on a matter (ADR-0300 §10:2, ADR-0303 §9:3), safe to repeat as ruled."""

LINK_STORY: Final = _declared(
    LINK_STORY_CAPABILITY,
    (
        "Add this work, an episode or a matter to a matter it belongs to.\n"
        "\n"
        "outcome: done | not done | unknown | refused\n"
        "because: why, with not done, unknown or refused\n"
        "matters: with done, where this work joined a matter you weren't shown, that matter, as "
        "matters are shown"
    ),
    properties=_ADD_PROPERTIES,
    required=(STORY_ARGUMENT, EPISODE_ARGUMENT),
    system_supplied=(EPISODE_ARGUMENT,),
    safe_to_repeat=True,
    idempotency=Idempotency.NATURAL,
)
"""Add to a matter (ADR-0300 §10:3): a member already there is passed over."""

UNLINK_STORY: Final = _declared(
    UNLINK_STORY_CAPABILITY,
    (
        "Remove this work, an episode or a matter from a matter it doesn't belong to.\n"
        "\n"
        "Only where it was asked for, or this work needs it now.\n"
        "\n"
        "outcome: done | not done | unknown | refused\n"
        "because: why, with not done, unknown or refused"
    ),
    properties=_REMOVE_PROPERTIES,
    required=(STORY_ARGUMENT, EPISODE_ARGUMENT),
    system_supplied=(EPISODE_ARGUMENT,),
    safe_to_repeat=True,
    idempotency=Idempotency.NATURAL,
)
"""Remove from a matter (ADR-0303 §9:1): a member the matter no longer holds is passed
over, and no note moves (§6:4)."""

TIDY_STORY: Final = _declared(
    TIDY_STORY_CAPABILITY,
    (
        "Tidy a matter's summary: rewrite it from its notes and episodes since it was last "
        "tidied.\n"
        "\n"
        "Only where it was asked for, or this work needs it now. It runs on its own and brings no "
        "further round. It reads only what came since the last tidy-up, so after moving a note "
        "away, tidy the matter it left so its summary drops it.\n"
        "\n"
        "outcome: started: it runs on its own, and how it went is recorded on the matter, not "
        "shown here"
    ),
    properties={STORY_ARGUMENT: _STORY_SCHEMA, EPISODE_ARGUMENT: _EPISODE_FILLED},
    required=(STORY_ARGUMENT, EPISODE_ARGUMENT),
    system_supplied=(EPISODE_ARGUMENT,),
    safe_to_repeat=True,
    idempotency=Idempotency.NATURAL,
)
"""Tidy a matter's page (ADR-0300 §10:4, ADR-0307 §7): planning's choice, never added by
rule. The hub fills this activation's episode, never offered to planning, so the run can
learn the home that work's records land in (ADR-0384 §6:2)."""

MOVE_STORY: Final = _declared(
    MOVE_STORY_CAPABILITY,
    (
        "Move episodes, notes or both from one matter to another, where they belong to the "
        "other.\n"
        "\n"
        "Only where it was asked for, or this work needs it now. It carries only the notes you "
        "name, each on the matter they leave; naming a note it doesn't hold refuses the whole "
        "call. To move something a summary holds, read the matter, find the note it came from, if "
        "one did, and name that note rather than restating it as a new one; then note on the "
        "matter it left where that went, and tidy that matter.\n"
        "\n"
        "outcome: done | not done | unknown | refused\n"
        "because: why, with not done, unknown or refused"
    ),
    properties={
        STORY_ARGUMENT: {**_STORY_SCHEMA, "description": "The matter they leave, by S label."},
        TO_ARGUMENT: {**_STORY_SCHEMA, "description": "The matter they go to, by S label."},
        EPISODES_ARGUMENT: _labels("The episodes that go, by E label. Left out: none."),
        NOTES_ARGUMENT: _CARRIED_NOTES,
        EPISODE_ARGUMENT: _EPISODE_FILLED,
    },
    required=(STORY_ARGUMENT, TO_ARGUMENT, EPISODE_ARGUMENT),
    system_supplied=(EPISODE_ARGUMENT,),
    safe_to_repeat=True,
    idempotency=Idempotency.NATURAL,
)
"""Move members (ADR-0303 §9:1): a repeat names members the first matter no longer holds
and is refused, changing nothing."""

MERGE_STORY: Final = _declared(
    MERGE_STORY_CAPABILITY,
    (
        "Merge one matter into another when they are one: its episodes, matters and every note "
        "join the other.\n"
        "\n"
        "Only where it was asked for, or this work needs it now.\n"
        "\n"
        "outcome: done | not done | unknown | refused\n"
        "because: why, with not done, unknown or refused"
    ),
    properties={
        STORY_ARGUMENT: {**_STORY_SCHEMA, "description": "The matter absorbed, by S label."},
        INTO_ARGUMENT: {**_STORY_SCHEMA, "description": "The matter it joins, by S label."},
        EPISODE_ARGUMENT: _EPISODE_FILLED,
    },
    required=(STORY_ARGUMENT, INTO_ARGUMENT, EPISODE_ARGUMENT),
    system_supplied=(EPISODE_ARGUMENT,),
    safe_to_repeat=True,
    idempotency=Idempotency.NATURAL,
)
"""Merge matters (ADR-0303 §9:1): a repeat names a merged matter and is refused, changing
nothing."""

SPLIT_STORY: Final = _declared(
    SPLIT_STORY_CAPABILITY,
    (
        "Split episodes or matters off a matter into a new matter of their own, where they are a "
        "matter apart.\n"
        "\n"
        "Only where it was asked for, or this work needs it now. It carries only the notes you "
        "name, each on the matter they leave; naming a note it doesn't hold refuses the whole "
        "call.\n"
        "\n"
        "outcome: done | not done | unknown | refused\n"
        "because: why, with not done, unknown or refused\n"
        "matters: with done, where this work joined the new matter, that matter, as matters are "
        "shown"
    ),
    properties={
        STORY_ARGUMENT: {**_STORY_SCHEMA, "description": "The matter split, by S label."},
        EPISODES_ARGUMENT: _labels("The episodes that leave, by E label. Left out: none."),
        STORIES_ARGUMENT: _labels("The matters it holds that leave, by S label. Left out: none."),
        NOTES_ARGUMENT: _CARRIED_NOTES,
        EPISODE_ARGUMENT: _EPISODE_FILLED,
    },
    required=(STORY_ARGUMENT, EPISODE_ARGUMENT),
    system_supplied=(EPISODE_ARGUMENT,),
    safe_to_repeat=True,
    idempotency=Idempotency.NATURAL,
)
"""Split a matter (ADR-0303 §9:1): a repeat names members the matter no longer holds and
is refused, changing nothing."""

GROUP_STORY: Final = _declared(
    GROUP_STORY_CAPABILITY,
    (
        "Group matters under a new, larger matter, where they are parts of one bigger matter.\n"
        "\n"
        "Only where it was asked for, or this work needs it now.\n"
        "\n"
        "outcome: done | not done | unknown | refused\n"
        "because: why, with not done, unknown or refused"
    ),
    properties={
        STORIES_ARGUMENT: _labels("The matters grouped, by S label.", min_items=1),
        NOTES_ARGUMENT: {
            "type": "array",
            "items": _NOTE_SCHEMA,
            "maxItems": START_NOTES_MAX,
            "description": (
                "The larger matter's first notes: what the bigger matter is. Left out: none."
            ),
        },
        EPISODE_ARGUMENT: _EPISODE_FILLED,
        OUTSIDE_CONTENT_ARGUMENT: _MARK_FILLED,
    },
    required=(STORIES_ARGUMENT, EPISODE_ARGUMENT, OUTSIDE_CONTENT_ARGUMENT),
    system_supplied=(EPISODE_ARGUMENT, OUTSIDE_CONTENT_ARGUMENT),
    safe_to_repeat=False,
    idempotency=Idempotency.NONE,
)
"""Group matters under a larger one (ADR-0303 §9:1): not safe to repeat, so a second
identical grouping is refused as already done (ADR-0306 §3:1, §5:9). Its first notes are
one text since ADR-0364 §8:2's agreed declaration."""

#: Every story call this module declares, in the order planning is offered them.
STORY_CALLS: Final = (
    START_STORY,
    NOTE_STORY,
    LINK_STORY,
    UNLINK_STORY,
    TIDY_STORY,
    MOVE_STORY,
    MERGE_STORY,
    SPLIT_STORY,
    GROUP_STORY,
)

#: The capabilities, by name.
STORY_CALL_CAPABILITIES: Final = tuple(str(one.capability) for one in STORY_CALLS)

#: Which arguments of each story call name things by label, and what each names
#: (ADR-0307 §5:2): planning's own check maps them to ids before authorizing.
STORY_LABEL_ARGUMENTS: Final[Mapping[str, Mapping[str, LabelKind | tuple[LabelKind, ...]]]] = {
    START_STORY_CAPABILITY: {INSIDE_ARGUMENT: LabelKind.STORY},
    NOTE_STORY_CAPABILITY: {STORY_ARGUMENT: LabelKind.STORY},
    LINK_STORY_CAPABILITY: {
        STORY_ARGUMENT: LabelKind.STORY,
        MEMBER_ARGUMENT: (LabelKind.EPISODE, LabelKind.STORY),
    },
    UNLINK_STORY_CAPABILITY: {
        STORY_ARGUMENT: LabelKind.STORY,
        MEMBER_ARGUMENT: (LabelKind.EPISODE, LabelKind.STORY),
    },
    TIDY_STORY_CAPABILITY: {STORY_ARGUMENT: LabelKind.STORY},
    MOVE_STORY_CAPABILITY: {
        STORY_ARGUMENT: LabelKind.STORY,
        TO_ARGUMENT: LabelKind.STORY,
        EPISODES_ARGUMENT: LabelKind.EPISODE,
        NOTES_ARGUMENT: LabelKind.NOTE,
    },
    MERGE_STORY_CAPABILITY: {STORY_ARGUMENT: LabelKind.STORY, INTO_ARGUMENT: LabelKind.STORY},
    SPLIT_STORY_CAPABILITY: {
        STORY_ARGUMENT: LabelKind.STORY,
        EPISODES_ARGUMENT: LabelKind.EPISODE,
        STORIES_ARGUMENT: LabelKind.STORY,
        NOTES_ARGUMENT: LabelKind.NOTE,
    },
    GROUP_STORY_CAPABILITY: {STORIES_ARGUMENT: LabelKind.STORY},
}

#: The calls that carry notes from one story to another, which the hub checks before
#: authorizing (ADR-0307 §5:3).
_CARRYING: Final = frozenset({MOVE_STORY_CAPABILITY, SPLIT_STORY_CAPABILITY})

#: How many notes one page of the hub's not-held check reads.
_NOTES_PAGE: Final = MAX_STORY_PAGE

#: The tidy-up's results under which the call is done: it wrote, or had nothing it
#: may fold in yet, or a run already on the story takes in what is pending (§5:10).
_TIDIED: Final = frozenset(
    {
        TidyUpResult.WRITTEN,
        TidyUpResult.NOTHING_TO_READ,
        TidyUpResult.OUTSIDE_ONLY,
        TidyUpResult.BUSY,
    }
)


class StartUnfinishedError(StoryStoreError):
    """A start or a group created its story, then could not write the rest it carries.

    The start happened, so it is neither not done, which would let the duplicate
    backstop admit an identical start that makes a second story, nor done, which its
    first notes or its place are not. Raised out of the runner, so acting leaves the
    effect record it was claimed under unfinished: counted as done by the backstop and
    never reported as done (ADR-0306 §5:6, §5:11). A ``StoryStoreError``, since what
    it means is that the store did not take what it had just admitted.

    **A start's first note refused** raises it too, though a start makes its story and
    its notes in one write and so writes nothing (ADR-0388 §3:1): such a note was
    refused after the story was made when the two were two writes, and the work is told
    of it what it was told then.
    """


class _NotDone(Exception):  # noqa: N818 — a control-flow signal inside the runner, never raised out
    """A call that cannot be done, with its code-owned kind and operator-facing message."""

    def __init__(self, kind: ToolFailureKind, message: str, *, reason: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.reason = reason


def _not_done(kind: ToolFailureKind, message: str) -> ToolResult:
    return ToolResult(outcome=ToolOutcome.FAILED, failure=ToolFailure(kind=kind, message=message))


def _malformed(what: str) -> _NotDone:
    return _NotDone(ToolFailureKind.INVALID_REQUEST, what, reason="malformed")


def _text(parameters: Mapping[str, FrozenJson], name: str) -> str:
    value = parameters.get(name)
    if not isinstance(value, str) or not value.strip():
        raise _malformed(f"a story call's {name!r} is non-blank text")
    return value


def _optional_text(parameters: Mapping[str, FrozenJson], name: str) -> str | None:
    if parameters.get(name) is None:
        return None
    return _text(parameters, name)


def _first_notes(value: object) -> tuple[str, ...]:
    """A start's or a group's first notes, or none where they are malformed.

    A list of them, each non-blank and no more than :data:`START_NOTES_MAX`.
    """
    if (
        isinstance(value, tuple | list)
        and len(value) <= START_NOTES_MAX
        and all(isinstance(one, str) and one.strip() for one in value)
    ):
        return tuple(str(one) for one in value)
    return ()


def _planning_notes(
    notes: Sequence[str],
    activation: str,
    *,
    outside: bool,
    score: Score,
) -> tuple[StoryFirstNote, ...]:
    """A start's first notes as its one create writes them (ADR-0388 §3:1, §3:3).

    Each by ``planning``, written during this activation, with the hub's mark, as
    :meth:`~ai_assistant.core.protocols.StoryStore.append_note` wrote them when the start
    was two writes (ADR-0303 §4:7, §9:3), with ``score``, the work's when written
    (ADR-0417 §6's row).

    Raises:
        StartUnfinishedError: If a note is one the store would refuse, before anything
            is written: a refused note refuses the start (§3:1), and is answered as it
            was when it was refused after the story was made.
    """
    try:
        return tuple(
            StoryFirstNote(
                text=note,
                author=StoryNoteAuthor.PLANNING,
                written_during=activation,
                outside=outside,
                score=score,
            )
            for note in notes
        )
    except ValueError as exc:
        msg = "a start's first note was refused, so nothing was written"
        raise StartUnfinishedError(msg) from exc


def _activation_of_episode(episode_id: str) -> str | None:
    """The activation whose episode ``episode_id`` is, or ``None`` where it is no one's."""
    if not episode_id.startswith(_EPISODE_PREFIX):
        return None
    activation = episode_id.removeprefix(_EPISODE_PREFIX)
    return activation or None


@dataclass(frozen=True, slots=True)
class _Held:
    """The stores one story call reads and writes, bound to its work's sight (§7:7).

    Attributes:
        stories: The story store every call writes.
        memory: The memory store an activation member's episode is read in.
        writes: Whether the call may write to a story it names. ``False`` for a work of
            ADR-0442 §14's row A1 or A3 (``story_links.links_nothing``): every story it
            names is then not there, as on ``main``, where such a work held none.
    """

    stories: Bound[StoryStore]
    memory: Bound[MemoryStore]
    writes: bool = True


class StoryCalls:
    """Run planning's story calls against the story store (ADR-0306 §3:3).

    Structurally acting's ``OwnRecordsCalls``: one runner for every story call, which
    the composition root hands acting's own-records seam under each capability's name.
    Acting awaits it to its end, with no deadline and no cancellation, and its outcome
    is what the store answered: ``succeeded`` where the call was done, ``failed`` with
    a code-owned kind otherwise, never ``indeterminate``.
    """

    def __init__(self, *, stores: BoundStores, tidy_up: StoryTidyUp | None = None) -> None:
        """Wire the runner to the stores it writes and reads, and to the tidy-up.

        Args:
            stores: The holder giving the story store every call writes, and the memory
                store an activation member's episode is checked in before a create or a
                link (ADR-0289 §4), each bound to the sight of the work the call runs in
                (ADR-0383 §7:7), or, for a tidy-up, of the work that asked for it.
            tidy_up: The tidy-up operation, the one the deployment holds, so at most
                one run is on a story at a time (ADR-0300 §5:10); ``None`` where none
                is wired, and a tidy-up call is then not done.
        """
        self._stores = stores
        self._tidy_up = tidy_up

    async def run(self, call: ToolCall) -> ToolResult:
        """Run the story call ``call`` carries, and say what the store answered.

        Args:
            call: The authorized story call, its labels already ids.

        Returns:
            ``succeeded`` with no output where the call was done; ``failed`` where it
            is not a story call, is malformed, names what is not there, or the store
            refused it or could not be reached, and nothing was written.

        Raises:
            StartUnfinishedError: If a group created its story and then could not
                write all its first notes, a start could not place its story inside the
                larger one, or a start's first note was refused, which refuses the
                start and writes nothing (ADR-0388 §3:1). Acting then leaves the call's
                effect record unfinished, which the duplicate backstop counts as done
                and which is never reported as done (ADR-0306 §5:6, §5:11), so an
                identical call is not made again.
        """
        try:
            await self._dispatch(call)
        except StartUnfinishedError:
            # Raised on, so acting leaves the start's effect record unfinished (§5:6).
            _log.warning("story_call_unfinished", stage="acting", reason="start_unfinished")
            raise
        except _NotDone as refused:
            _log.info("story_call_not_done", stage="acting", reason=refused.reason)
            return _not_done(refused.kind, str(refused))
        except StoryStoreError, MemoryStoreError:
            _log.warning("story_call_not_done", stage="acting", reason="store_failed")
            return _not_done(ToolFailureKind.INTERNAL, "the story store could not be written")
        except ValueError:
            # The store's own refusal of a malformed argument (ADR-0289 §3).
            _log.info("story_call_not_done", stage="acting", reason="malformed")
            return _not_done(ToolFailureKind.INVALID_REQUEST, "the call's arguments are malformed")
        return ToolResult(outcome=ToolOutcome.SUCCEEDED)

    async def _dispatch(self, call: ToolCall) -> None:
        """Run the call its capability names; a capability no story call has is not done.

        Every call reads and writes through the stores bound to the sight of the work
        it runs in (ADR-0383 §7:7); the tidy-up, through those bound to the sight of the
        work that asked for it.
        """
        capability = str(call.request.tool.capability)
        parameters = call.request.parameters
        if capability == TIDY_STORY_CAPABILITY:
            await self._tidy(parameters)
            return
        if capability not in _BOUND_CALLS:
            raise _NotDone(
                ToolFailureKind.INVALID_REQUEST, "not a story call", reason="not_a_story_call"
            )
        held = self._held(self._sight(), writes=not _writes_nothing())
        if capability == START_STORY_CAPABILITY:
            await self._start(held, call)
        elif capability == NOTE_STORY_CAPABILITY:
            await self._note(held, parameters, self._said(call))
        elif capability in {LINK_STORY_CAPABILITY, UNLINK_STORY_CAPABILITY}:
            await self._membership(held, parameters, link=capability == LINK_STORY_CAPABILITY)
        elif capability in _REORGANISING:
            await self._reorganise(held, capability, parameters)
        else:
            await self._group(held, parameters, self._said(call))

    def _held(self, sight: Sight, *, writes: bool = True) -> _Held:
        """The stores a call reads and writes, bound to ``sight`` (ADR-0383 §7:7)."""
        return _Held(
            stories=self._stores.stories(sight),
            memory=self._stores.memory(sight),
            writes=writes,
        )

    @classmethod
    def _asking_sight(cls) -> Sight:
        """The sight of the work that asked for a tidy-up, read and never made (§9:2).

        The one carried into the task the tidy-up runs in, or, where it runs inside a
        work, that work's. Outside any work it is not done, writing nothing.
        """
        carried = _TIDY_UP_ASKED_BY.get()
        return cls._sight() if carried is None else carried

    @staticmethod
    def _asking_score() -> Callable[[], Score] | None:
        """How the asking work's activation's score is read for its summary (ADR-0438 §6:1).

        The one carried into the task the tidy-up runs in, beside its sight; where it runs
        inside a work, that work's (``ActivationState.carried_score``).
        """
        if _TIDY_UP_ASKED_BY.get() is not None:
            return _TIDY_UP_CARRIED.get()
        state = active_state()
        return None if state is None else state.carried_score

    @staticmethod
    def _sight() -> Sight:
        """The sight of the work this call runs in, read and never made (ADR-0383 §9:2).

        A call run outside any work has none: no store is read for it (§6:3), and it is
        not done, writing nothing.
        """
        try:
            return work_sight()
        except RuntimeError:
            raise _NotDone(
                ToolFailureKind.INTERNAL,
                "no work is running, so no story is read or written for it",
                reason="no_work",
            ) from None

    # --- the calls ---

    async def _start(self, held: _Held, call: ToolCall) -> None:
        """Start a story with this activation and its first notes (ADR-0300 §10:3).

        **One write** (ADR-0388 §3:1): the create carries the first notes, so the story
        and its notes are written together or not at all, and nothing of the story is
        read back after it. A work whose sight does not see the home its story lands in
        (ADR-0383 §4:1, §4:4) starts it whole all the same, and sees nothing of it
        afterwards (ADR-0388 §3:2). Only a start inside a larger story then writes again,
        the link, and only a work that saw the larger story first makes it.
        """
        parameters = call.request.parameters
        notes = _first_notes(parameters.get(NOTES_ARGUMENT))
        if not notes:
            raise _malformed("a start carries its first notes, each non-blank text")
        activation = self._activation(parameters)
        outside = self._mark(parameters)
        inside = _optional_text(parameters, INSIDE_ARGUMENT)
        larger = None if inside is None else await self._current(held, inside)
        own = StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation)
        home = self._home()
        await self._episode_held(held, own)
        # ADR-0417 §6's rows: the story and its first notes, each a record this work
        # writes, carry the work's score when written: what the call contributes, for the
        # home's people of the story it starts, taken together with the activation's score
        # (ADR-0438 §3:1, §4:1). The story's home is derived from it.
        placement = self._score(home)
        score = self._said(call).at(placement)
        if home_may_be_written(home):
            # A home no write may carry is the store's to refuse first (ADR-0383 §2:3).
            # ADR-0383 §4:7: the member is of the story's home, the one its score derives
            # (ADR-0417 §9), which need not be the work's.
            await self._same_home(held, [own], derived_home(score))
        created = await held.stories.create(
            [own],
            score=score,
            actor=StoryActor.PLANNING,
            trigger=activation,
            notes=_planning_notes(notes, activation, outside=outside, score=score),
        )
        if created.story_id is None:
            raise _refused("the story store refused the start")
        if larger is None:
            return
        try:
            await self._placed(held, str(created.story_id), larger, activation, placement)
        except (_NotDone, StoryStoreError, MemoryStoreError, ValueError) as exc:
            # The story exists, so the start happened, though not whole: never reported
            # as not done, which the duplicate backstop would let an identical start
            # repeat, and never as done (ADR-0306 §5:6, §5:11).
            msg = "a story was started, but its place was not written"
            raise StartUnfinishedError(msg) from exc

    @staticmethod
    async def _placed(
        held: _Held, started: str, larger: str, activation: str, score: Placement
    ) -> None:
        """Place a started story inside the larger one its start named.

        The larger story is of the work's home, so the work's rule gives it that home's
        people, taken into it (ADR-0417 §4:5, :func:`rule_score`).
        """
        linked = await held.stories.link(
            larger,
            [StoryMember(kind=StoryMemberKind.STORY, id=started)],
            actor=StoryActor.PLANNING,
            trigger=activation,
            score=rule_score(score),
        )
        if linked.story_id is None:
            raise _refused("the story was not placed inside the larger one")

    async def _note(
        self,
        held: _Held,
        parameters: Mapping[str, FrozenJson],
        said: WriteScore,
    ) -> None:
        """Write a note by ``planning`` on a story, with its mark (ADR-0303 §9:3).

        The note carries ``said``, what the call contributes (:meth:`_said`).
        """
        header = await self._current_header(held, _text(parameters, STORY_ARGUMENT))
        note = _text(parameters, NOTE_ARGUMENT)
        activation = self._activation(parameters)
        written = await held.stories.append_note(
            str(header.story_id),
            note,
            author=StoryNoteAuthor.PLANNING,
            # ADR-0417 §6's row: the work's score when written, for its story's home's
            # people: what the call contributes, a ticket's call its tapper's voice beside
            # the work's, with the activation's score (ADR-0438 §3:1, §4:1).
            score=said.at(self._score(header.home)),
            written_during=activation,
            outside=self._mark(parameters),
        )
        if written.note is None:
            raise _refused("the story store refused the note")

    async def _membership(
        self, held: _Held, parameters: Mapping[str, FrozenJson], *, link: bool
    ) -> None:
        """Link a member into a story, or unlink one from it (ADR-0300 §10:3, ADR-0303 §9:1).

        The member is the story or the activation the call names, or this activation
        where it names neither. A linked activation's episode is checked first
        (ADR-0289 §4); an unlinked one's is not, since a member whose episode is
        forgotten may still be removed.
        """
        header = await self._current_header(held, _text(parameters, STORY_ARGUMENT))
        story = str(header.story_id)
        activation = self._activation(parameters)
        member = await self._member(held, parameters, activation)
        if link:
            await self._episode_held(held, member)
            await self._same_home(held, [member], header.home)
            # ADR-0417 §4:5: the story the work changes takes the score its rule gives.
            outcome = await held.stories.link(
                story,
                [member],
                actor=StoryActor.PLANNING,
                trigger=activation,
                score=rule_score(self._score(header.home)),
            )
        else:
            outcome = await held.stories.unlink(
                story,
                [member],
                actor=StoryActor.PLANNING,
                trigger=activation,
                score=rule_score(self._score(header.home)),
            )
        if outcome.story_id is None:
            raise _refused("the story store refused the change")

    async def _tidy(self, parameters: Mapping[str, FrozenJson]) -> None:
        """Run the tidy-up on a story; what it wrote is in the story's version log (§7).

        **By the sight of the work that asked for it** (ADR-0383 §6:8, ADR-0384 §6:1).
        The tidy-up runs in a task of its own that inherits no work's state (ADR-0307
        §7:2), so the phases' glue carries the asking work's sight into it
        (:func:`tidy_up_asked_by`); where it runs inside a work, it is that work's. The
        story named is read through the story store bound to it, so a story the work
        does not see is not there, as for every other call (ADR-0383 §8:2); and the
        tidy-up's own sight is made here, once, from that sight
        (:meth:`~ai_assistant.core.types.Sight.of_tidy_up`, that sight whole, ADR-0442
        §8:1): every read of the run is bound by it. A tidy-up asked for outside any
        work is not done, reading nothing.

        **Only on a story of the domain this work's records land in** (ADR-0384 §6:2).
        A story of another domain is not tidied, answered as ``no_story``, before the run
        is asked, since a run already on the story would answer ``busy`` first; the run
        is handed the domain as the one it tends, so nothing of another domain is written
        should the story's standing change between, and an episode of another home is
        not taken in nor a flag naming a story of another domain written (§4, §5). The
        domain is read off this activation's episode, its own record (ADR-0383 §7:4),
        which the hub fills and which carries the home its work gives (§4:1, §4:6). An
        episode not held, or of a home no write may carry, leaves the tidy-up not done,
        writing nothing.
        """
        if self._tidy_up is None:
            raise _NotDone(ToolFailureKind.UNAVAILABLE, "no tidy-up is wired", reason="no_tidy_up")
        asking = self._asking_sight()
        # ADR-0456 §4:1: a guarded work tidies no story, the story named not there,
        # before any read of its contents or any model call: read in the work where it
        # runs inside it, and carried in, as read when the work started it, where it
        # runs in its own task (:func:`tidy_up_asked_by`).
        writes = (
            _TIDY_UP_WRITES.get() if _TIDY_UP_ASKED_BY.get() is not None else not _writes_nothing()
        )
        reads = self._held(asking, writes=writes)
        header = await self._current_header(reads, _text(parameters, STORY_ARGUMENT))
        tends = await self._work_home(reads, self._activation(parameters))
        if header.home != tends:
            # Judged here first: a run already on the story answers busy before it reads
            # the domain it is handed, which would report a story of another domain done.
            raise _NotDone(
                ToolFailureKind.REFUSED,
                f"the tidy-up wrote nothing: {TidyUpResult.NO_STORY.value}",
                reason=f"tidy_up_{TidyUpResult.NO_STORY.value}",
            )
        # ADR-0416 §4:5, ADR-0442 §8:1: the asking work's sight, and no one-domain bound.
        sight = Sight.of_tidy_up(asking)
        outcome = await self._tidy_up.run(
            str(header.story_id), sight=sight, tends=tends, carried=self._asking_score()
        )
        if outcome.result not in _TIDIED:
            raise _NotDone(
                ToolFailureKind.REFUSED,
                f"the tidy-up wrote nothing: {outcome.result.value}",
                reason=f"tidy_up_{outcome.result.value}",
            )

    async def _reorganise(
        self, held: _Held, capability: str, parameters: Mapping[str, FrozenJson]
    ) -> None:
        """Move, merge or split, as the store does each in one transaction (ADR-0303 §9:1)."""
        activation = self._activation(parameters)
        if capability == MERGE_STORY_CAPABILITY:
            outcome = await self._merge(held, parameters, activation)
        elif capability == MOVE_STORY_CAPABILITY:
            outcome = await self._move(held, parameters, activation)
        else:
            outcome = await self._split(held, parameters, activation)
        if outcome.story_id is None:
            raise _store_refused(outcome)

    async def _merge(
        self, held: _Held, parameters: Mapping[str, FrozenJson], activation: str
    ) -> StoryOutcome:
        """Merge one story into another; every note goes with it (ADR-0303 §6:3).

        The story absorbed is named as it is, never followed: one merged since is refused
        as merged, so a repeat changes nothing (ADR-0303 §9's table).
        """
        absorbed = _text(parameters, STORY_ARGUMENT)
        into = await self._current_header(held, _text(parameters, INTO_ARGUMENT))
        # ADR-0417 §4:5: each story the work changes takes the score its rule gives.
        return await held.stories.merge(
            absorbed,
            str(into.story_id),
            actor=StoryActor.PLANNING,
            trigger=activation,
            score=rule_score(self._score(into.home)),
        )

    async def _move(
        self, held: _Held, parameters: Mapping[str, FrozenJson], activation: str
    ) -> StoryOutcome:
        """Move activation members, notes, or both, to another story (ADR-0303 §6)."""
        source = await self._current(held, _text(parameters, STORY_ARGUMENT))
        going_to = await self._current_header(held, _text(parameters, TO_ARGUMENT))
        target = str(going_to.story_id)
        episodes = _episode_members(parameters)
        notes = _note_ids(parameters)
        if not episodes and not notes:
            raise _malformed("a move names the episodes or the notes that go")
        if target == source:
            raise _NotDone(
                ToolFailureKind.INVALID_REQUEST,
                "a move goes from one story to another; these are one story now",
                reason="same_story",
            )
        await self._same_home(held, episodes, going_to.home)
        # ADR-0417 §4:5: each story the work changes takes the score its rule gives.
        return await held.stories.move(
            source,
            target,
            episodes,
            actor=StoryActor.PLANNING,
            trigger=activation,
            notes=notes,
            score=rule_score(self._score(going_to.home)),
        )

    async def _split(
        self, held: _Held, parameters: Mapping[str, FrozenJson], activation: str
    ) -> StoryOutcome:
        """Split members off a story into a new one, with the notes named (ADR-0303 §6)."""
        split_from = await self._current_header(held, _text(parameters, STORY_ARGUMENT))
        source = str(split_from.story_id)
        members = [*_episode_members(parameters), *await self._story_members(held, parameters)]
        notes = _note_ids(parameters)
        if not members:
            raise _malformed("a split names the episodes or the stories that leave")
        # The new story takes the home of the story it is split from, in the store.
        await self._same_home(held, members, split_from.home)
        # ADR-0417 §4:5: the work's rule gives the new story its home's people, and the
        # store takes into it the score of the story it is split from, so its home.
        return await held.stories.split(
            source,
            members,
            score=rule_score(self._score(split_from.home)),
            actor=StoryActor.PLANNING,
            trigger=activation,
            notes=notes,
        )

    async def _group(
        self,
        held: _Held,
        parameters: Mapping[str, FrozenJson],
        said: WriteScore,
    ) -> None:
        """Group stories under a new larger one, then write its first notes (ADR-0303 §9:1).

        Everything is checked first, so a group naming a story not there makes nothing;
        once the larger story exists, a first note not written leaves the call
        unfinished, never not done, as a start does (ADR-0306 §5:6, §5:11). Each first
        note carries ``said``, what the call contributes (:meth:`_said`).
        """
        given = parameters.get(NOTES_ARGUMENT)
        # An empty list is no first notes, as main read it; anything else must read.
        empty = given is None or (isinstance(given, list | tuple) and not given)
        notes = () if empty else _first_notes(given)
        if not empty and not notes:
            raise _malformed("a group's first notes are each non-blank text")
        activation = self._activation(parameters)
        outside = self._mark(parameters)
        grouped = await self._story_members(held, parameters)
        if not grouped:
            raise _malformed("a group names the stories it groups")
        # ADR-0417 §6's rows: the larger story and its first notes carry the work's score
        # when written, for its home's people, with the activation's score (ADR-0438
        # §3:1, §4:1); the story's home is derived from it.
        score = said.at(self._score(self._home()))
        created = await held.stories.create(
            grouped, score=score, actor=StoryActor.PLANNING, trigger=activation
        )
        if created.story_id is None:
            raise _store_refused(created)
        try:
            for note in notes:
                # ADR-0417 §6's row, ADR-0407 §10:2: each note takes the call's score.
                written = await held.stories.append_note(
                    str(created.story_id),
                    str(note),
                    author=StoryNoteAuthor.PLANNING,
                    score=score,
                    written_during=activation,
                    outside=outside,
                )
                if written.note is None:
                    raise _refused("a first note was refused")
        except (_NotDone, StoryStoreError, MemoryStoreError, ValueError) as exc:
            msg = "stories were grouped, but the larger story's first notes were not all written"
            raise StartUnfinishedError(msg) from exc

    async def _story_members(
        self, held: _Held, parameters: Mapping[str, FrozenJson]
    ) -> list[StoryMember]:
        """The stories a split or a group names, each followed through its merges, once."""
        named = _ids(parameters, STORIES_ARGUMENT)
        current = [await self._current(held, one) for one in named]
        return [StoryMember(kind=StoryMemberKind.STORY, id=one) for one in dict.fromkeys(current)]

    # --- the hub's check before authorizing ---

    async def refusal(
        self,
        call: ProposedCall,
        *,
        sight: Sight,
        owner_records: bool,
        labels: Mapping[str, str] | None = None,
    ) -> str | None:
        """Why a move or a split must be refused whole before it is authorized, if it must.

        ADR-0307 §5:3-§5:4, §6:5. Made on the call as planning's own check left it, its
        labels ids, against the stories as they stand now: a move or a split naming a
        note the story it moves from does not hold is refused, and so is one naming any
        note on a pass that may not show a record placed for the owner alone, where it
        carries members only. Where the stories cannot be read, it is refused too: the
        check fails closed. Every other call, and a move or a split naming no note,
        passes; what else is wrong with it is the runner's to find.

        Args:
            call: The call, its labels already ids.
            sight: The sight the pass carries, which binds every read the check makes
                (ADR-0383 §7:7): a story it does not see is one never written.
            owner_records: Whether this pass may show a record placed for the owner
                alone.
            labels: Each note's label, by its id as text, so the reason names the note
                as planning was shown it.

        Returns:
            The reason, in code-owned words planning is shown, or ``None``.
        """
        if call.name not in _CARRYING:
            return None
        try:
            # ADR-0456 §4:1: a guarded work's move or split is answered here as ``main``
            # answered it, the story named not there.
            return await self._checked(
                self._held(sight, writes=not _writes_nothing()),
                call,
                owner_records=owner_records,
                labels=labels or {},
            )
        except _NotDone as refused:
            return str(refused)
        except StoryStoreError:
            _log.warning("story_call_unchecked", stage="planning", reason="store_failed")
            return "the stories could not be read, so the notes named could not be checked"

    async def _checked(
        self, held: _Held, call: ProposedCall, *, owner_records: bool, labels: Mapping[str, str]
    ) -> str | None:
        """:meth:`refusal`'s reason, raising what it could not decide."""
        named = _note_ids(call.arguments)
        if not named:
            return None
        if not owner_records:
            return (
                "on this pass a move or a split carries members only: name no notes, "
                "and every note stays where it is"
            )
        source = await self._current(held, _text(call.arguments, STORY_ARGUMENT))
        missing = await self._not_held(held, source, named)
        if not missing:
            return None
        shown = labels.get(str(missing[0]), "a note named")
        return f"{shown} is not on the story it would leave, so nothing was moved"

    @staticmethod
    async def _not_held(held: _Held, story_id: str, named: Sequence[int]) -> list[int]:
        """The notes of ``named`` that ``story_id`` does not hold now, in the order named."""
        wanted = set(named)
        cursor: int | None = None
        while wanted:
            page = await held.stories.notes(story_id, cursor=cursor, limit=_NOTES_PAGE)
            if page is None:
                break
            wanted -= {one.note_id for one in page.notes}
            if page.next_cursor is None:
                break
            cursor = page.next_cursor
        return [one for one in dict.fromkeys(named) if one in wanted]

    # --- the parts ---

    @staticmethod
    def _said(call: ToolCall) -> WriteScore:
        """What a record ``call`` writes now is scored from (ADR-0395 §5:6, ADR-0438 §3).

        What the call contributes, as its work's state gives it, fixed on the record
        (§3:1, ``ActivationState.call_written``): the work's own say and level when
        written, for a call run under a ticket with its tapper's voice beside them at the
        tap's strength, never in their place (ADR-0438 §4:1, ADR-0414 §5:2); and the
        activation's score as the write takes it in.
        """
        state = active_state()
        if state is None:
            raise _NotDone(
                ToolFailureKind.INTERNAL,
                "no work is running, so a record has no say to be written with",
                reason="no_work",
            )
        return state.call_written(call)

    @staticmethod
    def _score(home: RecordHome) -> Placement:
        """The score a record this work writes in ``home`` carries (ADR-0393 §4:3, §4:4).

        ``ActivationState.score_for``, at the work's clock: the home's people, derived,
        while §4:4 holds, and the work's mark as it stands once it has ended.
        """
        state = active_state()
        if state is None:
            raise _NotDone(
                ToolFailureKind.INTERNAL,
                "no work is running, so a record has no score to be written with",
                reason="no_work",
            )
        return state.score_for(home)

    @staticmethod
    def _home() -> RecordHome:
        """The home a story this work starts takes: whom the work is for gives it (§4:1).

        Read off the running work's state, as its episode's is; a call run outside any
        work has none to carry, and starts nothing.
        """
        state = active_state()
        if state is None:
            raise _NotDone(
                ToolFailureKind.INTERNAL,
                "no work is running, so a story has no home to start in",
                reason="no_work",
            )
        return state.home

    @staticmethod
    def _activation(parameters: Mapping[str, FrozenJson]) -> str:
        """This activation, from the episode address the hub filled."""
        activation = _activation_of_episode(_text(parameters, EPISODE_ARGUMENT))
        if activation is None:
            raise _malformed("a story call names this activation's episode")
        return activation

    @staticmethod
    def _mark(parameters: Mapping[str, FrozenJson]) -> bool:
        """The note's mark, as the hub filled it from the activation's record (§3:1)."""
        outside = parameters.get(OUTSIDE_CONTENT_ARGUMENT)
        if not isinstance(outside, bool):
            raise _malformed("a story call writing a note carries the hub's mark")
        return outside

    async def _member(
        self, held: _Held, parameters: Mapping[str, FrozenJson], activation: str
    ) -> StoryMember:
        """The member an add or a remove names, or this activation where it names none.

        ``member`` names a matter or an episode by label, and planning's check puts the id
        it names in the argument its kind is read by (ADR-0364 §8:2, :data:`MEMBER_SPLIT`).
        """
        story = _optional_text(parameters, MEMBER_STORY_ARGUMENT)
        episode = _optional_text(parameters, MEMBER_EPISODE_ARGUMENT)
        if story is not None and episode is not None:
            raise _malformed("an add or a remove names one member: a matter or an episode")
        if story is not None:
            return StoryMember(kind=StoryMemberKind.STORY, id=await self._current(held, story))
        if episode is None:
            return StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation)
        named = _activation_of_episode(episode)
        if named is None:
            raise _NotDone(
                ToolFailureKind.INVALID_REQUEST,
                "the episode named is no activation's, and a story holds only activations",
                reason="not_an_activation",
            )
        return StoryMember(kind=StoryMemberKind.ACTIVATION, id=named)

    @staticmethod
    async def _episode_held(held: _Held, member: StoryMember) -> None:
        """Refuse an activation member with no episode, before it is linked (ADR-0289 §4).

        One the sight does not see is one with no episode (ADR-0383 §8:2).
        """
        if await unknown_activation(held.memory, [member]) is not None:
            raise _NotDone(
                ToolFailureKind.INVALID_REQUEST,
                "the activation named has no episode",
                reason="unknown_activation",
            )

    @staticmethod
    async def _work_home(held: _Held, activation: str) -> RecordHome:
        """The home this activation's records land in, read off its episode (§4:1, §4:6).

        Raises:
            _NotDone: Where the episode is not held, or carries a home no write may
                carry (ADR-0383 §2:3): nothing is written.
        """
        record = await held.memory.get(episode_address(activation))
        if not isinstance(record, EpisodicMemory):
            raise _NotDone(
                ToolFailureKind.INVALID_REQUEST,
                "the activation named has no episode",
                reason="unknown_activation",
            )
        if not home_may_be_written(record.home):
            raise _NotDone(
                ToolFailureKind.REFUSED,
                "this work's records land in a home no write may carry",
                reason="home_refused",
            )
        return record.home

    @staticmethod
    async def _same_home(held: _Held, members: Sequence[StoryMember], home: RecordHome) -> None:
        """Refuse an activation member whose episode is of another home (ADR-0383 §4:7).

        A story names an episode in another store file, so this runner, the code that
        writes the name, is the writer that refuses it, before anything is written.
        ``home`` is the home of the story the members would be written into. An episode
        with no record is passed over (:func:`~ai_assistant.orchestration.stories.
        of_another_home`), so a move or a split still carries one forgotten since.
        """
        if await of_another_home(held.memory, members, home) is not None:
            raise _NotDone(ToolFailureKind.REFUSED, _ANOTHER_HOME, reason="another_home")

    @classmethod
    async def _current(cls, held: _Held, story_id: str) -> str:
        """The story ``story_id`` names as it stands now, followed through its merges."""
        return str((await cls._current_header(held, story_id)).story_id)

    @staticmethod
    async def _current_header(held: _Held, story_id: str) -> StoryHeader:
        """The header of the story ``story_id`` names as it stands now, through its merges.

        Followed to the story that is not merged, however many merges that takes: the
        store bounds no chain. A merged story is never a merge target (ADR-0289 §3), so
        a story met twice is the store contradicting itself, raised as its failure
        rather than followed for ever, as ``story_links`` stops on a target named twice.
        A story the store does not hold, one its sight does not see included, is not
        there (ADR-0383 §8:2).
        """
        current = story_id
        followed: set[str] = set()
        while current not in followed:
            followed.add(current)
            # A work of row A1 or A3 writes to no story (``links_nothing``): every story
            # it names is not there, in the words ``main`` answered it with.
            header = await held.stories.header(current) if held.writes else None
            if header is None:
                raise _NotDone(
                    ToolFailureKind.INVALID_REQUEST,
                    "the story named is not there",
                    reason="unknown_story",
                )
            if header.merged_into is None:
                return header
            current = str(header.merged_into)
        msg = "the story store's merges do not end"
        raise StoryStoreError(msg)


def work_writes_to_no_story() -> bool:
    """Whether the running work writes to no story (ADR-0456 §4:1), for a caller carrying it.

    The phases' glue reads it in the work when it starts the work's tidy-ups, and carries
    it into their task (:func:`tidy_up_asked_by`). ``False`` where no work runs.
    """
    return _writes_nothing()


def _writes_nothing() -> bool:
    """Whether the running work writes to no story (ADR-0456 §4:1).

    ``story_links.links_nothing`` over the senders it holds, its requesters and whether
    its facts were recorded. A start naming no larger story writes only a new story of
    the work's own episode, which ``main`` wrote and ADR-0456 §4:2 leaves as built.
    """
    state = active_state()
    return state is not None and links_nothing(
        state.held_senders, state.requesters or (), facts_recorded=state.work_facts is not None
    )


#: What planning is told of a call refused for naming an episode of another home than the
#: story it would be written into (ADR-0383 §4:7): code-owned words, in the runner's own
#: pattern for a name it cannot honour.
_ANOTHER_HOME: Final = "the episode named is of another home than the story, so nothing was written"


def _refused(message: str) -> _NotDone:
    return _NotDone(ToolFailureKind.REFUSED, message, reason="store_refused")


#: The calls :meth:`StoryCalls._reorganise` runs.
_REORGANISING: Final = frozenset(
    {MOVE_STORY_CAPABILITY, MERGE_STORY_CAPABILITY, SPLIT_STORY_CAPABILITY}
)

#: Every call that reads and writes through the stores bound to its work's sight: all but
#: the tidy-up (ADR-0383 §7:7).
_BOUND_CALLS: Final = frozenset(
    {
        START_STORY_CAPABILITY,
        NOTE_STORY_CAPABILITY,
        LINK_STORY_CAPABILITY,
        UNLINK_STORY_CAPABILITY,
        GROUP_STORY_CAPABILITY,
        *_REORGANISING,
    }
)


def _store_refused(outcome: StoryOutcome) -> _NotDone:
    """The store's refusal, named by its code-owned reason (ADR-0289 §3)."""
    reason = "refused" if outcome.refusal is None else outcome.refusal.reason.value
    return _NotDone(
        ToolFailureKind.REFUSED,
        f"the story store refused it: {reason}",
        reason=f"store_{reason}",
    )


def _ids(parameters: Mapping[str, FrozenJson], name: str) -> list[str]:
    """The ids a list argument names, none where it is absent."""
    value = parameters.get(name)
    if value is None:
        return []
    if not isinstance(value, tuple | list) or not all(
        isinstance(one, str) and one.strip() for one in value
    ):
        raise _malformed(f"a story call's {name!r} is a list of labels")
    return [str(one) for one in value]


def _episode_members(parameters: Mapping[str, FrozenJson]) -> list[StoryMember]:
    """The activations a move or a split names by their episodes, once each."""
    members: list[StoryMember] = []
    for episode in dict.fromkeys(_ids(parameters, EPISODES_ARGUMENT)):
        activation = _activation_of_episode(episode)
        if activation is None:
            raise _NotDone(
                ToolFailureKind.INVALID_REQUEST,
                "the episode named is no activation's, and a story holds only activations",
                reason="not_an_activation",
            )
        members.append(StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation))
    return members


def _note_ids(parameters: Mapping[str, FrozenJson]) -> list[int]:
    """The notes a move or a split names, each a note's id as its ``N`` label names it."""
    ids: list[int] = []
    for one in _ids(parameters, NOTES_ARGUMENT):
        if not one.isdigit() or int(one) < 1:
            raise _malformed("a note is named by the N label it was shown under")
        ids.append(int(one))
    return ids
