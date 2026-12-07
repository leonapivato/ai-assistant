"""ADR-0394 §5: today's audience machinery takes its dispositions where the cut decides.

Row by row of §5's table, each in both modes: while the cut counts every site renders what
it renders today, and where it decides each mechanism takes the disposition its row gives
(§5:1, §6:5). ``owner_records`` at the five passes is true and read from no posture
(§5:3); ``admits_owner_placed`` and ``SummaryVisibility`` are read by no deciding path,
the cut's half of a note's and a summary's showing being the deciding filter's and the
posture's half :class:`~ai_assistant.orchestration.story_privacy.PostureVisibility`'s
(§5:2); and the rows that stand are pinned as standing: the two postures and
``admitted_to_understanding``, ``_speakable``'s fourth read as whether the score is
anyone, ``SuppliedRecords.withheld``, and ``unguard``; ``guard``, which the row also kept,
retired with ADR-0414 §5:7, and ``unguard`` stays (§17:2).
"""

from __future__ import annotations

import ast
import inspect
import json
from itertools import count
from pathlib import Path
from typing import TYPE_CHECKING, Final, get_args

import pytest
from phases_support import chat_turn, phases_harness, replying
from story_support import activation, episode, memory_of
from test_engine import AT
from test_episode_lookups import _Memory, _reads, _scored, _Stories, _summary
from test_phase_path_stories import _NOW, _World, _world
from test_planning import _episode as _found_episode
from test_story_links import _candidates, _summarised
from understanding_support import (
    OWNERS_SIGHT,
    STATED_PROPOSAL,
    bound_stores,
    recall_stage,
    understanding_stage,
)
from understanding_support import rendered as rendered_prompt

from ai_assistant.app.composition import CUT_MODE
from ai_assistant.core.protocols import AssistantEngine
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    BeliefBand,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordHome,
    StoryActor,
    StoryNote,
    StoryNoteAuthor,
    converted_score,
)
from ai_assistant.orchestration import disclosure, engine
from ai_assistant.orchestration.cut import CutMode
from ai_assistant.orchestration.disclosure import (
    BoundedAudienceSupply,
    TurnSupply,
    UnboundedAudienceSupply,
    admits_owner_placed,
    admits_unclassed,
    admitted_to_understanding,
    pass_owner_records,
)
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.orchestration.story_links import StoryCandidates, StoryLinksStage
from ai_assistant.orchestration.story_privacy import (
    PostureVisibility,
    SummaryVisibility,
    story_visibility,
)
from ai_assistant.orchestration.supplied_records import SuppliedRecords
from ai_assistant.testing import (
    OWNERS_SAY,
    OWNERS_SCORE,
    FakeModelProvider,
    FakeStoryStore,
    FakeToolCallingCompleter,
)
from ai_assistant.testing.memories import memory
from ai_assistant.testing.scores import placed_home_stamps

if TYPE_CHECKING:
    from test_engine import Harness

    from ai_assistant.core.types import Message, PlanningExchange
    from ai_assistant.testing import FakeMemoryStore

pytestmark = pytest.mark.anyio

_PACKAGE: Final = Path(__file__).parents[2] / "src" / "ai_assistant" / "orchestration"

BOUNDED: Final = BoundedAudienceSupply(speakable_attested_sources=frozenset())
UNBOUNDED: Final = UnboundedAudienceSupply(speakable_attested_sources=frozenset())
POSTURES: Final[tuple[TurnSupply, ...]] = (BOUNDED, UNBOUNDED)


# --- where a deciding path reads nothing it is not to read --------------------------------


def _calls(name: str) -> list[tuple[str, ast.Call, list[ast.AST]]]:
    """Every call of ``name`` under ``orchestration/``: the file, the call, its ancestors."""
    found: list[tuple[str, ast.Call, list[ast.AST]]] = []
    for path in sorted(_PACKAGE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))

        def walk(node: ast.AST, above: list[ast.AST], where: str = path.name) -> None:
            if isinstance(node, ast.Call):
                callee = node.func
                called = (
                    callee.attr if isinstance(callee, ast.Attribute) else getattr(callee, "id", "")
                )
                if called == name:
                    found.append((where, node, above))
            for child in ast.iter_child_nodes(node):
                walk(child, [*above, node], where)

        walk(tree, [])
    return found


