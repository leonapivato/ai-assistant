"""ADR-0377 §4:1 and §8, as ADR-0418 §7:2 reshapes them: an answer records who tapped and how sure.

``ApprovalTap`` holds ``speaker``, a ``Speaker``, and ``sureness``, the sureness the answer
arrived at, none exactly for Unknown, in place of ``person`` and ``level`` (§7:2), and refuses
``confirmed``; as a stamp's, its sureness is weak or normal (ADR-0417 §2:3, §2:5).
``ApprovalPanelTapAnswer`` gains ``not_answered`` (ADR-0377 §3:4), which shows its request
still pending.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    ApprovalCardState,
    ApprovalGiver,
    ApprovalPanelEntry,
    ApprovalPanelTap,
    ApprovalPanelTapAnswer,
    ApprovalTap,
    Sureness,
)
from ai_assistant.testing.parties import tap_read_as

_AT: Final = datetime(2026, 11, 24, 12, tzinfo=UTC)
_LINE: Final = ApprovalGiver.USER_TAP_ON_TELEGRAM_CARD


@pytest.mark.parametrize("sureness", [Sureness.WEAK, Sureness.NORMAL])
def test_a_tap_records_who_tapped_and_how_sure_and_round_trips(sureness: Sureness) -> None:
    """§7:2: the speaker and the sureness §2 read, beside the surface's giver and instant."""
    tap = ApprovalTap(who=_LINE, at=_AT, speaker=OWNER_PERSON_ID, sureness=sureness)

    assert ApprovalTap.model_validate_json(tap.model_dump_json()) == tap
    assert tap.model_dump(mode="json") == {
        "who": "user_tap_on_telegram_card",
        "at": "2026-11-24T12:00:00Z",
        "speaker": OWNER_PERSON_ID,
        "sureness": sureness.value,
    }


def test_an_entitys_tap_is_its_speakers() -> None:
    """A speaker is a person's or an entity's identifier (ADR-0417 §3:2)."""
    tap = ApprovalTap(who=_LINE, at=_AT, speaker="entity:courier", sureness=Sureness.WEAK)

    assert ApprovalTap.model_validate_json(tap.model_dump_json()) == tap


def test_unknowns_tap_holds_no_sureness_and_round_trips() -> None:
    """§7:2: none for Unknown, which is a speaker and never a sureness (ADR-0417 §2:4)."""
    tap = ApprovalTap(who=_LINE, at=_AT, speaker=UNKNOWN)

    assert tap.sureness is None
    assert tap.model_dump(mode="json") == {
        "who": "user_tap_on_telegram_card",
        "at": "2026-11-24T12:00:00Z",
        "speaker": "unknown",
        "sureness": None,
    }
    assert ApprovalTap.model_validate_json(tap.model_dump_json()) == tap
    for sureness in (Sureness.WEAK, Sureness.NORMAL):
        with pytest.raises(ValidationError, match="exactly where its speaker is not Unknown"):
            ApprovalTap(who=_LINE, at=_AT, speaker=UNKNOWN, sureness=sureness)


def test_a_speakers_tap_holds_a_sureness() -> None:
    """A tap a link establishes as a speaker's arrived at a sureness (§7:2)."""
    with pytest.raises(ValidationError, match="exactly where its speaker is not Unknown"):
        ApprovalTap(who=_LINE, at=_AT, speaker=OWNER_PERSON_ID)


@pytest.mark.parametrize("sureness", [Sureness.CONFIRMED, Sureness.NONE, Sureness.STRONG])
def test_a_tap_refuses_confirmed_and_every_sureness_a_stamp_refuses(sureness: Sureness) -> None:
    """§7:2 refuses ``confirmed``; ``none`` is Unknown and ``strong`` reads as ``normal``
    (ADR-0417 §2:3, §2:5), so a tap holds neither, as a stamp does not."""
    with pytest.raises(ValidationError, match="weak or normal"):
        ApprovalTap(who=_LINE, at=_AT, speaker=OWNER_PERSON_ID, sureness=sureness)


