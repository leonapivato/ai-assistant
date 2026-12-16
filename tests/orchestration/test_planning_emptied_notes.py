"""A part of planning's briefing the cut emptied says only what stays true (ADR-0353 §8:2).

"Where withholding alone may have emptied a section, its note says only that nothing is
shown, which stays true." Planning decides each block itself where the mode decides, so it
knows where a block it kept back would have shown: there, a note that might be untrue is
the bare "Nothing is shown.", and a clause or line that might be untrue is left out. Each
case renders the part emptied by the cut, and the same part truly empty, which reads as it
does today; a result a work with no sender's floor kept back is told of as the result
itself is.

From PI-b3b the people limb keeps back none of the records these sections render, which a
bound store returns (ADR-0449 §5:2): each part is emptied here on the voices' limb, which
still keeps every kind, by a stranger's words of the owner's people.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest
from identity_support import owners_trigger
from said_support import scored
from test_planning import _call, _episode, _inputs, _stage
from test_planning_decides import AT, STRANGERS, _deciding, _planned, _voiced

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ChannelIdentity,
    PeopleSet,
    Placement,
    RoundResponse,
    Score,
    converted_score,
)
from ai_assistant.orchestration.cut import BlockKind, BuiltFrom, Keeping
from ai_assistant.orchestration.person_block import KeptInMind, PersonBlock
from ai_assistant.orchestration.planning import (
    CallOutcome,
    CallOutcomeKind,
    DigestedEvidence,
    PlaceAuthor,
    PlaceItem,
    PlaceWindow,
    PlanningStories,
)
from ai_assistant.orchestration.said import Recorded
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE
from ai_assistant.testing.memories import memory
from ai_assistant.testing.person_model import profile_of
from ai_assistant.testing.scores import STRANGERS_STAMPS

if TYPE_CHECKING:
    from ai_assistant.orchestration.planning import PlanningInputs

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()
BARE: Final = "Nothing is shown."
#: A work with no sender, its cut and its floor anyone's: the owner's records are below.
NO_SENDER: Final = Keeping(bound=ANYONE, against="cut", fetch_floor=ANYONE)
#: A work with a sender: what a fetch returns is bounded by nothing.
SENDER: Final = Keeping(bound=ANYONE, against="cut")
FAILED: Final = "could not be read: its digest failed, and its content is not shown"


def _section(briefing: str, heading: str) -> list[str]:
    """One section's lines, from its heading to the blank line that ends it."""
    lines = briefing.splitlines()
    start = lines.index(heading) + 1
    end = next((at for at in range(start, len(lines)) if not lines[at]), len(lines))
    return lines[start:end]


def _person(placement: Placement | Score, *kept: KeptInMind) -> PersonBlock:
    """The owner's block, its profile scored ``placement``, or converted from it."""
    score = (
        placement
        if isinstance(placement, Score)
        else converted_score(OWNERS_SAY, LOWERS_NOTHING, placement)
    )
    return PersonBlock(
        person_id=OWNER_PERSON_ID, profile=profile_of(name="Robin", score=score), kept=kept
    )


def _place(*items: PlaceItem) -> PlaceWindow:
    return PlaceWindow(takes_message=True, items=items)


def _said(text: str, *, hours: int, people: PeopleSet | Recorded) -> PlaceItem:
    return PlaceItem(
        author=PlaceAuthor.USER,
        text=text,
        at=AT - timedelta(hours=hours),
        people=people if isinstance(people, Recorded) else scored(people),
    )


async def _briefed(given: PlanningInputs) -> str:
    _, briefing, _ = await _planned(given)
    return briefing


# --- origin knowledge ----------------------------------------------------------------------


async def test_a_place_window_the_cut_emptied_is_not_said_to_supply_nothing() -> None:
    emptied = await _briefed(_voiced(place=_place(_said("a secret", hours=1, people=STRANGERS))))
    assert _section(emptied, "## Stimulus origin knowledge") == [BARE]
    assert "secret" not in emptied

    truly = await _briefed(_voiced(place=_place()))
    assert _section(truly, "## Stimulus origin knowledge") == [
        "Nothing is shown: the origin supplied nothing around this stimulus."
    ]


async def test_a_chat_the_cut_emptied_is_not_said_to_hold_nothing() -> None:
    chat = owners_trigger(ChannelIdentity(channel_type="conversation", instance_id="c-1"))
    emptied = await _briefed(
        _voiced(trigger=chat, place=_place(_said("a secret", hours=1, people=STRANGERS)))
    )
    assert _section(emptied, "## Stimulus origin knowledge") == [BARE]

    truly = await _briefed(_voiced(trigger=chat, place=_place()))
    assert _section(truly, "## Stimulus origin knowledge") == [
        "Nothing is there: the origin holds nothing around this stimulus."
    ]


