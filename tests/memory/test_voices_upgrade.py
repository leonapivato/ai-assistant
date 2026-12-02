"""ADR-0409 §5's voices for a record from before the switch, limb by limb.

Each case starts from a record the live build read back from
``tests/memory/legacy/memory-before-adr-0401.json`` and changes the one thing its limb
reads. Every record is its home's people's at normal (ADR-0407 §11:1). A message naming a
person is that person at normal, whatever level it held, and one whose words no person was
established for, a forward, an outside or unknown party's off the hub chat and an
approval's, one recorded at none there, and one naming no person, is anyone's at none; a
hub chat message and an approval's outcome's are read by their stored say and level alone
(§5:2). An input that records messages is folded again from them by ADR-0407 §5:2, and one
that records none names its people at normal, a source's report anyone's (§5:3). An
episode is its home's people at normal taken with its inputs' voices, and anyone's where
it marks an input relayed (§5:4).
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
    at_normal,
    episode_said,
    homes_said,
    hub_chat_voices,
    message_voices,
    read_said,
    record_voices,
    refold_inputs,
    said_json,
    said_text,
)

_READ_BACK: Final = Path(__file__).parent / "legacy" / "memory-before-adr-0401.json"

_HOME: Final = (Say.owner(), Sureness.NORMAL)
_OWNER: Final = {"people": [OWNER_PERSON_ID], "stranger": False}
_STRANGER: Final = {"people": [], "stranger": True}
_BOTH: Final = {"people": [OWNER_PERSON_ID], "stranger": True}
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


# --- §5:4: an episode by its home, its own inputs and its relay mark ------------------


def _stepped(stored: dict[str, Any]) -> EpisodicMemory:
    """``stored`` as the memory store's step reads it: its inputs given their voices first."""
    assert refold_inputs(stored) is not None
    return EpisodicMemory.model_validate(stored)


def test_an_episode_with_no_processing_record_is_its_homes_peoples_at_normal() -> None:
    for record_id in ("episode:external", "episode:observed"):
        held = EpisodicMemory.model_validate(_previous()[record_id])
        assert held.processing_record is None
        assert episode_said(held, _HOME) == _HOME


def test_the_owners_own_input_gives_normal() -> None:
    assert episode_said(_stepped(_previous()["activation:own"]), _HOME) == _HOME


def test_an_episodes_own_say_and_level_as_stored_are_not_read() -> None:
    """§11:1: given again, never kept: a stranger at none stored on the owner's own."""
    held = _stepped(_previous()["activation:own"]).model_copy(
        update={"say": Say.a_stranger(), "level": Sureness.NONE}
    )
    assert episode_said(held, _HOME) == _HOME


def test_a_relay_mark_on_the_trigger_adds_anyones_voice() -> None:
    """ADR-0409 §5:4, ADR-0351 §5:10: an understanding version marking the trigger's input
    relayed adds anyone's voice, which lowers no level."""
    held = _episode(
        "activation:own",
        understanding=[_relayed().model_dump(mode="json")],
        understanding_omitted=None,
    )
    assert episode_said(held, _HOME) == (Say.owner_with_a_stranger(), Sureness.NORMAL)


def test_a_relay_mark_on_a_joined_input_adds_anyones_voice() -> None:
    """ADR-0409 §5:4, ADR-0351 §5:14: a joined input appended relayed adds anyone's voice."""
    stored = _previous()["activation:joined"]
    joined = stored["processing_record"]["joined"][0]
    message = {**joined["messages"][0], "forwarded_from": None, "party": _PERSON}
    joined.update(messages=[message], relayed=True)
    assert episode_said(_stepped(stored), _HOME) == (Say.owner_with_a_stranger(), Sureness.NORMAL)
    joined["relayed"] = False
    assert episode_said(_stepped(stored), _HOME) == _HOME


