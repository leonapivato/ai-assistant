"""The upgrade check's label carries: a step rewritten in place before its label deployed.

ADR-0409 §5's step was rewritten on ``main`` at the labels it already held (§6:1), so a
base written before it (the live build) leaves the memory, conversation and person-model
files below the step's labels and the head steps them, while a base written after it
leaves them at the labels and the head does not. These cases run this build's writer,
lower the three files' labels to the ones before the step, and let this build's own step
run over them, so the step under test is the real one. They pin that the check is no
weaker for the carries: a difference that is not the step's still fails, a level read
back otherwise fails as before where the step does not run, a label that cannot be read
fails closed, and a record the carries do not restate is refused rather than passed.
"""

from __future__ import annotations

import asyncio
import contextlib
import copy
import json
import sqlite3
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import upgrade_check
import upgrade_stores
from upgrade_check import compare, label_notes, read, read_back, stored_labels, write
from upgrade_stores import STORES, LabelCarry, Records, Store, to_json

from ai_assistant.core.types import OWNER_PERSON_ID, Say
from ai_assistant.memory._episode_format import MEMORY_RECORD_FORMAT

if TYPE_CHECKING:
    from upgrade_stores import Json

#: The labels the live build ``65820ac1b`` leaves: each the one below ADR-0409's step.
#: The person model's is this build's own: ADR-0417's format step (§8:2) writes label 5,
#: whose tables no earlier step reads, so its file is never lowered below ADR-0409's step;
#: its label carry is exercised on records directly (``test_the_person_model_s_carry_...``).
_BEFORE: dict[str, int] = {"memory": 32, "conversations": 18, "person_model": 5}

#: The labels the step writes (ADR-0409 §6:1), which a base after the step leaves.
_AT: dict[str, int] = {"memory": 33, "conversations": 19, "person_model": 5}

#: How each lowered label is written into a copy of a file, as the build before wrote it.
_LOWER: dict[str, tuple[str, str]] = {
    "memory": ("memory.db", "UPDATE episode_record_format SET version = {}"),
    "conversations": ("conversations.db", "UPDATE episode_record_format SET version = {}"),
}

#: What every finding of the step's own change says, where no carry applies.
_THE_STEPS = 'the base read "lowers_nothing", the head reads "normal"'


def _set_label(directory: Path, store: str, label: int) -> None:
    file, statement = _LOWER[store]
    with contextlib.closing(sqlite3.connect(directory / file)) as conn:
        conn.execute(statement.format(label))
        conn.commit()


