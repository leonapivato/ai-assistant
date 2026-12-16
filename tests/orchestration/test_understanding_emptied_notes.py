"""A part of understanding's rendering the cut emptied says only what stays true (ADR-0353 §8:2).

"Where withholding alone may have emptied a section, its note says only that nothing is
shown, which stays true." Where the mode decides, :class:`Shown` records each part of the
rendering a record it kept back would have shown or rested on, and the stage is handed that
fact: there, a note that might be untrue is the bare "Nothing is shown.", and a clause or
line that might be untrue is left out. Each case renders the part emptied by the cut, and
the same part truly empty, which reads as it does today.

From PI-b3b the people limb keeps back only a kind no bound store returns (ADR-0449 §5:1,
§5:2; ADR-0457 §2:1), so each record here is kept back on the voices' limb
(:data:`~test_cut_filter_understanding.VOICES`), which still keeps every kind, or is
another work's entry, which the people limb still keeps back.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from identity_support import owners_trigger
from story_support import episode
from test_cut_filter_understanding import (
    CHAT,
    CUES,
    CUT,
    VOICES,
    _entry,
    _fetched,
    _message,
    _recall,
    _render,
    _weak,
)
from understanding_support import Rendered

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationRecall,
    MessageAuthor,
    PeopleSet,
    Placement,
    Profile,
    RecallOutcome,
    Sureness,
    converted_score,
)
from ai_assistant.orchestration.cut import BlockKind
from ai_assistant.orchestration.person_block import KeptInMind, PersonBlock
from ai_assistant.orchestration.story_links import Candidates, ShortView
from ai_assistant.orchestration.understanding import (
    KeptFrom,
    Shown,
    TranscriptWindow,
    recall_kept_from,
)
from ai_assistant.testing import OWNERS_SCORE
from ai_assistant.testing.memories import memory
from ai_assistant.testing.person_model import profile_of
from ai_assistant.testing.scores import OWNERS_SAY, OWNERS_STAMPS

if TYPE_CHECKING:
    from ai_assistant.core.types import LevelField

pytestmark = pytest.mark.anyio

BARE: Final = "Nothing is shown."
#: The window's parts: the stimulus's opening, origin knowledge and origin memory.
WINDOW_PARTS: Final = {KeptFrom.STIMULUS, KeptFrom.ORIGIN_KNOWLEDGE, KeptFrom.ORIGIN_MEMORY}


#: The owner's work, as the engine hands it: by its trigger and its facts (ADR-0368 §9:5).
_OWNERS: Final[dict[str, Any]] = {
    "trigger": owners_trigger(CHAT, "Is the trip on?"),
    "person_id": OWNER_PERSON_ID,
}


def _profile(placement: Placement, level: LevelField = LOWERS_NOTHING) -> Profile:
    return profile_of(name="Robin", score=converted_score(OWNERS_SAY, level, placement))


def _situation(content: str) -> list[str]:
    """The situation's lines, as rendered."""
    return Rendered(content).section("The situation").splitlines()


# --- the place window: the opening, origin knowledge, origin memory, the last stimulus --


async def test_a_window_the_cut_emptied_tells_of_no_new_conversation() -> None:
    """The opening's clause, origin knowledge's note and origin memory's note, all read
    from an empty window, say nothing untrue where the cut emptied it."""
    window = TranscriptWindow(
        conversation=CHAT, messages=(_weak(_message(1, "a secret", owner=True)),)
    )
    shown = Shown(VOICES)

    kept = shown.window(window)

    assert isinstance(kept, TranscriptWindow)
    assert kept.messages == ()
    assert shown.kept_from == {*WINDOW_PARTS, KeptFrom.LAST_STIMULUS}
    emptied = await _render(channel=CHAT, window=kept, kept_from=shown.kept_from)
    assert "starting a new conversation" not in emptied.section("The stimulus")
    assert emptied.section("Stimulus origin knowledge") == BARE
    assert emptied.section("Stimulus origin memory") == BARE
    assert "secret" not in emptied.content
    assert "kept back" not in emptied.content

    empty = await _render(channel=CHAT, window=TranscriptWindow(conversation=CHAT, messages=()))
    assert "starting a new conversation" in empty.section("The stimulus")
    assert empty.section("Stimulus origin knowledge") == (
        "Nothing is there: this conversation has just started."
    )
    assert empty.section("Stimulus origin memory") == (
        "Nothing is there: this conversation has just started."
    )


