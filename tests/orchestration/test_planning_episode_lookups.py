"""How planning is shown what its episode look-ups read, and what a call's entry keeps.

ADR-0358 §6-§11, driven directly over the planning stage, each outcome built by hand as
the phases' glue hands it over: a search of past episodes, each as its short view with
the matters it belongs to; the origin's older history; one episode's full record, each
record it names shown again as it is held now; and :func:`call_showed`, what a done
call's entry keeps of what its result showed, by reference and cut to a bound.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from typing import Any, Final

import pytest
from exchange_support import tag
from test_planning import (
    _AT,
    _TOOLS,
    _earlier,
    _episode,
    _inputs,
    _next_round,
    _remembered,
    _reported_after,
    _stage,
)
from test_planning_stories import STORY_SCORE, _short, _story

from ai_assistant.core.episode_encoding import project_episode
from ai_assistant.core.types import (
    HUB_STAMP,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    CallShowed,
    EpisodeProcessingRecord,
    EpisodicMemory,
    LabelKind,
    MemorySource,
    PeopleSet,
    PlanningLabel,
    ProposedCall,
    RecordedCall,
    RecordHome,
    RoundResponse,
    Score,
    ShownRecord,
    ShownRecordKind,
    ShownText,
    Stamp,
    StoryHeader,
    StoryNote,
    StoryNoteAuthor,
    StorySummary,
    StorySummaryLine,
    StorySummaryState,
    Sureness,
    Viewers,
    converted_score,
    reach_score,
    scores_together,
)
from ai_assistant.orchestration.cut import BuiltFrom
from ai_assistant.orchestration.lookups import LOOK_UP_LABEL_ARGUMENTS, READ_STORY, SEARCH_EPISODES
from ai_assistant.orchestration.planning import (
    NOTHING_NEW,
    CallOutcome,
    CallOutcomeKind,
    EpisodeRead,
    EpisodesFound,
    EpisodeShown,
    MatterShown,
    OlderHistory,
    PlaceAuthor,
    PlaceItem,
    ShowingLabels,
    call_showed,
    full_view_parts,
)
from ai_assistant.orchestration.said import NOTHING, Recorded, Said
from ai_assistant.testing import OWNERS_SAY, OWNERS_SCORE
from ai_assistant.testing.parties import UNIDENTIFIED_WORDS
from ai_assistant.testing.scores import OWNERS_STAMPS, placed_home_stamps

#: A result or view that records nothing it was built from, as the cut reads it: no
#: one's, unread, by ADR-0417 §9's conversion (Unknown at no one).
_NO_ONES: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.named(())))


def _looked(name: str, **arguments: Any) -> tuple[Any, ProposedCall]:
    call = ProposedCall(call_id="c1", name=name, arguments=arguments)
    return _earlier(calls=(call,)), call


async def _shown(name: str, outcome_fields: dict[str, Any], **inputs: Any) -> Any:
    """What the next round's report shows of one look-up's result, and that round.

    ADR-0356 §5:3-§5:4: a call's result reaches the round after it in its report.
    """
    _, call = _looked(name)
    outcome = CallOutcome(
        "round:0", "c1", CallOutcomeKind.DONE, result_id="result:1", **outcome_fields
    )
    (result,), _, planned = await _reported_after((call,), outcome, **inputs)
    return _value(result), planned


def _value(result: dict[str, Any]) -> Any:
    """What a done call's result shows, past its outcome and its R label (ADR-0364 §6:1).

    A look-up's fields sit under ``result`` beside its label, or under ``value`` where
    what it shows is text; a call on the Task Scheduler's sit beside the outcome.
    """
    held = result.get("result")
    if held is None:
        return {key: value for key, value in result.items() if key not in {"outcome", "because"}}
    if isinstance(held, dict) and "value" in held:
        return held["value"]
    if isinstance(held, dict):
        return {
            key: value
            for key, value in held.items()
            if not (key == "label" and str(value).startswith("R"))
        }
    return held


# --- §7, §8:1: a search of past episodes ----------------------------------------------------


async def test_a_found_episode_is_its_short_view_with_the_matters_it_belongs_to() -> None:
    """§7:2, §8:1: an E label and its short view; each matter's S label and first line.

    A matter shown again is named by its label alone; a withheld summary says so.
    """
    first = _episode("activation:one", outcome="Booked the dentist.")
    second = _episode("activation:two", outcome="Moved the dentist.")
    trip = MatterShown(
        story_id="story:dentist",
        summary_version=2,
        first_line="The dentist.",
        story_score=STORY_SCORE,
    )
    hidden = MatterShown(
        story_id="story:hidden", summary_version=1, withheld=True, story_score=STORY_SCORE
    )
    found = EpisodesFound(
        episodes=(
            EpisodeShown(record=first, matters=(trip, hidden)),
            EpisodeShown(record=second, matters=(trip,)),
        ),
        more=True,
    )

    value, planned = await _shown("search_episodes", {"episodes": found})

    one, two = value["episodes"]
    # ADR-0356 §9, ADR-0358 §7:2: each episode is its short view.
    view = tag(one["episode"], "episode")
    assert view.get("label") == "E1"
    assert view.get("ended") == "completed, returned"
    assert one["in_matters"] == [
        {"label": "S1", "summary": "The dentist."},
        {
            "label": "S2",
            "summary": "withheld: this story has a summary, which this audience may not be shown",
        },
    ]
    assert tag(two["episode"], "episode").get("label") == "E2"
    assert two["in_matters"] == ["S1"]
    assert value["page"] == 1
    assert "page 2" in value["more"]
    assert PlanningLabel(label="E1", kind=LabelKind.EPISODE, id="activation:one") in planned.labels
    assert PlanningLabel(label="S1", kind=LabelKind.STORY, id="story:dentist") in planned.labels


async def test_a_search_on_an_unbounded_pass_found_none() -> None:
    """§7:3: on a pass of unbounded audience the search asks for no episode."""
    value, _ = await _shown("search_episodes", {"episodes": EpisodesFound(unbounded=True)})

    assert value == {"page": 1, "episodes": "none"}


async def test_a_marked_summary_a_search_shows_is_outside_content_read() -> None:
    """§6:4, ADR-0303 §3:6: a marked summary shown marks the round's notes."""
    marked = MatterShown(
        story_id="story:venue",
        summary_version=1,
        first_line="The venue wrote",
        outside=True,
        story_score=STORY_SCORE,
    )
    found = EpisodesFound(
        episodes=(EpisodeShown(record=_episode("activation:one"), matters=(marked,)),)
    )
    value, planned = await _shown("search_episodes", {"episodes": found})

    (episode,) = value["episodes"]
    assert "summary_outside_content" in episode["in_matters"][0]
    assert planned.round.notes_marked


