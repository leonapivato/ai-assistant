"""ADR-0326 §4:2's test, for ADR-0364 §10:6: a file the release before the kept *looking for* wrote.

``tests/planning/legacy/plans-before-request-looking-for.db`` was written by the previous
release's own ``SqlitePlanStore`` (the build at ``7e96d3c09``, the code the live hub runs,
at the label ``19``), through its public members alone, never by hand-built SQL. It holds
three approval requests for ``person:owner``, each with the effect record that wrote it:

- ``q-before-search``, a ``web_search``, approved, its ticket held, its outcome pushed to
  ``act-before-search-approval``, with no *looking for*, which that release did not keep;
- ``q-before-email``, an ``email`` from ``user`` marked ``exact``, approved, its ticket
  held, which ADR-0364 §8:6 reads as the ``send_email`` it translates to;
- ``q-before-pin``, a ``pin`` carrying its wording, pending, with a card whose buttons
  carry ``tok-before-pin``.

A request's call's ``looking_for`` is left out of a dump where it is unset, so each stored
request validates unchanged: the upgrade is the empty one ADR-0326 §4's note names, and
the label stays ``19``. The head opens a copy, writes nothing to open it, and reads every
record back as it was, each request serialising to the bytes the file holds. The opened
file then holds a search's request carrying its *looking for*, which outlives a reopen.

This build's open moves the label on to ``21``: the step past 19 rewrites a scheduled
task's row alone (ADR-0368 §6:3), and the file holds none; the step past 20 gives each
answered request's answer who tapped, the request's person at no recorded level (ADR-0377
§4:3), which each request read back carries, and nothing else moves.
"""

from __future__ import annotations

import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import pytest

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "plans-before-request-looking-for.db"

#: When the previous release wrote the first request, and when the head opens the file.
_WROTE_AT: Final = datetime(2026, 11, 1, 12, tzinfo=UTC)

_REQUESTS: Final = ["q-before-search", "q-before-email", "q-before-pin"]


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """A copy of the file the previous release wrote, so the fixture itself never changes."""
    target = tmp_path / "plans.db"
    shutil.copyfile(_FIXTURE, target)
    return target


def _label(path: Path) -> str:
    with sqlite3.connect(path) as conn:
        (value,) = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
    return str(value)


def _stored_requests(path: Path) -> list[str]:
    """The requests the file holds, as the bytes it holds them in, in the order written."""
    with sqlite3.connect(path) as conn:
        return [
            str(data)
            for (data,) in conn.execute("SELECT data FROM approval_requests ORDER BY written_seq")
        ]


def test_the_fixture_is_the_previous_releases_file() -> None:
    """Labelled 19, the requests the docstring names, and no request keeping a looking for."""
    assert _label(_FIXTURE) == "19"
    stored = _stored_requests(_FIXTURE)
    assert len(stored) == len(_REQUESTS)
    assert all('"looking_for"' not in data for data in stored)
