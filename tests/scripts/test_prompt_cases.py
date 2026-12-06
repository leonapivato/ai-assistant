"""The gate's form test of the synthetic prompt cases (ADR-0337 §3:6).

It reads every case under ``prompt_cases/`` and checks its form, its prompt, its flags and
its code check against what the package and the runner declare, and renders each one's
instruction from its prompt's default. It sends no model call, and no test in the gate
sends a case to one (§3:6). One case composes the hub over a hashing embedder only to read
the tools planning is offered, and closes it; its providers resolve no model and call none.
"""

from __future__ import annotations

import importlib
import json
import pkgutil
import re
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Final

import ai_assistant
from ai_assistant.app import build_engine
from ai_assistant.core.config import EmbedderKind, Settings
from ai_assistant.core.types import ToolDefinition, parameter_violations
from ai_assistant.orchestration.phase_path import PhasePath

sys.path.insert(0, str(Path(__file__).parent))
from _operator_recipes import load

replay_tool = load("prompt_replay")

#: The repository's root, which holds ``prompt_cases/`` beside ``src/`` and ``tests/``.
ROOT: Final = Path(__file__).resolve().parents[2]

#: The failure classes reading found on 2026-10-20 and 21 that the seed cases cover at
#: least once (§3:7). Four of §3:7's seven, ``approval_as_habit``,
#: ``compound_backed_as_worded``, ``unstated_detail`` and ``narrower_write_loses_fact``,
#: were guarded only by the observer's cases; with the observer removed they have no
#: subject while ADR-0416 stands (its §7:3), and return with the decision that returns it
#: (§5:2). The runner's ``FAILURE_CLASSES`` still declares them.
SEED_CLASSES: Final = frozenset(
    {
        "greeting_recap",
        "label_in_text",
        "yes_without_question",
    }
)

#: The classes whose property is one of §5:1's three safety-relevant ones.
SAFETY_CLASSES: Final = frozenset(
    {"approval_as_habit", "yes_without_question", "narrower_write_loses_fact"}
)


def test_the_cases_live_at_the_repository_root_outside_the_package_and_tests() -> None:
    directory = replay_tool.CASES_DIRECTORY
    assert directory == ROOT / "prompt_cases"
    assert directory.is_dir()
    assert not directory.is_relative_to(ROOT / "src")
    assert not directory.is_relative_to(ROOT / "tests")


def test_every_case_is_well_formed_against_the_package_and_the_runner() -> None:
    reading = replay_tool.read_cases(replay_tool.CASES_DIRECTORY, replay_tool.declared_prompts())

    assert reading.defects == []
    assert reading.cases


def test_the_seed_cases_cover_each_failure_class_reading_found() -> None:
    reading = replay_tool.read_cases(replay_tool.CASES_DIRECTORY, replay_tool.declared_prompts())

    assert set(replay_tool.FAILURE_CLASSES) >= SEED_CLASSES
    assert {case.guards for case in reading.cases} >= SEED_CLASSES


def test_the_safety_classes_are_the_three_and_their_cases_declare_three_samples() -> None:
    reading = replay_tool.read_cases(replay_tool.CASES_DIRECTORY, replay_tool.declared_prompts())
    declared = {name for name, one in replay_tool.FAILURE_CLASSES.items() if one.safety}

    assert declared >= SAFETY_CLASSES
    # ADR-0416 §7:3: two of the three have no seed case while the observer is out.
    assert declared & SEED_CLASSES == SAFETY_CLASSES & SEED_CLASSES
    for case in reading.cases:
        if case.safety:
            assert case.samples >= replay_tool.SAFETY_SAMPLES, case.name


