"""ADR-0383 §9:3's shared obligation, in the shape every bound store's suite reuses.

**The obligation.** For every read member of a Protocol ADR-0383 §7:1 names, the answer
of the store bound to a sight equals the answer of the same store holding only the
records that sight sees, totals, pages and "not found" included (§7:2, §8:1, §8:2). A
store that leaks fails it.

**How a suite proves it.** Build two stores of one implementation, both empty, and
write the same history into each through the unbound store: the same records, in the
same order, by the same doors. Then delete from the second every record the sight does
not see, by the one predicate: :meth:`~ai_assistant.core.types.Sight.sees` over a stamped
record's score, and, for a record with no stamp, ADR-0442 §9's holdings
(:meth:`~ai_assistant.core.types.Sight.holds_conversation`,
:meth:`~ai_assistant.core.types.Sight.holds_person`). The second is then *the same store
holding only what the sight sees*, down to every store-wide figure that counts writes
(§8:5): a number, a revision or a key issued is never issued again, so the records it
keeps carry exactly the values they carry in the first. Bind the first to the sight and
ask both every call in a battery covering each read member:
:func:`assert_answers_alike` compares the outcomes, a raised error by its class.

From ADR-0420's PI-a every sight sees by stamps (ADR-0420 §6:7, ADR-0442 §10:1), and a
store bound to a sight withholds whatever mode it was built in (ADR-0420 §6:10). From
PI-b3a the sights read beside them a work's sight that carries a ``covers`` bound and the
sight ``Sight.of_unminted_work`` makes with one (ADR-0455 §3:4, ADR-0442 §10:2): a store
decides that bound by :meth:`~ai_assistant.core.types.Sight.sees` as every other, and
never reads it for a record with no stamp (ADR-0442 §9:1).

Each conformance suite owns its history and its battery; this module owns the
comparison and the sights every suite proves, so the seven bound stores are held to one
set (B6 the memory store; B7 the other five and the memory writer).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from ai_assistant.core.errors import AssistantError
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    InputSender,
    RecordHome,
    Sight,
    Viewers,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

#: The activation whose work's sights are proved: a suite's history records this
#: activation's own records (its episode, its effects, the approvals it asked), so the
#: §7:4 half of the obligation is reached.
OWN_ACTIVATION: Final = "own"

#: An entity a work's requester or sender may be identified as (ADR-0420 §6:7, §6:8).
AN_ENTITY: Final = "entity:a-provider"

_OWNER = InputSender(speaker=OWNER_PERSON_ID)
_UNIDENTIFIED = InputSender(speaker=UNKNOWN)
_THE_ENTITY = InputSender(speaker=AN_ENTITY)
#: An owner's default chat with providers: its ``covers`` bound's privacy (ADR-0449 §4:1).
_THE_OWNER_AND_THE_ENTITY = Viewers.named((OWNER_PERSON_ID, AN_ENTITY))


#: The sights every bound store's suite proves its obligation under, by name. Each is
#: made by a ``core`` constructor from recorded requesters and senders, as ADR-0383 §6:10
#: has every sight made, and together they reach every bound kind a sight is made of
#: from PI-a: ``person``, ``entity`` and ``anyone`` (ADR-0420 §6:8, ADR-0442 §3:2), and
#: the ``covers`` bound ADR-0455 §3:1 and §3:2 make (§3:4).
SIGHTS: Final[dict[str, Sight]] = {
    # The owner's message: what the owner may see (ADR-0420 §6:7).
    "owners-work": Sight.of_work(
        (OWNER_PERSON_ID,), (_OWNER,), activation=OWN_ACTIVATION, privacy=None, ask_answered=False
    ),
    # An unidentified sender's: what anyone may see, and its own records (§14's row A1).
    "unidentified-senders-work": Sight.of_work(
        (UNKNOWN,), (_UNIDENTIFIED,), activation=OWN_ACTIVATION, privacy=None, ask_answered=False
    ),
    # A work with no sender whose requesters are Unknown, an event's: an anyone bound
    # alone (§14's row A2).
    "unknowns-work-with-no-sender": Sight.of_work(
        (UNKNOWN,), (), activation=OWN_ACTIVATION, privacy=None, ask_answered=False
    ),
    # An entity's message: what anyone may see or names that entity (§14's row A3).
    "entitys-work": Sight.of_work(
        (AN_ENTITY,), (_THE_ENTITY,), activation=OWN_ACTIVATION, privacy=None, ask_answered=False
    ),
    # A producer for an episode that records no requesters: an anyone bound alone (§8:2).
    "producer-with-no-facts": Sight.of_producer(None, ()),
    # A run tending the shared things, and one tending the owner's domain: the owner's
    # person bound alone (ADR-0442 §8:3, §14's row A6).
    "run-over-the-shared-things": Sight.of_run(RecordHome.shared()),
    "run-over-the-owners-domain": Sight.of_run(RecordHome.owners()),
    # The owner's message joined by an unidentified sender's: both bounds, met (§6:6).
    "owners-work-with-an-unidentified-sender": Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER, _UNIDENTIFIED),
        activation=OWN_ACTIVATION,
        privacy=None,
        ask_answered=False,
    ),
    # The owner's message in a default chat with providers, before the ask answers: the
    # owner's bound and a ``covers`` bound of the owner and the providers (ADR-0455 §3:2).
    "owners-work-in-a-default-chat": Sight.of_work(
        (OWNER_PERSON_ID,),
        (_OWNER,),
        activation=OWN_ACTIVATION,
        privacy=_THE_OWNER_AND_THE_ENTITY,
        ask_answered=False,
    ),
    # The same, where the work's activation's identifier was not minted: the producer's
    # reader, nothing its own, and the same ``covers`` bound (ADR-0455 §3:1).
    "unminted-owners-work-in-a-default-chat": Sight.of_unminted_work(
        (OWNER_PERSON_ID,), (_OWNER,), privacy=_THE_OWNER_AND_THE_ENTITY, ask_answered=False
    ),
}


@dataclass(frozen=True)
class ReadCall[S]:
    """One call of a read member, made the same way on both stores.

    Attributes:
        name: What the call is, for the failure message: the member and its arguments.
        call: Makes the call on the store it is given and returns the answer.
    """

    name: str
    call: Callable[[S], Awaitable[object]]


async def _outcome[S](call: ReadCall[S], store: S) -> tuple[str, object]:
    """The call's answer, or the class of the error it raised (§8:2's "same outcome")."""
    try:
        return ("returned", await call.call(store))
    except (AssistantError, ValueError) as exc:
        return ("raised", type(exc))


async def assert_answers_alike[S](bound: S, holding_only: S, calls: Sequence[ReadCall[S]]) -> None:
    """Assert that every call answers alike on the two stores (ADR-0383 §9:3).

    Args:
        bound: The store bound to the sight, withholding.
        holding_only: The same store holding only the records the sight sees.
        calls: The battery: every read member, with the arguments that reach its
            totals, its pages, its order and "not found".
    """
    for call in calls:
        assert await _outcome(call, bound) == await _outcome(call, holding_only), (
            f"{call.name}: the bound store answered otherwise than the store holding "
            "only what its sight sees"
        )