async def test_an_outside_episode_a_search_shows_is_withheld_and_read() -> None:
    """§6:4, §7:2: an outside episode's input is withheld, and it is outside content read."""
    outside = _episode("activation:mail", parties=UNIDENTIFIED_WORDS, text="the mail's own words")
    found = EpisodesFound(episodes=(EpisodeShown(record=outside),))
    value, planned = await _shown("search_episodes", {"episodes": found})

    assert "the mail's own words" not in json.dumps(value)
    view = tag(value["episodes"][0]["episode"], "episode")
    assert (view.get("label"), view.get("outside")) == ("E1", "yes")
    assert planned.round.notes_marked


# --- §9: the origin's older history ----------------------------------------------------------


async def test_an_older_history_that_cannot_be_read_says_so() -> None:
    """§9:4: a place with no window, or no member to read it, cannot be read here."""
    value, _ = await _shown("read_older_history", {"history": OlderHistory(readable=False)})

    assert value == "this place's older history cannot be read here"


async def test_an_older_history_with_nothing_older_says_so() -> None:
    """§9:4: where the window already showed all its source holds, nothing is older."""
    value, _ = await _shown("read_older_history", {"history": OlderHistory(readable=True)})

    assert value.startswith("nothing older")


async def test_older_items_are_shown_as_the_place_window_shows_items() -> None:
    """§9:3: by author, linked to an episode by label, someone else's withheld."""
    history = OlderHistory(
        readable=True,
        items=(
            PlaceItem(author=PlaceAuthor.USER, text="book it", episode_id="activation:old"),
            PlaceItem(author=PlaceAuthor.OTHER, text="a forward's own words"),
        ),
        more=True,
    )
    value, _ = await _shown("read_older_history", {"history": history})

    mine, forwarded = (tag(one, "message") for one in value["items"])
    # ADR-0364 §4:2: a tag's ``from`` names the person by their ``P`` label.
    assert (mine.get("from"), mine.text, mine.get("episode")) == ("P1", "book it", "E1")
    assert "a forward's own words" not in json.dumps(value)
    assert (forwarded.get("withheld"), forwarded.text) == ("yes", None)
    assert "page 2" in value["more"]


async def test_earlier_episodes_of_an_episode_window_are_shown_as_short_views() -> None:
    """§9:2: each earlier episode by its E label and short view."""
    history = OlderHistory(readable=True, episodes=(_episode("activation:old"),))
    value, _ = await _shown("read_older_history", {"history": history})

    (episode,) = value["episodes"]
    view = tag(episode, "episode")
    assert view.get("label") == "E1"
    assert view.get("ended") == "completed, returned"


# --- §10: one episode's full record ---------------------------------------------------------


def _with_calls(record: EpisodicMemory, *entries: RecordedCall) -> EpisodicMemory:
    processing = record.processing_record
    assert processing is not None
    whole = EpisodeProcessingRecord.model_validate(
        {**processing.model_dump(), "call_records": [one.model_dump() for one in entries]}
    )
    return record.model_copy(update={"processing_record": whole})


def _entry(round_id: str, call_id: str, capability: str, **fields: Any) -> RecordedCall:
    return RecordedCall(
        round=round_id,
        call_id=call_id,
        capability=capability,
        effect=False,
        recorded_at=_AT,
        **fields,
    )


def _full_record() -> EpisodicMemory:
    searched = _earlier(
        "round:one",
        notes="looking for the dentist",
        calls=(
            ProposedCall(call_id="c1", name="search_memory", arguments={"query": "dentist"}),
            ProposedCall(call_id="c2", name="read_story", arguments={"story": "S1"}),
        ),
    )
    booked = _earlier(
        "round:two",
        follows="round:one",
        recorded_at=_AT + timedelta(seconds=1),
        notes="booking it",
        calls=(ProposedCall(call_id="c3", name="book", arguments={"slot": "9"}),),
    )
    showed = CallShowed(
        parts=(
            ShownRecord(kind=ShownRecordKind.MEMORY, id="said", score=OWNERS_STAMPS),
            ShownRecord(kind=ShownRecordKind.MEMORY, id="forgotten", score=OWNERS_STAMPS),
            ShownRecord(kind=ShownRecordKind.EPISODE, id="activation:other", score=OWNERS_STAMPS),
        ),
        cut=True,
    )
    return _with_calls(
        _episode("activation:full", rounds=(searched, booked)),
        _entry("round:one", "c1", "search_memory", outcome=CallOutcomeKind.DONE, showed=showed),
        _entry(
            "round:one",
            "c2",
            "read_story",
            outcome=CallOutcomeKind.DONE,
            showed=CallShowed(
                parts=(
                    ShownRecord(
                        kind=ShownRecordKind.STORY,
                        id="story:dentist",
                        summary_version=1,
                        score=OWNERS_STAMPS,
                    ),
                )
            ),
        ),
        _entry("round:two", "c3", "book", outcome=CallOutcomeKind.DONE),
    )


def _read(record: EpisodicMemory, *, owner_records: bool = True, **fields: Any) -> EpisodeRead:
    values: dict[str, Any] = {
        "episode_id": record.id,
        "record": record,
        "projection": project_episode(
            record, excerpt_chars=500, owner_records=owner_records, full_view=True
        ),
        "page_size": 20,
    }
    values.update(fields)
    return EpisodeRead(**values)