def _counting_only(call: ast.Call, above: list[ast.AST]) -> bool:
    """Whether ``call`` stands in the counting arm of a choice by ``deciding``.

    The choice is a conditional expression whose test is the name ``deciding``, and the
    call is in its ``else`` arm: the arm the counting mode takes.
    """
    chain = [*above, call]
    for at, node in enumerate(chain[:-1]):
        if (
            isinstance(node, ast.IfExp)
            and isinstance(node.test, ast.Name)
            and node.test.id == "deciding"
            and chain[at + 1] is node.orelse
        ):
            return True
    return False


def test_admits_owner_placed_is_read_by_no_deciding_path() -> None:
    """§5's row: ``admits_owner_placed`` is removed, read by no deciding path (ADR-0390
    §8:1). Every call of it stands in the counting arm of a choice by the mode: the five
    passes' flag and understanding's candidates."""
    calls = _calls("admits_owner_placed")
    assert sorted(where for where, _, _ in calls) == ["disclosure.py", "story_links.py"]
    assert all(_counting_only(call, above) for _, call, above in calls)


def test_summary_visibility_is_built_by_no_deciding_path() -> None:
    """§5's row: ``SummaryVisibility`` is removed, read by no work's deciding path. It is
    built in the counting arm of a choice by the mode, and by the owner's own summary
    view, which is no work's (``stories.py``'s ``_OWNER``)."""
    calls = _calls("SummaryVisibility")
    owners = [where for where, call, above in calls if not _counting_only(call, above)]
    assert owners == ["stories.py"]
    assert sorted(where for where, _, _ in calls) == [
        "stories.py",
        "story_links.py",
        "story_privacy.py",
    ]


def test_every_work_s_reader_of_a_story_chooses_its_visibility_by_the_mode() -> None:
    """Planning's story reads and the episode look-ups build their view of a story's notes
    and summary by :func:`story_visibility`, from the mode, and nowhere else."""
    calls = _calls("story_visibility")
    assert sorted(where for where, _, _ in calls) == [
        "episode_lookups.py",
        "episode_lookups.py",
        "phase_path.py",
        "phase_path.py",
    ]
    chosen = sorted(
        (where, ast.unparse(one.value))
        for where, call, _ in calls
        for one in call.keywords
        if one.arg == "deciding"
    )
    assert chosen == [
        ("episode_lookups.py", "deciding"),
        ("episode_lookups.py", "deciding"),
        ("phase_path.py", "self._cut_mode is CutMode.DECIDE"),
        ("phase_path.py", "self._cut_mode is CutMode.DECIDE"),
    ]


def test_the_mode_reaches_understanding_s_candidates_and_the_look_ups() -> None:
    """The engine hands the candidates its pass's mode, and the phases open the look-ups'
    scope with theirs."""
    (assembled,) = [
        call
        for where, call, _ in _calls("assemble")
        if where == "engine.py"
        and any(one.arg == "deciding" for one in call.keywords)
        and any(one.arg == "audience" for one in call.keywords)
    ]
    (deciding,) = [one for one in assembled.keywords if one.arg == "deciding"]
    assert ast.unparse(deciding.value) == "working.cut_mode is CutMode.DECIDE"
    (scope,) = [call for where, call, _ in _calls("scope") if where == "phase_path.py"]
    (opened,) = [one for one in scope.keywords if one.arg == "deciding"]
    assert ast.unparse(opened.value) == "self._cut_mode is CutMode.DECIDE"


# --- `owner_records` at the five passes (§5:3) ---------------------------------------------


