"""ADR-0407 §15's rows that findings' voices close, from the state's fold to the check.

Each case folds on the activation's state what a work's later round is shown, a digest's
findings carrying the voices of what the digest read (§4:4), reads the round's facts from
that state as authorizing is handed them (its requesters and ADR-0441 §4:1's score,
:meth:`~ai_assistant.orchestration.activation_state.ActivationState.checked_score`), and
decides the round's calls over the stage with the check deciding
(§3:2 to §3:4). A memory learnt after a search, and its fate when recalled later, rests on
what the observer writes (``test_observer_stage``) and on the voices' ground of the re-run
(§9:1), folded here as the cut takes it.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

import pytest
from say_support import _BOOK_KIND, _calls
from test_authorizer_say_check_decides import _NOT_SURE_ENOUGH, _Hub, _said
from voices_support import heard

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    ActivationUnderstanding,
    ChannelInput,
    NewConversation,
    PeopleSet,
    Say,
    Speaker,
    Sureness,
    TextChannelPayload,
    UnderstandingProducer,
    VoiceOutcome,
    WholeTextReply,
    reach_score,
)
from ai_assistant.orchestration.activation_state import ActivationState, admit_channel
from ai_assistant.orchestration.authorizer import Verdict
from ai_assistant.orchestration.cut import (
    Block,
    BlockKind,
    BlockList,
    BuiltFrom,
    CutMode,
    Findings,
    RawResult,
    TakenCut,
    handed_digest,
    handed_round,
    handed_understanding,
    keeping,
)
from ai_assistant.orchestration.said import UNRULED, Recorded, Said
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.testing import OWNERS_SAY
from ai_assistant.testing.parties import OWNER_READ

pytestmark = pytest.mark.anyio

AT: Final = datetime(2026, 12, 2, 9, tzinfo=UTC)
OWNER: Final = PeopleSet.owner()
ANYONE: Final = PeopleSet.anyone()
BOTH: Final = Say.owner_with_a_stranger()
#: The owner's own record at normal: what ADR-0401's step gives every record before it.
OWNERS_RECORD: Final = Recorded(people=OWNER, said=Said(say=OWNERS_SAY, level=Sureness.NORMAL))
#: A page a search returned, as the digest's reader records it: a source's text.
PAGE: Final = Recorded(people=ANYONE, said=UNRULED)
#: A memory the observer wrote from a page's findings (§4:6): anyone's voice alone.
LEARNT_FROM_A_PAGE: Final = Recorded(
    people=OWNER, said=Said(say=Say.a_stranger(), level=Sureness.NONE)
)


def _work() -> ActivationState:
    """The owner's request in their own chat, at normal."""
    return admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="a request")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: "9b1c3f6e-2f44-4f0f-9d6a-2d1b7c1f4a10",
        senders=(OWNER_READ,),
        labels=(OWNER,),
        check_decides=True,
    )


def _block(kind: BlockKind, source: Findings | RawResult | Recorded) -> Block:
    """The block a run lists from ``source``, as every stage lists one."""
    held = BlockList()
    held.add("one", kind, source)
    (block,) = held.blocks
    return block


def _shown_findings(state: ActivationState, *read: Recorded) -> None:
    """A digest reads ``read``; the next round is shown its findings (§4:4)."""
    handed_digest(state, "result:1", tuple(_block(BlockKind.RESULT, one) for one in read))
    evidence = Findings(BuiltFrom(read))
    handed_round(state, "round:2", (_block(BlockKind.EVIDENCE, evidence),))


async def _decided_after(
    state: ActivationState, *names: str
) -> tuple[
    tuple[tuple[str, Verdict, str | None], ...],
    tuple[list[tuple[Speaker, Sureness | None, VoiceOutcome, Sureness | None]], ...],
]:
    """The round's calls decided with what the state now holds, the check deciding."""
    hub = _Hub()
    await hub.own_row(_BOOK_KIND, Sureness.NORMAL)
    decided = await hub.authorize(
        _calls(*names, requesters=state.requesters, score=state.checked_score())
    )
    return tuple(_said(decided)), tuple(heard(one.authority) for one in decided.verdicts)


#: ADR-0445 §13's row 17: the hub's voice, a kept step of every activation's score from
#: PT-a, skipped in every check.
_HUBS_VOICE: Final = (HUB_ENTITY_ID, Sureness.NORMAL, VoiceOutcome.SKIPPED, None)


