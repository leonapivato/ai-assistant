"""ADR-0407 §5:2 and §5:3 in ``core``: texts' says and levels taken together.

People are taken together, a stranger where any text holds one, and the level is the
lowest of the levels of the texts that name a person: anyone's voice alone lowers no
level, a person whose level lowers nothing adds that person and lowers no level, and a
text carrying no voice passes field by field (ADR-0395 §2:4). Every function that takes
texts together reads it: :func:`said_taken_together`, :func:`said_folded`,
:func:`said_kept`, :func:`levels_kept` and an input's agreement with its messages.
"""

from __future__ import annotations

from datetime import UTC, datetime
from itertools import permutations
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    ADDS_NO_ONE,
    LOWERS_NOTHING,
    ChannelContext,
    ChannelIdentity,
    JoinedInput,
    PeopleSet,
    RecordedChannelTrigger,
    RecordedInputMessage,
    RecordedTextInput,
    Say,
    Score,
    Sureness,
    WholeTextReply,
    input_holds_its_messages,
    levels_kept,
    said_folded,
    said_kept,
    said_score,
    said_taken_together,
    scores_together,
)
from ai_assistant.testing.memories import memory
from ai_assistant.testing.scores import rescored

if TYPE_CHECKING:
    from ai_assistant.core.types import LevelField, SayField

_AT: Final = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
_LINE: Final = ChannelIdentity(channel_type="telegram", instance_id="owner-line")
_OWNER: Final = Say.owner()
_STRANGER: Final = Say.a_stranger()
_BOTH: Final = Say.owner_with_a_stranger()

type _Said = tuple[SayField, LevelField]


# --- §5:2 and §5:3: the fold, row by row ------------------------------------------------


@pytest.mark.parametrize(
    ("texts", "folded"),
    [
        pytest.param(
            ((_OWNER, Sureness.NORMAL), (_STRANGER, Sureness.NONE)),
            (_BOTH, Sureness.NORMAL),
            id="the-owner-at-normal-with-anyone-stays-normal",
        ),
        pytest.param(
            ((_BOTH, Sureness.NORMAL), (_STRANGER, Sureness.NONE)),
            (_BOTH, Sureness.NORMAL),
            id="a-forward-folded-again-with-anyone-stays-normal",
        ),
        pytest.param(
            ((_OWNER, Sureness.NORMAL), (_OWNER, Sureness.WEAK)),
            (_OWNER, Sureness.WEAK),
            id="a-person-at-two-levels-takes-the-lowest",
        ),
        pytest.param(
            ((_BOTH, Sureness.WEAK), (_OWNER, Sureness.NORMAL)),
            (_BOTH, Sureness.WEAK),
            id="a-text-naming-a-person-with-anyone-lowers-by-its-level",
        ),
        pytest.param(
            ((_STRANGER, Sureness.NONE), (_STRANGER, Sureness.NONE)),
            (_STRANGER, Sureness.NONE),
            id="anyone-alone-is-none",
        ),
        pytest.param(
            ((_STRANGER, Sureness.WEAK),),
            (_STRANGER, Sureness.NONE),
            id="anyone-alone-is-none-whatever-level-it-holds",
        ),
        pytest.param(
            ((_STRANGER, Sureness.NONE), (_OWNER, Sureness.WEAK)),
            (_BOTH, Sureness.WEAK),
            id="anyone-lowers-no-level-the-person-holds",
        ),
        pytest.param(
            ((_OWNER, LOWERS_NOTHING), (_OWNER, Sureness.NORMAL)),
            (_OWNER, Sureness.NORMAL),
            id="the-owners-own-act-lowers-nothing",
        ),
        pytest.param(
            ((_OWNER, LOWERS_NOTHING), (_STRANGER, Sureness.NONE)),
            (_BOTH, LOWERS_NOTHING),
            id="the-owners-own-act-adds-the-owner-with-anyone",
        ),
        pytest.param(
            ((_OWNER, LOWERS_NOTHING),),
            (_OWNER, LOWERS_NOTHING),
            id="the-owners-own-act-alone",
        ),
        pytest.param(
            ((ADDS_NO_ONE, LOWERS_NOTHING), (_OWNER, Sureness.NORMAL)),
            (_OWNER, Sureness.NORMAL),
            id="no-voice-passes-beside-a-person",
        ),
        pytest.param(
            ((ADDS_NO_ONE, LOWERS_NOTHING), (_STRANGER, Sureness.NONE)),
            (_STRANGER, Sureness.NONE),
            id="no-voice-passes-beside-anyone",
        ),
        pytest.param(
            ((ADDS_NO_ONE, Sureness.NONE), (_OWNER, LOWERS_NOTHING)),
            (_OWNER, Sureness.NONE),
            id="a-person-at-a-sureness-of-none-counts-as-anyone",
        ),
        pytest.param(
            ((ADDS_NO_ONE, Sureness.NORMAL), (_OWNER, LOWERS_NOTHING)),
            (_OWNER, Sureness.NORMAL),
            id="a-person-takes-the-sureness-the-work-gives",
        ),
        pytest.param(
            ((ADDS_NO_ONE, Sureness.WEAK), (_OWNER, Sureness.NORMAL)),
            (_OWNER, Sureness.WEAK),
            id="a-level-with-no-voice-counts-field-by-field",
        ),
        pytest.param(
            ((ADDS_NO_ONE, Sureness.NORMAL), (_STRANGER, Sureness.NONE)),
            (_STRANGER, Sureness.NONE),
            id="voices-naming-no-person-are-none",
        ),
        pytest.param(
            ((ADDS_NO_ONE, Sureness.WEAK), (ADDS_NO_ONE, LOWERS_NOTHING)),
            (ADDS_NO_ONE, Sureness.WEAK),
            id="no-voice-at-all-passes-as-adr-0395-2-4",
        ),
        pytest.param(
            ((ADDS_NO_ONE, LOWERS_NOTHING),),
            (ADDS_NO_ONE, LOWERS_NOTHING),
            id="no-voice-and-no-level",
        ),
        pytest.param((), (ADDS_NO_ONE, LOWERS_NOTHING), id="no-text"),
    ],
)
def test_texts_are_taken_together_as_the_fold_gives(
    texts: tuple[_Said, ...], folded: _Said
) -> None:
    assert said_taken_together(texts) == folded
    assert said_taken_together(reversed(texts)) == folded