def test_the_marks_alone_give_no_voice() -> None:
    """Recorded external content and a marked note are not read: the marks stay stored."""
    for record_id in ("activation:external", "activation:noted"):
        held = EpisodicMemory.model_validate(_previous()[record_id])
        assert held.level is Sureness.WEAK
        assert episode_said(_stepped(_previous()[record_id]), _HOME) == _HOME


@pytest.mark.parametrize(
    ("say", "level", "expected"),
    [
        (_OWNER, "strong", (Say.owner(), Sureness.NORMAL)),
        (_OWNER, "normal", (Say.owner(), Sureness.NORMAL)),
        (_OWNER, "weak", (Say.owner(), Sureness.NORMAL)),
        (_OWNER, "lowers_nothing", (Say.owner(), Sureness.NORMAL)),
        (_OWNER, "none", (Say.owner_with_a_stranger(), Sureness.NORMAL)),
        (_STRANGER, "none", (Say.owner_with_a_stranger(), Sureness.NORMAL)),
        (_STRANGER, "weak", (Say.owner_with_a_stranger(), Sureness.NORMAL)),
        (_BOTH, "weak", (Say.owner_with_a_stranger(), Sureness.NORMAL)),
    ],
)
def test_the_episode_takes_its_triggers_voices_with_its_homes(
    say: dict[str, Any], level: str, expected: tuple[SayField, LevelField]
) -> None:
    """§5:4, §5:2: the owner's message at any level is the owner at normal, one recorded
    at none and anyone's voice alone add a stranger, and nothing lowers the home's normal."""
    stored = _previous()["activation:own"]
    stored["processing_record"]["trigger"] = _input(say, level, (say, level))
    assert episode_said(_stepped(stored), _HOME) == expected


@pytest.mark.parametrize("record_id", ["activation:approval", "activation:task"])
def test_an_approval_or_a_task_starting_it_is_its_peoples_at_normal(record_id: str) -> None:
    """§5:3: an approval's outcome stored naming the owner at none, and a task's instruction
    at weak, each record no messages and name the owner at normal."""
    stored = _previous()[record_id]
    trigger = stored["processing_record"]["trigger"]
    assert trigger["level"] in {"none", "weak"}
    held = _stepped(stored)
    assert held.processing_record is not None
    assert (held.processing_record.trigger.say, held.processing_record.trigger.level) == _HOME
    assert episode_said(held, _HOME) == _HOME


def test_a_joined_inputs_voices_are_taken_with_the_triggers() -> None:
    """§5:4: each joined input, its say and level as §5:3 leaves them: anyone's voice adds
    a stranger, and the owner's message at weak is the owner at normal."""
    joined = _previous()["activation:joined"]["processing_record"]["joined"][0]
    stranger = {
        **joined,
        "say": _STRANGER,
        "level": "none",
        "messages": [{**joined["messages"][0], "say": _STRANGER, "level": "none"}],
    }
    stored = _previous()["activation:own"]
    stored["processing_record"]["joined"] = [stranger]
    assert episode_said(_stepped(stored), _HOME) == (Say.owner_with_a_stranger(), Sureness.NORMAL)
    weak = {**stranger, "say": _OWNER, "level": "weak"}
    weak["messages"] = [
        {**stranger["messages"][0], "forwarded_from": None, "party": _PERSON}
        | {"say": _OWNER, "level": "weak"}
    ]
    stored = _previous()["activation:own"]
    stored["processing_record"]["joined"] = [stranger, weak]
    assert episode_said(_stepped(stored), _HOME) == (Say.owner_with_a_stranger(), Sureness.NORMAL)


# --- §5:3: an input, on the stored record ---------------------------------------------


