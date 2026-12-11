"""The permission-table commands: the owner's rows at the terminal (ADR-0418 §9).

Driven through the CLI over the canonical fake engine holding a table store, declaring
``text`` and holding the owner's and a guest's identities, so what is asserted is what
the command line renders of answers the hub would give (``table_inspection``), and that
each command sends what the owner typed and nothing else (ADR-0415 §6:8).
"""

from __future__ import annotations

import asyncio
from io import StringIO
from typing import TYPE_CHECKING, Final

import pytest
from rich.console import Console
from typer.testing import CliRunner

from ai_assistant.core.config import Settings
from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    OWNER_PERSON_ID,
    UNKNOWN,
    CallKind,
    StartingTable,
    Sureness,
    Viewers,
)
from ai_assistant.interfaces import cli, table_inspection
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.testing import FakeAssistantEngine, FakeIdentityStore, FakePermissionTableStore

if TYPE_CHECKING:
    from ai_assistant.core.protocols import AssistantEngine

_REPLY: Final = CallKind(capability="send_text", name="reply")
_GUEST: Final = "person:guest"


@pytest.fixture
def output(monkeypatch: pytest.MonkeyPatch) -> StringIO:
    """Capture the CLI's console, wide enough that no line is wrapped."""
    buffer = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=buffer, force_terminal=False, width=600))
    return buffer


def _wire(monkeypatch: pytest.MonkeyPatch, engine: AssistantEngine) -> None:
    async def opened() -> AssistantEngine:
        return engine

    monkeypatch.setattr(cli, "load_settings", Settings)
    monkeypatch.setattr(cli, "configure_logging", lambda _settings: None)
    monkeypatch.setattr(cli, "_open_engine", opened)


def _engine() -> tuple[FakeAssistantEngine, FakePermissionTableStore]:
    engine = FakeAssistantEngine()
    tables = FakePermissionTableStore()
    asyncio.run(
        tables.write_starting_tables(
            [
                StartingTable(
                    kind=_REPLY,
                    default_threshold=Sureness.WEAK,
                    unknown_may=True,
                    audience=Viewers.no_one(),
                )
            ]
        )
    )
    identities = FakeIdentityStore()
    identities.hold_identity(_GUEST)
    engine.tables = tables
    engine.identities = identities
    engine.declared_tools = (TEXT_CALL,)
    return engine, tables


def _invoke(*args: str) -> int:
    return CliRunner().invoke(cli.app, ["permissions", *args]).exit_code


def _lines(output: StringIO) -> list[str]:
    return output.getvalue().splitlines()


