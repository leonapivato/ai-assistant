"""Nothing calls the conversation store's widening or vouch before its tools (ADR-0458 §2:3).

PW-a1 adds ``ConversationStore.add_viewers`` and ``vouch_message``, read by nothing: no
widening can be written before the widening tool's change, PW-c1, and no vouch before the
vouching tool's, PW-c2 (ADR-0458 §2:5). A reading of every module's code under ``src``
fails where any module but the store, its canonical fake and ``core``, which declares them,
names either member, by attribute, by bare name or by a string a lookup would take
(``getattr(store, "vouch_message")``); a docstring naming one is no call, and neither is a
definition: the story and plan stores' own ``add_viewers`` (PW-a2, PW-a3) are defined, not
called.

**What it cannot see**, being a reading of each module's code: a name built at run time.
The change that builds a tool calling one of them moves this test with it.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterator

_SRC: Final = Path(__file__).resolve().parents[2] / "src" / "ai_assistant"

#: The two members, by the name a caller would use.
_MEMBERS: Final = frozenset({"add_viewers", "vouch_message"})

#: The modules allowed to name them beside ``core``: the store's and its fake's.
_ALLOWED: Final = frozenset({"memory/conversation_store.py", "testing/conversations.py"})
_CORE: Final = "core/"


def _names_used(tree: ast.AST) -> Iterator[str]:
    """Every attribute, bare name and string constant a module's code holds, docstrings
    aside."""
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            yield node.attr
        elif isinstance(node, ast.Name):
            yield node.id
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
        ):
            yield node.value


def test_nothing_in_src_calls_the_conversation_stores_widening_or_vouch() -> None:
    """ADR-0458 §2:3, §2:5: no module under ``src`` but ``core``, the store and its fake
    names ``add_viewers`` or ``vouch_message``, so no widening or vouch of a hub chat
    message can be written in production before the change that builds its tool."""
    found: dict[str, set[str]] = {}
    for path in sorted(_SRC.rglob("*.py")):
        module = path.relative_to(_SRC).as_posix()
        if module in _ALLOWED or module.startswith(_CORE):
            continue
        for name in _names_used(ast.parse(path.read_text())):
            if name in _MEMBERS:
                found.setdefault(name, set()).add(module)
    assert found == {}


def test_the_scan_finds_a_call_by_attribute_and_by_lookup() -> None:
    """The scan above sees a caller however it names the member, and passes over a
    docstring and a definition that name it."""
    read = set(
        _names_used(
            ast.parse(
                '"""add_viewers in a docstring."""\n'
                "await store.add_viewers(c, 1, speakers=s, viewers=v, by=b)\n"
                "getattr(store, 'vouch_message')\n"
            )
        )
    )
    assert read >= _MEMBERS
    assert "add_viewers" not in set(_names_used(ast.parse("async def add_viewers(self): ...")))
    assert "add_viewers" not in set(_names_used(ast.parse('"""add_viewers."""')))
