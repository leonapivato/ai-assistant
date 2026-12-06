"""A stand-in runner for a ``remember`` call a test still drives (ADR-0416 §6:1).

``remember`` is not offered while ADR-0416 stands, and its runner is removed with the
offer; its declaration stays, as the shape recorded calls are read by, and authorizing
still rules a call naming it (ADR-0329 §5). A test that drives such a call through
acting's own-records seam, to exercise authorizing, acting or the pending read over the
records it leaves, runs it here: done where it is a claimed, well-formed ``remember``,
writing nothing, as the removed runner recorded a candidate; not done otherwise.
"""

from __future__ import annotations

from ai_assistant.core.types import (
    ToolCall,
    ToolFailure,
    ToolFailureKind,
    ToolOutcome,
    ToolResult,
)
from ai_assistant.orchestration.remembering import REMEMBER_CAPABILITY, candidate_of


class RememberRunner:
    """Acting's own-records runner for ``remember`` calls in tests; it writes nothing."""

    def __init__(self) -> None:
        """Start with no call run."""
        self.ran: list[ToolCall] = []

    async def run(self, call: ToolCall) -> ToolResult:
        """Answer ``call`` done where it is a claimed, well-formed ``remember``.

        Args:
            call: The authorized call.

        Returns:
            ``succeeded`` with no output; ``failed`` as an invalid request otherwise.
        """
        self.ran.append(call)
        if call.request.tool.capability != REMEMBER_CAPABILITY or call.decision.effect is None:
            return _invalid("not a claimed remember call")
        try:
            candidate_of(call.request.parameters)
        except ValueError:
            return _invalid("the call's arguments are malformed")
        return ToolResult(outcome=ToolOutcome.SUCCEEDED)


def _invalid(message: str) -> ToolResult:
    return ToolResult(
        outcome=ToolOutcome.FAILED,
        failure=ToolFailure(kind=ToolFailureKind.INVALID_REQUEST, message=message),
    )
