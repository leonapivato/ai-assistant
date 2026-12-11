"""ADR-0420 §4's check on the way out: a call's privacy, as one pure function.

**From lane PO a call's privacy is checked by one function**, :func:`check_privacy`
(ADR-0420 §4:1), of the call's kind, its audience as §3 finds it
(:class:`~ai_assistant.core.types.CallAudience`), the activation's score, the scores of the
stored records the call names and whether the call runs under a ticket, with no store,
clock or model of its own. It gives one :class:`~ai_assistant.core.types.PrivacyCheck`.
This module is that function and the covering it reads, and **nothing else**: how a
call's audience is looked up is :mod:`~ai_assistant.orchestration.call_audience`'s, and
what a caller hands the check and does with its outcome, the ground it hands
``check_authority`` among them (§4:5), are the caller's.

**Built by lane PO-c and called by nothing** (ADR-0444 §2:4, §2:7): PO-d's authorizer is
its first caller. Nothing in ``src`` imports this module until then.

**The score** (§4:2; ADR-0444 §6:1, §6:2). ``scores_together`` of the activation's score,
as ``ActivationState.activation_score`` holds it (ADR-0438 §2, as ADR-0442 §4:1 reads
present privacy), and the score of each stored record the call names, as each stands when
the call is checked; the privacy compared is ``privacy_of`` that score. The named records'
scores are an argument, supplied by the caller from the code beside each declaration
(ADR-0444 §6:2), and a record the work's sight does not see is never among them (ADR-0420
§4:12). A live stamp is handed to ``check_authority`` alone (ADR-0441 §4:4): its viewers
are anyone, so it would move no privacy, and the caller hands it none. What ADR-0438 §2:5
and §2:6 leave out of the activation's score is in no score here.

**The verdict** (§4:3, §4:6). A call is **covered** where the privacy covers its stated
audience, its provider where it names one, and its target's audience where that is
viewers, each by ``viewers_cover``, and it has no unresolved provider or unidentified
target unless the privacy is anyone; otherwise it is **short**, or, where it runs under a
ticket, **answered by the ticket**, which hands on no ground (§4:6).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from ai_assistant.core.types import (
    CallAudience,
    CallKind,
    PrivacyCheck,
    PrivacyVerdict,
    Score,
    Viewers,
    privacy_of,
    scores_together,
    viewers_cover,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

__all__ = ["audience_covered", "check_privacy", "target_covered"]


def target_covered(privacy: Viewers, target: Viewers | Literal["unidentified"]) -> bool:
    """Whether ``privacy`` covers a target's audience (ADR-0420 §4:3, §3:5).

    Viewers are covered by ``viewers_cover``; an unidentified target only by a privacy of
    anyone. The same reading ADR-0420 §4:11's covering of a place takes, which for a place
    that is an unidentified target holds only where the present privacy is anyone
    (ADR-0444 §5:4).

    Args:
        privacy: The privacy compared.
        target: The target's audience, every group resolved, or ``"unidentified"``.

    Returns:
        Whether it is covered.
    """
    if isinstance(target, Viewers):
        return viewers_cover(privacy, target)
    return privacy.is_anyone


def audience_covered(privacy: Viewers, audience: CallAudience) -> bool:
    """Whether ``privacy`` covers a call's whole audience (ADR-0420 §4:3).

    It covers the stated audience; the provider, where the call names one, an entity being
    covered where the privacy names it or is anyone and an unresolved provider only by
    anyone; and the target's audience, where the call has one, as :func:`target_covered`
    reads it.

    Args:
        privacy: The privacy compared.
        audience: The call's audience.

    Returns:
        Whether every part of it is covered.
    """
    if not viewers_cover(privacy, audience.stated_audience):
        return False
    provider = audience.provider
    if provider == "unresolved":
        if not privacy.is_anyone:
            return False
    elif provider is not None and not viewers_cover(privacy, Viewers.named((provider,))):
        return False
    target = audience.target_audience
    return target is None or target_covered(privacy, target)


def check_privacy(
    kind: CallKind,
    audience: CallAudience,
    score: Score,
    *,
    named: Iterable[Score],
    under_a_ticket: bool,
) -> PrivacyCheck:
    """Check one call's privacy (ADR-0420 §4:1 to §4:3, §4:6; ADR-0444 §6:1 to §6:3).

    A function of its arguments alone: no store, clock or model of its own. The privacy
    compared is ``privacy_of`` the activation's score taken together with each named
    record's (§4:2); the call is covered where that privacy covers its whole audience
    (:func:`audience_covered`), and otherwise short, or answered by its ticket where it
    runs under one (§4:6).

    Args:
        kind: The kind the call is checked as.
        audience: The call's audience as §3 finds it, its kind's stated audience as the
            table store holds it when the call is checked (ADR-0444 §6:3).
        score: The activation's score, as ``ActivationState.activation_score`` holds it,
            with no live stamp (ADR-0444 §6:1, ADR-0441 §4:4).
        named: The score of each stored record the call names, as each stands when the
            call is checked and as the work's sight sees it; none for a call naming no
            record (ADR-0444 §6:2, ADR-0420 §4:12).
        under_a_ticket: Whether the call runs under a ticket (§4:6).

    Returns:
        What the check decided of the call.

    Raises:
        TypeError: If ``audience`` is not a :class:`~ai_assistant.core.types.CallAudience`,
            the look-up's ``AUDIENCE_UNREAD`` among what it is not, or ``score`` or a named
            record's score is not a :class:`~ai_assistant.core.types.Score`.
    """
    given: object = audience
    if not isinstance(given, CallAudience):
        msg = "the privacy check is handed a call's audience, never a look-up that failed"
        raise TypeError(msg)  # a malformed argument is a TypeError here
    whole = score
    for one in named:
        whole = scores_together(whole, one)
    privacy = privacy_of(whole)
    if audience_covered(privacy, audience):
        verdict = PrivacyVerdict.COVERED
    elif under_a_ticket:
        verdict = PrivacyVerdict.ANSWERED_BY_TICKET
    else:
        verdict = PrivacyVerdict.SHORT
    return PrivacyCheck(kind=kind, privacy=privacy, audience=audience, verdict=verdict)
