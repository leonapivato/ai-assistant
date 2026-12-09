"""Rows decide inside the built check (ADR-0418 §10:2, §6's table, §6:9, §6:14).

:func:`~ai_assistant.orchestration.permission_check.check_call` reads, for each one the
check runs for, the row :func:`~ai_assistant.core.types.read_row` gives on the call's
kind, a person at the run's level (``none`` read as Unknown, ``strong`` as ``normal``),
Unknown for a member of anyone, and no row for no one, and maps it onto ADR-0379 §3:1's
outcomes. :func:`~ai_assistant.orchestration.permission_check.check_confirmed` checks a
ticket's call for its tapper at ``confirmed``, beside the built condition that the tap
arrived at ``normal`` or above (the coordinator's ruling on method for lane R).
"""

from __future__ import annotations

from datetime import UTC, datetime
from itertools import count
from typing import Final

import pytest

from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    SOLE_KIND,
    UNKNOWN,
    CallCheckKind,
    CallKind,
    CheckedFor,
    CheckOutcome,
    CheckOutcomeKind,
    KindTable,
    Row,
    RowFor,
    Sureness,
    Viewers,
)
from ai_assistant.orchestration.permission_check import (
    TAP_LEVEL_NEEDED,
    CheckSubject,
    check_call,
    check_confirmed,
    checked,
    table_of,
)

_AT: Final = datetime(2026, 12, 6, 9, tzinfo=UTC)
_KIND: Final = CallKind(capability="search_web", name=SOLE_KIND)
_OTHER: Final = CallKind(capability="send_email", name=SOLE_KIND)
_GUEST: Final = "person:guest"
_ids = count(1)


def _row(subject: RowFor, threshold: Sureness | None) -> Row:
    return Row(
        id=f"row:{next(_ids)}",
        kind=_KIND,
        subject=subject,
        threshold=threshold,
        made_by=HUB_ENTITY_ID,
        made_at=_AT,
    )


def _table(*rows: Row) -> KindTable:
    return KindTable(kind=_KIND, rows=rows, audience=Viewers.no_one())


def _you(level: Sureness) -> CheckedFor:
    return CheckedFor.for_person(OWNER_PERSON_ID, level)


_ALLOWED_ON_NO_ROW: Final = CheckOutcome(kind=CheckOutcomeKind.ALLOWED_ON_NO_LINE)
_NO_ROW: Final = CheckOutcome(kind=CheckOutcomeKind.NOT_DONE_NO_GRANT)


def _short(bar: Sureness) -> CheckOutcome:
    return CheckOutcome(kind=CheckOutcomeKind.NEEDS_YES_SHORTFALL, bar=bar)


# --- check_call (§10:2) ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("threshold", "level", "allowed"),
    [
        (Sureness.WEAK, Sureness.WEAK, True),
        (Sureness.WEAK, Sureness.NORMAL, True),
        (Sureness.NORMAL, Sureness.WEAK, False),
        (Sureness.NORMAL, Sureness.NORMAL, True),
        (Sureness.NORMAL, Sureness.STRONG, True),
        (Sureness.CONFIRMED, Sureness.NORMAL, False),
        (Sureness.CONFIRMED, Sureness.STRONG, False),
    ],
)
def test_a_person_meets_the_default_row_at_or_above_its_threshold(
    threshold: Sureness, level: Sureness, allowed: bool
) -> None:
    """§2:11, §6's table: met, allowed on no row; not met, short of the row's threshold,
    ``confirmed`` among the bars (§10:2); ``strong`` read as ``normal``."""
    outcome = check_call(_table(_row(ANY_KNOWN_SPEAKER, threshold)), checked_for=_you(level))

    assert outcome == (_ALLOWED_ON_NO_ROW if allowed else _short(threshold))


def test_a_persons_own_row_is_read_first_and_named() -> None:
    """§2:10, §6:14: an own row allows naming it; the default row is never named."""
    own = _row(OWNER_PERSON_ID, Sureness.WEAK)
    table = _table(own, _row(ANY_KNOWN_SPEAKER, Sureness.CONFIRMED))

    assert check_call(table, checked_for=_you(Sureness.WEAK)) == CheckOutcome(
        kind=CheckOutcomeKind.ALLOWED_ON_MADE_GRANT, line=own.id
    )
    assert check_call(table, checked_for=CheckedFor.for_person(_GUEST, Sureness.STRONG)) == (
        _short(Sureness.CONFIRMED)
    )


def test_an_own_row_above_the_default_holds_its_speaker_short() -> None:
    own = _row(OWNER_PERSON_ID, Sureness.CONFIRMED)
    table = _table(own, _row(ANY_KNOWN_SPEAKER, Sureness.WEAK), _row(UNKNOWN, None))

    assert check_call(table, checked_for=_you(Sureness.NORMAL)) == _short(Sureness.CONFIRMED)


@pytest.mark.parametrize("checked_for", [CheckedFor.anyone(), _you(Sureness.NONE)])
def test_anyones_voice_and_a_person_at_none_read_unknowns_row(checked_for: CheckedFor) -> None:
    """§10:2: a member of anyone, and a person at ``none``, are Unknown, which reads
    Unknown's row or none and never the default row."""
    with_unknown = _table(_row(ANY_KNOWN_SPEAKER, Sureness.WEAK), _row(UNKNOWN, None))
    without = _table(_row(ANY_KNOWN_SPEAKER, Sureness.WEAK))

    assert check_call(with_unknown, checked_for=checked_for) == _ALLOWED_ON_NO_ROW
    assert check_call(without, checked_for=checked_for) == _NO_ROW