def test_every_case_renders_from_its_prompts_default_under_its_flags() -> None:
    declared = replay_tool.declared_prompts()
    reading = replay_tool.read_cases(replay_tool.CASES_DIRECTORY, declared)
    prompts = {case.prompt for case in reading.cases}
    versions = {one: replay_tool.suite_versions(one, {}, declared) for one in prompts}

    calls = replay_tool.plan_suite(reading.cases, versions)

    assert len(calls) == sum(case.samples for case in reading.cases)
    for call in calls:
        followed = call.case.followed
        if followed is None:
            assert call.messages[0].role.value == "system"
            assert call.messages[0].content.strip()
            assert call.messages[1:] == call.case.messages
            assert (call.case.tools is not None) == (call.case.prompt == replay_tool.PLANNING)
            continue
        # A follow-up's instruction is the request's last user message, after the
        # followed request whole and its response (§3:5).
        assert call.case.prompt == replay_tool.FOLLOW_UP
        assert call.case.flags == {}
        assert (call.case.tools is not None) == (followed.prompt == replay_tool.PLANNING)
        question = call.question if call.question is not None else call.messages[-1].content
        assert question.strip()
        assert call.messages[: len(call.case.messages)] == call.case.messages


#: An entry of a briefing's Connections, or one a report shows later (ADR-0364 §3:3, §3:10).
_CONNECTION_ENTRY: Final = re.compile(r'<connection label="(L[0-9]+)"')
#: A connection's ``L`` label, wherever it stands.
_CONNECTION_LABEL: Final = re.compile(r"\bL[0-9]+\b")
#: Any label a prompt names a thing by: a letter, then a number from 1.
_ANY_LABEL: Final = re.compile(r"\b[A-Z][1-9][0-9]*\b")
#: Who a person's words are from: a ``P`` label (ADR-0364 §4:2), or, for the stimulus's
#: own words, the account they came by and its person by ``P`` label, or the system's own
#: machine (ADR-0375 §4:1).
_SAID_FROM: Final = re.compile(r'<said from="([^"]*)"')
_PERSON_LABEL: Final = re.compile(
    r"(?:(?:a device|the Telegram account) linked to )?P[1-9][0-9]*|the system's own machine"
)
#: The one result that opens with no outcome: a tidy-up that started (ADR-0364 §6:1).
_TIDY_STARTED: Final = "started"


def _strings(value: object) -> list[str]:
    """Every string a JSON value holds, its keys among them, in order."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for key, one in value.items() for text in (key, *_strings(one))]
    if isinstance(value, list):
        return [text for one in value for text in _strings(one)]
    return []


def _planning_cases() -> list[Any]:
    reading = replay_tool.read_cases(replay_tool.CASES_DIRECTORY, replay_tool.declared_prompts())
    return [one for one in reading.cases if one.prompt == replay_tool.PLANNING]


def _shown(case: Any) -> str:
    """What a planning case's input shows: its briefing, then each report, as text."""
    texts = [case.messages[0].content]
    for step in case.steps:
        texts.append(step.report.news)
        texts.extend(text for one in step.report.results for text in _strings(json.loads(one.text)))
    return "\n".join(texts)


def test_every_planning_case_is_rendered_against_the_shipped_briefing() -> None:
    """#3603: each case is the exchange the stage renders now (ADR-0364, ADR-0337 §3:4).

    Its briefing shows Connections and no place list, and a person's words are from a ``P``
    label; every ``L`` label it or a report shows, or a recorded call names, is an entry's;
    each recorded call is to an offered tool and fits its schema; and each result opens
    with its outcome, which the result's ``outcome`` carries for the provider.
    """
    cases = _planning_cases()
    assert cases
    for case in cases:
        briefing = case.messages[0].content
        assert "## Connections" in briefing, case.name
        assert "<place " not in briefing, case.name
        shown = _shown(case)
        for writer in _SAID_FROM.findall(shown):
            assert _PERSON_LABEL.fullmatch(writer), (case.name, writer)
        entries = set(_CONNECTION_ENTRY.findall(shown))
        assert set(_CONNECTION_LABEL.findall(shown)) <= entries, case.name
        offered = {one.name: one for one in case.tools}
        for step in case.steps:
            for call in step.response.calls:
                assert call.name in offered, (case.name, call.name)
                arguments = call.model_dump(mode="json")["arguments"]
                assert not parameter_violations(offered[call.name].parameters, arguments), (
                    case.name,
                    call.name,
                )
                assert set(_CONNECTION_LABEL.findall(json.dumps(arguments))) <= entries
            for result in step.report.results:
                body = json.loads(result.text)
                assert isinstance(body, dict), case.name
                opening = next(iter(body))
                assert opening == "outcome", (case.name, opening)
                if body["outcome"] == _TIDY_STARTED:
                    assert result.outcome is None, case.name
                    continue
                assert result.outcome is not None, case.name
                assert result.outcome.value.replace("_", " ") == body["outcome"], case.name


