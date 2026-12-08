"""The viewers a person's command names, and the stamp it fixes from them (ADR-0443 §5).

Thirteen of ``AssistantEngine``'s members, the story writes and the person panel's, take
the viewers as a required parameter with no default (ADR-0443 §2, ADR-0420 §9:2): the
engine and the canonical fake each check them here before anything is read
(:func:`command_viewers`), and fix the command's own stamp from them here before anything
is written (:func:`command_score`), so both answer them alike.

**The command's own stamp** (ADR-0420 §9:1, ADR-0443 §3:1) is its maker, the owner as
built (ADR-0376 §6:3), at ``normal``, with the viewers the command names. What each member
does with it is the member's (ADR-0443 §3, §4): a record it mints takes it, a pin or mark
it removes takes it together with its own, and a later write to a story or a decision on a
suggestion is handed it only so that the store narrows to its privacy, taking in none of
its speakers.

**The viewers a command names** (ADR-0443 §5) are anyone, or named viewers that, each
group resolved to its present members when the stamp is fixed, name the maker; named
viewers that leave the maker out are refused before anything is written, and the maker is
not added (§5:1). A group is resolved here and nowhere later, so the stamp names no group
and a member added to it afterwards is not among an earlier write's viewers (§5:2). A
person the identity store holds no identity for is refused before anything is written
(§5:3, ADR-0429 §5:3). Each refusal is the one the place commands raise for viewers that
cannot stand, :class:`~ai_assistant.core.errors.StartLevelRefusedError`.

**A fault reading a group** is raised, never read as no members
(:func:`~ai_assistant.orchestration.place_acts.resolved_strictly`): read as no members it
would turn the owner's "me and the common providers" into a stamp narrower than named,
without a word, and a group holding the owner into a refusal the person could not
explain. The command writes nothing and the fault is the caller's to see.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ai_assistant.core.errors import StartLevelRefusedError
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    Score,
    Stamp,
    Sureness,
    Viewers,
    describe_untrusted,
    stamp_may_be_stored,
)
from ai_assistant.orchestration.place_acts import refuse_persons_not_held, resolved_strictly

if TYPE_CHECKING:
    from ai_assistant.core.protocols import IdentityStore

__all__ = ["command_score", "command_viewers"]


def command_viewers(viewers: object) -> Viewers:
    """A command's viewers, checked well-formed before any I/O (ADR-0443 §2:2).

    The one check the engine and the canonical fake make, as the wire client makes it
    over ``core`` alone, so none is more permissive (ADR-0085 §9): viewers a write may
    store (:func:`~ai_assistant.core.types.stamp_may_be_stored`), judged by their stored
    fields, so a value built round validation is refused: anyone, or the persons,
    entities and groups they name (ADR-0417 §10:2, ADR-0429 §5:1). Whether they name the
    maker once each group is resolved, and whether each person they name is held, are
    :func:`command_score`'s.

    Args:
        viewers: The value the command was handed as its viewers.

    Returns:
        The viewers, validated here.

    Raises:
        ValueError: If they are not viewers a write may store.
    """
    if not isinstance(viewers, Viewers) or not stamp_may_be_stored(viewers):
        msg = (
            "a command's viewers are anyone, or the persons, entities and groups they name "
            f"(ADR-0417 §10:2), got {describe_untrusted(viewers)}"
        )
        raise ValueError(msg)
    return Viewers(kind=viewers.kind, names=viewers.names)


async def command_score(identities: IdentityStore | None, viewers: Viewers) -> Score:
    """The command's own stamp, as one score, fixed from ``viewers`` (ADR-0443 §3:1, §5).

    The persons ``viewers`` name are each one the identity store holds (§5:3); each group
    is resolved to its present members, strictly (§5:2); and the viewers so resolved are
    anyone or name the maker, the owner (§5:1). Every refusal comes before anything is
    written, and nothing is added to the viewers to make them stand.

    Args:
        identities: The identity store, or ``None`` where none is wired: no person but the
            owner is then held, and no group has a member.
        viewers: The viewers the command names, already checked by
            :func:`command_viewers`.

    Returns:
        The score of one stamp: the owner, the viewers resolved, ``normal``.

    Raises:
        StartLevelRefusedError: If they name a person the identity store holds no identity
            for, or, named, do not name the owner once each group is resolved.
        IdentityStoreError: If the identity store cannot be read.
    """
    await refuse_persons_not_held(identities, viewers)
    resolved = await resolved_strictly(identities, viewers)
    if not resolved.is_anyone and OWNER_PERSON_ID not in resolved.names:
        msg = (
            "the viewers a command names must take you in, or be anyone; nothing was "
            "written (ADR-0443 §5:1)"
        )
        raise StartLevelRefusedError(msg)
    return Score.of(Stamp(speaker=OWNER_PERSON_ID, viewers=resolved, sureness=Sureness.NORMAL))