async def test_a_full_view_shows_its_parts_in_order_and_records_as_held_now() -> None:
    """§10:3, §10:6-§10:7, §10:9: notes and calls in order; records read again.

    A memory forgotten since is left out with nothing said; a story is shown by its label
    and its summary's first line, an episode by its label alone, each as held now; what a
    call showed past the bound, and a call whose entry kept nothing of it, say so.
    """
    record = _full_record()
    said = _remembered("said", MemorySource.USER_ASSERTED, "dentist with Dr Rao")
    read = _read(
        record,
        memories={"said": said},
        stories={
            "story:dentist": MatterShown(
                story_id="story:dentist",
                summary_version=3,
                first_line="The dentist, now.",
                story_score=STORY_SCORE,
            )
        },
        episodes=frozenset({"activation:other"}),
    )

    value, _ = await _shown("read_episode", {"full": read}, owner_records=True)

    assert value["label"] == "E1"
    assert value["response"] == "Booked a table earlier."
    notes, searched, story, booking_notes, booked = value["parts"]
    assert notes == {"round": 1, "notes": "looking for the dentist"}
    # ADR-0364 §8:4-§8:5: a recorded call is shown under its tool's name now.
    assert searched["tool"] == "search_memories"
    memory, episode, rest = searched["showed"]
    remembered = tag(memory["memory"], "memory")
    assert (remembered.get("label"), remembered.text) == ("M1", "dentist with Dr Rao")
    assert memory["shown"].startswith("as it is held now")
    assert episode == {"label": "E2", "shown": "as it is held now, not as it was then"}
    assert rest == "the rest of what it showed is no longer kept"
    assert "forgotten" not in json.dumps(value)
    assert story["showed"][0]["summary"] == "The dentist, now."
    assert booking_notes["round"] == 2
    assert booked["showed"] == "no longer kept"


async def test_a_full_view_on_a_pass_without_owner_records_shows_no_part() -> None:
    """§10:5: the input, the meaning and how it ended, and nothing of notes or calls."""
    read = _read(_full_record(), owner_records=False)

    value, _ = await _shown("read_episode", {"full": read})

    assert "parts" not in value
    assert "looking for the dentist" not in json.dumps(value)
    assert value["ended"] == "completed: returned"


async def test_a_full_view_comes_in_pages() -> None:
    """§6:6: the call names a page, and the result says whether there are more."""
    read = _read(_full_record(), page_size=2)

    value, _ = await _shown("read_episode", {"full": read}, owner_records=True)

    assert len(value["parts"]) == 2
    assert "page 2" in value["more"]
    later = _read(_full_record(), page_size=2, page=3)
    value, _ = await _shown("read_episode", {"full": later}, owner_records=True)
    assert len(value["parts"]) == 1
    assert "more" not in value


async def test_a_running_episode_and_one_no_longer_kept_say_so() -> None:
    """§10:2, §10:9: an open episode's work is still running; a gone one is not kept."""
    running, _ = await _shown(
        "read_episode", {"full": EpisodeRead(episode_id="activation:live", running=True)}
    )
    gone, _ = await _shown("read_episode", {"full": EpisodeRead(episode_id="activation:gone")})

    assert "still running" in running["full_record"]
    assert gone["full_record"] == "its record is no longer kept"


def test_the_full_view_places_each_call_after_its_rounds_notes() -> None:
    """§10:3: in the order they happened, a round's notes before its calls."""
    projection = project_episode(
        _full_record(), excerpt_chars=500, owner_records=True, full_view=True
    )

    kinds = [type(part).__name__ for part in full_view_parts(projection)]

    assert kinds == [
        "ProjectedRound",
        "ProjectedCall",
        "ProjectedCall",
        "ProjectedRound",
        "ProjectedCall",
    ]


# --- §11:2-§11:4: what a done call's entry keeps ----------------------------------------------


def test_a_search_keeps_the_records_it_showed_by_id_and_nothing_of_the_digests() -> None:
    """§11:2-§11:3: record by record, never a copy; an outside one leaves nothing."""
    said = _remembered("said", MemorySource.USER_ASSERTED, "dentist with Dr Rao")
    turned = _remembered("turned", MemorySource.EXTERNAL, "dentist moved to 3pm")
    outcome = CallOutcome(
        "r", "c1", CallOutcomeKind.DONE, result_id="x", digested=True, records=(said, turned)
    )

    showed = call_showed(outcome, bound=100)

    # ADR-0417 §6:2 (ruling S1): the record read, by its own score as read.
    assert showed == CallShowed(
        parts=(ShownRecord(kind=ShownRecordKind.MEMORY, id="said", score=said.score),)
    )
    assert "Dr Rao" not in showed.model_dump_json()


def test_a_digested_result_keeps_nothing_and_a_raw_one_its_own_words() -> None:
    """§11:3: a result held for a digest keeps nothing; one shown whole keeps its words."""
    digested = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", digested=True)
    raw = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", result={"free": ["9:00"]})

    assert call_showed(digested, bound=100, capability="booking_availability") == CallShowed()
    assert call_showed(raw, bound=100, capability="booking_availability") == CallShowed(
        parts=(ShownText(text='{"free": ["9:00"]}', score=reach_score(None)),)
    )


def test_a_results_own_words_carry_the_score_the_cut_reads_the_result_at() -> None:
    """ADR-0417 §6:2, the coordinator's ruling of 2026-12-08: a call's own result words
    carry the say, level and people the cut reads that result at (``said_of``,
    ``people_of``), by §9's conversion: the hub's stamp where the result adds no one, a
    stranger's where the cut reads it as a source's text, and no one's, unread, where no
    ruling places it. The capability acting recorded it ran wins over the one called."""
    raw = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", result={"n": 1})
    unknown = Stamp(speaker=UNKNOWN, viewers=Viewers.anyone())
    nobody = Stamp(speaker=UNKNOWN, viewers=Viewers.named(()))

    def score(outcome: CallOutcome, capability: str | None) -> Score:
        showed = call_showed(outcome, bound=100, capability=capability)
        assert showed is not None
        (part,) = showed.parts
        assert isinstance(part, ShownText)
        return part.score

    assert score(raw, "report_current_time") == Score.of(HUB_STAMP)
    assert score(raw, "search_web") == Score.of(unknown)
    assert score(raw, "search_memories") == Score.of(nobody)
    assert score(raw, "no_such_tool") == Score.of(nobody)
    assert score(raw, None) == Score.of(nobody)
    ran = replace(raw, ran="search_web")
    assert score(ran, "report_current_time") == Score.of(unknown)


