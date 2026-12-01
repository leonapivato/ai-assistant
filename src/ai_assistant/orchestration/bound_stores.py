"""The holder that binds stores for a pass (ADR-0383 §9:1).

A work's stages are built once by the composition root and reused by every activation,
so no stage can hold a store bound once at construction: the sight is a work's, and a
work is one activation. Each converted stage holds :class:`BoundStores` instead, and asks
it for a store **only for a sight** — the sight its pass carries
(:attr:`~ai_assistant.orchestration.activation_state.ActivationState.sight`), which no
stage makes or changes (§9:2). What comes back is the store's own
:meth:`~ai_assistant.core.protocols.MemoryStore.bound`: whether it withholds or only
counts is the store's construction (§7:10), so the holder reads no setting and takes no
mode.

:data:`Bound` marks a parameter that takes a store the holder gave: a function handed one
per call holds nothing between passes, and the named test of §9:1
(``tests/orchestration/test_no_unbound_store.py``) reads the mark as "bound", where every
other annotation naming one of the store Protocols is a holder of an unbound one.

**Each bind of a reading store is noted** on the running work's state, where the sight is
that work's (ADR-0397 §7:4, as the coordinator's ruling on #3874 reads its reads):
:meth:`~ai_assistant.orchestration.activation_state.ActivationState.read_bound`, with the
store's code, so the count its episode's freeze writes can say how many reads came after a
step of its say. A bind is counted as a read. The writer's bind is no read and is not
noted, nor is a bind made outside any work or for another sight. Nothing wraps a store: the
store given out is the store's own ``bound``, whatever the note does, and a fault in noting
is logged under a fixed event name and changes no read.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.orchestration.activation_state import active_state

if TYPE_CHECKING:
    from ai_assistant.core.protocols import (
        ConversationStore,
        MemoryStore,
        MemoryWriter,
        NotificationStore,
        PersonModelStore,
        PlanStore,
        StoryStore,
    )
    from ai_assistant.core.types import Sight

__all__ = ["READ_STORES", "Bound", "BoundStores"]

_log = structlog.get_logger(__name__)

#: The codes of the stores a work's stages read through the holder, in order, as ADR-0383
#: §11:1's event names each.
READ_STORES: Final[tuple[str, ...]] = (
    "memory",
    "stories",
    "person_model",
    "conversations",
    "plans",
    "notifications",
)

#: A store a stage was handed by :class:`BoundStores` for its pass's sight (§9:1). The
#: type is the store's own Protocol: the mark is for the named test, which reads it.
type Bound[S] = S


class BoundStores:
    """The unbound stores, each given out only bound to a sight (ADR-0383 §7:1, §9:1).

    One per process, built by the composition root over the very stores every other
    reader holds, and handed to each stage converted to read through it. It holds no
    sight and no mode: each call binds anew, so one holder serves every pass at once.
    """

    def __init__(  # noqa: PLR0913 — one keyword per store §7:1 binds, and the writer
        self,
        *,
        memory: MemoryStore,
        stories: StoryStore | None = None,
        people: PersonModelStore | None = None,
        conversations: ConversationStore | None = None,
        plans: PlanStore | None = None,
        writer: MemoryWriter | None = None,
        notifications: NotificationStore | None = None,
    ) -> None:
        """Hold the stores a converted stage reads, and the writer a producer writes by.

        Each but the memory store is optional, for a holder built where that store is
        not wired; asking such a holder for it is a wiring defect, and raises.

        Args:
            memory: The memory store.
            stories: The story store.
            people: The person-model store, where the person model is wired.
            conversations: The conversation store.
            plans: The plan store.
            writer: The memory write path, persisting to ``memory`` (ADR-0028 §4).
            notifications: The notification store, which the reconsideration reads and
                re-rules through (ADR-0384 §3:4, §7:1).
        """
        self._memory = memory
        self._stories = stories
        self._people = people
        self._conversations = conversations
        self._plans = plans
        self._writer = writer
        self._notifications = notifications

    def memory(self, sight: Sight) -> Bound[MemoryStore]:
        """The memory store, bound to ``sight``."""
        _noted(sight, "memory")
        return self._memory.bound(sight)

    @property
    def stories_wired(self) -> bool:
        """Whether a story store is wired to this holder, so :meth:`stories` gives one."""
        return self._stories is not None

    def stories(self, sight: Sight) -> Bound[StoryStore]:
        """The story store, bound to ``sight``.

        Raises:
            RuntimeError: If no story store is wired to this holder.
        """
        store = _wired(self._stories, "story")
        _noted(sight, "stories")
        return store.bound(sight)

    def people(self, sight: Sight) -> Bound[PersonModelStore]:
        """The person-model store, bound to ``sight``.

        Raises:
            RuntimeError: If no person-model store is wired to this holder.
        """
        store = _wired(self._people, "person-model")
        _noted(sight, "person_model")
        return store.bound(sight)

    def conversations(self, sight: Sight) -> Bound[ConversationStore]:
        """The conversation store, bound to ``sight``.

        Raises:
            RuntimeError: If no conversation store is wired to this holder.
        """
        store = _wired(self._conversations, "conversation")
        _noted(sight, "conversations")
        return store.bound(sight)

    def plans(self, sight: Sight) -> Bound[PlanStore]:
        """The plan store, bound to ``sight``.

        Raises:
            RuntimeError: If no plan store is wired to this holder.
        """
        store = _wired(self._plans, "plan")
        _noted(sight, "plans")
        return store.bound(sight)

    def writer(self, sight: Sight) -> Bound[MemoryWriter]:
        """The memory write path, bound to ``sight`` (ADR-0383 §7:1, §7:6).

        Every read it makes for a write, its conflict search and its fetch of a placed
        proposal's memories included, is of the memory store bound to the same sight.

        Raises:
            RuntimeError: If no writer is wired to this holder.
        """
        return _wired(self._writer, "memory writer").bound(sight)

    def notifications(self, sight: Sight) -> Bound[NotificationStore]:
        """The notification store, bound to ``sight`` (ADR-0383 §7:1).

        Raises:
            RuntimeError: If no notification store is wired to this holder.
        """
        store = _wired(self._notifications, "notification")
        _noted(sight, "notifications")
        return store.bound(sight)


def _noted(sight: Sight, store: str) -> None:
    """Note a bind of ``store`` on the running work's state, where ``sight`` is its own.

    A bind outside any work, or for a sight that is not the running work's, notes
    nothing. A fault is logged under a fixed event name and never reaches the read.
    """
    try:
        state = active_state()
        if state is None or state.activation_id is None:
            return
        if sight.activation is None or str(sight.activation) != state.activation_id:
            return
        state.read_bound(store)
    except Exception:  # a count is kept beside the read, never in its place
        _log.warning("bound_read_unnoted", stage="reading", reason="defect")


def _wired[S](store: S | None, name: str) -> S:
    """``store``, where one is wired; a stage asking for one that is not is a defect."""
    if store is None:
        msg = f"no {name} store is wired to the holder that binds stores for a pass"
        raise RuntimeError(msg)
    return store
