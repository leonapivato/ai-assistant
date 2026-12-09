"""The audience switch, through the production root: the cut, the send check and sight by score.

Milestone 23's first switch (#3798, half A). The root moves three values and no other:
:data:`~ai_assistant.app.composition.CUT_MODE` decides (ADR-0394 §6:5),
:data:`~ai_assistant.app.composition.SEND_CHECK_MODE` decides (ADR-0396 §9:4), and
:data:`~ai_assistant.app.composition.SCORE_SIGHT_MODE` adds (ADR-0393 §7:1, ADR-0399), so
ADR-0393 §4:4 ends in this build (ADR-0396 §8:2). :data:`~ai_assistant.app.composition.SIGHT_MODE`
stays as it was. :data:`~ai_assistant.app.composition.SAY_CHECK_MODE` stayed counting in that
build and decides from the authority switch, the build after it (ADR-0397 §7:6).

So the build these cases prove is the audience switch's own: the root with
:data:`~ai_assistant.app.composition.SAY_CHECK_MODE` set back to counting by hand
(:func:`audience_switched`). The counting build they compare with is the same root with all
four values set back (:func:`counting`), which is what starting the build before it again
amounts to. The authority switch's own proofs are ``test_composition_authority_switch.py``'s.

Here, the pins and the owner's own work: in their own chat at its own level, at normal, with
a link lowered to weak, and continuing a story, every rendered model input, the chat and the
episode frozen are the counting build's, save the shown and the mark the processing record
now carries (ADR-0394 §3:3), which are the owner's.

**Nothing here opens a socket or contacts a hub.**
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from phases_composition_support import (
    PHONE,
    REPLY,
    UNDERSTANDING_INSTRUCTIONS,
    Phased,
    build_phased,
    structured_through,
)
from structlog.testing import capture_logs

from ai_assistant.app import composition
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    Account,
    MessageAuthor,
    PeopleSet,
    ScoreSightMode,
    SightMode,
    Sureness,
    Viewers,
    lowest_sureness,
)
from ai_assistant.memory.conversation_store import SqliteConversationStore
from ai_assistant.models import PydanticAIProvider
from ai_assistant.orchestration import cut as cut_module
from ai_assistant.orchestration.cut import (
    GROUNDS_CUT_COUNTED,
    GROUNDS_RUN_COUNTED,
    CutMode,
    has_a_sender,
)
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.orchestration.send_check import SendCheckMode
from ai_assistant.testing import OWNERS_SCORE, FakeModelProvider
from ai_assistant.testing.memories import memory, said_support

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path

    from ai_assistant.core.types import EpisodicMemory, Message
    from ai_assistant.orchestration.activation_state import ActivationState

pytestmark = pytest.mark.anyio

ANYONE: Final = PeopleSet.anyone()
OWNER: Final = PeopleSet.owner()

#: What the owner says first, and the memory recall finds for the second question.
_SAID: Final = "the boat code is 7731"
_KEPT: Final = "The boat code is kept in the blue tin."
_ASKED: Final = "what is the boat code?"
#: The account the phone's messages are read by, whose link a case lowers.
_PHONE_ACCOUNT: Final = Account(kind="conversation", identifier=PHONE.device_id)

#: A time as the briefing renders it, to the minute, and a date, long or short.
_TIME: Final = re.compile(r"\b\d{1,2}:\d{2} [ap]m\b")
_DATE: Final = re.compile(
    r"\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]* \d{1,2} "
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}\b"
)


def counting(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set the root's three values back, and ADR-0397's check with them: the counting build,
    as it was live before the audience switch, both halves counting."""
    monkeypatch.setattr(composition, "CUT_MODE", CutMode.COUNT)
    monkeypatch.setattr(composition, "SEND_CHECK_MODE", SendCheckMode.COUNT)
    monkeypatch.setattr(composition, "SCORE_SIGHT_MODE", ScoreSightMode.COUNT)
    monkeypatch.setattr(composition, "SAY_CHECK_MODE", SayCheckMode.COUNT)


