"""Whether a work's mark is recorded: the one answer to "has ADR-0393 §4:4 ended".

ADR-0393 §4:4 holds until the reading decision's keeping of the mark and the sending
decision's check of a send are both built: until then a work's mark is not recorded, and
every record a work writes, a message it sends included, is scored for the home's people of
the record written. Each side names its own build as the one in which its mode decides, the
build in which it only counts not being it (ADR-0394 §3:4, ADR-0396 §8:1), so §4:4 ends in
the first build holding both switches and in no earlier one (ADR-0396 §8:2).

The answer is decided here alone, once, from the two modes the composition root fixes at
construction (ADR-0394 §6:1, ADR-0396 §9:1): the engine asks it as it is built and hands it
to each work's state as the work is admitted, and every write a work makes reads it there
(:attr:`~ai_assistant.orchestration.activation_state.ActivationState.records_mark`). No
write works it out again.
"""

from __future__ import annotations

from ai_assistant.orchestration.cut import CutMode
from ai_assistant.orchestration.send_check import SendCheckMode

__all__ = ["mark_recorded"]


def mark_recorded(cut: CutMode, send_check: SendCheckMode) -> bool:
    """Whether ADR-0393 §4:4 has ended: both the cut's mode and the send check's decide.

    Args:
        cut: The mode ADR-0394's reads run in (§6:1), the engine's.
        send_check: The mode the check of a send runs in (ADR-0396 §9:1), the authorizer's.

    Returns:
        ``True`` only where both decide (ADR-0394 §3:4, ADR-0396 §8:2); while either counts,
        ``False``, and every record a work writes is scored as it is today.
    """
    return cut is CutMode.DECIDE and send_check is SendCheckMode.DECIDE
