"""The observation record's rules, stated once for every store in this package.

ADR-0329 §16:9 gives :class:`~ai_assistant.core.protocols.PlanStore` three members over
the observer's records: a write conditional on the revision the writer read, a read by
episode id, and a count of the model calls they hold since an instant. What a store
checks of its arguments, and what it decides from the record it holds, is written here
rather than in each store, for the reason :mod:`ai_assistant.planning.stops` gives: two
statements of one rule are two places for it to drift, and a store's own job is the
indivisible step the rule runs inside.

The canonical fake in :mod:`ai_assistant.testing` re-implements these rather than
importing them, as it does the stop record's and the effect record's; the conformance
suite is what keeps the copies agreeing.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.errors import PlanningError
from ai_assistant.core.types import (
    ObservationRecord,
    Placement,
    UtcInstant,
    encodable_text,
    said_taken_together,
)
from ai_assistant.planning.activation_effects import (
    refuse_unwritable_home,
    refuse_unwritable_people,
    refuse_unwritable_said,
)

if TYPE_CHECKING:
    from datetime import datetime

_INSTANT: Final[TypeAdapter[datetime]] = TypeAdapter(UtcInstant)

#: The bound :attr:`~ai_assistant.core.types.ObservationRecord.revision` carries, which
#: an issuer reaching it could not stamp.
_REVISION_BOUND: Final = 2**63


def checked_observation(record: object) -> ObservationRecord:
    """Return the store's own copy of a record about to be written, or refuse it.

    Rebuilt from its dump, so a caller holding the record cannot change what is written
    while the write waits (ADR-0018 §3), and a record built with ``model_construct`` or
    edited through ``__dict__`` is validated rather than trusted. Its home must be one a
    write may carry, refused here before any I/O (ADR-0386 §6).

    Args:
        record: What the caller passed.

    Returns:
        The validated copy, its revision as submitted (the store discards it).

    Raises:
        PlanningError: If the value is not a valid ``ObservationRecord``, or its home, a
            set of people it carries, or a say or a level it or a framed memory carries,
            is one no write may carry.
    """
    if not isinstance(record, ObservationRecord):
        msg = (
            f"write_observation writes an ObservationRecord, and {type(record).__name__} is not one"
        )
        raise PlanningError(msg)
    # ADR-0395 §2:5: judged on the caller's own stored fields, before revalidation could
    # read text spelling a level as the level it spells.
    refuse_unwritable_said(record, what="the observation record to write")
    try:
        checked = ObservationRecord.model_validate(record.model_dump())
    except ValidationError as exc:
        msg = f"the observation record to write does not validate: {exc}"
        raise PlanningError(msg) from exc
    refuse_unwritable_home(checked.home, record=f"the observation record of {checked.episode!r}")
    refuse_unwritable_people(checked, what=f"the observation record of {checked.episode!r}")
    return checked


def checked_expected_revision(expected: object) -> int:
    """Return ``expected`` as a revision a write may be conditional on, or refuse it.

    Raises:
        PlanningError: If it is not a non-negative integer (a ``bool`` included,
            which is an ``int`` in Python and no revision).
    """
    if isinstance(expected, bool) or not isinstance(expected, int) or expected < 0:
        msg = f"expected_revision is 0 or a revision the store issued, not {expected!r}"
        raise PlanningError(msg)
    return expected


def decide_observation_write(episode: str, *, held: int | None, expected: int) -> None:
    """Refuse a write whose expectation the held record does not meet (ADR-0329 §16:9).

    Args:
        episode: The record's episode, for the message.
        held: The revision of the record the store holds, or ``None`` where it holds
            none.
        expected: The revision the writer read, or ``0`` where it read none.

    Raises:
        PlanningError: If a record is held where none was expected, none is held where
            one was, or one is held at another revision.
    """
    if held == expected or (held is None and expected == 0):
        return
    found = "no record" if held is None else f"a record at revision {held}"
    wanted = "no record" if expected == 0 else f"revision {expected}"
    msg = (
        f"the plan store holds {found} for episode {episode!r}, and the write expected "
        f"{wanted}; nothing is written"
    )
    raise PlanningError(msg)


def decide_observation_home(held: ObservationRecord | None, record: ObservationRecord) -> None:
    """Refuse a write that would change a held record's home (ADR-0383 §4:6).

    A record written again keeps the home it had: no write changes a record's home. Run
    inside the store's indivisible step, after the expectation is met and before a
    revision is issued, so a refused write writes nothing and spends no revision.

    Args:
        held: The record the store holds for the episode, or ``None`` where it holds none.
        record: The record to write.

    Raises:
        PlanningError: If a record is held and ``record`` names another home.
    """
    if held is None or held.home == record.home:
        return
    msg = (
        f"the observation record of {record.episode!r} lands in a {held.home.kind} home, "
        f"and no write changes a record's home (ADR-0383 §4:6); nothing is written"
    )
    raise PlanningError(msg)


def kept_score(held: ObservationRecord | None, record: ObservationRecord) -> ObservationRecord:
    """Return ``record`` scored for the meet of the score it is given and the held one's.

    ADR-0393 §4:5: a write that changes a record gives it the meet of the score it had and
    the score its own rule gives, so a record written again never carries a score wider
    than the one it had, whatever its writer hands. Taken by the store itself, inside its
    indivisible step and from the record it holds, as :meth:`Placement.narrowest_of`'s
    meet, which discards no side. A first record keeps the score it is given.

    Args:
        held: The record the store holds for the episode, or ``None`` where it holds none.
        record: The record to write.

    Returns:
        The record to store.
    """
    if held is None:
        return record
    score = Placement.narrowest_of((held.placement, record.placement))
    if score == record.placement:
        return record
    return record.model_copy(update={"placement": score})


def kept_said(held: ObservationRecord | None, record: ObservationRecord) -> ObservationRecord:
    """Return ``record`` carrying the held one's say and level folded into its own.

    ADR-0395 §3:5 as ADR-0407 §5:2 folds it: a write that changes a stored record gives it
    the two texts **taken together** (:func:`~ai_assistant.core.types.said_taken_together`):
    its say with the say the write's own rule gives, a stranger where either holds one, at
    the lowest of the levels of the two that name a person. So a record written again
    never takes anyone out of the say it had, and no person it names rises above the level
    it named them at, whatever its writer hands; anyone's voice alone lowers no level, so
    the owner's record written again with anyone's beside it is the owner and a stranger at
    the owner's level, never none. Taken by the store itself, inside its indivisible step
    and from the record it holds, as :func:`kept_score` takes the score. A first record
    keeps what it is given. The framed memories it holds are the observer's, written as it
    last wrote them.

    Args:
        held: The record the store holds for the episode, or ``None`` where it holds none.
        record: The record to write.

    Returns:
        The record to store.
    """
    if held is None:
        return record
    say, level = said_taken_together(((held.say, held.level), (record.say, record.level)))
    if (say, level) == (record.say, record.level):
        return record
    return record.model_copy(update={"say": say, "level": level})


def stamped(record: ObservationRecord, revision: int) -> ObservationRecord:
    """Return ``record`` carrying the revision the store issued for this write.

    Raises:
        PlanningError: If the revision is not positive — ``0`` is the revision of a
            record no store has stored, and an issuer never stamps it — or the issuer
            has run past the bound a revision carries.
    """
    if revision < 1:
        msg = f"an issued observation revision is positive, and {revision} is not"
        raise PlanningError(msg)
    if revision >= _REVISION_BOUND:
        msg = "the plan store has issued every observation revision it can"
        raise PlanningError(msg)
    return record.model_copy(update={"revision": revision})


def requested_episodes(episode_ids: object) -> tuple[str, ...]:
    """Return the episodes a read names, each once in the order named, or refuse them.

    **An id with no UTF-8 encoding is refused, not answered with nothing.** A record's
    episode is :data:`~ai_assistant.core.types.NonBlankEncodableText`, so no store can
    hold one for such an id; but a SQLite store cannot even bind it, and the driver's
    ``UnicodeEncodeError`` is no ``sqlite3.Error``, so it would escape the store as
    something other than the ``PlanningError`` the Protocol raises (issue #3191).
    Refusing it here, before any store's I/O, is what keeps every store agreeing. The
    message names the id's place and the code point, and never echoes the id, which
    could not be written down (:func:`~ai_assistant.core.types.encodable_text`).

    Raises:
        PlanningError: If ``episode_ids`` is a bare string, or not a sequence of
            strings, or names an id with no UTF-8 encoding.
    """
    if (
        not isinstance(episode_ids, Sequence)
        or isinstance(episode_ids, (str, bytes))
        or not all(isinstance(one, str) for one in episode_ids)
    ):
        msg = "observations reads a sequence of episode ids, not one string or anything else"
        raise PlanningError(msg)
    for index, one in enumerate(episode_ids):
        try:
            encodable_text(one)
        except ValueError as exc:
            msg = f"observations reads episode ids, and the one at index {index} is not: {exc}"
            raise PlanningError(msg) from exc
    return tuple(dict.fromkeys(episode_ids))


def checked_since(since: object) -> datetime:
    """Return ``since`` as the instant a count runs from, or refuse it.

    Raises:
        PlanningError: If it is not a timezone-aware instant.
    """
    try:
        return _INSTANT.validate_python(since, strict=True)
    except ValidationError as exc:
        msg = f"observer_calls_since counts from a timezone-aware instant, not {since!r}"
        raise PlanningError(msg) from exc


__all__ = [
    "checked_expected_revision",
    "checked_observation",
    "checked_since",
    "decide_observation_home",
    "decide_observation_write",
    "kept_said",
    "kept_score",
    "requested_episodes",
    "stamped",
]