def test_no_group_taps() -> None:
    """No group is a speaker (ADR-0417 §3:2)."""
    with pytest.raises(ValidationError):
        ApprovalTap(who=_LINE, at=_AT, speaker="group:household", sureness=Sureness.NORMAL)


def test_a_tap_holds_no_person_or_level() -> None:
    """``extra="forbid"``: the shape before §7:2 is refused, and so is anything else."""
    for extra in (
        {"person": OWNER_PERSON_ID, "level": "normal"},
        {"links_unread": True},
    ):
        with pytest.raises(ValidationError):
            ApprovalTap.model_validate({"who": _LINE, "at": _AT, "speaker": "unknown", **extra})


@pytest.mark.parametrize(
    ("person", "level", "expected"),
    [
        (OWNER_PERSON_ID, Sureness.NORMAL, (OWNER_PERSON_ID, Sureness.NORMAL)),
        (OWNER_PERSON_ID, Sureness.WEAK, (OWNER_PERSON_ID, Sureness.WEAK)),
        (OWNER_PERSON_ID, Sureness.STRONG, (OWNER_PERSON_ID, Sureness.NORMAL)),
        (OWNER_PERSON_ID, Sureness.NONE, (UNKNOWN, None)),
        (OWNER_PERSON_ID, None, (UNKNOWN, None)),
        (None, None, (UNKNOWN, None)),
    ],
    ids=["normal", "weak", "strong", "at-none", "unrecorded", "no-one"],
)
def test_a_tapper_read_as_built_converts_as_adr_0417_reads_it(
    person: str | None, level: Sureness | None, expected: tuple[object, Sureness | None]
) -> None:
    """The test helper reads a built person and level as §7:5's upgrade does (§2:3)."""
    tap = tap_read_as(_LINE, _AT, person=person, level=level)

    assert (tap.speaker, tap.sureness) == expected


# --- the panel's outcome (§3:4, §8) ---------------------------------------------------------


def _entry(state: ApprovalCardState) -> ApprovalPanelEntry:
    tapped = state in {ApprovalCardState.APPROVED, ApprovalCardState.DENIED}
    return ApprovalPanelEntry(
        request_id="approval:1",
        text="Book the table.",
        state=state,
        written_at=_AT,
        expires_at=_AT + timedelta(hours=24),
        answered_by=ApprovalGiver.USER_TAP_ON_HUB_PANEL if tapped else None,
        answered_at=_AT if tapped else None,
    )


def test_the_panels_outcome_gains_not_answered_and_renames_none() -> None:
    """Closed, added to and never renamed."""
    assert [one.value for one in ApprovalPanelTapAnswer] == [
        "answered",
        "already_answered",
        "expired",
        "unknown",
        "not_answered",
    ]


def test_a_tap_that_did_not_answer_shows_its_request_still_pending() -> None:
    """§3:3, §3:4: nothing changed, and the request is shown beside the outcome."""
    shown = ApprovalPanelTap(
        answer=ApprovalPanelTapAnswer.NOT_ANSWERED, entry=_entry(ApprovalCardState.PENDING)
    )

    assert ApprovalPanelTap.model_validate_json(shown.model_dump_json()) == shown


@pytest.mark.parametrize(
    "state",
    [ApprovalCardState.APPROVED, ApprovalCardState.DENIED, ApprovalCardState.EXPIRED],
)
def test_a_tap_that_did_not_answer_shows_no_request_but_a_pending_one(
    state: ApprovalCardState,
) -> None:
    with pytest.raises(ValidationError, match="still pending"):
        ApprovalPanelTap(answer=ApprovalPanelTapAnswer.NOT_ANSWERED, entry=_entry(state))


def test_a_tap_that_did_not_answer_shows_its_request() -> None:
    """It was read as the request's person's, so the request is theirs to be shown."""
    with pytest.raises(ValidationError, match="exactly where the request is known"):
        ApprovalPanelTap(answer=ApprovalPanelTapAnswer.NOT_ANSWERED)
