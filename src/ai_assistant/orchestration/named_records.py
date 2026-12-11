"""The stored records a call names, and their scores read through the work's sight.

What :func:`~ai_assistant.orchestration.privacy_check.check_privacy` is handed as
``named`` (ADR-0420 §4:2; ADR-0444 §6:2): the score of each stored record a call names,
each read "through the work's sight as it stands when the call is checked", by the code
beside the tool's declaration and by no ``ToolDefinition`` field. **Built by lane PO-d1
and read by nothing** (ADR-0451 §2:2). The authorizer cannot import this module: the
import contract that keeps the phase modules independent refuses it (it reaches
``lookups``, which reaches acting and planning), so PO-d2 hands these reads to the
authorizer through ``PhasePath``, as ``PhasePath.attach_audiences`` hands it a place's
audience.

**Which records a call names** (:func:`records_named`). Beside each declaration whose
call names a stored record sits the map of which of its arguments name what, by the
label each reads (ADR-0307 §5:2): ``lookups``' ``LOOK_UP_LABEL_ARGUMENTS``,
``story_calls``' ``STORY_LABEL_ARGUMENTS``, ``matter_calls``' ``MATTER_LABEL_ARGUMENTS``,
``person_calls``' ``PERSON_MODEL_LABEL_ARGUMENTS``, ``task_scheduler``'s
``TASK_SCHEDULER_LABEL_ARGUMENTS`` and ``remembering``'s ``CANDIDATE_LABEL_ARGUMENTS``,
the last a declaration withheld only "while the observer does not run" (ADR-0416 §6:1).
Planning's own check reads the same maps to replace each label by the id it names before
authorizing (§5:3), so a call reaching the check names its records by id; this module is
the one place those maps are read for the check, as
:mod:`~ai_assistant.orchestration.call_kinds` is for the sortings. One argument that names
a story or an episode is read in the argument its id was written to (``story_calls``'
``MEMBER_SPLIT``, ADR-0364 §8:2); a note is named on the story the call names it on
(``matter``). A place (``L``), named by ``spawn_task``'s ``places`` and ``send_email``'s
``from``, is a connection and no stored record.

**A closed world.** Every declared tool is either in :data:`NAMED_LABEL_ARGUMENTS` or in
:data:`NAMES_NO_STORED_RECORD`, and ``request_approval`` names what its nested call names
(ADR-0444 §8:2): its ``call`` argument, ``{"tool": <capability>, "arguments": {...}}``,
read by ``approvals``' ``nested_call``. A capability in none of them cannot be read for
what it names, so it is unread, never "names nothing": a tool added later fails closed
until it is placed in one of the two.

**What each supplies** (:func:`named_scores`):

- a story (``S``): its header's score; and, for a call of a story tool, which acts on the
  story the named one stands as now, followed through its merges (``StoryCalls._current``),
  that story's score too, so the scores taken together are never wider than either
  reading. ``read_matter`` shows a merged story's header alone (``stories.summary``), so
  its story is read as named;
- a note (``N``): its own score, read among the notes the story it is named on holds,
  followed through that story's merges as the move's own check follows them;
- an episode (``E``): its score, a past work's frozen episode and a running work's open
  episode alike, since an admitted work's episode is written open before any of its
  processing runs (ADR-0451 §4:2): a work whose admission write was not made has none,
  and supplies none;
- a memory (``M``): its score; a task (``T``): its score;
- a result (``R``): nothing. A held result is never saved, so it is no stored record
  (ADR-0451 §4:1).

**A record the sight does not see** is answered as for no such record: a bound store
answers it so, and it supplies nothing (ADR-0420 §4:12). **A fault reading a record's
score** is :data:`NAMED_UNREAD`, which is no tuple of scores and so can never be read as
no such record (ADR-0451 §3:2): a caller must not run the call on it. Every exception a
read raises is such a fault, a driver's error no store wrapped among them; only a
cancellation passes through. A store not wired to the holder cannot read the record, and
is unread too, as the look-up of a call's audience reads an identity store not wired; so
is an argument that names a record by no id, or by a label no check mapped, which
planning's check never passes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.core.errors import StoryStoreError
from ai_assistant.core.types import MAX_STORY_PAGE, LabelKind
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL_CAPABILITY, nested_call
from ai_assistant.orchestration.lookups import (
    LOOK_UP_LABEL_ARGUMENTS,
    READ_OLDER_HISTORY_CAPABILITY,
    SEARCH_CONNECTIONS_CAPABILITY,
    SEARCH_EPISODES_CAPABILITY,
    SEARCH_MEMORY_CAPABILITY,
)
from ai_assistant.orchestration.matter_calls import MATTER_LABEL_ARGUMENTS
from ai_assistant.orchestration.message_tools import EMAIL_CAPABILITY, TEXT_CAPABILITY
from ai_assistant.orchestration.person_calls import (
    PERSON_MODEL_LABEL_ARGUMENTS,
    SET_PROFILE_CAPABILITY,
)
from ai_assistant.orchestration.remembering import CANDIDATE_LABEL_ARGUMENTS
from ai_assistant.orchestration.story_calls import (
    MEMBER_SPLIT,
    STORY_ARGUMENT,
    STORY_CALL_CAPABILITIES,
    STORY_LABEL_ARGUMENTS,
)
from ai_assistant.orchestration.task_scheduler import (
    LIST_TASKS_CAPABILITY,
    TASK_SCHEDULER_LABEL_ARGUMENTS,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from ai_assistant.core.protocols import StoryStore
    from ai_assistant.core.types import FrozenJson, Score, Sight
    from ai_assistant.orchestration.bound_stores import Bound, BoundStores

__all__ = [
    "FOLLOWS_MERGES",
    "NAMED_LABEL_ARGUMENTS",
    "NAMED_UNREAD",
    "NAMES_NO_STORED_RECORD",
    "NamedRecord",
    "NamedScore",
    "NamedUnread",
    "named_scores",
    "records_named",
]

_log = structlog.get_logger(__name__)


class NamedUnread(Enum):
    """The score of a stored record a call names could not be read (ADR-0451 §3:2).

    A read through the work's sight failed, a store needed was not wired, an argument
    named a record by no id, or the call is of a tool no map places. It is no tuple of
    scores, so it is never read as no such record: a caller must not run the call on it
    (§3:2 has it not run and not done).
    """

    UNREAD = "unread"


#: The one value of :class:`NamedUnread`.
NAMED_UNREAD: Final = NamedUnread.UNREAD

#: The kinds of label that name a stored record (ADR-0444 §6's table): a result is named
#: and supplies nothing (ADR-0451 §4:1); a place, an approved action and a person are no
#: stored record a call's score is read from.
_STORED: Final = frozenset(
    {
        LabelKind.STORY,
        LabelKind.NOTE,
        LabelKind.EPISODE,
        LabelKind.MEMORY,
        LabelKind.SCHEDULED_TASK,
        LabelKind.RESULT,
    }
)

#: The most notes one page of a story's notes holds, as the move's own check reads them.
_NOTES_PAGE: Final = MAX_STORY_PAGE

#: A planning label's shape, as ``core`` checks one (``S1``, ``E2``, ``M3`` …): an
#: argument holding one was never mapped to an id, so what it names cannot be read.
_A_LABEL: Final = re.compile(r"[SENMRATLP][1-9][0-9]{0,8}")

#: The declared tools whose calls name no stored record (ADR-0444 §6's note): their
#: arguments are text, a query, a place or an account, never a label of a stored record.
NAMES_NO_STORED_RECORD: Final = frozenset(
    {
        TEXT_CAPABILITY,
        EMAIL_CAPABILITY,
        "search_web",
        "read_forecast",
        "booking_availability",
        "book_stay",
        "report_current_time",
        SEARCH_MEMORY_CAPABILITY,
        SEARCH_EPISODES_CAPABILITY,
        READ_OLDER_HISTORY_CAPABILITY,
        SEARCH_CONNECTIONS_CAPABILITY,
        LIST_TASKS_CAPABILITY,
        SET_PROFILE_CAPABILITY,
    }
)

#: The tools whose code acts on the story a named one stands as now, followed through its
#: merges (``StoryCalls._current``): every story call. ``read_matter`` is not among them.
FOLLOWS_MERGES: Final = frozenset(STORY_CALL_CAPABILITIES)


class _NotWired(Exception):  # noqa: N818 — a control-flow signal, not an error a caller sees
    """A store the records need is not wired to the holder, so they cannot be read."""


def _as_ids(
    maps: Sequence[Mapping[str, Mapping[str, LabelKind | tuple[LabelKind, ...]]]],
) -> Mapping[str, Mapping[str, tuple[LabelKind, ...]]]:
    """Each capability's arguments naming a stored record, as a call reaching the check has them.

    A split argument is read by the arguments its id is written to (``MEMBER_SPLIT``).
    """
    merged: dict[str, Mapping[str, tuple[LabelKind, ...]]] = {}
    for one in maps:
        for capability, arguments in one.items():
            named: dict[str, tuple[LabelKind, ...]] = {}
            for argument, kinds in arguments.items():
                split = MEMBER_SPLIT.get(argument)
                if split is not None:
                    named.update((target, (kind,)) for kind, target in split.items())
                    continue
                held = kinds if isinstance(kinds, tuple) else (kinds,)
                stored = tuple(kind for kind in held if kind in _STORED)
                if stored:
                    named[argument] = stored
            if named:
                merged[capability] = MappingProxyType(named)
    return MappingProxyType(merged)


#: Which arguments of each declared tool's call name a stored record, and what each
#: names, read from the maps beside the declarations (ADR-0444 §6's table, with
#: ``remember_fact``'s).
NAMED_LABEL_ARGUMENTS: Final = _as_ids(
    (
        LOOK_UP_LABEL_ARGUMENTS,
        STORY_LABEL_ARGUMENTS,
        MATTER_LABEL_ARGUMENTS,
        PERSON_MODEL_LABEL_ARGUMENTS,
        TASK_SCHEDULER_LABEL_ARGUMENTS,
        CANDIDATE_LABEL_ARGUMENTS,
    )
)


@dataclass(frozen=True, slots=True)
class NamedRecord:
    """One stored record a call names (ADR-0444 §6:2).

    Attributes:
        kind: What it is, by the kind of label that named it.
        id: Its id, as planning's check mapped its label to it.
        story: For a note, the story the call names it on; ``None`` otherwise.
        follows_merges: For a story, whether the call's tool acts on the story it stands
            as now, followed through its merges; ``False`` otherwise.

    Raises:
        ValueError: If it names a note on no story, names a story for any other kind, or
            follows merges for anything but a story.
    """

    kind: LabelKind
    id: str
    story: str | None = None
    follows_merges: bool = False

    def __post_init__(self) -> None:
        """Refuse a note named on no story, and the story or merges of another kind."""
        if (self.kind is LabelKind.NOTE) != (self.story is not None):
            msg = "a note, and a note alone, is named on the story the call names it on"
            raise ValueError(msg)
        if self.follows_merges and self.kind is not LabelKind.STORY:
            msg = "only a story is followed through its merges"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class NamedScore:
    """A score a stored record a call names supplies, as the work's sight read it.

    Attributes:
        record: The record.
        score: The score supplied when the call is checked.
        stands_as: For a story followed through its merges, the story it stands as now,
            whose score this is; ``None`` for the score of the record itself.
    """

    record: NamedRecord
    score: Score
    stands_as: str | None = None


def _ids(value: FrozenJson, argument: str) -> tuple[str, ...]:
    """The ids an argument holds: one id, or a list of them; none where it is absent."""
    if value is None:
        return ()
    listed = value if isinstance(value, list | tuple) else (value,)
    if not all(isinstance(one, str) and one.strip() for one in listed):
        msg = f"the argument {argument!r} names its records by no id"
        raise ValueError(msg)
    ids = tuple(str(one) for one in listed)
    if any(_A_LABEL.fullmatch(one) for one in ids):
        msg = f"the argument {argument!r} holds a label no check mapped to an id"
        raise ValueError(msg)
    return ids


def records_named(capability: str, parameters: Mapping[str, FrozenJson]) -> tuple[NamedRecord, ...]:
    """The stored records a call of ``capability`` names (ADR-0444 §6:2 and its table).

    Read by :data:`NAMED_LABEL_ARGUMENTS`, in the order its arguments are declared and the
    order each names them, each record once. A tool of :data:`NAMES_NO_STORED_RECORD`
    names none. A ``request_approval`` names what the call it asks about names (ADR-0444
    §8:2), read from its ``call`` argument.

    Args:
        capability: The call's capability.
        parameters: The call's arguments, its labels already ids.

    Returns:
        The records it names.

    Raises:
        ValueError: If the capability is placed in neither map; if an argument that names
            records holds anything but an id or a list of ids, a label among them, or names
            notes with no story to name them on; or if a ``request_approval``'s nested call
            cannot be read, or is itself a ``request_approval``.
    """
    if capability == REQUEST_APPROVAL_CAPABILITY:
        nested = nested_call(parameters)
        if nested is None or nested[0] == REQUEST_APPROVAL_CAPABILITY:
            msg = "the call a request asks about cannot be read for what it names"
            raise ValueError(msg)
        return records_named(*nested)
    if capability in NAMES_NO_STORED_RECORD:
        return ()
    arguments = NAMED_LABEL_ARGUMENTS.get(capability)
    if arguments is None:
        msg = f"no map places {capability!r}: what its call names cannot be read"
        raise ValueError(msg)
    follows = capability in FOLLOWS_MERGES
    named: dict[NamedRecord, None] = {}
    for argument, kinds in arguments.items():
        ids = _ids(parameters.get(argument), argument)
        if not ids:
            continue
        # One argument naming one kind of record: the maps name several only for the
        # split argument, which is read by the arguments it was split into.
        (kind,) = kinds
        story: str | None = None
        if kind is LabelKind.NOTE:
            (story,) = _ids(parameters.get(STORY_ARGUMENT), STORY_ARGUMENT) or (None,)
            if story is None:
                msg = f"the argument {argument!r} names notes on no story"
                raise ValueError(msg)
        for one in ids:
            record = NamedRecord(
                kind=kind,
                id=one,
                story=story,
                follows_merges=follows and kind is LabelKind.STORY,
            )
            named[record] = None
    return tuple(named)


async def _current(stories: Bound[StoryStore], story_id: str) -> str | None:
    """The story ``story_id`` names as it stands now, followed through its merges.

    ``None`` where the bound store holds no such story. A merge met twice is the store
    contradicting itself, raised as its failure, as the move's own check raises it.
    """
    current = story_id
    followed: set[str] = set()
    while current not in followed:
        followed.add(current)
        header = await stories.header(current)
        if header is None:
            return None
        if header.merged_into is None:
            return current
        current = str(header.merged_into)
    msg = "the story store's merges do not end"
    raise StoryStoreError(msg)


async def _story_scores(
    stories: Bound[StoryStore], records: Sequence[NamedRecord]
) -> list[NamedScore]:
    """The scores of the stories and notes ``records`` names that the bound store holds.

    A story followed through its merges supplies its own header's score and, where it was
    merged, the score of the story it stands as now.
    """
    found: list[NamedScore] = []
    for one in records:
        if one.kind is not LabelKind.STORY:
            continue
        header = await stories.header(one.id)
        if header is None:
            continue
        found.append(NamedScore(record=one, score=header.score))
        if not one.follows_merges or header.merged_into is None:
            continue
        current = await _current(stories, str(header.merged_into))
        if current is None:
            continue
        now = await stories.header(current)
        if now is not None:
            found.append(NamedScore(record=one, score=now.score, stands_as=current))
    notes = [one for one in records if one.kind is LabelKind.NOTE]
    for story in dict.fromkeys(one.story for one in notes if one.story is not None):
        on_it = [one for one in notes if one.story == story]
        found.extend(await _note_scores(stories, story, on_it))
    return found


async def _note_scores(
    stories: Bound[StoryStore], story_id: str, records: Sequence[NamedRecord]
) -> list[NamedScore]:
    """The scores of the notes ``records`` names among those the story holds now."""
    wanted: dict[int, NamedRecord] = {}
    for one in records:
        if not one.id.isdigit() or int(one.id) < 1:
            msg = "a note is named by its id"
            raise ValueError(msg)
        wanted[int(one.id)] = one
    current = await _current(stories, story_id)
    found: list[NamedScore] = []
    cursor: int | None = None
    while current is not None and wanted:
        page = await stories.notes(current, cursor=cursor, limit=_NOTES_PAGE)
        if page is None:
            break
        for note in page.notes:
            record = wanted.pop(note.note_id, None)
            if record is not None:
                found.append(NamedScore(record=record, score=note.score))
        if page.next_cursor is None:
            break
        cursor = page.next_cursor
    return found


async def _scores(
    records: Sequence[NamedRecord], *, stores: BoundStores, sight: Sight
) -> list[NamedScore]:
    """Every score ``records`` supply, each read through ``sight``, raising a fault."""
    found: list[NamedScore] = []
    memory = [one for one in records if one.kind in {LabelKind.EPISODE, LabelKind.MEMORY}]
    if memory:
        bound = stores.memory(sight)
        for one in memory:
            record = await bound.get(one.id)
            if record is not None:
                found.append(NamedScore(record=one, score=record.score))
    stories = [one for one in records if one.kind in {LabelKind.STORY, LabelKind.NOTE}]
    if stories:
        if not stores.stories_wired:
            raise _NotWired
        found.extend(await _story_scores(stores.stories(sight), stories))
    tasks = [one for one in records if one.kind is LabelKind.SCHEDULED_TASK]
    if tasks:
        try:
            plans = stores.plans(sight)
        except RuntimeError as unwired:
            raise _NotWired from unwired
        held = await plans.scheduled_tasks([one.id for one in tasks])
        by_id = {str(task.id): task for task in held}
        found.extend(
            NamedScore(record=one, score=by_id[one.id].score) for one in tasks if one.id in by_id
        )
    order = {one: index for index, one in enumerate(records)}
    return sorted(found, key=lambda one: order[one.record])


async def named_scores(
    capability: str,
    parameters: Mapping[str, FrozenJson],
    *,
    stores: BoundStores,
    sight: Sight,
) -> tuple[NamedScore, ...] | NamedUnread:
    """The scores of the stored records a call names, read through ``sight`` (ADR-0444 §6:2).

    Each record :func:`records_named` gives, read through the stores ``stores`` binds to
    the work's sight as it stands when the call is checked (ADR-0420 §4:2, §4:12): a record
    the sight does not see, or one no store holds, supplies nothing; a story a story tool
    names supplies its own score and that of the story it stands as now; a result supplies
    nothing (ADR-0451 §4:1); a running work's episode supplies its stored open episode's
    score, and none where its admission write was not made (§4:2). A fault is
    :data:`NAMED_UNREAD` and is logged (§3:2).

    Args:
        capability: The call's capability; for a ``request_approval``, the call it asks
            about is read (ADR-0444 §8:2).
        parameters: The call's arguments, its labels already ids.
        stores: The holder that binds each store to a sight (ADR-0383 §9:1).
        sight: The work's sight, as its state carries it.

    Returns:
        Each score supplied, with the record it is of, in the order the call names them;
        or :data:`NAMED_UNREAD`, which is no score and no answer of no such record: a
        caller must not run the call on it.
    """
    try:
        records = records_named(capability, parameters)
    except ValueError:
        _log.warning("named_record_unread", stage="authorizing", reason="arguments_unread")
        return NAMED_UNREAD
    stored = [one for one in records if one.kind is not LabelKind.RESULT]
    if not stored:
        return ()
    try:
        return tuple(await _scores(stored, stores=stores, sight=sight))
    except _NotWired:
        _log.warning("named_record_unread", stage="authorizing", reason="store_not_wired")
        return NAMED_UNREAD
    except Exception as fault:  # every fault fails closed, cancellation aside (ADR-0451 §3:2)
        _log.warning("named_record_unread", stage="authorizing", reason=type(fault).__name__)
        return NAMED_UNREAD
