"""The say and level a plan-store record gives an input, until that record carries its own.

ADR-0395 §3's rows for a task's occurrence and an approval's outcome as its work's input
take the say and level of the task's instruction and of the request's call (§3:2, §4:3).
The plan store's records do not carry them yet: the lane that steps the plan store for
the say and the level gives each its own, and replaces these two functions with reads of
them. Until then each takes what §3's last row gives a record from before its say and
level could be recorded: its home's people's say, the owner's, as every task and every
approval request is the owner's (ADR-0350 §6:4, ADR-0361 §6:1), and weak where the
record is marked as resting on outside content, lowers nothing otherwise.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ai_assistant.core.types import LOWERS_NOTHING, Say, Sureness

if TYPE_CHECKING:
    from ai_assistant.core.types import ApprovalRequest, LevelField, ScheduledTask

__all__ = ["request_said", "task_said"]


def task_said(task: ScheduledTask) -> tuple[Say, LevelField]:
    """A task's instruction's say and level, as its occurrence's input carries them.

    Weak where the task carries the outside-content mark (ADR-0350 §3:8), lowers nothing
    otherwise; the owner's say.

    Args:
        task: The task the occurrence names.

    Returns:
        The say and the level.
    """
    return Say.owner(), Sureness.WEAK if task.outside_content else LOWERS_NOTHING


def request_said(request: ApprovalRequest) -> tuple[Say, LevelField]:  # noqa: ARG001 — read by the plan store's step
    """An approval request's call's say and level, as its outcome's own work's input carries them.

    The request carries no outside-content mark, so it lowers nothing; the owner's say.

    Args:
        request: The request the outcome answers.

    Returns:
        The say and the level.
    """
    return Say.owner(), LOWERS_NOTHING