def test_the_listing_shows_each_kinds_rows(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    assert _invoke("list") == 0

    assert _lines(output) == [
        "send_text reply:",
        "  everyone known, by default: at weak or above",
        "  Unknown: may",
        table_inspection.HOW_TO_ACT,
    ]
    assert engine.calls == [("permission_tables", {})]


def test_an_empty_listing_says_no_kind_is_held(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine = FakeAssistantEngine()
    engine.tables = FakePermissionTableStore()
    _wire(monkeypatch, engine)

    assert _invoke("list") == 0

    assert _lines(output) == [table_inspection.NO_TABLES]


def test_add_makes_the_owners_own_row_at_the_default_rows_threshold(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    """ADR-0418 §2: ``add`` is ``add_row`` alone, one write; ``set`` is the one way to a
    threshold."""
    engine, tables = _engine()
    _wire(monkeypatch, engine)

    assert _invoke("add", "send_text", "reply", "me") == 0

    table = asyncio.run(tables.table(_REPLY))
    assert table is not None
    owners = [one for one in table.rows if one.subject == OWNER_PERSON_ID]
    assert [one.threshold for one in owners] == [Sureness.WEAK]
    assert engine.calls == [("add_row", {"kind": _REPLY, "speaker": OWNER_PERSON_ID})]
    (shown,) = _lines(output)
    assert shown.startswith("Made: you: at weak or above (row ")


def test_add_takes_no_threshold(monkeypatch: pytest.MonkeyPatch) -> None:
    """A row at a threshold in one atomic step needs a change to ``add_row``; until then
    ``add`` refuses a threshold rather than making the row in two writes."""
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    assert _invoke("add", "send_text", "reply", "me", "--threshold", "confirmed") == 2
    assert engine.calls == []


def test_set_and_remove_name_the_speaker_as_typed(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine, tables = _engine()
    _wire(monkeypatch, engine)

    assert _invoke("add", "send_text", "reply", _GUEST) == 0
    assert _invoke("set", "send_text", "reply", _GUEST, "normal") == 0
    assert _invoke("remove", "send_text", "reply", _GUEST) == 0

    table = asyncio.run(tables.table(_REPLY))
    assert table is not None
    assert {one.subject for one in table.rows} == {ANY_KNOWN_SPEAKER, UNKNOWN}
    assert [name for name, _ in engine.calls] == ["add_row", "set_row_threshold", "remove_row"]
    assert all(arguments["speaker"] == _GUEST for _, arguments in engine.calls)
    assert any(one.startswith("Removed: person:guest: at normal") for one in _lines(output))


def test_defaults_set_the_default_row_and_whether_unknown_may(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine, tables = _engine()
    _wire(monkeypatch, engine)

    assert _invoke("defaults", "send_text", "reply", "none", "may-not") == 0

    table = asyncio.run(tables.table(_REPLY))
    assert table is not None
    assert table.rows == ()
    assert engine.calls == [
        (
            "set_default_rows",
            {"kind": _REPLY, "default_threshold": None, "unknown_may": False},
        )
    ]
    del output


@pytest.mark.parametrize(
    ("args", "said"),
    [
        (("add", "send_email", "any", "me"), "no tool this hub declares has that kind"),
        (("add", "send_text", "reply", "person:nobody"), "the hub knows no one by that"),
        (("remove", "send_text", "reply", "me"), "no row stands for that speaker"),
        (("defaults", "send_text", "reply", "normal", "may"), "never stricter than Unknown's"),
    ],
)
def test_a_refusal_is_said_and_exits_as_an_error(
    monkeypatch: pytest.MonkeyPatch, output: StringIO, args: tuple[str, ...], said: str
) -> None:
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    assert _invoke(*args) == 1

    (line,) = _lines(output)
    assert line.startswith("Refused: ")
    assert said in line
    assert line.endswith("Nothing was changed.")


@pytest.mark.parametrize("threshold", ["none", "strong", "high"])
def test_a_threshold_a_row_cannot_hold_is_a_usage_error(
    monkeypatch: pytest.MonkeyPatch, threshold: str
) -> None:
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    assert _invoke("set", "send_text", "reply", "me", threshold) == 2
    assert engine.calls == []


@pytest.mark.parametrize(
    "args",
    [
        ("add", "send_text", "reply", "alice"),
        ("set", "send_text", "reply", "alice", "normal"),
        ("remove", "send_text", "reply", "alice"),
    ],
    ids=["add", "set", "remove"],
)
def test_a_speaker_that_is_no_identifier_is_a_usage_error_before_anything_is_sent(
    monkeypatch: pytest.MonkeyPatch, args: tuple[str, ...]
) -> None:
    """A speaker neither ``me`` nor of ADR-0417 §3:1's scheme is told as a usage error, the
    engine never opened, rather than raised past the command."""
    opened: list[None] = []

    async def opening() -> AssistantEngine:
        opened.append(None)
        raise AssertionError

    monkeypatch.setattr(cli, "load_settings", Settings)
    monkeypatch.setattr(cli, "configure_logging", lambda _settings: None)
    monkeypatch.setattr(cli, "_open_engine", opening)

    result = CliRunner().invoke(cli.app, ["permissions", *args])

    assert result.exit_code == 2
    assert "SPEAKER" in result.output
    assert opened == []


# --- a kind's stated audience (ADR-0420 §3:9, ADR-0444 §4) -------------------------


@pytest.mark.parametrize(
    ("typed", "audience", "said"),
    [
        ("me,person:guest", Viewers.named([OWNER_PERSON_ID, _GUEST]), "you, person:guest"),
        ("anyone", Viewers.anyone(), "anyone"),
        ("providers", Viewers.named(["group:common-providers"]), "the common providers"),
        ("group:household", Viewers.named(["group:household"]), "group:household"),
    ],
    ids=["people", "anyone", "providers", "group"],
)
def test_audience_sets_a_kinds_stated_audience_as_named(
    monkeypatch: pytest.MonkeyPatch,
    output: StringIO,
    typed: str,
    audience: Viewers,
    said: str,
) -> None:
    """ADR-0444 §4:1, §4:3: ``set_kind_audience`` alone, one write, a group as named."""
    engine, tables = _engine()
    _wire(monkeypatch, engine)

    assert _invoke("audience", "send_text", "reply", "--viewers", typed) == 0

    table = asyncio.run(tables.table(_REPLY))
    assert table is not None
    assert table.audience == audience
    assert engine.calls == [("set_kind_audience", {"kind": _REPLY, "audience": audience})]
    assert _lines(output) == [f"Set: its calls may put something in front of {said}"]


def test_audience_no_one_is_the_starting_value_and_already_so(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    assert _invoke("audience", "send_text", "reply", "--viewers", "no-one") == 0

    assert engine.calls == [("set_kind_audience", {"kind": _REPLY, "audience": Viewers.no_one()})]
    assert _lines(output) == ["Already so. Nothing was changed."]


@pytest.mark.parametrize(
    ("args", "said"),
    [
        (("send_email", "any", "--viewers", "me"), "no tool this hub declares has that kind"),
        (
            ("send_text", "reply", "--viewers", "me,person:nobody"),
            "the hub knows no person by an identifier the audience names",
        ),
    ],
    ids=["unknown_kind", "unknown_viewer"],
)
def test_an_audience_refusal_is_said_and_exits_as_an_error(
    monkeypatch: pytest.MonkeyPatch, output: StringIO, args: tuple[str, ...], said: str
) -> None:
    engine, tables = _engine()
    _wire(monkeypatch, engine)

    assert _invoke("audience", *args) == 1

    (line,) = _lines(output)
    assert line.startswith("Refused: ")
    assert said in line
    assert line.endswith("Nothing was changed.")
    table = asyncio.run(tables.table(_REPLY))
    assert table is not None
    assert table.audience == Viewers.no_one()


def test_an_audience_on_a_kind_the_hub_holds_no_table_for_is_refused(
    monkeypatch: pytest.MonkeyPatch, output: StringIO
) -> None:
    engine, _ = _engine()
    engine.tables = FakePermissionTableStore()
    _wire(monkeypatch, engine)

    assert _invoke("audience", "send_text", "reply", "--viewers", "anyone") == 1

    (line,) = _lines(output)
    assert "the hub holds no table for that kind yet" in line


@pytest.mark.parametrize("typed", ["", " , ", "no-one,me", "anyone,me", "alice"])
def test_an_audience_that_names_nothing_or_mixes_its_words_is_a_usage_error(
    monkeypatch: pytest.MonkeyPatch, typed: str
) -> None:
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    assert _invoke("audience", "send_text", "reply", "--viewers", typed) == 2
    assert engine.calls == []


@pytest.mark.parametrize(
    ("typed", "audience"),
    [
        ("no-one,no-one", Viewers.no_one()),
        ("anyone, anyone", Viewers.anyone()),
        ("me,me", Viewers.named([OWNER_PERSON_ID])),
    ],
    ids=["no-one", "anyone", "me"],
)
def test_a_word_named_twice_counts_once(
    monkeypatch: pytest.MonkeyPatch, typed: str, audience: Viewers
) -> None:
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    assert _invoke("audience", "send_text", "reply", "--viewers", typed) == 0
    assert engine.calls == [("set_kind_audience", {"kind": _REPLY, "audience": audience})]


def test_an_audience_naming_nothing_says_the_words_it_takes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(
        cli.app, ["permissions", "audience", "send_text", "reply", "--viewers", " , "]
    )

    assert result.exit_code == 2
    assert "no-one" in result.output
    assert engine.calls == []


def test_audience_takes_viewers_and_nothing_else(monkeypatch: pytest.MonkeyPatch) -> None:
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    assert _invoke("audience", "send_text", "reply") == 2
    assert engine.calls == []