def audience_switched(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set ADR-0397's check back to counting alone: the audience switch's build, its three
    values deciding and the authority half counting, as it was live before the authority
    switch."""
    monkeypatch.setattr(composition, "SAY_CHECK_MODE", SayCheckMode.COUNT)


def understood_as(
    phased: Phased, monkeypatch: pytest.MonkeyPatch, reply: Callable[[Sequence[Message]], str]
) -> Phased:
    """``phased`` with understanding answered by ``reply`` instead, every call recorded."""
    model = FakeModelProvider(reply)

    async def complete(
        _self: PydanticAIProvider, messages: Sequence[Message], *, model_name: str | None = None
    ) -> Message:
        del model_name
        return await model.complete(messages)

    async def complete_named(
        self: PydanticAIProvider, messages: Sequence[Message], *, model: str | None = None
    ) -> Message:
        return await complete(self, messages, model_name=model)

    monkeypatch.setattr(PydanticAIProvider, "complete", complete_named)
    monkeypatch.setattr(
        PydanticAIProvider, "complete_structured", structured_through(complete_named)
    )
    return replace(phased, model=model)


# --- the pins -----------------------------------------------------------------------------


def test_the_three_values_move_and_the_stores_sight_stays() -> None:
    """ADR-0394 §6:5, ADR-0396 §9:4, ADR-0393 §7:1: the switch is three values of the
    root's; the stores' sight stays where it was. ADR-0397's check, which stayed counting in
    the audience switch's build, decides from the authority switch (§7:6), which needs the
    cut deciding."""
    assert composition.CUT_MODE is CutMode.DECIDE
    assert composition.SEND_CHECK_MODE is SendCheckMode.DECIDE
    assert composition.SCORE_SIGHT_MODE is ScoreSightMode.ADD
    assert composition.SIGHT_MODE is SightMode.WITHHOLD
    assert composition.SAY_CHECK_MODE is SayCheckMode.DECIDE


async def test_the_engine_the_authorizer_and_the_conversation_store_are_built_in_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each value reaches the one object it is constructed into, and ADR-0393 §4:4 has
    ended: the engine records the mark (ADR-0396 §8:2). The stores' two sight modes are
    read by nothing from ADR-0420's PI-a (§6:10)."""
    built = build_phased(tmp_path, monkeypatch)
    try:
        engine = built.engine
        assert engine._cut_mode is CutMode.DECIDE
        phases = engine._phases
        assert phases is not None
        assert phases._authorizing._deciding is True
        assert phases._authorizing.say_check is SayCheckMode.DECIDE
        assert phases.say_check_mode is SayCheckMode.DECIDE
        assert engine._records_mark is True
        store = built.conversations
        assert isinstance(store, SqliteConversationStore)
        # ADR-0420 §6:10: no store reads a sight mode from PI-a, so none keeps one.
        assert "_score_mode" not in vars(store)
        assert "_sight_mode" not in vars(store)
    finally:
        await built.engine.aclose()


# --- the owner's own work, unchanged ------------------------------------------------------


@dataclass
class OwnersRun:
    """What one build left of the owner's second work in their own chat."""

    conversation: str
    inputs: list[str]
    messages: list[tuple[MessageAuthor, str, PeopleSet, Any, Any]]
    episode: EpisodicMemory


def rendered(phased: Phased, models: int, rounds: int) -> list[str]:
    """Every input a model was handed from the given counts on, as rendered."""
    understood = [repr(one) for one in phased.model.calls[models:]]
    planned = [one.exchange.model_dump_json() for one in phased.completer.calls[rounds:]]
    return [*understood, *planned]


def _belonging(messages: Sequence[Message]) -> str:
    """Understanding naming the earlier turn it is shown as belonging with this one."""
    if messages[0].content not in UNDERSTANDING_INSTRUCTIONS:
        return "Noted."
    links = ["H1"] if 'label="H1"' in str(messages[-1].content) else []
    return json.dumps({"understanding": "As said.", "belongs_to": links})


def _asking(messages: Sequence[Message]) -> str:
    """Understanding asking, on every run, to look narrower (ADR-0412 §4:3)."""
    if messages[0].content not in UNDERSTANDING_INSTRUCTIONS:
        return "Noted."
    return json.dumps({"understanding": "As said.", "look_narrower": True})


async def owners_second_work(  # noqa: PLR0913 — the build, its level, and what understanding says
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    deciding: bool,
    level: Sureness = Sureness.NORMAL,
    story: bool = False,
    asks: bool = False,
) -> OwnersRun:
    """The owner's first work and a kept memory, then a second work at ``level``.

    With ``story``, understanding names the matter it is shown, so the second work
    continues the first's story; with ``asks``, understanding asks to look narrower on every
    run (ADR-0412 §4:3). ``deciding`` is the audience switch's build
    (:func:`audience_switched`); otherwise the build before it (:func:`counting`).
    """
    if deciding:
        audience_switched(monkeypatch)
    else:
        counting(monkeypatch)
    phased = build_phased(tmp_path, monkeypatch)
    if story:
        phased = understood_as(phased, monkeypatch, _belonging)
    if asks:
        phased = understood_as(phased, monkeypatch, _asking)
    engine = phased.engine
    try:
        await engine.start()
        conversation = await phased.start_conversation()
        first = await phased.say(_SAID, conversation)
        await phased.memory.add(memory("m-kept", _KEPT, said_support(first.address)))
        if level is not Sureness.NORMAL:
            identities = engine._identities
            assert identities is not None
            link = await identities.find_link(_PHONE_ACCOUNT)
            assert link is not None
            lowered_to = (
                UNKNOWN if level is Sureness.NONE else level
            )  # a lowering to none is one to Unknown (ADR-0417 §5:5)
            await identities.lower(link.id, lowered_to, by=OWNER_PERSON_ID)
        models, rounds = len(phased.model.calls), len(phased.completer.calls)
        second = await phased.say(_ASKED, conversation)
        inputs = rendered(phased, models, rounds)
        messages = [
            (one.author, one.text, one.placement.reach, one.placement.set_by, one.placement.set_at)
            for one in await phased.messages(conversation)
        ]
        episode = await phased.stored(second.address)
    finally:
        await engine.aclose()
    assert episode is not None
    return OwnersRun(conversation, inputs, messages, episode)


def _timeless(text: str) -> str:
    return _DATE.sub("<date>", _TIME.sub("<time>", text))


def normalized(run: OwnersRun) -> list[str]:
    """The run's inputs, its own ids and the rendered times named alike."""
    activation = run.episode.id.removeprefix("activation:")
    return [
        _timeless(one.replace(activation, "<work>").replace(run.conversation, "<chat>"))
        for one in run.inputs
    ]


def frozen(run: OwnersRun, *, exclude: frozenset[str] = frozenset()) -> dict[str, Any]:
    """The work's frozen episode, its ids and instants named alike, ``exclude`` left out of
    its processing record and of each run the record holds."""
    dumped = json.loads(run.episode.model_dump_json(exclude={"id"}))
    record = dumped.get("processing_record") or {}
    for name in exclude:
        record.pop(name, None)
        for runs in ("understanding", "rounds", "digests"):
            for one in record.get(runs) or ():
                one.pop(name, None)
    text = json.dumps(dumped, sort_keys=True)
    text = text.replace(run.episode.id.removeprefix("activation:"), "<work>")
    text = text.replace(run.conversation, "<chat>")
    text = re.sub(r"\d{4}-\d{2}-\d{2}T[0-9:.]+(?:Z|[+-]\d{2}:\d{2})?", "<at>", text)
    text = re.sub(r"\b[0-9a-f]{32}\b", "<minted>", text)
    text = re.sub(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", "<id>", text)
    result: dict[str, Any] = json.loads(text)
    return result


def _instantless(
    messages: list[tuple[MessageAuthor, str, PeopleSet, Any, Any]],
) -> list[tuple[Any, ...]]:
    """Each message, its score's instant named only as set or not."""
    return [(*one[:4], one[4] is not None) for one in messages]


def _shown_and_marks(episode: EpisodicMemory) -> list[PeopleSet]:
    record = episode.processing_record
    assert record is not None
    # ADR-0417 §9: the processing record keeps no mark; the mark scores the episode.
    return [
        *(one.shown for one in record.understanding),
        *(one.shown for one in record.rounds),
        *(one.shown for one in record.digests),
    ]


def _runs_stamps(episode: EpisodicMemory) -> list[list[tuple[str, str, Sureness | None]]]:
    """Each run's stamps, in the order the record holds the runs: who speaks, the viewers
    and the sureness, each named apart so a frozen comparison leaving the score out still
    holds every one of them (ADR-0417 §6's row: a run carries the work's say and level
    when it ran, converted with its shown)."""
    record = episode.processing_record
    assert record is not None
    runs = (*record.understanding, *record.rounds, *record.digests)
    return [
        sorted(
            (
                (repr(one.speaker), one.viewers.model_dump_json(), one.sureness)
                for one in run.score.stamps
            ),
            key=repr,
        )
        for run in runs
    ]


def _voices(episode: EpisodicMemory) -> list[list[tuple[str, Sureness | None]]]:
    """Each run's speakers, each at its sureness, its viewers left out."""
    return [
        sorted({(who, sure) for who, _, sure in run}, key=repr) for run in _runs_stamps(episode)
    ]


def _viewers(episode: EpisodicMemory) -> list[set[str]]:
    """Each run's stamps' viewers."""
    return [{viewers for _, viewers, _ in run} for run in _runs_stamps(episode)]


def _without_the_episodes_score(dumped: dict[str, Any]) -> dict[str, Any]:
    """A frozen episode with its own score left out, held apart by :func:`_alike_scores`."""
    return {name: value for name, value in dumped.items() if name != "score"}


def _alike_scores(deciding: EpisodicMemory, counted: EpisodicMemory) -> None:
    """The two builds' episodes' own scores, held apart from the frozen comparison.

    An episode's score holds every stamp of its parts (ADR-0417 §4:13, §6:2), its runs'
    among them, and a run's viewers are its shown once the mark is recorded and anyone
    while not (§6's row). So the two hold the same derived say, level, placement and home,
    each holds every stamp of its own runs, and the two are the same stamps once each takes
    in the other's runs' stamps: they differ by their runs' viewers alone.
    """
    assert (deciding.say, deciding.level, deciding.placement, deciding.home) == (
        counted.say,
        counted.level,
        counted.placement,
        counted.home,
    )

    def runs(episode: EpisodicMemory) -> set[object]:
        record = episode.processing_record
        assert record is not None
        held = (*record.understanding, *record.rounds, *record.digests)
        return {stamp for run in held for stamp in run.score.stamps}

    decided, count = set(deciding.score.stamps), set(counted.score.stamps)
    assert runs(deciding) <= decided
    assert runs(counted) <= count
    assert decided | runs(counted) == count | runs(deciding)


@pytest.mark.parametrize(
    ("level", "story", "asks"),
    [
        (Sureness.NORMAL, False, False),
        (Sureness.WEAK, False, False),
        (Sureness.NORMAL, True, False),
        (Sureness.NORMAL, False, True),
    ],
    ids=["normal", "weak", "continuing-a-story", "understanding-asking"],
)
async def test_the_owners_work_in_their_own_chat_is_the_counting_builds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, level: Sureness, *, story: bool, asks: bool
) -> None:
    """#3798: "For the owner on their own private chats, with no outside content, nothing
    changes." The second work's every rendered model input, the chat it leaves, each
    message's score included, and the episode it freezes are the counting build's, byte
    for byte; the one thing written beside them is ADR-0394 §3:3's record of the shown and
    the mark, which are the owner's, as the floor and the cut are. ADR-0412 §4:3: there,
    understanding asking to look narrower re-runs nothing."""
    deciding = await owners_second_work(
        tmp_path / "decide", monkeypatch, deciding=True, level=level, story=story, asks=asks
    )
    counted = await owners_second_work(
        tmp_path / "count", monkeypatch, deciding=False, level=level, story=story, asks=asks
    )
    record = deciding.episode.processing_record
    assert record is not None
    # ADR-0418 §5:6: a sender's level is read from its input's score.
    assert lowest_sureness(record.trigger.score, record.trigger.senders[0].speaker) is level, (
        "the premise: the owner at this level"
    )
    assert record.trigger.senders[0].person == OWNER_PERSON_ID
    if story:
        assert record.understanding[-1].story_links, "the premise: it continues a story"

    shown = "".join(deciding.inputs)
    assert _SAID in shown, "the owner's work is shown its chat's earlier messages"
    assert _KEPT in shown, "and recalls the owner's memory"
    assert normalized(deciding) == normalized(counted)
    assert _instantless(deciding.messages) == _instantless(counted.messages)
    assert record.rerun is None, "it did not re-run"
    # ADR-0417 §9: a run stores the score its shown is derived from, so the frozen
    # comparison leaves the runs' scores out, and the episode's own that holds theirs
    # (§4:13), and each is held apart below.
    excluded = frozenset({"mark", "shown", "score"})
    assert _without_the_episodes_score(
        frozen(deciding, exclude=excluded)
    ) == _without_the_episodes_score(frozen(counted, exclude=excluded))
    _alike_scores(deciding.episode, counted.episode)
    # Each run carries the work's say and level when it ran (ADR-0417 §6's row): the
    # owner alone, at the level the owner's link gives, in both builds alike; its viewers
    # are its shown, the owner's, once the mark is recorded, and anyone while not.
    runs = len(_runs_stamps(counted.episode))
    assert runs == len(_runs_stamps(deciding.episode)) > 0
    owner_at_level = [(repr(OWNER_PERSON_ID), level)]
    assert _voices(counted.episode) == [owner_at_level] * runs
    assert _voices(deciding.episode) == [owner_at_level] * runs
    assert _viewers(counted.episode) == [{Viewers.anyone().model_dump_json()}] * runs
    owners_only = Viewers.named((OWNER_PERSON_ID,)).model_dump_json()
    assert _viewers(deciding.episode) == [{owners_only}] * runs
    assert set(_shown_and_marks(counted.episode)) == {ANYONE}
    assert set(_shown_and_marks(deciding.episode)) == {OWNER}
    assert deciding.episode.placement.reach == OWNER, "the mark the episode is scored at"


# --- what does not turn on ------------------------------------------------------------------


@dataclass
class LaterWork:
    """What one build left of the owner's work after an unidentified sender's turn."""

    run: OwnersRun
    logs: list[dict[str, Any]]


async def owners_work_after_an_unidentified_turn(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, deciding: bool
) -> LaterWork:
    """The owner speaks; the phone's link is lowered to none and it speaks again, so that
    message's level is none; the lowering is withdrawn and the owner asks again.

    The third work, the owner's at normal in their own chat, is shown the second message:
    a block below its cut on the level's ground (ADR-0398 §4), which only counts in the
    audience switch's build (``deciding``, :func:`audience_switched`).
    """
    if deciding:
        audience_switched(monkeypatch)
    else:
        counting(monkeypatch)
    phased = build_phased(tmp_path, monkeypatch)
    engine = phased.engine
    try:
        await engine.start()
        conversation = await phased.start_conversation()
        await phased.say(_SAID, conversation)
        identities = engine._identities
        assert identities is not None
        link = await identities.find_link(_PHONE_ACCOUNT)
        assert link is not None
        lowered = await identities.lower(link.id, UNKNOWN, by=OWNER_PERSON_ID)
        assert lowered.record_id is not None
        await phased.say("the gate code is 4410", conversation)
        await identities.withdraw_lowering(lowered.record_id, by=OWNER_PERSON_ID)
        models, rounds = len(phased.model.calls), len(phased.completer.calls)
        with capture_logs() as logs:
            third = await phased.say(_ASKED, conversation)
        inputs = rendered(phased, models, rounds)
        messages = [
            (one.author, one.text, one.placement.reach, one.placement.set_by, one.placement.set_at)
            for one in await phased.messages(conversation)
        ]
        episode = await phased.stored(third.address)
    finally:
        await engine.aclose()
    assert episode is not None
    return LaterWork(
        OwnersRun(conversation, inputs, messages, episode), [dict(one) for one in logs]
    )


def _events(logs: Sequence[dict[str, Any]], name: str) -> list[dict[str, Any]]:
    return [one for one in logs if one["event"] == name]


async def test_the_say_check_and_the_cuts_two_further_grounds_still_only_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0397 §7:1, ADR-0398 §6:1 to §6:3: in the audience switch's build, with
    ``SAY_CHECK_MODE`` counting as it was there, the owner's
    work shown a message at level none holds anyone's voice and keeps its level (ADR-0407
    §5:2), and still replies as built, the say
    check counting whatever it works out exactly as the counting build's does; the cut's
    say's ground counts the re-run it would owe, the strength limb counting nothing below it
    for anyone's voice alone (ADR-0409 §2:3), and keeps nothing back. The work is shown,
    sends and writes what the counting build's does, byte for byte (#3869's live shape)."""
    deciding = await owners_work_after_an_unidentified_turn(
        tmp_path / "decide", monkeypatch, deciding=True
    )
    counted = await owners_work_after_an_unidentified_turn(
        tmp_path / "count", monkeypatch, deciding=False
    )

    (cut,) = _events(deciding.logs, GROUNDS_CUT_COUNTED)
    assert cut["rerun_beyond_audience"] is True, "the say's ground would re-run it"
    # ADR-0409 §2:3: anyone's voice alone is the people limb's, below no strength.
    assert dict(cut["level_below"])["message"] == 0
    assert _events(deciding.logs, GROUNDS_RUN_COUNTED), "and counts each later run"
    (said,) = _events(deciding.logs, "work_said_counted")
    assert said["context_level"] == "normal", "anyone's voice lowers no level (ADR-0407 §5:2)"
    assert said["say"] == "both", "and adds a stranger to the say"
    record = deciding.run.episode.processing_record
    assert record is not None
    assert record.rerun is None, "nothing re-ran on those grounds"
    assert "4410" in "".join(deciding.run.inputs[1:]), "the message is shown after the cut"
    assert REPLY in [one[1] for one in deciding.run.messages[-1:]], "the reply was sent"

    assert normalized(deciding.run) == normalized(counted.run)
    assert _instantless(deciding.run.messages) == _instantless(counted.run.messages)
    # ADR-0417 §9: a run stores the score its shown is derived from, so the frozen
    # comparison leaves the runs' scores out, and the episode's own that holds theirs
    # (§4:13), and each is held apart below.
    excluded = frozenset({"mark", "shown", "score"})
    assert _without_the_episodes_score(
        frozen(deciding.run, exclude=excluded)
    ) == _without_the_episodes_score(frozen(counted.run, exclude=excluded))
    _alike_scores(deciding.run.episode, counted.run.episode)
    # Each run carries the work's say and level when it ran (ADR-0417 §6's row), alike in
    # both builds: every run, understanding's first among them, is shown the message at
    # none beside the owner's own, so holds the owner at normal and Unknown, whose voice
    # lowers no level (ADR-0407 §5:2). Its viewers are its shown once the mark is
    # recorded, the owner's, as the owner's own chat is (as the first case's), with
    # Unknown's stamp under them too; and anyone in the counting build.
    owner_and_unknown = sorted(
        [(repr(OWNER_PERSON_ID), Sureness.NORMAL), (repr(UNKNOWN), None)], key=repr
    )
    runs = len(_runs_stamps(counted.run.episode))
    assert runs == len(_runs_stamps(deciding.run.episode)) > 0
    assert _voices(counted.run.episode) == [owner_and_unknown] * runs
    assert _voices(deciding.run.episode) == [owner_and_unknown] * runs
    assert _viewers(counted.run.episode) == [{Viewers.anyone().model_dump_json()}] * runs
    owners_only = Viewers.named((OWNER_PERSON_ID,)).model_dump_json()
    assert _viewers(deciding.run.episode) == [{owners_only}] * runs
    assert [one["outcome"] for one in _events(deciding.logs, "say_check_counted")] == [
        one["outcome"] for one in _events(counted.logs, "say_check_counted")
    ]


async def test_a_tasks_work_stays_one_with_no_sender(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0398 §5:1, §6:2: a task's work whose author in advance is a person is one with
    a sender only where both the cut's and the say check's modes decide; the audience
    switch's say check counted, so the fetch arm was not live there, whatever the work's
    facts carry."""
    audience_switched(monkeypatch)
    # A task's work, as far as the one reading reads it: no sender among its inputs, and
    # facts carrying a person's authority in advance.
    state = cast("ActivationState", SimpleNamespace(held_senders=(), work_facts=None))
    monkeypatch.setattr(cut_module, "carries_in_advance", lambda _facts: True)
    assert not state.held_senders, "the premise: its inputs hold no sender"
    assert not has_a_sender(state, cut=composition.CUT_MODE, say_check=composition.SAY_CHECK_MODE)
    assert has_a_sender(state, cut=CutMode.DECIDE, say_check=SayCheckMode.DECIDE), (
        "the arm is built, behind the say check's switch"
    )
    built = build_phased(tmp_path, monkeypatch)
    try:
        assert built.engine._say_check is SayCheckMode.COUNT
    finally:
        await built.engine.aclose()


