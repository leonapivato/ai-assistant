"""What anyone's voice may do, as the tools declare it (ADR-0407 §8:2 to §8:4).

ADR-0407 §8:2 lowers three tools in ``tools/`` from a bar of weak to none: ``search_web``,
``read_forecast`` and ``report_current_time``. The canonical fakes that stand in for the
first two declare the same bar, so a fake never disagrees with what it stands in for. Every
other tool ``tools/`` declares keeps its bar of normal (§8:3), ``send_email`` among them
(§8:4).

The sweep below reads every module-level declaration under ``ai_assistant.tools`` and pins
the whole set, so a tool added there, or one whose bar moves, is a visible diff here.
"""

from __future__ import annotations

import importlib
import pkgutil
from typing import Final

import pytest

import ai_assistant.tools
from ai_assistant.core.types import DefaultGrant, GrantHow, Sureness, ToolDefinition
from ai_assistant.testing.forecasting import FAKE_FORECAST_READ
from ai_assistant.testing.searching import FAKE_WEB_SEARCH
from ai_assistant.tools.booking import BOOKING_ACT, BOOKING_AVAILABILITY
from ai_assistant.tools.builtin import CURRENT_TIME
from ai_assistant.tools.forecast import FORECAST_READ
from ai_assistant.tools.send_email import EMAIL
from ai_assistant.tools.web_search import WEB_SEARCH

_ANYONE: Final = DefaultGrant(how=GrantHow.ALLOWED, bar=Sureness.NONE)
_A_PERSON: Final = DefaultGrant(how=GrantHow.ALLOWED, bar=Sureness.NORMAL)

#: Every declaration ``tools/`` holds, by capability, with the default grant it declares.
_TOOLS_BARS: Final[dict[str, DefaultGrant]] = {
    "search_web": _ANYONE,
    "read_forecast": _ANYONE,
    "report_current_time": _ANYONE,
    "send_email": _A_PERSON,
    "booking_availability": _A_PERSON,
    "book_stay": _A_PERSON,
}


@pytest.mark.parametrize(
    "tool",
    [
        pytest.param(WEB_SEARCH, id="search_web"),
        pytest.param(FORECAST_READ, id="read_forecast"),
        pytest.param(CURRENT_TIME, id="report_current_time"),
    ],
)
def test_the_three_tools_anyone_may_use_declare_a_bar_of_none(tool: ToolDefinition) -> None:
    """§8:2: search the web, read the forecast and tell the time, with no card."""
    assert tool.default_grant == _ANYONE


@pytest.mark.parametrize(
    ("fake", "real"),
    [
        pytest.param(FAKE_WEB_SEARCH, WEB_SEARCH, id="search_web"),
        pytest.param(FAKE_FORECAST_READ, FORECAST_READ, id="read_forecast"),
    ],
)
def test_each_canonical_fake_declares_the_bar_of_what_it_stands_in_for(
    fake: ToolDefinition, real: ToolDefinition
) -> None:
    """A fake's capability and default grant are its real tool's."""
    assert fake.capability == real.capability
    assert fake.default_grant == real.default_grant == _ANYONE


@pytest.mark.parametrize(
    "tool",
    [
        pytest.param(EMAIL, id="send_email"),
        pytest.param(BOOKING_AVAILABILITY, id="booking_availability"),
        pytest.param(BOOKING_ACT, id="book_stay"),
    ],
)
def test_every_other_tool_stays_a_persons_at_normal(tool: ToolDefinition) -> None:
    """§8:3 and §8:4: what writes, sends or books keeps its bar of normal."""
    assert tool.default_grant == _A_PERSON


def test_the_sweep_of_tools_finds_exactly_the_pinned_declarations() -> None:
    """No other declaration in ``tools/``, and none whose bar moved."""
    found: dict[str, set[DefaultGrant | None]] = {}
    for module_info in pkgutil.walk_packages(
        ai_assistant.tools.__path__, f"{ai_assistant.tools.__name__}."
    ):
        module = importlib.import_module(module_info.name)
        for value in vars(module).values():
            if isinstance(value, ToolDefinition):
                found.setdefault(str(value.capability), set()).add(value.default_grant)
    assert found == {capability: {grant} for capability, grant in _TOOLS_BARS.items()}
