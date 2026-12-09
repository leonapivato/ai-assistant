"""``PROTOCOL_VERSION`` moved once for a kind's stated audience (ADR-0420 §3:1, §12:5).

ADR-0420 §12:5 has each lane of its build bump the constant exactly where ADR-0124 §9:2
requires it, and PO-a (ADR-0444 §2:2) adds ``KindTable.audience``, a field of a type the
wire carries in ``permission_tables``' listing (ADR-0444 §3:4). A test holds that the number
moved and that the move is accounted for in the log a reviewer reads, as
``test_message_words_protocol_version.py`` does: ADR-0124 §9 makes the bump rule a review
obligation and decides no mechanical check. The cases below send a table and the row
commands' answer through the codec's own projection and read them back: a table's audience
crosses, which a peer at the earlier version refuses as extra, and a row change that sets
no audience crosses as it did.
"""

from __future__ import annotations

import inspect
import json
from datetime import UTC, datetime
from typing import Final

import pytest
from pydantic import BaseModel, ValidationError

from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    HUB_ENTITY_ID,
    SOLE_KIND,
    CallKind,
    KindTable,
    Row,
    RowChange,
    RowChangeKind,
    Sureness,
    Viewers,
)
from ai_assistant.wire import envelope
from ai_assistant.wire.codec import encode_projection, project

#: The version PO-a moves to, read at the moment the change landed, and the one it moves
#: from. The absolute figure has one home, ``tests/core/test_engine_surface_closure.py``.
_MOVED_TO: Final = 170
_MOVED_FROM: Final = 169

_AT: Final = datetime(2026, 12, 9, 9, 0, tzinfo=UTC)
_KIND: Final = CallKind(capability="search_web", name=SOLE_KIND)
_DEFAULT: Final = Row(
    id="row:1",
    kind=_KIND,
    subject=ANY_KNOWN_SPEAKER,
    threshold=Sureness.WEAK,
    made_by=HUB_ENTITY_ID,
    made_at=_AT,
)


def _sent(value: object) -> dict[str, object]:
    sent: dict[str, object] = json.loads(encode_projection(project(value)))
    return sent


def test_the_protocol_version_moved_past_the_figure_this_change_reached() -> None:
    """§12:5: the move, asserted as a move and not as a state."""
    assert envelope.PROTOCOL_VERSION >= _MOVED_TO


def test_the_log_carries_an_entry_naming_this_decision_and_its_ground() -> None:
    """The entry names ADR-0444's cut and its ground, and the one it follows stands."""
    source = inspect.getsource(envelope)
    entry = source.split(f"#: {_MOVED_TO}: ")[-1].split("PROTOCOL_VERSION: Final")[0]
    flat = " ".join(line.removeprefix("#:").strip() for line in entry.splitlines())

    assert "ADR-0444 §2:2" in flat
    assert "KindTable" in flat
    assert "audience" in flat
    assert f"#: {_MOVED_FROM}: " in source, (
        "the log is appended to and never rewritten: the entry this move follows stands"
    )


class _TableBefore(BaseModel):
    """``KindTable`` as a peer at the earlier version declares it: its kind and rows, and
    extra fields forbidden, as ``KindTable``'s own configuration still has them."""

    model_config = KindTable.model_config
    kind: CallKind
    rows: tuple[Row, ...]


def test_a_tables_audience_crosses_the_wire_and_comes_back_whole() -> None:
    """ADR-0124 §9:2's type limb: the audience crosses and comes back whole; no one and a
    group cross as named."""
    for audience in (Viewers.no_one(), Viewers.named(["group:household", "person:owner"])):
        table = KindTable(kind=_KIND, rows=(_DEFAULT,), audience=audience)
        sent = _sent(table)
        assert sent["audience"] == audience.model_dump(mode="json")
        assert KindTable.model_validate(sent) == table


def test_a_peer_at_the_earlier_version_refuses_the_listing_and_one_at_this_refuses_less() -> None:
    """Each peer refuses the other's table: the earlier, which forbids extra fields, the
    audience it does not declare; this one, a table without the audience it requires."""
    sent = _sent(KindTable(kind=_KIND, rows=(_DEFAULT,), audience=Viewers.no_one()))
    assert KindTable.model_config.get("extra") == "forbid"

    with pytest.raises(ValidationError, match="audience"):
        _TableBefore.model_validate(sent)
    before = {key: value for key, value in sent.items() if key != "audience"}
    assert _TableBefore.model_validate(before).kind == _KIND
    with pytest.raises(ValidationError, match="audience"):
        KindTable.model_validate(before)


def test_a_row_change_that_sets_no_audience_crosses_as_it_did() -> None:
    """A row member's answer sends no ``audience`` at all (ADR-0444 §3:4)."""
    change = RowChange(kind=RowChangeKind.CHANGED, made=(_DEFAULT,))
    sent = _sent(change)
    assert "audience" not in sent
    assert RowChange.model_validate(sent) == change
    assert "audience" not in _sent(RowChange(kind=RowChangeKind.UNCHANGED))


def test_a_row_change_that_sets_an_audience_carries_it() -> None:
    """``set_audience``'s answer, which no frame reaches before PO-b, carries the audience."""
    change = RowChange(kind=RowChangeKind.CHANGED, audience=Viewers.anyone())
    sent = _sent(change)
    assert sent["audience"] == {"kind": "anyone", "names": []}
    assert RowChange.model_validate(sent) == change
