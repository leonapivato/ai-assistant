"""A task's firing under the swap: the zone it is told in, and its window read again.

Lane PI-b3b's pins of the pre-review's findings on a task's firing, driven through the engine
as production composes it (``test_the_profiles_parts._Hub``, the check and the cut deciding):

- **B-B1, ADR-0457 §5:5 by its condition** (§5's note: "A task's firing's input and the
  schedule's window render times as well ... §5:5 reaches them by its condition"). A firing's
  work starts at its task's privacy (ADR-0412 §7:2), and its sight's ``covers`` bound is that
  privacy (ADR-0449 §4:1), so its sight holds the person's zone's part only where the part's
  privacy covers the task's. Where it does not, neither the firing's input nor the schedule's
  window names the zone. ``main`` named it in both.
- **A-B2, ADR-0455 §5:2 and row X6 for a task's firing.** Once understanding's ask answers,
  the re-run's start reads the firing's lineage and the episodes its input links to again
  through the re-run's sight, which holds no ``covers`` bound, bounded to what the first read
  could have held, and the window, the links and planning's place are made from that read.
  ``main`` read it once with no ``covers`` bound, so the re-run was shown the lineage whole.

Each case was driven on this branch only; ``main`` is read, never run.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
from phases_support import processing
from story_support import OWNER_ONLY, episode
from task_support import activation, seams, spawn_effect
from test_engine import AT
from test_phases_task_scheduler import _until_scheduled
from test_the_profiles_parts import ALONE, ANYONES, ZONE, _Hub
from test_the_swap_rereads import ASKING, _Understanding
from understanding_support import STATED_PROPOSAL

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ChannelIdentity,
    DueNow,
    Placement,
    ProfileField,
    RecordedTextInput,
    TaskSpawn,
    converted_score,
)
from ai_assistant.orchestration.phase_path import PhasePath
from ai_assistant.testing.scores import OWNERS_SAY

if TYPE_CHECKING:
    from ai_assistant.core.types import EpisodicMemory, Score
    from ai_assistant.orchestration.planning import PlaceItem

pytestmark = pytest.mark.anyio

#: What the person said in the work that set the task, which the lineage's start line briefs.
PARENT_SAID: Final = "Book the canoe for the weekend."
#: How the lineage's start line reads where the work's sight does not hold the parent's episode.
NOT_TO_BE_READ: Final = "Start: an activation whose episode is not to be read"


def _seen_lineages(monkeypatch: pytest.MonkeyPatch) -> list[tuple[PlaceItem, ...]]:
    """The schedule's window each firing's phases began with, in order."""
    seen: list[tuple[PlaceItem, ...]] = []
    begin = PhasePath.begin_task

    def recording(self: PhasePath, **given: Any) -> Any:
        seen.append(tuple(given["lineage"]))
        return begin(self, **given)

    monkeypatch.setattr(PhasePath, "begin_task", recording)
    return seen


async def _fire(hub: _Hub, parent: str, *, privacy: Placement) -> EpisodicMemory:
    """A task the owner set in the work ``parent``, at ``privacy``, due now, fired once."""
    spawned = await hub.harness.plans.write_scheduled_task(
        TaskSpawn(
            id=f"task:{activation()}",
            requesters=(OWNER_PERSON_ID,),
            setting_connection=None,
            when=DueNow(),
            instruction="check the canoe booking",
            set_in=ChannelIdentity(channel_type="conversation", instance_id="c-1"),
            set_at=AT - timedelta(hours=1),
            score=converted_score(OWNERS_SAY, LOWERS_NOTHING, privacy),
        ),
        spawn_effect(parent, at=AT - timedelta(hours=1)),
        match=None,
        replace_any=True,
        chain_limit=10,
        pending_limit=50,
    )
    assert spawned.task is not None
    await hub.harness.engine.start()
    try:
        (fired,) = await _until_scheduled(hub.harness, 1)
    finally:
        await hub.harness.engine.aclose()
    return fired


async def _parent(hub: _Hub, *, placement: Placement) -> str:
    """The frozen episode of the work that set the task, at ``placement``; its activation."""
    parent = activation()
    await hub.store.add(
        episode(parent, at=AT - timedelta(hours=1), text=PARENT_SAID, placement=placement)
    )
    return parent


# --- B-B1: ADR-0457 §5:5 reaches a firing's input and the schedule's window ------------------


@pytest.mark.parametrize(
    ("part", "named"),
    [
        pytest.param(ALONE, False, id="part-at-the-owner-alone"),
        pytest.param(ANYONES, True, id="part-at-anyone"),
    ],
)
async def test_b_b1_a_firing_names_the_zone_only_where_its_sight_would_hold_its_part(
    part: Score, *, named: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pre-review B-B1; ADR-0457 §5:5 by its condition, §5's note.

    The owner's task at anyone (set in a place set to anyone, as ``test_adr_0461_in_draft_…``
    has it for a listing), and the person's zone set by a part at the owner alone: the firing's
    sight, its ``covers`` bound the task's privacy, anyone, would not hold the part, so the
    zone it would read is the hub's, not the person's. Its input, built by the push before the
    work is admitted (decided from the stamps, ``Engine._zone_told``), and the schedule's
    window it is shown (the same zone and the same decision) are each
    told in the person's zone with no zone named (the input's due time, the start line's
    time). ``main`` named the zone in both. A part at anyone, which that sight holds: named,
    as built."""
    seen = _seen_lineages(monkeypatch)
    hub = await _Hub(task_scheduler=seams()).part(ProfileField.TIME_ZONE, ZONE, part)
    parent = await _parent(hub, placement=Placement())

    fired = await _fire(hub, parent, privacy=Placement())

    payload = processing(fired).trigger.payload
    assert isinstance(payload, RecordedTextInput)
    assert "due " in payload.text, "the premise: the input renders a time"
    assert (ZONE in payload.text) is named
    (lineage,) = seen
    assert lineage[0].text.startswith("Start, in "), "the premise: the start line renders a time"
    assert PARENT_SAID in lineage[0].text
    for item in lineage:
        assert (ZONE in item.text) is named, item.text
    assert (ZONE in hub.understood()) is named


