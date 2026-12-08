"""``assistant place``, ``provider`` and ``person`` (ADR-0420 §8:1, §8:8, §8:12; ADR-0429 §3:4).

The command line is the only caller of the owner's acts on places, providers and trust
marks in this build. ``place list`` shows each place with its kind, its audience, its
carrier and its starting viewers; ``place set <place> --viewers ...`` sets a place's
starting viewers and ``place audience <place> --viewers ...`` its audience, ``me`` naming
the owner, ``providers`` the common providers and ``anyone`` anyone. ``provider create``,
``link``, ``members``, ``trust`` and ``untrust`` are the five provider commands, and
``person create --email ... --telegram ...`` makes a person with no access. The hub
decides everything: a refusal is said in the command's words, with a non-zero exit, and
changes nothing.
"""

from __future__ import annotations

import asyncio
from typing import Final

import pytest
from typer.testing import CliRunner

from ai_assistant.core.config import Settings
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    OWNER_PERSON_ID,
    Account,
    LinkActHow,
    ThingKey,
    ThingKind,
    Viewers,
)
from ai_assistant.interfaces import cli
from ai_assistant.testing import (
    FakeAssistantEngine,
    FakeConversationStore,
    FakeIdentityStore,
)
from ai_assistant.testing.scores import OWNERS_STAMPS

_LINE: Final = "telegram:cli-line"
_SENSOR: Final = "door_sensor:front"
_DEFAULT: Final = Viewers.named((OWNER_PERSON_ID, COMMON_PROVIDERS_GROUP_ID))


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
    engine.identities = FakeIdentityStore()
    started = asyncio.run(engine.chat.start(score=OWNERS_STAMPS))
    return engine, f"conversation:{started.id}"


def _stored(engine: FakeAssistantEngine) -> dict[str, tuple[Viewers, Viewers | None]]:
    return {
        one.place: (one.starting_viewers, one.audience)
        for one in asyncio.run(engine.place_settings.export())
    }


def _unwrapped(output: str) -> str:
    """The output with the console's wrapping undone: each continuation joined back."""
    return output.replace("\n↳ ", " ")


def _flat(output: str) -> str:
    """The output as one line of words, the console's wrapping and spacing undone."""
    return " ".join(output.replace("\n↳ ", " ").split())


def _calls(engine: FakeAssistantEngine) -> list[str]:
    return [name for name, _ in engine.calls]


def _entity(engine: FakeAssistantEngine) -> str:
    made = asyncio.run(engine.create_entity())
    assert made.record_id is not None
    return made.record_id


def _link_of(engine: FakeAssistantEngine, connection: str) -> tuple[str, LinkActHow]:
    assert engine.identities is not None
    held = asyncio.run(
        engine.identities.find_link(Account(kind="connection", identifier=connection))
    )
    assert held is not None
    return held.person_id, held.act.how


# --- place ------------------------------------------------------------------------------


def test_place_list_shows_each_place_its_audience_carrier_and_starting_viewers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§8:2, §8:3, ADR-0424 §3: a place with no record is a default chat."""
    engine, conversation = _engine()
    asyncio.run(engine.place_settings.set_starting_viewers(_SENSOR, Viewers.anyone()))
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["place", "list"])

    assert result.exit_code == 0, result.output
    assert _unwrapped(result.output).splitlines()[:12] == [
        f"{conversation} (conversation)",
        "  Audience: you",
        "  Carried by: the assistant itself",
        "  Starting viewers: you, the common providers",
        f"{_SENSOR} (door_sensor)",
        "  Audience: anyone",
        "  Carried by: a service no entity is linked to yet",
        "  Starting viewers: anyone",
        f"{_LINE} (telegram)",
        "  Audience: you",
        "  Carried by: a service no entity is linked to yet",
        "  Starting viewers: you, the common providers",
    ]
    assert _calls(engine) == ["places"]


@pytest.mark.parametrize(
    ("typed", "viewers"),
    [
        pytest.param("me", Viewers.named((OWNER_PERSON_ID,)), id="sensitive"),
        pytest.param("me,providers", _DEFAULT, id="default-chat"),
        pytest.param("anyone", Viewers.anyone(), id="anyone"),
    ],
)
def test_place_set_sets_the_starting_viewers_and_says_so(
    monkeypatch: pytest.MonkeyPatch, typed: str, viewers: Viewers
) -> None:
    """§8:1, §8:6, ADR-0424 §3:3: the words name the owner, the providers or anyone."""
    engine, conversation = _engine()
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["place", "set", conversation, "--viewers", typed])

    assert result.exit_code == 0, result.output
    assert _flat(result.output).startswith(
        f"Done. What is said in {conversation} may now be seen by"
    )
    assert _stored(engine) == {conversation: (viewers, None)}


def test_place_set_refuses_viewers_that_leave_the_audience_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§8:4: the hub refuses; the command says so and changes nothing."""
    engine, _ = _engine()
    entity = _entity(engine)
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["place", "set", _LINE, "--viewers", entity])

    assert result.exit_code != 0
    assert result.output.startswith("Refused:")
    assert "Nothing was changed." in result.output
    assert _stored(engine) == {}


