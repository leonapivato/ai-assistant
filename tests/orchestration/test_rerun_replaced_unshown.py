"""What no model is shown of what a work's re-run replaced (ADR-0404 §3).

The episode look-up's full view of a re-run episode shows no version its re-run replaced and
says how many were (§3:1); an episode whose pass ended before its second pass recorded a
version is shown as built (§2:2). Planning's news shows no meaning of a running work from the
moment its re-run is found owed until its second pass records a version (§3:2). The owner's
own inspection still lists every version (§3:3).
"""

from __future__ import annotations

import asyncio
import io
import json
from dataclasses import dataclass, replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from rich.console import Console
from test_activation_state import _admitted
from test_planning import _AT, _episode
from test_planning_episode_lookups import _read, _shown

from ai_assistant.core.episode_encoding import project_episode
from ai_assistant.core.types import (
    ActivationRecall,
    ActivationRerun,
    ActivationUnderstanding,
    EpisodicMemory,
    PeopleSet,
    RecallCue,
    RecallOutcome,
    UnclearPoint,
    UnderstandingProducer,
    reach_score,
)
from ai_assistant.interfaces import episode_inspection
from ai_assistant.orchestration.activation_state import CURRENT_ACTIVATION, ActivationScope
from ai_assistant.orchestration.bound_stores import BoundStores
from ai_assistant.orchestration.cut import Block, BlockKind, TakenCut, handed_understanding
from ai_assistant.orchestration.disclosure import UnboundedAudienceSupply
from ai_assistant.orchestration.phase_path import PhasePath
from ai_assistant.orchestration.planning import full_view_parts

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

FIRST: Final = "the first pass's meaning, shown the search"
SECOND: Final = "the second pass's meaning"
GAP: Final = "which campsite the search found"
FOUND_NOTHING: Final = ActivationRecall(
    outcome=RecallOutcome.NOTHING_FOUND, cues=(RecallCue.ACTIVATION_INPUT,)
)


def _version(version: int, meaning: str, *, unclear: bool = False) -> ActivationUnderstanding:
    return ActivationUnderstanding(
        version=version,
        recorded_at=_AT,
        producer=UnderstandingProducer.INTERPRETATION,
        meaning=meaning,
        unclear=(UnclearPoint(gap=GAP, readings=("Riverside",)),) if unclear else (),
        score=reach_score(None),
    )


def _re_run(*versions: ActivationUnderstanding, replaced: int = 1) -> EpisodicMemory:
    """A frozen episode whose work re-ran, replacing its first ``replaced`` versions."""
    stored = _episode("activation:reran")
    processing = stored.processing_record
    assert processing is not None
    whole = processing.model_copy(
        update={
            "understanding": versions,
            "understanding_omitted": None,
            "rerun": ActivationRerun(recall=FOUND_NOTHING, replaced=replaced),
        }
    )
    return stored.model_copy(update={"processing_record": whole})


#: A re-run episode: the first pass's version, then the second pass's.
RE_RUN: Final = (_version(1, FIRST, unclear=True), _version(2, SECOND))


# --- §3:1: the episode look-up's full view ----------------------------------------------------


async def test_a_re_run_episode_s_full_view_says_how_many_were_replaced_and_shows_none() -> None:
    """§3:1: the replaced version, its meaning and its unclear points among it, is not
    shown; one line says how many were replaced; the second pass's is shown as built."""
    read = _read(_re_run(*RE_RUN))

    value, _ = await _shown("read_episode", {"full": read}, owner_records=True)

    rendered = json.dumps(value)
    assert FIRST not in rendered
    assert GAP not in rendered
    assert value["understood_then"] == SECOND
    assert value["replaced_understanding"] == "1 version of understanding replaced"
    assert {"understood": SECOND, "version": 2} in value["parts"]
    assert not any("understood" in part and part["version"] == 1 for part in value["parts"])


async def test_the_count_names_every_replaced_version_the_record_holds() -> None:
    """Two versions of a first pass, one after a join, are both replaced and counted."""
    read = _read(
        _re_run(_version(1, FIRST), _version(2, "a join's"), _version(3, SECOND), replaced=2)
    )

    value, _ = await _shown("read_episode", {"full": read}, owner_records=True)

    assert value["replaced_understanding"] == "2 versions of understanding replaced"
    assert [part["version"] for part in value["parts"] if "understood" in part] == [3]


async def test_an_episode_whose_pass_ended_before_a_second_version_is_shown_as_built() -> None:
    """§2:2: it carries its first pass's say and level, and is no re-run episode: its one
    version is shown, and nothing is said of a replacement."""
    read = _read(_re_run(_version(1, FIRST)))

    value, _ = await _shown("read_episode", {"full": read}, owner_records=True)

    assert "replaced_understanding" not in value
    assert {"understood": FIRST, "version": 1} in value["parts"]


async def test_a_full_view_on_a_pass_without_owner_records_says_nothing_of_a_replacement() -> None:
    """ADR-0358 §10:5: no part is shown there, so nothing is said of any."""
    read = _read(_re_run(*RE_RUN), owner_records=False)

    value, _ = await _shown("read_episode", {"full": read})

    assert "replaced_understanding" not in value
    assert FIRST not in json.dumps(value)


async def test_an_episode_that_did_not_re_run_is_shown_as_built() -> None:
    """Nothing changes for an episode whose work did not re-run."""
    stored = _re_run(*RE_RUN)
    assert stored.processing_record is not None
    plain = stored.model_copy(
        update={"processing_record": stored.processing_record.model_copy(update={"rerun": None})}
    )

    value, _ = await _shown("read_episode", {"full": _read(plain)}, owner_records=True)

    assert "replaced_understanding" not in value
    understood = [part for part in value["parts"] if "understood" in part]
    assert [part["version"] for part in understood] == [1, 2]


