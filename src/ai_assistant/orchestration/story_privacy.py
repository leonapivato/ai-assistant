"""The privacy minimum for a story's notes and summary: which of them a reader sees.

ADR-0304 §4 rules it until privacy is designed. A story's notes and its summary are
records placed for the owner alone, whoever wrote them. A note is shown to a reader
only where such a record may be shown to that reader (ADR-0303 §3:9), and the summary
on the same rule (ADR-0304 §4:1). Where the summary may not be shown, none of it is,
and the reader is told that a summary was withheld (§4:2).

**Nothing behind a summary decides it** (§4:3). No rule walks a version log, and no
episode or note a version took in withholds a summary, forgotten or not: whether a
summary may be shown is one question about the reader, answered without reading any
record. ADR-0303 §3:10-§3:12's walk over what stands behind a summary is retired with
the withholding it decided.

**The rule is decided here once, for every reader of a summary**: understanding's short
views and the owner's story summary view today, and planning's views once the phases
build them. The owner reading directly may always be shown a record placed for the
owner alone; a model-facing reader may where its pass's audience admits one. The
tidy-up and the matters pass are no readers here: they apply no reader's rule (§4:4).
Nothing of ADR-0300's summary is live outside a test hub until the phases' cutover
(ADR-0300 §13).

**Where the cut decides, :class:`SummaryVisibility` is read by no work's path**
(ADR-0394 §5's row for it). A note and a summary version each carry their own score
(ADR-0393 §4:1), and one score places all of a record (ADR-0390 §2:2): after a work's
first pass, each is shown where its score is not below the work's cut, which the stage
that renders it decides record by record (ADR-0394 §2:3, the deciding filter); and
otherwise, as the posture admits it, which :class:`PostureVisibility` answers. ADR-0304
§4:2 stands: a summary the posture withholds is withheld whole, and the reader is told.
:func:`story_visibility` chooses between the two by the mode. The owner's own summary
view, which is no work's, reads :class:`SummaryVisibility` as before.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ai_assistant.orchestration.disclosure import admits_unclassed

if TYPE_CHECKING:
    from ai_assistant.core.types import EpisodicMemory, StoryNote
    from ai_assistant.orchestration.disclosure import TurnSupply

__all__ = [
    "PostureVisibility",
    "StoryVisibility",
    "SummaryVisibility",
    "activation_of",
    "story_visibility",
]


def activation_of(record: EpisodicMemory) -> str | None:
    """The activation an episode records, or ``None`` for one that records none.

    Read off the episode's processing record (ADR-0275), never parsed out of its id:
    an episode written before activations were recorded has no processing record,
    and is the episode of no activation a story could hold.
    """
    processing = record.processing_record
    return None if processing is None else processing.activation_id


@dataclass(frozen=True, slots=True)
class SummaryVisibility:
    """Whether one reader may be shown a story's notes and its summary (ADR-0304 §4).

    Attributes:
        owner_records: Whether a record placed for the owner alone may be shown to
            the reader, which decides every note (ADR-0303 §3:9) and the summary
            (ADR-0304 §4:1) alike.
    """

    owner_records: bool

    def note(self, note: StoryNote) -> bool:  # noqa: ARG002 — §3:9 reads nothing of the note
        """Whether ``note`` may be shown: where an owner record may be, whoever wrote it."""
        return self.owner_records

    def summary(self) -> bool:
        """Whether the summary may be shown: where an owner record may be (ADR-0304 §4:1).

        Nothing behind it is read (§4:3): no version, no episode and no note it took in
        decides it.
        """
        return self.owner_records

    @property
    def notes_shown(self) -> bool:
        """Whether any note may be shown to this reader, asked once (ADR-0305 §4)."""
        return self.owner_records


@dataclass(frozen=True, slots=True)
class PostureVisibility:
    """What the posture admits of a story's notes and summary, where the cut decides.

    ADR-0394 §5's row for :class:`SummaryVisibility`: "a note and a summary version are
    shown where their own score is not below the reader's cut, after the first pass, and
    otherwise as the posture admits them". The cut's half is the deciding filter's, which
    decides each note and summary version by its own score as the stage that renders it
    renders (ADR-0394 §2:3); what a fetch returns is never left out for being below the
    cut (§2:4). This is the posture's half alone, the two being conjuncts neither read for
    the other (§5:2): :func:`~ai_assistant.orchestration.disclosure.admits_unclassed`.

    Attributes:
        audience: The reader's pass's audience posture.
    """

    audience: TurnSupply

    def note(self, note: StoryNote) -> bool:  # noqa: ARG002 — the note's score is the filter's
        """Whether the posture admits ``note``: its score is decided where it renders."""
        return self.notes_shown

    def summary(self) -> bool:
        """Whether the posture admits the summary, withheld whole where it does not (§4:2)."""
        return self.notes_shown

    @property
    def notes_shown(self) -> bool:
        """Whether the posture admits a note at all, asked once (ADR-0305 §4)."""
        return admits_unclassed(self.audience)


#: What decides a reader's view of a story's notes and summary: today's minimum while the
#: cut counts, the posture's half where it decides (ADR-0394 §5).
type StoryVisibility = SummaryVisibility | PostureVisibility


def story_visibility(
    *, deciding: bool, owner_records: bool, audience: TurnSupply
) -> StoryVisibility:
    """A work's reader's view of a story's notes and summary, by the engine's cut mode.

    Args:
        deciding: Whether the engine's cut mode decides (ADR-0394 §6:5).
        owner_records: The pass's flag, which decides them while the cut counts (§6:2).
        audience: The pass's audience posture, which decides them where it decides.

    Returns:
        :class:`SummaryVisibility` of ``owner_records`` while the cut counts, and
        :class:`PostureVisibility` of ``audience`` where it decides.
    """
    return (
        PostureVisibility(audience=audience)
        if deciding
        else SummaryVisibility(owner_records=owner_records)
    )