def test_a_story_read_keeps_the_story_by_the_summary_version_it_showed() -> None:
    """§11:2: a story also by its summary version, and the episodes its view showed."""
    view = _story(summary_version=4)
    outcome = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", story=view)

    showed = call_showed(outcome, bound=1000)

    assert showed is not None
    # Ruling S1: the story header's own score as its view read it.
    assert showed.parts[0] == ShownRecord(
        kind=ShownRecordKind.STORY, id=view.story_id, summary_version=4, score=STORY_SCORE
    )


def test_a_search_of_episodes_keeps_each_episode_and_its_matters() -> None:
    matter = MatterShown(
        story_id="story:dentist",
        summary_version=2,
        first_line="The dentist.",
        story_score=STORY_SCORE,
    )
    found = EpisodesFound(
        episodes=(EpisodeShown(record=_episode("activation:one"), matters=(matter,)),)
    )
    outcome = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", episodes=found)
    (shown,) = found.episodes

    # Ruling S1: the episode and the story header, each by its own score as read.
    assert call_showed(outcome, bound=1000) == CallShowed(
        parts=(
            ShownRecord(
                kind=ShownRecordKind.EPISODE, id="activation:one", score=shown.record.score
            ),
            ShownRecord(
                kind=ShownRecordKind.STORY,
                id="story:dentist",
                summary_version=2,
                score=STORY_SCORE,
            ),
        )
    )


def test_what_a_call_showed_is_cut_to_the_bound_and_the_cut_carried() -> None:
    """§11:4: past the bound the rest is left out, a text cut to what fits."""
    raw = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", result="a" * 50)

    showed = call_showed(raw, bound=10, capability="search_web")

    # ADR-0417 §6:2: a text cut short keeps the score of the text it was cut from.
    cut_from = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))
    assert showed == CallShowed(parts=(ShownText(text='"aaaaaaaaa', score=cut_from),), cut=True)


def test_a_call_not_done_keeps_nothing_of_what_it_showed() -> None:
    """§11:2: only a done call's entry keeps what its result showed."""
    refused = CallOutcome("r", "c1", CallOutcomeKind.REFUSED, reason="no")

    assert call_showed(refused, bound=10) is None


def test_a_full_views_page_keeps_the_episode_and_each_record_shown_again() -> None:
    """§11:2: the episode by reference, then each record its page showed as held now."""
    said = _remembered("said", MemorySource.USER_ASSERTED, "dentist with Dr Rao")
    read = _read(_full_record(), memories={"said": said})
    outcome = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", full=read)

    showed = call_showed(outcome, bound=1000)

    # Ruling S1: the episode read and the memory read again, each by its own score.
    assert read.record is not None
    assert showed == CallShowed(
        parts=(
            ShownRecord(
                kind=ShownRecordKind.EPISODE, id="activation:full", score=read.record.score
            ),
            ShownRecord(kind=ShownRecordKind.MEMORY, id="said", score=said.score),
        )
    )


# --- §8:2: a story read reads any story planning holds a label for ---------------------------


async def test_a_story_read_names_a_matter_an_episode_search_showed() -> None:
    """§8:2: a matter planning was not shown, named by a search's result, reads by its label.

    Planning's check maps any S label it holds to the story's id, whichever result gave it.
    """
    _, search = _looked("search_episodes", query="dentist")
    matter = MatterShown(
        story_id="story:dentist",
        summary_version=1,
        first_line="The dentist.",
        story_score=STORY_SCORE,
    )
    found = EpisodesFound(
        episodes=(EpisodeShown(record=_episode("activation:one"), matters=(matter,)),)
    )
    read = ProposedCall(call_id="c2", name="read_matter", arguments={"matter": "S1"})
    stage, _, _ = _stage(RoundResponse(calls=(search,)), RoundResponse(calls=(read,)))
    given = _inputs(
        capabilities=(*_TOOLS, READ_STORY, SEARCH_EPISODES),
        label_arguments=LOOK_UP_LABEL_ARGUMENTS,
    )
    first = await stage.plan(given)
    outcome = CallOutcome(
        first.round.id, "c1", CallOutcomeKind.DONE, result_id="r:1", episodes=found
    )

    planned = await _next_round(stage, given, first, outcomes=(outcome,))

    (call,) = planned.calls
    assert call.call.arguments["matter"] == "story:dentist"


# --- review round 1: what a relayed item, and a full view's matters, show --------------------


async def test_an_older_item_of_a_relayed_input_is_withheld_and_kept_by_nothing() -> None:
    """ADR-0351 §5:7, §9:3, §11:2: withheld as a forward is, and never kept as shown."""
    history = OlderHistory(
        readable=True,
        items=(
            PlaceItem(
                author=PlaceAuthor.USER, text="the dentist's own words", episode_id="activation:r"
            ),
            PlaceItem(
                author=PlaceAuthor.ASSISTANT,
                text="noted",
                episode_id="activation:r",
                score=OWNERS_STAMPS,
            ),
        ),
        relayed=frozenset({"activation:r"}),
    )
    value, _ = await _shown("read_older_history", {"history": history})
    outcome = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", history=history)

    assert "the dentist's own words" not in json.dumps(value)
    assert tag(value["items"][1], "message").text == "noted"
    showed = call_showed(outcome, bound=1000)
    assert showed is not None
    assert "the dentist's own words" not in showed.model_dump_json()
    assert showed.parts == (
        # ADR-0417 §6:2, §4:14: an older message's words carry its score as read.
        ShownText(text='{"from": "assistant", "text": "noted"}', score=OWNERS_STAMPS),
        # Ruling S2: the episode both items link to is only named, so it carries the
        # scores of the items that named it, taken together: the first's unread (it
        # records none), the second's as read.
        ShownRecord(
            kind=ShownRecordKind.EPISODE,
            id="activation:r",
            score=scores_together(_NO_ONES, OWNERS_STAMPS),
        ),
    )