def test_the_parts_leave_out_each_replaced_version() -> None:
    projection = project_episode(
        _re_run(*RE_RUN), excerpt_chars=500, owner_records=True, full_view=True
    )

    versions = [getattr(one, "version", None) for one in full_view_parts(projection)]

    assert 1 not in versions
    assert 2 in versions


# --- §3:3: the owner's own inspection ---------------------------------------------------------


def test_the_owner_s_inspection_still_lists_every_version() -> None:
    """§3:3: the owner's inspection of an episode lists every version, replaced ones
    among them, as built."""
    buffer = io.StringIO()

    episode_inspection.render_detail(
        Console(file=buffer, force_terminal=False, width=200), _re_run(*RE_RUN), stories=()
    )

    shown = buffer.getvalue()
    assert "Understanding v1" in shown
    assert FIRST in shown
    assert GAP in shown
    assert "Understanding v2" in shown
    assert SECOND in shown


# --- §3:2: planning's news --------------------------------------------------------------------


@dataclass
class _Running:
    """The engine's running work: one other work, newly running, and its state."""

    state: ActivationState

    def in_progress(self, state: object, *, supply: object) -> tuple[list[Any], int]:
        del state, supply
        return [SimpleNamespace(activation_id="other")], 0

    def state_of(self, activation_id: str) -> ActivationState | None:
        return self.state if activation_id == "other" else None


class _Reading:
    """The memory store a report reads an ended work's episode from, as it reads it.

    ``during`` runs while the read is out: what the engine does meanwhile.
    """

    def __init__(self, during: Callable[[], None] = lambda: None) -> None:
        self.during = during

    async def get_many(self, ids: Sequence[str]) -> dict[str, EpisodicMemory]:
        del ids
        await asyncio.sleep(0)
        self.during()
        return {}

    def bound(self, sight: object) -> _Reading:
        del sight
        return self


async def _works_now(other: ActivationState, memory: _Reading | None = None) -> Mapping[str, str]:
    """The running works' meanings a report holds, as its request will read them."""
    path = PhasePath.__new__(PhasePath)
    path._matters = cast("Any", _Running(other))
    path._stores = BoundStores(memory=cast("Any", memory or _Reading()))
    given = SimpleNamespace(supply=UnboundedAudienceSupply(speakable_attested_sources=frozenset()))
    token = CURRENT_ACTIVATION.set(ActivationScope(_admitted()))
    try:
        meanings, _ = await path._works_now(frozenset({"ended"}), _admitted(), cast("Any", given))
    finally:
        CURRENT_ACTIVATION.reset(token)
    return meanings


def _first_pass_below(other: ActivationState, *, asked: bool = True) -> TakenCut:
    """The other work's first pass shown a record below its cut, its version recorded; with
    ``asked``, its understanding asked to look narrower, which owes the re-run (ADR-0412
    §4:3), a block below the cut owing none (§3:4)."""
    if asked:
        other.asked_narrower()
    handed_understanding(other, 1, (BELOW,))
    other.understood(_version(1, FIRST), limit=8)
    return TakenCut(people=PeopleSet.anyone(), links=0, unread=0, first_pass=(BELOW,))


#: A record scored for no one: below a cut of anyone on the audience's ground.
BELOW: Final = Block(kind=BlockKind.MEMORY, people=PeopleSet.no_one())


async def test_the_news_shows_no_meaning_of_a_running_work_its_re_run_replaces() -> None:
    """§3:2: from the moment the cut finds the other work's re-run owed until its second
    pass records a version, the news shows no meaning of it; then the second pass's."""
    other = _admitted()
    cut = _first_pass_below(other)
    seen = [dict(await _works_now(other))]
    other.take_cut(cut)
    other.rerun_found()
    seen.append(dict(await _works_now(other)))
    other.rerun_begins()
    other.rerun_recalled(FOUND_NOTHING)
    seen.append(dict(await _works_now(other)))
    other.understood(_version(2, SECOND), limit=8)
    seen.append(dict(await _works_now(other)))

    assert seen == [{"other": FIRST}, {}, {}, {"other": SECOND}]


async def test_a_re_run_found_while_the_report_is_read_shows_no_meaning_of_it() -> None:
    """Review round 1: the meanings are read as the request is rendered, after every read
    the report awaits, so a re-run found owed while one is out leaves the first pass's
    meaning out of the request."""
    other = _admitted()
    cut = _first_pass_below(other)

    def found() -> None:
        other.take_cut(cut)
        other.rerun_found()

    meanings = await _works_now(other, _Reading(during=found))

    assert other.meaning_replaced
    assert meanings.get("other") is None
    assert dict(meanings) == {}


async def test_no_meaning_is_shown_while_the_cut_that_may_find_a_re_run_is_taken() -> None:
    """Where the mode decides, a first pass's version is recorded before the cut's reads
    are awaited (``Engine._recorded_and_cut``): until they settle whether its re-run is
    owed, its meaning is not shown; once none is found, it is."""
    other = _admitted()
    other.rerun_pending = True
    cut = _first_pass_below(other, asked=False)
    pending = dict(await _works_now(other))
    other.take_cut(replace(cut, first_pass=()))
    other.rerun_pending = other.rerun_owed

    assert pending == {}
    assert dict(await _works_now(other)) == {"other": FIRST}
