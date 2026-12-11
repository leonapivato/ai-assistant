"""ADR-0420 §10:4's start test: whether a stamp changes nothing about a work as it starts.

**One pure function**, :func:`changes_nothing_at_start`, of a stamp, the work's start, its
starting privacy, its requesters and their trust marks, with no store, clock or model of its
own: ADR-0420 §10:4's test, which §9:5 uses for a part of a profile and §10:4 for a tool and a
connection (ADR-0414 §15:3, §15:7, §15:8). PI-b2's person block and PT-b's tools and chats
import it (ADR-0445 §2:3); where it sits is PI-b's to choose (ADR-0449 §12), and it reads a
work's start, which the engine holds here, so it is written here.

**Its readers.** Built by lane PI-b1 (ADR-0449 §2:2). PI-b2's person block reads it, through
:func:`score_changes_nothing_at_start`, the test of a profile part by every stamp of its score
(ADR-0420 §9:5; ADR-0454 §2:2); PT-b's tools and chats are its other reader (ADR-0445 §2:3).

**The test** (ADR-0420 §10:4). A stamp changes nothing about the work as it starts where
**both** hold:

- **its viewers cover the starting privacy** (``viewers_cover``, ADR-0420 §2:1), so it would
  not narrow the work's privacy; and
- **its voice adds none**: its voice is skipped, by the rule the authority check applies
  (:func:`~ai_assistant.orchestration.authority_check.voice_skipped`, ADR-0418 §6:3, §6:4),
  or its speaker is held in the start at a lowest sureness no higher than the stamp's own
  (``lowest_sureness``, ADR-0417 §4:6). Unknown holds no sureness, so an Unknown stamp adds
  no voice exactly where the start already holds Unknown (ADR-0420 §9:5's own example).

**The start** (ADR-0414 §15:7): "the voices of the input that started it: its requesters' and
whatever that input itself carries, not the voices of what recall then brings". ``start`` is
``ActivationState.start_score`` and never ``ActivationState.activation_score``: the trigger's score
taken together with its requesters' live stamps as the authority check reads them (ADR-0441 §4:2),
each at the sureness its link was read at, so a requester's voice is held at that sureness whether
or not the trigger's score holds a stamp of theirs (the coordinator's ruling on PR #4143, recorded
as ADR-0453 §3:3, which lets this test read a live stamp for the length of the build). What passes
only by a live stamp is not kept or shown at the start (ADR-0453 §3:1, §3:4): the callers decide
that, not this test. The activation's score, from the hub's stamps and PT-b, holds kept stamps of
the tools and chats the work is shown, which must not count as held. "Held in the start" is a stamp
of the speaker in ``start``; the test reads only its stamps.

**Which sureness the skip reads.** The stamp's own. The check reads a voice at its speaker's lowest
sureness in the score it is handed, here the start taken with the stamp, and that is lower than the
stamp's own only where the start holds the speaker at a lower sureness, which the second limb then
answers: the test's answer is the same either way.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ai_assistant.core.types import holders_of, lowest_sureness, viewers_cover
from ai_assistant.orchestration.authority_check import voice_skipped

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from ai_assistant.core.types import Score, Speaker, Stamp, Viewers

__all__ = ["changes_nothing_at_start", "score_changes_nothing_at_start"]


def changes_nothing_at_start(
    stamp: Stamp,
    *,
    start: Score,
    starting_privacy: Viewers,
    requesters: Sequence[Speaker],
    trusted: Mapping[str, Collection[str]],
) -> bool:
    """Whether ``stamp`` changes nothing about the work as it starts (ADR-0420 §10:4).

    A function of its arguments alone. Its viewers cover the starting privacy, and its
    voice is skipped or its speaker is held in the start at a lowest sureness no higher than
    the stamp's own.

    Args:
        stamp: The stamp shown at the start: a part of a profile's, a tool's or a
            connection's.
        start: The work as it starts, on the voices side (ADR-0414 §15:7):
            ``ActivationState.start_score``, never ``activation_score``.
        starting_privacy: The work's starting privacy (ADR-0420 §6:2, ADR-0449 §3:1), as
            ``ActivationState.starting_privacy`` holds it.
        requesters: The work's requesters, each once in their one order.
        trusted: For each person requester, and for no one else, the entities they have
            marked trusted and not withdrawn, as ``IdentityStore.trusted_by`` reads them.

    Returns:
        Whether it changes nothing: ``True`` where it may be shown at the start.

    Raises:
        ValueError: If ``requesters`` are not requesters, or ``trusted`` does not name each
            person requester and no one else, or names as trusted what is no entity.
    """
    skipped = voice_skipped(stamp.speaker, stamp.sureness, requesters=requesters, trusted=trusted)
    if not viewers_cover(stamp.viewers, starting_privacy):
        return False
    return skipped or _held_no_higher(stamp, start)


def score_changes_nothing_at_start(
    score: Score,
    *,
    start: Score,
    starting_privacy: Viewers,
    requesters: Sequence[Speaker],
    trusted: Mapping[str, Collection[str]],
) -> bool:
    """Whether every stamp of ``score`` changes nothing about the work as it starts.

    ADR-0454 §2:2: a part of a profile is put in front at the start only where the test
    passes for every stamp of its score (ADR-0420 §9:5 reads a part "only where its stamps
    would change nothing"). Read for each stamp, the viewers limb answers as the part's
    privacy would and the voice limb as the lowest sureness a speaker holds in it would
    (ADR-0454 §2's note).

    Args:
        score: The whole score shown at the start: a part of a profile's.
        start: The work as it starts, as :func:`changes_nothing_at_start` takes it.
        starting_privacy: The work's starting privacy.
        requesters: The work's requesters, each once in their one order.
        trusted: For each person requester, and for no one else, their trusted entities.

    Returns:
        Whether every stamp of it changes nothing.

    Raises:
        ValueError: As :func:`changes_nothing_at_start` raises.
    """
    return all(
        changes_nothing_at_start(
            one,
            start=start,
            starting_privacy=starting_privacy,
            requesters=requesters,
            trusted=trusted,
        )
        for one in score.stamps
    )


def _held_no_higher(stamp: Stamp, start: Score) -> bool:
    """Whether ``stamp``'s speaker is held in ``start`` at no higher than its own sureness."""
    if stamp.speaker not in holders_of(start):
        return False
    held = lowest_sureness(start, stamp.speaker)
    own = stamp.sureness
    # Unknown holds no sureness, in the start as in the stamp (ADR-0417 §4:1).
    return held is None or own is None or held <= own