async def test_a_withheld_relayed_item_keeps_its_episode_link() -> None:
    """ADR-0358 §9:3, review round 4: its words withheld, its episode still labelled."""
    history = OlderHistory(
        readable=True,
        items=(
            PlaceItem(
                author=PlaceAuthor.USER,
                text="the dentist's own words",
                episode_id="activation:relayed",
            ),
        ),
        relayed=frozenset({"activation:relayed"}),
    )

    value, planned = await _shown("read_older_history", {"history": history})

    (item,) = value["items"]
    shown = tag(item, "message")
    assert (shown.get("withheld"), shown.text) == ("yes", None)
    assert shown.get("episode") == "E1"
    assert (
        PlanningLabel(label="E1", kind=LabelKind.EPISODE, id="activation:relayed") in planned.labels
    )


async def test_a_full_view_names_the_matters_its_episode_belongs_to() -> None:
    """§8:1: the episode look-up names the episode's matters, as a search does."""
    matter = MatterShown(
        story_id="story:dentist",
        summary_version=2,
        first_line="The dentist.",
        story_score=STORY_SCORE,
    )
    read = _read(_full_record(), matters=(matter,))
    outcome = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", full=read)

    value, planned = await _shown("read_episode", {"full": read}, owner_records=True)

    assert value["in_matters"] == [{"label": "S1", "summary": "The dentist."}]
    assert PlanningLabel(label="S1", kind=LabelKind.STORY, id="story:dentist") in planned.labels
    showed = call_showed(outcome, bound=1000)
    assert showed is not None
    assert (
        ShownRecord(
            kind=ShownRecordKind.STORY, id="story:dentist", summary_version=2, score=STORY_SCORE
        )
        in showed.parts
    )


def test_a_task_listing_keeps_its_activations_by_episode_and_none_of_their_words() -> None:
    """§11:2, §10:6: a list pull's activations by reference, never their inputs' words."""
    from ai_assistant.orchestration.task_scheduler import (  # noqa: PLC0415
        ActivationEntry,
        TaskListing,
    )

    entry = ActivationEntry(
        activation_id="busy",
        started="09:00",
        place="the hub chat",
        status="running",
        input="My private appointment details",
        outside=False,
    )
    listing = TaskListing(running=(entry,), listed=True)
    outcome = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", tasks=listing)

    showed = call_showed(outcome, bound=1000)

    # Ruling S2: only named, by the listing's score; a listing that carries no record of
    # what it was built from is no one's, unread, as the cut reads it.
    assert showed == CallShowed(
        parts=(ShownRecord(kind=ShownRecordKind.EPISODE, id="activation:busy", score=_NO_ONES),)
    )


def test_every_episode_a_stop_or_a_listing_labelled_is_kept() -> None:
    """§11:2: each task's parent, and each activation a stopped one set up still live."""
    from ai_assistant.orchestration.planning import PeerShown  # noqa: PLC0415
    from ai_assistant.orchestration.task_scheduler import (  # noqa: PLC0415
        ActivationEntry,
        StillLive,
        TaskEntry,
        TaskListing,
    )

    def task(task_id: str, parent: str) -> TaskEntry:
        return TaskEntry(
            task_id=task_id,
            state="pending",
            falls_due="tomorrow 09:00",
            instruction="Remind them of the dentist",
            outside=False,
            places=(),
            author="the user",
            parent=parent,
            parent_text="the reminder they asked for",
        )

    child = ActivationEntry(
        activation_id="child",
        started="09:00",
        place="the hub chat",
        status="running",
        input="My private appointment details",
        outside=False,
    )
    stopped = PeerShown(
        activation_id="parent",
        stopped=True,
        set_up=StillLive(read=True, tasks=(task("t1", "planner"),), activations=(child,)),
    )
    listing = TaskListing(scheduled=(task("t2", "asker"),), listed=True)

    for value, expected in (
        ({"peer": stopped}, ("activation:parent", "activation:planner", "activation:child")),
        ({"tasks": listing}, ("activation:asker",)),
    ):
        outcome = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", **value)
        showed = call_showed(outcome, bound=1000)
        # Ruling S2: each only named, by the score of the view or listing naming it.
        assert showed == CallShowed(
            parts=tuple(
                ShownRecord(kind=ShownRecordKind.EPISODE, id=one, score=_NO_ONES)
                for one in expected
            )
        )
        assert "Remind them" not in showed.model_dump_json()
        assert "private appointment" not in showed.model_dump_json()


# --- ADR-0417 §6:2: a shown record's score (the coordinator's rulings S1, S2) -------------

#: The owner's own words at normal, seen by the owner alone, as a reader recorded them.
_OWNERS_ALONE: Final = Recorded(
    people=PeopleSet.owner(), said=Said(say=OWNERS_SAY, level=Sureness.NORMAL)
)

#: :data:`_OWNERS_ALONE` by ADR-0417 §9's conversion: the owner at normal, the owner alone.
_OWNERS_ALONE_SCORE: Final = Score.of(
    Stamp(
        speaker=OWNER_PERSON_ID, viewers=Viewers.named((OWNER_PERSON_ID,)), sureness=Sureness.NORMAL
    )
)


def _kept(showed: CallShowed | None) -> dict[str, Score]:
    """Each record an entry keeps, by id, with its score."""
    assert showed is not None
    return {one.id: one.score for one in showed.parts if isinstance(one, ShownRecord)}


