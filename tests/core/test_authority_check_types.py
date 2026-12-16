"""ADR-0418 §6:5 and §6:11 to §6:13's values: the check's outcome and its closed sets.

Each law the clauses state for a value is checked here as the value holds it, by
construction or by validation:

- the four closed enumerations, exactly their members (§6:5, §6:11, §6:12, §6:13);
- a voice's sureness, weak or normal and none exactly for Unknown (§6:12, §6:2); the row
  read named exactly where one was, and a threshold exactly where it falls short by
  sureness, above its sureness (§2:11), and ``confirmed`` for Unknown, whose row holds
  none (ADR-0441 §10:2); neither Unknown nor the hub allowed on a speaker's own row
  (§2:4, §2:10); a voice skipped an entity's at normal (§6:3);
- an outcome's addressees not empty exactly where it asks, its refusal exactly where it is
  refused, and a row rested on only where it passes (§6:11, §6:14); one voice per speaker,
  in the requesters' one order, and none under a ticket (§6:2, §6:11); passing exactly
  where no voice falls short and no fixed ground was found (§6:7); each addressee a person
  whose voice reads a row (§6:8); under a fixed ground no voice allowed and each short of
  ``confirmed`` (ADR-0441 §10:2); the row rested on a speaker's row a voice is allowed on
  (§6:14); a ticket's outcome its confirmer, no voice, addressee or ground, passing or
  refused short under it, and refused for Unknown (§6:9, §6:10; ADR-0441 §10:3);
- a recorded call's ``authority``, optional and absent by default (§6:16).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    SOLE_KIND,
    UNKNOWN,
    AuthorityCheck,
    CallKind,
    CheckVerdict,
    FixedGround,
    RecordedCall,
    RefusalGround,
    Sureness,
    VoiceCheck,
    VoiceOutcome,
)

KIND: Final = CallKind(capability="send_email", name=SOLE_KIND)
SECOND: Final = "person:second"
WEATHER: Final = "entity:weather"


def _voice(speaker: object, outcome: VoiceOutcome, **fields: object) -> VoiceCheck:
    held: dict[str, Any] = {"speaker": speaker, "outcome": outcome}
    if speaker is not UNKNOWN:
        held["sureness"] = Sureness.NORMAL
    held.update(fields)
    return VoiceCheck.model_validate(held)


def _check(**fields: object) -> AuthorityCheck:
    return AuthorityCheck.model_validate({"kind": KIND, **fields})


OWNER_MEETS: Final = _voice(OWNER_PERSON_ID, VoiceOutcome.ALLOWED_ON_NO_ROW, row="row:default")
OWNER_ON_OWN: Final = _voice(OWNER_PERSON_ID, VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW, row="row:own")
OWNER_SHORT: Final = _voice(
    OWNER_PERSON_ID,
    VoiceOutcome.SHORT_BY_SURENESS,
    row="row:default",
    threshold=Sureness.CONFIRMED,
)
HUB_SKIPPED: Final = _voice(HUB_ENTITY_ID, VoiceOutcome.SKIPPED)
UNKNOWN_SHORT: Final = _voice(UNKNOWN, VoiceOutcome.SHORT_BY_SPEAKER)


# --- the closed sets (§6:5, §6:11 to §6:13) -------------------------------------------


@pytest.mark.parametrize(
    ("enum", "members"),
    [
        (FixedGround, ["deliberate_repeat", "privacy_shortfall", "holder_ticket"]),
        (CheckVerdict, ["passes", "asks", "refuses"]),
        (
            VoiceOutcome,
            [
                "allowed_on_no_row",
                "allowed_on_a_speakers_row",
                "short_by_sureness",
                "short_by_speaker",
                "skipped",
            ],
        ),
        (RefusalGround, ["no_one_to_ask", "short_under_a_ticket"]),
    ],
)
def test_each_closed_set_holds_exactly_its_members(enum: Any, members: list[str]) -> None:
    assert [one.value for one in enum] == members
    with pytest.raises(ValueError, match="is not a valid"):
        enum("catch_all")


# --- a voice (§6:12) ---------------------------------------------------------------


def test_a_voice_holds_a_sureness_exactly_where_its_speaker_is_not_unknown() -> None:
    assert UNKNOWN_SHORT.sureness is None
    with pytest.raises(ValidationError, match="exactly where its speaker is not Unknown"):
        _voice(UNKNOWN, VoiceOutcome.SHORT_BY_SPEAKER, sureness=Sureness.NORMAL)
    with pytest.raises(ValidationError, match="exactly where its speaker is not Unknown"):
        _voice(OWNER_PERSON_ID, VoiceOutcome.SHORT_BY_SPEAKER, sureness=None)


@pytest.mark.parametrize("sureness", [Sureness.NONE, Sureness.STRONG, Sureness.CONFIRMED])
def test_a_voices_sureness_is_weak_or_normal(sureness: Sureness) -> None:
    """§6:12; ``confirmed`` is read only in a ticket's voice, recorded by none (§6:10)."""
    with pytest.raises(ValidationError, match="weak or normal"):
        _voice(OWNER_PERSON_ID, VoiceOutcome.SHORT_BY_SPEAKER, sureness=sureness)