def test_place_set_refuses_what_is_not_a_place_before_asking_the_hub(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["place", "set", "no-separator", "--viewers", "me"])

    assert result.exit_code != 0
    assert "is not a place" in result.output
    assert "set_starting_viewers" not in _calls(engine)


@pytest.mark.parametrize("typed", ["", "anyone,me", "person:someone"])
def test_place_set_takes_only_viewers_it_can_name(
    monkeypatch: pytest.MonkeyPatch, typed: str
) -> None:
    """``--viewers``: one or more words or identifiers; ``anyone`` alone."""
    engine, conversation = _engine()
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["place", "set", conversation, "--viewers", typed])

    assert result.exit_code != 0
    assert _stored(engine) == {}


def test_place_audience_sets_the_audience_inside_the_starting_viewers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§8:1: a place with no record keeps the starting viewers it was read at."""
    engine, conversation = _engine()
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["place", "audience", conversation, "--viewers", "me"])

    assert result.exit_code == 0, result.output
    assert _unwrapped(result.output).startswith(f"Done. The audience of {conversation} is now you.")
    assert _stored(engine) == {conversation: (_DEFAULT, Viewers.named((OWNER_PERSON_ID,)))}


def test_place_audience_refuses_one_outside_the_starting_viewers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§8:4: on a sensitive chat, anyone is outside its starting viewers."""
    engine, conversation = _engine()
    asyncio.run(
        engine.set_starting_viewers(conversation, viewers=Viewers.named((OWNER_PERSON_ID,)))
    )
    before = _stored(engine)
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["place", "audience", conversation, "--viewers", "anyone"])

    assert result.exit_code != 0
    assert result.output.startswith("Refused:")
    assert _stored(engine) == before


# --- provider ---------------------------------------------------------------------------


def test_provider_create_and_link_make_the_lines_carrier(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§8:8: an entity, then its link to the line's connection by the owner's command."""
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    made = CliRunner().invoke(cli.app, ["provider", "create"])
    assert made.exit_code == 0, made.output
    entity = made.output.split("The new entity is ")[1].split(".")[0].strip()

    linked = CliRunner().invoke(cli.app, ["provider", "link", entity, _LINE])

    assert linked.exit_code == 0, linked.output
    assert _link_of(engine, _LINE) == (entity, LinkActHow.COMMAND)


def test_provider_link_refuses_a_connection_the_hub_does_not_hold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine, _ = _engine()
    entity = _entity(engine)
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["provider", "link", entity, "account:not-held"])

    assert result.exit_code != 0
    assert result.output.startswith("Refused:")


def test_provider_members_sets_the_common_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    """§8:9: the common providers unless ``--group`` names another."""
    engine, _ = _engine()
    first, second = _entity(engine), _entity(engine)
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["provider", "members", first, second])

    assert result.exit_code == 0, result.output
    assert engine.identities is not None
    group = asyncio.run(engine.identities.group(COMMON_PROVIDERS_GROUP_ID))
    assert group is not None
    assert set(group.members) == {first, second}


def test_provider_trust_and_untrust_make_and_withdraw_the_owners_mark(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§8:12: the owner's own mark."""
    engine, _ = _engine()
    entity = _entity(engine)
    _wire(monkeypatch, engine)
    assert engine.identities is not None

    trusted = CliRunner().invoke(cli.app, ["provider", "trust", entity])
    assert trusted.exit_code == 0, trusted.output
    assert asyncio.run(engine.identities.trusted_by(OWNER_PERSON_ID)) == (entity,)

    untrusted = CliRunner().invoke(cli.app, ["provider", "untrust", entity])
    assert untrusted.exit_code == 0, untrusted.output
    assert asyncio.run(engine.identities.trusted_by(OWNER_PERSON_ID)) == ()


def test_provider_trust_of_an_entity_the_hub_holds_none_of_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(cli.app, ["provider", "trust", "entity:" + "e" * 32])

    assert result.exit_code != 0
    assert result.output.startswith("Refused:")


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(["provider", "trust", "entity:hub"], id="trust-the-hub"),
        pytest.param(["provider", "untrust", "person:owner"], id="untrust-a-person"),
        pytest.param(["provider", "members", "typo"], id="a-member-of-no-scheme"),
        pytest.param(["provider", "link", "typo", "telegram:x"], id="link-no-entity"),
        pytest.param(["provider", "link", "entity:hub", "telegram:x"], id="link-the-hub"),
        pytest.param(
            ["place", "set", "telegram:cli-line", "--viewers", "me,person:" + "c" * 32],
            id="another-person",
        ),
        pytest.param(
            ["place", "audience", "telegram:cli-line", "--viewers", "person:" + "c" * 32],
            id="an-audience-of-another-person",
        ),
    ],
)
def test_an_argument_the_hub_refuses_before_any_read_is_said_as_a_refusal(
    monkeypatch: pytest.MonkeyPatch, argv: list[str]
) -> None:
    """The review's finding on tree ``259716040ea0``: no traceback, a refusal, no change."""
    engine, _ = _engine()
    _wire(monkeypatch, engine)
    assert engine.identities is not None
    before = asyncio.run(engine.identities.export())

    result = CliRunner().invoke(cli.app, argv)

    assert result.exit_code != 0
    assert result.exception is None or isinstance(result.exception, SystemExit)
    assert _flat(result.output).startswith("Refused:")
    assert "Nothing was changed." in _flat(result.output)
    assert asyncio.run(engine.identities.export()) == before
    assert _stored(engine) == {}