def test_a_message_the_person_did_not_write_is_no_last_stimulus() -> None:
    """Only a message the person wrote in their own name feeds the last stimulus."""
    written = _weak(_message(1, "a reply", owner=True)).model_copy(
        update={"author": MessageAuthor.ASSISTANT}
    )
    shown = Shown(VOICES)

    shown.window(TranscriptWindow(conversation=CHAT, messages=(written,)))

    assert shown.kept_from == WINDOW_PARTS


async def test_the_last_stimulus_line_is_left_out_where_the_cut_kept_back_a_later_one() -> None:
    """The line, read from what is shown, would name an older stimulus as the last."""
    older = _message(1, "an older word", owner=False)
    newer = _weak(_message(2, "a secret", owner=True))
    shown = Shown(VOICES)

    kept = shown.window(TranscriptWindow(conversation=CHAT, messages=(older, newer)))

    emptied = await _render(channel=CHAT, window=kept, kept_from=shown.kept_from, **_OWNERS)
    assert not any("last stimulus" in line for line in _situation(emptied.content))

    truly = await _render(channel=CHAT, window=kept, **_OWNERS)
    assert any("'s last stimulus: " in line for line in _situation(truly.content))


async def test_the_last_stimulus_line_is_left_out_whatever_the_kept_back_one_s_time() -> None:
    """The coordinator's ruling 5's fallback: the stage is handed which parts a record kept
    back rested on, never the record or its time, so it cannot tell a kept-back stimulus
    older than the newest shown from a newer one. It leaves the line out for any of the
    kinds that feed it, which says less and never anything untrue; planning, which decides
    its records itself, is exact."""
    older = _weak(_message(1, "a secret", owner=True))
    newer = _message(2, "a newer word", owner=False)
    shown = Shown(VOICES)

    kept = shown.window(TranscriptWindow(conversation=CHAT, messages=(older, newer)))

    assert KeptFrom.LAST_STIMULUS in shown.kept_from
    emptied = await _render(channel=CHAT, window=kept, kept_from=shown.kept_from, **_OWNERS)
    assert not any("last stimulus" in line for line in _situation(emptied.content))


async def test_no_last_stimulus_is_said_to_be_held_where_the_cut_kept_it_back() -> None:
    shown = Shown(VOICES)
    kept = shown.window(
        TranscriptWindow(conversation=CHAT, messages=(_weak(_message(1, "a secret", owner=True)),))
    )

    emptied = await _render(channel=CHAT, window=kept, kept_from=shown.kept_from, **_OWNERS)
    assert not any("last stimulus" in line for line in _situation(emptied.content))

    empty = await _render(
        channel=CHAT,
        window=TranscriptWindow(conversation=CHAT, messages=()),
        **_OWNERS,
    )
    assert any(
        line.endswith("'s last stimulus: the system holds none earlier than this one.")
        for line in _situation(empty.content)
    )


def test_an_episode_kept_back_is_one_origin_memory_and_the_last_stimulus_read() -> None:
    shown = Shown(VOICES)

    shown.fetched(_fetched(episodes=(_weak(episode("a-1", placement=OWNERS_SCORE)),)))

    assert shown.kept_from == {KeptFrom.ORIGIN_MEMORY, KeptFrom.LAST_STIMULUS}


# --- always in mind, and the situation's zone --------------------------------------------


