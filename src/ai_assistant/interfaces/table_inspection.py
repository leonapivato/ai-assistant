"""Presentation for the permission-table commands (ADR-0418 §9, ADR-0444 §4).

The command line's view of every held kind's table and of what a row command, or the
command that sets a kind's stated audience, did.
**Rendering only**: which kinds are held, every row and every outcome, each refusal among
them, are the hub's, so this module states what it answered and decides none of it.

**Every value the engine supplies is escaped** and written as a shell word (:func:`word`):
a value the terminal can show as it is is quoted so a POSIX shell reads it back unchanged,
with nothing expanded, so it can be pasted into the command that acts on it; one carrying
a control or format character is shown escaped, and quoted so pasting it expands nothing
either, though it no longer names the same value.
"""

from __future__ import annotations

import shlex
from typing import TYPE_CHECKING, Final, assert_never

from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    OWNER_PERSON_ID,
    AnyKnownSpeaker,
    RowChangeKind,
    RowRefusal,
    Unknown,
)
from ai_assistant.interfaces.story_inspection import escaped

if TYPE_CHECKING:
    from collections.abc import Sequence

    from rich.console import Console

    from ai_assistant.core.types import CallKind, KindTable, Row, RowChange, Viewers

__all__ = [
    "AUDIENCE_WORDS",
    "HOW_TO_ACT",
    "NO_TABLES",
    "SPEAKER_WORDS",
    "audience_text",
    "kind_text",
    "render_change",
    "render_listing",
    "speaker_named",
    "word",
]

#: What the listing says where no kind is held.
NO_TABLES: Final = "No kind's table is held yet: the hub writes them as it starts."

#: How to act on what the listing shows, said once after it.
HOW_TO_ACT: Final = (
    "Add a row for someone with 'assistant permissions add', change its threshold with "
    "'assistant permissions set', remove it with 'assistant permissions remove', and set "
    "a kind's default row and whether Unknown may with 'assistant permissions defaults'. "
    "Set whom a kind's calls may put something in front of with 'assistant permissions "
    "audience'."
)

#: How a kind's stated audience names the owner and the common providers, in its words.
AUDIENCE_WORDS: Final = {OWNER_PERSON_ID: "you", COMMON_PROVIDERS_GROUP_ID: "the common providers"}

#: The word a command takes for the owner, in place of their identifier.
SPEAKER_WORDS: Final = {"me": OWNER_PERSON_ID}

#: What each refusal says, naming no row and no threshold beyond what was asked.
_REFUSED: Final[dict[RowRefusal, str]] = {
    RowRefusal.UNKNOWN_KIND: "no tool this hub declares has that kind",
    RowRefusal.UNKNOWN_SPEAKER: "the hub knows no one by that identifier",
    RowRefusal.UNKNOWN_VIEWER: (
        "the hub knows no person by an identifier the audience names: make them first with "
        "'assistant person create'"
    ),
    RowRefusal.KIND_NOT_HELD: "the hub holds no table for that kind yet",
    RowRefusal.NOT_A_ROWS_SPEAKER: (
        "no row names a group, the hub or Unknown as its own: Unknown's row is set with "
        "'assistant permissions defaults'"
    ),
    RowRefusal.NO_SUCH_ROW: "no row stands for that speaker on that kind",
    RowRefusal.STRICTER_THAN_UNKNOWNS: (
        "a default row above weak cannot stand while Unknown may: the default row is never "
        "stricter than Unknown's"
    ),
}


def _print(console: Console, text: str) -> None:
    console.print(text, markup=False, emoji=False, highlight=False, soft_wrap=True)


def word(value: str) -> str:
    """An engine-supplied value as one shell word, safe on the terminal and to paste."""
    return shlex.quote(value if value.isprintable() else escaped(value))


def speaker_named(typed: str) -> str:
    """The speaker a command sends for what the owner typed: ``me``, or as typed.

    Anything but the word is sent as typed, and the hub refuses what it does not know.
    """
    return SPEAKER_WORDS.get(typed, typed)


def kind_text(kind: CallKind) -> str:
    """A kind as the commands take it: its capability, then its name."""
    return f"{word(kind.capability)} {word(kind.name)}"


def audience_text(audience: Viewers) -> str:
    """A kind's stated audience in the commands' words, each group by its name (§4:3)."""
    if audience.is_anyone:
        return "anyone"
    if not audience.names:
        return "no one"
    first = [spoken for one, spoken in AUDIENCE_WORDS.items() if one in audience.names]
    rest = [word(one) for one in audience.names if one not in AUDIENCE_WORDS]
    return ", ".join((*first, *rest))


def _subject(row: Row) -> str:
    subject = row.subject
    if isinstance(subject, AnyKnownSpeaker):
        return "everyone known, by default"
    if isinstance(subject, Unknown):
        return "Unknown"
    if subject == OWNER_PERSON_ID:
        return "you"
    return word(subject)


def _row_text(row: Row) -> str:
    """One row: whom it is for, and what it holds."""
    holds = "may" if row.threshold is None else f"at {row.threshold.value} or above"
    named = f" (row {word(row.id)})" if isinstance(row.subject, str) else ""
    return f"  {_subject(row)}: {holds}{named}"


def render_listing(console: Console, tables: Sequence[KindTable]) -> None:
    """Every held kind's table, its rows under it, then how to act on them."""
    if not tables:
        _print(console, NO_TABLES)
        return
    for table in tables:
        _print(console, f"{kind_text(table.kind)}:")
        if not table.rows:
            _print(console, "  no rows: nobody may")
        for row in table.rows:
            _print(console, _row_text(row))
    _print(console, HOW_TO_ACT)


def render_change(console: Console, change: RowChange) -> bool:
    """What a row command did, and whether it did what was asked.

    Returns:
        ``False`` where the hub refused it, so the command exits as an error.
    """
    match change.kind:
        case RowChangeKind.CHANGED:
            for row in change.removed:
                _print(console, f"Removed: {_row_text(row).strip()}")
            for row in change.made:
                _print(console, f"Made: {_row_text(row).strip()}")
            if change.audience is not None:
                _print(
                    console,
                    f"Set: its calls may put something in front of "
                    f"{audience_text(change.audience)}",
                )
            return True
        case RowChangeKind.UNCHANGED:
            _print(console, "Already so. Nothing was changed.")
            return True
        case RowChangeKind.REFUSED:
            reason = _REFUSED.get(change.refusal) if change.refusal is not None else None
            _print(console, f"Refused: {reason or 'the hub refused it'}. Nothing was changed.")
            return False
        case unreachable:
            assert_never(unreachable)