@pytest.mark.parametrize("posture", POSTURES, ids=["bounded", "unbounded"])
def test_the_five_passes_flag_counts_from_the_posture_and_decides_true(posture: TurnSupply) -> None:
    """§5:3: while the cut counts, the posture's, as ADR-0383 §10:3 made it; where it
    decides, true, and not read from the posture."""
    assert pass_owner_records(posture, deciding=False) is admits_owner_placed(posture)
    assert pass_owner_records(posture, deciding=True) is True


def test_every_one_of_the_five_passes_mints_a_bounded_posture() -> None:
    """§5's note: every pass stays bounded, so the flag is true at the five in both modes."""
    source = inspect.getsource(engine)
    minted = source.count(
        "supply = BoundedAudienceSupply("
        "speakable_attested_sources=self._speakable_attested_sources)"
    )
    assert minted == 5
    assert "UnboundedAudienceSupply(" not in source
    assert pass_owner_records(BOUNDED, deciding=False) is pass_owner_records(BOUNDED, deciding=True)


# --- `SummaryVisibility` (§5's row): the posture's half ------------------------------------


def test_the_visibility_is_today_s_while_counting_and_the_posture_s_where_deciding() -> None:
    for flag in (True, False):
        counting = story_visibility(deciding=False, owner_records=flag, audience=BOUNDED)
        assert counting == SummaryVisibility(owner_records=flag)
    assert story_visibility(deciding=True, owner_records=False, audience=UNBOUNDED) == (
        PostureVisibility(audience=UNBOUNDED)
    )


@pytest.mark.parametrize("posture", POSTURES, ids=["bounded", "unbounded"])
def test_the_posture_lifts_nothing_the_counting_minimum_withheld(posture: TurnSupply) -> None:
    """§5:2: the posture's half shows a note and a summary exactly where the counting
    minimum, made from the same posture, did: bounded, every one; unbounded, none, a note
    and a summary being records no class read places (``admits_unclassed``)."""
    counting = SummaryVisibility(owner_records=admits_owner_placed(posture))
    deciding = PostureVisibility(audience=posture)
    note = _story_note(OWNERS_SCORE)
    anyone = _story_note(Placement())
    for one in (note, anyone):
        assert deciding.note(one) is counting.note(one)
    assert deciding.summary() is counting.summary()
    assert deciding.notes_shown is counting.notes_shown
    assert admits_unclassed(posture) is isinstance(posture, BoundedAudienceSupply)


def _story_note(placement: Placement) -> StoryNote:
    return StoryNote(
        note_id=1,
        text="a note",
        author=StoryNoteAuthor.PLANNING,
        written_during="a-1",
        outside=False,
        written_at=AT,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, placement),
    )


# --- each site, in both modes ----------------------------------------------------------


def _stories() -> FakeStoryStore:
    ids = count(1)
    return FakeStoryStore(now=lambda: AT, new_id=lambda: f"{next(ids)}")


