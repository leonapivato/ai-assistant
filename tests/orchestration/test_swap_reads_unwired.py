"""PO-d1's reads and slots are read by nothing (ADR-0451 §2:2).

The swap's reads, the named records' scores, the sorting's read and a card's surfaces, are
built and called by nothing in ``src``; and the ``PrivacyCheck`` slot on ``CallVerdict``,
``MessageVerdict`` and ``_Checked`` is ``None`` by default and set or read by nothing. PO-d2
is their first reader. ``PhasePath.attach_audiences`` and its audience callable stay.

What the static reading sees: an import of the module, under any alias; a name of PO-d1's,
as a name, an attribute, an imported name or its alias, or a string equal to one (a
``getattr`` or an ``importlib`` call with a literal); and, outside ``core`` and the check
that builds a ``PrivacyCheck``, any ``privacy`` keyword, ``privacy`` attribute or
``"privacy"`` string. What it cannot see: a name built at run time (an f-string or a
concatenation), a read through ``vars``, ``__dict__`` or ``**`` of a mapping whose keys are
not literals, and ``eval`` or ``exec``.
"""

from __future__ import annotations

import ast
import dataclasses
import inspect
from pathlib import Path
from typing import Final

import ai_assistant
from ai_assistant.orchestration.authorizer import CallVerdict, MessageVerdict, Verdict, _Checked
from ai_assistant.orchestration.phase_path import PhasePath

_PACKAGE: Final = Path(ai_assistant.__file__).parent

#: The module PO-d1 adds, which nothing in ``src`` imports until PO-d2.
_UNWIRED: Final = "ai_assistant.orchestration.named_records"

#: PO-c's module the sorting's read and the surfaces sit in, itself called by nothing.
_BESIDE: Final = "ai_assistant.orchestration.call_audience"

#: Every name PO-d1 adds that a caller would read.
_NAMES: Final = (
    "named_scores",
    "records_named",
    "NAMED_LABEL_ARGUMENTS",
    "NAMED_UNREAD",
    "NamedUnread",
    "NamedRecord",
    "NamedScore",
    "sorting_audience",
    "SORTING_UNREAD",
    "SortingUnread",
    "card_surfaces",
    "CardSurfaces",
)

#: The classes that carry the slot, and the modules that refer to them.
_SLOTTED: Final = ("CallVerdict", "MessageVerdict", "_Checked")
_SLOT_READERS: Final = (
    "ai_assistant.orchestration.authorizer",
    "ai_assistant.orchestration.phase_path",
)

#: Where a ``privacy`` field is a record's own: ``core``'s types, and PO-c's check, which
#: builds a ``PrivacyCheck``.
_CORE: Final = "ai_assistant.core."
_BUILDS_THE_CHECK: Final = "ai_assistant.orchestration.privacy_check"


def _modules() -> list[tuple[str, ast.Module]]:
    found: list[tuple[str, ast.Module]] = []
    for path in sorted(_PACKAGE.rglob("*.py")):
        module = ".".join(path.relative_to(_PACKAGE.parent).with_suffix("").parts)
        found.append((module, ast.parse(path.read_text(encoding="utf-8"))))
    return found


def _imports(tree: ast.Module) -> set[str]:
    """Every module the code imports, by its own name whatever its alias, and every string
    it holds whole, as ``importlib.import_module`` would be handed one."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(one.name for one in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module)
            names.update(f"{node.module}.{one.name}" for one in node.names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            names.add(node.value)
    return names


def _referred(tree: ast.Module) -> set[str]:
    """Every name the code refers to: a name, an attribute, an imported name and its alias,
    and a string equal to a name, as ``getattr`` would be handed one."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.ImportFrom | ast.Import):
            for one in node.names:
                names.add(one.name)
                if one.asname is not None:
                    names.add(one.asname)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            names.add(node.value)
    return names


def _touches_privacy(tree: ast.Module) -> bool:
    """Whether the code passes a ``privacy`` argument, reads a ``privacy`` attribute or
    holds the string ``"privacy"``."""
    return any(
        (isinstance(node, ast.keyword) and node.arg == "privacy")
        or (isinstance(node, ast.Attribute) and node.attr == "privacy")
        or (isinstance(node, ast.Constant) and node.value == "privacy")
        for node in ast.walk(tree)
    )


def test_nothing_in_src_reads_the_swaps_reads() -> None:
    """No module of the package imports the named records' module, and none but the two
    that define them refers to a name of PO-d1's; a docstring naming one is no call."""
    for module, tree in _modules():
        if module in {_UNWIRED, _BESIDE}:
            continue
        assert not any(one.startswith(_UNWIRED) for one in _imports(tree)), module
        assert not set(_NAMES) & _referred(tree), module


def test_the_slots_default_to_none() -> None:
    assert CallVerdict(call_id="c-1", verdict=Verdict.ALLOWED).privacy is None
    assert MessageVerdict(place=None, allowed=True).privacy is None
    assert _Checked().privacy is None
    for one in (CallVerdict, MessageVerdict, _Checked):
        (slot,) = (field for field in dataclasses.fields(one) if field.name == "privacy")
        assert slot.default is None, one


def test_nothing_in_src_sets_or_reads_a_slot() -> None:
    """Only the authorizer and the phases refer to the three classes; and no module but
    ``core``'s and the check that builds a ``PrivacyCheck`` passes a ``privacy`` argument,
    reads a ``privacy`` attribute or holds the string, so no verdict handed anywhere has
    its slot set or read."""
    for module, tree in _modules():
        if module not in _SLOT_READERS:
            assert not set(_SLOTTED) & _referred(tree), module
        if module.startswith(_CORE) or module == _BUILDS_THE_CHECK:
            continue
        assert not _touches_privacy(tree), module


def test_the_phases_audience_callable_stays() -> None:
    """ADR-0451 §12: PO-d removes not the audience callable ``attach_audiences`` keeps,
    which PT-b's offer and PO-e's sent score read."""
    parameters = inspect.signature(PhasePath.attach_audiences).parameters
    assert {"audience", "card_line"} <= set(parameters)
