"""ADR-0455 §3:3 and §3:4: the writing sight, made beside the work's, read by two checks alone.

**The named test.** It fails where any module but the two §3:3 names reads the writing
sight: the write checks ADR-0452 §4:3 names, a request's in ``approval_calls.py``
(``ApprovalCalls._writing``) and a task's in ``task_manager.py`` (``TaskManager.spawn``),
which bind the plan store they write through to it; and, as ADR-0457 §5:4's exception for
one read, the Task Manager's read of the person's zone (``TaskManager.zone_of``), which a
second test pins as the only read of the person-model store through it (§5:6). The writing
sight is read through one accessor,
:func:`~ai_assistant.orchestration.activation_state.writing_sight`, and held in one field,
``ActivationState._writing_sight``, made by ``ActivationState._see`` alone. Any reference to
either name in the package, by its own name, as an attribute or in an import, is read as
reading it; its name in a docstring is not, nor a string passed to ``getattr``. An import is
placed in a scope of its own, ``<import>``, so the two modules may import the accessor and
no other module-level code of theirs may name it.

**The work's sight without its ``covers`` bound** from PI-b3b (ADR-0455 §3:3, ADR-0449
§4:1): the writing sight is handed no privacy, so carries none, and the work's carries one
holding its cut's privacy until understanding's ask answers. These cases, which until PI-b3b
pinned the two equal, now pin that difference (ADR-0455 §2:2 ends at PI-b3b).
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Final

import pytest
from story_support import AT
from structlog.testing import capture_logs

import ai_assistant
import ai_assistant.orchestration.work_facts as work_facts_module
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ChannelIdentity,
    ChannelInput,
    InputSender,
    JoinedInput,
    NewConversation,
    RecordedInputMessage,
    Sight,
    SightBoundKind,
    Sureness,
    TextChannelPayload,
    WholeTextReply,
    said_score,
)
from ai_assistant.orchestration.activation_state import (
    CURRENT_ACTIVATION,
    ActivationScope,
    ActivationState,
    admit_channel,
    work_sight,
    writing_sight,
)
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing.scores import OWNERS_SAY, messages_level, messages_say

#: The accessor and the field the writing sight is read through and held in.
_NAMES: Final = frozenset({"writing_sight", "_writing_sight"})

#: Every place that may name either, as ``<module path>:<qualified name>``.
READERS: Final = frozenset(
    {
        # The field, and the one place that makes it (§3:3).
        "orchestration/activation_state.py:ActivationState",
        "orchestration/activation_state.py:ActivationState._see",
        # The one accessor (§3:3).
        "orchestration/activation_state.py:writing_sight",
        # ADR-0452 §4:3's request check and the plan store it writes through.
        "orchestration/approval_calls.py:<import>",
        "orchestration/approval_calls.py:ApprovalCalls._writing",
        # ADR-0452 §4:3's task check and the plan store it writes through.
        "orchestration/task_manager.py:<import>",
        "orchestration/task_manager.py:TaskManager.spawn",
        # ADR-0457 §5:4: the person's zone, to compute and render a task's times alone.
        "orchestration/task_manager.py:TaskManager.zone_of",
    }
)

_PACKAGE: Final = Path(ai_assistant.__file__).parent


class _Readers(ast.NodeVisitor):
    """Each place in one module that names the writing sight, by its qualified name."""

    def __init__(self, module: str) -> None:
        self._module = module
        self._scope: list[str] = []
        self.found: set[str] = set()

    def _here(self) -> str:
        return f"{self._module}:{'.'.join(self._scope) or '<module>'}"

    def _scoped(self, node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) -> None:
        self._scope.append(node.name)
        self.generic_visit(node)
        self._scope.pop()

    visit_FunctionDef = _scoped  # noqa: N815 — the visitor's protocol names them
    visit_AsyncFunctionDef = _scoped  # noqa: N815
    visit_ClassDef = _scoped  # noqa: N815

    def visit_Name(self, node: ast.Name) -> None:
        if node.id in _NAMES:
            self.found.add(self._here())

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in _NAMES:
            self.found.add(self._here())
        self.generic_visit(node)

    def _imported(self) -> str:
        """An import's own scope, apart from the code beside it at module level."""
        return f"{self._module}:{'.'.join(self._scope) or '<import>'}"

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if any(one.name in _NAMES for one in node.names):
            self.found.add(self._imported())

    def visit_Import(self, node: ast.Import) -> None:
        if any(one.name.rsplit(".", 1)[-1] in _NAMES for one in node.names):
            self.found.add(self._imported())


def writing_sight_readers(root: Path = _PACKAGE) -> frozenset[str]:
    """Every place under ``root`` that names the writing sight, ``<module path>:<name>``."""
    found: set[str] = set()
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        readers = _Readers(path.relative_to(root).as_posix())
        readers.visit(tree)
        found |= readers.found
    return frozenset(found)


def test_only_the_two_write_checks_read_the_writing_sight() -> None:
    """ADR-0455 §3:3, §3:4: read by ADR-0452 §4:3's checks alone, and by no other code, save
    ADR-0457 §5:4's one read of the person's zone."""
    assert writing_sight_readers() == READERS


#: The names a person-model read goes by in the package: the holder's ``people`` and the
#: zones' reads (``PersonZones.of``, ``_zones``).
_PERSON_READS: Final = frozenset({"people", "_zones", "zones"})


def _reads_people(node: ast.AST) -> bool:
    """Whether ``node`` names a person-model read: the holder's store, or the zones."""
    return any(
        (isinstance(one, ast.Attribute) and one.attr in _PERSON_READS)
        or (isinstance(one, ast.Name) and one.id in _PERSON_READS)
        for one in ast.walk(node)
    )