async def _story_with_notes(stories: FakeStoryStore) -> str:
    """A story of ``a-1`` and ``a-2``, a summary, and the owner's own pending note."""
    created = await stories.create(
        [activation("a-1"), activation("a-2")],
        actor=StoryActor.OWNER,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    assert created.story_id is not None
    await _summarised(stories, created.story_id, "A camping trip.", "Leaning to Sunday.")
    await stories.append_note(
        created.story_id,
        "my own words",
        author=StoryNoteAuthor.OWNER,
        score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
    )
    return created.story_id


@pytest.mark.parametrize("posture", POSTURES, ids=["bounded", "unbounded"])
async def test_understanding_s_candidates_render_alike_in_both_modes(posture: TurnSupply) -> None:
    """Understanding's short views: while counting, today's minimum; where deciding, the
    posture's half, which shows what the minimum did (the cut's half is the filter's, as
    understanding renders)."""
    stories = _stories()
    await _story_with_notes(stories)
    window = (episode("a-1"),)
    store = await memory_of(episode("a-1"), episode("a-2"))

    counting = await _candidates(stories, store).assemble(
        window, sight=OWNERS_SIGHT, audience=posture
    )
    deciding = await _candidates(stories, store).assemble(
        window, sight=OWNERS_SIGHT, audience=posture, deciding=True
    )

    assert deciding == counting
    (view,) = counting.views
    if posture is BOUNDED:
        assert [line.text for line in view.lines] == ["A camping trip.", "Leaning to Sunday."]
        assert [note.text for note in view.notes] == ["my own words"]
    else:
        assert (view.lines, view.notes, view.withheld, view.notes_withheld) == ((), (), True, True)


async def _read_both(world: _World, posture: TurnSupply) -> tuple[object, object]:
    """Planning's story views as each mode reads them, the flag as the five passes give it."""
    world.reads.attach_cut_mode(CutMode.COUNT, say_check=SayCheckMode.COUNT)
    counting = await world.reads.read(
        _NOW,
        sight=OWNERS_SIGHT,
        understanding=None,
        audience=posture,
        owner_records=pass_owner_records(posture, deciding=False),
    )
    world.reads.attach_cut_mode(CutMode.DECIDE, say_check=SayCheckMode.COUNT)
    deciding = await world.reads.read(
        _NOW,
        sight=OWNERS_SIGHT,
        understanding=None,
        audience=posture,
        owner_records=pass_owner_records(posture, deciding=True),
    )
    return counting, deciding


@pytest.mark.parametrize("posture", POSTURES, ids=["bounded", "unbounded"])
async def test_planning_s_story_views_render_alike_in_both_modes(posture: TurnSupply) -> None:
    """Planning's views of the work's stories, and of what they are part of: where the cut
    decides, the flag is true whatever the posture, and the posture alone decides the notes
    and summary, so an unbounded posture is shown no more than it was."""
    world = await _world(episode("a"), episode("b"))
    trip = await world.story("a", "b")
    await world.tidied(trip, "A camping trip to Riverside.")
    await world.note(trip, "Next: check the dog policy.")
    await world.stories.link(trip, [activation(_NOW)], actor=StoryActor.UNDERSTANDING)

    counting, deciding = await _read_both(world, posture)

    assert deciding == counting


@pytest.mark.parametrize("posture", POSTURES, ids=["bounded", "unbounded"])
async def test_a_story_read_renders_alike_in_both_modes(posture: TurnSupply) -> None:
    """A story read's full view, a fetch, which the cut leaves whole (§2:4): the posture's
    half alone, older notes and all."""
    world = await _world(episode("a"))
    trip = await world.story("a")
    await world.note(trip, "older 1")
    await world.tidied(trip, "A camping trip to Riverside.")
    await world.note(trip, "newer 1")

    world.reads.attach_cut_mode(CutMode.COUNT, say_check=SayCheckMode.COUNT)
    counting = await world.reads.view(
        trip,
        sight=OWNERS_SIGHT,
        audience=posture,
        owner_records=pass_owner_records(posture, deciding=False),
    )
    world.reads.attach_cut_mode(CutMode.DECIDE, say_check=SayCheckMode.COUNT)
    deciding = await world.reads.view(
        trip,
        sight=OWNERS_SIGHT,
        audience=posture,
        owner_records=pass_owner_records(posture, deciding=True),
    )

    assert deciding == counting
    assert counting is not None
    shown = posture is BOUNDED
    assert bool(counting.lines) is shown
    assert (counting.older is not None) is shown


async def test_an_episode_search_s_matters_render_alike_in_both_modes() -> None:
    """An episode search's matters on a bounded pass, each mode with the flag the five
    passes give it: every first line shown. An unbounded pass asks for no episode."""
    store = _Memory(bands={BeliefBand.ASSERTED: (_scored(_found_episode("activation:a"), 0.9),)})
    stories = _Stories(of={"a": ("story:dentist",)}, summaries={"story:dentist": _summary("Hi.")})
    reads = _reads(store, stories=stories)

    counting = await reads.search(
        "x",
        1,
        sight=OWNERS_SIGHT,
        audience=BOUNDED,
        owner_records=pass_owner_records(BOUNDED, deciding=False),
    )
    deciding = await reads.search(
        "x",
        1,
        sight=OWNERS_SIGHT,
        audience=BOUNDED,
        owner_records=pass_owner_records(BOUNDED, deciding=True),
        deciding=True,
    )

    assert deciding == counting
    (found,) = counting.episodes
    (matter,) = found.matters
    assert matter.first_line == "Hi."


@pytest.mark.parametrize("posture", POSTURES, ids=["bounded", "unbounded"])
async def test_an_episode_s_full_read_renders_alike_in_both_modes(posture: TurnSupply) -> None:
    record = _found_episode("activation:full")
    stories = _Stories(
        of={"full": ("story:dentist",)}, summaries={"story:dentist": _summary("Hi.")}
    )
    reads = _reads(_Memory(held=(record,)), stories=stories)

    counting = await reads.full(
        "activation:full",
        1,
        sight=OWNERS_SIGHT,
        audience=posture,
        owner_records=pass_owner_records(posture, deciding=False),
    )
    deciding = await reads.full(
        "activation:full",
        1,
        sight=OWNERS_SIGHT,
        audience=posture,
        owner_records=pass_owner_records(posture, deciding=True),
        deciding=True,
    )

    assert deciding.matters == counting.matters


async def test_where_deciding_a_matter_s_summary_is_the_posture_s_not_the_flag_s() -> None:
    """The episode look-ups read the mode they are handed: where deciding, the flag no
    longer decides a matter's summary, the posture does."""
    store = _Memory(bands={BeliefBand.ASSERTED: (_scored(_found_episode("activation:a"), 0.9),)})
    stories = _Stories(of={"a": ("story:dentist",)}, summaries={"story:dentist": _summary("Hi.")})
    reads = _reads(store, stories=stories)

    flagged = await reads.search(
        "x", 1, sight=OWNERS_SIGHT, audience=BOUNDED, owner_records=False, deciding=True
    )

    (found,) = flagged.episodes
    (matter,) = found.matters
    assert (matter.first_line, matter.withheld) == ("Hi.", False)


# --- the rows that stand -------------------------------------------------------------------


def test_the_two_postures_stand() -> None:
    """§5's first row: ``TurnSupply`` and its two kinds stand, as who perceives a channel."""
    assert set(get_args(TurnSupply.__value__)) == {
        UnboundedAudienceSupply,
        BoundedAudienceSupply,
    }


def test_admitted_to_understanding_stands_as_a_conjunct_before_the_cut() -> None:
    """§5's first row and §5:2: a bounded posture admits every record, an unbounded one
    what ``_speakable`` places, whatever the cut later keeps."""
    anyone = memory("m-1", "the canoe is booked")
    owners = memory("m-2", "the canoe is booked", placement=OWNERS_SCORE)
    assert admitted_to_understanding(BOUNDED, (anyone, owners)) == (anyone, owners)
    assert admitted_to_understanding(UNBOUNDED, (anyone, owners)) == (anyone,)


@pytest.mark.parametrize(
    ("score", "speakable"),
    [
        (PeopleSet.anyone(), True),
        (PeopleSet.owner(), False),
        (PeopleSet.no_one(), False),
        # ADR-0417 §3:1: an identifier is <kind>:<name>.
        (PeopleSet.named(people=("person:someone-else",)), False),
    ],
    ids=["anyone", "owner", "no-one", "named"],
)
def test_speakable_s_fourth_read_is_whether_the_score_is_anyone(
    score: PeopleSet, *, speakable: bool
) -> None:
    """§5's row for ``_speakable``: it stands, and its fourth read is whether the score is
    anyone (ADR-0393 §4:1). A record whose class is placed is speakable exactly where its
    score is anyone, in either mode, since nothing here reads the mode."""
    setter = PlacementSetter.OWNER_ACT if score.is_anyone else PlacementSetter.DERIVED
    record = memory(
        "m-1",
        "the canoe is booked",
        placement=Placement(reach=score, set_by=setter, set_at=AT),
    )
    assert disclosure._speakable(record, speakable_attested_sources=frozenset()) is speakable
    assert "CutMode" not in inspect.getsource(disclosure._speakable)


@pytest.mark.parametrize("posture", POSTURES, ids=["bounded", "unbounded"])
def test_supplied_records_withheld_stands(posture: TurnSupply) -> None:
    """§5's row: ``SuppliedRecords.withheld`` stands, ADR-0204 §2's value over what a work
    was given, the same predicate on both postures."""
    held = SuppliedRecords()
    held.obtained((memory("m-1", "the canoe is booked"),))
    assert not held.withheld(posture)
    held.obtained((memory("m-2", "the canoe is booked", placement=OWNERS_SCORE),))
    assert held.withheld(posture)


def test_unguard_stands_on_the_engine_and_guard_is_retired() -> None:
    """§5's last row, as ADR-0414 §5:7 and §17:2 leave it: ``unguard`` stands as the act
    on a memory's score, and ``guard``, the narrowing after the fact, is gone."""
    assert "unguard" in AssistantEngine.__dict__
    assert inspect.iscoroutinefunction(engine.Engine.unguard)
    assert "guard" not in AssistantEngine.__dict__
    assert not hasattr(engine.Engine, "guard")


# --- the engine as the composition root builds it -------------------------------------------


#: Understanding names the window's story, so the turn is linked into it and planning is
#: shown its views too.
_BELONGS: Final = json.dumps(json.loads(STATED_PROPOSAL) | {"belongs_to": ["S1"]})


def _harness(
    store: FakeMemoryStore, stories: FakeStoryStore, mode: CutMode
) -> tuple[Harness, FakeModelProvider, FakeToolCallingCompleter]:
    model = FakeModelProvider(reply=_BELONGS)
    completer = replying()
    harness = phases_harness(
        completer,
        # Planning's story views over the same story store, as the composition root wires.
        phases={"stories": stories},
        memory=store,
        understanding=understanding_stage(model=model),
        # The deciding mode re-runs through recall, so both modes are wired with it.
        recall=recall_stage(store, stories=stories),
        stories=stories,
        story_candidates=StoryCandidates(
            stores=bound_stores(store, stories), limit=5, lines=3, notes=2, episodes=2
        ),
        story_links=StoryLinksStage(stores=bound_stores(store, stories)),
        cut_mode=mode,
    )
    return harness, model, completer


async def test_the_engine_as_the_root_builds_it_renders_nothing_differently() -> None:
    """The composition root builds the engine deciding (§6:5), and a turn over a story with
    a summary and the owner's note renders, in every understanding call and every planning
    round, what it renders where the cut counts: on this hub every record is the owner's,
    its cut the owner, and every pass bounded (§5's note)."""
    assert CUT_MODE is CutMode.DECIDE
    rendered: list[tuple[list[tuple[Message, ...]], list[PlanningExchange]]] = []
    for mode in (CutMode.COUNT, CUT_MODE):
        stories = _stories()
        await _story_with_notes(stories)
        store = await memory_of(episode("a-1", placement=OWNERS_SCORE), now=AT)
        harness, model, completer = _harness(store, stories, mode)
        await chat_turn(harness, "Is our camping trip still on?")
        rendered.append(
            (
                [tuple(call.messages) for call in model.calls],
                [call.exchange for call in completer.calls],
            )
        )
    counting, deciding = rendered
    assert deciding == counting
    understood, planned = counting
    (matter,) = rendered_prompt(list(understood[0])).containers("Matters")
    assert [tag.text for tag in matter.tags] == [
        "A camping trip.\nLeaning to Sunday.",
        "my own words",
    ]
    assert planned
    assert "my own words" in repr(planned[0])
