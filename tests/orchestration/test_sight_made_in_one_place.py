"""ADR-0383 §9:2's named test: a sight is made under ``orchestration/`` in one place.

**What it fails on.** A module under ``src/ai_assistant/orchestration/`` that constructs
a sight outside the places that hold one by §6:4 to §6:8: the work's sight, made when its
facts are first recorded and made again each time they are recorded again (§6:4 to §6:6),
in :meth:`ActivationState._see
<ai_assistant.orchestration.activation_state.ActivationState>`; an upkeep run's, made
once for the run from the domain it tends (§6:8), in ``upkeep.py``'s ``upkeep_run``; and
the sight of a tidy-up a work asks for, made where the call starts it from the asking
work's sight and the story's home (§6:8), in ``story_calls.py``'s ``StoryCalls._tidy``;
and the owner's sight, made for each owner's own act through
:meth:`Sight.of_owners_act <ai_assistant.core.types.Sight.of_owners_act>`, in
``engine.py``'s ``Engine._owners_sight``, the place ADR-0385 §10:3 adds.

**How it reads "constructs".** Any reference to ``Sight`` or ``SightBound`` outside an
annotation, by its own name or as an attribute (``Sight(...)``, ``Sight.of_work``,
``types.Sight.of_work``, ``ai_assistant.core.types.SightBound.person``, a reference kept
to call later), since naming the type at run time is how one is made; any call of
``meet`` or ``of_tidy_up``, which make a sight from one held; any import of either name
under another; and any assignment to a ``_sight`` or a ``_writing_sight`` attribute, the
fields the work's sight and its writing sight are held in (ADR-0455 §3:3). A stage reads
the sight its pass carries (``ActivationState.sight``, ``activation_state.work_sight()``)
and makes none. Reaching the type by a string (``getattr(types, "Sight")``) is not read.

**The unminted work's constructor** (ADR-0455 §3:4): :meth:`Sight.of_unminted_work
<ai_assistant.core.types.Sight.of_unminted_work>` is admitted at
:meth:`ActivationState._see` alone, anywhere in the package.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Final

import ai_assistant.orchestration

#: The types a sight is made of.
_SIGHT_TYPES: Final = frozenset({"Sight", "SightBound"})
#: The members that make a sight from one held.
_MAKING_MEMBERS: Final = frozenset({"meet", "of_tidy_up"})
#: The attributes the work's sight and its writing sight are held in (ADR-0455 §3:3).
_HELD_IN: Final = frozenset({"_sight", "_writing_sight"})
#: ADR-0455 §3:1's constructor, and the one place that may call it (§3:4).
_UNMINTED: Final = "of_unminted_work"
_UNMINTED_AT: Final = frozenset({"orchestration/activation_state.py:ActivationState._see"})

#: The places that hold one by §6:4 to §6:8, as ``<module path>:<qualified name>``.
PLACES: Final = frozenset(
    {
        # §6:4 to §6:6: a work's.
        "activation_state.py:ActivationState._see",
        # §6:8: an ADR-0384 run's, from the domain it tends, once for the run.
        "upkeep.py:upkeep_run",
        # §6:8: a tidy-up a work asks for, its work's with the story's domain's bound.
        "story_calls.py:StoryCalls._tidy",
        # ADR-0385 §10:3: the owner's sight, made by the engine's members through its
        # one constructor, anew for each owner's own act.
        "engine.py:Engine._owners_sight",
    }
)

_ROOT: Final = Path(ai_assistant.orchestration.__file__).parent
_PACKAGE: Final = _ROOT.parent


def _annotations_of(tree: ast.Module) -> list[ast.expr]:
    """Every annotation in ``tree``: parameters', returns' and annotated names'."""
    found: list[ast.expr] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.arg) and node.annotation is not None:
            found.append(node.annotation)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.returns:
            found.append(node.returns)
        elif isinstance(node, ast.AnnAssign):
            found.append(node.annotation)
    return found


