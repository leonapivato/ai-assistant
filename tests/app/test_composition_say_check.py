"""The composition root's check for everyone in a work's say: deciding, as composed.

ADR-0397 §7:1: the root fixes the mode at :data:`~ai_assistant.app.composition.SAY_CHECK_MODE`
and constructs the authorizer with it; the engine hands each round what the check reads,
once (§2:1). This build switches it to deciding (§7:6). The owner's own words in their own
chat, with nothing outside, are checked for the owner at the level they were said at, their
reply is sent as before, and no ``say_check_counted`` event is written, the count having
stopped with the switch.

**Nothing here opens a socket.** Every case builds over the hashing embedder and closes what
it built.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from phases_composition_support import REPLY, build_phased, wired_phases
from structlog.testing import capture_logs

from ai_assistant.app import composition
from ai_assistant.core.types import OWNER_PERSON_ID, Sureness, lowest_sureness
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.say_check import SayCheckMode

if TYPE_CHECKING:
    from pathlib import Path

    from ai_assistant.core.types import Sight
    from ai_assistant.orchestration.authorizer import RoundAuthorization, RoundToAuthorize

pytestmark = pytest.mark.anyio


def test_this_build_decides() -> None:
    """§7:1, §7:6: the build that added the check counted; this one switches it."""
    assert composition.SAY_CHECK_MODE is SayCheckMode.DECIDE


async def test_the_owners_reply_is_handed_what_it_reads_and_writes_no_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§2:1, §7:6: the authorizer is built deciding, each round is handed the requesters and
    the score ADR-0418 §6's check reads (ADR-0441 §4:1), the owner at the sureness they said
    it at, and the owner's reply into their own chat is sent as before, with nothing
    counted: no counting arm is left to count (ADR-0441 §8:1)."""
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
        assert wired_phases(built.engine)._authorizing.say_check is SayCheckMode.DECIDE
        conversation = await built.start_conversation()
        with capture_logs() as logs:
            await built.say("Hello?", conversation)
        answered = await built.answered(conversation)
    finally:
        await built.engine.aclose()

    assert answered == [REPLY]
    assert handed
    for given in handed:
        assert given.requesters == (OWNER_PERSON_ID,)
        assert given.score is not None
        assert lowest_sureness(given.score, OWNER_PERSON_ID) is Sureness.NORMAL
    assert logs, "the turn's logs are captured"
    assert [one for one in logs if one["event"] == "say_check_counted"] == []
