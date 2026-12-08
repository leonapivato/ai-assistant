"""The switch, through the production root: every store it builds withholds (ADR-0383 §7:10).

Milestone 22's B11c. The composition root builds each of its six stores in one mode,
:data:`~ai_assistant.app.composition.SIGHT_MODE`, which this build sets to withholding,
and handed the observer the same value (§7:13) until the observer was removed while
ADR-0416 stands (§3:1, §5:1), its cases with it. The counting build these cases compare
with is the same root with that one value set back to counting, which is what starting the
first deploy's build again amounts to.

What is shown here, each through the root as it is (the model-facing seams alone
substituted, :mod:`phases_composition_support`), and the lines of #3709 it stands for:

- every store the root builds is built in the one mode;
- an owner's work, at normal and lowered to weak, reads, is shown and writes exactly what
  the counting build's does: every rendered model input byte for byte, the chat, and the
  episode frozen ("Nothing changes for what the owner asks");
- a work by a link lowered to none, an unidentified sender's, reads none of the owner's
  records, its own chat's earlier messages and a memory recall would find included, and
  still begins its turn, answers and has its turn recorded (ADR-0387 §8); and every input
  it is shown is the one it is shown on a hub holding none of the owner's records, so
  nothing withheld is marked, counted or named ("An unidentified sender's work reads none
  of the owner's records", "Withheld means absent");
- a work whose facts were not recorded captures its episode, freezes it and has its turn
  recorded (ADR-0388 §5, #3763).

**Nothing here opens a socket or contacts a hub.**
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

import pytest
from phases_composition_support import (
    PHONE,
    build_phased,
)
from structlog.testing import capture_logs

from ai_assistant.app import build_engine, composition
from ai_assistant.core.config import EmbedderKind, Settings
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    Account,
    Conversation,
    EpisodicMemory,
    MessageAuthor,
    ScoreSightMode,
    SightMode,
    Sureness,
    lowest_sureness,
)
from ai_assistant.memory.conversation_store import SqliteConversationStore
from ai_assistant.memory.notification_store import SqliteNotificationStore
from ai_assistant.memory.person_model_store import SqlitePersonModelStore
from ai_assistant.memory.sqlite_store import SqliteMemoryStore
from ai_assistant.memory.story_store import SqliteStoryStore
from ai_assistant.orchestration import work_facts
from ai_assistant.planning.sqlite_store import SqlitePlanStore
from ai_assistant.testing.memories import memory, said_support

if TYPE_CHECKING:
    from pathlib import Path

    from phases_composition_support import Phased


pytestmark = pytest.mark.anyio

#: The six store classes the root builds, each of which binds to a sight (§7:1).
_STORES: Final = (
    SqliteMemoryStore,
    SqliteStoryStore,
    SqlitePersonModelStore,
    SqlitePlanStore,
    SqliteConversationStore,
    SqliteNotificationStore,
)

#: What the owner says first, which no work of an unidentified sender reads.
_SAID: Final = "the boat code is 7731"
#: A memory of the owner's, which recall finds for the question below.
_KEPT: Final = "The boat code is kept in the blue tin."
#: The question the second work asks.
_ASKED: Final = "what is the boat code?"
#: The account the phone's messages are read by, whose link a case lowers.
_PHONE_ACCOUNT: Final = Account(kind="conversation", identifier=PHONE.device_id)

#: A time as the briefing renders it, to the minute, and a date, long or short: two
#: builds run a minute apart render a different one, and nothing else of a time.
_TIME: Final = re.compile(r"\b\d{1,2}:\d{2} [ap]m\b")
_DATE: Final = re.compile(
    r"\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]* \d{1,2} "
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}\b"
)


def _timeless(text: str) -> str:
    """``text`` with each rendered time and date named alike."""
    return _DATE.sub("<date>", _TIME.sub("<time>", text))


# --- the one mode -------------------------------------------------------------------------


def _within(held: object) -> list[object]:
    """What one object holds: a container's items, a callable's object and closure, and,
    for this package's objects, their attributes and slots."""
    if isinstance(held, dict):
        return list(held.values())
    if isinstance(held, (list, tuple, set, frozenset)):
        return list(held)
    inner = [getattr(held, name, None) for name in ("__self__", "func", "__wrapped__")]
    within = [one for one in inner if one is not None]
    for cell in getattr(held, "__closure__", None) or ():
        try:
            within.append(cell.cell_contents)
        except ValueError:  # an empty cell
            continue
    if type(held).__module__.startswith("ai_assistant"):
        within.extend(getattr(held, "__dict__", {}).values())
        slots = (name for kind in type(held).__mro__ for name in getattr(kind, "__slots__", ()))
        within.extend(getattr(held, name) for name in slots if hasattr(held, name))
    return within


