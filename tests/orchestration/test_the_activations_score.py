"""The activation's score: each block's contribution, and the union the fold takes in.

ADR-0438 §2, for the length of the build: a block contributes its source's own score where
the build reads its people and say from that score, and ADR-0417 §9's conversion of the
people, say and level the build gives it otherwise (§2:3); a block a run lists twice
contributes each view's (§2:3). The activation's score is the union of the contributions of
exactly the steps the fold takes in, each from the moment the fold takes it in (§2:1,
§2:2): the trigger from admission, each join from its join, each block of a run that counts
for the say from the moment the run is handed its rendering. What holds no stamp is not in
it (§2:5), and a re-run counts it afresh (§2:6).
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest
from test_said import (
    ANYONE,
    AT,
    BOTH,
    NO_ONE,
    OWNER,
    STRANGERS,
    _joined,
    _note,
    _transcript,
    _version,
    _work,
)

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    HUB_STAMP,
    OWNER_PERSON_ID,
    UNKNOWN,
    ApprovalGiver,
    ApprovalTap,
    Attestation,
    DeletedMessage,
    MemorySource,
    Provenance,
    Say,
    Score,
    SemanticMemory,
    Stamp,
    Sureness,
    Viewers,
    converted_score,
    derived_level,
    derived_say,
    holders_of,
    score_of,
    with_hubs_stamp,
)
from ai_assistant.orchestration.cut import (
    Block,
    BlockKind,
    BlockList,
    BuiltFrom,
    Findings,
    HeldSource,
    RawResult,
    TakenCut,
    converted_contribution,
    handed_digest,
    handed_round,
    handed_understanding,
    people_of,
    said_of,
    score_of_block,
)
from ai_assistant.orchestration.said import NOTHING, UNRULED, Recorded, Said
from ai_assistant.testing import OWNERS_SAY

if TYPE_CHECKING:
    from ai_assistant.orchestration.activation_state import ActivationState

#: A page a search returned, as a digest's reader recorded it: anyone's voice, anyone's.
PAGE: Final = Recorded(people=ANYONE, said=UNRULED)
#: The owner's own record as a reader recorded it, at weak.
OWNERS_WEAK_READ: Final = Recorded(people=OWNER, said=Said(say=OWNERS_SAY, level=Sureness.WEAK))


def _listed(kind: BlockKind, *sources: HeldSource) -> Block:
    """The one block a run lists from ``sources``, each a view of the one record."""
    held = BlockList()
    for one in sources:
        held.add("the-record", kind, one)
    (block,) = held.blocks
    return block


def _conversion(source: HeldSource) -> Score:
    """ADR-0417 §9's conversion of the people, say and level the build gives ``source``."""
    said = said_of(source)
    return converted_score(said.say, said.level, score_of(people_of(source), at=None))


def _persons(score: Score) -> set[str]:
    return {one for one in holders_of(score) if isinstance(one, str) and one.startswith("person:")}


# --- §2:3: a block's contribution -----------------------------------------------------------


def test_an_input_or_a_stored_record_contributes_its_own_score() -> None:
    """§2:3's first limb: the score the build reads its people and say from, every stamp."""
    trigger = _work().trigger
    joined = _joined(BOTH, Sureness.WEAK)
    note = _note(OWNERS_SAY, Sureness.WEAK)
    message = _transcript(BOTH, Sureness.NORMAL)
    for source in (trigger, joined, note, message):
        assert score_of_block(source) == source.score
        assert _listed(BlockKind.MESSAGE, source).contribution == source.score


@pytest.mark.parametrize(
    "source",
    [
        PAGE,
        OWNERS_WEAK_READ,
        Recorded.unread(),
        BuiltFrom((PAGE, OWNERS_WEAK_READ)),
        Findings(BuiltFrom((OWNERS_WEAK_READ,))),
        RawResult("search_web"),
        RawResult("report_current_time"),
        RawResult("search_memories"),
        DeletedMessage(conversation_id="c-1", position=3),
    ],
    ids=[
        "a-page",
        "a-record-as-read",
        "unread",
        "built-from-records",
        "findings",
        "a-raw-page",
        "a-typed-value",
        "a-result-built-from-records",
        "a-deleted-message",
    ],
)
def test_any_other_block_contributes_the_conversion_of_what_the_build_gives_it(
    source: HeldSource,
) -> None:
    """§2:3's second limb, §2:4: the conversion of the block's people, say and level."""
    assert score_of_block(source) == _conversion(source)
    block = _listed(BlockKind.RESULT, source)
    assert block.contribution == _conversion(source)
    assert block.contribution == converted_contribution(block.people, block.said)