async def test_a_profile_the_cut_kept_back_is_not_said_to_be_missing() -> None:
    """Always in mind says only that nothing is shown, and the zone line leaves out the
    sentence saying the system holds none of the person's."""
    person = PersonBlock(person_id=OWNER_PERSON_ID, profile=_profile(OWNERS_SCORE, Sureness.WEAK))
    shown = Shown(VOICES)

    assert shown.person(person) is None
    assert shown.kept_from == {KeptFrom.ALWAYS_IN_MIND, KeptFrom.TIME_ZONE}
    emptied = await _render(person=None, kept_from=shown.kept_from, **_OWNERS)
    assert emptied.section("Always in mind") == BARE
    zone = _situation(emptied.content)[0]
    assert zone.startswith("- Now: ")
    assert zone.endswith(", in the system's time zone (UTC).")
    assert "Robin" not in emptied.content

    truly = await _render(person=None, **_OWNERS)
    assert truly.section("Always in mind") == (
        "The system does not have it: no profile or pinned memory is read for this stimulus."
    )
    assert "The system holds no time zone of" in _situation(truly.content)[0]


async def test_a_pinned_memory_the_cut_kept_back_is_not_said_to_be_unpinned() -> None:
    secret = _weak(memory("m-1", "Ada's party is a surprise.", placement=OWNERS_SCORE))
    person = PersonBlock(
        person_id=OWNER_PERSON_ID,
        profile=_profile(Placement()),
        kept=(KeptInMind(memory=secret, pinned=True),),
    )
    shown = Shown(VOICES)

    kept = shown.person(person)

    assert kept is not None
    assert kept.pinned == ()
    assert shown.kept_from == {KeptFrom.ALWAYS_IN_MIND}
    emptied = await _render(person=kept, kept_from=shown.kept_from)
    assert "has pinned nothing" not in emptied.section("Always in mind")
    assert "Ada" not in emptied.content

    truly = await _render(person=kept)
    assert "has pinned nothing for the system to keep in mind." in truly.section("Always in mind")


# --- recalled memories ---------------------------------------------------------------------


async def test_recall_with_a_find_kept_back_and_the_rest_shown_above_says_only_that() -> None:
    """Not everything recall found is shown above: one find was kept back."""
    secret = _weak(memory("m-1", "Ada's party is a surprise.", placement=OWNERS_SCORE))
    public = episode("a-2", text="Riverside campsite")
    every = _fetched(episodes=(public,), recalled=(secret, public))
    shown = Shown(VOICES)

    kept = shown.fetched(every)
    recall = shown.recall(_recall(secret, public), every, kept)

    assert KeptFrom.RECALLED in shown.kept_from
    emptied = await _render(
        episodes=kept.episodes, recall=recall, recalled=kept.recalled, kept_from=shown.kept_from
    )
    assert emptied.section("Recalled memories") == BARE

    truly = await _render(
        episodes=(public,), recall=_recall(public), recalled=(public,), kept_from=frozenset()
    )
    assert truly.section("Recalled memories") == (
        "Nothing is shown: everything recall found is already shown above."
    )


async def test_recall_with_a_find_kept_back_and_the_rest_gone_says_only_that() -> None:
    """Not everything recall found is out of memory: one find was kept back."""
    secret = _weak(memory("m-1", "Ada's party is a surprise.", placement=OWNERS_SCORE))
    gone = memory("m-9", "forgotten since")
    every = _fetched(recalled=(secret,))
    shown = Shown(VOICES)

    kept = shown.fetched(every)
    recall = shown.recall(_recall(secret, gone), every, kept)

    assert recall is not None
    assert recall.outcome is RecallOutcome.FOUND
    emptied = await _render(recall=recall, recalled=kept.recalled, kept_from=shown.kept_from)
    assert emptied.section("Recalled memories") == BARE

    truly = await _render(recall=_recall(gone), recalled=())
    assert truly.section("Recalled memories") == (
        "Nothing is shown: what recall found is no longer in memory."
    )