async def test_a_request_that_only_looks_up_the_owners_records_asks_nothing() -> None:
    """§15's second row: the digest carries the records' own voices, so the owner stays at
    normal alone, and a booking whose own row's threshold is normal runs with no card."""
    state = _work()
    _shown_findings(state, OWNERS_RECORD)

    assert state.said_now() == (OWNERS_SAY, Sureness.NORMAL)
    said, runs = await _decided_after(state, "lookup", "book")
    assert said == (("c1", Verdict.ALLOWED, None), ("c2", Verdict.ALLOWED, None))
    assert runs[1] == [
        _HUBS_VOICE,
        (OWNER_PERSON_ID, Sureness.NORMAL, VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW, None),
    ]


async def test_a_request_a_search_then_an_act_looks_up_and_asks_the_first_card_to_write() -> None:
    """§15's third row: the search's findings are a page's, so the work holds the owner at
    normal and anyone. A look-up runs for both; a booking falls short for anyone's voice and
    takes the first card to the owner, as an email does."""
    state = _work()
    _shown_findings(state, PAGE)

    assert state.said_now() == (BOTH, Sureness.NORMAL)
    said, runs = await _decided_after(state, "lookup", "book", "send_email")
    assert said == (
        ("c1", Verdict.ALLOWED, None),
        ("c2", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH),
        ("c3", Verdict.NEEDS_YOU, _NOT_SURE_ENOUGH),
    )
    assert runs[0] == [
        _HUBS_VOICE,
        (OWNER_PERSON_ID, Sureness.NORMAL, VoiceOutcome.ALLOWED_ON_NO_ROW, None),
        (UNKNOWN, None, VoiceOutcome.ALLOWED_ON_NO_ROW, None),
    ]
    assert runs[1] == [
        _HUBS_VOICE,
        (OWNER_PERSON_ID, Sureness.NORMAL, VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW, None),
        (UNKNOWN, None, VoiceOutcome.SHORT_BY_SPEAKER, None),
    ]


def _first_pass_shown(state: ActivationState, *blocks: Block, linked: Say | None = None) -> None:
    """The first pass shown ``blocks``; its cut taken where both grounds decide (§9:1)."""
    handed_understanding(state, 1, blocks)
    state.understood(
        ActivationUnderstanding(
            version=1,
            recorded_at=AT,
            producer=UnderstandingProducer.INTERPRETATION,
            meaning="a meaning",
            score=reach_score(None),
        ),
        limit=4,
    )
    state.take_cut(
        TakenCut(
            people=OWNER,
            links=0,
            unread=0,
            first_pass=blocks,
            grounds_decide=True,
            linked=(Said(say=OWNERS_SAY if linked is None else linked, level=Sureness.NORMAL),),
        )
    )


def test_a_memory_learnt_from_a_page_recalled_by_a_request_not_continuing_it_is_shed() -> None:
    """§15's sixth row, its later half: recall's digest over the memory carries its anyone's
    voice, which neither the request nor its story holds, so the work re-runs once on the
    voices' ground and holds the owner alone."""
    state = _work()
    recalled = _block(BlockKind.EVIDENCE, Findings(BuiltFrom((LEARNT_FROM_A_PAGE,))))
    _first_pass_shown(state, recalled)

    assert state.said_now() == (BOTH, Sureness.NORMAL)
    assert state.rerun_owed
    state.rerun_found()
    state.rerun_begins()
    assert state.said_now() == (OWNERS_SAY, Sureness.NORMAL)
    held = keeping(state, CutMode.DECIDE, say_check=SayCheckMode.DECIDE)
    assert held is not None
    assert not held.keeps_source(BlockKind.MEMORY, LEARNT_FROM_A_PAGE), "recall keeps it back"
    assert held.keeps_source(BlockKind.MEMORY, OWNERS_RECORD)


def test_a_memory_learnt_from_a_page_recalled_by_a_request_continuing_it_is_kept() -> None:
    """§15's sixth row: a request that continues the matter, whose story holds anyone's
    voice, keeps the memory and holds anyone's voice, so its writes and sends ask."""
    state = _work()
    recalled = _block(BlockKind.EVIDENCE, Findings(BuiltFrom((LEARNT_FROM_A_PAGE,))))
    _first_pass_shown(state, recalled, linked=BOTH)

    assert not state.rerun_owed
    assert state.said_now() == (BOTH, Sureness.NORMAL)
