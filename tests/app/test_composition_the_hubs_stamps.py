"""The hub's stamps, through the production root as this build composes it (lane PT-a).

ADR-0445 §2:2 and §2's note "What PT-a changes": ``HUB_STAMP`` enters every activation's score
from admission as kept steps, and that "alters nothing a call does, what is sent or what a
model is shown"; it moves only what a record holds, one skipped voice of the hub's in each
check (§13's row 17). Each case drives the root as composed, with production's modes, the
model-facing seams alone substituted (:mod:`phases_composition_support`), twice: once as
``main`` builds a work, with no kept step of the hub's
(:data:`~ai_assistant.orchestration.activation_state.HUBS_SHOWN` empty), and once as this
build does.

**Nothing here opens a socket or contacts a hub.**
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from test_composition_authority_switch import CASES, _plain, owners_case

from ai_assistant.core.types import HUB_ENTITY_ID, Sureness, VoiceCheck, VoiceOutcome
from ai_assistant.orchestration import activation_state

if TYPE_CHECKING:
    from pathlib import Path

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