# --- person (ADR-0429 §3:4) -------------------------------------------------------------


def test_person_create_makes_a_person_with_each_address_linked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§3:1, §3:4: by the owner's command, each address linked and lowered to Unknown."""
    engine, _ = _engine()
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(
        cli.app,
        ["person", "create", "--email", "robin@example.invalid", "--telegram", "777001"],
    )

    assert result.exit_code == 0, result.output
    person = _flat(result.output).split("The new person is ")[1].split(" ")[0].rstrip(".")
    assert engine.identities is not None
    held = asyncio.run(engine.identities.identity(person))
    assert held is not None
    assert held.created_by == OWNER_PERSON_ID
    assert [(one.account, one.act.how) for one in held.links] == [
        (Account(kind="email", identifier="robin@example.invalid"), LinkActHow.COMMAND),
        (Account(kind="telegram", identifier="777001"), LinkActHow.COMMAND),
    ]
    assert all(one.standing_lowerings for one in held.links)


def test_person_create_refuses_an_address_already_linked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§3:3: ``already_linked``, said in the command's words, nothing changed."""
    engine, _ = _engine()
    asyncio.run(engine.create_person([Account(kind="email", identifier="robin@example.invalid")]))
    assert engine.identities is not None
    before = asyncio.run(engine.identities.export())
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(
        cli.app, ["person", "create", "--email", "robin@example.invalid", "--telegram", "7"]
    )

    assert result.exit_code != 0
    assert _flat(result.output) == (
        "Refused: an address you named is already linked. Nothing was changed."
    )
    assert asyncio.run(engine.identities.export()) == before


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(["person", "create"], id="no-address"),
        pytest.param(["person", "create", "--email", " "], id="a-blank-address"),
    ],
)
def test_person_create_refuses_what_names_no_address(
    monkeypatch: pytest.MonkeyPatch, argv: list[str]
) -> None:
    """§3:2: one address at least, none blank; a refusal, no traceback, no change."""
    engine, _ = _engine()
    _wire(monkeypatch, engine)
    assert engine.identities is not None
    before = asyncio.run(engine.identities.export())

    result = CliRunner().invoke(cli.app, argv)

    assert result.exit_code != 0
    assert result.exception is None or isinstance(result.exception, SystemExit)
    assert _flat(result.output).startswith("Refused:")
    assert "Nothing was changed." in _flat(result.output)
    assert asyncio.run(engine.identities.export()) == before


def test_place_set_names_a_person_with_no_access(monkeypatch: pytest.MonkeyPatch) -> None:
    """ADR-0429 §5:1, §5:3: a person the hub holds may be named among the viewers."""
    engine, conversation = _engine()
    made = asyncio.run(
        engine.create_person([Account(kind="email", identifier="robin@example.invalid")])
    )
    assert made.record_id is not None
    _wire(monkeypatch, engine)

    result = CliRunner().invoke(
        cli.app, ["place", "set", conversation, "--viewers", f"me,providers,{made.record_id}"]
    )

    assert result.exit_code == 0, result.output
    named = Viewers.named((OWNER_PERSON_ID, COMMON_PROVIDERS_GROUP_ID, made.record_id))
    assert _stored(engine) == {conversation: (named, None)}