@pytest.mark.parametrize(
    ("outcome", "reads"),
    [
        (VoiceOutcome.ALLOWED_ON_NO_ROW, True),
        (VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW, True),
        (VoiceOutcome.SHORT_BY_SURENESS, True),
        (VoiceOutcome.SHORT_BY_SPEAKER, False),
        (VoiceOutcome.SKIPPED, False),
    ],
)
def test_a_voice_names_the_row_read_exactly_where_one_was(
    outcome: VoiceOutcome, *, reads: bool
) -> None:
    speaker = WEATHER if outcome is VoiceOutcome.SKIPPED else OWNER_PERSON_ID
    threshold = Sureness.CONFIRMED if outcome is VoiceOutcome.SHORT_BY_SURENESS else None
    with_row = {"row": "row:1", "threshold": threshold}
    without = {"threshold": threshold}
    _voice(speaker, outcome, **(with_row if reads else without))
    with pytest.raises(ValidationError, match="names the row read exactly where one was"):
        _voice(speaker, outcome, **(without if reads else with_row))


def test_a_voice_names_a_threshold_exactly_where_it_falls_short_by_sureness() -> None:
    with pytest.raises(ValidationError, match="threshold exactly where it falls short"):
        _voice(OWNER_PERSON_ID, VoiceOutcome.SHORT_BY_SURENESS, row="row:1")
    with pytest.raises(ValidationError, match="threshold exactly where it falls short"):
        _voice(
            OWNER_PERSON_ID,
            VoiceOutcome.ALLOWED_ON_NO_ROW,
            row="row:1",
            threshold=Sureness.WEAK,
        )


@pytest.mark.parametrize(
    ("sureness", "threshold", "holds"),
    [
        (Sureness.WEAK, Sureness.WEAK, False),
        (Sureness.WEAK, Sureness.NORMAL, True),
        (Sureness.WEAK, Sureness.CONFIRMED, True),
        (Sureness.NORMAL, Sureness.NORMAL, False),
        (Sureness.NORMAL, Sureness.CONFIRMED, True),
    ],
)
def test_a_voice_falls_short_of_a_threshold_above_its_sureness(
    sureness: Sureness, threshold: Sureness, *, holds: bool
) -> None:
    """§2:11: short by sureness is a row read whose threshold is above the voice's."""
    fields = {"sureness": sureness, "row": "row:1", "threshold": threshold}
    if holds:
        _voice(OWNER_PERSON_ID, VoiceOutcome.SHORT_BY_SURENESS, **fields)
        return
    with pytest.raises(ValidationError, match="above its sureness"):
        _voice(OWNER_PERSON_ID, VoiceOutcome.SHORT_BY_SURENESS, **fields)


@pytest.mark.parametrize("threshold", [Sureness.NONE, Sureness.STRONG])
def test_a_threshold_is_a_rows(threshold: Sureness) -> None:
    """§2:6: a threshold is weak, normal or confirmed."""
    with pytest.raises(ValidationError, match="weak, normal or confirmed"):
        _voice(
            OWNER_PERSON_ID,
            VoiceOutcome.SHORT_BY_SURENESS,
            sureness=Sureness.WEAK,
            row="row:1",
            threshold=threshold,
        )