def test_a_minted_fact_contributes_anyones_voice_for_anyone() -> None:
    """§2:3: a ``SemanticMemory`` by no rule, a stranger's at none, its people anyone."""
    minted = SemanticMemory(
        id="minted-1",
        content="Riverside has space.",
        fact="Riverside has space.",
        provenance=Provenance(
            source=MemorySource.EXTERNAL,
            confidence=0.5,
            last_updated=AT,
            attestation=Attestation(reported_by="search", reported_at=AT),
        ),
    )
    assert score_of_block(minted) == Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))


def test_a_value_code_sets_contributes_a_hold_of_the_hubs_at_its_people() -> None:
    """§2's table, the ticket's row and every value adding no one: the hub's stamp with the
    block's people as viewers, which names no person and lowers no level."""
    held = Recorded(people=OWNER, said=NOTHING)
    contribution = score_of_block(held)
    assert contribution == Score.of(
        Stamp(
            speaker=HUB_ENTITY_ID,
            viewers=Viewers.named((OWNER_PERSON_ID, HUB_ENTITY_ID)),
            sureness=Sureness.NORMAL,
        )
    )
    assert score_of_block(OWNER) == contribution, "a source that is its people alone"


def test_a_block_listed_twice_contributes_each_views_taken_together() -> None:
    """§2:3's last limb: the record shown as a page and as the owner's, both views'."""
    block = _listed(BlockKind.MEMORY, PAGE, OWNERS_WEAK_READ)
    assert block.contribution == Score(
        stamps=(*_conversion(PAGE).stamps, *_conversion(OWNERS_WEAK_READ).stamps)
    )
    assert block.said == Said(say=BOTH, level=Sureness.WEAK), "the say as built"
    assert block.people == OWNER, "the people as built"


def test_a_blocks_contribution_is_no_part_of_its_equality() -> None:
    """Two blocks the build holds equal stay equal: what the keeping, the counts and the
    briefing compare is as built (§7:1)."""
    listed = _listed(BlockKind.MEMORY, OWNERS_WEAK_READ)
    built = Block(kind=BlockKind.MEMORY, people=OWNER, said=OWNERS_WEAK_READ.said)
    assert listed == built
    assert built.score is None
    assert built.contribution == listed.contribution, "the conversion where none was set"


# --- §2:1, §2:2: the union, each step from the fold's moment ----------------------------------


def _started(state: ActivationState) -> Score:
    """The score at admission: the trigger's, with the hub's kept steps (ADR-0445 §6:2)."""
    return with_hubs_stamp(state.trigger.score)


def _shown(state: ActivationState, run: int, *sources: HeldSource) -> None:
    """An understanding run handed ``sources``, as the stage keeps them."""
    held = BlockList()
    for index, one in enumerate(sources):
        held.add(f"record-{index}", BlockKind.MEMORY, one)
    handed_understanding(state, run, held.blocks)


def test_at_admission_the_score_is_the_triggers_and_the_hubs() -> None:
    """§2:2 and ADR-0445 §6:2: from admission, the trigger's score and the hub's stamp for
    what the work is shown at its start, each a kept step."""
    state = _work()
    assert state.activation_score == _started(state)
    assert HUB_STAMP not in state.trigger.score.stamps, "the premise: the trigger's holds none"


def test_a_runs_blocks_come_in_as_the_run_is_handed_them_and_not_before() -> None:
    """§2:2: the moment the fold takes a run in, its rendering handed to its model."""
    state = _work()
    note = _note(OWNERS_SAY, Sureness.WEAK)
    before = state.activation_score
    assert not set(note.score.stamps) <= set(before.stamps), "the premise: new stamps"
    _shown(state, 1, note)
    assert state.activation_score == Score(stamps=(*before.stamps, *note.score.stamps))
    assert state.said_now() == (OWNERS_SAY, Sureness.WEAK), "the fold took it in then too"


def test_a_join_comes_in_from_its_join() -> None:
    state = _work()
    joined = _joined(BOTH, Sureness.WEAK)
    assert UNKNOWN not in holders_of(state.activation_score)
    state.take_inputs((joined,), merged=())
    assert state.activation_score == Score(stamps=(*_started(state).stamps, *joined.score.stamps))


