"""A command's viewers are required on the wire, and the hub fills none in (ADR-0443 §6:3).

ADR-0420 §9:2 and ADR-0443 §2:2: thirteen ``AssistantEngine`` members take ``viewers``
keyword-only and required, with no default, and the wire carries them from the person.
The surface's mapping is read off the Protocol (``wire/surface.py``), so the requirement is
too: a request that leaves out an argument its method declares no default for is a frame
the hub cannot call the engine with, refused as one it cannot decode, before the engine is
reached (ADR-0084 §3), and nothing is written.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from person_model_contract import PERSON_BUDGET, PERSON_LIMIT, fact, person_model_stores
from test_client_contract import serving

from ai_assistant.orchestration.person_block import PersonBlocks
from ai_assistant.testing import FakeAssistantEngine
from ai_assistant.wire import ENVELOPE_RESERVE_BYTES
from ai_assistant.wire.errors import HubUnavailableError, UndecodableFrameError
from ai_assistant.wire.server import _decode_arguments
from ai_assistant.wire.surface import required

if TYPE_CHECKING:
    from pathlib import Path

#: The thirteen members ADR-0443 §2's table names.
THE_THIRTEEN: Final = (
    "create_story",
    "link_story",
    "unlink_story",
    "merge_stories",
    "split_story",
    "add_story_note",
    "move_story_members",
    "set_profile_field",
    "pin_memory",
    "unpin_memory",
    "remove_style_mark",
    "accept_person_suggestion",
    "dismiss_person_suggestion",
)


@pytest.mark.parametrize("method", THE_THIRTEEN)
def test_each_of_the_thirteen_requires_its_viewers_on_the_wire(method: str) -> None:
    """§2:2: required with no default, read off the Protocol rather than transcribed."""
    assert "viewers" in required(method)


def test_an_argument_with_a_default_stays_one_a_request_may_leave_out() -> None:
    """ADR-0085 §10: an absent argument with a default is the engine's to fill."""
    assert required("set_profile_field") == {"person_id", "field", "viewers"}
    assert required("split_story") == {"story_id", "members", "viewers"}


def test_a_request_without_its_viewers_is_one_the_hub_cannot_decode() -> None:
    """§6:3: refused before the engine is called, naming what it left out."""
    with pytest.raises(UndecodableFrameError, match="leaves out arguments it requires"):
        _decode_arguments("pin_memory", {"person_id": "person:owner", "memory_id": "m:diet"})


async def test_a_hub_sent_a_save_without_its_viewers_writes_nothing(tmp_path: Path) -> None:
    """§6:3, ADR-0420 §9:2: the hub hangs up on the frame and fills no viewers in."""
    people, memory = person_model_stores()
    backing = FakeAssistantEngine(max_payload_bytes=PERSON_LIMIT)
    backing.episode_memory = memory
    backing.person_blocks = PersonBlocks(store=people, memory=memory, budget_chars=PERSON_BUDGET)
    await memory.add(fact("m:diet", "Eats no meat."))

    async with serving(
        backing, tmp_path / "hub.sock", max_frame_bytes=PERSON_LIMIT + ENVELOPE_RESERVE_BYTES
    ) as client:
        # Past the client's own check, as a peer that did not make it would send it.
        with pytest.raises(HubUnavailableError):
            await client._call("pin_memory", person_id="person:owner", memory_id="m:diet")

    assert backing.calls == []
    assert (await people.export()).pins == ()
