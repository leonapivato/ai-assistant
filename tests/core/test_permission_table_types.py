"""ADR-0418 §2 and §3's values: a kind, a row, a table, ``read_row`` and a row change.

Each law §2 and §3 state for a value is checked here as the value holds it, by
construction or by validation: a kind equal exactly where its capability and name are
(§2:1); a one-kind tool's kind's name (ADR-0423 §3:7); whom a row is for, never a group or
the hub (§2:3, §2:4); a row's identifier, threshold and removal (§2:5, §2:6); a table's
rows, at most one per subject, in one order, never a default row above ``weak`` beside
Unknown's (§2:9); ``read_row``'s order (§2:10); a starting table's pair (§3:3); a row
change's shape and its closed sets (§3:8, §3:9); and a kind's stated audience, on a table, a
starting table, a change and a value of its history (ADR-0420 §3:1, §3:2; ADR-0444 §3:1,
§3:2). §2:10's and §2:11's laws are checked again, through each store, by the conformance
suite (§3:11).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    SOLE_KIND,
    UNKNOWN,
    AnyKnownSpeaker,
    CallKind,
    KindAudience,
    KindTable,
    Row,
    RowChange,
    RowChangeKind,
    RowRefusal,
    StartingTable,
    Sureness,
    Viewers,
    read_row,
)

AT: Final = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)
EMAIL: Final = CallKind(capability="send_email", name=SOLE_KIND)
SOMEONE: Final = "person:someone-else"
WEATHER: Final = "entity:weather"


def _row(
    subject: object,
    threshold: Sureness | None = Sureness.NORMAL,
    *,
    row_id: str = "row:1",
    kind: CallKind = EMAIL,
    removed: bool = False,
) -> Row:
    return Row.model_validate(
        {
            "id": row_id,
            "kind": kind,
            "subject": subject,
            "threshold": threshold,
            "made_by": HUB_ENTITY_ID,
            "made_at": AT,
            "removed_by": OWNER_PERSON_ID if removed else None,
            "removed_at": AT + timedelta(seconds=1) if removed else None,
        }
    )


OWN: Final = _row(OWNER_PERSON_ID, Sureness.CONFIRMED, row_id="row:own")
DEFAULT: Final = _row(ANY_KNOWN_SPEAKER, Sureness.WEAK, row_id="row:default")
UNKNOWNS: Final = _row(UNKNOWN, None, row_id="row:unknown")


# --- a kind (§2:1, §2:2) -----------------------------------------------------------


def test_two_kinds_are_equal_exactly_where_capability_and_name_are() -> None:
    assert CallKind(capability="send_text", name="reply") == CallKind(
        capability="send_text", name="reply"
    )
    assert CallKind(capability="send_text", name="reply") != CallKind(
        capability="send_text", name="to_self"
    )
    assert CallKind(capability="send_text", name="any") != CallKind(
        capability="send_email", name="any"
    )
    assert len({EMAIL, CallKind(capability="send_email", name="any")}) == 1


def test_a_one_kind_tools_kind_is_named_any() -> None:
    assert SOLE_KIND == "any"


@pytest.mark.parametrize("field", ["capability", "name"])
@pytest.mark.parametrize("value", ["", "   ", "\u200b"])
def test_a_kind_names_something_visible(field: str, value: str) -> None:
    with pytest.raises(ValidationError):
        CallKind.model_validate({"capability": "send_email", "name": "any"} | {field: value})


def test_a_kind_is_frozen() -> None:
    with pytest.raises(ValidationError):
        EMAIL.name = "other"


# --- whom a row is for (§2:3, §2:4) ------------------------------------------------


@pytest.mark.parametrize("subject", [OWNER_PERSON_ID, WEATHER, ANY_KNOWN_SPEAKER, UNKNOWN])
def test_a_row_is_for_a_speaker_the_default_row_or_unknown(subject: object) -> None:
    threshold = None if subject is UNKNOWN else Sureness.WEAK

    assert _row(subject, threshold).subject == subject


@pytest.mark.parametrize("subject", ["group:household", "group:anyone", HUB_ENTITY_ID])
def test_no_row_is_for_a_group_or_the_hub(subject: str) -> None:
    with pytest.raises(ValidationError):
        _row(subject)


@pytest.mark.parametrize("subject", ["", "owner", "thing:x", None, 7])
def test_a_rows_subject_is_no_other_value(subject: object) -> None:
    with pytest.raises(ValidationError):
        _row(subject)


def test_the_default_rows_subject_is_one_value_and_no_text() -> None:
    assert list(AnyKnownSpeaker) == [ANY_KNOWN_SPEAKER]
    assert not isinstance(ANY_KNOWN_SPEAKER, str)


@pytest.mark.parametrize("row", [OWN, DEFAULT, UNKNOWNS])
def test_a_row_reads_back_from_its_json(row: Row) -> None:
    assert Row.model_validate_json(row.model_dump_json()) == row


# --- a row (§2:5, §2:6) ------------------------------------------------------------


@pytest.mark.parametrize("subject", [OWNER_PERSON_ID, ANY_KNOWN_SPEAKER])
@pytest.mark.parametrize("threshold", [Sureness.WEAK, Sureness.NORMAL, Sureness.CONFIRMED])
def test_a_speakers_or_the_default_rows_threshold_is_one_of_three(
    subject: object, threshold: Sureness
) -> None:
    assert _row(subject, threshold).threshold is threshold


@pytest.mark.parametrize("subject", [OWNER_PERSON_ID, ANY_KNOWN_SPEAKER])
@pytest.mark.parametrize("threshold", [Sureness.NONE, Sureness.STRONG, None])
def test_no_other_threshold_is_held_where_one_is_owed(
    subject: object, threshold: Sureness | None
) -> None:
    with pytest.raises(ValidationError):
        _row(subject, threshold)


@pytest.mark.parametrize("threshold", list(Sureness))
def test_unknowns_row_holds_no_threshold(threshold: Sureness) -> None:
    with pytest.raises(ValidationError, match="threshold"):
        _row(UNKNOWN, threshold)


def test_a_row_stands_until_it_records_who_removed_it_and_when() -> None:
    assert OWN.standing
    removed = _row(OWNER_PERSON_ID, removed=True)
    assert not removed.standing
    with pytest.raises(ValidationError, match="who removed it and when"):
        Row.model_validate(OWN.model_dump() | {"removed_by": OWNER_PERSON_ID})
    with pytest.raises(ValidationError, match="who removed it and when"):
        Row.model_validate(OWN.model_dump() | {"removed_at": AT})


@pytest.mark.parametrize("field", ["made_by", "removed_by"])
@pytest.mark.parametrize("value", ["group:household", "owner", ""])
def test_whoever_makes_or_removes_a_row_is_a_person_or_an_entity(field: str, value: str) -> None:
    removal = {"removed_by": OWNER_PERSON_ID, "removed_at": AT}
    with pytest.raises(ValidationError):
        Row.model_validate(OWN.model_dump() | removal | {field: value})


def test_a_row_never_changes() -> None:
    with pytest.raises(ValidationError):
        OWN.threshold = Sureness.WEAK


# --- a table (§2:9) ----------------------------------------------------------------


def test_a_tables_rows_are_held_in_one_order() -> None:
    other = _row(SOMEONE, row_id="row:other")
    weather = _row(WEATHER, row_id="row:weather")

    table = KindTable(
        kind=EMAIL, rows=(UNKNOWNS, weather, DEFAULT, other, OWN), audience=Viewers.no_one()
    )

    assert table.rows == (weather, OWN, other, DEFAULT, UNKNOWNS)
    assert table == KindTable(
        kind=EMAIL, rows=(OWN, DEFAULT, UNKNOWNS, other, weather), audience=Viewers.no_one()
    )


@pytest.mark.parametrize(
    "rows",
    [
        (OWN, _row(OWNER_PERSON_ID, Sureness.WEAK, row_id="row:own-2")),
        (DEFAULT, _row(ANY_KNOWN_SPEAKER, Sureness.WEAK, row_id="row:default-2")),
        (UNKNOWNS, _row(UNKNOWN, None, row_id="row:unknown-2")),
    ],
    ids=["speaker", "default", "unknown"],
)
def test_a_table_holds_at_most_one_row_per_subject(rows: tuple[Row, ...]) -> None:
    with pytest.raises(ValidationError, match="at most one row"):
        KindTable(kind=EMAIL, rows=rows, audience=Viewers.no_one())


def test_no_two_rows_of_a_table_share_an_identifier() -> None:
    with pytest.raises(ValidationError, match="one identifier"):
        KindTable(kind=EMAIL, rows=(OWN, _row(SOMEONE, row_id=OWN.id)), audience=Viewers.no_one())


def test_a_table_holds_its_standing_rows_alone() -> None:
    with pytest.raises(ValidationError, match="standing rows"):
        KindTable(
            kind=EMAIL, rows=(_row(OWNER_PERSON_ID, removed=True),), audience=Viewers.no_one()
        )


def test_a_table_holds_its_own_kinds_rows_alone() -> None:
    other = CallKind(capability="send_email", name="other")
    with pytest.raises(ValidationError, match="that kind's rows alone"):
        KindTable(kind=other, rows=(OWN,), audience=Viewers.no_one())


@pytest.mark.parametrize("threshold", [Sureness.NORMAL, Sureness.CONFIRMED])
def test_a_default_row_above_weak_beside_unknowns_is_refused(threshold: Sureness) -> None:
    default = _row(ANY_KNOWN_SPEAKER, threshold, row_id="row:default")

    with pytest.raises(ValidationError, match="above weak"):
        KindTable(kind=EMAIL, rows=(default, UNKNOWNS), audience=Viewers.no_one())
    assert KindTable(kind=EMAIL, rows=(default,), audience=Viewers.no_one()).rows == (default,)


def test_a_table_may_hold_no_rows() -> None:
    assert KindTable(kind=EMAIL, rows=(), audience=Viewers.no_one()).rows == ()


# --- read_row (§2:10) --------------------------------------------------------------

FULL: Final = KindTable(kind=EMAIL, rows=(OWN, DEFAULT, UNKNOWNS), audience=Viewers.no_one())


@pytest.mark.parametrize(
    ("rows", "speaker", "read"),
    [
        ((OWN, DEFAULT, UNKNOWNS), OWNER_PERSON_ID, OWN),
        ((OWN, DEFAULT, UNKNOWNS), SOMEONE, DEFAULT),
        ((OWN, DEFAULT, UNKNOWNS), HUB_ENTITY_ID, DEFAULT),
        ((OWN, DEFAULT, UNKNOWNS), UNKNOWN, UNKNOWNS),
        ((OWN, UNKNOWNS), SOMEONE, UNKNOWNS),
        ((OWN, UNKNOWNS), WEATHER, UNKNOWNS),
        ((OWN,), SOMEONE, None),
        ((OWN, DEFAULT), UNKNOWN, None),
        ((OWN,), UNKNOWN, None),
        ((), OWNER_PERSON_ID, None),
    ],
)
def test_read_row_reads_own_then_default_then_unknowns(
    rows: tuple[Row, ...], speaker: str, read: Row | None
) -> None:
    assert read_row(KindTable(kind=EMAIL, rows=rows, audience=Viewers.no_one()), speaker) == read


def test_no_table_reads_no_row() -> None:
    assert read_row(None, OWNER_PERSON_ID) is None
    assert read_row(None, UNKNOWN) is None


def test_read_row_is_a_function_of_its_two_arguments_alone() -> None:
    rebuilt = KindTable.model_validate(FULL.model_dump())

    for speaker in (OWNER_PERSON_ID, SOMEONE, WEATHER, HUB_ENTITY_ID, UNKNOWN):
        assert read_row(FULL, speaker) == read_row(FULL, speaker) == read_row(rebuilt, speaker)


@pytest.mark.parametrize("speaker", ["group:household", "owner", ""])
def test_read_row_refuses_text_naming_no_speaker(speaker: str) -> None:
    with pytest.raises(ValueError):  # noqa: PT011 — the scheme's message is not this test's
        read_row(FULL, speaker)


@pytest.mark.parametrize("speaker", [ANY_KNOWN_SPEAKER, None, 7])
def test_read_row_refuses_what_is_no_speaker(speaker: object) -> None:
    with pytest.raises(TypeError):
        read_row(FULL, speaker)  # type: ignore[arg-type]  # the malformed argument under test


@pytest.mark.parametrize("table", [(), [OWN], "table"])
def test_read_row_refuses_what_is_no_table(table: object) -> None:
    with pytest.raises(TypeError, match="table"):
        read_row(table, OWNER_PERSON_ID)  # type: ignore[arg-type]  # the malformed argument under test


# --- a starting table (§3:3) -------------------------------------------------------


@pytest.mark.parametrize("threshold", [None, Sureness.WEAK, Sureness.NORMAL, Sureness.CONFIRMED])
@pytest.mark.parametrize("may", [False, True])
def test_a_starting_table_refuses_the_pair_a_table_refuses(
    threshold: Sureness | None, *, may: bool
) -> None:
    refused = may and threshold in {Sureness.NORMAL, Sureness.CONFIRMED}
    if refused:
        with pytest.raises(ValidationError, match="above weak"):
            StartingTable(
                kind=EMAIL, default_threshold=threshold, unknown_may=may, audience=Viewers.no_one()
            )
    else:
        start = StartingTable(
            kind=EMAIL, default_threshold=threshold, unknown_may=may, audience=Viewers.no_one()
        )
        assert (start.default_threshold, start.unknown_may) == (threshold, may)


@pytest.mark.parametrize("threshold", [Sureness.NONE, Sureness.STRONG])
def test_a_starting_threshold_is_one_of_three(threshold: Sureness) -> None:
    with pytest.raises(ValidationError):
        StartingTable(
            kind=EMAIL, default_threshold=threshold, unknown_may=False, audience=Viewers.no_one()
        )


# --- a row change (§3:8, §3:9) -----------------------------------------------------


def test_the_change_kinds_and_refusals_are_the_closed_sets_named() -> None:
    assert [one.value for one in RowChangeKind] == ["changed", "unchanged", "refused"]
    assert [one.value for one in RowRefusal] == [
        "kind_not_held",
        "not_a_rows_speaker",
        "no_such_row",
        "stricter_than_unknowns",
        "unknown_kind",
        "unknown_speaker",
        "unknown_viewer",  # ADR-0444 §3:3, the seventh
    ]


def test_a_change_names_its_refusal_exactly_when_refused() -> None:
    assert RowChange(kind=RowChangeKind.REFUSED, refusal=RowRefusal.NO_SUCH_ROW).refusal
    with pytest.raises(ValidationError, match="refusal"):
        RowChange(kind=RowChangeKind.REFUSED)
    with pytest.raises(ValidationError, match="refusal"):
        RowChange(kind=RowChangeKind.UNCHANGED, refusal=RowRefusal.NO_SUCH_ROW)


def test_a_change_carries_rows_exactly_when_it_changed_something() -> None:
    removed = _row(OWNER_PERSON_ID, removed=True)
    assert RowChange(kind=RowChangeKind.CHANGED, removed=(removed,)).removed == (removed,)
    assert RowChange(kind=RowChangeKind.CHANGED, made=(OWN,)).made == (OWN,)
    with pytest.raises(ValidationError, match="exactly when it changed"):
        RowChange(kind=RowChangeKind.CHANGED)
    with pytest.raises(ValidationError, match="exactly when it changed"):
        RowChange(kind=RowChangeKind.UNCHANGED, made=(OWN,))
    with pytest.raises(ValidationError, match="exactly when it changed"):
        RowChange(kind=RowChangeKind.REFUSED, refusal=RowRefusal.NO_SUCH_ROW, removed=(removed,))


def test_a_change_makes_standing_rows_and_removes_kept_ones() -> None:
    removed = _row(OWNER_PERSON_ID, removed=True)
    with pytest.raises(ValidationError, match="made stands"):
        RowChange(kind=RowChangeKind.CHANGED, made=(removed,))
    with pytest.raises(ValidationError, match="carries its removal"):
        RowChange(kind=RowChangeKind.CHANGED, removed=(OWN,))


# --- a kind's stated audience (ADR-0420 §3:1, §3:2; ADR-0444 §3:1, §3:2) ------------

NO_ONE: Final = Viewers.no_one()
HOUSEHOLD: Final = "group:household"


@pytest.mark.parametrize("model", [KindTable, StartingTable])
def test_a_table_and_a_starting_table_require_an_audience(
    model: type[KindTable | StartingTable],
) -> None:
    """ADR-0418 §10:5: each a ``Viewers``, required with no default."""
    assert model.model_fields["audience"].is_required()
    assert model.model_fields["audience"].annotation is Viewers
    with pytest.raises(ValidationError, match="audience"):
        KindTable(kind=EMAIL, rows=())  # type: ignore[call-arg]  # the missing field under test
    with pytest.raises(ValidationError, match="audience"):
        StartingTable(kind=EMAIL, default_threshold=None, unknown_may=False)  # type: ignore[call-arg]  # the missing field under test


@pytest.mark.parametrize(
    "audience",
    [NO_ONE, Viewers.anyone(), Viewers.named([HOUSEHOLD, SOMEONE, WEATHER])],
    ids=["no-one", "anyone", "named-with-a-group"],
)
def test_a_table_holds_its_audience_as_named(audience: Viewers) -> None:
    """ADR-0444 §4:3: a group is held as named, resolved by nothing here."""
    table = KindTable(kind=EMAIL, rows=(DEFAULT,), audience=audience)
    start = StartingTable(
        kind=EMAIL, default_threshold=Sureness.WEAK, unknown_may=False, audience=audience
    )
    assert table.audience == start.audience == audience
    assert KindTable.model_validate(table.model_dump()) == table


def test_two_tables_differ_by_their_audience() -> None:
    assert KindTable(kind=EMAIL, rows=(), audience=NO_ONE) != KindTable(
        kind=EMAIL, rows=(), audience=Viewers.anyone()
    )


def test_a_value_of_a_kinds_audience_holds_its_maker_and_instant_as_a_row_does() -> None:
    """ADR-0444 §3:2: the kind, the audience and its maker and instant (``made_by``,
    ``made_at``), a maker being a person or an entity and the instant aware."""
    value = KindAudience(
        kind=EMAIL, audience=Viewers.named([HOUSEHOLD]), made_by=OWNER_PERSON_ID, made_at=AT
    )
    assert (value.kind, value.audience, value.made_by, value.made_at) == (
        EMAIL,
        Viewers.named([HOUSEHOLD]),
        OWNER_PERSON_ID,
        AT,
    )
    with pytest.raises(ValidationError):
        KindAudience(kind=EMAIL, audience=NO_ONE, made_by=HOUSEHOLD, made_at=AT)
    with pytest.raises(ValidationError):
        KindAudience(kind=EMAIL, audience=NO_ONE, made_by="owner", made_at=AT)
    with pytest.raises(ValidationError):
        KindAudience(
            kind=EMAIL,
            audience=NO_ONE,
            made_by=OWNER_PERSON_ID,
            made_at=datetime(2026, 12, 6, 9, 0),  # noqa: DTZ001  # the naive instant under test
        )


# The validator's three cases (ADR-0444 §3:1): "a change carries rows made or removed, or an
# audience, exactly when it changed something".


def test_a_change_that_changed_an_audience_carries_it_and_no_row() -> None:
    change = RowChange(kind=RowChangeKind.CHANGED, audience=NO_ONE)
    assert (change.audience, change.made, change.removed, change.refusal) == (NO_ONE, (), (), None)
    removed = _row(OWNER_PERSON_ID, removed=True)
    with pytest.raises(ValidationError, match="made and removed no row"):
        RowChange(kind=RowChangeKind.CHANGED, made=(OWN,), audience=NO_ONE)
    with pytest.raises(ValidationError, match="made and removed no row"):
        RowChange(kind=RowChangeKind.CHANGED, removed=(removed,), audience=Viewers.anyone())


@pytest.mark.parametrize(
    ("kind", "refusal"),
    [(RowChangeKind.UNCHANGED, None), (RowChangeKind.REFUSED, RowRefusal.KIND_NOT_HELD)],
)
def test_a_change_that_changed_nothing_carries_no_audience(
    kind: RowChangeKind, refusal: RowRefusal | None
) -> None:
    with pytest.raises(ValidationError, match="or an audience, exactly when it changed"):
        RowChange(kind=kind, refusal=refusal, audience=Viewers.anyone())


def test_a_change_with_neither_rows_nor_an_audience_changed_nothing() -> None:
    with pytest.raises(ValidationError, match="or an audience, exactly when it changed"):
        RowChange(kind=RowChangeKind.CHANGED, audience=None)


def test_a_change_with_no_audience_leaves_it_out_of_its_dump() -> None:
    """A row member's answer is dumped, and crosses the wire, as it was before the field."""
    assert "audience" not in RowChange(kind=RowChangeKind.CHANGED, made=(OWN,)).model_dump()
    assert RowChange(kind=RowChangeKind.CHANGED, audience=NO_ONE).model_dump()["audience"] == {
        "kind": "named",
        "names": (),
    }
