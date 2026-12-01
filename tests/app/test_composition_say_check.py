"""The composition root's check for everyone in a work's say: counting, as composed.

ADR-0397 §7:1: the root fixes the mode at :data:`~ai_assistant.app.composition.SAY_CHECK_MODE`,
which this build sets to counting, and constructs the authorizer with it; the engine hands
each round what the worked-out check reads, once (§2:1). The owner's own words in their own
chat, with nothing outside, write no ``say_check_counted`` event (§7's evidence).

**Nothing here opens a socket.** Every case builds over the hashing embedder and closes what
it built.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from phases_composition_support import REPLY, build_phased, wired_phases
from structlog.testing import capture_logs

from ai_assistant.app import composition
from ai_assistant.core.types import OWNER_PERSON_ID, Say
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.say_check import SAY_CHECK_COUNTED, SayCheckMode, WouldCarry

if TYPE_CHECKING:
    from pathlib import Path

    from ai_assistant.core.types import Sight
    from ai_assistant.orchestration.authorizer import RoundAuthorization, RoundToAuthorize

pytestmark = pytest.mark.anyio


def test_this_build_counts() -> None:
    """§7:1: the build that adds the check counts; a later build switches it."""
    assert composition.SAY_CHECK_MODE is SayCheckMode.COUNT


async def test_the_owners_reply_is_handed_what_it_reads_and_writes_no_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§2:1, §7:2: the authorizer is built counting, each round is handed the say, level and
    would-be authority its activation's state holds, and the owner's reply into their own
    chat is sent as today with nothing counted."""
    handed: list[RoundToAuthorize] = []
    authorize = AuthorizingStage.authorize

    async def recording(
        self: AuthorizingStage, given: RoundToAuthorize, *, sight: Sight
    ) -> RoundAuthorization:
        handed.append(given)
        return await authorize(self, given, sight=sight)

    monkeypatch.setattr(AuthorizingStage, "authorize", recording)
    built = build_phased(tmp_path, monkeypatch)
    await built.engine.start()
    try:
        assert wired_phases(built.engine)._authorizing.say_check is SayCheckMode.COUNT
        conversation = await built.start_conversation()
        with capture_logs() as logs:
            await built.say("Hello?", conversation)
        answered = await built.answered(conversation)
    finally:
        await built.engine.aclose()

    assert answered == [REPLY]
    assert handed
    for given in handed:
        read = given.say_check
        assert read is not None
        assert read.say == Say.owner()
        assert read.carries == WouldCarry(persons=(OWNER_PERSON_ID,))
    assert logs, "the turn's logs are captured"
    assert [one for one in logs if one["event"] == SAY_CHECK_COUNTED] == []
