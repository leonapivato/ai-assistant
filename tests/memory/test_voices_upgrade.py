"""ADR-0407 §11's voices for a record from before the switch, limb by limb.

Each case starts from a record the live build read back from
``tests/memory/legacy/memory-before-adr-0401.json`` and changes the one thing its limb
reads: every record is its home's people's at normal (§11:1); a message ADR-0395's upgrade
gave a person's say where no person was established for its words is anyone's at none
again, every other message kept, and an input that records messages is folded again from
them by §5:2 (§11:2, as the coordinator read it on PR #3927); an episode is
its home's people at normal taken with its own inputs' (§11:3), nothing else it carries,
its stored level and its relay mark among them, being read.
"""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import pytest

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    ActivationUnderstanding,
    EpisodicMemory,
    LevelField,
    Memory,
    RecordHome,
    Say,
    SayField,
    Sureness,
    UnderstandingProducer,
)
from ai_assistant.memory._voices_upgrade import (
    ANYONES,
    HOMES_LEVEL,
    Refolded,
    VoicesCounts,
    episode_said,
    homes_said,
    read_said,
    record_voices,
    rederives,
    refold_inputs,
    said_json,
    said_text,
)

_READ_BACK: Final = Path(__file__).parent / "legacy" / "memory-before-adr-0401.json"

_HOME: Final = (Say.owner(), Sureness.NORMAL)
_OWNER: Final = {"people": [OWNER_PERSON_ID], "stranger": False}
_STRANGER: Final = {"people": [], "stranger": True}
_BOTH: Final = {"people": [OWNER_PERSON_ID], "stranger": True}


def _previous() -> dict[str, Any]:
    held: dict[str, Any] = json.loads(_READ_BACK.read_text())
    return held


def _episode(record_id: str, **processing: Any) -> EpisodicMemory:
    """The episode the live build read back, its processing record's ``processing`` members
    replaced."""
    held = _previous()[record_id]
    held["processing_record"] = {**held["processing_record"], **processing}
    return EpisodicMemory.model_validate(held)


def _input(say: dict[str, Any], level: str, *messages: tuple[dict[str, Any], str]) -> Any:
    """The owner's own trigger, its say and level and its messages' replaced."""
    trigger: dict[str, Any] = _previous()["activation:own"]["processing_record"]["trigger"]
    message = trigger["messages"][0]
    held = {**trigger, "say": say, "level": level}
    held["messages"] = [
        {**message, "say": one_say, "level": one_level, "position": index}
        for index, (one_say, one_level) in enumerate(messages)
    ]
    return held


def _relayed() -> ActivationUnderstanding:
    return ActivationUnderstanding(
        version=1,
        recorded_at=datetime(2026, 11, 30, 11, 0, tzinfo=UTC),
        producer=UnderstandingProducer.INTERPRETATION,
        meaning="Pass on what the plumber said.",
        relayed=True,
    )


# --- §11:1: the home's people at normal --------------------------------------------------


def test_the_owners_home_and_the_shared_things_give_the_owner_at_normal() -> None:
    assert HOMES_LEVEL is Sureness.NORMAL
    assert homes_said(RecordHome.owners()) == _HOME
    assert homes_said(RecordHome.shared()) == _HOME


@pytest.mark.parametrize(
    "home",
    [None, RecordHome.group("group:house"), RecordHome.person("person:guest")],
    ids=["unread", "group", "another-person"],
)
def test_a_home_with_no_say_a_write_may_carry_gives_none(home: RecordHome | None) -> None:
    """§5:4: a writer refuses any person but the owner, and no say names a group."""
    assert homes_said(home) is None


@pytest.mark.parametrize("record_id", ["mem-own", "mem-outside", "mem-normal", "mem-stranger"])
def test_a_memory_is_its_homes_peoples_at_normal_whatever_it_holds(record_id: str) -> None:
    """§11:1, §21 question 3: whatever its supports, marks, say or level; the mark stays."""
    held = Memory.model_validate(_previous()[record_id])
    assert record_voices(held, _HOME) == _HOME
    if record_id in {"mem-outside", "mem-stranger"}:
        assert held.rests_on_outside_content


# --- §11:3: an episode by its home and its own inputs ------------------------------------


def test_an_episode_with_no_processing_record_is_its_homes_peoples_at_normal() -> None:
    for record_id in ("episode:external", "episode:observed"):
        held = EpisodicMemory.model_validate(_previous()[record_id])
        assert held.processing_record is None
        assert episode_said(held, _HOME) == _HOME


def test_the_owners_own_input_lowering_nothing_gives_normal() -> None:
    assert episode_said(_episode("activation:own"), _HOME) == _HOME


