"""#3642, "Inspecting a work shows the three facts": the human detail renders them.

Whom the work is for, whose authority it carries and its level, as recorded when it
started and again as they stand once an input joined it (ADR-0368 §2:1 to §2:4), and each
input's sender and level (§2:6), all read from the record #3650 writes. A work with none
recorded says so plainly.
"""

from __future__ import annotations

from datetime import UTC, datetime
from io import StringIO
from typing import Final

from rich.console import Console

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ChannelContext,
    ChannelIdentity,
    EpisodeProcessingRecord,
    EpisodicMemory,
    InputSender,
    JoinedInput,
    MemorySource,
    PeopleSet,
    Placement,
    PlacementSetter,
    Provenance,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedTextInput,
    RecordHome,
    Speaker,
    Sureness,
    canonical_senders,
    said_score,
)
from ai_assistant.interfaces import episode_inspection
from ai_assistant.testing.scores import OWNERS_SAY, message_score

_AT: Final = datetime(2026, 11, 23, 12, 0, tzinfo=UTC)
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="conn-1/42")
#: The owner, at normal as the trigger's score holds them (ADR-0418 §5:6).
_OWNER_NORMAL: Final = InputSender(speaker=OWNER_PERSON_ID)
#: A link the owner lowered to none: Unknown (ADR-0418 §5:2).
_OWNER_NONE: Final = InputSender(speaker=UNKNOWN)
_NOBODY: Final = InputSender(speaker=UNKNOWN)
#: The requesters of a work the owner's own message started, whose facts are for the
#: owner, carrying their authority, at normal (ADR-0418 §5:7).
_STARTED: Final = (OWNER_PERSON_ID,)


def _record(
    *,
    senders: tuple[InputSender, ...] = (),
    requesters: tuple[Speaker, ...] = (UNKNOWN,),
    joined: tuple[JoinedInput, ...] = (),
) -> EpisodicMemory:
    processing = EpisodeProcessingRecord.model_validate(
        {
            "activation_id": "activation",
            "started_at": _AT,
            "trigger": RecordedChannelTrigger(
                target=_LINE,
                channel=_LINE,
                payload=RecordedTextInput(text="book the table"),
                context=ChannelContext(),
                reply=None,
                parties=None,
                senders=senders,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
            "requesters": requesters,
            "joined": joined,
        }
    )
    return EpisodicMemory(
        score=message_score(
            home=RecordHome.owners(),
            placement=Placement(
                reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=_AT
            ),
            say=OWNERS_SAY,
            level=LOWERS_NOTHING,
        ),
        id="activation:activation",
        content="",
        occurred_at=_AT,
        provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.9, last_updated=_AT),
        processing_record=processing,
    )


def _joined(sender: InputSender, level: Sureness = Sureness.NORMAL) -> JoinedInput:
    """A joined input from ``sender``, its score holding the owner at ``level``."""
    return JoinedInput(
        joined_at=_AT,
        channel=_LINE,
        messages=(
            RecordedInputMessage(
                text="and for four",
                sent_at=_AT,
                sender=sender,
                score=said_score(OWNERS_SAY, level),
            ),
        ),
        score=said_score(OWNERS_SAY, level),
    )


def _detail(record: EpisodicMemory) -> list[str]:
    """The human detail of ``record``, line by line."""
    buffer = StringIO()
    episode_inspection.render_detail(
        Console(file=buffer, force_terminal=False, width=200), record, stories=()
    )
    return buffer.getvalue().splitlines()


def _requesters(record: EpisodicMemory) -> list[str]:
    """The detail's requesters lines."""
    return [line for line in _detail(record) if line.startswith("Requesters")]


def _facts(record: EpisodicMemory) -> list[str]:
    """The facts section: from its first line to the stages."""
    lines = _detail(record)
    start = next(n for n, line in enumerate(lines) if line.startswith("Facts"))
    end = next(n for n, line in enumerate(lines) if line.startswith("Stages"))
    return lines[start:end]


