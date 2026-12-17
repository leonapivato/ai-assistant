"""A work's sight, as admission makes it, for the cases that read through one (ADR-0383 §6).

A case that drives a stage or a reader without the engine reads by the sight the engine's
admission would have made for its work: :func:`admitted` admits a hub chat message from
the senders named, as the chat's reader's input is admitted (``admit_channel``), so the
sight is made where §9:2 says it is, and never by the case.
"""

from __future__ import annotations

import contextlib
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ChannelInput,
    InputSender,
    NewConversation,
    RecordHome,
    Say,
    SightBound,
    SightBoundKind,
    Sureness,
    TextChannelPayload,
    Viewers,
    WholeTextReply,
    converted_score,
    home_say,
    home_score,
    with_hubs_stamp,
)
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    admit_channel,
)
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing.memory import FakeMemoryStore
from ai_assistant.testing.parties import OWNER_READ

if TYPE_CHECKING:
    from collections.abc import Iterator

    from ai_assistant.core.protocols import (
        ConversationStore,
        MemoryStore,
        PersonModelStore,
        PlanStore,
        StoryStore,
    )
    from ai_assistant.core.types import Score, Sight, ToolCall
    from ai_assistant.orchestration.activation_state import ActivationState

#: The activation a case's work is admitted as.
WORK_ID: Final = "60f3c223-6a54-4b06-aab8-4fc397c3d43b"

#: The owner, by a link lowered to weak (§6's first row, lowered).
OWNER_WEAK: Final = ReadSender.of(OWNER_PERSON_ID, Sureness.WEAK)

#: A sender no link identifies (§6's second row).
UNIDENTIFIED: Final = InputSender(speaker=UNKNOWN)


def read_sender(sender: InputSender | ReadSender) -> ReadSender:
    """``sender`` as its reader finds it: a bare person at normal, anyone else Unknown.

    A sender holds no sureness (ADR-0418 §5:6); one given as its reader found it keeps its
    link's.
    """
    if isinstance(sender, ReadSender):
        return sender
    return ReadSender.of(sender.person, Sureness.NORMAL, links_unread=sender.links_unread)


#: The starting privacy of the owner's default hub chat while the common providers' group
#: holds no member, every fixture's: the owner alone (ADR-0420 §8:5, ADR-0455 §8). From
#: PI-b3b a work's ``covers`` bound is made from it (ADR-0449 §4:1), so a case's work starts
#: there as a hub chat conversation does, not at anyone.
OWNERS_DEFAULT_CHAT: Final = Viewers.named([OWNER_PERSON_ID])


def admitted(
    *senders: InputSender | ReadSender,
    at: datetime,
    activation_id: str = WORK_ID,
    starting_privacy: Viewers = OWNERS_DEFAULT_CHAT,
) -> ActivationState:
    """A hub chat message from ``senders``, admitted as the chat's reader's input is.

    At the owner's default hub chat's starting privacy (:data:`OWNERS_DEFAULT_CHAT`), or
    ``starting_privacy``.
    """
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello")),
        WholeTextReply(),
        clock=lambda: at,
        id_factory=lambda: activation_id,
        senders=tuple(read_sender(one) for one in senders),
        starting_privacy=starting_privacy,
    )


def sight_of(
    *senders: InputSender | ReadSender, at: datetime, activation_id: str = WORK_ID
) -> Sight:
    """The sight admission makes for a work whose input ``senders`` sent; the owner's by
    default, at normal."""
    sight = admitted(*(senders or (OWNER_READ,)), at=at, activation_id=activation_id).sight
    assert sight is not None
    return sight


@contextlib.contextmanager
def in_a_work(
    *senders: InputSender | ReadSender, at: datetime, activation_id: str = WORK_ID
) -> Iterator[ActivationState]:
    """Run inside a work admitted from ``senders`` (the owner by default), as a stage a
    call reaches runs inside its work, which its sight is read from (ADR-0383 §7:7)."""
    state = admitted(*(senders or (OWNER_READ,)), at=at, activation_id=activation_id)
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        yield state
    finally:
        CURRENT_ACTIVATION.reset(token)


def by_whom(sight: Sight) -> tuple[SightBound, ...]:
    """``sight``'s bounds by requester and by sender, in order: every bound but its
    ``covers`` bound, which from PI-b3b a work's sight carries beside them, made from its
    cut's privacy (ADR-0449 §4:1, ADR-0455 §4) and read by :func:`covers_of`."""
    return tuple(one for one in sight.bounds if one.kind is not SightBoundKind.COVERS)


def covers_of(sight: Sight) -> tuple[Viewers, ...]:
    """The privacy each ``covers`` bound of ``sight`` holds: one for a work's sight before
    understanding's ask answers (ADR-0449 §4:1), none after it or for any other sight."""
    return tuple(
        one.viewers
        for one in sight.bounds
        if one.kind is SightBoundKind.COVERS and one.viewers is not None
    )


def holder(
    *,
    memory: MemoryStore | None = None,
    stories: StoryStore | None = None,
    people: PersonModelStore | None = None,
    conversations: ConversationStore | None = None,
    plans: PlanStore | None = None,
) -> BoundStores:
    """The holder that binds stores for a pass (ADR-0383 §9:1), over the stores named; a
    fresh fake memory store where none is."""
    return BoundStores(
        memory=FakeMemoryStore() if memory is None else memory,
        stories=stories,
        people=people,
        conversations=conversations,
        plans=plans,
    )


#: The sight admission makes for the owner's work at normal: a case that drives a stage
#: for the owner, where the sight's facts are not what it tests, reads by it.
SIGHT: Final = sight_of(at=datetime(2026, 1, 1, tzinfo=UTC))


def a_works_scoring(_call: ToolCall, home: RecordHome, at: datetime) -> Score:
    """The scoring a work hands acting, for a case that drives a round with no work running.

    Acting claims an effect record only under the scoring its round is handed (ADR-0417
    §6's plans row, ADR-0431 §2:2); the engine hands the running work's
    (``_running_scores`` in ``orchestration/phase_path.py``). A case whose subject is not
    that score hands this one in its place: the score of a work whose say is ``home``'s
    people's lowering nothing, a stranger's at none for the shared things, at the home's
    reach, with the hub's stamp, so the record derives the home it was claimed in.
    """
    placement = home_score(home, at=at)
    if home == RecordHome.shared():
        return with_hubs_stamp(converted_score(Say.a_stranger(), Sureness.NONE, placement))
    return with_hubs_stamp(converted_score(home_say(home), LOWERS_NOTHING, placement))