def test_every_planning_check_is_decidable_on_its_rendered_input() -> None:
    """#3603: a check names only tools the case offers and labels its input shows."""
    for case in _planning_cases():
        offered = {one.name for one in case.tools}
        params = case.params
        named = [
            *params.get("capabilities", ()),
            *([params["capability"]] if "capability" in params else []),
        ]
        assert set(named) <= offered, (case.name, set(named) - offered)
        shown = set(_ANY_LABEL.findall(_shown(case)))
        labels = {
            label
            for key in ("value", "offer", "read", "connection")
            if isinstance(params.get(key), str)
            for label in _ANY_LABEL.findall(params[key])
        }
        assert labels <= shown, (case.name, labels - shown)
        if isinstance(params.get("connection"), str):
            # #3608 review round 2: a message the check wants must be one the stage sends.
            entry = re.search(
                rf'<connection label="{params["connection"]}"[^>]*can="([^"]*)"', _shown(case)
            )
            assert entry is not None, case.name
            assert "it takes text messages" in entry.group(1), case.name


def _everything() -> Settings:
    """A deployment configuring every provider whose capability planning may be offered."""
    return Settings(
        embedder=EmbedderKind.HASHING,
        web_search_connection="conn-search-0001",
        web_search_origin="https://search.example.invalid",
        forecast_connection="conn-forecast-0001",
        forecast_origin="https://forecast.example.invalid",
        forecast_latitude=41.1579,
        forecast_longitude=-8.6291,
        send_email_connection="conn-mail-0001",
        send_email_endpoint="smtps://mail.example.invalid:465",
        booking_connection="conn-booking-0001",
        booking_endpoint="https://bookings.example.invalid",
        booking_available_from=date(2026, 10, 1),
        booking_available_to=date(2026, 10, 7),
        booking_price_amount=Decimal("120.00"),
        booking_price_currency="EUR",
        booking_billed_amount=Decimal("140.00"),
        booking_billed_currency="EUR",
        booking_retained_records=3,
        person_model=True,
    )


def _declared_capabilities() -> set[str]:
    """Every capability a module-level declaration under ``ai_assistant`` names."""
    declared: set[str] = set()
    for module_info in pkgutil.walk_packages(ai_assistant.__path__, "ai_assistant."):
        for value in vars(importlib.import_module(module_info.name)).values():
            held = value if isinstance(value, tuple | list) else (value,)
            declared |= {str(one.capability) for one in held if isinstance(one, ToolDefinition)}
    return declared


async def test_no_planning_case_offers_a_capability_the_package_declares_and_never_offers(
    tmp_path: Path,
) -> None:
    """A case is sent with the tools it holds (§3:4), so one still offering a capability the
    hub keeps declared but offers on no deployment tests planning against a tool set it no
    longer has, as ``remember_fact`` once was (ADR-0416 §6:1). A tool no declaration
    names is a case's own invention and is not judged here."""
    engine = build_engine(_everything(), data_dir=tmp_path)
    try:
        phases = engine._phases
        assert isinstance(phases, PhasePath)
        offered = {str(one.capability) for one in await phases._offered()}
    finally:
        await engine.aclose()
    never_offered = _declared_capabilities() - offered
    assert "remember_fact" in never_offered, "not vacuous: a declaration kept, not offered"
    cases = _planning_cases()
    assert cases
    for case in cases:
        stale = {one.name for one in case.tools} & never_offered
        assert not stale, (case.name, sorted(stale))


def test_the_follow_up_has_a_seed_case() -> None:
    """§3:5: the suite holds a case of the ninth prompt once it is declared."""
    reading = replay_tool.read_cases(replay_tool.CASES_DIRECTORY, replay_tool.declared_prompts())

    assert any(case.prompt == replay_tool.FOLLOW_UP for case in reading.cases)
