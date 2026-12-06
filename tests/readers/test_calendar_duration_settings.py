"""The duration spellings ``readers/calendar.py``'s deployment note promises.

That note tells an operator, in terms, that every duration setting on this chain
takes "either an ISO-8601 duration or an ``HH:MM:SS`` clock string", that a clock
string is read **from the left as hours**, and that the wrong-by-a-factor-of-sixty
form is dangerous precisely because it *loads*: ``15:00`` on
``ASSISTANT_CALENDAR_WINDOW_PAST`` reaches fifteen **hours** back and nothing
refuses it. Nothing pinned any of that. ``test_calendar_settings.py``'s
one environment-path duration case sets ``PT1H`` — a spelling in which
hours-versus-minutes cannot be got wrong — and every other ``PT`` literal under
``tests/readers/`` is a ``DURATION:`` property inside an ``.ics`` fixture rather
than a settings load.

**The claim is about the loader, so the cases load through the loader.** Each one
puts the text an operator would export into the environment and reads the field
off a real :class:`~ai_assistant.core.config.Settings`, because the subject is what
``ASSISTANT_CALENDAR_WINDOW_PAST=15:00`` does — not what
``timedelta(hours=15)`` does, which is not in doubt and is what a constructor
argument would have asserted.

**This is batch #1283's rule discharged rather than restated.** That batch's
finding was that a prose claim about behaviour goes stale silently: PR #1284
replaced a duration paragraph that had been wrong since PR #1020 (#1063), and PR
#1289 then corrected the *cadence* the replacement derived from it — an
arithmetic slip in the same paragraph, which a pinned ``timedelta`` would have
caught mechanically. The remedy the batch names for a claim worth keeping is to
**test-pin** it, and an independent reviewer raised this gap four times across two
PRs (``minor``, ``major``, ``major``, ``minor``) before it was taken. So the
figures below are asserted as durations rather than as any derived reads-per-day
rate: a derived rate is the thing that went wrong, and it is derived here by the
reader of the failure message instead.

**The refusals are asserted by pydantic's error ``type`` rather than by its
rendered string**, which is the same brittleness one level down and would fail on
a wording change that left every documented behaviour intact. The single
exception is :func:`test_a_bare_number_of_seconds_names_an_identifier_nobody_typed`,
which asserts the word ``day`` — because the note *quotes* that word to an
operator (#981) as the one thing most likely to stop them, so a release that
changed it makes the note wrong and the failure is the signal to rewrite the
paragraph, not a defect to route around.

**Placement.** A module of its own rather than more cases in
``test_calendar_settings.py``: that module's subject is ADR-0093 §7a's
configuration matrix — which states are coherent, which bounds hold — whereas
every case here is about a *spelling* reaching a field. The cases on ADR-0132 §4's
producer settings went with the producer while ADR-0416 stands (§3:1, §5:1). #1287 named
``test_calendar_settings.py`` while the fence was elsewhere; the lane's brief
scopes the remedy to ``tests/readers/`` and leaves the file to whoever took it.

Refs #1287, #1063, #981, #1283, PR #1284, PR #1289.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.config import Settings, load_settings
from ai_assistant.core.errors import ConfigurationError

#: ``Settings.model_config``'s ``env_prefix``, in the case the loader writes it.
_PREFIX: Final = "ASSISTANT_"

#: A source for the jobs below to be armed against. Absolute and never opened —
#: existence is a run-time property under ADR-0093 §7, not a load-time one.
_SOURCE: Final = "/srv/calendars/personal.ics"

#: The setting the note's loading example names, and the one an operator copies.
#: It was ``ASSISTANT_CALENDAR_READER_INTERVAL`` until ADR-0294 §5 retired that
#: field with scheduled ingestion; the past window is the duration on this chain a
#: clock string reaches with no cross-field rule to catch it.
_WINDOW_PAST: Final = f"{_PREFIX}CALENDAR_WINDOW_PAST"


#: Every calendar duration setting a case can vary **on its own**, as
#: ``(variable, field)``. The note quantifies over "every duration setting" on this
#: chain and says the refusal is "the same for every duration setting here", so the
#: spelling cases below run over all of them rather than over the one the note's
#: example happens to name — a promise about a set is not pinned by a case about
#: one member. :func:`test_the_roster_is_every_calendar_duration_setting` keeps it
#: the whole.
_VARIED: Final = [
    pytest.param(f"{_PREFIX}CALENDAR_WINDOW_PAST", "calendar_window_past", id="window-past"),
    pytest.param(f"{_PREFIX}CALENDAR_WINDOW_FUTURE", "calendar_window_future", id="window-future"),
    pytest.param(f"{_PREFIX}CALENDAR_READ_TIMEOUT", "calendar_read_timeout", id="read-timeout"),
]

#: The spellings the note says are accepted, and what each one means. Every value
#: is inside every bound on every duration field on this chain, so a case over this
#: table observes the *parse* and never a range refusal.
_ACCEPTED: Final = [
    pytest.param("PT5M", timedelta(minutes=5), id="iso-five-minutes"),
    pytest.param("00:05:00", timedelta(minutes=5), id="clock-five-minutes"),
    pytest.param("PT15M", timedelta(minutes=15), id="iso-fifteen-minutes"),
    pytest.param("00:15:00", timedelta(minutes=15), id="clock-fifteen-minutes"),
    pytest.param("PT30S", timedelta(seconds=30), id="iso-thirty-seconds"),
    # The one the note calls out. Kept in the same table as its
    # indistinguishable-looking neighbour above, because the pair *is* the claim:
    # two strings four characters apart, sixty times apart in effect.
    pytest.param("15:00", timedelta(hours=15), id="clock-fifteen-hours"),
]

#: The spellings the note says are refused, each at the parse.
_REFUSED: Final = [
    # Two components with no hour field. The note says this is refused outright,
    # which is what makes `15:00` the dangerous one: the near-miss that fails is
    # not the near-miss that loads.
    pytest.param("5:00", id="two-component-clock"),
    # A bare number of seconds, which is the form an operator reaches for first
    # and the one the note warns about by name (#981).
    pytest.param("15", id="bare-fifteen"),
    pytest.param("300", id="bare-three-hundred"),
]


def _armed(monkeypatch: pytest.MonkeyPatch, **assignments: str) -> None:
    """Export a source plus the assignments a case is about.

    Args:
        monkeypatch: The case's own environment.
        assignments: Variable name to the text an operator would write.
    """
    monkeypatch.setenv(f"{_PREFIX}CALENDAR_READER_PATH", _SOURCE)
    for name, value in assignments.items():
        monkeypatch.setenv(name, value)


def _refusals(exc: ValidationError) -> list[str]:
    """Every error's ``type``, which is what a pydantic release keeps stable."""
    return [error["type"] for error in exc.errors()]