def _held(root: object) -> list[object]:
    """Every object the composed engine reaches that carries a store's mode.

    Walks the object graph from ``root`` through attributes, slots, containers, bound
    methods, partials and closures, into this package's objects alone, so a store a later
    change builds is found wherever it is held, without naming where.
    """
    found: list[object] = []
    seen: set[int] = set()
    stack: list[object] = [root]
    while stack:
        held = stack.pop()
        if id(held) in seen:
            continue
        seen.add(id(held))
        if type(held).__module__.startswith("ai_assistant") and "_sight_mode" in getattr(
            held, "__dict__", {}
        ):
            found.append(held)
        stack.extend(_within(held))
    return found


def _mode_of(store: object) -> object:
    """The mode a store found by :func:`_held` was built in."""
    return vars(store)["_sight_mode"]


async def test_every_store_the_root_builds_withholds(
    tmp_path: Path,
) -> None:
    """§7:10: the six stores are built in the one mode, withholding, and nothing else
    decides it. Every object the engine reaches that carries a store's mode carries it, so
    a store built later without the argument, which counts by default, fails here."""
    engine = build_engine(
        Settings(embedder=EmbedderKind.HASHING, person_model=True), data_dir=tmp_path
    )
    try:
        held = _held(engine)
        assert {type(one) for one in held} >= set(_STORES), "the walk reaches all six"
        assert all(_mode_of(one) is SightMode.WITHHOLD for one in held), [
            type(one).__name__ for one in held if _mode_of(one) is SightMode.COUNT
        ]
    finally:
        await engine.aclose()
    assert composition.SIGHT_MODE is SightMode.WITHHOLD


async def test_the_counting_build_is_the_same_root_with_the_one_value_set_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The undo of the switch: with the root's one value counting, every store counts and
    nothing else changes. The comparisons below rest on it."""
    monkeypatch.setattr(composition, "SIGHT_MODE", SightMode.COUNT)
    engine = build_engine(
        Settings(embedder=EmbedderKind.HASHING, person_model=True), data_dir=tmp_path
    )
    try:
        held = _held(engine)
        assert {type(one) for one in held} >= set(_STORES)
        assert all(_mode_of(one) is SightMode.COUNT for one in held)
    finally:
        await engine.aclose()


async def test_the_conversation_store_alone_is_built_adding_by_score(tmp_path: Path) -> None:
    """ADR-0393 §7:1: one value beside the stores' mode, adding, the conversation store's.

    A message is the one kind a bound sees by score (§6:2, ADR-0399 §2:1), so the
    conversation store is the one the root hands
    :data:`~ai_assistant.app.composition.SCORE_SIGHT_MODE`; every other store sees by home
    alone and carries none.
    """
    engine = build_engine(
        Settings(embedder=EmbedderKind.HASHING, person_model=True), data_dir=tmp_path
    )
    try:
        scored = [one for one in _held(engine) if "_score_mode" in vars(one)]
        assert scored
        assert all(isinstance(one, SqliteConversationStore) for one in scored)
        assert all(vars(one)["_score_mode"] is ScoreSightMode.ADD for one in scored)
    finally:
        await engine.aclose()
    assert composition.SCORE_SIGHT_MODE is ScoreSightMode.ADD


# --- a work, through the root --------------------------------------------------------------


@dataclass
class _Run:
    """What one build left: the second work's rendered inputs, the chat and its episodes."""

    phased: Phased
    conversation: str
    inputs: list[str]
    messages: list[tuple[MessageAuthor, str]]
    episode: EpisodicMemory
    recorded: Conversation