# --- the situation -------------------------------------------------------------------------


async def test_a_profile_the_cut_kept_back_is_not_said_to_set_no_zone() -> None:
    """The sentence saying the person set no zone is left out; the zone named stands."""
    emptied = await _briefed(_voiced(person=_person(STRANGERS_STAMPS)))
    now = _section(emptied, "## The situation")[0]
    assert now.startswith("- Now: ")
    assert now.endswith(", in the system's time zone (UTC).")
    assert "Robin" not in emptied

    truly = await _briefed(_voiced(person=_person(Placement())))
    assert "Robin has not set a time zone" in _section(truly, "## The situation")[0]


async def test_the_last_stimulus_is_left_out_where_the_cut_kept_back_a_later_one() -> None:
    """Read from what is shown, the line would name an older stimulus as the last."""
    place = _place(
        _said("an older word", hours=3, people=ANYONE), _said("a secret", hours=1, people=STRANGERS)
    )
    emptied = await _briefed(_voiced(place=place))
    assert not any("last stimulus" in line for line in _section(emptied, "## The situation"))

    whole = await _briefed(_deciding(cut=OWNER, place=place))
    assert any("'s last stimulus: " in line for line in _section(whole, "## The situation"))


async def test_an_older_stimulus_kept_back_leaves_the_last_one_named() -> None:
    """Exact where it can tell: one kept back older than the last shown changes nothing."""
    place = _place(
        _said("a secret", hours=3, people=STRANGERS), _said("a newer word", hours=1, people=ANYONE)
    )
    briefing = await _briefed(_voiced(place=place))
    assert "a secret" not in briefing, "kept back"
    assert any("'s last stimulus: " in line for line in _section(briefing, "## The situation"))


# --- always in mind ------------------------------------------------------------------------


async def test_a_person_block_the_cut_emptied_says_only_that_nothing_is_shown() -> None:
    secret = memory("m-1", "Ada's party is a surprise.", score=STRANGERS_STAMPS)
    emptied = await _briefed(
        _voiced(person=_person(STRANGERS_STAMPS, KeptInMind(memory=secret, pinned=True)))
    )
    assert _section(emptied, "## Always in mind") == [BARE]
    assert "Ada" not in emptied

    truly = await _briefed(_voiced())
    assert _section(truly, "## Always in mind") == [
        "The system does not have it: no profile or kept memory is read for this stimulus."
    ]


# --- matters -------------------------------------------------------------------------------


async def test_matters_none_held_say_the_empty_sections_text() -> None:
    """A stimulus belonging to no matter held says so. A matter whose own record is below
    the cut is no longer kept back by the floor keeping (ADR-0449 §5:2): it is shown, which
    ``test_planning_decides``'s ``test_a_matter_whose_own_record_is_below_the_cut_is_shown``
    pins, so no keeping empties this section (on ``main`` the people limb did, and it said
    only "Nothing is shown.")."""
    truly = await _briefed(_deciding(cut=ANYONE, stories=PlanningStories(stories=())))
    assert _section(truly, "### Matters") == [
        "Nothing is shown: this stimulus belongs to no matter yet, and none was cited."
    ]


# --- a result the floor kept back at its digest ---------------------------------------------


def _unanswered() -> DigestedEvidence:
    """What planning is handed where no digest answered: built from nothing.

    So it is handed where the floor kept the result back and no digest ran, and where a
    digest failed before it read anything.
    """
    return DigestedEvidence(result_id="result:1", answered=False, built_from=BuiltFrom(()))


async def _round_two(
    keeping: Keeping | None, *, ran: str, digested: bool = True
) -> tuple[str, str]:
    """The text of the one call's result, and the news, on the round after it ran.

    ``ran`` is the capability the call ran, by which its raw result's people are read;
    ``digested`` false hands the digest to the news rather than to the call.
    """
    stage, completer, _ = _stage(
        RoundResponse(calls=(_call("c1", ran),)), RoundResponse(text="done")
    )
    given = _inputs(keeping=keeping)
    planned = await stage.plan(given)
    await stage.plan(
        replace(
            given,
            work=planned.work,
            rounds=(planned.round,),
            labels=planned.labels,
            outcomes=(
                CallOutcome(
                    round_id=planned.round.id,
                    call_id="c1",
                    kind=CallOutcomeKind.DONE,
                    result_id="result:1",
                    digested=digested,
                    ran=ran,
                ),
            ),
            evidence=(_unanswered(),),
        )
    )
    report = completer.last_call.exchange.steps[-1].report
    (result,) = report.results
    return result.text, report.news