def test_an_episodes_own_say_and_level_as_stored_are_not_read() -> None:
    """§11:1: given again, never kept: a stranger at none stored on the owner's own."""
    held = _episode("activation:own").model_copy(
        update={"say": Say.a_stranger(), "level": Sureness.NONE}
    )
    assert episode_said(held, _HOME) == _HOME


def test_the_relay_mark_is_not_read() -> None:
    """§4:3: a relay mark adds anyone's voice in its own work alone."""
    held = _episode(
        "activation:own",
        understanding=[_relayed().model_dump(mode="json")],
        understanding_omitted=None,
    )
    assert episode_said(held, _HOME) == _HOME


def test_the_marks_alone_give_no_voice() -> None:
    """Recorded external content and a marked note are not read: the marks stay stored."""
    for record_id in ("activation:external", "activation:noted"):
        held = EpisodicMemory.model_validate(_previous()[record_id])
        assert held.level is Sureness.WEAK
        assert episode_said(held, _HOME) == _HOME


@pytest.mark.parametrize(
    ("say", "level", "expected"),
    [
        (_OWNER, "strong", (Say.owner(), Sureness.NORMAL)),
        (_OWNER, "normal", (Say.owner(), Sureness.NORMAL)),
        (_OWNER, "weak", (Say.owner(), Sureness.WEAK)),
        (_OWNER, "none", (Say.owner(), Sureness.NONE)),
        (_OWNER, "lowers_nothing", (Say.owner(), Sureness.NORMAL)),
        (_STRANGER, "none", (Say.owner_with_a_stranger(), Sureness.NORMAL)),
        (_BOTH, "weak", (Say.owner_with_a_stranger(), Sureness.WEAK)),
    ],
)
def test_the_episode_takes_its_triggers_voices_with_its_homes(
    say: dict[str, Any], level: str, expected: tuple[SayField, LevelField]
) -> None:
    """§11:3, §5:2: anyone's voice alone adds a stranger and lowers no level; a person's
    level lowers the home's normal, and lowering nothing lowers nothing."""
    trigger = _input(say, level, (say, level))
    assert episode_said(_episode("activation:own", trigger=trigger), _HOME) == expected


@pytest.mark.parametrize("record_id", ["activation:approval", "activation:task"])
def test_an_approval_or_a_task_starting_it_gives_its_own_voices(record_id: str) -> None:
    """§11:3: ADR-0401 §2:4's exception is superseded: an approval's outcome stored naming
    the owner at none, and a task's instruction at weak, are taken as any input is."""
    held = EpisodicMemory.model_validate(_previous()[record_id])
    assert held.processing_record is not None
    trigger = held.processing_record.trigger
    assert episode_said(held, _HOME) == (Say.owner(), trigger.level)


def test_a_joined_inputs_voices_are_taken_with_the_triggers() -> None:
    """§11:3: each joined input, its say and level as §11:2 leaves them."""
    joined = _previous()["activation:joined"]["processing_record"]["joined"][0]
    stranger = {
        **joined,
        "say": _STRANGER,
        "level": "none",
        "messages": [{**joined["messages"][0], "say": _STRANGER, "level": "none"}],
    }
    held = _episode("activation:own", joined=[stranger])
    assert episode_said(held, _HOME) == (Say.owner_with_a_stranger(), Sureness.NORMAL)
    weak = {**stranger, "say": _OWNER, "level": "weak"}
    weak["messages"] = [{**stranger["messages"][0], "say": _OWNER, "level": "weak"}]
    held = _episode("activation:own", joined=[stranger, weak])
    assert episode_said(held, _HOME) == (Say.owner_with_a_stranger(), Sureness.WEAK)


# --- §11:2: an input folded again from its messages, on the stored record ----------------


