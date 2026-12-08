"""The requesters and score a round hands ADR-0418 §6's check, as tests build them.

From lane Q2c the authorizer decides every call by ``check_authority`` over the round's
requesters, whole, and the score it is handed (ADR-0441 §4:1), in place of the subject the
built check ran for. A test hands a round those two by :func:`voiced`, or by
:func:`owners` and :func:`unknowns` for the two works most tests build: the owner's, at a
sureness, and one no person sent.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    Score,
    Stamp,
    Sureness,
    Unknown,
    Viewers,
    VoiceOutcome,
    requesters_of,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.types import AuthorityCheck, Speaker


def stamp(speaker: Speaker, sureness: Sureness | None = None) -> Stamp:
    """``speaker``'s stamp at ``sureness``, its viewers anyone: Unknown's carries none."""
    if isinstance(speaker, Unknown):
        return Stamp(speaker=UNKNOWN, viewers=Viewers.anyone())
    return Stamp(speaker=speaker, viewers=Viewers.anyone(), sureness=sureness)


def voiced(
    *voices: tuple[Speaker, Sureness | None],
    requesters: Sequence[Speaker] | None = None,
) -> dict[str, Any]:
    """A round's ``requesters`` and ``score``: a stamp for each voice, at its sureness.

    ``requesters`` default to every voice's speaker, in the requesters' one order.
    """
    stamps = tuple(stamp(speaker, sureness) for speaker, sureness in voices)
    who = requesters_of(speaker for speaker, _ in voices) if requesters is None else requesters
    return {"requesters": tuple(who), "score": Score(stamps=stamps)}


def owners(level: Sureness) -> dict[str, Any]:
    """The owner's work at ``level``: ``strong`` read as ``normal``; at none, Unknown's."""
    if level is Sureness.NONE:
        return unknowns()
    sureness = Sureness.NORMAL if level is Sureness.STRONG else level
    return voiced((OWNER_PERSON_ID, sureness))


def unknowns() -> dict[str, Any]:
    """A work no person sent, or an unidentified sender's: Unknown its one requester."""
    return voiced((UNKNOWN, None))


def heard(
    check: AuthorityCheck | None,
) -> list[tuple[Speaker, Sureness | None, VoiceOutcome, Sureness | None]]:
    """Each voice ``check`` checked: its speaker, sureness, outcome and threshold."""
    assert check is not None
    return [(one.speaker, one.sureness, one.outcome, one.threshold) for one in check.voices]


def outcome_of(check: AuthorityCheck | None, speaker: Speaker) -> VoiceOutcome:
    """What ``check`` made of ``speaker``'s voice."""
    assert check is not None
    (voice,) = [one for one in check.voices if one.speaker == speaker]
    return voice.outcome


#: A round handed nothing ADR-0418 §6's check reads: no requesters and no score.
NO_VOICES: Final[dict[str, Any]] = {"requesters": None, "score": None}


def handed(facts: dict[str, Any]) -> dict[str, Any]:
    """``facts`` with ``check_for`` and ``say_check`` read as the voices they name.

    What a test once handed the built check, whom it ran for (``check_for``) and what the
    worked-out check read (``say_check``), each now the requesters and score it names; the
    second's where both are given, as the deciding check read it, and ``None`` there a round
    handed nothing the check reads.
    """
    given = dict(facts)
    subject = given.pop("check_for", None)
    if "say_check" in given:
        read = given.pop("say_check")
        return {**given, **(dict(NO_VOICES) if read is None else read)}
    return {**given, **(subject or {})}
