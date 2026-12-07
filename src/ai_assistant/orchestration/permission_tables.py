"""The owner's permission tables: the listing and the four row commands (ADR-0418 §9).

``AssistantEngine``'s five members for rows, in place of ADR-0376's four for lines
(§9:1), answered here over the table store
(:class:`~ai_assistant.core.protocols.PermissionTableStore`), the tools the running hub
declares and the identity store, so the engine and the canonical fake answer them alike.
Neither decides any of it itself.

**What the listing shows** (§9:2): every held kind's table, with its standing rows, as
the store lists them. No default line and no reply line is listed: a tool's declaration
holds none (§4:4), and each kind of connection's reply line retired (§6:20).

**The order of a change's refusals is §9:3's**, then the store's: ``unknown_kind`` where
no declaration the running hub makes names the kind, then ``unknown_speaker`` where the
identity store holds no identity for the speaker, each writing nothing; then the store's
own, ``kind_not_held`` first, decided in its one step with its write.

**Every change is the owner's act** (§9:3, ADR-0376 §6:3): ``by`` is
:data:`~ai_assistant.core.types.OWNER_PERSON_ID`, which no caller supplies. **With no
table store** every member raises the store's error, as a store that cannot be read or
written does: the hub holds no table to list or change. With no identity store, no
speaker has an identity to read, so every change naming one answers ``unknown_speaker``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.errors import PermissionTableStoreError
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    CallKind,
    KindTable,
    RowChange,
    RowChangeKind,
    RowRefusal,
    RowThreshold,
    Sureness,
    describe_untrusted,
    identity_kind,
)
from ai_assistant.orchestration.payloads import identifier

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ai_assistant.core.protocols import IdentityStore, PermissionTableStore
    from ai_assistant.core.types import ToolDefinition

__all__ = [
    "add_row",
    "kind_argument",
    "permission_tables",
    "remove_row",
    "set_default_rows",
    "set_row_threshold",
    "speaker_argument",
    "threshold_argument",
]

#: A row's threshold, as a command takes it: ``weak``, ``normal`` or ``confirmed`` (§2:6).
_THRESHOLD: Final = TypeAdapter[Sureness](RowThreshold)


def kind_argument(kind: object) -> CallKind:
    """A command's kind, revalidated whole, or a ``ValueError`` before any I/O.

    Raises:
        ValueError: If it is not a kind.
    """
    if not isinstance(kind, CallKind):
        msg = f"kind must be a CallKind, got {describe_untrusted(kind)}"
        raise ValueError(msg)
    try:
        return CallKind.model_validate(kind.model_dump())
    except ValidationError as exc:
        msg = "kind is not a valid CallKind"
        raise ValueError(msg) from exc


def speaker_argument(speaker: str) -> str:
    """A command's speaker: an identifier of ADR-0417 §3:1's scheme, stripped.

    Raises:
        ValueError: If it is blank, unwritable, or not of the scheme.
    """
    named = identifier(speaker, name="speaker")
    try:
        identity_kind(named)
    except (TypeError, ValueError) as exc:
        msg = "speaker must be a person's, an entity's or a group's identifier"
        raise ValueError(msg) from exc
    return named


def threshold_argument(threshold: object, *, name: str = "threshold") -> Sureness:
    """A command's threshold: ``weak``, ``normal`` or ``confirmed`` (§2:6).

    Raises:
        ValueError: If it is anything else.
    """
    try:
        return _THRESHOLD.validate_python(threshold)
    except ValidationError as exc:
        msg = f"{name} must be weak, normal or confirmed, got {describe_untrusted(threshold)}"
        raise ValueError(msg) from exc


def _store(store: PermissionTableStore | None) -> PermissionTableStore:
    """The table store, or the store's error where the hub holds none."""
    if store is None:
        msg = "this hub holds no table store, so no table can be listed or changed"
        raise PermissionTableStoreError(msg)
    return store


def _refused(refusal: RowRefusal) -> RowChange:
    return RowChange(kind=RowChangeKind.REFUSED, refusal=refusal)


