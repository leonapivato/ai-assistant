"""The score is required on every person-model and notification record (ADR-0393 §4:2, §11).

Each record type of ADR-0393 §4's person-model and notifications rows refuses to be built
without its score, and has no default for it, so no write can leave it out; mypy's
``call-arg`` refuses the constructor call besides. From ADR-0417's format step a
person-model record's score is a ``score`` (§6, §9:1), a notification's still its
``placement`` until its store is stepped. Each ``PersonModelStore`` and
``NotificationStore`` member that mints a record takes its score as a keyword with no
default, and each member that changes one takes the score its rule gives, ``None`` where
it gives none narrower: on the Protocols, the canonical fakes and the SQLite stores alike.
"""

from __future__ import annotations

import inspect
from datetime import UTC, datetime, timedelta
from typing import Any, Final

import pytest
from pydantic import BaseModel, ValidationError

from ai_assistant.core.protocols import NotificationStore, PersonModelStore
from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    DataTier,
    HeldNotification,
    NotificationCandidate,
    NotificationCondition,
    NotificationDispositionKind,
    PersonActHow,
    PersonModelAct,
    PersonSuggestion,
    Pin,
    Profile,
    ProfileChange,
    ProfileField,
    ProfilePart,
    ProposedSuggestion,
    RecordHome,
    ScoredRecord,
    StyleMark,
    SuggestionKind,
    profile_score,
)
from ai_assistant.memory.notification_store import SqliteNotificationStore
from ai_assistant.memory.person_model_store import SqlitePersonModelStore
from ai_assistant.testing import OWNERS_SCORE, FakeNotificationStore, FakePersonModelStore
from ai_assistant.testing.scores import OWNERS_SAY, OWNERS_STAMPS

_AT: Final = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
_PANEL: Final = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)

#: Each record type of the two rows, and the fields it is built from but its score.
_RECORDS: Final[dict[str, tuple[type[BaseModel], dict[str, Any]]]] = {
    "profile": (
        Profile,
        {"name": "Robin", "parts": (ProfilePart(field=ProfileField.NAME, score=OWNERS_STAMPS),)},
    ),
    "change": (
        ProfileChange,
        {
            "person_id": OWNER_PERSON_ID,
            "field": ProfileField.NAME,
            "old": None,
            "new": "Robin",
            "at": _AT,
            "act": _PANEL,
        },
    ),
    "pin": (
        Pin,
        {
            "id": "pin:1",
            "person_id": OWNER_PERSON_ID,
            "memory_id": "memory:1",
            "pinned_at": _AT,
            "act": _PANEL,
        },
    ),
    "style-mark": (
        StyleMark,
        {"id": "mark:1", "person_id": OWNER_PERSON_ID, "memory_id": "memory:1", "marked_at": _AT},
    ),
    "suggestion": (
        PersonSuggestion,
        {
            "id": "suggestion:1",
            "person_id": OWNER_PERSON_ID,
            "proposed": ProposedSuggestion(
                kind=SuggestionKind.PIN, memory_id="memory:1", episode_id="activation:a1"
            ),
            "recorded_at": _AT,
        },
    ),
    "held-notification": (
        HeldNotification,
        {
            "id": "ntf-1",
            "home": RecordHome.owners(),
            "candidate": NotificationCandidate(
                candidate_key="k1",
                producer="a-producer",
                notification_class="calendar",
                summary="About k1.",
                noticed_at=_AT,
                confidence=0.5,
                sensitivity=DataTier.PERSONAL,
                say=OWNERS_SAY,
                level=LOWERS_NOTHING,
            ),
            "kind": NotificationDispositionKind.HOLD,
            "reason": NotificationCondition.PERISHABLE,
            "failed": (NotificationCondition.PERISHABLE,),
            "ruled_at": _AT,
            "admitted_at": _AT,
            "retention": timedelta(days=7),
        },
    ),
}

#: Each member that mints a record, by its type, and each that changes one.
_MINTING: Final = {
    PersonModelStore: (
        "set_field",
        "add_pin",
        "add_style_mark",
        "record_suggestion",
        "accept_suggestion",
    ),
    NotificationStore: ("admit",),
}
_CHANGING: Final = {
    PersonModelStore: ("remove_pin", "remove_style_mark", "dismiss_suggestion"),
    NotificationStore: ("reconsider", "dismiss", "set_preferences"),
}
_IMPLEMENTATIONS: Final = {
    PersonModelStore: (PersonModelStore, FakePersonModelStore, SqlitePersonModelStore),
    NotificationStore: (NotificationStore, FakeNotificationStore, SqliteNotificationStore),
}


@pytest.mark.parametrize("name", list(_RECORDS), ids=list(_RECORDS))
def test_each_record_is_refused_without_its_score(name: str) -> None:
    """ADR-0393 §4:2, ADR-0417 §6:1: required with no default, so no write can leave it out."""
    kind, fields = _RECORDS[name]
    if issubclass(kind, ScoredRecord):
        assert kind.model_fields["score"].is_required()
        with pytest.raises(ValidationError, match="score"):
            kind.model_validate(fields)
        parts = fields.get("parts", ())
        score = profile_score(parts) if kind is Profile else OWNERS_STAMPS
        assert kind.model_validate({**fields, "score": score}).model_dump()["score"]
        return
    assert kind.model_fields["placement"].is_required()
    with pytest.raises(ValidationError, match="placement"):
        kind.model_validate(fields)
    # ADR-0395 §4:1: the profile, a change and a suggestion carry their say and level too.
    said = {"say": OWNERS_SAY, "level": LOWERS_NOTHING} if "say" in kind.model_fields else {}
    held = kind.model_validate({**fields, "placement": OWNERS_SCORE, **said})
    assert held.model_dump()["placement"]


def _parameter(owner: type, member: str) -> inspect.Parameter:
    # ADR-0417 §12: the person model's members take a ``score`` from the format step.
    person_model = owner in _IMPLEMENTATIONS[PersonModelStore]
    name = "score" if person_model else "placement"
    return inspect.signature(getattr(owner, member)).parameters[name]


@pytest.mark.parametrize(
    ("owner", "member"),
    [
        (one, member)
        for protocol, members in _MINTING.items()
        for one in _IMPLEMENTATIONS[protocol]
        for member in members
    ],
)
def test_each_minting_member_takes_its_score_with_no_default(owner: type, member: str) -> None:
    """ADR-0393 §11: every member that mints a record takes its score, required."""
    parameter = _parameter(owner, member)

    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is inspect.Parameter.empty


@pytest.mark.parametrize(
    ("owner", "member"),
    [
        (one, member)
        for protocol, members in _CHANGING.items()
        for one in _IMPLEMENTATIONS[protocol]
        for member in members
    ],
)
def test_each_changing_member_takes_the_score_its_rule_gives(owner: type, member: str) -> None:
    """ADR-0393 §4:5: the score a change meets in, ``None`` for a rule giving none narrower."""
    parameter = _parameter(owner, member)

    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is None