def test_what_a_story_standing_names_carries_the_standings_score() -> None:
    """Ruling S2: a standing's merged-into and related stories and its episodes are only
    named, so each carries the score of the standing they are named in, as the cut reads
    it (``standing_from``), while the story read keeps its own header's score (S1)."""
    from ai_assistant.core.types import (  # noqa: PLC0415
        StoryEffectState,
        StoryHeader,
        StoryRelated,
        StoryRelation,
        StoryStanding,
        StoryStandingEffect,
        StoryStandingEpisode,
    )

    header = StoryHeader(
        story_id="story:trip",
        created_at=_AT,
        merged_into=None,
        score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
    )
    standing = StoryStanding(
        story=header,
        done=(StoryStandingEffect(activation_id="booked", state=StoryEffectState.DONE, at=_AT),),
        recent=(
            StoryStandingEpisode(
                activation_id="moment",
                occurred_at=_AT,
                meaning="went",
                in_progress=False,
                outside=False,
            ),
        ),
        related=(
            StoryRelated(relation=StoryRelation.PART_OF, story_id="story:year", member_count=2),
        ),
    )
    built = BuiltFrom((_OWNERS_ALONE,))
    view = _story(standing=standing, standing_from=built)
    merged = _story(
        standing=standing.model_copy(
            update={"story": header.model_copy(update={"merged_into": "story:into"})}
        ),
        standing_from=built,
    )

    standing_kept = _kept(
        call_showed(
            CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", story=view), bound=1000
        )
    )
    merged_kept = _kept(
        call_showed(
            CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", story=merged), bound=1000
        )
    )

    assert standing_kept == {
        "story:trip": STORY_SCORE,
        "activation:booked": _OWNERS_ALONE_SCORE,
        "activation:moment": _OWNERS_ALONE_SCORE,
        "story:year": _OWNERS_ALONE_SCORE,
    }
    assert merged_kept == {"story:trip": STORY_SCORE, "story:into": _OWNERS_ALONE_SCORE}


def test_a_peer_and_what_a_listing_names_carry_the_score_of_their_view() -> None:
    """Ruling S2: a stopped work's episode is named by its view (``built_from``), and what
    it set up still live by the listing it is shown in (``tasks_from``)."""
    from ai_assistant.orchestration.planning import PeerShown  # noqa: PLC0415
    from ai_assistant.orchestration.task_scheduler import (  # noqa: PLC0415
        ActivationEntry,
        StillLive,
    )

    child = ActivationEntry(
        activation_id="child",
        started="09:00",
        place="the hub chat",
        status="running",
        input="their words",
        outside=False,
    )
    stopped = PeerShown(
        activation_id="parent",
        stopped=True,
        built_from=BuiltFrom((_OWNERS_ALONE,)),
        set_up=StillLive(read=True, activations=(child,)),
    )
    outcome = CallOutcome(
        "r",
        "c1",
        CallOutcomeKind.DONE,
        result_id="x",
        peer=stopped,
        tasks_from=BuiltFrom((Recorded(people=PeopleSet.anyone(), said=NOTHING),)),
    )

    assert _kept(call_showed(outcome, bound=1000)) == {
        "activation:parent": _OWNERS_ALONE_SCORE,
        "activation:child": Score.of(HUB_STAMP),
    }


def test_a_full_view_names_what_it_did_not_read_by_what_named_it() -> None:
    """Rulings S1 and S2: the episode read carries its own score; an episode its full view
    names, still held, the score of that view, the episode read; and an episode still
    running, which the look-up did not read, the look-up's own answer's, built from no
    record: the hub's stamp at anyone."""
    record = _full_record()
    read = _read(record, episodes=frozenset({"activation:other"}))
    running = EpisodeRead(episode_id="activation:busy", running=True)

    full = _kept(
        call_showed(
            CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", full=read), bound=1000
        )
    )
    busy = _kept(
        call_showed(
            CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", full=running), bound=1000
        )
    )

    assert full == {"activation:full": record.score, "activation:other": record.score}
    assert busy == {"activation:busy": Score.of(HUB_STAMP)}


def test_a_record_read_and_named_in_one_result_keeps_the_score_it_was_read_at() -> None:
    """Ruling S1 over S2: an episode a history item links to, and the history also shows,
    carries its own score as read, not the item's."""
    earlier = _episode("activation:earlier")
    history = OlderHistory(
        readable=True,
        items=(
            PlaceItem(
                author=PlaceAuthor.ASSISTANT,
                text="noted",
                episode_id=earlier.id,
                score=OWNERS_STAMPS,
            ),
        ),
        episodes=(earlier,),
    )
    outcome = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", history=history)

    assert _kept(call_showed(outcome, bound=1000)) == {earlier.id: earlier.score}


def test_a_story_whose_view_carries_no_score_of_its_own_is_never_kept_unscored() -> None:
    """ADR-0417 §6:2: no score is made up for a story shown whose own score was not read."""
    view = _story(story_score=None)
    outcome = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", story=view)

    with pytest.raises(RuntimeError, match="without the score"):
        call_showed(outcome, bound=1000)


# --- the probe: what an entry keeps is what the rendering labels (diagnosis at R4) -----------