@pytest.mark.parametrize(
    ("messages", "expected"),
    [
        (((_OWNER, "normal"), (_STRANGER, "none")), (_BOTH, "normal")),
        (((_OWNER, "strong"), (_STRANGER, "none")), (_BOTH, "normal")),
        (((_STRANGER, "none"), (_OWNER, "weak")), (_BOTH, "normal")),
        (((_STRANGER, "none"),), (_STRANGER, "none")),
        (((_STRANGER, "none"), (_STRANGER, "none")), (_STRANGER, "none")),
        (((_OWNER, "lowers_nothing"), (_OWNER, "weak")), (_OWNER, "normal")),
        (((_OWNER, "lowers_nothing"), (_STRANGER, "none")), (_BOTH, "normal")),
        (((_OWNER, "none"), (_OWNER, "weak")), (_BOTH, "normal")),
    ],
)
def test_an_input_is_folded_again_from_its_messages(
    messages: tuple[tuple[dict[str, Any], str], ...], expected: tuple[dict[str, Any], str]
) -> None:
    """§5:3, ADR-0407 §5:2: each message given its voices, then their people together, a
    stranger where any holds one, at normal; the old fold's value is replaced."""
    old_level = min(
        (Sureness(level) for _, level in messages if level != "lowers_nothing"),
        default=None,
    )
    stored = _previous()["activation:own"]
    trigger = _input(expected[0], old_level.value if old_level else "lowers_nothing", *messages)
    stored["processing_record"]["trigger"] = trigger

    folded = refold_inputs(stored)

    assert folded is not None
    assert (trigger["say"], trigger["level"]) == expected
    for message, (say, level) in zip(trigger["messages"], messages, strict=True):
        named = bool(say["people"]) and level != "none"
        assert (message["say"], message["level"]) == (
            (say, "normal") if named else (_STRANGER, "none")
        )
    ((_, after),) = folded.inputs
    assert said_json(after) == expected
    EpisodicMemory.model_validate(stored)


@pytest.mark.parametrize("record_id", ["activation:owner-normal", "activation:unknown"])
def test_an_input_already_given_its_voices_is_not_written(record_id: str) -> None:
    """A row the step keeps is not rewritten (ADR-0326 §4:4): the stored values stay as
    stored, not even serialised again."""
    stored = _previous()[record_id]
    before = copy.deepcopy(stored)

    folded = refold_inputs(stored)

    assert folded is not None
    assert all(one == two for one, two in (*folded.inputs, *folded.messages))
    assert stored == before


@pytest.mark.parametrize(
    ("record_id", "level"),
    [
        ("activation:approval", "none"),
        ("activation:task", "weak"),
        ("activation:chat", "lowers_nothing"),
    ],
)
def test_an_input_recording_no_messages_names_its_people_at_normal(
    record_id: str, level: str
) -> None:
    """§5:3: an approval's outcome, a task's occurrence and the hub chat's input record no
    messages; each names its people at normal, whatever level it held."""
    stored = _previous()[record_id]
    trigger = stored["processing_record"]["trigger"]
    assert (trigger["say"], trigger["level"]) == (_OWNER, level)

    folded = refold_inputs(stored)

    assert folded is not None
    before = read_said(_OWNER, level, column=False)
    assert before is not None
    assert folded.inputs == ((before, _HOME),)
    assert (trigger["say"], trigger["level"]) == (_OWNER, "normal")


@pytest.mark.parametrize(
    ("said", "expected"),
    [
        ((_BOTH, "weak"), (_BOTH, "normal")),
        ((_OWNER, "strong"), (_OWNER, "normal")),
        ((_STRANGER, "weak"), (_STRANGER, "none")),
        ((_STRANGER, "none"), (_STRANGER, "none")),
    ],
)
def test_an_input_recording_none_keeps_anyones_voice_beside_its_people(
    said: tuple[dict[str, Any], str], expected: tuple[dict[str, Any], str]
) -> None:
    """§5:3: with anyone's voice where it holds one; anyone's voice alone is at none."""
    stored = _previous()["activation:task"]
    trigger = stored["processing_record"]["trigger"]
    trigger["say"], trigger["level"] = said

    assert refold_inputs(stored) is not None
    assert (trigger["say"], trigger["level"]) == expected
    EpisodicMemory.model_validate(stored)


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
    decoder to refuse as before; nothing of it is given anyone's voice or normal."""
    stored = _previous()["activation:mixed"]
    spoil(stored["processing_record"])
    before = copy.deepcopy(stored)

    assert refold_inputs(stored) is None
    assert stored == before


