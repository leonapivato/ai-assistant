"""ADR-0420 §3:8, §4:4 and §4:7's values: a call's audience, the privacy check's outcome and
a call's record of it.

Each value refuses what its clause says cannot hold together. ``CallAudience`` holds its
three parts apart (§3:8), each audience naming no group (ADR-0444 §11:3); ``PrivacyCheck``
is covered exactly where its privacy covers its audience as §4:3 reads it, and otherwise
short or answered by a ticket; and ``RecordedCall.privacy`` is optional and absent by
default (§4:7), kept only beside ``authority``, of one kind (ADR-0444 §9:2), a call under a
ticket never short and only such a call answered by one (§4:6).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    SOLE_KIND,
    AuthorityCheck,
    CallAudience,
    CallKind,
    CallOutcomeKind,
    CheckVerdict,
    PrivacyCheck,
    PrivacyVerdict,
    RecordedCall,
    Sureness,
    Viewers,
    VoiceCheck,
    VoiceOutcome,
)

_SEARCH: Final = CallKind(capability="search_web", name=SOLE_KIND)
_TEXT: Final = CallKind(capability="send_text", name="to_contact")
_PROVIDER: Final = "entity:search-provider"
_OTHER: Final = "person:someone-else"
_AT: Final = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)

_NO_ONE: Final = Viewers.no_one()
_ANYONE: Final = Viewers.anyone()
_OWNER: Final = Viewers.named((OWNER_PERSON_ID,))


def _audience(**fields: Any) -> CallAudience:
    return CallAudience.model_validate({"stated_audience": _NO_ONE, **fields})


def test_the_verdicts_are_the_three_section_4_4_names() -> None:
    """§4:4: a closed enum of covered, short and answered_by_ticket."""
    assert [one.value for one in PrivacyVerdict] == ["covered", "short", "answered_by_ticket"]


def test_a_call_audience_holds_its_three_parts_apart() -> None:
    """§3:8: a stated audience; a provider, an entity, unresolved or none; and a target's
    audience, viewers, unidentified or none. Absent parts default to none."""
    bare = CallAudience(stated_audience=_NO_ONE)
    assert (bare.provider, bare.target_audience) == (None, None)

    whole = CallAudience(stated_audience=_OWNER, provider=_PROVIDER, target_audience=_ANYONE)
    assert CallAudience.model_validate_json(whole.model_dump_json()) == whole

    unknown = CallAudience(
        stated_audience=_NO_ONE, provider="unresolved", target_audience="unidentified"
    )
    assert unknown.model_dump(mode="json") == {
        "stated_audience": {"kind": "named", "names": []},
        "provider": "unresolved",
        "target_audience": "unidentified",
    }
    assert CallAudience.model_validate(unknown.model_dump(mode="json")) == unknown


@pytest.mark.parametrize(
    "fields",
    [
        pytest.param({"stated_audience": Viewers.named(("group:household",))}, id="stated-group"),
        pytest.param({"target_audience": Viewers.named(("group:household",))}, id="target-group"),
        pytest.param({"provider": OWNER_PERSON_ID}, id="provider-a-person"),
        pytest.param({"provider": "group:household"}, id="provider-a-group"),
        pytest.param({"provider": "unidentified"}, id="provider-unidentified"),
        pytest.param({"target_audience": "unresolved"}, id="target-unresolved"),
        pytest.param({"stated_audience": "unidentified"}, id="stated-unidentified"),
    ],
)
def test_a_call_audience_refuses_what_section_3_8_does_not_give(fields: dict[str, Any]) -> None:
    """§3:8; ADR-0444 §11:3: no group in either audience; a provider is an entity."""
    with pytest.raises(ValidationError):
        _audience(**fields)


@pytest.mark.parametrize(
    ("privacy", "audience", "verdict"),
    [
        pytest.param(_OWNER, _audience(), PrivacyVerdict.COVERED, id="no-one-covered"),
        pytest.param(
            _OWNER, _audience(stated_audience=_ANYONE), PrivacyVerdict.SHORT, id="stated-short"
        ),
        pytest.param(
            _OWNER, _audience(provider="unresolved"), PrivacyVerdict.SHORT, id="unresolved"
        ),
        pytest.param(
            _ANYONE, _audience(provider="unresolved"), PrivacyVerdict.COVERED, id="anyone-unres"
        ),
        pytest.param(_OWNER, _audience(provider=_PROVIDER), PrivacyVerdict.SHORT, id="provider"),
        pytest.param(
            Viewers.named((OWNER_PERSON_ID, _PROVIDER)),
            _audience(provider=_PROVIDER),
            PrivacyVerdict.COVERED,
            id="provider-named",
        ),
        pytest.param(
            _OWNER,
            _audience(target_audience="unidentified"),
            PrivacyVerdict.ANSWERED_BY_TICKET,
            id="unidentified-ticket",
        ),
        pytest.param(
            _OWNER,
            _audience(target_audience=Viewers.named((_OTHER,))),
            PrivacyVerdict.SHORT,
            id="target-short",
        ),
    ],
)
def test_a_privacy_check_holds_a_verdict_section_4_3_gives(
    privacy: Viewers, audience: CallAudience, verdict: PrivacyVerdict
) -> None:
    """§4:4: its kind, the privacy, the audience whole and the verdict."""
    checked = PrivacyCheck(kind=_SEARCH, privacy=privacy, audience=audience, verdict=verdict)
    assert PrivacyCheck.model_validate_json(checked.model_dump_json()) == checked


@pytest.mark.parametrize(
    ("privacy", "audience", "verdict"),
    [
        pytest.param(_OWNER, _audience(), PrivacyVerdict.SHORT, id="covered-called-short"),
        pytest.param(
            _OWNER, _audience(), PrivacyVerdict.ANSWERED_BY_TICKET, id="covered-called-answered"
        ),
        pytest.param(
            _OWNER, _audience(provider="unresolved"), PrivacyVerdict.COVERED, id="short-covered"
        ),
        pytest.param(
            Viewers.named(("group:household",)), _audience(), PrivacyVerdict.COVERED, id="group"
        ),
    ],
)
def test_a_privacy_check_refuses_a_verdict_its_audience_contradicts(
    privacy: Viewers, audience: CallAudience, verdict: PrivacyVerdict
) -> None:
    """§4:3: covered exactly where the privacy covers the audience; a privacy, a score's,
    names no group (ADR-0417 §3:7)."""
    with pytest.raises(ValidationError):
        PrivacyCheck(kind=_SEARCH, privacy=privacy, audience=audience, verdict=verdict)


_ASKED: Final = AuthorityCheck(
    kind=_SEARCH,
    verdict=CheckVerdict.ASKS,
    voices=(
        VoiceCheck(
            speaker=OWNER_PERSON_ID,
            sureness=Sureness.NORMAL,
            outcome=VoiceOutcome.SHORT_BY_SURENESS,
            row="row-1",
            threshold=Sureness.CONFIRMED,
        ),
    ),
    addressees=(OWNER_PERSON_ID,),
)
_TICKETED: Final = AuthorityCheck(
    kind=_SEARCH, verdict=CheckVerdict.PASSES, confirmer=OWNER_PERSON_ID
)


def _privacy(verdict: PrivacyVerdict, kind: CallKind = _SEARCH) -> PrivacyCheck:
    covered = verdict is PrivacyVerdict.COVERED
    return PrivacyCheck(
        kind=kind,
        privacy=_OWNER,
        audience=_audience(provider=None if covered else "unresolved"),
        verdict=verdict,
    )


def _entry(**fields: Any) -> RecordedCall:
    return RecordedCall.model_validate(
        {
            "round": "r1",
            "call_id": "c1",
            "capability": "search_web",
            "effect": True,
            "outcome": CallOutcomeKind.NEEDS_YOU,
            "recorded_at": _AT,
            **fields,
        }
    )


def test_an_entry_carries_no_privacy_check_by_default() -> None:
    """§4:7: optional and absent by default, so an entry recorded before it validates."""
    assert _entry().privacy is None
    assert _entry(authority=_ASKED).privacy is None


@pytest.mark.parametrize(
    ("authority", "privacy"),
    [
        pytest.param(_ASKED, _privacy(PrivacyVerdict.SHORT), id="short-asks"),
        pytest.param(_ASKED, _privacy(PrivacyVerdict.COVERED), id="covered"),
        pytest.param(_TICKETED, _privacy(PrivacyVerdict.ANSWERED_BY_TICKET), id="answered"),
        pytest.param(_TICKETED, _privacy(PrivacyVerdict.COVERED), id="ticket-covered"),
    ],
)
def test_an_entry_keeps_its_privacy_check_beside_its_authority(
    authority: AuthorityCheck, privacy: PrivacyCheck
) -> None:
    """§4:7, ADR-0444 §9:2: each call's record keeps its privacy check, whole, where its
    authority check is kept."""
    kept = _entry(authority=authority, privacy=privacy)
    assert kept.privacy == privacy
    assert RecordedCall.model_validate_json(kept.model_dump_json()) == kept


@pytest.mark.parametrize(
    ("authority", "privacy"),
    [
        pytest.param(None, _privacy(PrivacyVerdict.COVERED), id="no-authority"),
        pytest.param(_ASKED, _privacy(PrivacyVerdict.COVERED, _TEXT), id="another-kind"),
        pytest.param(_TICKETED, _privacy(PrivacyVerdict.SHORT), id="ticket-short"),
        pytest.param(_ASKED, _privacy(PrivacyVerdict.ANSWERED_BY_TICKET), id="no-ticket"),
    ],
)
def test_an_entry_refuses_a_privacy_check_not_beside_its_authority(
    authority: AuthorityCheck | None, privacy: PrivacyCheck
) -> None:
    """ADR-0444 §9:2: set exactly where the authority check is kept, of one kind; §4:6: a
    call under a ticket is never short, and only such a call is answered by its ticket."""
    with pytest.raises(ValidationError):
        _entry(authority=authority, privacy=privacy)