@pytest.mark.parametrize(
    ("messages", "expected"),
    [
        (((_OWNER, "normal"), (_STRANGER, "none")), (_BOTH, "normal")),
        (((_OWNER, "strong"), (_STRANGER, "none")), (_BOTH, "strong")),
        (((_STRANGER, "none"), (_OWNER, "weak")), (_BOTH, "weak")),
        (((_STRANGER, "none"),), (_STRANGER, "none")),
        (((_STRANGER, "none"), (_STRANGER, "none")), (_STRANGER, "none")),
        (((_OWNER, "lowers_nothing"), (_OWNER, "weak")), (_OWNER, "weak")),
        (((_OWNER, "lowers_nothing"), (_STRANGER, "none")), (_BOTH, "lowers_nothing")),
    ],
)
def test_an_input_is_folded_again_from_its_messages(
    messages: tuple[tuple[dict[str, Any], str], ...], expected: tuple[dict[str, Any], str]
) -> None:
    """§5:2: their people together, a stranger where any holds one, and the lowest of the
    levels of those naming a person; the old fold's value is replaced, the messages kept."""
    old_level = min(
        (Sureness(level) for _, level in messages if level != "lowers_nothing"),
        default=None,
    )
    stored = _previous()["activation:own"]
    trigger = _input(expected[0], old_level.value if old_level else "lowers_nothing", *messages)
    stored["processing_record"]["trigger"] = trigger
    kept = copy.deepcopy(trigger["messages"])

    folded = refold_inputs(stored)

    assert folded is not None
    assert (trigger["say"], trigger["level"]) == expected
    assert trigger["messages"] == kept
    ((_, after),) = folded.inputs
    assert said_json(after) == expected
    EpisodicMemory.model_validate(stored)


@pytest.mark.parametrize("record_id", ["activation:owner-normal", "activation:unknown"])
def test_an_input_already_folded_so_is_not_written(record_id: str) -> None:
    """A row the step keeps is not rewritten (ADR-0326 §4:4): the stored values stay as
    stored, not even serialised again."""
    stored = _previous()[record_id]
    before = copy.deepcopy(stored)

    folded = refold_inputs(stored)

    assert folded is not None
    assert all(one == two for one, two in (*folded.inputs, *folded.messages))
    assert stored == before


def test_an_input_recording_no_messages_keeps_what_it_holds() -> None:
    """§11:2: an approval's outcome, a task's occurrence and the hub chat's input record no
    messages; each keeps its own."""
    for record_id in ("activation:approval", "activation:task", "activation:chat"):
        stored = _previous()[record_id]
        before = copy.deepcopy(stored)
        folded = refold_inputs(stored)
        assert folded is not None
        assert stored == before


def test_a_record_with_no_processing_record_has_no_input() -> None:
    for record_id in ("episode:external", "mem-own"):
        stored = _previous()[record_id]
        assert refold_inputs(stored) == Refolded()


@pytest.mark.parametrize(
    "spoil",
    [
        lambda processing: processing.update(trigger="not a trigger"),
        lambda processing: processing.update(joined={"not": "a list"}),
        lambda processing: processing.update(joined=["not an input"]),
        lambda processing: processing["trigger"].update(messages="not a list"),
        lambda processing: processing["trigger"].update(messages=["not a message"]),
        lambda processing: processing["trigger"]["messages"][0].update(level="sure"),
        lambda processing: processing["trigger"]["messages"][0].update(say={"people": []}),
        lambda processing: processing["trigger"].update(level=7),
        lambda processing: processing["trigger"].pop("say"),
        lambda processing: processing["trigger"]["messages"][0].update(party={"kind": "nope"}),
    ],
    ids=[
        "trigger",
        "joined",
        "joined-input",
        "messages",
        "message",
        "message-level",
        "message-say",
        "input-level",
        "input-say",
        "message-party",
    ],
)
def test_a_record_no_build_wrote_is_left_as_it_is(spoil: Any) -> None:
    """ADR-0326 §4:4: a row whose inputs or messages do not read is not touched, for the
    decoder to refuse as before; nothing of it is given anyone's voice."""
    stored = _previous()["activation:mixed"]
    spoil(stored["processing_record"])
    before = copy.deepcopy(stored)

    assert refold_inputs(stored) is None
    assert stored == before


# --- §11:2: a message the old upgrade gave a person's say, where no person spoke ----------

_HUB_CHAT: Final = {"kind": "channel", "channel_type": "conversation", "instance_id": "conv-1"}
_OUTSIDE: Final = {"kind": "outside_source", "identifier": "77", "claimed": True, "made": None}
_UNKNOWN: Final = {"kind": "unknown", "identifier": None, "claimed": None, "made": None}
_PERSON: Final = {"kind": "person", "identifier": OWNER_PERSON_ID, "claimed": None, "made": None}
_FORWARD: Final = {"name": "Sam", "account_id": 77}
_APPROVALS: Final = {"kind": "channel", "channel_type": "approvals", "instance_id": "approvals"}
_SCHEDULE: Final = {"kind": "channel", "channel_type": "task_scheduler", "instance_id": "schedule"}
_EVENTS: Final = {"kind": "channel", "channel_type": "informational_event", "instance_id": "cal"}
_SOURCE: Final = {
    "kind": "outside_source",
    "identifier": "informational_event:cal",
    "claimed": False,
    "made": None,
}