def test_a_hub_chat_messages_party_no_build_wrote_is_left_as_it_is() -> None:
    """ADR-0326 §4:4: a hub chat message is read by its say and level alone, but a party
    that does not read leaves the row as it is, as on every other kind."""
    stored = _previous()["activation:joined"]
    joined = stored["processing_record"]["joined"][0]
    message = {**joined["messages"][0], "forwarded_from": None, "party": {"kind": "nope"}}
    joined.update(channel=_HUB_CHAT, messages=[message])
    before = copy.deepcopy(stored)

    assert refold_inputs(stored) is None
    assert stored == before


# --- §5:1, §5:2: a message --------------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "expected"),
    [
        ((Say.owner(), Sureness.WEAK), (Say.owner(), Sureness.NORMAL)),
        ((Say.owner(), Sureness.STRONG), (Say.owner(), Sureness.NORMAL)),
        ((Say.owner(), LOWERS_NOTHING), (Say.owner(), Sureness.NORMAL)),
        ((Say.owner(), Sureness.NONE), (Say.owner(), Sureness.NORMAL)),
        (
            (Say.owner_with_a_stranger(), Sureness.WEAK),
            (Say.owner_with_a_stranger(), Sureness.NORMAL),
        ),
        ((Say.a_stranger(), Sureness.WEAK), ANYONES),
        ((Say.a_stranger(), Sureness.NONE), ANYONES),
        ((ADDS_NO_ONE, LOWERS_NOTHING), (ADDS_NO_ONE, LOWERS_NOTHING)),
        ((ADDS_NO_ONE, Sureness.WEAK), (ADDS_NO_ONE, Sureness.NORMAL)),
    ],
)
def test_an_old_text_names_its_people_at_normal(
    said: tuple[SayField, LevelField], expected: tuple[SayField, LevelField]
) -> None:
    """§5:1: the people it names at normal, a stranger kept beside them; anyone's voice alone
    at none; a text adding no one keeps its say, a level it holds given normal."""
    assert at_normal(said) == expected


@pytest.mark.parametrize(
    ("said", "expected"),
    [
        ((Say.owner(), Sureness.WEAK), (Say.owner(), Sureness.NORMAL)),
        ((Say.owner(), Sureness.STRONG), (Say.owner(), Sureness.NORMAL)),
        ((Say.owner(), LOWERS_NOTHING), (Say.owner(), Sureness.NORMAL)),
        ((Say.owner(), Sureness.NONE), ANYONES),
        ((Say.owner_with_a_stranger(), Sureness.NONE), ANYONES),
        ((Say.a_stranger(), Sureness.NONE), ANYONES),
    ],
)
def test_a_hub_chat_message_is_read_by_its_say_and_level_alone(
    said: tuple[SayField, LevelField], expected: tuple[SayField, LevelField]
) -> None:
    """§5:2: the people its say names at normal, save one recorded at none or naming no
    person, which is anyone's."""
    assert hub_chat_voices(said) == expected