#: A capability placed by no ruling: its raw result is no one's, below any floor.
UNPLACED: Final = "fetch_page"


async def test_a_result_the_floor_kept_back_is_not_said_to_have_failed_its_digest() -> None:
    """As its call's own note, the bare form the result itself takes where it is shown."""
    text, _ = await _round_two(NO_SENDER, ran=UNPLACED)
    assert '"evidence": ["Nothing is shown"]' in text
    assert "failed" not in text

    for keeping in (None, SENDER):
        text, _ = await _round_two(keeping, ran=UNPLACED)
        assert FAILED in text


async def test_a_kept_back_result_s_digest_told_as_news_says_only_that_nothing_is_shown() -> None:
    _, news = await _round_two(NO_SENDER, ran=UNPLACED, digested=False)
    assert f"- {BARE}" in news.splitlines()
    assert "failed" not in news

    _, news = await _round_two(None, ran=UNPLACED, digested=False)
    assert "failed" in news


@pytest.mark.parametrize(
    "ran",
    [
        # Public content, anyone's: never below a floor, so its digest ran, and failed.
        "search_web",
        # Built from records: its digest reads each by its own people, which planning is
        # not handed, so it cannot tell; it keeps the words a failed digest takes.
        "search_memories",
    ],
)
async def test_a_digest_that_failed_is_still_said_to_have_failed(ran: str) -> None:
    """ADR-0308 §4:13: planning is told it could not read the result, never that nothing
    is shown, where the floor did not keep the result back."""
    text, _ = await _round_two(NO_SENDER, ran=ran)
    assert FAILED in text


# --- what recall's own keeping held back (M23-N2) -------------------------------------------


async def test_recall_that_held_a_find_back_is_not_said_to_be_shown_above() -> None:
    """Not everything recall found is shown above: its own keeping held one back, which
    planning is never handed."""
    seen = _episode("activation:a-1")
    given = _deciding(cut=ANYONE, episodes=(seen,), recalled=(seen,))

    emptied = await _briefed(replace(given, recall_held_back=frozenset({BlockKind.MEMORY})))
    assert _section(emptied, "### Recalled memories") == [BARE]

    truly = await _briefed(given)
    assert _section(truly, "### Recalled memories") == [
        "Nothing is shown: everything recall found is already shown above."
    ]


async def test_recall_that_held_back_its_only_find_says_what_it_says_today() -> None:
    """'No memory … that can be shown here' stays true of a find held back."""
    given = _deciding(cut=ANYONE, recall_held_back=frozenset({BlockKind.MEMORY}))
    briefing = await _briefed(given)
    assert _section(briefing, "### Recalled memories") == [
        "Nothing is shown: no memory was recalled for this stimulus that can be shown here."
    ]


@pytest.mark.parametrize(
    ("held_back", "named"),
    [(frozenset({BlockKind.EPISODE}), False), (frozenset({BlockKind.MEMORY}), True)],
    ids=["an-episode", "a-memory"],
)
async def test_an_episode_recall_held_back_leaves_no_last_stimulus_said(
    held_back: frozenset[BlockKind], named: bool
) -> None:
    """Ruling 2 on M23-N2: planning cannot compare a find it was never handed, so the line
    is left out wherever recall held an episode back; a memory is no stimulus."""
    place = _place(_said("an older word", hours=3, people=ANYONE))
    briefing = await _briefed(_deciding(cut=ANYONE, place=place, recall_held_back=held_back))
    said = any("'s last stimulus: " in line for line in _section(briefing, "## The situation"))
    assert said is named


# --- what stays as it is -------------------------------------------------------------------


async def test_the_counting_mode_renders_every_such_note_as_it_did() -> None:
    """With no keeping, every note above reads as it does today, whatever the records are."""
    secret = memory("m-1", "Ada's party is a surprise.", placement=OWNERS_SCORE)
    given = _inputs(
        place=_place(),
        person=_person(OWNERS_SCORE, KeptInMind(memory=secret, pinned=True)),
        stories=PlanningStories(stories=()),
    )
    briefing = await _briefed(given)
    assert _section(briefing, "## Stimulus origin knowledge") == [
        "Nothing is shown: the origin supplied nothing around this stimulus."
    ]
    assert "Robin has not set a time zone" in _section(briefing, "## The situation")[0]
    assert "Ada" in "\n".join(_section(briefing, "## Always in mind"))
