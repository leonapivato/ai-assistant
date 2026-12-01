"""ADR-0401 §2's reading of a memory-store record's level, limb by limb.

Each case starts from a record the previous release read back from
``tests/memory/legacy/memory-before-adr-0401.json`` and changes the one thing its limb
reads: an episode is below sure only by its own inputs, its trigger and each joined input,
taking the lowest of weak where one is outside by its parties read with its relay mark,
and each level recorded on them (§2:3); an approval's outcome or a task's occurrence that
starts it does not lower it, and one with no processing record is weak only where its
provenance's source is external (§2:4); a memory is sure whatever it rests on (§2:5).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    ActivationUnderstanding,
    EpisodicMemory,
    LevelField,
    Memory,
    MemorySource,
    Sureness,
    UnderstandingProducer,
)
from ai_assistant.memory._sure_upgrade import SureCounts, episode_level, json_level, record_level

_READ_BACK: Final = Path(__file__).parent / "legacy" / "memory-before-adr-0401.json"

_APPROVALS: Final = {"kind": "channel", "channel_type": "approvals", "instance_id": "approvals"}
_SCHEDULE: Final = {"kind": "channel", "channel_type": "task_scheduler", "instance_id": "schedule"}


def _previous() -> dict[str, Any]:
    held: dict[str, Any] = json.loads(_READ_BACK.read_text())
    return held


def _episode(record_id: str, **processing: Any) -> EpisodicMemory:
    """The episode the previous release read back, its processing record's ``processing``
    members replaced."""
    held = _previous()[record_id]
    held["processing_record"] = {**held["processing_record"], **processing}
    return EpisodicMemory.model_validate(held)


def _trigger(record_id: str, **members: Any) -> dict[str, Any]:
    """The trigger the previous release read back, ``members`` replaced; a ``level`` given is
    written on each of its messages too, as an input's is theirs (ADR-0395 §3:3)."""
    trigger: dict[str, Any] = _previous()[record_id]["processing_record"]["trigger"]
    held = {**trigger, **members}
    if "level" in members:
        held["messages"] = [{**one, "level": members["level"]} for one in held["messages"]]
    return held


def _relayed() -> ActivationUnderstanding:
    return ActivationUnderstanding(
        version=1,
        recorded_at=datetime(2026, 11, 30, 11, 0, tzinfo=UTC),
        producer=UnderstandingProducer.INTERPRETATION,
        meaning="Pass on what the plumber said.",
        relayed=True,
    )


def test_the_owners_own_input_lowering_nothing_is_sure() -> None:
    assert episode_level(_episode("activation:own")) is LOWERS_NOTHING


def test_an_episodes_own_level_as_stored_is_not_read() -> None:
    """§2:1: the level is read again, never kept: weak stored on the owner's own is sure."""
    held = _episode("activation:own").model_copy(update={"level": Sureness.WEAK})
    assert episode_level(held) is LOWERS_NOTHING


def test_the_owners_own_input_relayed_is_weak() -> None:
    """§2:3, ADR-0351 §5:7: the trigger's parties read with its relay mark."""
    held = _episode(
        "activation:own",
        understanding=[_relayed().model_dump(mode="json")],
        understanding_omitted=None,
    )
    assert episode_level(held) is Sureness.WEAK


def test_a_joined_input_of_the_owners_relayed_is_weak() -> None:
    """§2:3: each joined input's parties read with its own relay mark."""
    joined = _previous()["activation:joined"]["processing_record"]["joined"][0]
    owner = _trigger("activation:own")["messages"][0]
    mine = {**joined, "messages": [owner], "level": "lowers_nothing", "relayed": True}
    assert episode_level(_episode("activation:own", joined=[mine])) is Sureness.WEAK
    unmarked = {**mine, "relayed": False}
    assert episode_level(_episode("activation:own", joined=[unmarked])) is LOWERS_NOTHING