def test_unknown_falls_short_by_sureness_only_of_confirmed() -> None:
    """ADR-0441 §10:2: Unknown's row holds no threshold, so only a ground's ``confirmed``."""
    _voice(UNKNOWN, VoiceOutcome.SHORT_BY_SURENESS, row="row:u", threshold=Sureness.CONFIRMED)
    with pytest.raises(ValidationError, match="only of a fixed ground's confirmed"):
        _voice(UNKNOWN, VoiceOutcome.SHORT_BY_SURENESS, row="row:u", threshold=Sureness.NORMAL)


@pytest.mark.parametrize("speaker", [UNKNOWN, HUB_ENTITY_ID])
def test_neither_unknown_nor_the_hub_is_allowed_on_a_speakers_row(speaker: object) -> None:
    """§2:4, §2:10: Unknown reads no speaker's row, and no row names the hub."""
    with pytest.raises(ValidationError, match="reads a speaker's own row"):
        _voice(speaker, VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW, row="row:1")


@pytest.mark.parametrize(
    ("speaker", "sureness"),
    [
        (OWNER_PERSON_ID, Sureness.NORMAL),
        (UNKNOWN, None),
        (WEATHER, Sureness.WEAK),
    ],
)
def test_a_voice_skipped_is_an_entitys_at_normal(speaker: object, sureness: object) -> None:
    """§6:3: only an entity's voice at normal is skipped."""
    _voice(WEATHER, VoiceOutcome.SKIPPED)
    with pytest.raises(ValidationError, match="skipped is an entity's at normal"):
        _voice(speaker, VoiceOutcome.SKIPPED, sureness=sureness)


def test_a_voice_is_no_group_and_round_trips() -> None:
    """A speaker is a person's or an entity's identifier, or Unknown (ADR-0417 §3:2)."""
    with pytest.raises(ValidationError, match="no group is a speaker"):
        _voice("group:household", VoiceOutcome.SHORT_BY_SPEAKER)
    for one in (OWNER_SHORT, HUB_SKIPPED, UNKNOWN_SHORT, OWNER_ON_OWN):
        assert VoiceCheck.model_validate_json(one.model_dump_json()) == one


# --- an outcome (§6:11) -------------------------------------------------------------


def test_a_passing_call_holds_no_addressee_and_no_refusal() -> None:
    passing = _check(verdict=CheckVerdict.PASSES, voices=(HUB_SKIPPED, OWNER_MEETS))
    assert passing.addressees == ()
    assert passing.refusal is None
    assert passing.rests_on is None


def test_addressees_are_not_empty_exactly_where_it_asks() -> None:
    _check(verdict=CheckVerdict.ASKS, voices=(OWNER_SHORT,), addressees=(OWNER_PERSON_ID,))
    with pytest.raises(ValidationError, match="not empty exactly where it asks"):
        _check(verdict=CheckVerdict.ASKS, voices=(OWNER_SHORT,))
    with pytest.raises(ValidationError, match="not empty exactly where it asks"):
        _check(
            verdict=CheckVerdict.REFUSES,
            voices=(OWNER_SHORT,),
            addressees=(OWNER_PERSON_ID,),
            refusal=RefusalGround.NO_ONE_TO_ASK,
        )


def test_a_refusal_is_named_exactly_where_it_is_refused() -> None:
    _check(
        verdict=CheckVerdict.REFUSES, voices=(UNKNOWN_SHORT,), refusal=RefusalGround.NO_ONE_TO_ASK
    )
    with pytest.raises(ValidationError, match="names its refusal exactly where"):
        _check(verdict=CheckVerdict.REFUSES, voices=(UNKNOWN_SHORT,))
    with pytest.raises(ValidationError, match="names its refusal exactly where"):
        _check(
            verdict=CheckVerdict.PASSES,
            voices=(OWNER_MEETS,),
            refusal=RefusalGround.NO_ONE_TO_ASK,
        )