async def test_recall_that_truly_found_nothing_says_so() -> None:
    nothing = ActivationRecall(outcome=RecallOutcome.NOTHING_FOUND, cues=CUES)
    truly = await _render(recall=nothing, recalled=())
    assert truly.section("Recalled memories") == (
        "Nothing is shown: recall found no memory for this stimulus."
    )


# --- matters -------------------------------------------------------------------------------


async def test_a_matter_below_the_cut_is_shown_and_no_note_is_told_of_it() -> None:
    """ADR-0449 §5:2, ADR-0457 §2:1: a matter is a kind a bound store returns, so one
    below the cut is shown under its label and the section is told of no part emptied. On
    ``main`` the floor keeping's people limb kept it back, and the section said only
    "Nothing is shown."; a matters section emptied so still says that alone."""
    private = ShortView(
        story_id="s-1",
        header_score=PeopleSet.owner(),
        lines=(),
        notes=(),
        episodes=(),
        story_score=OWNERS_STAMPS,
    )
    shown = Shown(CUT)

    stories = shown.stories(Candidates(views=(private,)))

    assert stories is not None
    assert stories.views == (private,)
    assert shown.kept_from == frozenset()
    rendered = await _render(stories=stories, kept_from=shown.kept_from)
    assert [one.label for one in rendered.containers("Matters")] == ["S1"]

    emptied = await _render(stories=Candidates(views=()), kept_from={KeptFrom.MATTERS})
    assert emptied.section("Matters") == BARE

    truly = await _render(stories=Candidates(views=()))
    assert (
        truly.section("Matters") == "Nothing is shown: no matter is found for what is shown here."
    )


# --- what stays as it is -------------------------------------------------------------------


async def test_notes_that_stay_true_under_the_cut_are_unchanged() -> None:
    """Short-term memory's and concurrent stimuli's notes say only what is shown here, so a
    record kept back leaves them as they are."""
    shown = Shown(VOICES)
    kept = shown.fetched(
        _fetched(episodes=(_weak(episode("a-1", channel=CHAT, placement=OWNERS_SCORE)),))
    )
    running, _ = shown.running((_entry("a-8", PeopleSet.owner()),), 0)

    assert running == ()
    emptied = await _render(
        episodes=kept.episodes, running=running, kept_from=shown.kept_from, **_OWNERS
    )
    truly = await _render(episodes=(), running=(), **_OWNERS)
    for heading in ("Short-term memory", "Concurrent stimuli"):
        assert emptied.section(heading) == truly.section(heading)
    assert emptied.section("Short-term memory") == (
        "Nothing is shown: no other recent stimulus is shown here."
    )
    assert emptied.section("Concurrent stimuli") == (
        "Nothing is shown: no other stimulus is running that can be shown here."
    )


# --- what recall's own keeping held back (M23-N2) -------------------------------------------


def test_what_recall_held_back_is_the_recalled_section_s_and_an_episode_the_last_s() -> None:
    """A find recall's keeping held back never reaches :class:`Shown`: a memory would have
    shown in the recalled section; an episode too, and may have been the last stimulus."""
    assert recall_kept_from(()) == frozenset()
    assert recall_kept_from({BlockKind.MEMORY}) == {KeptFrom.RECALLED}
    assert recall_kept_from({BlockKind.EPISODE}) == {
        KeptFrom.RECALLED,
        KeptFrom.LAST_STIMULUS,
    }


async def test_an_episode_recall_held_back_leaves_no_last_stimulus_said() -> None:
    """Recall held back an episode that may have been the person's last stimulus: the line,
    read from what is shown, would name none or an older one, so it is left out."""
    window = TranscriptWindow(conversation=CHAT, messages=(_message(1, "a word", owner=False),))
    held = recall_kept_from({BlockKind.EPISODE})

    emptied = await _render(channel=CHAT, window=window, kept_from=held, **_OWNERS)
    assert not any("last stimulus" in line for line in _situation(emptied.content))

    truly = await _render(channel=CHAT, window=window, **_OWNERS)
    assert any("'s last stimulus: " in line for line in _situation(truly.content))