@pytest.mark.parametrize(
    ("level", "expected"),
    [
        ("lowers_nothing", Sureness.WEAK),
        ("weak", Sureness.WEAK),
        ("none", Sureness.NONE),
    ],
)
def test_an_outsiders_input_is_weak_or_lower(level: str, expected: LevelField) -> None:
    """§2:3: the lowest of weak, as it is outside by its parties, and its recorded level."""
    trigger = _trigger("activation:stranger", level=level)
    assert episode_level(_episode("activation:stranger", trigger=trigger)) is expected


@pytest.mark.parametrize(
    ("level", "expected"),
    [
        ("strong", Sureness.STRONG),
        ("normal", Sureness.NORMAL),
        ("weak", Sureness.WEAK),
        ("none", Sureness.NONE),
    ],
)
def test_the_owners_input_takes_its_recorded_level(level: str, expected: LevelField) -> None:
    """§2:3: each level recorded on its own inputs, the owner's among them."""
    trigger = _trigger("activation:own", level=level)
    assert episode_level(_episode("activation:own", trigger=trigger)) is expected


@pytest.mark.parametrize("channel", [_APPROVALS, _SCHEDULE], ids=["approval", "task"])
@pytest.mark.parametrize("level", ["none", "weak", "lowers_nothing"])
def test_an_approval_or_a_task_starting_it_does_not_lower_it(
    channel: dict[str, str], level: str
) -> None:
    """§2:4: whatever is recorded on an approval's outcome or a task's occurrence, and
    whatever its parties, it does not lower the episode it starts."""
    unknown: list[object] | None = None
    for parties in ([], unknown):
        trigger = _trigger(
            "activation:approval", target=channel, channel=channel, level=level, parties=parties
        )
        assert episode_level(_episode("activation:approval", trigger=trigger)) is LOWERS_NOTHING


def test_an_approval_starting_it_leaves_its_joined_inputs_to_lower_it() -> None:
    """§2:3, §2:4: only the input that starts it passes; a joined outsider still lowers."""
    joined = _previous()["activation:joined"]["processing_record"]["joined"]
    assert episode_level(_episode("activation:approval", joined=joined)) is Sureness.WEAK


def test_a_joined_input_whose_partys_unknown_is_weak() -> None:
    """ADR-0351 §2:6: a joined input with a message of no known party is outside."""
    joined = _previous()["activation:joined"]["processing_record"]["joined"][0]
    message = {**joined["messages"][0], "party": None, "level": "lowers_nothing"}
    unknown = {**joined, "messages": [message], "level": "lowers_nothing"}
    assert episode_level(_episode("activation:own", joined=[unknown])) is Sureness.WEAK


def test_a_joined_approval_with_no_parties_lowers_only_by_its_level() -> None:
    """ADR-0361 §3:6: an approval's joined input carries no one's words."""
    joined = _previous()["activation:joined"]["processing_record"]["joined"][0]
    message = {**joined["messages"][0], "level": "lowers_nothing"}
    approval = {
        **joined,
        "channel": _APPROVALS,
        "messages": [message],
        "level": "lowers_nothing",
    }
    assert episode_level(_episode("activation:own", joined=[approval])) is LOWERS_NOTHING


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (MemorySource.EXTERNAL, Sureness.WEAK),
        (MemorySource.OBSERVED, LOWERS_NOTHING),
        (MemorySource.INFERRED, LOWERS_NOTHING),
    ],
)
def test_an_episode_with_no_processing_record_by_its_provenances_source(
    source: MemorySource, expected: LevelField
) -> None:
    """§2:4: weak only where its provenance's source is external."""
    held = EpisodicMemory.model_validate(_previous()["episode:external"])
    assert held.processing_record is None
    if source is not MemorySource.EXTERNAL:
        held = EpisodicMemory.model_validate(_previous()["episode:observed"])
        provenance = held.provenance.model_copy(update={"source": source})
        held = held.model_copy(update={"provenance": provenance})
    assert episode_level(held) is expected