def test_a_digests_run_contributes_nothing_and_its_findings_do_once_shown() -> None:
    """§2's note, ADR-0395 §5:2: the digest's run apart; its findings when a round sees them."""
    state = _work()
    read = Recorded(people=NO_ONE, said=UNRULED)
    handed_digest(state, "result:1", (_listed(BlockKind.RESULT, read),))
    assert state.mark == NO_ONE, "the mark met it"
    assert state.activation_score == _started(state), "the score did not"
    findings = Findings(BuiltFrom((read,)))
    handed_round(state, "round:2", (_listed(BlockKind.EVIDENCE, findings),))
    assert state.activation_score == Score(
        stamps=(*_started(state).stamps, *_conversion(findings).stamps)
    )


def test_a_relay_mark_adds_no_stamp() -> None:
    """§2:5: the fold gains a stranger from the version marking the input relayed; the
    score gains nothing."""
    state = _work()
    state.understood(_version(1, relayed=True), limit=4)
    assert state.said_now() == (BOTH, Sureness.NORMAL)
    assert state.activation_score == _started(state)


def test_a_sureness_with_no_stamp_is_not_in_the_score() -> None:
    """§2:5: a tap's level, the work's sureness, lowers the fold and adds no stamp."""
    tapped = _work()
    tapped.tapped_facts = (
        None
        if tapped.started_facts is None
        else tapped.started_facts.model_copy(update={"level": Sureness.WEAK})
    )
    assert tapped.said_now() == (OWNERS_SAY, Sureness.WEAK)
    assert tapped.activation_score == _started(tapped)
    assert derived_level(tapped.activation_score) is Sureness.NORMAL


def test_a_joins_sureness_adds_no_stamp() -> None:
    """§2:5: the sureness a joined input's facts record lowers the fold, not the score."""
    state = _work()
    joined = _joined(OWNERS_SAY, Sureness.NORMAL)
    state.take_inputs((joined,), merged=())
    assert state.activation_score == Score(stamps=(*_started(state).stamps, *joined.score.stamps))


def test_a_re_run_counts_the_score_afresh_keeping_its_trigger_and_its_joins() -> None:
    """§2:6, ADR-0395 §5:5: no run the re-run discounted contributes."""
    state = _work()
    page = _listed(BlockKind.MEMORY, PAGE)
    handed_understanding(state, 1, (page,))
    state.understood(_version(1), limit=4)
    joined = _joined(OWNERS_SAY, Sureness.WEAK)
    state.take_inputs((joined,), merged=())
    assert UNKNOWN in holders_of(state.activation_score), "the first pass's page"
    state.take_cut(TakenCut(people=OWNER, links=0, unread=0, first_pass=(page,)))
    state.rerun_begins()
    assert state.activation_score == Score(stamps=(*_started(state).stamps, *joined.score.stamps))
    note = _note(OWNERS_SAY, Sureness.NORMAL)
    _shown(state, 2, note)
    assert set(note.score.stamps) <= set(state.activation_score.stamps), "the second pass's"


def test_the_score_names_no_one_the_fold_does_not_hold() -> None:
    """§3's note: every step the score takes in is one the fold took in, so its persons are
    the fold's and a stranger in it is one the fold holds."""
    state = _work()
    _shown(state, 1, PAGE, _note(OWNERS_SAY, Sureness.WEAK), _transcript(BOTH, Sureness.NORMAL))
    state.take_inputs((_joined(STRANGERS, Sureness.NONE),), merged=())
    say, _ = state.said_now()
    assert isinstance(say, Say)
    score = state.activation_score
    assert derived_say(score) == say
    assert _persons(score) == set(say.people)


def test_a_held_tap_is_no_step_of_the_score() -> None:
    """A tap the round's tickets were read with is kept for the ticket's call, and taken
    into no score: its tapper comes in with the input that brings the tap's outcome."""
    state = _work()
    tap = ApprovalTap(
        who=ApprovalGiver.USER_TAP_ON_HUB_PANEL,
        at=AT + timedelta(minutes=1),
        speaker=OWNER_PERSON_ID,
        sureness=Sureness.WEAK,
    )
    state.hold_taps((("approval:1", tap),))
    assert state.activation_score == _started(state)


def test_a_block_converting_to_no_stamp_fails_closed() -> None:
    """A block whose say and level convert to no stamp (a level no built field holds, which
    no writer gives a block) contributes anyone's voice seen by no one: it can only narrow a
    write, never widen it, and it raises nothing into the run."""
    unconvertible = Said(say=OWNERS_SAY, level=Sureness.CONFIRMED)
    contribution = converted_contribution(OWNER, unconvertible)
    assert contribution == Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.no_one()))
    block = Block(kind=BlockKind.MEMORY, people=OWNER, said=unconvertible)
    assert block.contribution == contribution
