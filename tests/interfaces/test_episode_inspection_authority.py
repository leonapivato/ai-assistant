"""Episode inspection shows what ADR-0418 §6's check decided of each call (§6:16).

From lane Q2c each call's entry keeps the check's outcome whole, ``RecordedCall.authority``:
the kind it was checked as, its verdict, whom it asks or why it was refused, the row a
passing call rests on, the fixed grounds found, a ticket's confirmer, and each voice at its
sureness with what the check made of it. An entry recorded before the swap holds the built
check, ``RecordedCall.check``, which is still rendered as it was (§10:6).
"""

from __future__ import annotations

from io import StringIO
from typing import Final

from rich.console import Console
from test_cli_episodes import _AT, _record, _staged

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    AuthorityCheck,
    CallCheck,
    CallCheckKind,
    CallKind,
    CallOutcomeKind,
    CheckedFor,
    CheckOutcome,
    CheckOutcomeKind,
    CheckRun,
    CheckVerdict,
    EpisodicMemory,
    FixedGround,
    PlanningRound,
    ProposedCall,
    RecordedCall,
    RefusalGround,
    Sureness,
    VoiceCheck,
    VoiceOutcome,
    reach_score,
)
from ai_assistant.interfaces import episode_inspection

_KIND: Final = CallKind(capability="send_email", name="sole")


def _rendered(*, authority: AuthorityCheck | None, check: CallCheck | None = None) -> list[str]:
    """The calls section of an episode holding one call whose entry carries the two."""
    rounds = (
        PlanningRound(
            id="r1",
            recorded_at=_AT,
            calls=(ProposedCall(call_id="c1", name="send_email", arguments={}),),
            score=reach_score(None),
        ),
    )
    entry = RecordedCall(
        round="r1",
        call_id="c1",
        capability="send_email",
        effect=True,
        outcome=CallOutcomeKind.DONE,
        recorded_at=_AT,
        check=check,
        authority=authority,
    )
    record: EpisodicMemory = _staged(
        _record("checked", response="sent"), rounds=rounds, call_records=(entry,)
    )
    buffer = StringIO()
    episode_inspection.render_detail(
        Console(file=buffer, force_terminal=False, width=200), record, stories=()
    )
    lines = buffer.getvalue().splitlines()
    start = lines.index("Calls:")
    return lines[start + 1 : lines.index("{")]


_HEAD: Final = '  Round "r1", call "c1": send_email (with an effect): done'


def test_a_passing_call_names_its_row_and_each_voice() -> None:
    """A call that passes names the row it rests on, and each voice its own outcome."""
    authority = AuthorityCheck(
        kind=_KIND,
        verdict=CheckVerdict.PASSES,
        voices=(
            VoiceCheck(
                speaker=OWNER_PERSON_ID,
                sureness=Sureness.NORMAL,
                outcome=VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW,
                row="row-own",
            ),
            VoiceCheck(speaker=UNKNOWN, outcome=VoiceOutcome.ALLOWED_ON_NO_ROW, row="row-unknown"),
        ),
        rests_on="row-own",
    )
    assert _rendered(authority=authority) == [
        _HEAD,
        '    Check of send_email/sole: passes, resting on the row "row-own"',
        '      Voice of you, at normal: allowed on its own row "row-own"',
        '      Voice of Unknown: allowed on the row "row-unknown", which names no speaker',
    ]


def test_a_call_that_asks_names_whom_it_asks_and_its_grounds() -> None:
    """A call that asks names its addressees, the fixed grounds found and each shortfall."""
    authority = AuthorityCheck(
        kind=_KIND,
        verdict=CheckVerdict.ASKS,
        voices=(
            VoiceCheck(
                speaker=OWNER_PERSON_ID,
                sureness=Sureness.NORMAL,
                outcome=VoiceOutcome.SHORT_BY_SURENESS,
                row="row-default",
                threshold=Sureness.CONFIRMED,
            ),
        ),
        fixed_grounds=(FixedGround.DELIBERATE_REPEAT,),
        addressees=(OWNER_PERSON_ID,),
    )
    assert _rendered(authority=authority) == [
        _HEAD,
        "    Check of send_email/sole: asks you",
        "      Fixed grounds: deliberate_repeat",
        '      Voice of you, at normal: short by sureness of confirmed on the row "row-default"',
    ]


def test_a_refused_call_names_its_ground() -> None:
    """A refused call names the ground it was refused on, and a voice short by speaker."""
    authority = AuthorityCheck(
        kind=_KIND,
        verdict=CheckVerdict.REFUSES,
        voices=(VoiceCheck(speaker=UNKNOWN, outcome=VoiceOutcome.SHORT_BY_SPEAKER),),
        refusal=RefusalGround.NO_ONE_TO_ASK,
    )
    assert _rendered(authority=authority) == [
        _HEAD,
        "    Check of send_email/sole: refused: no_one_to_ask",
        "      Voice of Unknown: short: no row covers it",
    ]


def test_a_tickets_call_names_its_confirmer() -> None:
    """A call under a ticket names its confirmer and records no voice (§6:9, §6:10)."""
    authority = AuthorityCheck(kind=_KIND, verdict=CheckVerdict.PASSES, confirmer=OWNER_PERSON_ID)
    assert _rendered(authority=authority) == [
        _HEAD,
        "    Check of send_email/sole under a ticket, for you: passes",
    ]


def test_an_entry_from_before_the_swap_still_shows_its_built_check() -> None:
    """An entry holding the built check alone is rendered as it was (ADR-0418 §10:6)."""
    check = CallCheck(
        kind=CallCheckKind.CHECKED,
        runs=(
            CheckRun(
                checked_for=CheckedFor.for_person(OWNER_PERSON_ID, Sureness.NORMAL),
                outcome=CheckOutcome(kind=CheckOutcomeKind.ALLOWED_ON_NO_LINE),
            ),
        ),
    )
    assert _rendered(authority=None, check=check) == [
        _HEAD,
        "    Check for you, at normal: allowed, on no line",
    ]