def test_a_call_not_under_a_ticket_is_refused_only_with_no_one_to_ask() -> None:
    with pytest.raises(ValidationError, match="only with no one to ask"):
        _check(
            verdict=CheckVerdict.REFUSES,
            voices=(UNKNOWN_SHORT,),
            refusal=RefusalGround.SHORT_UNDER_A_TICKET,
        )


def test_a_call_not_under_a_ticket_checks_at_least_one_voice() -> None:
    """§6:2: a voice for each speaker of a score, which is never empty."""
    with pytest.raises(ValidationError, match="checks a voice for each speaker"):
        _check(verdict=CheckVerdict.REFUSES, refusal=RefusalGround.NO_ONE_TO_ASK)


def test_voices_are_each_once_in_the_requesters_order() -> None:
    """§6:2, §6:11: one voice per speaker; by identifier, Unknown last."""
    in_order = (HUB_SKIPPED, OWNER_SHORT, UNKNOWN_SHORT)
    _check(verdict=CheckVerdict.ASKS, voices=in_order, addressees=(OWNER_PERSON_ID,))
    for wrong in ((OWNER_SHORT, HUB_SKIPPED, UNKNOWN_SHORT), (UNKNOWN_SHORT, OWNER_SHORT)):
        with pytest.raises(ValidationError, match="voices hold each once, in one order"):
            _check(verdict=CheckVerdict.ASKS, voices=wrong, addressees=(OWNER_PERSON_ID,))
    with pytest.raises(ValidationError, match="voices hold each once, in one order"):
        _check(
            verdict=CheckVerdict.ASKS,
            voices=(OWNER_SHORT, OWNER_SHORT),
            addressees=(OWNER_PERSON_ID,),
        )


def test_addressees_are_persons_each_once_in_the_requesters_order() -> None:
    """§6:8: person requesters, in the requesters' order, which for persons is by id."""
    second_short = _voice(
        SECOND, VoiceOutcome.SHORT_BY_SURENESS, row="row:default", threshold=Sureness.CONFIRMED
    )
    voices = (OWNER_SHORT, second_short)
    _check(verdict=CheckVerdict.ASKS, voices=voices, addressees=(OWNER_PERSON_ID, SECOND))
    with pytest.raises(ValidationError, match="addressees hold each once, in one order"):
        _check(verdict=CheckVerdict.ASKS, voices=voices, addressees=(SECOND, OWNER_PERSON_ID))
    with pytest.raises(ValidationError, match="a person's identifier"):
        _check(verdict=CheckVerdict.ASKS, voices=(OWNER_SHORT,), addressees=(WEATHER,))


def test_each_addressee_is_a_voice_that_reads_a_row() -> None:
    """§6:8: an addressee is a person requester who reads a row, whose voice is checked."""
    no_row = _voice(SECOND, VoiceOutcome.SHORT_BY_SPEAKER)
    with pytest.raises(ValidationError, match="a voice of the call's that reads a row"):
        _check(verdict=CheckVerdict.ASKS, voices=(no_row,), addressees=(SECOND,))
    with pytest.raises(ValidationError, match="a voice of the call's that reads a row"):
        _check(verdict=CheckVerdict.ASKS, voices=(OWNER_SHORT,), addressees=(SECOND,))


def test_it_passes_exactly_where_no_voice_falls_short_and_no_ground_was_found() -> None:
    """§6:7."""
    with pytest.raises(ValidationError, match="passes exactly where no voice falls short"):
        _check(verdict=CheckVerdict.PASSES, voices=(OWNER_MEETS, UNKNOWN_SHORT))
    with pytest.raises(ValidationError, match="passes exactly where no voice falls short"):
        _check(
            verdict=CheckVerdict.REFUSES, voices=(OWNER_MEETS,), refusal=RefusalGround.NO_ONE_TO_ASK
        )
    grounded = _voice(
        OWNER_PERSON_ID, VoiceOutcome.SHORT_BY_SURENESS, row="row:1", threshold=Sureness.CONFIRMED
    )
    with pytest.raises(ValidationError, match="passes exactly where no voice falls short"):
        _check(
            verdict=CheckVerdict.PASSES,
            voices=(HUB_SKIPPED,),
            fixed_grounds=(FixedGround.DELIBERATE_REPEAT,),
        )
    _check(
        verdict=CheckVerdict.ASKS,
        voices=(grounded,),
        fixed_grounds=(FixedGround.DELIBERATE_REPEAT,),
        addressees=(OWNER_PERSON_ID,),
    )