@pytest.mark.parametrize(
    ("message", "said", "channel_type", "expected"),
    [
        # (i) a forward naming a person: never an arrival's, wherever it is.
        (
            {"forwarded_from": _FORWARD, "party": _OUTSIDE},
            (Say.owner(), Sureness.WEAK),
            False,
            True,
        ),
        (
            {"forwarded_from": _FORWARD, "party": _OUTSIDE},
            (Say.owner(), Sureness.WEAK),
            "conversation",
            True,
        ),
        (
            {"forwarded_from": _FORWARD, "party": _PERSON},
            (Say.owner(), Sureness.NORMAL),
            False,
            True,
        ),
        # (ii) an outside or unknown party naming a person, off the hub chat.
        ({"party": _OUTSIDE}, (Say.owner(), Sureness.WEAK), "telegram", True),
        ({"party": _UNKNOWN}, (Say.owner(), Sureness.NORMAL), "telegram", True),
        ({"party": None}, (Say.owner(), LOWERS_NOTHING), "telegram", True),
        ({}, (Say.owner_with_a_stranger(), Sureness.WEAK), "telegram", True),
        # The hub chat: its party read at the take and its say at the write, so kept.
        ({"party": _UNKNOWN}, (Say.owner(), Sureness.NORMAL), "conversation", False),
        ({"party": _OUTSIDE}, (Say.owner(), Sureness.WEAK), "conversation", False),
        # An approval's outcome carries no one's words, its party none: kept.
        ({"party": None}, (Say.owner(), LOWERS_NOTHING), "approvals", False),
        # A person's own message, and one already anyone's or adding no one: kept.
        ({"party": _PERSON}, (Say.owner(), Sureness.WEAK), "telegram", False),
        ({"party": _OUTSIDE}, (Say.a_stranger(), Sureness.NONE), "telegram", False),
        ({"forwarded_from": _FORWARD}, (Say.a_stranger(), Sureness.NONE), "telegram", False),
        ({"party": _OUTSIDE}, (ADDS_NO_ONE, LOWERS_NOTHING), "telegram", False),
    ],
)
def test_which_messages_are_given_anyones_voice(
    message: dict[str, Any],
    said: tuple[SayField, LevelField],
    channel_type: str,
    expected: bool,
) -> None:
    """§11:2, as the coordinator read it (PR #3927): a stored say naming a person on a
    forward, or on an outside or unknown party's message off the hub chat, is ADR-0395's
    upgrade's and no arrival's; it is given anyone's voice at none."""
    assert rederives(message, said, channel_type=channel_type) is expected


def test_a_forward_the_old_upgrade_gave_the_owners_say_is_given_anyones_voice() -> None:
    """The fixture's forward: the forwarded message anyone's at none, the owner's own kept,
    and the input folded again to the owner with anyone's voice."""
    stored = _previous()["activation:forward"]
    trigger = stored["processing_record"]["trigger"]
    own = copy.deepcopy(trigger["messages"][0])

    folded = refold_inputs(stored)

    assert folded is not None
    assert trigger["messages"][0] == own
    forward = trigger["messages"][1]
    assert (forward["say"], forward["level"]) == said_json(ANYONES)
    assert (trigger["say"], trigger["level"]) == (_BOTH, "lowers_nothing")
    assert [one != two for one, two in folded.messages] == [False, True]
    EpisodicMemory.model_validate(stored)


def test_a_hub_chat_message_whose_party_is_unknown_keeps_the_owners_say() -> None:
    """A hub chat message taken in after its sender's link no longer read as the owner's:
    its party unknown, its say the owner's as written. Arrival writes that pair, so it is
    kept, and the joined input folds to it."""
    stored = _previous()["activation:joined"]
    joined = stored["processing_record"]["joined"][0]
    message = {
        **joined["messages"][0],
        "forwarded_from": None,
        "party": _UNKNOWN,
        "say": _OWNER,
        "level": "normal",
    }
    joined.update(channel=_HUB_CHAT, messages=[message], say=_OWNER, level="normal")
    before = copy.deepcopy(stored)

    folded = refold_inputs(stored)

    assert folded is not None
    assert stored == before
    held = EpisodicMemory.model_validate(stored)
    assert held.processing_record is not None
    (one,) = held.processing_record.joined
    assert (one.say, one.level) == (Say.owner(), Sureness.NORMAL)