def _probe_cases() -> list[tuple[str, dict[str, Any]]]:
    """One result of each shape whose rendering names records under labels."""
    from ai_assistant.core.types import (  # noqa: PLC0415
        StoryHeader,
        StoryRelated,
        StoryRelation,
        StoryStanding,
        StoryStandingEpisode,
    )
    from ai_assistant.orchestration.planning import PeerShown  # noqa: PLC0415
    from ai_assistant.orchestration.task_scheduler import (  # noqa: PLC0415
        ActivationEntry,
        StillLive,
        TaskEntry,
        TaskListing,
    )

    def task(task_id: str, parent: str) -> TaskEntry:
        return TaskEntry(
            task_id=task_id,
            state="pending",
            falls_due="tomorrow",
            instruction="remind them",
            outside=False,
            places=(),
            parent=parent,
            parent_text="a reminder",
            author="the user",
        )

    def running(activation_id: str) -> ActivationEntry:
        return ActivationEntry(
            activation_id=activation_id,
            started="09:00",
            place="the hub chat",
            status="running",
            input="their words",
            outside=False,
        )

    standing = StoryStanding(
        story=StoryHeader(
            story_id="story:trip",
            created_at=_AT,
            merged_into=None,
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        ),
        recent=(
            StoryStandingEpisode(
                activation_id="moment",
                occurred_at=_AT,
                meaning="went",
                in_progress=False,
                outside=False,
            ),
        ),
        related=(
            StoryRelated(relation=StoryRelation.PART_OF, story_id="story:year", member_count=2),
        ),
    )
    view = _story(
        summary_version=3,
        newer=(_episode("activation:newer"),),
        inherited=(
            _short("story:summer", episodes=(_episode("activation:inherited"),), summary_version=2),
        ),
        standing=standing,
    )
    said = _remembered("said", MemorySource.USER_ASSERTED, "dentist with Dr Rao")
    matter = MatterShown(
        story_id="story:dentist",
        summary_version=2,
        first_line="The dentist.",
        story_score=STORY_SCORE,
    )
    return [
        ("read_story", {"story": view}),
        (
            "list_tasks",
            {
                "tasks": TaskListing(
                    running=(running("busy"),),
                    scheduled=(task("t1", "asker"),),
                    recent=(running("done"),),
                    listed=True,
                )
            },
        ),
        (
            "stop_activation",
            {
                "peer": PeerShown(
                    activation_id="parent",
                    stopped=True,
                    set_up=StillLive(
                        tasks=(task("t2", "planner"),), activations=(running("child"),)
                    ),
                )
            },
        ),
        (
            "search_episodes",
            {
                "episodes": EpisodesFound(
                    episodes=(EpisodeShown(record=_episode("activation:one"), matters=(matter,)),)
                )
            },
        ),
        (
            "read_older_history",
            {
                "history": OlderHistory(
                    readable=True,
                    items=(
                        PlaceItem(author=PlaceAuthor.USER, text="hi", episode_id="activation:old"),
                    ),
                    episodes=(_episode("activation:earlier"),),
                )
            },
        ),
        (
            "read_episode",
            {
                "full": _read(
                    _full_record(),
                    memories={"said": said},
                    stories={"story:dentist": matter},
                    episodes=frozenset({"activation:other"}),
                    matters=(
                        MatterShown(
                            story_id="story:in",
                            summary_version=1,
                            first_line="In.",
                            story_score=STORY_SCORE,
                        ),
                    ),
                )
            },
        ),
    ]


async def test_an_entry_keeps_exactly_the_records_its_result_is_shown_under_labels() -> None:
    """§11:2: for every shape, the records kept are those the briefing labels in the result."""
    for name, fields in _probe_cases():
        _, planned = await _shown(name, fields, owner_records=True)
        earlier, _ = _looked(name)
        outcome = CallOutcome(
            earlier.id, "c1", CallOutcomeKind.DONE, result_id="result:1", **fields
        )
        labelled = {
            (one.kind.value, one.id)
            for one in planned.labels
            if one.kind in (LabelKind.MEMORY, LabelKind.EPISODE, LabelKind.STORY)
        }

        showed = call_showed(outcome, bound=10_000)

        assert showed is not None, name
        kept = {(one.kind.value, one.id) for one in showed.parts if isinstance(one, ShownRecord)}
        assert labelled, name
        assert kept == labelled, name
        assert not showed.cut, name


def test_a_story_read_keeps_each_story_by_the_version_its_view_showed() -> None:
    """§11:2: the story read and each larger story's short view, by their versions."""
    view = _story(summary_version=3, inherited=(_short("story:summer", summary_version=2),))
    outcome = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", story=view)

    showed = call_showed(outcome, bound=1000)

    assert showed is not None
    versions = {
        one.id: one.summary_version
        for one in showed.parts
        if isinstance(one, ShownRecord) and one.kind is ShownRecordKind.STORY
    }
    assert versions == {view.story_id: 3, "story:summer": 2}


def test_a_story_shown_twice_keeps_the_version_it_was_first_shown_at() -> None:
    """§11:2: two episodes of one story, its summary rewritten between their reads."""
    first = MatterShown(
        story_id="story:dentist",
        summary_version=1,
        first_line="Version one.",
        story_score=STORY_SCORE,
    )
    later = MatterShown(
        story_id="story:dentist",
        summary_version=2,
        first_line="Version two.",
        story_score=STORY_SCORE,
    )
    hidden = MatterShown(
        story_id="story:hidden", summary_version=4, withheld=True, story_score=STORY_SCORE
    )
    found = EpisodesFound(
        episodes=(
            EpisodeShown(record=_episode("activation:one"), matters=(first, hidden)),
            EpisodeShown(record=_episode("activation:two"), matters=(later,)),
        )
    )
    outcome = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", episodes=found)

    showed = call_showed(outcome, bound=1000)

    assert showed is not None
    stories = [
        (one.id, one.summary_version)
        for one in showed.parts
        if isinstance(one, ShownRecord) and one.kind is ShownRecordKind.STORY
    ]
    assert stories == [("story:dentist", 1), ("story:hidden", None)]


def test_a_matter_planning_held_a_label_for_keeps_no_summary_version() -> None:
    """§8:1, §11:2: a matter already labelled is shown by its label alone, so it showed
    no summary, though its summary moved on since it was labelled."""
    matter = MatterShown(
        story_id="story:dentist",
        summary_version=2,
        first_line="Version two.",
        story_score=STORY_SCORE,
    )
    found = EpisodesFound(
        episodes=(EpisodeShown(record=_episode("activation:one"), matters=(matter,)),)
    )
    outcome = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", episodes=found)

    showed = call_showed(outcome, bound=1000, labels=_held("story:dentist"))
    (shown,) = found.episodes

    assert showed == CallShowed(
        parts=(
            ShownRecord(
                kind=ShownRecordKind.EPISODE, id="activation:one", score=shown.record.score
            ),
            ShownRecord(kind=ShownRecordKind.STORY, id="story:dentist", score=STORY_SCORE),
        )
    )


def _held(*stories: str) -> ShowingLabels:
    return ShowingLabels(
        tuple(
            PlanningLabel(label=f"S{at}", kind=LabelKind.STORY, id=one)
            for at, one in enumerate(stories, 1)
        )
    )


def test_a_full_view_page_keeps_only_the_summaries_it_rendered() -> None:
    """§10:4, §11:2: a page heads with its matters, an already labelled one by its label
    alone, and a story only a later page shows again keeps no version on this page."""
    now = MatterShown(
        story_id="story:dentist",
        summary_version=2,
        first_line="Version two.",
        story_score=STORY_SCORE,
    )
    read = _read(
        _full_record(),
        page_size=1,
        page=1,
        matters=(now,),
        stories={"story:dentist": now},
    )
    outcome = CallOutcome("r", "c1", CallOutcomeKind.DONE, result_id="x", full=read)

    held = call_showed(outcome, bound=1000, labels=_held("story:dentist"))
    fresh = call_showed(outcome, bound=1000)

    assert _story_versions(held) == [("story:dentist", None)]
    assert _story_versions(fresh) == [("story:dentist", 2)]


