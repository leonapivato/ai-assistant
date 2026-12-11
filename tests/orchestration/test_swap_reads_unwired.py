"""PO-d1's reads and slots are read by nothing (ADR-0451 §2:2).

The swap's reads, the named records' scores, the sorting's read and a card's surfaces, are
built and called by nothing in ``src``; and the ``PrivacyCheck`` slot on ``CallVerdict``,
``MessageVerdict`` and ``_Checked`` is ``None`` by default and set or read by nothing. PO-d2
is their first reader. ``PhasePath.attach_audiences`` and its audience callable stay.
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


def _modules() -> list[tuple[str, ast.Module]]:
    found: list[tuple[str, ast.Module]] = []
    for path in sorted(_PACKAGE.rglob("*.py")):
        module = ".".join(path.relative_to(_PACKAGE.parent).with_suffix("").parts)
        found.append((module, ast.parse(path.read_text(encoding="utf-8"))))
    return found


def _imports(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(one.name for one in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module)
    return names


def _referred(tree: ast.Module) -> set[str]:
    """Every name the code refers to, as a name, an attribute or an imported name."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.ImportFrom | ast.Import):
            names.update(one.asname or one.name for one in node.names)
    return names


def test_nothing_in_src_reads_the_swaps_reads() -> None:
    """No module of the package imports the named records' module, and none but the two
    that define them refers to a name of PO-d1's; a docstring naming one is no call."""
    for module, tree in _modules():
        if module in {_UNWIRED, _BESIDE}:
            continue
        assert _UNWIRED not in _imports(tree), module
        assert not set(_NAMES) & _referred(tree), module


def test_the_slots_default_to_none() -> None:
    assert CallVerdict(call_id="c-1", verdict=Verdict.ALLOWED).privacy is None
    assert MessageVerdict(place=None, allowed=True).privacy is None
    assert _Checked().privacy is None
    for one in (CallVerdict, MessageVerdict, _Checked):
        (slot,) = (field for field in dataclasses.fields(one) if field.name == "privacy")
        assert slot.default is None, one


def test_nothing_in_src_sets_or_reads_a_slot() -> None:
    """Only the authorizer and the phases refer to the three classes, and neither passes a
    ``privacy`` argument or reads a ``privacy`` attribute anywhere."""
    for module, tree in _modules():
        if module in _SLOT_READERS:
            assert not any(
                isinstance(node, ast.keyword) and node.arg == "privacy" for node in ast.walk(tree)
            ), module
            assert not any(
                isinstance(node, ast.Attribute) and node.attr == "privacy"
                for node in ast.walk(tree)
            ), module
        else:
            assert not set(_SLOTTED) & _referred(tree), module


def test_the_phases_audience_callable_stays() -> None:
    """ADR-0451 §12: PO-d removes not the audience callable ``attach_audiences`` keeps,
    which PT-b's offer and PO-e's sent score read."""
    parameters = inspect.signature(PhasePath.attach_audiences).parameters
    assert {"audience", "card_line"} <= set(parameters)