def _rendered(phased: Phased, models: int, rounds: int) -> list[str]:
    """Every input a model was handed from the given counts on, as rendered."""
    understood = [repr(one) for one in phased.model.calls[models:]]
    planned = [one.exchange.model_dump_json() for one in phased.completer.calls[rounds:]]
    return [*understood, *planned]


async def _link(phased: Phased) -> str:
    identities = phased.engine._identities
    assert identities is not None
    link = await identities.find_link(_PHONE_ACCOUNT)
    assert link is not None
    return link.id


async def _lower(phased: Phased, level: Sureness) -> None:
    identities = phased.engine._identities
    assert identities is not None
    lowered_to = (
        UNKNOWN if level is Sureness.NONE else level
    )  # a lowering to none is one to Unknown (ADR-0417 §5:5)
    await identities.lower(await _link(phased), lowered_to, by=OWNER_PERSON_ID)


async def _second_work(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: SightMode,
    *,
    level: Sureness = Sureness.NORMAL,
    owners: bool = True,
) -> _Run:
    """The owner's first work and a kept memory, then a second work at ``level``.

    With ``owners`` false, the first work is not run and nothing is kept: the hub holds
    none of the owner's records when the second work runs.
    """
    monkeypatch.setattr(composition, "SIGHT_MODE", mode)
    phased = build_phased(tmp_path, monkeypatch)
    engine = phased.engine
    try:
        await engine.start()
        conversation = await phased.start_conversation()
        if owners:
            first = await phased.say(_SAID, conversation)
            await phased.memory.add(memory("m-kept", _KEPT, said_support(first.address)))
        if level is not Sureness.NORMAL:
            await _lower(phased, level)
        models, rounds = len(phased.model.calls), len(phased.completer.calls)
        second = await phased.say(_ASKED, conversation)
        inputs = _rendered(phased, models, rounds)
        messages = [(one.author, one.text) for one in await phased.messages(conversation)]
        episode = await phased.stored(second.address)
        recorded = await phased.conversations.get(conversation)
    finally:
        await engine.aclose()
    assert episode is not None
    assert recorded is not None
    return _Run(phased, conversation, inputs, messages, episode, recorded)


def _normalized(run: _Run) -> list[str]:
    """The run's inputs, its own ids and the rendered times named alike."""
    activation = run.episode.id.removeprefix("activation:")
    return [
        _timeless(one.replace(activation, "<work>").replace(run.conversation, "<chat>"))
        for one in run.inputs
    ]


def _frozen(run: _Run) -> dict[str, Any]:
    """The second work's frozen episode, its ids and instants left out."""
    dumped = json.loads(run.episode.model_dump_json(exclude={"id"}))
    text = json.dumps(dumped, sort_keys=True)
    text = text.replace(run.episode.id.removeprefix("activation:"), "<work>")
    text = text.replace(run.conversation, "<chat>")
    text = re.sub(r"\d{4}-\d{2}-\d{2}T[0-9:.]+(?:Z|[+-]\d{2}:\d{2})?", "<at>", text)
    text = re.sub(r"\b[0-9a-f]{32}\b", "<minted>", text)
    text = re.sub(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", "<id>", text)
    result: dict[str, Any] = json.loads(text)
    return result


@pytest.mark.parametrize("level", [Sureness.NORMAL, Sureness.WEAK], ids=["normal", "weak"])
async def test_the_owners_work_reads_is_shown_and_writes_as_the_counting_builds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, level: Sureness
) -> None:
    """#3709's first promise: every work for the owner reads what it reads today. At
    normal and lowered to weak, the second work's every rendered model input, the chat it
    leaves and the episode it freezes are the counting build's, byte for byte."""
    withheld = await _second_work(
        tmp_path / "withhold", monkeypatch, SightMode.WITHHOLD, level=level
    )
    counted = await _second_work(tmp_path / "count", monkeypatch, SightMode.COUNT, level=level)
    record = withheld.episode.processing_record
    assert record is not None
    premise = lowest_sureness(record.trigger.score, record.trigger.senders[0].speaker)
    assert premise is level, "the premise: the owner at this level"
    assert record.trigger.senders[0].person == OWNER_PERSON_ID

    shown = "".join(withheld.inputs)
    assert _SAID in shown, "the owner's work is shown its chat's earlier messages"
    assert _KEPT in shown, "and recalls the owner's memory"
    assert _normalized(withheld) == _normalized(counted)
    assert withheld.messages == counted.messages
    assert _frozen(withheld) == _frozen(counted)
    assert withheld.episode.home == counted.episode.home


