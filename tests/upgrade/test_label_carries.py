"""The upgrade check's label carries: a step rewritten in place before its label deployed.

ADR-0409 §5's step was rewritten on ``main`` at the labels it already held (§6:1), so a
base written before it left the memory, conversation and person-model files below the
step's labels and the head stepped them. The memory store's and the conversation store's
steps left the tree with their older steps, and their carries with them (ADR-0428 §3,
ADR-0431 §5:2): a file of either below its format step's label is dropped whole, and
the check opens each at its own label. The person model's carry stays, exercised on
records directly. These cases pin that the carry stands as narrow as its step, that a
label that cannot be read fails closed, and that the reads of labels change nothing.
"""

from __future__ import annotations

import contextlib
import sqlite3
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import upgrade_check
import upgrade_stores
from upgrade_check import label_notes, read, stored_labels, write
from upgrade_stores import STORES, LabelCarry, Records, Store

from ai_assistant.memory._episode_format import MEMORY_RECORD_FORMAT

if TYPE_CHECKING:
    from upgrade_stores import Json

#: The labels a base below the person model's step leaves: the memory and conversation
#: stores at their own, which no step moves (ADR-0428 §3, ADR-0431 §5); the person
#: model's is this build's own: ADR-0417's format step (§8:2) writes label 5, whose tables
#: no earlier step reads, so its file is never lowered below ADR-0409's step; its label
#: carry is exercised on records directly (``test_the_person_model_s_carry_...``).
_BEFORE: dict[str, int] = {
    "memory": MEMORY_RECORD_FORMAT,
    "conversations": 20,
    "person_model": 5,
}

#: The labels this build writes: the memory store's own, past its format step (35,
#: ADR-0431 §5:1), and the others as above.
_AT: dict[str, int] = {**_BEFORE, "memory": MEMORY_RECORD_FORMAT}


def test_the_check_says_which_label_carries_it_applied() -> None:
    assert label_notes(STORES, _BEFORE)[-1] == "label carries applied: none"
    assert label_notes(STORES, {**_BEFORE, "person_model": 3})[-1] == (
        "label carries applied: person_model to 4"
    )
    notes = label_notes(STORES, _AT)
    assert notes[-1] == "label carries applied: none"
    assert "person_model: the base left label 5, at or above 4" in notes[0]