def test_the_order_of_the_texts_never_matters() -> None:
    texts: tuple[_Said, ...] = (
        (_OWNER, Sureness.NORMAL),
        (_STRANGER, Sureness.NONE),
        (ADDS_NO_ONE, Sureness.WEAK),
        (_OWNER, LOWERS_NOTHING),
    )
    assert {said_taken_together(one) for one in permutations(texts)} == {(_BOTH, Sureness.WEAK)}


def test_a_level_with_no_voice_is_lost_when_folded_first_into_anyone_alone() -> None:
    """The grouping the docstring warns of: take such a level in the one call."""
    sureness: _Said = (ADDS_NO_ONE, Sureness.WEAK)
    forward: _Said = (_STRANGER, Sureness.NONE)
    owner: _Said = (_OWNER, Sureness.NORMAL)
    assert said_taken_together((sureness, forward, owner)) == (_BOTH, Sureness.WEAK)
    first = said_taken_together((sureness, forward))
    assert first == (_STRANGER, Sureness.NONE)
    assert said_taken_together((first, owner)) == (_BOTH, Sureness.NORMAL)


@pytest.mark.parametrize(
    "texts",
    [
        ((_OWNER, "normal"),),
        (("owner", Sureness.NORMAL),),
        ((_STRANGER, "weak"), (_OWNER, Sureness.NORMAL)),
    ],
    ids=["a-level-spelt-as-text", "a-say-spelt-as-text", "an-uncounted-level-spelt-as-text"],
)
def test_a_value_that_is_no_say_or_no_level_is_refused(
    texts: tuple[tuple[object, object], ...],
) -> None:
    with pytest.raises(TypeError):
        said_taken_together(texts)  # type: ignore[arg-type]  # the refusal under test


# --- §3:5 as §5:2 folds: a write over a stored record -----------------------------------


def test_a_write_folding_anyone_into_the_owners_record_keeps_its_level() -> None:
    held = memory("m1", "c", say=_OWNER, level=Sureness.NORMAL)
    folded = said_folded(held, _STRANGER, Sureness.NONE)
    assert folded == (_BOTH, Sureness.NORMAL)
    assert said_kept(held, rescored(held, say=folded[0], level=folded[1]))


def test_a_write_naming_the_owner_into_anyones_record_takes_the_owners_level() -> None:
    held = memory("m1", "c", say=_STRANGER, level=Sureness.NONE)
    folded = said_folded(held, _OWNER, Sureness.NORMAL)
    assert folded == (_BOTH, Sureness.NORMAL)
    assert said_kept(held, rescored(held, say=folded[0], level=folded[1]))


def test_the_owners_own_act_over_a_record_adds_the_owner_and_lowers_nothing() -> None:
    held = memory("m1", "c", say=_BOTH, level=Sureness.WEAK)
    assert said_folded(held, _OWNER, LOWERS_NOTHING) == (_BOTH, Sureness.WEAK)


@pytest.mark.parametrize(
    ("stored", "written"),
    [
        ((_OWNER, Sureness.NORMAL), (_STRANGER, Sureness.NONE)),
        ((_BOTH, Sureness.WEAK), (_OWNER, Sureness.NORMAL)),
        ((_STRANGER, Sureness.NONE), (_OWNER, LOWERS_NOTHING)),
        ((ADDS_NO_ONE, LOWERS_NOTHING), (_STRANGER, Sureness.NONE)),
        ((_OWNER, LOWERS_NOTHING), (ADDS_NO_ONE, Sureness.WEAK)),
    ],
)
def test_what_a_fold_gives_is_always_kept(stored: _Said, written: _Said) -> None:
    held = memory("m1", "c", say=stored[0], level=stored[1])
    say, level = said_folded(held, *written)
    assert said_kept(held, rescored(held, say=say, level=level))
    assert levels_kept(stored, (say, level))


