"""Which kind a call is sorted into, by the code beside its tool's declaration.

ADR-0418 §4:5 to §4:8, as ADR-0423 §3 amends them. A call is sorted into exactly one of
the kinds its declaration names (``ToolDefinition.kinds``), from the call's parameters and
the facts §4:8 names, and from nothing a model wrote beside them. **No tool has a
catch-all kind** (ADR-0423 §3:1): a call the sorting cannot read, or whose sorting gives a
kind its declaration does not name, is a **broken call** (§3:2, §3:3), which comes back not
done as a call its tool's own checks stop comes back (ADR-0364 §6:2), before any table is
read or any ruling sought, and never runs. A declaration that names no kind sorts its
calls into none, and nobody may make them (ADR-0418 §4:3); ``request_approval``, the one
declaration that names none, is never checked on its own kinds (§4:2).

Each sorting is beside its tool's declaration: ``remember_fact``'s in
:mod:`~ai_assistant.orchestration.remembering` (§4:6), ``spawn_task``'s in
:mod:`~ai_assistant.orchestration.task_scheduler` (§4:7) and ``send_text``'s in
:mod:`~ai_assistant.orchestration.message_tools` (§4:8). A one-kind tool's call is
sorted into its one kind, :data:`~ai_assistant.core.types.SOLE_KIND` (ADR-0423 §3:4).
:func:`sorted_kind` is the one place each is read from.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Final

from ai_assistant.core.types import SOLE_KIND, CallKind, PeopleSet
from ai_assistant.orchestration.message_tools import TEXT_CAPABILITY, text_kind
from ai_assistant.orchestration.remembering import REMEMBER_CAPABILITY, remember_kind
from ai_assistant.orchestration.task_scheduler import SPAWN_CAPABILITY, spawn_kind

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ai_assistant.core.types import FrozenJson, ToolDefinition

__all__ = [
    "BROKEN",
    "BROKEN_CALL",
    "Broken",
    "TextTarget",
    "sorted_kind",
]

#: Why a broken call comes back not done (ADR-0423 §3:2), in code-owned words naming no
#: kind and no row (ADR-0367 §3:7): what the model is told, as a failed call's reason is.
BROKEN_CALL: Final = (
    "the call's target or arguments could not be read to sort it, so it ran nothing"
)

#: Who the household is while the groups work has not said otherwise: the owner alone
#: (ADR-0418 §4's note, ADR-0415 §3's note).
_HOUSEHOLD: Final = PeopleSet.owner()


class Broken(Enum):
    """A call the sorting beside its declaration cannot sort (ADR-0423 §3:2, §3:3)."""

    BROKEN = "broken"


#: The one value of :class:`Broken`.
BROKEN: Final = Broken.BROKEN


@dataclass(frozen=True, slots=True)
class TextTarget:
    """The facts a ``send_text`` call's target place is sorted by (ADR-0418 §4:8).

    Attributes:
        reply: Whether the place is one a reply goes into (ADR-0397 §6:3, §6:6, ADR-0407
            §8:5).
        own_requester: Whether it is the own place of a person among the activation's
            requesters (ADR-0411 §2:3).
        audience: Its audience as the hub looks it up (ADR-0393 §3:2), or ``None`` where
            it could not be looked up.
    """

    reply: bool
    own_requester: bool
    audience: PeopleSet | None


def _name(
    capability: str,
    names: tuple[str, ...],
    parameters: Mapping[str, FrozenJson],
    text: TextTarget | None,
) -> str | None:
    """The name the sorting beside the declaration gives, or ``None`` where it cannot sort."""
    if capability == TEXT_CAPABILITY:
        if text is None:
            return None
        return text_kind(
            reply=text.reply,
            own_requester=text.own_requester,
            audience=text.audience,
            household=_HOUSEHOLD,
        )
    if capability == REMEMBER_CAPABILITY:
        return remember_kind(parameters)
    if capability == SPAWN_CAPABILITY:
        return spawn_kind(parameters)
    if names == (SOLE_KIND,):
        return SOLE_KIND
    # A tool with several kinds and no sorting beside it: none is read (ADR-0418 §4's
    # note, "a tool someone adds with several kinds needs a seam").
    return None


def sorted_kind(
    tool: ToolDefinition,
    parameters: Mapping[str, FrozenJson],
    *,
    text: TextTarget | None = None,
) -> CallKind | Broken | None:
    """The kind a call of ``tool`` is sorted into (ADR-0418 §4:5, ADR-0423 §3:2, §3:3).

    Args:
        tool: The declaration the call was selected under.
        parameters: The call's arguments.
        text: For a ``send_text`` call, the facts its target place is sorted by; ``None``
            where its target could not be read, or for any other call.

    Returns:
        The kind; :data:`BROKEN` for a call the sorting cannot read, or sorts into a kind
        the declaration does not name; or ``None`` where the declaration names no kind.
    """
    names = tool.kinds
    if names is None:
        return None
    capability = str(tool.capability)
    name = _name(capability, tuple(names), parameters, text)
    if name is None or name not in names:
        return BROKEN
    return CallKind(capability=capability, name=name)
