"""ADR-0417 §6, ADR-0039 §10: which export labels the format step moves.

An export's ``schema_version`` is a fact about the document, pinned so that a document
of an earlier shape does not validate. The format step changes the shape of the records
inside the exports of the stores it moves, so each export that carries such a record and
has a label moves it by one; the test that decides each is whether a document the base
build ``0fbb79a5e`` wrote still validates against the type as it stands. Each base
document is the one kept beside that store's upgrade test, written by the base's own
store.

``PlanExport`` and ``ConversationExport`` are the labelled exports among the stores done:
neither base document validates, so their labels moved from 35 to 36 and from 10 to 11.
``PlanExport``'s moved again, to 37, with ADR-0418 §5's stored requesters.
``StoryExport``,
``PersonModelExport`` and ``TelegramIntakeExport`` carry records whose shape moved too,
and a base document does not validate against any of them, but none carries a label to
move. ``DomainExport`` has no label of its own; its ``plans`` carries ``PlanExport``'s.

The memory store's records are exported as a bare list (``MemoryStore.export``) and inside
``DomainExport.memory``; neither carries a label, so the memory store's move moves none,
though a base memory record no longer validates.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

from ai_assistant.core.types import (
    ConversationExport,
    DomainExport,
    MemoryRecord,
    PersonModelExport,
    PlanExport,
    StoryExport,
    TelegramIntakeExport,
)

_TESTS = Path(__file__).resolve().parent.parent


def _base_document(relative: str) -> Any:
    """The export a store at the base ``0fbb79a5e`` wrote, as JSON."""
    path = _TESTS / relative
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_plan_export_moved_its_label_by_one() -> None:
    """A base plan export is 35 and does not validate at 38, nor with its label moved."""
    base = _base_document("planning/legacy/plans-before-adr-0417.json")

    assert base["schema_version"] == 35
    # Q1 (ADR-0418 §5): a task stores its requesters, so the label moved on from 36 to 37;
    # Q2b (§7:1, §7:2): a request stores its addressees and a tap its speaker, so to 38;
    # PI-c (ADR-0420 §6:12): a message's record may carry its words, so to 39.
    assert PlanExport.model_fields["schema_version"].default == 39
    with pytest.raises(ValidationError):
        PlanExport.model_validate(base)
    with pytest.raises(ValidationError):
        PlanExport.model_validate({**base, "schema_version": 39})


def test_the_conversation_export_moved_its_label_past_the_base() -> None:
    """A base conversation export is 10 and does not validate at this build's label, 12.

    With its label moved it validates, each message's say, level and placement taken by
    ADR-0417 §9:3's conversion and its home dropped, and no vouch carried; but the document
    this build writes is of another shape, each message carrying a score in place of those
    four (11) and the document its vouches (12, ADR-0458 §7:5), which is what the label
    states (ADR-0039 §10), so it moves.
    """
    base = _base_document("memory/legacy/conversations-before-adr-0417.json")["export"]

    assert base["schema_version"] == 10
    assert ConversationExport.model_fields["schema_version"].default == 12
    with pytest.raises(ValidationError):
        ConversationExport.model_validate(base)
    carried = ConversationExport.model_validate({**base, "schema_version": 12})
    for message in carried.model_dump(mode="json")["messages"]:
        assert "score" in message
        assert not {"home", "placement", "say", "level"} & set(message)


@pytest.mark.parametrize(
    ("export_type", "relative", "key"),
    [
        (StoryExport, "memory/legacy/stories-before-adr-0417.json", "export"),
        (PersonModelExport, "memory/legacy/person-model-before-adr-0417.json", "export"),
        (TelegramIntakeExport, "memory/legacy/telegram-intake-before-adr-0417.json", "export"),
    ],
)
def test_an_unlabelled_export_s_base_document_no_longer_validates(
    export_type: type[BaseModel], relative: str, key: str
) -> None:
    """The shape moved, but the export carries no label to move."""
    base = _base_document(relative)[key]

    assert "schema_version" not in export_type.model_fields
    with pytest.raises(ValidationError):
        export_type.model_validate(base)


def test_the_domain_export_has_no_label_of_its_own() -> None:
    """Its plans carry ``PlanExport``'s label, which is the one that moved."""
    assert "schema_version" not in DomainExport.model_fields


def test_a_memory_record_the_base_exported_no_longer_validates_and_carries_no_label() -> None:
    """The memory store's export is a bare list of records, and ``DomainExport``'s memory a
    tuple of them, with no label of either; a base record, holding its home, say, level and
    placement, and under ``score`` its relevance, does not validate (ADR-0417 §9:1, §9:3)."""
    base = _base_document("memory/legacy/memory-before-adr-0417.json")["export"]

    assert isinstance(base, list)
    adapter: TypeAdapter[Any] = TypeAdapter(MemoryRecord)
    for record in base:
        with pytest.raises(ValidationError):
            adapter.validate_python(record)
    assert DomainExport.model_fields["memory"].annotation == tuple[MemoryRecord, ...]