def test_no_one_reads_no_row() -> None:
    table = _table(_row(ANY_KNOWN_SPEAKER, Sureness.WEAK), _row(UNKNOWN, None))

    assert check_call(table, checked_for=CheckedFor.no_one()) == _NO_ROW


def test_a_kind_with_no_table_or_no_rows_is_one_nobody_may_call() -> None:
    """ADR-0415 §3:5, ADR-0418 §4:3."""
    assert check_call(None, checked_for=_you(Sureness.STRONG)) == _NO_ROW
    assert check_call(_table(), checked_for=_you(Sureness.STRONG)) == _NO_ROW


def test_no_limit_and_no_grant_that_asks_is_ever_reached() -> None:
    """ADR-0415 §4:10, §4:11: a row has no how and limits nothing."""
    tables = (
        _table(),
        _table(_row(ANY_KNOWN_SPEAKER, Sureness.NORMAL)),
        _table(_row(OWNER_PERSON_ID, Sureness.CONFIRMED), _row(UNKNOWN, None)),
    )
    reached = {
        check_call(table, checked_for=one).kind
        for table in tables
        for one in (
            _you(Sureness.WEAK),
            _you(Sureness.NORMAL),
            CheckedFor.anyone(),
            CheckedFor.no_one(),
        )
    }

    assert not reached & {
        CheckOutcomeKind.NOT_DONE_LIMIT,
        CheckOutcomeKind.NEEDS_YES_WITH_APPROVAL,
    }


# --- check_confirmed (§6:9 inside the built check, §10:2) ------------------------------


def test_a_tickets_call_passes_wherever_the_tapper_reads_a_row() -> None:
    """``confirmed`` meets every row read, a default row at ``confirmed`` included."""
    table = _table(_row(ANY_KNOWN_SPEAKER, Sureness.CONFIRMED))

    assert check_confirmed(table, tapper=_you(Sureness.NORMAL)) == _ALLOWED_ON_NO_ROW


def test_a_tickets_call_rests_on_the_tappers_own_row() -> None:
    own = _row(OWNER_PERSON_ID, Sureness.CONFIRMED)

    assert check_confirmed(_table(own), tapper=_you(Sureness.STRONG)) == CheckOutcome(
        kind=CheckOutcomeKind.ALLOWED_ON_MADE_GRANT, line=own.id
    )


def test_a_tickets_call_is_not_done_where_the_tapper_reads_no_row() -> None:
    table = _table(_row(_GUEST, Sureness.WEAK))

    assert check_confirmed(table, tapper=_you(Sureness.NORMAL)) == _NO_ROW
    assert check_confirmed(None, tapper=_you(Sureness.NORMAL)) == _NO_ROW


@pytest.mark.parametrize("tapper", [CheckedFor.anyone(), CheckedFor.no_one()])
def test_a_tapper_read_as_anyone_or_no_one_reads_no_row(tapper: CheckedFor) -> None:
    table = _table(_row(ANY_KNOWN_SPEAKER, Sureness.WEAK), _row(UNKNOWN, None))

    assert check_confirmed(table, tapper=tapper) == _NO_ROW


@pytest.mark.parametrize("level", [Sureness.NONE, Sureness.WEAK])
def test_a_tap_that_arrived_below_normal_falls_short_whatever_the_row(level: Sureness) -> None:
    """The built condition kept beside §10:2 (ADR-0377 §3:1 as ADR-0413 §4:8 replaces it):
    a tap below ``normal`` passes no row, a row at ``weak`` included."""
    table = _table(_row(ANY_KNOWN_SPEAKER, Sureness.WEAK), _row(UNKNOWN, None))

    assert TAP_LEVEL_NEEDED is Sureness.NORMAL
    assert check_confirmed(table, tapper=_you(level)) == _short(Sureness.NORMAL)


def test_checked_records_each_run_at_the_level_it_came_by() -> None:
    """§10:2: a ticket's run is recorded at the tap's level, never at ``confirmed``."""
    table = _table(_row(ANY_KNOWN_SPEAKER, Sureness.CONFIRMED))
    subject = CheckSubject(runs=(_you(Sureness.NORMAL),))

    made = checked(table, subject=subject, confirmed=True)

    assert made.kind is CallCheckKind.CHECKED
    (run,) = made.runs
    assert run.checked_for == _you(Sureness.NORMAL)
    assert run.outcome == _ALLOWED_ON_NO_ROW
    assert checked(table, subject=subject).runs[0].outcome == _short(Sureness.CONFIRMED)


def test_a_shortfalls_bar_may_be_confirmed() -> None:
    """§10:2, §12: ``CheckOutcome.bar`` admits ``confirmed``, a row's threshold."""
    outcome = CheckOutcome.model_validate({"kind": "needs_yes_shortfall", "bar": "confirmed"})

    assert outcome.bar is Sureness.CONFIRMED


def test_table_of_finds_the_calls_kinds_table_or_none() -> None:
    table = _table()

    assert table_of((table,), _KIND) is table
    assert table_of((table,), _OTHER) is None
    assert table_of((table,), None) is None