async def test_a_work_by_a_link_lowered_to_none_reads_none_of_the_owners_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#3709, SEE-27, ADR-0387 §8: an unidentified sender's work reads nothing of the
    owner's, its chat's earlier messages and a memory recall would find included; it
    begins its turn, answers, and has its turn recorded and its episode frozen. And
    withheld means absent: each input it is shown is the one the same work is shown on a
    hub holding none of the owner's records, so nothing withheld is marked, counted or
    named."""
    withheld = await _second_work(
        tmp_path / "withhold", monkeypatch, SightMode.WITHHOLD, level=Sureness.NONE
    )
    alone = await _second_work(
        tmp_path / "alone", monkeypatch, SightMode.WITHHOLD, level=Sureness.NONE, owners=False
    )
    record = withheld.episode.processing_record
    assert record is not None
    (sender,) = record.trigger.senders
    # The premise: a link lowered to none, so the sender is not identified (ADR-0383 §6's
    # table: the work's sight has an anyone bound beside the owner's).
    assert sender.speaker == UNKNOWN

    shown = "".join(withheld.inputs)
    assert withheld.inputs, "it was planned"
    assert "7731" not in shown
    assert "blue tin" not in shown
    assert _normalized(withheld) == _normalized(alone)

    begun = [one for one in record.stages if one.stage.value == "begin_conversation"]
    assert [one.outcome.value for one in begun] == ["done"]
    assert withheld.messages[-2:] == [
        (MessageAuthor.USER, _ASKED),
        (MessageAuthor.ASSISTANT, "Noted."),
    ]
    assert withheld.recorded.last_turn_at is not None, "its turn was recorded"
    processing = withheld.episode.processing_record
    assert processing is not None
    assert not processing.is_open, "its episode froze"


async def test_a_work_whose_facts_were_not_recorded_captures_and_records_its_turn(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#3763, ADR-0388 §5: a work whose facts could not be recorded has a work's sight of
    an anyone bound and its own activation, so under withholding stores it reads its own
    episode back: the capture is recorded, not degraded, the episode freezes, and the
    conversation records its turn."""

    def defect(*_args: object, **_kwargs: object) -> object:
        msg = "a defect"
        raise RuntimeError(msg)

    monkeypatch.setattr(composition, "SIGHT_MODE", SightMode.WITHHOLD)
    phased = build_phased(tmp_path, monkeypatch)
    engine = phased.engine
    try:
        await engine.start()
        conversation = await phased.start_conversation()
        monkeypatch.setattr(work_facts, "started", defect)
        with capture_logs() as logs:
            turn = await phased.say("hello there", conversation)
        episode = await phased.stored(turn.address)
        recorded = await phased.conversations.get(conversation)
        answered = await phased.answered(conversation)
    finally:
        await engine.aclose()
    events = [one["event"] for one in logs]
    assert "work_facts_unrecorded" in events, "the premise: its facts were not recorded"
    assert "activation_capture_degraded" not in events
    assert episode is not None
    record = episode.processing_record
    assert record is not None
    assert not record.is_open, "its episode froze"
    assert recorded is not None
    assert recorded.last_turn_at is not None, "its turn was recorded"
    assert answered == ["Noted."]