async def _event_after_the_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, deciding: bool
) -> tuple[list[str], list[dict[str, Any]]]:
    if deciding:
        audience_switched(monkeypatch)
    else:
        counting(monkeypatch)
    phased = build_phased(tmp_path, monkeypatch)
    engine = phased.engine
    try:
        await engine.start()
        conversation = await phased.start_conversation()
        first = await phased.say(_SAID, conversation)
        await phased.memory.add(
            memory("m-kept", _KEPT, said_support(first.address), placement=OWNERS_SCORE)
        )
        models, rounds = len(phased.model.calls), len(phased.completer.calls)
        with capture_logs() as logs:
            await phased.event("the boat code changed")
        inputs = rendered(phased, models, rounds)
    finally:
        await engine.aclose()
    return inputs, [dict(one) for one in logs]


async def test_an_events_work_is_shown_only_what_is_not_below_its_floor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0394 §2:2's last limb, §2:5: a work with no sender is bounded by its floor from
    its first pass. An informational event's place declares no private audience, so its
    work's floor is anyone, and it is shown none of the owner's records. No source pushes
    such an event on a hub today (#3798's choice 2); a task's work and an approval's take
    their floor from the mark their record holds.

    The counting build showed it them on ``main``, its sight then the owner's
    (``_its_owner``); from ADR-0420's PI-a Unknown requests it, so its sight is an
    ``anyone`` bound (§6:8, ADR-0442 §14's row A2), and the counting build shows it the
    owner's records, each the owner's alone, no more."""
    deciding, logs = await _event_after_the_owner(tmp_path / "decide", monkeypatch, deciding=True)
    counted, _ = await _event_after_the_owner(tmp_path / "count", monkeypatch, deciding=False)

    assert counted
    assert not any("blue tin" in one for one in counted)
    assert deciding
    assert not any("blue tin" in one or _SAID in one for one in deciding)
    decided = [one for one in logs if one["event"] == "reading_run_decided"]
    assert decided
    assert {one["bound"] for one in decided} == {"anyone"}
