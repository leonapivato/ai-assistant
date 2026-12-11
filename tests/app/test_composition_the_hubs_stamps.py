"""The hub's stamps, through the production root as this build composes it (lane PT-a).

ADR-0445 §2:2 and §2's note "What PT-a changes": ``HUB_STAMP`` enters every activation's score
from admission as kept steps. It moves what a record holds, one skipped voice of the hub's in
each check (ADR-0445 §13's row 17), and what ADR-0450's rows (§5) record beyond that note: a
stored story narrowed later (§2:1), which the last case here follows as far as a fault can be
injected through the root, and what the owner's ``assistant episode <id>`` and ``assistant
export`` print (§4:1). Each case drives the root as composed, with production's modes, the
model-facing seams alone substituted (:mod:`phases_composition_support`), twice: once as
``main`` builds a work, with no kept step of the hub's
(:data:`~ai_assistant.orchestration.activation_state.HUBS_SHOWN` empty), and once as this
build does.

**Nothing here opens a socket or contacts a hub.**
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final

import pytest
from phases_composition_support import UNDERSTANDING_INSTRUCTIONS
from structlog.testing import capture_logs
from test_composition_authority_switch import CASES, _plain, owners_case

from ai_assistant.core.errors import PlaceSettingsStoreError
from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    StoryMember,
    StoryMemberKind,
    Sureness,
    VoiceCheck,
    VoiceOutcome,
    holders_of,
    privacy_of,
)
from ai_assistant.orchestration import activation_state, place_acts, story_links

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from ai_assistant.core.protocols import PlaceSettingsStore
    from ai_assistant.core.types import Message, PeopleSet, PlaceSettings, Score
    from ai_assistant.orchestration.authorizer import RoundAuthorization

pytestmark = pytest.mark.anyio

#: The hub's voice as a check's record renders it (ADR-0445 §13's row 17).
_HUBS_VOICE: Final = repr(
    VoiceCheck(speaker=HUB_ENTITY_ID, sureness=Sureness.NORMAL, outcome=VoiceOutcome.SKIPPED)
)


def _without_the_hubs_voice(check: str) -> str:
    """``check`` with the hub's voice taken out, a one-voice tuple read as any other."""
    taken = check.replace(f"{_HUBS_VOICE}, ", "").replace(f", {_HUBS_VOICE}", "")
    return taken.replace(",)", ")")


@pytest.mark.parametrize("case", CASES)
async def test_for_the_owner_nothing_a_call_does_is_sent_or_is_shown_moves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """The owner's first turn in their own chat, then a plain turn, one continuing its
    story, a fact remembered, a task due now and its own work, or an email asked on a card
    and its approved tap's work: against ``main``'s scores, byte for byte, every call's and
    message's outcome, the chat and the cards, every input a model was handed and every
    tool offered, and every work's frozen episode, each call's record of its check left
    out; and each check's record made on the score holds the hub's voice, skipped, once,
    and nothing else new."""
    with monkeypatch.context() as patched:
        built = await owners_case(
            tmp_path / "built", patched, deciding=True, case=case, level=Sureness.NORMAL
        )
    with monkeypatch.context() as patched:
        patched.setattr(activation_state, "HUBS_SHOWN", ())
        main = await owners_case(
            tmp_path / "main", patched, deciding=True, case=case, level=Sureness.NORMAL
        )

    assert built.outcomes == main.outcomes
    assert built.chat == main.chat
    assert built.cards == main.cards
    assert built.inputs == main.inputs
    assert built.offered == main.offered
    assert built.episodes == main.episodes
    assert len(built.checks) == len(main.checks)
    for now, was in zip(built.checks, main.checks, strict=True):
        assert [_without_the_hubs_voice(one) for one in now] == [
            _without_the_hubs_voice(one) for one in was
        ]
        for one in now:
            # A call run under a ticket is checked for its confirmer alone, on no score
            # (ADR-0418 §6:9): its record holds no voice, the hub's neither.
            confirmed = "voices=()" in one and "confirmer=None" not in one
            assert one == "None" or confirmed or one.count(_HUBS_VOICE) == 1, one
    assert any(_HUBS_VOICE not in one for round_ in main.checks for one in round_), (
        "the premise: main's checks hold no voice of the hub's where nothing put it there"
    )


def _outcomes(made: list[RoundAuthorization]) -> list[object]:
    """Every round's outcomes, each check's record with the hub's voice taken out."""
    return [
        _plain(
            repr(
                (
                    [(one.verdict, one.reason) for one in round_.verdicts],
                    [(one.place, one.allowed, one.reason) for one in round_.call_messages],
                    [_without_the_hubs_voice(repr(one.authority)) for one in round_.verdicts],
                    [_without_the_hubs_voice(repr(one.authority)) for one in round_.call_messages],
                )
            )
        )
        for round_ in made
    ]


