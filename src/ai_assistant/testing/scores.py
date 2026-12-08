"""A score for the tests to hand a write that mints a record (ADR-0393 §4:2).

Every member of the story, the conversation and the plan stores that mints a record takes
its score as a required field or input, with no default, so a test writing one must say
which; and a task and a request their mark (§5:4), which :data:`OWNERS_MARK` is. This
is the one most writes of this milestone carry: a record a work writes is scored for its
home's people while ADR-0393 §4:4 holds, and every home this milestone admits has the owner
as its people (§1:2, ADR-0369 §7:1), set by a write's rule and so ``DERIVED`` (§4:1), at
the instant the canonical fakes' clocks read. A test about which score a write carries
builds its own.

:data:`OWNERS_SAY` is the say most writes of the memory store carry in a test, the owner's
(ADR-0395 §3), beside :data:`~ai_assistant.core.types.LOWERS_NOTHING` as their level; a
test about which say or level a write carries builds its own.

:data:`OWNERS_STAMPS` is the score a store moved by ADR-0417's format step takes in a test
where it took those three before: the owner's stamp, the owner its viewers, at ``normal``,
which is what §9's conversion makes of :data:`OWNERS_SAY`, ``LOWERS_NOTHING`` and
:data:`OWNERS_SCORE`.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final, TypedDict, cast

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    EpisodicMemory,
    PeopleSet,
    Placement,
    PlacementSetter,
    RecordedChannelTrigger,
    RecordHome,
    Say,
    Score,
    Stamp,
    Sureness,
    Viewers,
    converted_score,
    derived_home,
    derived_level,
    episode_taken_with_its_parts,
    is_rerun_episode,
    said_taken_together,
    scores_together,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ai_assistant.core.types import (
        EpisodeProcessingRecord,
        JoinedInput,
        LevelField,
        Memory,
        NewMessage,
        RecordedInputMessage,
        SayField,
        TranscriptMessage,
    )

__all__ = [
    "NO_ONES_STAMPS",
    "OWNERS_MARK",
    "OWNERS_SAY",
    "OWNERS_SCORE",
    "OWNERS_STAMPS",
    "STRANGERS_STAMPS",
    "RecallTaken",
    "home_stamps",
    "message_score",
    "messages_level",
    "messages_say",
    "placed_home_stamps",
    "recall_as_recorded",
    "rescored",
    "stored_home_stamps",
    "with_its_parts",
]

#: The owner's people, set by a write's rule at the fakes' instant.
OWNERS_SCORE: Final = Placement(
    reach=PeopleSet.owner(),
    set_by=PlacementSetter.DERIVED,
    set_at=datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC),
)

#: The owner's people, as the mark a task or a request carries while ADR-0393 §4:4 holds
#: (§5:4): its home's people.
OWNERS_MARK: Final = PeopleSet.owner()

#: The owner's say (ADR-0395 §2:1): what a record the owner's words or the owner's own act
#: wrote carries.
OWNERS_SAY: Final = Say.owner()

#: The owner's stamp as a score (ADR-0417 §4): what a record the owner's own act writes
#: carries from the format step on, in a test.
OWNERS_STAMPS: Final = Score.of(
    Stamp(
        speaker=OWNER_PERSON_ID,
        viewers=Viewers.named((OWNER_PERSON_ID,)),
        sureness=Sureness.NORMAL,
    )
)

#: Unknown's stamp as a score, the owner its viewers: what §9's conversion makes of a
#: stranger's say at ``none`` placed for the owner. The owner does not speak in it, so a
#: record holding it derives the hub's shared things as its home (ADR-0417 §9's note).
STRANGERS_STAMPS: Final = Score.of(
    Stamp(speaker=UNKNOWN, viewers=Viewers.named((OWNER_PERSON_ID,)))
)


#: A score whose privacy is no one (ADR-0417 §4:9): Unknown's stamp, viewers naming no
#: one. A person's reach of no one converts to that person alone (§9's note), so a test
#: record below every cut is stamped so in place of a placement of no one.
NO_ONES_STAMPS: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.named(())))


def home_stamps(home: RecordHome) -> Score:
    """A score whose derived home is ``home`` (ADR-0417 §9's derivations), in a test.

    For a test that wrote a record of a home it named before the format step: the owner's
    stamp for the owner's domain, and Unknown's for the shared things.

    Args:
        home: The owner's domain or the shared things.

    Returns:
        The score.

    Raises:
        ValueError: For another home, which no score derives while one person is admitted.
    """
    if home == RecordHome.owners():
        return OWNERS_STAMPS
    if home == RecordHome.shared():
        return STRANGERS_STAMPS
    msg = f"no score derives a {home.kind} home while one person is admitted"
    raise ValueError(msg)


def placed_home_stamps(home: RecordHome, placement: Placement) -> Score:
    """A score whose derived home is ``home`` and derived reach ``placement``'s, in a test.

    For a test that wrote a record of a home and a placement it named before the format
    step, by ADR-0417 §9's conversion: the owner's stamp at normal for the owner's domain,
    and Unknown's for the shared things, each with the placement's reach as its viewers,
    the owner added where it is named and lacks them (§4:3).

    Args:
        home: The owner's domain or the shared things.
        placement: The placement the test wrote.

    Returns:
        The score.

    Raises:
        ValueError: For another home, which no score derives while one person is admitted,
            or a placement the conversion refuses.
    """
    if home == RecordHome.owners():
        return converted_score(Say.owner(), Sureness.NORMAL, placement)
    if home == RecordHome.shared():
        return converted_score(Say.a_stranger(), Sureness.NONE, placement)
    msg = f"no score derives a {home.kind} home while one person is admitted"
    raise ValueError(msg)


def message_score(
    *, home: RecordHome, placement: Placement, say: SayField, level: LevelField
) -> Score:
    """A message's score for a test that gave it a home, a placement, a say and a level.

    For a test that wrote a message before the format step: §9:3's conversion of the say,
    the level and the placement (ADR-0417 §9), where its derived home is ``home``; for the
    owner's domain where it is not, the owner's stamp at normal taken in beside it, so the
    message lands where the test wrote it, its derived say then naming the owner; and for
    the shared things where it is not, a stranger's at none with the placement's reach, as
    §9's conversion reads one, since no score the owner speaks in derives them.

    Args:
        home: The home the test gave.
        placement: The placement the test gave.
        say: The say the test gave.
        level: The level the test gave.

    Returns:
        The score.

    Raises:
        ValueError: For another home, which no score derives while one person is admitted.
    """
    score = converted_score(say, level, placement)
    if derived_home(score) == home:
        return score
    if home == RecordHome.owners():
        return scores_together(score, converted_score(Say.owner(), Sureness.NORMAL, placement))
    if home == RecordHome.shared():
        return converted_score(Say.a_stranger(), Sureness.NONE, placement)
    msg = f"no score with this say derives a {home.kind} home (ADR-0417 §9)"
    raise ValueError(msg)


class RecallTaken(TypedDict):
    """Which runs of recall an episode's write takes in, as its writer says it.

    The keywords :func:`~ai_assistant.core.types.episode_taken_with_its_parts` takes beside
    ``at_none``: whether the work's say has taken in what each run showed by that write.
    """

    recall_taken: bool
    second_recall_taken: bool
    rerun_recall_taken: bool


def recall_as_recorded(processing: EpisodeProcessingRecord) -> RecallTaken:
    """The runs of recall an ended work's say took in, as its record shows them handed.

    For a test that builds a whole episode as its writer would have written it: the first
    run where the record holds a version of understanding (recall's first run precedes
    understanding's, whose run is handed it), the second where it holds a planning round
    (planning's first round follows recall's second run and is handed it), and the
    re-run's where it is a re-run episode (a version was recorded after it). The writer
    itself says what was handed (ADR-0435 §2:2); a test of a run handed and no version recorded says
    so itself.

    Args:
        processing: The episode's processing record.

    Returns:
        The three keywords.
    """
    return RecallTaken(
        recall_taken=bool(processing.understanding),
        second_recall_taken=bool(processing.rounds),
        rerun_recall_taken=is_rerun_episode(processing),
    )


def rescored[M: NewMessage | TranscriptMessage | EpisodicMemory | Memory](
    message: M,
    *,
    home: RecordHome | None = None,
    placement: Placement | None = None,
    say: SayField | None = None,
    level: LevelField | None = None,
) -> M:
    """``message`` with the built fields named changed, the others as it derives them.

    For a test that copied a message, an episode or a memory with a home, a placement, a
    say or a level of its own before the format step: its new score is
    :func:`message_score`'s for the four, each taken from ``message`` where not named
    (ADR-0417 §9:2). For an episode with a processing record, taken together with every
    part's score, as its writer takes them in (§4:13, §6:2,
    :func:`~ai_assistant.core.types.episode_taken_with_its_parts`); and where a home, a
    say or a level is named, its inputs and their messages are first given them too, under
    anyone, as the work whose episode it is would have taken them in: an episode's score
    holds its inputs' stamps (the coordinator's ruling A3 on PR #4021), so an episode of
    the shared things is one whose inputs the owner does not speak in.

    Args:
        message: The message.
        home: Its new home, or ``None`` to keep the one it derives.
        placement: Its new placement, or ``None`` to keep the one it derives.
        say: Its new say, or ``None`` to keep the one it derives.
        level: Its new level, or ``None`` to keep the one it derives.

    Returns:
        The copy.
    """
    home = message.home if home is None else home
    said = (message.say if say is None else say, message.level if level is None else level)
    score = message_score(
        home=home,
        placement=message.placement if placement is None else placement,
        say=said[0],
        level=said[1],
    )
    if not isinstance(message, EpisodicMemory) or message.processing_record is None:
        copied: object = message.model_copy(update={"score": score})
        return cast("M", copied)
    processing = message.processing_record
    if (home, said) != (message.home, (message.say, message.level)):
        inputs = message_score(home=home, placement=Placement(), say=said[0], level=said[1])
        processing = processing.model_copy(
            update={
                "trigger": _input_rescored(processing.trigger, inputs),
                "joined": tuple(_input_rescored(one, inputs) for one in processing.joined),
            }
        )
    episode = message.model_copy(
        update={
            "processing_record": processing,
            # The work stands at none where its own score, before its parts, derives none.
            "score": episode_taken_with_its_parts(
                score,
                processing,
                at_none=derived_level(score) is Sureness.NONE,
                **recall_as_recorded(processing),
            ),
        }
    )
    return cast("M", episode)


def _input_rescored[I: RecordedChannelTrigger | JoinedInput](one: I, score: Score) -> I:
    """``one`` and each message it records given ``score`` (:func:`rescored`).

    A hub chat trigger, which records its messages' scores as read by position in place of
    its messages (ADR-0417 §6's row, §6:2), has each of those given ``score`` too, its
    positions kept, so its score still holds every stamp of theirs and it reads back as
    written.
    """
    messages = tuple(message.model_copy(update={"score": score}) for message in one.messages)
    update: dict[str, object] = {"score": score, "messages": messages}
    if isinstance(one, RecordedChannelTrigger):
        update["message_scores"] = tuple(
            held.model_copy(update={"score": score}) for held in one.message_scores
        )
    copied: object = one.model_copy(update=update)
    return cast("I", copied)


def stored_home_stamps(kind: object, home_id: object) -> str:
    """The stored score text standing for the home two built columns held, in a test.

    For a test that altered a record's home columns outside its store, run on a store that
    keeps a score and no home (ADR-0417 §9:2): the owner's domain and the shared things as
    :func:`home_stamps` gives them; another person's domain as that person's own stamp,
    which no write stores and from which no home derives (§10:2); and anything else as text
    that is no score. A record holding either of the last two is seen by no sight, as a
    record of another home or of none was.

    Args:
        kind: The home kind's column value.
        home_id: The home identifier's column value.

    Returns:
        The score column's text.
    """
    for home in (RecordHome.owners(), RecordHome.shared()):
        if (kind, home_id) == (home.kind.value, home.id):
            return home_stamps(home).model_dump_json()
    if kind == "person" and isinstance(home_id, str) and home_id:
        stamp = Stamp(speaker=home_id, viewers=Viewers.named((home_id,)), sureness=Sureness.NORMAL)
        return Score.of(stamp).model_dump_json()
    return "no score"


def messages_say(messages: Iterable[RecordedInputMessage]) -> SayField:
    """An input's say as its recorded messages give it (ADR-0395 §3:3): theirs together."""
    return said_taken_together((one.say, one.level) for one in messages)[0]


def messages_level(messages: Iterable[RecordedInputMessage]) -> LevelField:
    """An input's level as its recorded messages give it (ADR-0395 §3:3, ADR-0407 §5:2).

    The lowest of the levels of the messages naming a person
    (:func:`~ai_assistant.core.types.said_taken_together`).
    """
    return said_taken_together((one.say, one.level) for one in messages)[1]


def with_its_parts(episode: EpisodicMemory) -> EpisodicMemory:
    """``episode`` with every part's score taken into its own, as its writer takes them in.

    For a test that built an episode with a processing record before the coordinator's
    ruling A3 on PR #4021: an episode's score holds every stamp of each of its parts'
    (ADR-0417 §4:13, §6:2), and no store writes one that does not
    (:func:`~ai_assistant.core.types.said_may_be_written`). An episode with none, or one
    with a part whose score no score may hold, as a case of refusal builds one, is given
    back as built, for the store to refuse.

    Args:
        episode: The episode as the test built it.

    Returns:
        The copy.
    """
    record = episode.processing_record
    if record is None:
        return episode
    try:
        score = episode_taken_with_its_parts(
            episode.score,
            record,
            at_none=derived_level(episode.score) is Sureness.NONE,
            **recall_as_recorded(record),
        )
    except TypeError, ValueError:
        return episode
    return episode.model_copy(update={"score": score})
