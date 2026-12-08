"""The score the check is handed: the activation's score with its live stamps (ADR-0441 §4).

For the length of the build ``check_authority`` is handed the activation's score taken
together with live stamps (§4:1): one for each sender as its reader read the link when its
input was taken in, at the sureness read then, ``strong`` read as ``normal`` and a sender
read at none or as Unknown as Unknown's stamp (§4:2); and one Unknown stamp where a relay
mark stands (§4:3). A live stamp's viewers are anyone, and it changes no score the work
keeps or writes (§4:4).
"""

from __future__ import annotations

from test_said import _joined, _version, _work

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    Say,
    Score,
    Stamp,
    Sureness,
    Viewers,
    scores_together,
)
from ai_assistant.orchestration.channel_kinds import SenderReads
from ai_assistant.orchestration.work_facts import ReadSender


def _live(speaker: str | None, sureness: Sureness | None) -> Stamp:
    if speaker is None:
        return Stamp(speaker=UNKNOWN, viewers=Viewers.anyone())
    return Stamp(speaker=speaker, viewers=Viewers.anyone(), sureness=sureness)


def test_with_no_read_held_and_no_relay_mark_it_is_the_activations_score() -> None:
    """§4:1: a work holding no sender's read and no relay mark is checked on its score."""
    work = _work()
    assert work.checked_score() == work.activation_score


def test_a_sender_as_read_when_taken_in_is_a_live_stamp() -> None:
    """§4:2: each sender as read, at the sureness read then, beside the score's stamps."""
    work = _work()
    work.sender_reads = SenderReads(trigger={1: ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK).link})
    assert work.checked_score() == scores_together(
        work.activation_score, Score.of(_live(OWNER_PERSON_ID, Sureness.WEAK))
    )


def test_strong_reads_as_normal_and_none_as_unknown() -> None:
    """§4:2 by ADR-0417 §2:3's conversion: ``strong`` as ``normal``, none as Unknown."""
    work = _work()
    work.sender_reads = SenderReads(
        trigger={
            1: ReadSender.of(OWNER_PERSON_ID, Sureness.STRONG).link,
            2: ReadSender.of(OWNER_PERSON_ID, Sureness.NONE).link,
        }
    )
    stamps = set(work.checked_score().stamps)
    assert _live(OWNER_PERSON_ID, Sureness.NORMAL) in stamps
    assert _live(None, None) in stamps


def test_a_relay_mark_adds_unknowns_live_stamp() -> None:
    """§4:3: a relay mark standing in the work adds one Unknown stamp, and only to it."""
    work = _work()
    before = work.activation_score
    work.understood(_version(1, relayed=True), limit=8)
    assert _live(None, None) in work.checked_score().stamps
    assert work.activation_score == before
    assert _live(None, None) not in work.activation_score.stamps


def test_a_live_stamp_changes_no_score_the_work_keeps() -> None:
    """§4:4: the activation's score and what a write carries are unchanged by it."""
    work = _work()
    score, carried = work.activation_score, work.carried_score()
    work.sender_reads = SenderReads(trigger={1: ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK).link})
    work.checked_score()
    assert work.activation_score == score
    assert work.carried_score() == carried


def test_a_relay_mark_a_joined_input_carries_adds_unknowns_live_stamp() -> None:
    """§4:3: an input taken in that was marked relayed where it came from is a relay mark
    standing in the work too; the stored scores are unchanged."""
    work = _work()
    joined = _joined(Say.owner(), Sureness.NORMAL, relayed=True)
    work.take_inputs((joined,), merged=("act-other",))
    assert _live(None, None) in work.checked_score().stamps
    assert joined.score == work.joined[0].score
    assert _live(None, None) not in work.activation_score.stamps