def test_under_a_fixed_ground_no_voice_is_allowed_and_each_falls_short_of_confirmed() -> None:
    """ADR-0441 §10:2, reading §6:5."""
    grounds = (FixedGround.DELIBERATE_REPEAT,)
    with pytest.raises(ValidationError, match="under a fixed ground no voice is allowed"):
        _check(
            verdict=CheckVerdict.ASKS,
            voices=(OWNER_MEETS, UNKNOWN_SHORT),
            fixed_grounds=grounds,
            addressees=(OWNER_PERSON_ID,),
        )
    weak_short_of_normal = _voice(
        OWNER_PERSON_ID,
        VoiceOutcome.SHORT_BY_SURENESS,
        sureness=Sureness.WEAK,
        row="row:1",
        threshold=Sureness.NORMAL,
    )
    with pytest.raises(ValidationError, match="falls short of confirmed"):
        _check(
            verdict=CheckVerdict.ASKS,
            voices=(weak_short_of_normal,),
            fixed_grounds=grounds,
            addressees=(OWNER_PERSON_ID,),
        )


def test_unknown_falls_short_by_sureness_only_under_a_fixed_ground() -> None:
    unknown_short = _voice(
        UNKNOWN, VoiceOutcome.SHORT_BY_SURENESS, row="row:u", threshold=Sureness.CONFIRMED
    )
    _check(
        verdict=CheckVerdict.REFUSES,
        voices=(unknown_short,),
        fixed_grounds=(FixedGround.PRIVACY_SHORTFALL,),
        refusal=RefusalGround.NO_ONE_TO_ASK,
    )
    with pytest.raises(ValidationError, match="only under a fixed ground"):
        _check(
            verdict=CheckVerdict.REFUSES,
            voices=(unknown_short,),
            refusal=RefusalGround.NO_ONE_TO_ASK,
        )


def test_fixed_grounds_are_each_once_in_one_order() -> None:
    both = (FixedGround.DELIBERATE_REPEAT, FixedGround.PRIVACY_SHORTFALL)
    _check(
        verdict=CheckVerdict.REFUSES,
        voices=(UNKNOWN_SHORT,),
        fixed_grounds=both,
        refusal=RefusalGround.NO_ONE_TO_ASK,
    )
    for wrong in (both[::-1], (both[0], both[0])):
        with pytest.raises(ValidationError, match="fixed grounds hold each once"):
            _check(
                verdict=CheckVerdict.REFUSES,
                voices=(UNKNOWN_SHORT,),
                fixed_grounds=wrong,
                refusal=RefusalGround.NO_ONE_TO_ASK,
            )


def test_a_passing_call_rests_on_a_speakers_row_a_voice_is_allowed_on() -> None:
    """§6:14: on such a row where one is, on none otherwise, and only where it passes."""
    resting = _check(
        verdict=CheckVerdict.PASSES, voices=(HUB_SKIPPED, OWNER_ON_OWN), rests_on="row:own"
    )
    assert resting.rests_on == "row:own"
    with pytest.raises(ValidationError, match="rests on a row exactly where"):
        _check(verdict=CheckVerdict.PASSES, voices=(OWNER_ON_OWN,))
    with pytest.raises(ValidationError, match="rests on a row exactly where"):
        _check(verdict=CheckVerdict.PASSES, voices=(OWNER_MEETS,), rests_on="row:default")
    with pytest.raises(ValidationError, match="rests on a row exactly where"):
        _check(verdict=CheckVerdict.PASSES, voices=(OWNER_ON_OWN,), rests_on="row:other")
    with pytest.raises(ValidationError, match="only a call that passes rests on a row"):
        _check(
            verdict=CheckVerdict.ASKS,
            voices=(OWNER_SHORT,),
            addressees=(OWNER_PERSON_ID,),
            rests_on="row:default",
        )