@pytest.mark.parametrize("record_id", ["mem-own", "mem-outside", "mem-normal"])
def test_a_memory_is_sure_whatever_it_rests_on(record_id: str) -> None:
    """§2:5: a memory whatever its supports, its outside mark kept."""
    held = Memory.model_validate(_previous()[record_id])
    assert record_level(held) is LOWERS_NOTHING
    if record_id == "mem-outside":
        assert held.rests_on_outside_content


def test_the_marks_alone_no_longer_lower_an_episode() -> None:
    """ADR-0401 §2's note: recorded external content and a marked note give no level."""
    for record_id in ("activation:external", "activation:noted"):
        held = EpisodicMemory.model_validate(_previous()[record_id])
        assert held.level is Sureness.WEAK
        assert record_level(held) is LOWERS_NOTHING


def test_the_counts_and_the_stored_form() -> None:
    """§3:2: a kept level and a changed one counted apart; sure stored as ``lowers_nothing``."""
    counts = SureCounts()
    assert counts.count("episode", before=Sureness.WEAK, after=LOWERS_NOTHING)
    assert not counts.count("episode", before=Sureness.WEAK, after=Sureness.WEAK)
    assert not counts.count("statement", before=LOWERS_NOTHING, after=LOWERS_NOTHING)
    assert (counts.changed, counts.kept) == ({"episode": 1}, {"episode": 1, "statement": 1})
    assert json_level(LOWERS_NOTHING) == "lowers_nothing"
    assert json_level(Sureness.NONE) == "none"


@pytest.mark.parametrize(
    ("level", "expected"),
    [
        ("strong", Sureness.STRONG),
        ("normal", Sureness.NORMAL),
        ("weak", Sureness.WEAK),
        ("none", Sureness.NONE),
        ("lowers_nothing", LOWERS_NOTHING),
    ],
)
@pytest.mark.parametrize("approval", [False, True], ids=["owners", "approval"])
def test_a_joined_inputs_recorded_level_lowers_the_episode(
    level: str, expected: LevelField, *, approval: bool
) -> None:
    """§2:3: each level recorded on a joined input counts, an approval's joined to a work
    among them, as §2:4 passes over only the input that starts it; the owner's trigger
    lowering nothing, the episode takes the joined input's."""
    owner = _trigger("activation:own")["messages"][0]
    joined = _previous()["activation:joined"]["processing_record"]["joined"][0]
    held = {
        **joined,
        "messages": [{**owner, "level": level}],
        "level": level,
        "relayed": False,
    }
    if approval:
        held["channel"] = _APPROVALS
    assert episode_level(_episode("activation:own", joined=[held])) is expected


@pytest.mark.parametrize(
    ("trigger", "joined", "expected"),
    [
        ("none", ["lowers_nothing"], Sureness.NONE),
        ("weak", ["normal"], Sureness.WEAK),
        ("normal", ["none", "strong"], Sureness.NONE),
        ("normal", ["strong", "none"], Sureness.NONE),
        ("strong", ["weak", "normal"], Sureness.WEAK),
        ("strong", ["normal", "weak"], Sureness.WEAK),
        ("lowers_nothing", ["lowers_nothing", "lowers_nothing"], LOWERS_NOTHING),
    ],
)
def test_the_episode_takes_the_lowest_of_all_its_inputs(
    trigger: str, joined: list[str], expected: LevelField
) -> None:
    """§2:3: the lowest across the trigger and every joined input, in any order."""
    owner = _trigger("activation:own")["messages"][0]
    template = _previous()["activation:joined"]["processing_record"]["joined"][0]
    inputs = [
        {
            **template,
            "messages": [{**owner, "level": level}],
            "level": level,
            "relayed": False,
        }
        for level in joined
    ]
    held = _episode(
        "activation:own", trigger=_trigger("activation:own", level=trigger), joined=inputs
    )
    assert episode_level(held) is expected
