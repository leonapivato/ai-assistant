"""``assistant place list`` and ``assistant place set`` (ADR-0393 §3:7).

The command line is the only caller of the owner's two acts on a place in this milestone.
``place list`` shows each place the hub answers with, its kind, its audience and its start
level; ``place set <place> --level own|anyone`` sets one place's start level, ``own``
meaning the place's own audience as the listing gives it. The hub decides everything: a
refusal is said in the command's words, with a non-zero exit, and changes nothing.
"""

from __future__ import annotations

import asyncio
from typing import Final

import pytest
from typer.testing import CliRunner

from ai_assistant.core.config import Settings
from ai_assistant.core.types import PeopleSet, RecordHome, ThingKey, ThingKind, converted_viewers
from ai_assistant.interfaces import cli
from ai_assistant.testing import OWNERS_SCORE, FakeAssistantEngine, FakeConversationStore

_LINE: Final = "telegram:cli-line"
_SENSOR: Final = "door_sensor:front"


def _wire(monkeypatch: pytest.MonkeyPatch, engine: object) -> None:
    """Point the commands' startup at ``engine``, through ``_open_engine``."""

    async def _open() -> object:
        return engine

    monkeypatch.setattr(cli, "load_settings", Settings)
    monkeypatch.setattr(cli, "configure_logging", lambda _settings: None)
    monkeypatch.setattr(cli, "_open_engine", _open)


def _engine() -> tuple[FakeAssistantEngine, str]:
    """The canonical fake holding the line and one conversation, and that one's place."""
    engine = FakeAssistantEngine()
    engine.held_things = (ThingKey(kind=ThingKind.CONNECTION, identifier=_LINE),)
    # The fake's own chat space mints only for a conversation joining through it.
    engine.chat = FakeConversationStore()
    started = asyncio.run(engine.chat.start(home=RecordHome.owners(), placement=OWNERS_SCORE))
    return engine, f"conversation:{started.id}"


def _levels(engine: FakeAssistantEngine) -> dict[str, PeopleSet]:
    return {one.place: one.start_level for one in asyncio.run(engine.place_settings.export())}


def _unwrapped(output: str) -> str:
    """The output with the console's wrapping undone: each continuation joined back."""
    return output.replace("\n↳ ", "")


def _calls(engine: FakeAssistantEngine) -> list[str]:
    return [name for name, _ in engine.calls]


def test_place_list_shows_each_place_its_kind_its_audience_and_its_start_level(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§3:6, §3:7: each place with its kind, who can see it, and its level."""
    engine, conversation = _engine()
    asyncio.run(
        engine.place_settings.set_start_level(_SENSOR, converted_viewers(PeopleSet.anyone()))
    )
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["place", "list"])

    assert result.exit_code == 0, result.output
    assert result.output.splitlines() == [
        f"{conversation} (conversation)",
        "  Audience: only you",
        "  Start level: only you",
        f"{_SENSOR} (door_sensor)",
        "  Audience: anyone",
        "  Start level: anyone",
        f"{_LINE} (telegram)",
        "  Audience: only you",
        "  Start level: only you",
        "Set a start level with 'assistant place set <place> --level own|anyone'.",
    ]
    assert _calls(engine) == ["places"]


def test_place_set_anyone_sets_the_level_and_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    """§3:7: ``--level anyone`` sends anyone, and nothing else."""
    engine, conversation = _engine()
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["place", "set", conversation, "--level", "anyone"])

    assert result.exit_code == 0, result.output
    assert _unwrapped(result.output) == f"Done. The start level of {conversation} is now anyone.\n"
    assert _levels(engine) == {conversation: PeopleSet.anyone()}
    assert _calls(engine) == ["set_start_level"]


def test_place_set_own_after_anyone_returns_the_level_to_the_audience(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§3:7: ``own`` is the place's own audience, read from the listing and sent back."""
    engine, _ = _engine()
    asyncio.run(engine.set_start_level(_LINE, viewers=converted_viewers(PeopleSet.anyone())))
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["place", "set", _LINE, "--level", "own"])

    assert result.exit_code == 0, result.output
    assert _unwrapped(result.output) == f"Done. The start level of {_LINE} is now only you.\n"
    assert _levels(engine) == {_LINE: PeopleSet.owner()}
    assert _calls(engine)[-2:] == ["places", "set_start_level"]


@pytest.mark.parametrize("level", ["own", "anyone"])
def test_place_set_refuses_a_place_the_hub_has_not(
    monkeypatch: pytest.MonkeyPatch, level: str
) -> None:
    """§3:6: a place the hub has not is refused, in the command's words, changing nothing."""
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["place", "set", "conversation:never", "--level", level])

    assert result.exit_code == 1
    said = _unwrapped(result.output)
    assert said.startswith("Refused: ")
    assert "conversation:never" in said
    assert said.rstrip().endswith("Nothing was changed.")
    assert _levels(engine) == {}


def test_place_set_refuses_what_is_not_a_place_before_asking_the_hub(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A malformed place is said to be one, and nothing is sent."""
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["place", "set", "no-separator", "--level", "anyone"])

    assert result.exit_code == 1
    assert _unwrapped(result.output) == (
        "Refused: no-separator is not a place. A place is written as <kind>:<name>, as "
        "'assistant place list' shows it. Nothing was changed.\n"
    )
    assert _calls(engine) == []


def test_place_set_takes_only_own_or_anyone(monkeypatch: pytest.MonkeyPatch) -> None:
    """§3:7: the option's two values, and no other."""
    engine, conversation = _engine()
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["place", "set", conversation, "--level", "no-one"])

    assert result.exit_code == 2
    assert _calls(engine) == []