def test_a_joined_approval_the_old_upgrade_gave_the_owners_say_is_kept() -> None:
    """ADR-0361 §3:6: a joined approval's outcome carries no one's words, its message's
    party none; ADR-0395's upgrade gave it the owner's say lowering nothing, which is kept,
    and adds no stranger to the episode."""
    stored = _previous()["activation:joined"]
    joined = stored["processing_record"]["joined"][0]
    message = {
        **joined["messages"][0],
        "forwarded_from": None,
        "party": None,
        "say": _OWNER,
        "level": "lowers_nothing",
    }
    joined.update(channel=_APPROVALS, messages=[message], say=_OWNER, level="lowers_nothing")
    before = copy.deepcopy(stored)

    folded = refold_inputs(stored)

    assert folded is not None
    assert stored == before
    held = EpisodicMemory.model_validate(stored)
    assert episode_said(held, _HOME) == _HOME


def test_an_informational_events_input_the_old_upgrade_gave_the_owners_say_is_anyones() -> None:
    """ADR-0395 §3, ADR-0351 §3:5: a source's report records no messages and arrives as
    anyone's at none; ADR-0395's upgrade gave one the owner's say at weak by its outside
    party. It is anyone's at none again, and the episode its home's people with anyone's
    voice, not the owner at weak."""
    stored = _previous()["activation:own"]
    trigger = stored["processing_record"]["trigger"]
    trigger.update(
        target=_EVENTS,
        channel=_EVENTS,
        messages=[],
        senders=[],
        parties=[_SOURCE],
        say=_OWNER,
        level="weak",
    )
    held = EpisodicMemory.model_validate(stored)
    assert episode_said(held, _HOME) == (Say.owner(), Sureness.WEAK)

    folded = refold_inputs(stored)

    assert folded is not None
    assert (trigger["say"], trigger["level"]) == said_json(ANYONES)
    assert folded.inputs == (((Say.owner(), Sureness.WEAK), ANYONES),)
    held = EpisodicMemory.model_validate(stored)
    assert episode_said(held, _HOME) == (Say.owner_with_a_stranger(), Sureness.NORMAL)


@pytest.mark.parametrize("channel", [_APPROVALS, _SCHEDULE], ids=["approval", "task"])
def test_an_approvals_or_a_tasks_input_naming_a_person_is_kept(channel: dict[str, str]) -> None:
    """An approval's outcome and a task's occurrence arrive with their request's and their
    task's say: one naming a person is an arrival's, and kept."""
    stored = _previous()["activation:task"]
    trigger = stored["processing_record"]["trigger"]
    trigger.update(target=channel, channel=channel)
    before = copy.deepcopy(stored)

    folded = refold_inputs(stored)

    assert folded is not None
    assert stored == before


@pytest.mark.parametrize("kind", [[], {}, 7, None], ids=["list", "dict", "number", "null"])
def test_a_channel_type_no_build_wrote_is_read_as_none(kind: object) -> None:
    """A stored channel type that is not text, as no build wrote, is never hashed or
    compared: the input is read as on no channel the module names, and nothing raises."""
    stored = _previous()["activation:forward"]
    stored["processing_record"]["trigger"]["channel"]["channel_type"] = kind
    stored["processing_record"]["trigger"]["target"]["channel_type"] = kind

    assert refold_inputs(stored) is not None


# --- the stored forms and the counts -----------------------------------------------------


def test_a_stored_say_and_level_are_read_strictly() -> None:
    assert read_said(_OWNER, "normal", column=False) == _HOME
    assert read_said(json.dumps(_OWNER), '"normal"', column=True) == _HOME
    assert read_said("adds_no_one", "lowers_nothing", column=False) == (
        ADDS_NO_ONE,
        LOWERS_NOTHING,
    )
    assert read_said(_OWNER, "sure", column=False) is None
    assert read_said({"people": []}, "normal", column=False) is None
    assert read_said(None, '"normal"', column=True) is None
    assert read_said(json.dumps(_OWNER), None, column=True) is None


def test_a_say_and_level_are_stored_as_every_store_stores_them() -> None:
    assert said_json(_HOME) == (_OWNER, "normal")
    say, level = said_text(_HOME)
    assert (json.loads(say), json.loads(level)) == (_OWNER, "normal")


def test_the_counts() -> None:
    """§11:4: a kept say and level and a changed one counted apart, by kind."""
    counts = VoicesCounts()
    assert counts.count("episode", before=(Say.owner(), Sureness.WEAK), after=_HOME)
    assert counts.count("statement", before=(Say.a_stranger(), Sureness.NONE), after=_HOME)
    assert counts.count("statement", before=(Say.owner(), LOWERS_NOTHING), after=_HOME)
    assert not counts.count("episode", before=_HOME, after=_HOME)
    assert (counts.changed, counts.kept) == ({"episode": 1, "statement": 2}, {"episode": 1})