def _story_versions(showed: CallShowed | None) -> list[tuple[str, int | None]]:
    assert showed is not None
    return [
        (one.id, one.summary_version)
        for one in showed.parts
        if isinstance(one, ShownRecord) and one.kind is ShownRecordKind.STORY
    ]


def test_results_rendered_in_turn_read_each_under_the_labels_before_it() -> None:
    """§11:2, §11:4: a second result naming a story the first showed shows it by its label
    alone, though the first's entry was cut before it kept that story."""
    first = MatterShown(
        story_id="story:dentist",
        summary_version=1,
        first_line="Version one.",
        story_score=STORY_SCORE,
    )
    later = MatterShown(
        story_id="story:dentist",
        summary_version=2,
        first_line="Version two.",
        story_score=STORY_SCORE,
    )
    labels = ShowingLabels()
    shown = [
        call_showed(
            CallOutcome(
                "r",
                call_id,
                CallOutcomeKind.DONE,
                result_id=f"x{call_id}",
                episodes=EpisodesFound(
                    episodes=(EpisodeShown(record=_episode(f"activation:{call_id}"), matters=(m,)),)
                ),
            ),
            bound=27,
            labels=labels,
        )
        for call_id, m in (("a-much-longer-one", first), ("2", later))
    ]

    assert shown == [
        CallShowed(cut=True),
        CallShowed(
            parts=(
                ShownRecord(
                    kind=ShownRecordKind.EPISODE,
                    id="activation:2",
                    score=_episode("activation:2").score,
                ),
                ShownRecord(kind=ShownRecordKind.STORY, id="story:dentist", score=STORY_SCORE),
            )
        ),
    ]


def _dentist_now(version: int, line: str, notes: int) -> StorySummaryState:
    """The dentist matter as the store holds it, at ``version``, with ``notes`` pending."""
    return StorySummaryState(
        story=StoryHeader(
            story_id="story:dentist",
            created_at=_AT - timedelta(days=3),
            merged_into=None,
            score=placed_home_stamps(RecordHome.owners(), OWNERS_SCORE),
        ),
        summary=StorySummary(
            version=version, lines=(StorySummaryLine(text=line),), written_at=_AT, outside=False
        ),
        pending_notes=tuple(
            StoryNote(
                note_id=one,
                text="a note",
                author=StoryNoteAuthor.PLANNING,
                written_during="earlier",
                outside=False,
                written_at=_AT,
                score=converted_score(OWNERS_SAY, LOWERS_NOTHING, OWNERS_SCORE),
            )
            for one in range(1, notes + 1)
        ),
        pending_episodes=(),
        as_of=3,
    )


async def test_a_matter_a_search_showed_is_named_when_it_changes() -> None:
    """ADR-0359 §2:1, review round 3: a matter a call's result showed is one the work saw.

    Its summary is compared by the version the search showed; it showed no note, so the
    notes pending at the first read after it are its baseline, not news.
    """
    matter = MatterShown(
        story_id="story:dentist",
        summary_version=2,
        first_line="The dentist.",
        story_score=STORY_SCORE,
    )
    found = EpisodesFound(
        episodes=(EpisodeShown(record=_episode("activation:one"), matters=(matter,)),)
    )
    _, call = _looked("search_episodes", query="dentist")
    listing = ProposedCall(call_id="c2", name="list_tasks", arguments={})
    stage, completer, _ = _stage(
        RoundResponse(calls=(call,)),
        RoundResponse(calls=(listing,)),
        RoundResponse(calls=(listing.model_copy(update={"call_id": "c3"}),)),
        RoundResponse(text="ok"),
    )
    inputs = _inputs(owner_records=True)
    planned = await stage.plan(inputs)
    searched = CallOutcome(
        planned.round.id, "c1", CallOutcomeKind.DONE, result_id="result:1", episodes=found
    )
    second = await _next_round(stage, inputs, planned, outcomes=(searched,))
    assert second.work is not None
    assert "story:dentist" in second.work.shown.matters
    later = replace(inputs, rounds=(planned.round,), labels=planned.labels)
    third = await _next_round(
        stage,
        later,
        second,
        outcomes=(CallOutcome(second.round.id, "c2", CallOutcomeKind.DONE),),
        matters_now={"story:dentist": _dentist_now(2, "The dentist.", 1)},
    )
    assert completer.last_call.exchange.steps[-1].report.news.endswith(NOTHING_NEW)
    later = replace(
        later, rounds=(*later.rounds, second.round), labels=(*later.labels, *second.labels)
    )
    await _next_round(
        stage,
        later,
        third,
        outcomes=(CallOutcome(third.round.id, "c3", CallOutcomeKind.DONE),),
        matters_now={"story:dentist": _dentist_now(3, "The dentist moved.", 2)},
    )

    news = completer.last_call.exchange.steps[-1].report.news
    assert (
        "- S1 changed: its summary was rewritten, and now begins: The dentist moved; "
        "it gained a note."
    ) in news


async def test_a_recorded_call_that_needed_a_yes_reads_as_refused() -> None:
    """ADR-0364 §6:3: a call recorded needing the person's yes is shown refused, saying
    it needed approval, in a past episode's full record too."""
    asked = _earlier(
        "round:one", calls=(ProposedCall(call_id="c1", name="book", arguments={"slot": "9"}),)
    )
    record = _with_calls(
        _episode("activation:full", rounds=(asked,)),
        _entry("round:one", "c1", "book", outcome=CallOutcomeKind.NEEDS_YOU),
    )

    value, _ = await _shown("read_episode", {"full": _read(record)}, owner_records=True)

    (booked,) = [one for one in value["parts"] if one.get("tool") == "book"]
    assert booked["outcome"].startswith("refused before it ran: it needed approval")
