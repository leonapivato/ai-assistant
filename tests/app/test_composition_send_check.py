"""The composition root's check of a send: deciding, as composed (ADR-0396 §9:1, §9:4).

The root fixes the mode at :data:`~ai_assistant.app.composition.SEND_CHECK_MODE`, which this
build sets to deciding, and constructs the authorizer with it; the engine attaches each
place's audience as its kind declares it. A reply into the owner's own chat, set to anyone
included, passes the check and writes no count: its audience is its kind's, the owner, and
every mark the owner's work carries takes in the owner (§4:2, §4's closing note), a chat set
to anyone's first turn carrying anyone (ADR-0394 §3:3).

**Nothing here opens a socket.** Every case builds over the hashing embedder and closes what
it built.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from phases_composition_support import REPLY, build_phased, wired_phases
from structlog.testing import capture_logs

from ai_assistant.app import composition
from ai_assistant.core.types import PeopleSet, converted_viewers
from ai_assistant.orchestration import place_acts
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.send_check import SEND_CHECK_COUNTED, SendCheckMode

if TYPE_CHECKING:
    from pathlib import Path

    from ai_assistant.core.types import Sight
    from ai_assistant.orchestration.authorizer import RoundAuthorization, RoundToAuthorize

pytestmark = pytest.mark.anyio


def test_this_build_decides() -> None:
    """§9:1, §9:4: the build that added the check counted; this one switches it."""
    assert composition.SEND_CHECK_MODE is SendCheckMode.DECIDE


async def test_the_authorizer_is_built_deciding_and_the_audiences_attached(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§9:1, §3: the one value the authorizer is constructed with, and each place's
    audience as its kind declares it, the line's chat's a card's."""
    built = build_phased(tmp_path, monkeypatch)
    try:
        phases = wired_phases(built.engine)
        assert phases._authorizing._deciding is True
        assert phases._audience is place_acts.audience_of
        assert phases._card_line == PeopleSet.owner()
    finally:
        await built.engine.aclose()


async def test_a_reply_into_the_owners_chat_set_to_anyone_writes_no_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """§4's closing note, §9:2: the round is handed its message's audience, its place's
    kind's and never its start level, the mark its work keeps, and the home's people of the
    owner's records; the reply passes the check and is sent, and nothing is counted."""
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
        conversation = await built.start_conversation()
        await built.engine.set_starting_viewers(
            f"conversation:{conversation}", viewers=converted_viewers(PeopleSet.anyone())
        )
        with capture_logs() as logs:
            await built.say("Hello?", conversation)
        answered = await built.answered(conversation)
    finally:
        await built.engine.aclose()

    assert answered == [REPLY]
    texts: list[Any] = [one for given in handed for one in given.call_messages]
    assert [one.audience for one in texts] == [PeopleSet.owner()]
    # ADR-0394 §3:3: a first turn in a chat set to anyone, shown nothing narrower, carries
    # its floor, anyone, as its mark.
    assert handed
    assert all(given.mark == PeopleSet.anyone() for given in handed)
    assert all(given.writes_for == PeopleSet.owner() for given in handed)
    assert all(given.card_line == PeopleSet.owner() for given in handed)
    assert logs, "the turn's logs are captured"
    assert [one for one in logs if one["event"] == SEND_CHECK_COUNTED] == []