def _declared(kind: CallKind, tools: Sequence[ToolDefinition]) -> bool:
    """Whether a declaration the running hub makes names ``kind`` (§9:3)."""
    return any(
        str(one.capability) == kind.capability and kind.name in (one.kinds or ()) for one in tools
    )


async def _known(identities: IdentityStore | None, speaker: str) -> bool:
    """Whether the identity store holds an identity for ``speaker`` (§9:3)."""
    if identities is None:
        return False
    return await identities.identity(speaker) is not None


async def permission_tables(store: PermissionTableStore | None) -> tuple[KindTable, ...]:
    """Every held kind's table, with its standing rows (§9:2).

    Raises:
        PermissionTableStoreError: If there is no store, or it cannot be read.
    """
    return await _store(store).tables()


async def _speakers_refusal(
    kind: CallKind,
    speaker: str,
    *,
    tools: Sequence[ToolDefinition],
    identities: IdentityStore | None,
) -> RowChange | None:
    """§9:3's two refusals, in order, or ``None`` where neither holds."""
    if not _declared(kind, tools):
        return _refused(RowRefusal.UNKNOWN_KIND)
    if not await _known(identities, speaker):
        return _refused(RowRefusal.UNKNOWN_SPEAKER)
    return None


async def add_row(
    store: PermissionTableStore | None,
    kind: CallKind,
    speaker: str,
    *,
    tools: Sequence[ToolDefinition],
    identities: IdentityStore | None,
) -> RowChange:
    """Make a row naming ``speaker`` on ``kind``, by the owner's act (§9:3, §3:4).

    Raises:
        PermissionTableStoreError: If there is no store, or it cannot be read or written.
    """
    held = _store(store)
    refused = await _speakers_refusal(kind, speaker, tools=tools, identities=identities)
    if refused is not None:
        return refused
    return await held.add_row(kind, speaker, by=OWNER_PERSON_ID)


async def set_row_threshold(  # noqa: PLR0913 — the store, the kind, the speaker, the threshold, and what the refusals read
    store: PermissionTableStore | None,
    kind: CallKind,
    speaker: str,
    threshold: Sureness,
    *,
    tools: Sequence[ToolDefinition],
    identities: IdentityStore | None,
) -> RowChange:
    """Replace ``speaker``'s row on ``kind`` by one at ``threshold`` (§9:3, §3:5).

    Raises:
        PermissionTableStoreError: If there is no store, or it cannot be read or written.
    """
    held = _store(store)
    refused = await _speakers_refusal(kind, speaker, tools=tools, identities=identities)
    if refused is not None:
        return refused
    return await held.set_threshold(kind, speaker, threshold, by=OWNER_PERSON_ID)


async def remove_row(
    store: PermissionTableStore | None,
    kind: CallKind,
    speaker: str,
    *,
    tools: Sequence[ToolDefinition],
    identities: IdentityStore | None,
) -> RowChange:
    """Remove ``speaker``'s standing row on ``kind`` (§9:3, §3:6).

    Raises:
        PermissionTableStoreError: If there is no store, or it cannot be read or written.
    """
    held = _store(store)
    refused = await _speakers_refusal(kind, speaker, tools=tools, identities=identities)
    if refused is not None:
        return refused
    return await held.remove_row(kind, speaker, by=OWNER_PERSON_ID)


async def set_default_rows(
    store: PermissionTableStore | None,
    kind: CallKind,
    default_threshold: Sureness | None,
    *,
    unknown_may: bool,
    tools: Sequence[ToolDefinition],
) -> RowChange:
    """Set ``kind``'s default row and whether Unknown may, together (§9:3, §3:7).

    Raises:
        PermissionTableStoreError: If there is no store, or it cannot be read or written.
    """
    held = _store(store)
    if not _declared(kind, tools):
        return _refused(RowRefusal.UNKNOWN_KIND)
    return await held.set_default_rows(
        kind, default_threshold, unknown_may=unknown_may, by=OWNER_PERSON_ID
    )
