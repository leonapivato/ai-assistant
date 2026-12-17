"""Shared material for the suites that drive ADR-0300 §6's story links."""

from __future__ import annotations

import contextlib
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final, NoReturn

from sight_support import OWNERS_DEFAULT_CHAT

from ai_assistant.core.channel_validation import declared_input
from ai_assistant.core.episode_encoding import episode_content
from ai_assistant.core.errors import StoryStoreError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    UNKNOWN,
    ChannelContext,
    ChannelIdentity,
    ChannelInput,
    EpisodeProcessingRecord,
    EpisodicMemory,
    MemorySource,
    MemoryWrite,
    MemoryWriteMode,
    NewConversation,
    PeopleSet,
    Placement,
    PlacementSetter,
    ProcessingReason,
    ProcessingStatus,
    Provenance,
    RecordedChannelTrigger,
    RecordedTextInput,
    RecordHome,
    StoryMember,
    StoryMemberKind,
    Sureness,
    TextChannelPayload,
    UnderstandingOmission,
    Viewers,
    WholeTextReply,
    said_score,
)
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    admit_channel,
)
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing import FakeMemoryStore, FakeStoryStore
from ai_assistant.testing.activation import ended_pass
from ai_assistant.testing.parties import OWNER_SENDER
from ai_assistant.testing.scores import OWNERS_SAY, message_score, with_its_parts

if TYPE_CHECKING:
    from collections.abc import Iterator

    from ai_assistant.core.types import ActivationUnderstanding, InputSender, MemoryRecord
    from ai_assistant.orchestration.activation_state import ActivationState

AT: Final = datetime(2026, 10, 8, 12, 0, tzinfo=UTC)
CONVERSATION: Final = ChannelIdentity(channel_type="conversation", instance_id="c-1")
EVENTS: Final = ChannelIdentity(channel_type="informational_event", instance_id="parks")

#: The reach that keeps a record for the owner alone (ADR-0217 §1).
OWNER_ONLY: Final = Placement(reach=PeopleSet.owner(), set_by=PlacementSetter.DERIVED, set_at=AT)


#: The activation of the work :func:`work_of` and :func:`owners_work` run.
WORK_ACTIVATION: Final = "60f3c223-6a54-4b06-aab8-4fc397c3d43b"


@contextlib.contextmanager
def work_of(
    *senders: InputSender | ReadSender, starting_privacy: Viewers = OWNERS_DEFAULT_CHAT
) -> Iterator[ActivationState]:
    """A work runs here: a hub chat message from ``senders``, admitted as the chat's reader
    admits one, so it carries the sight its facts and senders give (ADR-0383 §6:4), at the
    owner's default hub chat's starting privacy, or ``starting_privacy``.

    A sender given as its reader found it carries its link's sureness; one given bare is
    read at normal where it is a person, and as Unknown otherwise (ADR-0418 §5:6).

    Every pass the phases run, and every call acting runs for one, runs inside its work,
    and a story read reads by that work's sight (ADR-0383 §7:7); a suite driving a stage
    on its own enters one so.
    """
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: WORK_ACTIVATION,
        senders=tuple(_read(one) for one in senders),
        starting_privacy=starting_privacy,
    )
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        yield state
    finally:
        CURRENT_ACTIVATION.reset(token)


def _read(sender: InputSender | ReadSender) -> ReadSender:
    """``sender`` as its reader finds it: a bare person at normal, anyone else Unknown."""
    if isinstance(sender, ReadSender):
        return sender
    return ReadSender.of(sender.person, Sureness.NORMAL, links_unread=sender.links_unread)


def owners_work() -> contextlib.AbstractContextManager[ActivationState]:
    """A work of the owner's runs here: their hub chat message, from their device."""
    return work_of(OWNER_SENDER)


def activation(activation_id: str) -> StoryMember:
    """An activation as a story member."""
    return StoryMember(kind=StoryMemberKind.ACTIVATION, id=activation_id)


def story(story_id: str) -> StoryMember:
    """A story as a story member."""
    return StoryMember(kind=StoryMemberKind.STORY, id=story_id)


def address(activation_id: str) -> str:
    """The address of an activation's episode (ADR-0283 §2)."""
    return f"activation:{activation_id}"


def episode(  # noqa: PLR0913 — one knob per field a case varies
    activation_id: str,
    *,
    at: datetime = AT,
    text: str = "Plan the camping trip to Riverside.",
    channel: ChannelIdentity = CONVERSATION,
    placement: Placement | None = None,
    understanding: tuple[ActivationUnderstanding, ...] = (),
    open_: bool = False,
) -> EpisodicMemory:
    """One activation's episode at its own address, frozen unless ``open_``.

    An open episode is placed for the owner alone, by derivation, as ADR-0286 places it.
    """
    event = channel.channel_type == "informational_event"
    frozen = not open_
    if placement is None:
        placement = Placement() if frozen else OWNER_ONLY
    record = with_its_parts(
        EpisodicMemory(
            score=message_score(
                home=RecordHome.owners(), placement=placement, say=OWNERS_SAY, level=LOWERS_NOTHING
            ),
            id=address(activation_id),
            content="",
            occurred_at=at,
            outcome="Riverside has space." if frozen else None,
            provenance=Provenance(source=MemorySource.OBSERVED, confidence=0.9, last_updated=at),
            processing_record=EpisodeProcessingRecord(
                activation_id=activation_id,
                requesters=(UNKNOWN,),
                started_at=at,
                ended_at=at if frozen else None,
                trigger=RecordedChannelTrigger(
                    target=channel,
                    channel=channel,
                    payload=RecordedTextInput(text=text),
                    context=ChannelContext(),
                    reply=None if event else WholeTextReply(),
                    parties=declared_input(channel, senders=(OWNER_SENDER,))[0],
                    score=said_score(OWNERS_SAY, LOWERS_NOTHING),
                ),
                status=ProcessingStatus.COMPLETED if frozen else None,
                reason=ProcessingReason.RETURNED if frozen else None,
                understanding=understanding,
                understanding_omitted=(
                    None if understanding or not frozen else UnderstandingOmission.NOT_REACHED
                ),
                stages=ended_pass(at) if frozen else (),
            ),
        )
    )
    return record.model_copy(update={"content": episode_content(record)})


def failing(stories: FakeStoryStore, method: str) -> FakeStoryStore:
    """``stories``, its ``method`` raising ``StoryStoreError`` as an unreadable file would.

    The canonical fake arms no failure and is final, so the one method is replaced on
    the instance; every other call answers as the fake does.
    """

    async def fail(*_args: object, **_kwargs: object) -> NoReturn:
        msg = "the story store could not read or write its file"
        raise StoryStoreError(msg)

    setattr(stories, method, fail)
    return stories


async def memory_of(*records: MemoryRecord, now: datetime = AT) -> FakeMemoryStore:
    """A canonical fake memory store holding ``records``, its clock at ``now``."""
    memory = FakeMemoryStore(now=lambda: now)
    await memory.write_atomic(
        [MemoryWrite(record=record, mode=MemoryWriteMode.INSERT_IF_ABSENT) for record in records]
    )
    return memory
