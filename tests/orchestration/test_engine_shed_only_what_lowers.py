"""A work sheds only what would lower it, through the engine (ADR-0406 §2, §7).

Driven over a chat turn in the owner's chat at the owner's start level, recall finding what
its first run finds, with the cut's mode and the check's both deciding, as the composition
root builds them (``test_engine_rerun_grounds_decide``'s harness). A search's episode holds
anyone's voice alone, at none (ADR-0407 §5:2):

- **The owner continuing the search** (§7's web-search row): the first pass links it, so
  the cut holds anyone's voice, and a memory naming the owner at weak is kept on every pass,
  with no re-run.
- **The owner's unrelated request after it** (§7's row, the guard): no link, so the cut is
  the owner at normal alone, and the search's episode is shed by one re-run on the people
  limb; the work then runs and writes as the owner at normal, as built.

The owner's own chat with nothing from outside re-runs nothing and is shown alike in every
build (``test_engine_rerun_grounds_decide``), the guard's first case.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from phases_support import processing
from story_support import OWNER_ONLY, episode
from structlog.testing import capture_logs
from test_engine_rerun_grounds_decide import (
    CONTINUES_THE_SEARCH,
    SEARCHED,
    _Chat,
    _events,
    _reran,
)
from understanding_support import STATED_PROPOSAL

from ai_assistant.core.types import RecordHome, Say, Sureness
from ai_assistant.orchestration.cut import GROUNDS_RERAN, CutMode
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.scores import rescored

if TYPE_CHECKING:
    from ai_assistant.core.types import EpisodicMemory

pytestmark = pytest.mark.anyio

#: A memory naming the owner at weak, which recall finds beside the search.
WEAK: Final = {"placement": OWNERS_SCORE, "say": Say.owner(), "level": Sureness.WEAK}


async def _after_a_search(*, continuing: bool) -> _Chat:
    """The owner's chat after a web search whose episode holds anyone's voice alone, and a
    memory naming the owner at weak; the request continues the search, or does not."""
    reply = CONTINUES_THE_SEARCH if continuing else STATED_PROPOSAL
    chat = _Chat(CutMode.DECIDE, decides=True, reply=reply)
    held = episode(SEARCHED, text="camping trip at Riverside", placement=OWNER_ONLY)
    # The search's episode is anyone's voice alone, at none, so of the shared things: the
    # owner's home would add the owner's stamp to it (issue #4067; the final round's
    # adversarial 8 on tree ``d8db10566bc8``).
    search = rescored(held, home=RecordHome.shared(), say=Say.a_stranger(), level=Sureness.NONE)
    assert (search.say, search.level, search.home) == (
        Say.a_stranger(),
        Sureness.NONE,
        RecordHome.shared(),
    )
    await chat.store.add(search)
    return await chat.holding("m-weak", "camping trip: bring the blue tent", **WEAK)


async def test_the_owner_continuing_a_search_keeps_the_owner_at_weak_and_re_runs_nothing() -> None:
    """§2:1, §7's web-search row: the cut is the owner at normal and anyone's voice, so the
    weak memory and the search are kept on the one pass and in planning, and nothing
    re-runs; the work holds the owner at weak with anyone (ADR-0406 §3:1). Built, it re-ran
    on the strength limb without the weak memory."""
    chat = await _after_a_search(continuing=True)

    with capture_logs() as logs:
        written: EpisodicMemory = await chat.turn()

    record = processing(written)
    (version,) = record.understanding
    assert [one.id for one in version.story_links] == [SEARCHED]
    assert _reran(record) == 0
    assert record.rerun is None
    assert len(chat.model.calls) == 1
    for words in ("blue tent", "Riverside"):
        assert words in chat.understood(0)
        assert words in chat.briefing
    assert not _events(logs, GROUNDS_RERAN)
    assert (written.say, written.level) == (Say.owner_with_a_stranger(), Sureness.WEAK)


async def test_the_owner_s_unrelated_request_after_a_search_still_sheds_it_once() -> None:
    """§2:2, §7's unrelated-request row, the guard: the cut holds no anyone's voice, so the
    search's episode, holding it, and the weak memory are below the cut; one re-run on both
    limbs, the second pass and planning shown neither, and the work runs and writes as the
    owner at normal alone, as built."""
    chat = await _after_a_search(continuing=False)

    with capture_logs() as logs:
        written = await chat.turn()

    record = processing(written)
    assert _reran(record) == 1
    assert record.rerun is not None
    for words in ("blue tent", "Riverside"):
        assert words in chat.understood(0)
        assert words not in chat.understood(1)
        assert words not in chat.briefing
    (event,) = _events(logs, GROUNDS_RERAN)
    assert (event["grounds"], event["say"], event["cut_level"]) == (
        ["say", "level"],
        "owner",
        "normal",
    )
    assert await chat.replied() == [(Say.owner(), Sureness.NORMAL)]
    assert (written.say, written.level) == (Say.owner(), Sureness.NORMAL)