@pytest.fixture(scope="module")
def fresh(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A data directory this build wrote, every file at this build's own label."""
    directory = tmp_path_factory.mktemp("fresh") / "data"
    assert write(directory, directory.parent / "snapshot.json") == []
    return directory


def test_each_steps_label_is_one_the_head_writes_or_steps_past(fresh: Path) -> None:
    """A fresh file is at the head's own label; the step's is never above it."""
    labels = stored_labels(fresh, STORES)
    for store in STORES:
        for carry in store.label_carries:
            held = labels[store.name]
            assert isinstance(held, int)
            assert carry.step <= held, store.name
    # ADR-0428 §3, ADR-0431 §5:2: the conversation store's and the memory store's steps
    # left the tree, and their carries with them; each file is at its own label.
    assert labels == {**labels, **_AT}
    assert {s.name: c.step for s in STORES for c in s.label_carries} == {"person_model": 4}


def _labelled(tmp_path: Path, file: str, build: str) -> Path:
    directory = tmp_path / "data"
    directory.mkdir()
    with contextlib.closing(sqlite3.connect(directory / file)) as conn:
        conn.executescript(build)
    return directory


@pytest.mark.parametrize(
    ("store", "file", "build"),
    [
        ("memory", "memory.db", "CREATE TABLE other(x)"),
        ("memory", "memory.db", "CREATE TABLE episode_record_format(version INTEGER)"),
        (
            "memory",
            "memory.db",
            "CREATE TABLE episode_record_format(version INTEGER);"
            "INSERT INTO episode_record_format VALUES (32), (33)",
        ),
        (
            "conversations",
            "conversations.db",
            "CREATE TABLE episode_record_format(version);"
            "INSERT INTO episode_record_format VALUES ('18')",
        ),
        ("person_model", "person_model.db", "CREATE TABLE t(x)"),
    ],
)
def test_a_file_whose_label_cannot_be_read_gives_no_label(
    tmp_path: Path, store: str, file: str, build: str
) -> None:
    """No table, no row, two rows, a label not an integer, a ``user_version`` of 0."""
    directory = _labelled(tmp_path, file, build)
    held = stored_labels(directory, [one for one in STORES if one.name == store])
    assert isinstance(held[store], str), held


def test_a_missing_or_unreadable_file_gives_no_label(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "conversations.db").write_bytes(b"not a database at all, at all")
    held = stored_labels(tmp_path / "data", STORES)
    assert set(held) == set(_AT)
    assert all(isinstance(value, str) for value in held.values()), held
    # Read from a copy: nothing was created beside the files the directory held.
    assert sorted(path.name for path in (tmp_path / "data").iterdir()) == ["conversations.db"]


def test_a_directory_whose_label_cannot_be_read_fails_the_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End to end: ``read`` reports the store it could not place, never a silent pass."""
    directory, snapshot = tmp_path / "data", tmp_path / "snapshot.json"
    assert write(directory, snapshot) == []

    def unreadable(_: Path) -> int:
        msg = "no label here"
        raise ValueError(msg)

    patched = tuple(
        Store(
            store.name,
            store.files,
            store.write,
            store.read,
            shape=store.shape,
            carries=store.carries,
            label=unreadable if store.name == "person_model" else store.label,
            label_carries=store.label_carries,
        )
        for store in STORES
    )
    monkeypatch.setattr(upgrade_stores, "STORES", patched)
    problems = read(directory, snapshot)
    assert problems == [
        "person_model: the check cannot read the label the base left in its file "
        "(ValueError: no label here), so it cannot tell whether the head's step runs over "
        "it, and does not compare past it"
    ]


async def _write_nothing(*_: object) -> None:
    return None


async def _read_nothing(_: Path) -> Records:
    return {}


def test_a_store_with_label_carries_must_read_its_label() -> None:
    carry = LabelCarry(2, lambda records: records, "nothing")
    with pytest.raises(ValueError, match="needs the store's label read"):
        Store("things", ("things.db",), _write_nothing, _read_nothing, label_carries=(carry,))


# --- the carries are as narrow as the step: what they do not restate is refused -----------


#: A change and a profile as a base below ADR-0409's step read them back: the owner's say.
_OWNERS_SAY_READ: Final[Json] = {"people": ["person:owner"], "stranger": False}
_A_CHANGE_READ: Final[dict[str, Json]] = {
    "person_id": "person:owner",
    "field": "name",
    "say": _OWNERS_SAY_READ,
    "level": "weak",
}
_A_PROFILE_READ: Final[dict[str, Json]] = {
    "name": "Robin",
    "address": None,
    "assistant_name": None,
    "time_zone": None,
    "language": None,
    "placement": {},
    "say": _OWNERS_SAY_READ,
    "level": "weak",
}


@pytest.mark.parametrize(
    ("records", "said"),
    [
        (
            {"export/changes": [{**_A_CHANGE_READ, "person_id": "person:sam"}]},
            "it is not the owner's",
        ),
        (
            {
                "export/profiles": [
                    ["person:owner", {**_A_PROFILE_READ, "name": None}],
                ]
            },
            "no field of it holds a value",
        ),
    ],
    ids=["another-persons-change", "a-profile-holding-no-field"],
)
def test_the_person_model_s_carry_refuses_what_it_does_not_restate(
    records: Records, said: str
) -> None:
    """ADR-0409 §5's carry, on records as a base below its step read them back: what is
    not the owner's, and a profile no field of which holds a value, are refused."""
    (person_model,) = [store for store in STORES if store.name == "person_model"]
    (carry,) = person_model.label_carries
    with pytest.raises(ValueError, match=said):
        carry.carry(records)
    assert carry.carry({"export/changes": [_A_CHANGE_READ]})["export/changes"] == [
        {**_A_CHANGE_READ, "level": "normal"}
    ]


def test_the_reads_of_labels_leave_the_directory_as_they_found_it(fresh: Path) -> None:
    before = {path.name: path.read_bytes() for path in fresh.iterdir()}
    stored_labels(fresh, STORES)
    assert {path.name: path.read_bytes() for path in fresh.iterdir()} == before


def test_the_docstring_says_when_a_label_carry_is_owed() -> None:
    assert "owes a label carry" in (upgrade_stores.__doc__ or "")
    assert "label carr" in (upgrade_check.__doc__ or "")