def test_the_three_facts_and_the_sender_are_shown() -> None:
    record = _record(senders=(_OWNER_NORMAL,), requesters=_STARTED)

    # ADR-0439 §8:3 (shown, not decided): the record's requesters are shown.
    assert _requesters(record) == ['Requesters: "person:owner"']
    assert _facts(record) == [
        'Facts when it started: for person "person:owner"; authority: its senders\' '
        '("person:owner"); level: normal',
        "Inputs:",
        '  The one it started from: from "person:owner", at normal',
    ]


def test_a_join_shows_the_facts_as_they_stand_and_its_sender() -> None:
    """§2:4, §2:5: recorded again once an input joins, never raised."""
    # The joined input's score holds the owner at weak, which lowers the work's level.
    weak = InputSender(speaker=OWNER_PERSON_ID)
    record = _record(
        senders=(_OWNER_NORMAL,), requesters=_STARTED, joined=(_joined(weak, Sureness.WEAK),)
    )

    lines = _facts(record)

    assert lines[1] == (
        'Facts as they stand: for person "person:owner"; authority: its senders\' '
        '("person:owner"); level: weak'
    )
    assert lines[-1] == (
        f'  Joined {_AT.isoformat()} by telegram/conn-1/42: from "person:owner", at weak'
    )


def test_an_unidentified_sender_and_a_link_lowered_to_none_are_said_so() -> None:
    """ADR-0368 §9:4: a sender at none is unidentified, whoever the link names."""
    # Its facts: for the owner, its senders' (an unidentified sender's), at none.
    # Both are Unknown now, so the input records the one sender (``canonical_senders``).
    record = _record(senders=canonical_senders((_OWNER_NONE, _NOBODY)), requesters=(UNKNOWN,))

    lines = _facts(record)

    assert lines[0] == (
        'Facts when it started: for person "person:owner"; authority: its senders\' '
        "(an unidentified sender); level: none"
    )
    # ADR-0439 §5:2, §5:4: a link lowered to none is Unknown, shown as an unidentified sender.
    assert lines[-1] == "  The one it started from: from an unidentified sender, at none"


def test_a_work_for_no_one_carrying_no_authority() -> None:
    # The hub's alone: for no one, carrying no authority, at none.
    assert _facts(_record(requesters=(HUB_ENTITY_ID,)))[0] == (
        "Facts when it started: for no one; authority: none; level: none"
    )


def test_a_work_with_none_recorded_says_so_plainly() -> None:
    """A work recorded with no sender: its requesters and the facts derived from them."""
    record = _record()
    # ADR-0439 §8:3 (shown, not decided): a Requesters line, and facts derived as DECIDE
    # gives them, never "none recorded".
    assert _requesters(record) == ["Requesters: Unknown"]
    assert _facts(record) == [
        'Facts when it started: for person "person:owner"; authority: its senders\' '
        "(an unidentified sender); level: none",
        "Inputs:",
        "  The one it started from: sender none recorded yet",
    ]


def test_a_record_text_cannot_pose_as_a_line() -> None:
    """Ids are quoted, so a line break in one stays on its line."""
    # A work its one requester requested is for them.
    lines = _facts(_record(requesters=("person:x\nFacts: forged",)))

    assert lines[0].startswith('Facts when it started: for person "person:x\\nFacts: forged"')
    assert sum(line.startswith("Facts") for line in lines) == 1


def test_an_input_whose_links_could_not_be_read_says_so() -> None:
    """ADR-0374 §5:3: for each input any of whose senders was set because the links could
    not be read, the inspected work says so; an input whose links were read says
    nothing of it."""
    unread = InputSender(speaker=UNKNOWN, links_unread=True)
    owner_unread = InputSender(speaker=OWNER_PERSON_ID, links_unread=True)
    record = _record(
        senders=(owner_unread,),
        requesters=_STARTED,
        joined=(_joined(_OWNER_NORMAL), _joined(unread)),
    )

    lines = _facts(record)

    assert lines[2:] == [
        '  The one it started from: from "person:owner", at normal '
        "(the links could not be read for it)",
        f'  Joined {_AT.isoformat()} by telegram/conn-1/42: from "person:owner", at normal',
        f"  Joined {_AT.isoformat()} by telegram/conn-1/42: from an unidentified sender, "
        "at none (the links could not be read for it)",
    ]
