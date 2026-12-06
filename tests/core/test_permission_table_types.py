"""ADR-0418 §2 and §3's values: a kind, a row, a table, ``read_row`` and a row change.

Each law §2 and §3 state for a value is checked here as the value holds it, by
construction or by validation: a kind equal exactly where its capability and name are
(§2:1); the catch-all's name (§2:2); whom a row is for, never a group or the hub (§2:3,
§2:4); a row's identifier, threshold and removal (§2:5, §2:6); a table's rows, at most one
per subject, in one order, never a default row above ``weak`` beside Unknown's (§2:9);
``read_row``'s order (§2:10); a starting table's pair (§3:3); and a row change's shape and
its closed sets (§3:8, §3:9). §2:10's and §2:11's laws are checked again, through each
store, by the conformance suite (§3:11).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    CATCH_ALL_KIND,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    AnyKnownSpeaker,
    CallKind,
    KindTable,
    Row,
    RowChange,
    RowChangeKind,
    RowRefusal,
    StartingTable,
    Sureness,
    read_row,
)

AT: Final = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)
EMAIL: Final = CallKind(capability="send_email", name=CATCH_ALL_KIND)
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


def test_every_capabilitys_catch_all_is_named_any() -> None:
    assert CATCH_ALL_KIND == "any"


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

    table = KindTable(kind=EMAIL, rows=(UNKNOWNS, weather, DEFAULT, other, OWN))

    assert table.rows == (weather, OWN, other, DEFAULT, UNKNOWNS)
    assert table == KindTable(kind=EMAIL, rows=(OWN, DEFAULT, UNKNOWNS, other, weather))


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
        KindTable(kind=EMAIL, rows=rows)


def test_no_two_rows_of_a_table_share_an_identifier() -> None:
    with pytest.raises(ValidationError, match="one identifier"):
        KindTable(kind=EMAIL, rows=(OWN, _row(SOMEONE, row_id=OWN.id)))


def test_a_table_holds_its_standing_rows_alone() -> None:
    with pytest.raises(ValidationError, match="standing rows"):
        KindTable(kind=EMAIL, rows=(_row(OWNER_PERSON_ID, removed=True),))


def test_a_table_holds_its_own_kinds_rows_alone() -> None:
    other = CallKind(capability="send_email", name="other")
    with pytest.raises(ValidationError, match="that kind's rows alone"):
        KindTable(kind=other, rows=(OWN,))


@pytest.mark.parametrize("threshold", [Sureness.NORMAL, Sureness.CONFIRMED])
def test_a_default_row_above_weak_beside_unknowns_is_refused(threshold: Sureness) -> None:
    default = _row(ANY_KNOWN_SPEAKER, threshold, row_id="row:default")

    with pytest.raises(ValidationError, match="above weak"):
        KindTable(kind=EMAIL, rows=(default, UNKNOWNS))
    assert KindTable(kind=EMAIL, rows=(default,)).rows == (default,)


def test_a_table_may_hold_no_rows() -> None:
    assert KindTable(kind=EMAIL, rows=()).rows == ()


# --- read_row (§2:10) --------------------------------------------------------------

FULL: Final = KindTable(kind=EMAIL, rows=(OWN, DEFAULT, UNKNOWNS))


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
    assert read_row(KindTable(kind=EMAIL, rows=rows), speaker) == read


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
            StartingTable(kind=EMAIL, default_threshold=threshold, unknown_may=may)
    else:
        start = StartingTable(kind=EMAIL, default_threshold=threshold, unknown_may=may)
        assert (start.default_threshold, start.unknown_may) == (threshold, may)


@pytest.mark.parametrize("threshold", [Sureness.NONE, Sureness.STRONG])
def test_a_starting_threshold_is_one_of_three(threshold: Sureness) -> None:
    with pytest.raises(ValidationError):
        StartingTable(kind=EMAIL, default_threshold=threshold, unknown_may=False)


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