@pytest.mark.parametrize("link", [False, True], ids=["an-unrelated-subject", "continuing"])
async def test_for_an_unidentified_sender_nothing_shown_or_decided_moves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, link: bool
) -> None:
    """A sender the hub cannot identify, in the owner's chat set to anyone: what each of its
    runs is shown, what planning is handed, and every round's outcomes, against ``main``'s
    scores; its checks hold Unknown's voice beside the hub's, skipped."""
    from test_composition_audience_decides import (  # noqa: PLC0415
        _unidentified_in_a_chat_set_to_anyone,
    )
    from test_composition_authority_switch import authorized  # noqa: PLC0415

    runs = []
    for kept in (True, False):
        with monkeypatch.context() as patched:
            if not kept:
                patched.setattr(activation_state, "HUBS_SHOWN", ())
            made = authorized(patched)
            shown, planned, _ = await _unidentified_in_a_chat_set_to_anyone(
                tmp_path / str(kept), patched, deciding=True, link=link
            )
            runs.append(
                (
                    [_plain(one) for one in shown],
                    [_plain(one) for one in planned],
                    _outcomes(made),
                    made,
                )
            )
    (shown, planned, outcomes, made), (was_shown, was_planned, was_outcomes, _) = runs
    assert (shown, planned, outcomes) == (was_shown, was_planned, was_outcomes)
    strangers = [one for one in made if one.activation_id != made[0].activation_id]
    checks = [one.authority for round_ in strangers for one in round_.call_messages]
    assert checks
    for check in checks:
        assert check is not None
        assert _HUBS_VOICE in repr(check.voices)


def _linking_a_turn_then_a_story(messages: Sequence[Message]) -> str:
    """Understanding naming the earlier turn it is shown, or else the story it is shown."""
    if messages[0].content not in UNDERSTANDING_INSTRUCTIONS:
        return "Noted."
    rendered = str(messages[-1].content)
    links = next(([one] for one in ("H1", "S1") if f'label="{one}"' in rendered), [])
    return json.dumps({"understanding": "As said.", "belongs_to": links})


async def _a_story_then_an_event_at_no_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Score, Score, list[Mapping[str, Any]]]:
    """The owner's two turns, the second starting a story, then an informational event
    whose place's settings cannot be read, so its label is no one (``start_level_now``),
    whose understanding names that story: the story's header score before and after the
    event, and the logs of the event's work."""
    from test_composition_audience_switch import understood_as  # noqa: PLC0415
    from test_composition_authority_switch import build  # noqa: PLC0415

    failing = False
    read = place_acts.start_level_now

    class _Unreadable:
        async def settings(self, place: str) -> PlaceSettings | None:
            raise PlaceSettingsStoreError(place)

    async def start_level_now(store: PlaceSettingsStore | None, place: str) -> PeopleSet:
        return await read(_Unreadable() if failing else store, place)  # type: ignore[arg-type]

    monkeypatch.setattr(place_acts, "start_level_now", start_level_now)
    homes: list[bool] = []
    of_another_home = story_links._Writes._of_another_home

    async def another_home(self: story_links._Writes, story_id: str) -> bool:
        found = await of_another_home(self, story_id)
        if failing:
            homes.append(found)
        return found

    monkeypatch.setattr(story_links._Writes, "_of_another_home", another_home)
    phased = understood_as(
        build(tmp_path, monkeypatch, deciding=True), monkeypatch, _linking_a_turn_then_a_story
    )
    engine = phased.engine
    try:
        await engine.start()
        conversation = await phased.start_conversation()
        await phased.say("the boat code is 7731", conversation)
        second = await phased.say("what is the boat code?", conversation)
        stories = engine._stores.stories(engine._owners_sight(None))
        (story,) = await stories.stories_of(
            StoryMember(kind=StoryMemberKind.ACTIVATION, id=second.activation_id)
        )
        failing = True
        with capture_logs() as logs:
            await phased.event("the boat moved")
        failing = False
        after = await stories.header(story.story_id)
        assert after is not None
    finally:
        await engine.aclose()
    # From ADR-0420's PI-a the event's work, Unknown requesting it, has an ``anyone``
    # bound alone (ADR-0442 §14's row A2), which does not hold the owner's story, so the
    # link is refused as one naming a story never written before its home is read.
    assert homes == [], "the link refused as of a story the event's sight does not hold"
    return story.score, after.score, [dict(one) for one in logs]


async def test_a_story_the_owners_chat_started_is_not_narrowed_by_an_event_at_no_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """How far a later narrowing of a stored story (ADR-0450 §2:1) reaches through the root,
    a fault injected where one can be: an event whose place's settings cannot be read is labelled
    no one, and its understanding names the owner's story. From ADR-0420's PI-a the event's
    sight, an ``anyone`` bound (ADR-0442 §14's row A2), does not hold that story, so no link
    is tried and nothing is narrowed in either build (on ``main`` the link was refused as of
    another home).
    And on the root's route a story starts by, a turn naming the earlier turn it is shown,
    ``main``'s header already holds the hub's stamp beside the owner's, so a narrowing that
    leaves the owner out would give no one in both builds: the difference the kept step
    makes (the story store's test in ``tests/orchestration/test_the_hubs_stamps.py``) is
    for a story whose starting work held the owner alone."""
    runs = []
    for kept in (True, False):
        with monkeypatch.context() as patched:
            if not kept:
                patched.setattr(activation_state, "HUBS_SHOWN", ())
            runs.append(await _a_story_then_an_event_at_no_one(tmp_path / str(kept), patched))
    for before, after, logs in runs:
        assert holders_of(before) == {OWNER_PERSON_ID, HUB_ENTITY_ID}
        assert privacy_of(before).names == (OWNER_PERSON_ID,)
        assert after == before
        assert any(one["event"] == "start_level_unread" for one in logs), "the fault, injected"
        (linked,) = [one for one in logs if one["event"] == "story_links"]
        # From PI-a the story is no candidate the event's sight holds, so no link is tried.
        assert (linked["links"], linked["linked"], linked["refused"]) == (0, 0, 0)