@pytest.fixture(scope="module")
def stepped(
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[dict[str, Json], dict[str, Records]]:
    """This build's snapshot, and what it reads back once its own step ran over the files.

    The writer writes at the step's labels; each is lowered to the one before, as the
    live build leaves it, and this build opens the directory, which runs the step.
    """
    root = tmp_path_factory.mktemp("label-carries")
    directory, snapshot_path = root / "data", root / "snapshot.json"
    assert write(directory, snapshot_path) == []
    for store, label in _BEFORE.items():
        if store in _LOWER:
            _set_label(directory, store, label)
    assert stored_labels(directory, STORES) == _BEFORE
    assert read(directory, snapshot_path) == []
    # The directory is now past the step's labels, stepped by this build, the memory store
    # carried on by the label alone to its own (ADR-0418 §10:2's step).
    assert stored_labels(directory, STORES) == {**_AT, "memory": MEMORY_RECORD_FORMAT}
    records, problems = asyncio.run(read_back(directory, STORES))
    assert problems == []
    snapshot = json.loads(snapshot_path.read_text())
    assert isinstance(snapshot, dict)
    return snapshot, records


def _section(snapshot: dict[str, Json], store: str) -> dict[str, Any]:
    stores = snapshot["stores"]
    assert isinstance(stores, dict)
    section = stores[store]
    assert isinstance(section, dict)
    records = section["records"]
    assert isinstance(records, dict)
    return records


def _the_assistants_message(records: dict[str, Any]) -> str:
    (key,) = [
        key
        for key, value in records.items()
        if key.startswith("message/") and value["author"] == "assistant"
    ]
    return key


# --- the step's own change passes, where the step runs ------------------------------------


def test_the_step_runs_and_its_carries_pass_it(
    stepped: tuple[dict[str, Json], dict[str, Records]],
) -> None:
    """Below the step's labels, the head's read-back is the base's carried by the step."""
    snapshot, head = stepped
    assert compare(snapshot, head, STORES, _BEFORE) == []


def test_at_the_steps_labels_the_steps_change_fails_as_before(
    stepped: tuple[dict[str, Json], dict[str, Records]],
) -> None:
    """At the step's labels no carry applies, and a level read back otherwise fails.

    These are ten of the thirteen findings ``run --base 65820ac1b`` gave before the
    carries: seven memory records and the assistant's message three times. The three
    person-model lists are gone with the format step, which this build's writer writes past.
    """
    snapshot, head = stepped
    problems = compare(snapshot, head, STORES, _AT)
    assert len(problems) == 10, problems
    assert all(problem.endswith(_THE_STEPS) for problem in problems), problems
    by_store = sorted(problem.split(" ", 1)[0] for problem in problems)
    assert by_store == ["conversations"] * 3 + ["memory"] * 7


def test_the_check_says_which_label_carries_it_applied() -> None:
    assert label_notes(STORES, _BEFORE)[-1] == (
        "label carries applied: memory to 33, conversations to 19"
    )
    assert label_notes(STORES, {**_BEFORE, "person_model": 3})[-1] == (
        "label carries applied: memory to 33, conversations to 19, person_model to 4"
    )
    notes = label_notes(STORES, _AT)
    assert notes[-1] == "label carries applied: none"
    assert "person_model: the base left label 5, at or above 4" in notes[2]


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
    assert {store.name for store in STORES if store.label_carries} == set(_AT)
    assert {s.name: c.step for s in STORES for c in s.label_carries} == {**_AT, "person_model": 4}


# --- below the step's labels, what is not the step's still fails ---------------------------


def _differs_below(snapshot: dict[str, Json], head: dict[str, Records]) -> list[str]:
    return compare(snapshot, head, STORES, _BEFORE)


def test_a_level_the_head_reads_as_other_than_normal_fails(
    stepped: tuple[dict[str, Json], dict[str, Records]],
) -> None:
    snapshot, head = stepped
    for level in ("lowers_nothing", "strong", "none"):
        changed = copy.deepcopy(head)
        record = changed["memory"]["record/mem-said"]
        assert isinstance(record, dict)
        record["level"] = level
        assert _differs_below(snapshot, changed) == [
            f'memory record/mem-said: /level: the base read "normal", the head reads "{level}"'
        ]


def test_a_say_the_head_changes_fails(
    stepped: tuple[dict[str, Json], dict[str, Records]],
) -> None:
    snapshot, head = stepped
    changed = copy.deepcopy(head)
    key = _the_assistants_message(changed["conversations"])
    message = changed["conversations"][key]
    assert isinstance(message, dict)
    message["say"] = to_json(Say.a_stranger())
    problems = _differs_below(snapshot, changed)
    assert len(problems) == 1
    assert problems[0].startswith(f"conversations {key}: /say/")


def test_a_record_the_head_loses_fails(
    stepped: tuple[dict[str, Json], dict[str, Records]],
) -> None:
    snapshot, head = stepped
    changed = copy.deepcopy(head)
    del changed["memory"]["record/mem-pinned"]
    assert _differs_below(snapshot, changed) == [
        "memory record/mem-pinned: the base wrote it and the head reads back none"
    ]


def test_a_field_other_than_a_level_the_head_changes_fails(
    stepped: tuple[dict[str, Json], dict[str, Records]],
) -> None:
    snapshot, head = stepped
    changed = copy.deepcopy(head)
    suggestions = changed["person_model"]["export/suggestions"]
    assert isinstance(suggestions, list)
    first = suggestions[0]
    assert isinstance(first, dict)
    first["state"] = "accepted"
    assert _differs_below(snapshot, changed) == [
        'person_model export/suggestions: [0]/state: the base read "pending", '
        'the head reads "accepted"'
    ]


# --- a label that cannot be read fails closed -------------------------------------------


@pytest.mark.parametrize("label", [None, "ValueError: memory.db holds no label"])
def test_a_label_not_read_fails_closed(
    stepped: tuple[dict[str, Json], dict[str, Records]], label: str | None
) -> None:
    """Whether the step runs is unknown, so the store is not compared past it."""
    snapshot, head = stepped
    labels: dict[str, int | str] = {**_BEFORE}
    if label is None:
        del labels["memory"]
    else:
        labels["memory"] = label
    problems = compare(snapshot, head, STORES, labels)
    assert len(problems) == 1, problems
    assert problems[0].startswith("memory: the check cannot read the label the base left")
    assert "does not compare past it" in problems[0]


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


def _memory_joined(records: dict[str, Any]) -> list[dict[str, Any]]:
    joined = records["record/mem-episode-joined"]["processing_record"]["joined"]
    assert isinstance(joined, list)
    return joined


def _forwarded(snapshot: dict[str, Json]) -> None:
    _memory_joined(_section(snapshot, "memory"))[1]["messages"][0]["forwarded_from"] = "Sam"


def _an_unknown_party(snapshot: dict[str, Json]) -> None:
    message = _memory_joined(_section(snapshot, "memory"))[1]["messages"][0]
    message["party"] = {**message["party"], "identifier": "telegram:999", "kind": "unknown"}


def _a_sources_report(snapshot: dict[str, Json]) -> None:
    trigger = _section(snapshot, "memory")["record/mem-episode-taken-over"]["processing_record"][
        "trigger"
    ]
    trigger["channel"] = {**trigger["channel"], "channel_type": "informational_event"}


def _a_sender_at_none(snapshot: dict[str, Json]) -> None:
    trigger = _section(snapshot, "memory")["record/mem-episode-activation"]["processing_record"][
        "trigger"
    ]
    trigger["senders"][0]["level"] = "none"


def _a_relayed_input(snapshot: dict[str, Json]) -> None:
    _memory_joined(_section(snapshot, "memory"))[0]["relayed"] = True


def _a_relayed_understanding(snapshot: dict[str, Json]) -> None:
    episode = _section(snapshot, "memory")["record/mem-episode-joined"]
    episode["processing_record"]["understanding"][0]["relayed"] = True


def _a_message_at_none(snapshot: dict[str, Json]) -> None:
    _memory_joined(_section(snapshot, "memory"))[0]["messages"][0]["level"] = "none"


def _a_strangers_say(snapshot: dict[str, Json]) -> None:
    _section(snapshot, "memory")["record/mem-said"]["say"] = to_json(Say.a_stranger())


def _a_users_message_at_none(snapshot: dict[str, Json]) -> None:
    records = _section(snapshot, "conversations")
    (key,) = [
        key
        for key, value in records.items()
        if key.startswith("message/") and value["author"] == "user" and value["position"] == 1
    ]
    records[key]["level"] = "none"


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


@pytest.mark.parametrize(
    ("change", "store", "said"),
    [
        (_forwarded, "memory", "it is a forward"),
        (_an_unknown_party, "memory", "its party is"),
        (_a_sources_report, "memory", "it is a source's report"),
        (_a_sender_at_none, "memory", "a sender of it is recorded at none"),
        (_a_relayed_input, "memory", "it is marked relayed"),
        (_a_relayed_understanding, "memory", "an understanding version marks its trigger"),
        (_a_message_at_none, "memory", 'it holds the level "none"'),
        (_a_strangers_say, "memory", "it holds the say"),
        (_a_users_message_at_none, "conversations", 'it holds the level "none"'),
    ],
)
def test_a_record_the_carry_does_not_restate_is_refused(
    stepped: tuple[dict[str, Json], dict[str, Records]],
    change: Any,
    store: str,
    said: str,
) -> None:
    """ADR-0409 §5:2's words no person was established for, and what is not the owner's.

    The writer writes none of them; a base that did gets a finding, never a pass by a
    blanket "every level normal".
    """
    snapshot, head = stepped
    changed = copy.deepcopy(snapshot)
    change(changed)
    problems = compare(changed, head, STORES, _BEFORE)
    assert len(problems) == 1, problems
    assert problems[0].startswith(f"{store} "), problems
    assert said in problems[0], problems
    assert "does not say what the head's step makes of this one" in problems[0]


def test_a_record_with_no_voices_is_left_as_the_base_read_it() -> None:
    """One before ADR-0395 holds no say and no level; the head may read back more."""
    owners = to_json(Say(people=(OWNER_PERSON_ID,)))
    records: Records = {
        "record/old": {"id": "old", "processing_record": None},
        "record/said": {"id": "said", "say": owners, "level": "lowers_nothing"},
    }
    (memory,) = [store for store in STORES if store.name == "memory"]
    (carry,) = memory.label_carries
    assert carry.carry(records) == {
        "record/old": {"id": "old", "processing_record": None},
        "record/said": {"id": "said", "say": owners, "level": "normal"},
    }


def _without_voices(value: Any) -> Any:
    """``value`` as a base before ADR-0395 and ADR-0351 read it: no say, level or party."""
    if isinstance(value, dict):
        return {
            key: _without_voices(one)
            for key, one in value.items()
            if key not in {"say", "level", "party"}
        }
    if isinstance(value, list):
        return [_without_voices(one) for one in value]
    return value


def test_an_episode_from_before_voices_and_parties_is_left_as_the_base_read_it(
    stepped: tuple[dict[str, Json], dict[str, Records]],
) -> None:
    """A joined Telegram message with no party and no voices, its input and its episode.

    The head's upgrades give each a party, a say and a level, which it may read back
    beyond what the base read; none is a mark the carry refuses, a relay mark included,
    since a text with no voices has none for the step to give anyone's beside.
    """
    snapshot, _ = stepped
    episode = _without_voices(_section(snapshot, "memory")["record/mem-episode-joined"])
    episode["processing_record"]["understanding"] = [{"relayed": True}]
    (channel,) = [
        one["channel"]["channel_type"]
        for one in episode["processing_record"]["joined"]
        if one["channel"]["channel_type"] not in {"conversation", "approvals"}
    ]
    assert channel == "telegram"
    records: Records = {"record/mem-episode-joined": episode}
    (memory,) = [store for store in STORES if store.name == "memory"]
    (carry,) = memory.label_carries
    assert carry.carry(records) == records
    profile = _without_voices(_section(snapshot, "person_model")["export/profiles"])
    (person_model,) = [store for store in STORES if store.name == "person_model"]
    (carry,) = person_model.label_carries
    assert carry.carry({"export/profiles": profile}) == {"export/profiles": profile}


def test_the_reads_of_labels_leave_the_directory_as_they_found_it(fresh: Path) -> None:
    before = {path.name: path.read_bytes() for path in fresh.iterdir()}
    stored_labels(fresh, STORES)
    assert {path.name: path.read_bytes() for path in fresh.iterdir()} == before


def test_the_docstring_says_when_a_label_carry_is_owed() -> None:
    assert "owes a label carry" in (upgrade_stores.__doc__ or "")
    assert "label carr" in (upgrade_check.__doc__ or "")
