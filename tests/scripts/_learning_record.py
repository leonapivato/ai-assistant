"""Observer files for the learning lane's and the overview's tests (ADR-0333 §5:8).

The observer is removed while ADR-0416 stands (§3:1, §5:1), so nothing in the package
writes an observer file any more; a record still holds the ones written before. These are
such files, kept in ``learning_record/``: the ones the observer itself wrote over the
canonical fakes, its model routes scripted, with ADR-0314's own store as its sink, on the
build before it was removed. The activations' own files are written here, as understanding and
the controller write them. No live model is called and no hub is contacted.

The record holds four episodes the observer learned from, oldest first:

- ``a-kept``: two findings, one a memory created and one framing kept nothing of, and a
  third proposal the scout's labels did not resolve, dropped;
- ``a-skipped``: nothing to read, so its attempt's end entry alone;
- ``a-retried``: a scout call that failed, then a second attempt that framed an occasion,
  placed against the memory ``a-kept`` created, which is about the user too
  (ADR-0346 §6:1-§6:2);
- ``a-alone``: a memory created, and no file of its own in the record (§5:6).

The first three also have their own activation's file, as understanding writes it, so
the overview can show each one's input.
"""

from __future__ import annotations

import asyncio
import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

from ai_assistant.core.types import DiagnosticEntry, DiagnosticKind, DiagnosticSource
from ai_assistant.evaluation.diagnostic_record import FileDiagnosticRecord

#: The instant the observer files were written at: each episode occurred some minutes
#: before it, and each own file starts there.
AT: Final = datetime(2026, 10, 18, 12, 0, tzinfo=UTC)

#: Where the kept observer files are, one per episode.
OBSERVER_FILES: Final = Path(__file__).resolve().parent / "learning_record"

#: What each episode's user said, and so what its own file shows as its input.
SAID: Final = {
    "a-kept": "I prefer window seats when I fly, and I am vegetarian these days.",
    "a-skipped": "",
    "a-retried": "Remind me that the dentist moved to Thursdays.",
    "a-alone": "My sister Imogen lives in Lisbon.",
}

#: The scout's claims, by the episode they come from.
KEPT_CLAIM: Final = "The user prefers window seats."
NOT_KEPT_CLAIM: Final = "The user is vegetarian."
EVIDENCE_CLAIM: Final = "The user's dentist appointments are on Thursdays."
ALONE_CLAIM: Final = "The user's sister Imogen lives in Lisbon."

#: Why framing kept nothing of the vegetarian finding, in its own words.
NOT_KEPT_NOTE: Final = "Said in passing about these days; not a lasting preference yet."

_BIG_FILE: Final = 8 * 1024 * 1024


def _own(activation_id: str, minutes: int) -> list[DiagnosticEntry]:
    """The activation's own file, as understanding and the controller write it."""
    start = AT - timedelta(minutes=minutes)
    payload = {
        "input": {"received_as": "the message the user just sent", "text": SAID[activation_id]}
    }
    rows: list[tuple[DiagnosticSource, DiagnosticKind, int, dict[str, Any]]] = [
        (
            DiagnosticSource.UNDERSTANDING,
            DiagnosticKind.GIVEN,
            10,
            {
                "messages": [
                    {"role": "system", "content": "instruction", "name": None},
                    {"role": "user", "content": json.dumps(payload), "name": None},
                ]
            },
        ),
        (DiagnosticSource.UNDERSTANDING, DiagnosticKind.RETURNED, 900, {"reply": "{}"}),
        (
            DiagnosticSource.CONTROLLER,
            DiagnosticKind.STEP,
            950,
            {
                "stage": "end",
                "due": "nothing_due",
                "started_at": (start + timedelta(milliseconds=950)).isoformat(),
                "ended_at": (start + timedelta(milliseconds=950)).isoformat(),
                "outcome": "done",
            },
        ),
    ]
    return [
        DiagnosticEntry(
            activation_id=activation_id,
            source=source,
            kind=kind,
            recorded_at=start + timedelta(milliseconds=ms),
            body=body,
        )
        for source, kind, ms, body in rows
    ]


async def _learn(directory: Path) -> None:
    record = FileDiagnosticRecord(directory=directory, file_bytes=_BIG_FILE)
    minutes = {"a-kept": 40, "a-skipped": 30, "a-retried": 20}
    for name, age in minutes.items():
        for entry in _own(name, age):
            await record.write(entry)
    for kept in sorted(OBSERVER_FILES.iterdir()):
        shutil.copyfile(kept, directory / kept.name)


def write_learning(directory: Path) -> Path:
    """The four episodes' observer files, and three of their own files, in ``directory``.

    Args:
        directory: The record's directory; created where missing.

    Returns:
        The directory.
    """
    directory.parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(_learn(directory))
    return directory