def test_a_person_named_at_none_is_never_raised() -> None:
    """A person at none counts as anyone (§2:2); no write raises them over it.

    From ADR-0417's format step a person at none is stored as Unknown and comes back a
    stranger (§9's note): anyone's voice, which bounds no level. The person named at
    the lowest level a stamp holds, ``weak``, is never raised over it."""
    held = memory("m1", "c", say=_BOTH, level=Sureness.NONE)
    assert (held.say, held.level) == (_STRANGER, Sureness.NONE)
    weak = memory("m2", "c", say=_BOTH, level=Sureness.WEAK)
    assert not said_kept(weak, rescored(weak, level=Sureness.NORMAL))
    assert said_folded(weak, _OWNER, Sureness.NORMAL) == (_BOTH, Sureness.WEAK)


def test_a_level_spelt_as_text_is_never_kept() -> None:
    assert not levels_kept((_OWNER, Sureness.NORMAL), (_OWNER, "weak"))  # type: ignore[arg-type]  # the refusal under test


# --- An input's agreement with its messages ---------------------------------------------


def _message(say: SayField, level: LevelField) -> RecordedInputMessage:
    return RecordedInputMessage(
        text="hello",
        sent_at=_AT,
        score=said_score(say, level),
    )


def _together(messages: tuple[RecordedInputMessage, ...]) -> Score:
    """The messages' scores taken together: an input's score (ADR-0417 §4:13, §6's row)."""
    first, *rest = (one.score for one in messages)
    for one in rest:
        first = scores_together(first, one)
    return first


def _trigger(messages: tuple[RecordedInputMessage, ...], score: Score) -> RecordedChannelTrigger:
    return RecordedChannelTrigger(
        target=_LINE,
        channel=_LINE,
        payload=RecordedTextInput(text="hello"),
        context=ChannelContext(),
        reply=WholeTextReply(),
        parties=None,
        messages=messages,
        score=score,
    )


def test_the_owners_note_with_a_forward_is_the_owner_at_normal_with_anyone() -> None:
    """Its messages' scores taken together derive the fold's say and level (§5:2)."""
    messages = (_message(_OWNER, Sureness.NORMAL), _message(_STRANGER, Sureness.NONE))
    assert input_holds_its_messages(_together(messages), messages)
    assert not input_holds_its_messages(said_score(_BOTH, Sureness.NONE), messages)
    trigger = _trigger(messages, _together(messages))
    assert (trigger.say, trigger.level) == (_BOTH, Sureness.NORMAL)
    joined = JoinedInput(
        joined_at=_AT,
        channel=_LINE,
        messages=messages,
        score=_together(messages),
    )
    assert (joined.say, joined.level) == (_BOTH, Sureness.NORMAL)


def test_an_input_folded_the_old_way_is_refused() -> None:
    """The lowest of every level, anyone's included, is no longer an input's level: a
    score saying so lacks the owner's stamp its message holds (ADR-0417 §4:13)."""
    messages = (_message(_OWNER, Sureness.NORMAL), _message(_STRANGER, Sureness.NONE))
    with pytest.raises(ValidationError, match="ADR-0417 §4:13"):
        _trigger(messages, said_score(_BOTH, Sureness.NONE))
    with pytest.raises(ValidationError, match="ADR-0417 §4:13"):
        JoinedInput(
            joined_at=_AT,
            channel=_LINE,
            messages=messages,
            score=said_score(_BOTH, Sureness.NONE),
        )


def test_a_forward_alone_is_anyone_at_none() -> None:
    messages = (_message(_STRANGER, Sureness.NONE),)
    assert input_holds_its_messages(said_score(_STRANGER, Sureness.NONE), messages)
    trigger = _trigger(messages, _together(messages))
    assert (trigger.say, trigger.level) == (_STRANGER, Sureness.NONE)
    # Anyone's voice under the owner's viewers is not the forward's stamp under anyone.
    narrowed = said_score(_STRANGER, Sureness.NONE, (PeopleSet.owner(),))
    assert not input_holds_its_messages(narrowed, messages)


def test_messages_at_two_of_the_owners_levels_hold_the_lowest() -> None:
    messages = (
        _message(_OWNER, Sureness.NORMAL),
        _message(_OWNER, Sureness.WEAK),
        _message(_STRANGER, Sureness.NONE),
    )
    assert _trigger(messages, _together(messages)).level is Sureness.WEAK
    assert input_holds_its_messages(_together(messages), messages)
    assert not input_holds_its_messages(said_score(_BOTH, Sureness.NORMAL), messages)
    assert not input_holds_its_messages(said_score(_BOTH, Sureness.WEAK), messages)
