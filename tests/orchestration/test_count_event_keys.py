"""Orchestration's log events keep every field through the hub's log chain (#3865).

``capture_logs`` records an event before the chain ``core.logging`` configures, so a key
the chain writes over is invisible to it: ``add_log_level`` writes ``level``, the
timestamper ``timestamp``, and the event's name is ``event``. These tests read the keys
the configured chain owns from the chain itself, hold every logging call in
``orchestration/`` to none of them, and pass the freeze's say event through the chain to
show the work's level of context reaches the output.
"""

from __future__ import annotations

import ast
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import structlog
from structlog.testing import LogCapture

from ai_assistant import orchestration
from ai_assistant.core.config import Settings
from ai_assistant.core.logging import REDACTED, configure_logging
from ai_assistant.core.types import (
    ChannelInput,
    NewConversation,
    PeopleSet,
    TextChannelPayload,
    WholeTextReply,
)
from ai_assistant.orchestration.activation_state import admit_channel
from ai_assistant.orchestration.cut import RUN_DECIDED, SAID_KINDS, run_decided, said_frozen
from ai_assistant.orchestration.said import SAID_COUNTED
from ai_assistant.testing.parties import OWNER_SENDER

if TYPE_CHECKING:
    from collections.abc import Iterator, MutableMapping, Sequence

_AT: Final = datetime(2026, 10, 8, 12, 0, tzinfo=UTC)
#: The logging methods an event is written by.
_METHODS: Final = frozenset({"debug", "info", "warning", "error", "exception", "critical"})
#: The one logging call whose keys come in a mapping, each named in its body: the deciding
#: mode's event (``against``, ``bound`` and ``blocks``), held by the chain test below.
_SPLATS: Final = frozenset({("cut.py", "run_decided")})


def _chain_capture() -> LogCapture:
    """The configured chain, every enricher and the redaction, its renderer a capture."""
    configure_logging(Settings())
    chain = structlog.get_config()["processors"]
    captured = LogCapture()
    structlog.configure(processors=[*chain[:-1], captured])
    return captured


def _owned_keys() -> frozenset[str]:
    """Every key the configured chain writes into an event that carries no field."""
    captured = _chain_capture()
    structlog.get_logger("probe").info("probe")
    (entry,) = captured.entries
    return frozenset(entry) | {"event"}


def _calls() -> Iterator[tuple[str, str, ast.Call]]:
    """Each logging call in ``orchestration/``: its file, its function, and the call."""
    root = Path(orchestration.__file__).parent
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            for node in ast.walk(function):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr in _METHODS
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "_log"
                ):
                    yield path.name, function.name, node


def test_the_chain_owns_the_level_the_timestamp_and_the_event() -> None:
    assert {"level", "timestamp", "event"} <= _owned_keys()


def test_no_event_orchestration_writes_carries_a_key_the_chain_owns() -> None:
    owned = _owned_keys()
    colliding = sorted(
        (name, function, keyword.arg)
        for name, function, call in _calls()
        for keyword in call.keywords
        if keyword.arg in owned
    )
    assert colliding == []


def test_every_event_written_from_a_mapping_is_one_held_here() -> None:
    """A key in a mapping is out of the scan's sight: each such call is named and held."""
    splats = {
        (name, function)
        for name, function, call in _calls()
        if any(keyword.arg is None for keyword in call.keywords)
    }
    assert splats == _SPLATS


def _logged(entries: Sequence[MutableMapping[str, Any]], name: str) -> dict[str, Any]:
    (entry,) = [dict(one) for one in entries if one["event"] == name]
    return entry


def test_the_freeze_s_event_keeps_the_work_s_level_through_the_chain() -> None:
    """#3865: the work's level of context reaches the hub's log as ``context_level``."""
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="hello")),
        WholeTextReply(),
        clock=lambda: _AT,
        id_factory=lambda: "9b1c3f6e-2f44-4f0f-9d6a-2d1b7c1f4a10",
        senders=(OWNER_SENDER,),
        labels=(PeopleSet.owner(),),
    )
    captured = _chain_capture()

    said_frozen(state)

    entry = _logged(captured.entries, SAID_COUNTED)
    assert entry["level"] == "info"
    assert entry["context_level"] == "normal"
    assert entry["sureness"] == "normal"
    assert entry["say"] == "owner"
    assert [kind for kind, _ in entry["level_lowered"]] == list(SAID_KINDS)
    assert REDACTED not in entry.values()


def test_the_deciding_mode_s_event_keeps_its_mapped_keys_through_the_chain() -> None:
    captured = _chain_capture()

    run_decided((), stage="planning", against="cut", bound=PeopleSet.owner(), blocks=2)

    entry = _logged(captured.entries, RUN_DECIDED)
    assert (entry["against"], entry["bound"], entry["blocks"]) == ("cut", "owner", 2)
    assert entry["level"] == "info"
