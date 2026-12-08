"""The composition root's store of place settings (ADR-0393 §3:1, §3:6).

The store is opened on every hub, on its own file in the data directory, owner-only
(ADR-0004 §4), handed to the engine and closed with the other stores. Opening it writes
nothing: a place with no record has its audience as its start level (§3:2). The engine's
two acts on a place read and write it, so a level the owner sets survives a restart.

**Nothing here opens a socket.** Every case builds over the hashing embedder and closes
what it built.
"""

from __future__ import annotations

import stat
from typing import TYPE_CHECKING, Final

import pytest

from ai_assistant.app import build_engine
from ai_assistant.app.composition import PLACE_SETTINGS_FILENAME
from ai_assistant.core.config import EmbedderKind, Settings
from ai_assistant.core.types import (
    APPROVALS_CONNECTION,
    COMMON_PROVIDERS_GROUP_ID,
    OWNER_PERSON_ID,
    SCHEDULE_CONNECTION,
    PeopleSet,
    PlaceCarrier,
    PlaceView,
    Viewers,
    converted_viewers,
)
from ai_assistant.permissions import SqlitePlaceSettingsStore

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.anyio

_OWNER: Final = Viewers.named((OWNER_PERSON_ID,))
#: A place with no record: its audience with the common providers (ADR-0424 §3:1).
_DEFAULT: Final = Viewers.named((OWNER_PERSON_ID, COMMON_PROVIDERS_GROUP_ID))


async def test_the_store_is_opened_on_every_hub_owner_only_and_empty(tmp_path: Path) -> None:
    """§3:1: its own file, owner-only; the start writes no record (§3:2)."""
    engine = build_engine(Settings(embedder=EmbedderKind.HASHING), data_dir=tmp_path)
    try:
        listed = await engine.places()
    finally:
        await engine.aclose()

    path = tmp_path / PLACE_SETTINGS_FILENAME
    assert path.is_file()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    store = SqlitePlaceSettingsStore(path=path)
    try:
        assert await store.export() == ()
    finally:
        store.close()
    # A bare hub holds the schedule and the approvals, and no conversation yet.
    assert listed == (
        PlaceView(
            place=APPROVALS_CONNECTION,
            kind="approvals",
            audience=_OWNER,
            carrier=PlaceCarrier.hub(),
            starting_viewers=_DEFAULT,
        ),
        PlaceView(
            place=SCHEDULE_CONNECTION,
            kind="task_scheduler",
            audience=_OWNER,
            carrier=PlaceCarrier.hub(),
            starting_viewers=_DEFAULT,
        ),
    )


async def test_a_level_the_owner_sets_survives_a_restart(tmp_path: Path) -> None:
    """§3:6 through the engine the root builds: the store it opens is the one it writes."""
    settings = Settings(embedder=EmbedderKind.HASHING)
    first = build_engine(settings, data_dir=tmp_path)
    try:
        await first.set_starting_viewers(
            SCHEDULE_CONNECTION, viewers=converted_viewers(PeopleSet.anyone())
        )
    finally:
        await first.aclose()

    again = build_engine(settings, data_dir=tmp_path)
    try:
        listed = {one.place: one for one in await again.places()}
    finally:
        await again.aclose()

    assert listed[SCHEDULE_CONNECTION].starting_viewers == Viewers.anyone()
    assert listed[APPROVALS_CONNECTION].starting_viewers == _DEFAULT
