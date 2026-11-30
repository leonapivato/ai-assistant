"""When a counting read on a pass's path stops (ADR-0394 §6:2)."""

from __future__ import annotations

import asyncio

import pytest

from ai_assistant.orchestration.read_allowance import READ_ALLOWANCE, READ_FLOOR, reads_until

pytestmark = pytest.mark.anyio


async def test_outside_a_pass_the_allowance_alone_bounds_a_read() -> None:
    now = asyncio.get_running_loop().time()
    until = reads_until(None)
    assert until is not None
    assert now + READ_ALLOWANCE <= until < now + READ_ALLOWANCE + 1


async def test_a_long_pass_gives_a_read_its_allowance() -> None:
    now = asyncio.get_running_loop().time()
    until = reads_until(now + 600)
    assert until is not None
    assert until < now + READ_ALLOWANCE + 1


async def test_a_short_pass_gives_a_read_a_quarter_of_what_is_left() -> None:
    now = asyncio.get_running_loop().time()
    left = READ_FLOOR + 0.4
    until = reads_until(now + left)
    assert until is not None
    assert until - now <= max(left / 4, 0) + 0.1
    assert until - now <= READ_ALLOWANCE + 0.1


async def test_under_the_floor_no_read_begins() -> None:
    now = asyncio.get_running_loop().time()
    assert reads_until(now + READ_FLOOR - 0.5) is None
    assert reads_until(now - 1) is None
