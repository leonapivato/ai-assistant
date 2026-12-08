"""The mark recorded, as composed: both modes decide, so ADR-0393 §4:4 has ended.

The root builds the cut and the check of a send deciding (ADR-0394 §6:5, ADR-0396 §9:4), so
each run records its shown, the episode's processing record its mark, and the reply the
work sends, like the episode it freezes, takes the work's mark alone, anyone's in a chat set
to anyone (ADR-0412 §6:1). Built with either mode counting, by hand, as the counting build before
this one was, §4:4 holds: every record a work writes is scored for its home's people, and
no shown and no mark is written, even in a chat set to anyone, where a work's mark is anyone.

**Nothing here opens a socket.** Every case builds over the hashing embedder and closes what
it built.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from phases_composition_support import REPLY, Phased, build_phased

from ai_assistant.app import composition
from ai_assistant.core.types import (
    EpisodicMemory,
    MessageAuthor,
    PeopleSet,
    PlacementSetter,
    RecordHome,
    TranscriptMessage,
    converted_viewers,
)
from ai_assistant.orchestration.cut import CutMode
from ai_assistant.orchestration.send_check import SendCheckMode

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()


async def _turn(built: Phased) -> tuple[EpisodicMemory, list[TranscriptMessage]]:
    """One turn in a chat set to anyone: its frozen episode, and the chat's messages."""
    await built.engine.start()
    try:
        conversation = await built.start_conversation()
        await built.engine.set_starting_viewers(
            f"conversation:{conversation}", viewers=converted_viewers(ANYONE)
        )
        turn = await built.say("Is the camping trip still on?", conversation)
        episode = await built.stored(turn.address)
        messages = await built.messages(conversation)
    finally:
        await built.engine.aclose()
    assert episode is not None
    return episode, messages


def _owners(score_reach: PeopleSet, setter: PlacementSetter | None) -> bool:
    return score_reach == OWNER and setter is PlacementSetter.DERIVED


async def test_with_both_modes_counting_nothing_recorded_moves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The counting build, by hand: the turn's work, its mark anyone, writes as before."""
    monkeypatch.setattr(composition, "CUT_MODE", CutMode.COUNT)
    monkeypatch.setattr(composition, "SEND_CHECK_MODE", SendCheckMode.COUNT)
    built = build_phased(tmp_path, monkeypatch)
    assert built.engine._records_mark is False

    episode, messages = await _turn(built)

    record = episode.processing_record
    assert record is not None
    assert record.understanding
    assert record.rounds
    # ADR-0417 §9: no shown written is a shown of anyone, derived from the run's score.
    assert all(one.shown == ANYONE for one in record.understanding)
    assert all(one.shown == ANYONE for one in record.rounds)
    assert all(one.shown == ANYONE for one in record.digests)
    assert episode.home == RecordHome.owners()
    assert _owners(episode.placement.reach, episode.placement.set_by)
    replies = [one for one in messages if one.author is MessageAuthor.ASSISTANT]
    assert [one.text for one in replies] == [REPLY]
    assert all(_owners(one.placement.reach, one.placement.set_by) for one in replies)


@pytest.mark.parametrize(
    ("cut", "send_check"),
    [(CutMode.DECIDE, SendCheckMode.COUNT), (CutMode.COUNT, SendCheckMode.DECIDE)],
    ids=["cut-decides", "send-check-decides"],
)
async def test_with_either_mode_counting_nothing_recorded_moves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cut: CutMode, send_check: SendCheckMode
) -> None:
    monkeypatch.setattr(composition, "CUT_MODE", cut)
    monkeypatch.setattr(composition, "SEND_CHECK_MODE", send_check)
    built = build_phased(tmp_path, monkeypatch)
    assert built.engine._records_mark is False

    episode, _ = await _turn(built)

    record = episode.processing_record
    assert record is not None
    # ADR-0417 §9: no shown written is a shown of anyone, derived from the run's score.
    assert all(one.shown == ANYONE for one in record.understanding)
    assert all(one.shown == ANYONE for one in record.rounds)
    assert _owners(episode.placement.reach, episode.placement.set_by)


async def test_as_composed_the_mark_is_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§4:4 has ended: the runs record their shown and the episode its mark, anyone's; the
    episode, held for its home's people while open (ADR-0286 §1:3), freezes at the work's
    privacy, anyone; and the reply takes the mark alone, anyone, not met with the owner's
    chat's audience (ADR-0412 §6:1)."""
    assert (composition.CUT_MODE, composition.SEND_CHECK_MODE) == (
        CutMode.DECIDE,
        SendCheckMode.DECIDE,
    )
    built = build_phased(tmp_path, monkeypatch)
    assert built.engine._records_mark is True

    episode, messages = await _turn(built)

    record = episode.processing_record
    assert record is not None
    # ADR-0417 §9: the record's mark is gone (the episode's placement below is the mark
    # that scored it), and a run's shown is its score's reach, anyone included.
    assert [one.shown for one in record.understanding] == [ANYONE]
    assert record.rounds
    assert all(one.shown == ANYONE for one in record.rounds)
    assert episode.placement.reach == ANYONE
    replies = [one for one in messages if one.author is MessageAuthor.ASSISTANT]
    assert [one.text for one in replies] == [REPLY]
    assert all(one.placement.reach == ANYONE for one in replies)
