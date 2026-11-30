"""When a counting read on a pass's path stops (ADR-0394 §6:2).

While ADR-0394's mode counts, what its reads find is counted and decides nothing a stage
does, so no such read may cost the pass the time its stages need: a summary version's
score for a candidate's block, and the cut's reads of its story links. One rule bounds
each: at most :data:`READ_ALLOWANCE` seconds, at most a quarter of what is left of the
pass's deadline, and no read at all where less than :data:`READ_FLOOR` seconds are left.

A store whose worker absorbs cancellation until it finishes (ADR-0054, ADR-0060) may run
its one statement in flight past that stop. Every later read of that store waits on the
same statement, so the residual is one statement that began with :data:`READ_FLOOR`
seconds left, which every store read of a pass already carries.
"""

from __future__ import annotations

import asyncio
from typing import Final

__all__ = ["READ_ALLOWANCE", "READ_FLOOR", "reads_until"]

#: The most a counting read takes, in seconds, however long the pass has left.
READ_ALLOWANCE: Final = 1.0
#: The least a pass must have left, in seconds, for a counting read to begin.
READ_FLOOR: Final = 4.0
#: The share of what is left of the pass's deadline a counting read may take, at most.
_SHARE_OF_WHAT_IS_LEFT: Final = 4


def reads_until(deadline: float | None) -> float | None:
    """When a counting read stops, on the running loop's clock, or ``None`` for no read.

    Args:
        deadline: The pass's deadline on the running loop's clock; ``None`` for a read
            made outside any pass, which only the allowance bounds.

    Returns:
        :data:`READ_ALLOWANCE` from now, and never later than a quarter of what is left
        of ``deadline``; ``None`` where less than :data:`READ_FLOOR` is left, and no
        counting read is made.
    """
    now = asyncio.get_running_loop().time()
    if deadline is None:
        return now + READ_ALLOWANCE
    left = deadline - now
    if left < READ_FLOOR:
        return None
    return now + min(READ_ALLOWANCE, left / _SHARE_OF_WHAT_IS_LEFT)