# --- what the note says a spelling means (readers/calendar.py) ---------------


@pytest.mark.parametrize(("spelling", "duration"), _ACCEPTED)
@pytest.mark.parametrize(("variable", "field"), _VARIED)
def test_each_documented_spelling_loads_to_the_duration_the_note_states(
    monkeypatch: pytest.MonkeyPatch,
    spelling: str,
    duration: timedelta,
    variable: str,
    field: str,
) -> None:
    """The note's table, asserted through the environment it describes.

    ``PT5M`` and ``00:05:00`` are both five minutes, ``PT30S`` is thirty seconds,
    and ``15:00`` is fifteen **hours** — the clock string read from the left. A
    tokenizer change that made the last of these fifteen minutes would leave the
    documented advice ("write the full ``HH:MM:SS`` and none of that arises")
    solving a problem nobody has while the real one went unmentioned.

    Crossed with every setting the claim is made about, because the claim is made
    about all of them: a regression confined to one field — an alias narrowed, a
    validator added ahead of the parse — would otherwise pass while the note went
    on promising the same behaviour for the rest. Each value here is inside every
    bound on every field in the roster, so what a case observes is the *parse* and
    never a range refusal.
    """
    _armed(monkeypatch, **{variable: spelling})

    assert getattr(Settings(), field) == duration


