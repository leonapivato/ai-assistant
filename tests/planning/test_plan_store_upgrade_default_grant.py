"""ADR-0326 §4:2's test, for ADR-0380 §3:2: a plan store the release before the default grant wrote.

``tests/planning/legacy/plans-before-adr-0380.db`` was written by the previous release's
own ``SqlitePlanStore`` (the build at ``522da83f3``, at the label ``19``), through its
public members alone, never by hand-built SQL. It holds two approval requests for
``person:owner``, each with the effect record that wrote it and each holding by value
the declaration that build declared, which had no default grant:

- ``q-before-email``, a ``send_email``, pending;
- ``q-before-pin``, a ``pin_memory``, approved by a tap, its ticket held.

A declaration with no default grant leaves the field out of its dump, so each stored
request validates unchanged: the upgrade is the empty one ADR-0326 §4's note names, and
the label stays ``19``. The head opens a copy, reads every request back as it was, each
declaration with no default grant (ADR-0380 §3:1), and a request it then writes holds the
declaration this build declares, default grant and all.

This build's open moves the label on to ``21``: the step past 19 rewrites a scheduled
task's row alone (ADR-0368 §6:3), and the file holds none; the step past 20 gives each
answered request's answer who tapped, the request's person at no recorded level (ADR-0377
§4:3), which each request read back carries, and nothing else moves.
"""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path
from typing import Final

import pytest

pytestmark = pytest.mark.integration

_FIXTURE: Final = Path(__file__).parent / "legacy" / "plans-before-adr-0380.db"


_REQUESTS: Final = ["q-before-email", "q-before-pin"]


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
    """Labelled 19, the requests the docstring names, and no declaration with a grant."""
    assert _label(_FIXTURE) == "19"
    stored = _stored_requests(_FIXTURE)
    assert len(stored) == len(_REQUESTS)
    assert all('"default_grant"' not in data for data in stored)
