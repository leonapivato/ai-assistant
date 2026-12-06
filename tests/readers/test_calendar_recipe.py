"""The calendar reader's operator recipe, held to the identifiers it names (#1022).

:mod:`ai_assistant.readers.calendar`'s module docstring is the deployment recipe for
this reader: the ``vdirsyncer`` pairing, the setting that configures the source, and the
grant. The upcoming-event producer it once armed is removed while ADR-0416 stands
(§3:1, §5:1), so it arms no unprompted contact. Nothing
asserted it, and a docstring is exactly where a rename lands without a failure — the
identifier moves, the prose keeps naming the old one, and every check this project runs
still passes.

**It is not a hypothetical.** A false claim about a duration parser shipped green in
this very docstring — it said the settings took ISO-8601 durations only, and
``00:05:00`` is accepted too — and only a review round caught it.

What is pinned here is the **mechanically checkable half**: every setting, reader
identity and grant scope the recipe spells is one the code actually defines, and the
setting its steps turn on is still named. The
prose's *truth* — that a step does what it says — is not reachable this way and is
not attempted; ADR-0093 §7's own tests carry that. The pin is deliberately written
against the identifiers rather than against sentences, because #887 may yet move
these recipes into a docs tree and the identifiers are the half that survives intact.
"""

from __future__ import annotations

import re
from typing import Final

import pytest

from ai_assistant.core.config import Settings
from ai_assistant.orchestration.disclosure import UPCOMING_NOTIFICATION_CLASS as NOTIFICATION_CLASS
from ai_assistant.readers import calendar
from ai_assistant.readers.calendar import CALENDAR_READER_NAME
from ai_assistant.wire import GRANTABLE_SCOPES

#: The recipe under test. A module with no docstring is the one failure this file
#: cannot report as a missing identifier, so it is asserted before anything reads it.
RECIPE: Final = calendar.__doc__ or ""

#: The environment prefix every setting on this deployment is read under.
PREFIX: Final = str(Settings.model_config["env_prefix"])

#: The settings whose absence would leave the recipe unable to configure what it
#: describes: the file to read. The upcoming-event producer's cadence and lead are
#: removed with it while ADR-0416 stands (§3:1, §5:1), so the recipe names neither.
#: Named as *fields*, so a rename fails here rather than being renamed in one place
#: and left standing in the prose.
ARMED: Final = ("calendar_reader_path",)

#: The producer's two settings, which the recipe must no longer name (ADR-0416 §5:1).
REMOVED: Final = ("calendar_upcoming_interval", "calendar_upcoming_lead")


def test_the_reader_carries_a_recipe_at_all() -> None:
    """The precondition every other case here reads through.

    A module whose docstring was emptied would pass every "names only real
    identifiers" check below vacuously, which is the one way this file could report
    a green for a recipe that had stopped existing.
    """
    assert "vdirsyncer" in RECIPE
    assert "Deploying it" in RECIPE


def test_every_setting_the_recipe_names_is_one_the_configuration_defines() -> None:
    """A renamed field must not leave an operator typing a variable nothing reads.

    An unknown ``ASSISTANT_*`` variable is not refused at load — it is simply not
    read — so a recipe naming a stale one arms nothing and reports nothing, which is
    the failure mode this direction of the check exists for.
    """
    named = sorted(set(re.findall(rf"{PREFIX}[A-Z0-9_]+", RECIPE)))
    fields = {f"{PREFIX}{field.upper()}" for field in Settings.model_fields}

    assert named, "the recipe names settings; a version that named none has lost them"
    assert set(named) <= fields, (
        f"named by the recipe and not defined: {sorted(set(named) - fields)}"
    )


@pytest.mark.parametrize("field", ARMED)
def test_the_recipe_still_names_each_setting_its_steps_turn_on(field: str) -> None:
    """The other direction: a setting the recipe stopped naming is a step nobody can take."""
    assert Settings.model_fields[field] is not None, "the roster here is over real fields"
    assert f"{PREFIX}{field.upper()}" in RECIPE


def test_the_recipe_names_the_reader_by_its_real_identifier() -> None:
    """The identifier the recipe's grant is performed against.

    A grant keys on the reader's declared identity and never on the path (ADR-0097
    §1), so ``assistant grant <source>`` in the recipe is only correct while this word
    matches the constant. The recipe no longer tells anyone to raise the producer's
    class: nothing produces one while ADR-0416 stands (§3:1, §5:1).
    """
    assert f"assistant grant {CALENDAR_READER_NAME}" in RECIPE
    assert f"assistant tune --class {NOTIFICATION_CLASS}" not in RECIPE


@pytest.mark.parametrize("field", REMOVED)
def test_the_recipe_names_neither_of_the_removed_producers_settings(field: str) -> None:
    """ADR-0416 §5:1: the producer is removed, and no setting arms it."""
    assert field not in Settings.model_fields
    assert f"{PREFIX}{field.upper()}" not in RECIPE


def test_every_scope_the_recipe_offers_is_one_a_new_grant_may_name() -> None:
    """ADR-0133 §6's obligation applied to the recipe that tells an operator what to type.

    Every ``--scope`` the recipe spells has to be a use a new grant may name — a
    member of :data:`~ai_assistant.wire.GRANTABLE_SCOPES`, which since ADR-0294 §4 is
    ``GrantScope`` less ``INGEST``: a stale one is a command that fails at the door,
    and the two the recipe walks through — ``facet`` and the ``notify`` it does not
    back-fill — are the whole of what arming unprompted contact needs.
    """
    offered = set(re.findall(r"--scope (\w+)", RECIPE))
    admitted = {scope.value for scope in GRANTABLE_SCOPES}

    assert offered, "the recipe walks an operator through granting; it names scopes"
    assert offered <= admitted, f"offered and not admitted: {sorted(offered - admitted)}"


def test_the_recipe_offers_no_reach_raise() -> None:
    """Every class ships at ``hold`` (ADR-0130 §6), and with the producer removed while
    ADR-0416 stands (§3:1, §5:1) no class is produced from this source, so the recipe
    offers no raise to perform."""
    assert re.findall(r"--reach (\w+)", RECIPE) == []