@pytest.mark.parametrize(
    ("message", "said", "channel_type", "expected"),
    [
        # A forward naming a person: anyone's, wherever it is.
        (
            {"forwarded_from": _FORWARD, "party": _OUTSIDE},
            (Say.owner(), Sureness.WEAK),
            None,
            ANYONES,
        ),
        (
            {"forwarded_from": _FORWARD, "party": _OUTSIDE},
            (Say.owner(), Sureness.WEAK),
            "conversation",
            ANYONES,
        ),
        (
            {"forwarded_from": _FORWARD, "party": _PERSON},
            (Say.owner(), Sureness.NORMAL),
            "approvals",
            ANYONES,
        ),
        # An outside or unknown party off the hub chat and the approvals: anyone's.
        ({"party": _OUTSIDE}, (Say.owner(), Sureness.WEAK), "telegram", ANYONES),
        ({"party": _UNKNOWN}, (Say.owner(), Sureness.NORMAL), "telegram", ANYONES),
        ({"party": None}, (Say.owner(), LOWERS_NOTHING), "telegram", ANYONES),
        ({}, (Say.owner_with_a_stranger(), Sureness.WEAK), "telegram", ANYONES),
        # A sender recorded at none: anyone's.
        ({"party": _PERSON}, (Say.owner(), Sureness.NONE), "telegram", ANYONES),
        # A person's own message: that person at normal, whatever level it held.
        ({"party": _PERSON}, (Say.owner(), Sureness.WEAK), "telegram", _HOME),
        ({"party": _PERSON}, (Say.owner(), Sureness.STRONG), "telegram", _HOME),
        ({"party": _PERSON}, (Say.owner(), LOWERS_NOTHING), "telegram", _HOME),
        # The hub chat: by its say and level alone, never its party.
        ({"party": _UNKNOWN}, (Say.owner(), Sureness.WEAK), "conversation", _HOME),
        ({"party": _OUTSIDE}, (Say.owner(), Sureness.NORMAL), "conversation", _HOME),
        ({"party": _PERSON}, (Say.owner(), Sureness.NONE), "conversation", ANYONES),
        # An approval's outcome: by its say alone, its request's people at normal.
        ({"party": None}, (Say.owner(), LOWERS_NOTHING), "approvals", _HOME),
        ({"party": None}, (Say.owner(), Sureness.NONE), "approvals", _HOME),
        ({"party": None}, (Say.owner(), Sureness.WEAK), "approvals", _HOME),
        (
            {"party": None},
            (ADDS_NO_ONE, LOWERS_NOTHING),
            "approvals",
            (ADDS_NO_ONE, LOWERS_NOTHING),
        ),
        # Already anyone's, or adding no one: kept.
        ({"party": _OUTSIDE}, (Say.a_stranger(), Sureness.NONE), "telegram", ANYONES),
        ({"forwarded_from": _FORWARD}, (Say.a_stranger(), Sureness.NONE), "telegram", ANYONES),
        (
            {"party": _OUTSIDE},
            (ADDS_NO_ONE, LOWERS_NOTHING),
            "telegram",
            (ADDS_NO_ONE, LOWERS_NOTHING),
        ),
        # A party no build wrote: left for the decoder.
        ({"party": {"kind": "nope"}}, (Say.owner(), Sureness.WEAK), "telegram", None),
        ({"party": {"kind": "nope"}}, (Say.owner(), Sureness.WEAK), "conversation", None),
    ],
)
def test_each_message_is_given_its_voices(
    message: dict[str, Any],
    said: tuple[SayField, LevelField],
    channel_type: str | None,
    expected: tuple[SayField, LevelField] | None,
) -> None:
    """§5:1, §5:2: a message naming a person is that person at normal, and one whose words
    no person was established for is anyone's at none."""
    assert message_voices(message, said, channel_type=channel_type) == expected


def test_a_forward_the_old_upgrade_gave_the_owners_say_is_given_anyones_voice() -> None:
    """The fixture's forward: the forwarded message anyone's at none, the owner's own at
    normal, and the input folded again to the owner at normal with anyone's voice."""
    stored = _previous()["activation:forward"]
    trigger = stored["processing_record"]["trigger"]

    folded = refold_inputs(stored)

    assert folded is not None
    own, forward = trigger["messages"]
    assert (own["say"], own["level"]) == (_OWNER, "normal")
    assert (forward["say"], forward["level"]) == said_json(ANYONES)
    assert (trigger["say"], trigger["level"]) == (_BOTH, "normal")
    assert [one != two for one, two in folded.messages] == [True, True]
    EpisodicMemory.model_validate(stored)