# --- an outcome under a ticket (§6:9, §6:10) -----------------------------------------


def test_a_tickets_outcome_records_its_confirmer_and_no_voice() -> None:
    passed = _check(verdict=CheckVerdict.PASSES, confirmer=OWNER_PERSON_ID, rests_on="row:own")
    assert passed.voices == ()
    _check(
        verdict=CheckVerdict.REFUSES,
        confirmer=OWNER_PERSON_ID,
        refusal=RefusalGround.SHORT_UNDER_A_TICKET,
    )
    with pytest.raises(ValidationError, match="records its confirmer and no voice"):
        _check(verdict=CheckVerdict.PASSES, confirmer=OWNER_PERSON_ID, voices=(OWNER_MEETS,))
    with pytest.raises(ValidationError, match="records its confirmer and no voice"):
        _check(
            verdict=CheckVerdict.PASSES,
            confirmer=OWNER_PERSON_ID,
            fixed_grounds=(FixedGround.DELIBERATE_REPEAT,),
        )


def test_a_tickets_call_never_asks() -> None:
    with pytest.raises(ValidationError):
        _check(verdict=CheckVerdict.ASKS, confirmer=OWNER_PERSON_ID)
    with pytest.raises(ValidationError):
        _check(verdict=CheckVerdict.ASKS, confirmer=OWNER_PERSON_ID, addressees=(OWNER_PERSON_ID,))


def test_a_tickets_call_is_refused_only_as_short_under_it() -> None:
    with pytest.raises(ValidationError, match="refused only as short under it"):
        _check(
            verdict=CheckVerdict.REFUSES,
            confirmer=OWNER_PERSON_ID,
            refusal=RefusalGround.NO_ONE_TO_ASK,
        )


def test_a_ticket_whose_confirmer_is_unknown_is_refused() -> None:
    """ADR-0441 §10:3."""
    refused = _check(
        verdict=CheckVerdict.REFUSES, confirmer=UNKNOWN, refusal=RefusalGround.SHORT_UNDER_A_TICKET
    )
    assert AuthorityCheck.model_validate_json(refused.model_dump_json()) == refused
    with pytest.raises(ValidationError, match="confirmer is Unknown is refused"):
        _check(verdict=CheckVerdict.PASSES, confirmer=UNKNOWN)


def test_an_outcome_round_trips_and_is_frozen() -> None:
    asked = _check(
        verdict=CheckVerdict.ASKS,
        voices=(HUB_SKIPPED, OWNER_SHORT, UNKNOWN_SHORT),
        fixed_grounds=(FixedGround.DELIBERATE_REPEAT,),
        addressees=(OWNER_PERSON_ID,),
    )
    assert AuthorityCheck.model_validate_json(asked.model_dump_json()) == asked
    with pytest.raises(ValidationError, match="frozen"):
        asked.verdict = CheckVerdict.PASSES
    with pytest.raises(ValidationError, match="Extra inputs"):
        _check(verdict=CheckVerdict.PASSES, voices=(OWNER_MEETS,), level="normal")


# --- a recorded call's authority (§6:16) ----------------------------------------------


def test_a_recorded_calls_authority_is_optional_and_absent_by_default() -> None:
    at = datetime(2026, 12, 8, 16, 0, tzinfo=UTC)
    fields: dict[str, Any] = {
        "round": "r1",
        "call_id": "c1",
        "capability": "send_email",
        "effect": True,
        "recorded_at": at,
    }
    bare = RecordedCall.model_validate(fields)
    assert bare.authority is None
    assert bare.check is None
    asked = _check(verdict=CheckVerdict.ASKS, voices=(OWNER_SHORT,), addressees=(OWNER_PERSON_ID,))
    kept = RecordedCall.model_validate({**fields, "authority": asked})
    assert RecordedCall.model_validate_json(kept.model_dump_json()) == kept
    assert kept.authority == asked