# --- A-B2: ADR-0455 §5:2 and row X6 for a task's firing -----------------------------------------


async def test_a_b2_after_the_ask_a_firings_lineage_and_links_are_read_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pre-review A-B2; ADR-0455 §5:2 and §5's note, row X6, for a task's firing.

    The owner's task at anyone, set by a work whose episode is at the owner alone: the
    firing's first pass, through its sight's ``covers`` bound (anyone), holds neither the
    parent's episode nor the link to it, so its window's start line reads as one not to be
    read. Understanding asks; the owner's work at anyone answers (``ask_answers``), and at
    the re-run's start the lineage and its links are read again through the re-run's sight,
    so the second pass's understanding, its episode window and planning's place window are
    shown the parent's start and its episode. ``main``: one read, no ``covers`` bound, so
    every pass was shown it. Without the read again the second pass shows what the first did."""
    seen = _seen_lineages(monkeypatch)
    model = _Understanding(ASKING, STATED_PROPOSAL)
    hub = _Hub(task_scheduler=seams(), model=model)
    parent = await _parent(hub, placement=OWNER_ONLY)

    fired = await _fire(hub, parent, privacy=Placement())

    work = processing(fired)
    assert work.rerun is not None, "the premise: the ask re-ran the work"
    (lineage,) = seen
    # ADR-0457 §4:5 (the pre-review's A-n3): the first read does not hold the parent's
    # episode, so its lineage names no start, as though it were never written.
    assert not lineage[0].text.startswith("Start"), "the premise: the first read leaves it out"
    first_pass, second_pass = model.shown(work.activation_id)
    assert NOT_TO_BE_READ not in first_pass
    assert PARENT_SAID not in first_pass
    assert NOT_TO_BE_READ not in second_pass
    assert PARENT_SAID in second_pass
    # Planning's place window, from the read again, links the start to the parent's episode,
    # and the episode window holds it, the link read again.
    briefing = hub.briefing()
    assert NOT_TO_BE_READ not in briefing
    place = _section(briefing, "## Stimulus origin knowledge")
    assert PARENT_SAID in place
    assert 'episode="E1"' in place
    assert PARENT_SAID in _section(briefing, "## Short-term memory")


def _section(rendered: str, heading: str) -> str:
    """The text under ``heading`` in a rendered input, up to the next heading."""
    return rendered.split(f"{heading}\n", 1)[1].split("\n#", 1)[0]