@pytest.mark.parametrize(("party", "level"), [(_UNKNOWN, "weak"), (_OUTSIDE, "normal")])
def test_a_hub_chat_message_whose_party_is_outside_keeps_the_owner_at_normal(
    party: dict[str, Any], level: str
) -> None:
    """§5:2: a hub chat message taken in after its sender's link no longer read as the
    owner's: its party unknown or outside, its say the owner's as written. Read by its say
    and level alone, it is the owner at normal, and the joined input folds to it."""
    stored = _previous()["activation:joined"]
    joined = stored["processing_record"]["joined"][0]
    message = {**joined["messages"][0], "forwarded_from": None, "party": party, "say": _OWNER}
    message["level"] = level
    joined.update(channel=_HUB_CHAT, messages=[message], say=_OWNER, level=level)

    assert refold_inputs(stored) is not None
    held = _stepped(stored)
    assert held.processing_record is not None
    (one,) = held.processing_record.joined
    assert (one.say, one.level) == _HOME
    assert [(each.say, each.level) for each in one.messages] == [_HOME]


def test_a_hub_chat_message_recorded_at_none_is_anyones() -> None:
    """§5:2: a hub chat message recorded at none is anyone's, whatever its say names."""
    stored = _previous()["activation:joined"]
    joined = stored["processing_record"]["joined"][0]
    message = {**joined["messages"][0], "forwarded_from": None, "party": _PERSON}
    message.update(say=_OWNER, level="none")
    joined.update(channel=_HUB_CHAT, messages=[message], say=_OWNER, level="none")

    assert refold_inputs(stored) is not None
    assert (message["say"], message["level"]) == said_json(ANYONES)
    assert (joined["say"], joined["level"]) == said_json(ANYONES)
    assert episode_said(_stepped(stored), _HOME) == (Say.owner_with_a_stranger(), Sureness.NORMAL)


@pytest.mark.parametrize(
    ("say", "level", "expected"),
    [
        (_OWNER, "lowers_nothing", (_OWNER, "normal")),
        (_OWNER, "none", (_OWNER, "normal")),
        (_OWNER, "weak", (_OWNER, "normal")),
        ("adds_no_one", "lowers_nothing", ("adds_no_one", "lowers_nothing")),
    ],
)
def test_a_joined_approvals_outcome_is_its_requests_people_at_normal(
    say: Any, level: str, expected: tuple[Any, str]
) -> None:
    """§5:2, ADR-0361 §3:6: a joined approval's outcome carries no one's words, its
    message's party none; read by its say alone, the people its say names at normal, and
    one adding no one kept. It adds no stranger to the episode."""
    stored = _previous()["activation:joined"]
    joined = stored["processing_record"]["joined"][0]
    message = {**joined["messages"][0], "forwarded_from": None, "party": None}
    message.update(say=say, level=level)
    joined.update(channel=_APPROVALS, messages=[message], say=say, level=level)

    assert refold_inputs(stored) is not None
    assert (message["say"], message["level"]) == expected
    assert (joined["say"], joined["level"]) == expected
    assert episode_said(_stepped(stored), _HOME) == _HOME


@pytest.mark.parametrize("said", [(_OWNER, "weak"), (_OWNER, "normal"), (_STRANGER, "none")])
def test_a_sources_report_is_anyones(said: tuple[dict[str, Any], str]) -> None:
    """§5:3, ADR-0351 §3:5: a source's report records no messages and arrives as anyone's at
    none; ADR-0395's upgrade gave one the owner's say at weak by its outside party. It is
    anyone's at none, and the episode its home's people with anyone's voice."""
    stored = _previous()["activation:own"]
    trigger = stored["processing_record"]["trigger"]
    trigger.update(
        target=_EVENTS,
        channel=_EVENTS,
        messages=[],
        senders=[],
        parties=[_SOURCE],
        say=said[0],
        level=said[1],
    )

    folded = refold_inputs(stored)

    assert folded is not None
    assert (trigger["say"], trigger["level"]) == said_json(ANYONES)
    assert episode_said(_stepped(stored), _HOME) == (Say.owner_with_a_stranger(), Sureness.NORMAL)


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
