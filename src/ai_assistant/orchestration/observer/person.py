"""What the observer reads and writes of the person model (ADR-0338 §9, ADR-0342 §5:6).

The observer holds the person-model store by injection (§9:8), beside what ADR-0329
§15:1 names, and only where the composition root wires one: where
``Settings.person_model`` is off, it holds none, and nothing here runs (§11:2).

**Whose episode it is** (§2:5) is read from the leaving episode's three facts as they
stand, by the rule understanding's and planning's person block reads an activation's by
(ADR-0368 §9:5, :func:`~ai_assistant.orchestration.work_facts.persons_work`), never from
its content nor from the channel type it came by; an episode from before the facts were
recorded carries those its upgrade gave it. An episode that is no person's is given no
fields, and nothing is written to the person model for it.

**What both steps are given** (§7:4, §9:1): that person's five fields and nothing else of
the person model, each as the person set it or as not set (§3:9), rendered by code into
the step's data as quoted source data, never into its instruction (§7:6, ADR-0334).

**What it writes** (§9:7): only suggestions and style marks, each one call of the store,
which refuses what the contract says is unchanged — a value the profile already holds,
an equal suggestion pending or dismissed, a memory already pinned, marked or whose mark
was removed — so the observer never decides those itself. It writes no field, no pin and
no change-log entry.

**Whose sight** (ADR-0383 §6:7, §7:7). The fields are read through the person-model store
bound to the sight the observer reads the leaving episode by. The pin pass reads and writes
through stores bound to a sight too, and holds none unbound (ADR-0388 §4:2): the run's
pass, at the start of each observer run, is an ADR-0384 run, one for each person domain,
by :meth:`~ai_assistant.core.types.Sight.of_run` for that domain (§4:1), and is never run
for the hub's shared things (§4:3); the pass before a retiring write is part of the
episode's run, and reads and writes by that episode's sight (§4:4). The observer builds a
:class:`PinConfirmations` for each such sight, over the person-model store, the memory
store and the writer its holder binds to it. The run's pass changes nothing of another
domain than the one it tends (ADR-0384 §4:2, §5:2): a pin of another person is passed over
unread, where the bound store gives one back, as in the counting build.

**The pin pass** (§9:6) adds a ``pinned`` support (§4:4) for every pin a person made on
their own profile, removed since or not, whose memory the memory store holds, and which
no support of that memory points at yet. A pin is held keyed by its person, whose domain
is its home (ADR-0383 §5:2), and a support naming it is an evidence pointer into another
store file, so none is added to a memory of another home than the pin's person's domain
(§4:7): it is logged as not written, under a code-owned reason, and the next is tried.
Each pin's memory is read through the history read, whatever its status, and the support
is added to the memory that read returned, conditionally on the revision it returned
(ADR-0342 §5:4, §5:6), by the write stage's operation member, one add support each
(ADR-0328 §11:3). It makes no model call and
counts toward no budget (ADR-0329 §16:9). A write that fails is left for the next run,
which tries it again: the pass is a query over what the two stores hold, never a queue.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import structlog

from ai_assistant.core.errors import MemoryStoreError, PersonModelStoreError
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    MemoryChange,
    MemoryOperation,
    MemoryOperationKind,
    MemorySupport,
    MemoryWriterName,
    PinPart,
    ProfileField,
    ReadingCertainty,
    RecordHome,
    Say,
    SupportDirection,
    SupportOrigin,
    said_folded,
)
from ai_assistant.orchestration.work_facts import held_senders, persons_work

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from ai_assistant.core.protocols import MemoryStore, PersonModelStore
    from ai_assistant.core.types import EpisodicMemory, FrozenJson, Memory, Pin, Profile
    from ai_assistant.orchestration.bound_stores import Bound
    from ai_assistant.orchestration.writes import MemoryWriteStage

__all__ = ["PIN_NOTE", "PersonFields", "PinConfirmations", "person_of", "pinned_support"]

_log = structlog.get_logger(__name__)

#: Why a pin's support was added, on the support and its add support: code-owned words.
PIN_NOTE: Final = "the user pinned this memory on their own profile, confirming its wording"


@dataclass(frozen=True, slots=True)
class PersonFields:
    """The five fields of a leaving episode's person, as the store read them (§7:4).

    Attributes:
        person_id: Whose.
        profile: Their five fields, each set or not.
    """

    person_id: str
    profile: Profile

    def rendered(self) -> dict[str, FrozenJson]:
        """The fields as both steps are shown them: each value, or ``None`` where not set.

        An empty field is shown as not set, never as a default presented as the person's
        own (§3:9): an empty assistant's name is ``None`` here, not ``Aether``.
        """
        return {one.value: self.profile.value(one) for one in ProfileField}


async def person_of(store: Bound[PersonModelStore], episode: EpisodicMemory) -> PersonFields | None:
    """The fields of the person ``episode`` is for, or ``None`` where it is no person's.

    Args:
        store: The person-model store, bound to the sight the observer reads the
            episode by (ADR-0383 §6:7, §7:7).
        episode: The leaving episode, as stored.

    Returns:
        The person's fields; ``None`` where the episode's facts make it no person's
        (§2:5), or the store holds no such person.

    Raises:
        PersonModelStoreError: If the store cannot be read: the attempt fails and is
            retried, so no step decides without the fields it is owed (§9:3).
    """
    processing = episode.processing_record
    person_id = (
        None
        if processing is None
        else persons_work(processing.facts_now, held_senders(processing.trigger, processing.joined))
    )
    if person_id is None:
        return None
    model = await store.read(person_id)
    if model is None:
        return None
    return PersonFields(person_id=person_id, profile=model.profile)


def pinned_support(pin: Pin, *, at: datetime) -> MemorySupport:
    """The support a pin earns its memory (ADR-0338 §4:3-§4:4).

    ``for``, backing the memory as worded and ``sure``; its ``when`` the instant the pin
    was made, with no about-when and no source details; added by the observer (§4:6).

    Args:
        pin: The pin, as the person-model store holds it.
        at: When the support is added.

    Returns:
        The support.
    """
    return MemorySupport(
        points_at=PinPart(pin=pin.id),
        origin=SupportOrigin.PINNED,
        direction=SupportDirection.FOR,
        note=PIN_NOTE,
        backs_as_worded=True,
        how_sure=ReadingCertainty.SURE,
        when=pin.pinned_at,
        added_at=at,
        added_by=MemoryWriterName.OBSERVER,
    )


def _own(pin: Pin) -> bool:
    """Whether the person made the pin on their own profile (§4:3): it confirms."""
    return pin.act.by == pin.person_id


class PinConfirmations:
    """The pin pass (§9:6), and the retirement guard's run of it (§9:9), by one sight.

    Built for each sight it reads by, over the stores the observer's holder binds to it
    (ADR-0388 §4:2): a run's, for the pass at the start of an observer run, tending one
    person domain (§4:1); or an episode's, for the pass before a retiring write, which is
    part of that episode's run (§4:4) and tends no domain of its own.
    """

    def __init__(
        self,
        *,
        people: Bound[PersonModelStore],
        memory: Bound[MemoryStore],
        writes: MemoryWriteStage,
        now: Callable[[], datetime],
        tends: RecordHome | None = None,
    ) -> None:
        """Wire the pass.

        Args:
            people: The person-model store the pins are read from, bound to the pass's
                sight.
            memory: The memory store each pin's memory is read from, through the
                history read, bound to the same sight.
            writes: The write stage every support is added through (ADR-0329 §12:1), over
                the writer bound to the same sight.
            now: The clock each support and operation is stamped from.
            tends: The person domain a run's pass tends (ADR-0388 §4:1): a pin of another
                person is passed over, read for nothing (ADR-0384 §4:2, §5:2). ``None``
                for the pass before a retiring write, which reads what its episode's
                sight sees (§4:4).
        """
        self._people = people
        self._memory = memory
        self._writes = writes
        self._now = now
        self._tends = tends

    async def confirm(self, *, strict: bool = False) -> dict[str, int]:
        """Add the ``pinned`` support every own pin lacks (§9:6, §9:9).

        Every pin is read from the store's export, which carries every pin the bound
        store holds, removed ones included (§10:5), so the store holds each pin the pass
        adds a support for when it reads it (§4:5). A memory's pins are added in the order
        made, each conditionally on the revision the history read last returned for it.

        Args:
            strict: Whether a support that cannot be written fails the call, as it must
                before a write that may retire a memory (§9:9): that write is then not
                made, and its attempt is retried. The run's own pass is not strict: a
                write that fails there is left for the next run (§9:6).

        Returns:
            How many supports were added, by memory.

        Raises:
            PersonModelStoreError: If the pins cannot be read.
            MemoryStoreError: If the history read fails, or, where ``strict``, a support
                cannot be written.
        """
        export = await self._people.export()
        pins = [pin for pin in export.pins if _own(pin) and self._tended(pin)]
        if not pins:
            return {}
        held = await self._memory.get_history(list(dict.fromkeys(pin.memory_id for pin in pins)))
        added: dict[str, int] = {}
        for memory_id, current in held.items():
            mine = [pin for pin in pins if pin.memory_id == memory_id]
            count = await self._confirmed(current, mine, strict=strict)
            if count:
                added[memory_id] = count
        return added

    def _tended(self, pin: Pin) -> bool:
        """Whether ``pin`` is of the domain the pass tends, where it tends one (§4:1)."""
        return self._tends is None or RecordHome.person(pin.person_id) == self._tends

    async def _confirmed(self, held: Memory, pins: list[Pin], *, strict: bool) -> int:
        """Add each of ``pins``' missing supports to one memory; how many were added.

        ``held`` is the memory as the history read returned it, whatever its status; after
        each support lands it is read again the same way, so the next is added on the
        revision the store then holds (ADR-0342 §5:6).
        """
        added = 0
        current: Memory | None = held
        for pin in pins:
            part = PinPart(pin=pin.id)
            if current is None:
                return added  # forgotten since: a pin on it is shown nowhere (§4:10)
            if current.support_at(part) is not None:
                continue
            if current.home != RecordHome.person(pin.person_id):
                # ADR-0383 §4:7: a support naming a pin of another home is an evidence
                # pointer across two homes, refused with nothing written; never retried
                # into being, since neither home ever changes (§4:6).
                _log.info("observer_pins", stage="pin", result="not_written", reason="another_home")
                continue
            now = self._now()
            # ADR-0395 §3:5: the write folds the pin's say and level into the memory's; a
            # pin carries none yet, and counts at §3's last row, the owner's say,
            # lowering nothing, until the person model's records carry their own.
            say, level = said_folded(current, Say.owner(), LOWERS_NOTHING)
            change = MemoryChange(
                memory=current.model_copy(update={"say": say, "level": level}),
                operation=MemoryOperation(
                    kind=MemoryOperationKind.ADD_SUPPORT,
                    cites=part,
                    note=PIN_NOTE,
                    at=now,
                    by=MemoryWriterName.OBSERVER,
                ),
                support=pinned_support(pin, at=now),
            )
            try:
                await self._writes.apply(change)
            except MemoryStoreError as exc:
                if strict:
                    raise
                # §9:6: tried again on the next run. Logged with a code-owned reason only
                # (ADR-0329 §15:7): never the memory, the pin or the wording.
                _log.info("observer_pins", stage="pin", result="not_written", reason=_named(exc))
                return added
            added += 1
            current = (await self._memory.get_history([held.id])).get(held.id)
        return added

    async def run_pass(self) -> int:
        """The run's pin pass, before its episodes (§9:6): how many supports it added.

        A store that cannot be read leaves every pin for the next run.
        """
        try:
            added = await self.confirm()
        except (PersonModelStoreError, MemoryStoreError) as exc:
            _log.info("observer_pins", stage="pass", result="not_read", reason=_named(exc))
            return 0
        total = sum(added.values())
        if total:
            _log.info("observer_pins", stage="pass", result="added", supports=total)
        return total


def _named(exc: Exception) -> str:
    """A failure's code-owned name: its class, never its message (ADR-0329 §15:7)."""
    return type(exc).__name__