def test_a_fifteen_hour_window_is_hours_and_is_not_fifteen_minutes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The headline (#1063), as a duration and never as a rate.

    Asserted twice over — what it *is* and what it is not — because the failure
    this guards is an operator reading ``15:00`` as the fifteen minutes they meant,
    and a test that only pinned ``timedelta(hours=15)`` would still pass if the
    field had been renamed out from under the note.

    **As a ``timedelta`` rather than as reads-per-day**, deliberately. PR #1289
    exists because the paragraph derived a cadence figure from this value and
    derived it wrongly; pinning the derived figure here would re-arm exactly that,
    while pinning the duration makes any restatement of the cadence checkable
    against a number the loader actually produced.
    """
    _armed(monkeypatch, **{_WINDOW_PAST: "15:00"})

    window = Settings().calendar_window_past

    assert window == timedelta(hours=15) == timedelta(seconds=54_000)
    assert window != timedelta(minutes=15)


# --- what it refuses, and how the refusal is classified ----------------------


@pytest.mark.parametrize("spelling", _REFUSED)
@pytest.mark.parametrize(("variable", "field"), _VARIED)
def test_a_spelling_the_note_calls_refused_is_refused_at_load(
    monkeypatch: pytest.MonkeyPatch, spelling: str, variable: str, field: str
) -> None:
    """Refused as a *parse*, which is the classification the note leans on.

    ``time_delta_parsing`` says the text never became a duration — as opposed to a
    bound or a cross-field rule, which are refusals of a value that parsed fine.
    The distinction is the note's: it tells an operator that ``15`` is rejected by
    the parser while ``15:00`` is accepted by it and only sometimes caught later,
    and those two sentences are true of different code.

    **Exactly one error**, which is the assertion that does the work on a nullable
    field — its annotation is a union, so a parse that reported one error per member
    would be a different operator experience for the same mistake, and the note
    describes one. The producer's nullable interval is held to it below.
    """
    _armed(monkeypatch, **{variable: spelling})

    with pytest.raises(ValidationError) as refusal:
        Settings()

    assert _refusals(refusal.value) == ["time_delta_parsing"]
    assert refusal.value.errors()[0]["loc"] == (field,)


def test_a_bare_number_of_seconds_names_an_identifier_nobody_typed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#981's message, quoted to the operator and therefore pinned.

    This is the one case here that asserts rendered text, and it is deliberate. The
    note promises an operator a "parse error naming a ``"day"`` identifier nobody
    typed" and attributes it to pydantic — so the word is a documented observable
    rather than an implementation detail, and a release that changes it makes the
    note wrong. A failure here is the signal to rewrite that sentence, not a defect
    in this chain.
    """
    _armed(monkeypatch, **{_WINDOW_PAST: "15"})

    with pytest.raises(ValidationError, match="day"):
        Settings()


def test_a_parse_refusal_reaches_an_operator_as_a_configuration_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``load_settings`` is the seam a hub start actually uses (ADR-0083 §5).

    Every case above constructs ``Settings`` directly, which is where the parse
    happens; this one asserts the wrapping, so a misspelled duration is a
    stay-down deployment fault with a legible class rather than a ``ValidationError``
    escaping through the composition root.
    """
    _armed(monkeypatch, **{_WINDOW_PAST: "5:00"})

    with pytest.raises(ConfigurationError, match="invalid configuration"):
        load_settings()


# --- the roster is the whole of what "every duration setting" means ----------


def test_the_roster_is_every_calendar_duration_setting() -> None:
    """A calendar duration added later fails here rather than going unpinned.

    The note's promise is universally quantified — "every duration setting takes
    either an ISO-8601 duration or an ``HH:MM:SS`` clock string" — so a module that
    pinned a hand-written list would answer that promise for as long as the list
    happened to be complete and silently stop the day it was not. The set is
    therefore read off :class:`Settings` itself and compared, which makes the
    quantifier the test's subject instead of the author's memory.
    """
    durations = {
        name
        for name, field in Settings.model_fields.items()
        if name.startswith("calendar_") and field.annotation in (timedelta, timedelta | None)
    }
    roster = {str(case.values[1]) for case in _VARIED}

    assert roster == durations