def test_the_zone_is_the_one_person_model_read_through_the_writing_sight() -> None:
    """ADR-0457 §5:6's second test: of every function that reads the writing sight, only
    ``TaskManager.zone_of`` reads the person-model store, the person's zone; it fails where
    any other reader of the writing sight reads that store."""
    found: set[str] = set()
    for path in sorted(_PACKAGE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        module = path.relative_to(_PACKAGE).as_posix()
        for owner in ast.walk(tree):
            if not isinstance(owner, ast.ClassDef | ast.Module):
                continue
            for node in owner.body:
                if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                    continue
                readers = _Readers(module)
                readers.visit(node)
                if readers.found and _reads_people(node):
                    prefix = f"{owner.name}." if isinstance(owner, ast.ClassDef) else ""
                    found.add(f"{module}:{prefix}{node.name}")
    assert found == {"orchestration/task_manager.py:TaskManager.zone_of"}


def test_the_reading_sees_every_way_the_writing_sight_is_read(tmp_path: Path) -> None:
    source = '''
"""A stage that mentions writing_sight in its docstring alone reads nothing."""
from ai_assistant.orchestration.activation_state import writing_sight
from ai_assistant.orchestration import activation_state
def called() -> None:
    writing_sight()
def qualified() -> None:
    activation_state.writing_sight()
def held(state) -> None:
    return state._writing_sight
class Stage:
    def kept(self) -> None:
        self.make = activation_state.writing_sight
def by_string(state) -> None:
    getattr(state, "_writing_sight")
_ALIAS = writing_sight
'''
    (tmp_path / "stage.py").write_text(source, encoding="utf-8")
    assert writing_sight_readers(tmp_path) == {
        "stage.py:<import>",
        "stage.py:<module>",
        "stage.py:called",
        "stage.py:qualified",
        "stage.py:held",
        "stage.py:Stage.kept",
    }


# --- equal to the work's sight until PI-b3b (ADR-0455 §2:2, §3:3) --------------------

_ID: Final = "60f3c223-6a54-4b06-aab8-4fc397c3d43b"
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="conn-1:4242")
_OWNER: Final = InputSender(speaker=OWNER_PERSON_ID)
_UNIDENTIFIED: Final = InputSender(speaker=UNKNOWN)


def _admitted(sender: InputSender, *, id_factory: str = _ID) -> ActivationState:
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: id_factory,
        senders=(ReadSender.of(sender.person, Sureness.NORMAL),),
    )


def _joining(sender: InputSender) -> JoinedInput:
    line = admit_channel(
        ChannelInput(target=_LINE, payload=TextChannelPayload(text="and Saturday")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: _ID,
        messages=(
            RecordedInputMessage(
                text="and Saturday",
                sent_at=AT,
                sender=sender,
                score=said_score(OWNERS_SAY, LOWERS_NOTHING),
            ),
        ),
    )
    return JoinedInput(
        joined_at=AT,
        channel=_LINE,
        messages=line.trigger.messages,
        score=said_score(
            messages_say(line.trigger.messages), messages_level(line.trigger.messages)
        ),
    )


def _both(state: ActivationState) -> tuple[Sight, Sight]:
    token = CURRENT_ACTIVATION.set(ActivationScope(state))
    try:
        return work_sight(), writing_sight()
    finally:
        CURRENT_ACTIVATION.reset(token)


def _equal_and_uncovered(state: ActivationState) -> None:
    """From PI-b3b (ADR-0455 §3:3, ADR-0449 §4:1): the writing sight is the work's sight
    without its ``covers`` bound, which holds the work's cut's privacy as it stands."""
    work, writing = _both(state)
    assert all(one.kind is not SightBoundKind.COVERS for one in writing.bounds)
    covers = [one for one in work.bounds if one.kind is SightBoundKind.COVERS]
    assert [one.viewers for one in covers] == [state.cut_privacy]
    assert tuple(one for one in work.bounds if one.kind is not SightBoundKind.COVERS) == (
        writing.bounds
    )
    assert (writing.reader, writing.activation) == (work.reader, work.activation)


@pytest.mark.parametrize("sender", [_OWNER, _UNIDENTIFIED], ids=["owner", "unidentified"])
def test_the_writing_sight_equals_the_works_at_its_start_and_at_each_join(
    sender: InputSender,
) -> None:
    state = _admitted(sender)
    _equal_and_uncovered(state)
    state.take_inputs((_joining(_UNIDENTIFIED),), merged=("act-other",))
    _equal_and_uncovered(state)
    state.take_inputs((_joining(_OWNER),), merged=("act-third",))
    _equal_and_uncovered(state)


def test_the_writing_sight_equals_the_works_where_the_activation_was_not_minted() -> None:
    state = _admitted(_OWNER, id_factory="not-a-uuid")
    assert state.activation_id is None
    _equal_and_uncovered(state)
    state.take_inputs((_joining(_UNIDENTIFIED),), merged=("act-other",))
    _equal_and_uncovered(state)


def test_the_writing_sight_equals_the_works_where_its_facts_were_not_recorded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raises(*_: object, **__: object) -> None:
        raise RuntimeError("a defect")

    monkeypatch.setattr(work_facts_module, "started", _raises)
    with capture_logs():
        state = _admitted(_OWNER)
    assert state.work_facts is None
    _equal_and_uncovered(state)


def test_no_writing_sight_is_read_where_no_work_runs() -> None:
    with pytest.raises(RuntimeError, match="writing sight"):
        writing_sight()