class _Makers(ast.NodeVisitor):
    """Each place in one module that makes a sight, by its qualified name."""

    def __init__(self, module: str, tree: ast.Module) -> None:
        self._module = module
        self._scope: list[str] = []
        self.found: set[str] = set()
        # Every node inside an annotation, where naming a type makes nothing.
        self._annotations = {
            id(inner) for annotation in _annotations_of(tree) for inner in ast.walk(annotation)
        }

    def _here(self) -> str:
        return f"{self._module}:{'.'.join(self._scope) or '<module>'}"

    def _scoped(self, node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) -> None:
        self._scope.append(node.name)
        self.generic_visit(node)
        self._scope.pop()

    visit_FunctionDef = _scoped  # noqa: N815 — the visitor's protocol names them
    visit_AsyncFunctionDef = _scoped  # noqa: N815
    visit_ClassDef = _scoped  # noqa: N815

    def visit_Call(self, node: ast.Call) -> None:
        called = node.func
        if isinstance(called, ast.Attribute) and called.attr in _MAKING_MEMBERS:
            self.found.add(self._here())
        self.generic_visit(node)

    def _referred(self, node: ast.Name | ast.Attribute) -> None:
        named = node.id if isinstance(node, ast.Name) else node.attr
        if named in _SIGHT_TYPES and id(node) not in self._annotations:
            self.found.add(self._here())

    def visit_Name(self, node: ast.Name) -> None:
        self._referred(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        self._referred(node)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if any(
            one.name in _SIGHT_TYPES and one.asname not in {None, one.name} for one in node.names
        ):
            self.found.add(self._here())

    def _assigned(self, targets: list[ast.expr]) -> None:
        for target in targets:
            for one in ast.walk(target):
                if isinstance(one, ast.Attribute) and one.attr in _HELD_IN:
                    self.found.add(self._here())

    def visit_Assign(self, node: ast.Assign) -> None:
        self._assigned(node.targets)
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        self._assigned([node.target])
        self.generic_visit(node)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        self._assigned([node.target])
        self.generic_visit(node)


def sight_makers(root: Path = _ROOT) -> frozenset[str]:
    """Every place under ``root`` that makes a sight, ``<module path>:<qualified name>``."""
    found: set[str] = set()
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        makers = _Makers(path.relative_to(root).as_posix(), tree)
        makers.visit(tree)
        found |= makers.found
    return frozenset(found)


def test_a_sight_is_made_only_where_a_work_s_facts_are_recorded() -> None:
    """§9:2: no stage makes a sight; it reads the one its pass carries."""
    assert sight_makers() == PLACES


def test_the_reading_sees_every_way_a_sight_is_made(tmp_path: Path) -> None:
    source = """
from ai_assistant.core.types import Sight as Seen, SightBound
def direct() -> None:
    Sight(reader="work", bounds=())
class Stage:
    def run(self, sight) -> None:
        sight.meet(sight)
    def bound(self) -> None:
        SightBound.anyone()
def widened(state) -> None:
    state._sight = None
def reads(state, sight: Sight) -> SightBound:
    held: Sight = state.sight
    return held
from ai_assistant.core import types
def qualified(facts) -> None:
    types.Sight.of_work(facts, (), activation="a")
def kept() -> None:
    make = ai_assistant.core.types.SightBound.person
    make("p")
"""
    (tmp_path / "stage.py").write_text(source, encoding="utf-8")
    assert sight_makers(tmp_path) == {
        "stage.py:<module>",
        "stage.py:direct",
        "stage.py:Stage.run",
        "stage.py:Stage.bound",
        "stage.py:widened",
        "stage.py:qualified",
        "stage.py:kept",
    }


class _Unminted(ast.NodeVisitor):
    """Each place in one module that names :data:`_UNMINTED`, by its qualified name."""

    def __init__(self, module: str) -> None:
        self._module = module
        self._scope: list[str] = []
        self.found: set[str] = set()

    def _scoped(self, node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) -> None:
        if node.name == _UNMINTED:
            # Its own definition names it, and is no call of it.
            return
        self._scope.append(node.name)
        self.generic_visit(node)
        self._scope.pop()

    visit_FunctionDef = _scoped  # noqa: N815 — the visitor's protocol names them
    visit_AsyncFunctionDef = _scoped  # noqa: N815
    visit_ClassDef = _scoped  # noqa: N815

    def _here(self) -> str:
        return f"{self._module}:{'.'.join(self._scope) or '<module>'}"

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr == _UNMINTED:
            self.found.add(self._here())
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if node.id == _UNMINTED:
            self.found.add(self._here())


def unminted_makers(root: Path = _PACKAGE) -> frozenset[str]:
    """Every place under ``root`` that names ``Sight.of_unminted_work``, its definition aside."""
    found: set[str] = set()
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        named = _Unminted(path.relative_to(root).as_posix())
        named.visit(tree)
        found |= named.found
    return frozenset(found)


def test_the_unminted_works_constructor_is_admitted_at_the_works_sight_alone() -> None:
    """ADR-0455 §3:4: §3:1's constructor is called by ``ActivationState._see`` alone."""
    assert unminted_makers() == _UNMINTED_AT


def test_the_reading_finds_the_unminted_works_constructor_anywhere(tmp_path: Path) -> None:
    source = """
from ai_assistant.core import types
class Sight:
    @classmethod
    def of_unminted_work(cls) -> None:
        return None
def stage() -> None:
    types.Sight.of_unminted_work((), (), privacy=None, ask_answered=False)
def kept() -> None:
    make = of_unminted_work
"""
    (tmp_path / "stage.py").write_text(source, encoding="utf-8")
    assert unminted_makers(tmp_path) == {"stage.py:stage", "stage.py:kept"}


def test_the_reading_sees_the_writing_sight_assigned(tmp_path: Path) -> None:
    """ADR-0455 §3:3: no stage makes the writing sight either."""
    (tmp_path / "stage.py").write_text(
        "def written(state) -> None:\n    state._writing_sight = None\n", encoding="utf-8"
    )
    assert sight_makers(tmp_path) == {"stage.py:written"}
