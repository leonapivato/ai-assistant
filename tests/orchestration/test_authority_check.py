"""ADR-0418 §6's check, as two pure functions (ADR-0441 §2:2): clause by clause.

``check_authority`` (§6:1 to §6:8, §6:11 to §6:14) and ``check_confirmed`` (§6:9, §6:10),
in :mod:`ai_assistant.orchestration.authority_check`, are held here against each clause,
against ADR-0418 §11's five worked examples, each as a test, and against ADR-0441 §10:2
(the record under a fixed ground) and §10:3 (an Unknown confirmer). The laws a clause states
are checked again over a seeded spread of tables, scores, requesters and trust marks,
against a reading of the clauses written here apart from the module: the voices, one per
speaker in the requesters' order; the addressees, the person requesters who read a row in
the requesters' order, never a skipped voice; and the row a passing call rests on, the
earliest made of the speakers' rows a voice is allowed on, ties by identifier.

Nothing in ``src/`` calls either function yet (ADR-0441 §2:2): the built check decides.
"""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

import pytest

from ai_assistant.core.types import (
    ANY_KNOWN_SPEAKER,
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    SOLE_KIND,
    UNKNOWN,
    AuthorityCheck,
    CallKind,
    CheckVerdict,
    FixedGround,
    KindTable,
    RefusalGround,
    Row,
    Score,
    Speaker,
    Stamp,
    Sureness,
    Unknown,
    Viewers,
    VoiceCheck,
    VoiceOutcome,
    read_row,
    requesters_of,
)
from ai_assistant.orchestration.authority_check import (
    addressees_of,
    check_authority,
    check_confirmed,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

AT: Final = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)
OWNER: Final = OWNER_PERSON_ID
SECOND: Final = "person:second"
WEATHER: Final = "entity:weather"
SHOP: Final = "entity:shop"
HUB: Final = HUB_ENTITY_ID

SEARCH: Final = CallKind(capability="search_web", name=SOLE_KIND)
EMAIL: Final = CallKind(capability="send_email", name=SOLE_KIND)
TO_HOUSEHOLD: Final = CallKind(capability="send_text", name="to_household")
NOTE: Final = CallKind(capability="remember_fact", name="without_confirm")

NO_GROUNDS: Final[tuple[FixedGround, ...]] = ()


def _row(
    kind: CallKind,
    subject: object,
    threshold: Sureness | None,
    *,
    row_id: str,
    made: int = 0,
) -> Row:
    return Row.model_validate(
        {
            "id": row_id,
            "kind": kind,
            "subject": subject,
            "threshold": threshold,
            "made_by": HUB,
            "made_at": AT + timedelta(seconds=made),
        }
    )


def _table(kind: CallKind, *rows: Row) -> KindTable:
    return KindTable(kind=kind, rows=rows, audience=Viewers.no_one())


def _default(kind: CallKind, threshold: Sureness, row_id: str = "row:default") -> Row:
    return _row(kind, ANY_KNOWN_SPEAKER, threshold, row_id=row_id)


def _unknowns(kind: CallKind, row_id: str = "row:unknown") -> Row:
    return _row(kind, UNKNOWN, None, row_id=row_id)


def _stamp(speaker: Speaker, sureness: Sureness | None = Sureness.NORMAL) -> Stamp:
    if isinstance(speaker, Unknown):
        return Stamp(speaker=UNKNOWN, viewers=Viewers.anyone())
    return Stamp(speaker=speaker, viewers=Viewers.named([speaker]), sureness=sureness)


def _score(*stamps: Stamp) -> Score:
    return Score.of(*stamps)


def _check(  # noqa: PLR0913 — §6:1 names each argument
    kind: CallKind,
    table: KindTable | None,
    score: Score,
    requesters: tuple[Speaker, ...] = (OWNER,),
    *,
    trusted: Mapping[str, Collection[str]] | None = None,
    grounds: tuple[FixedGround, ...] = NO_GROUNDS,
) -> AuthorityCheck:
    marks = trusted
    if marks is None:
        marks = {
            one: () for one in requesters if isinstance(one, str) and one.startswith("person:")
        }
    return check_authority(
        kind, table, score=score, requesters=requesters, trusted=marks, fixed_grounds=grounds
    )


def _outcomes(check: AuthorityCheck) -> dict[Speaker, VoiceOutcome]:
    return {one.speaker: one.outcome for one in check.voices}


# --- §6:1: the arguments, and no store, clock or model --------------------------------


def test_the_check_is_a_function_of_its_arguments_alone() -> None:
    """§6:1: the same arguments give the same outcome, whatever is asked before."""
    table = _table(SEARCH, _default(SEARCH, Sureness.WEAK), _unknowns(SEARCH))
    score = _score(_stamp(OWNER), _stamp(HUB))
    first = _check(SEARCH, table, score)
    _check(EMAIL, None, score)
    assert _check(SEARCH, table, score) == first
    assert first.kind == SEARCH


def test_a_table_of_another_kind_is_refused_as_an_argument() -> None:
    """§6:1, §6:11: the outcome's kind is the one any table given with it is of."""
    table = _table(SEARCH, _default(SEARCH, Sureness.WEAK))
    with pytest.raises(ValueError, match="its kind's"):
        _check(EMAIL, table, _score(_stamp(OWNER)))
    with pytest.raises(ValueError, match="its kind's"):
        check_confirmed(EMAIL, table, confirmer=OWNER)


def test_a_kind_with_no_table_reads_no_row() -> None:
    """§2:10: ``None`` for a kind with no table; each voice short by speaker."""
    check = _check(SEARCH, None, _score(_stamp(OWNER)))
    assert check.voices == (
        VoiceCheck(speaker=OWNER, sureness=Sureness.NORMAL, outcome=VoiceOutcome.SHORT_BY_SPEAKER),
    )
    assert check.verdict is CheckVerdict.REFUSES
    assert check.refusal is RefusalGround.NO_ONE_TO_ASK


def test_requesters_that_are_not_requesters_are_refused() -> None:
    """ADR-0417 §7:3: each once, in one order, never empty."""
    score = _score(_stamp(OWNER), _stamp(SECOND))
    for wrong in ((), (SECOND, OWNER), (OWNER, OWNER)):
        with pytest.raises(ValueError, match="requesters"):
            _check(SEARCH, None, score, wrong, trusted={OWNER: (), SECOND: ()})


def test_trusted_names_each_person_requester_and_no_one_else() -> None:
    """§6:1: each person requester's trusted entities are handed, and no one else's."""
    score = _score(_stamp(OWNER), _stamp(UNKNOWN))
    for wrong in ({}, {OWNER: (), SECOND: ()}, {OWNER: (), "entity:weather": ()}):
        with pytest.raises(ValueError, match="trusted entities are handed"):
            _check(SEARCH, None, score, (OWNER, UNKNOWN), trusted=wrong)
    with pytest.raises(ValueError, match="trusts entities alone"):
        _check(SEARCH, None, score, (OWNER, UNKNOWN), trusted={OWNER: (SECOND,)})


def test_a_fixed_ground_that_is_none_of_the_enums_is_refused() -> None:
    with pytest.raises(ValueError, match="FixedGround's members"):
        _check(SEARCH, None, _score(_stamp(OWNER)), grounds=("no_such_ground",))  # type: ignore[arg-type]


# --- §6:2: one voice per speaker, at its lowest sureness ------------------------------


def test_one_voice_for_each_speaker_at_its_lowest_sureness() -> None:
    """§6:2: two stamps of one speaker make one voice at the lower; Unknown carries none."""
    table = _table(SEARCH, _default(SEARCH, Sureness.WEAK), _unknowns(SEARCH))
    score = _score(
        _stamp(OWNER, Sureness.NORMAL),
        Stamp(speaker=OWNER, viewers=Viewers.anyone(), sureness=Sureness.WEAK),
        _stamp(UNKNOWN),
        _stamp(SECOND, Sureness.NORMAL),
    )
    check = _check(SEARCH, table, score)
    assert [(one.speaker, one.sureness) for one in check.voices] == [
        (OWNER, Sureness.WEAK),
        (SECOND, Sureness.NORMAL),
        (UNKNOWN, None),
    ]


def test_a_score_holding_no_stamp_of_a_requester_is_refused_as_an_argument() -> None:
    """§6:2; ADR-0441 §5:1: the caller makes the call not done."""
    with pytest.raises(ValueError, match="refused as an argument"):
        _check(SEARCH, None, _score(_stamp(UNKNOWN)), (OWNER,))
    with pytest.raises(ValueError, match="refused as an argument"):
        _check(SEARCH, None, _score(_stamp(OWNER)), (OWNER, UNKNOWN))


def test_a_voice_reads_the_row_read_row_gives_it() -> None:
    """§6:2, §2:10, §2:11: own row, else default row, else Unknown's; Unknown its own."""
    own = _row(SEARCH, OWNER, Sureness.NORMAL, row_id="row:own")
    table = _table(SEARCH, own, _default(SEARCH, Sureness.WEAK), _unknowns(SEARCH))
    score = _score(_stamp(OWNER, Sureness.WEAK), _stamp(SECOND, Sureness.WEAK), _stamp(UNKNOWN))
    check = _check(SEARCH, table, score, (OWNER,))
    assert check.voices == (
        VoiceCheck(
            speaker=OWNER,
            sureness=Sureness.WEAK,
            outcome=VoiceOutcome.SHORT_BY_SURENESS,
            row="row:own",
            threshold=Sureness.NORMAL,
        ),
        VoiceCheck(
            speaker=SECOND,
            sureness=Sureness.WEAK,
            outcome=VoiceOutcome.ALLOWED_ON_NO_ROW,
            row="row:default",
        ),
        VoiceCheck(speaker=UNKNOWN, outcome=VoiceOutcome.ALLOWED_ON_NO_ROW, row="row:unknown"),
    )


def test_a_known_speaker_reading_unknowns_row_meets_it() -> None:
    """§2:11: a voice meets Unknown's row, whatever its sureness."""
    table = _table(SEARCH, _unknowns(SEARCH))
    check = _check(SEARCH, table, _score(_stamp(OWNER, Sureness.WEAK)))
    assert check.voices[0].outcome is VoiceOutcome.ALLOWED_ON_NO_ROW
    assert check.voices[0].row == "row:unknown"
    assert check.verdict is CheckVerdict.PASSES


# --- §6:3, §6:4: the skip and trust --------------------------------------------------


@pytest.fixture
def open_search() -> KindTable:
    """A kind no one but a speaker's own row would stop: Unknown may, default at weak."""
    return _table(SEARCH, _default(SEARCH, Sureness.WEAK), _unknowns(SEARCH))


def test_a_trusted_entity_at_normal_not_a_requester_is_skipped(open_search: KindTable) -> None:
    """§6:3, §6:4: recorded and checked against no row."""
    check = _check(
        SEARCH, open_search, _score(_stamp(OWNER), _stamp(WEATHER)), trusted={OWNER: (WEATHER,)}
    )
    (weather,) = [one for one in check.voices if one.speaker == WEATHER]
    assert weather == VoiceCheck(
        speaker=WEATHER, sureness=Sureness.NORMAL, outcome=VoiceOutcome.SKIPPED
    )


def test_an_entity_at_weak_is_not_skipped(open_search: KindTable) -> None:
    """§6:3: only at ``normal`` (ADR-0413 §6:6)."""
    check = _check(
        SEARCH,
        open_search,
        _score(_stamp(OWNER), _stamp(WEATHER, Sureness.WEAK)),
        trusted={OWNER: (WEATHER,)},
    )
    assert _outcomes(check)[WEATHER] is VoiceOutcome.ALLOWED_ON_NO_ROW


def test_an_entity_among_the_requesters_is_not_skipped(open_search: KindTable) -> None:
    """§6:3: a requester's voice is never skipped (ADR-0413 §6:5)."""
    check = _check(SEARCH, open_search, _score(_stamp(WEATHER)), (WEATHER,), trusted={})
    assert _outcomes(check)[WEATHER] is VoiceOutcome.ALLOWED_ON_NO_ROW
    hub_requests = _check(SEARCH, open_search, _score(_stamp(HUB)), (HUB,), trusted={})
    assert _outcomes(hub_requests)[HUB] is VoiceOutcome.ALLOWED_ON_NO_ROW


def test_an_entity_not_trusted_by_every_requester_is_not_skipped(open_search: KindTable) -> None:
    """§6:3, §6:4: one person requester's mark is not enough (ADR-0413 §6:7)."""
    score = _score(_stamp(OWNER), _stamp(SECOND), _stamp(WEATHER))
    check = _check(
        SEARCH, open_search, score, (OWNER, SECOND), trusted={OWNER: (WEATHER,), SECOND: ()}
    )
    assert _outcomes(check)[WEATHER] is VoiceOutcome.ALLOWED_ON_NO_ROW
    both = _check(
        SEARCH, open_search, score, (OWNER, SECOND), trusted={OWNER: (WEATHER,), SECOND: (WEATHER,)}
    )
    assert _outcomes(both)[WEATHER] is VoiceOutcome.SKIPPED


def test_unknown_and_an_entity_trust_no_entity_but_the_hub(open_search: KindTable) -> None:
    """§6:4: a requester trusts the hub whatever it is; Unknown and an entity none else."""
    score = _score(_stamp(UNKNOWN), _stamp(SHOP), _stamp(WEATHER), _stamp(HUB))
    for requesters in ((UNKNOWN,), (SHOP,)):
        check = _check(SEARCH, open_search, score, requesters, trusted={})
        outcomes = _outcomes(check)
        assert outcomes[HUB] is VoiceOutcome.SKIPPED
        assert outcomes[WEATHER] is VoiceOutcome.ALLOWED_ON_NO_ROW


def test_the_hub_is_skipped_wherever_it_does_not_request(open_search: KindTable) -> None:
    """§6:4, ADR-0413 §6:10's note: every requester trusts the hub without a mark."""
    score = _score(_stamp(OWNER), _stamp(SECOND), _stamp(UNKNOWN), _stamp(HUB))
    check = _check(
        SEARCH, open_search, score, (OWNER, SECOND, UNKNOWN), trusted={OWNER: (), SECOND: ()}
    )
    assert _outcomes(check)[HUB] is VoiceOutcome.SKIPPED


def test_a_person_and_unknown_are_never_skipped(open_search: KindTable) -> None:
    """§6:3: only an entity's voice is skipped."""
    score = _score(_stamp(OWNER), _stamp(SECOND), _stamp(UNKNOWN))
    check = _check(SEARCH, open_search, score, (OWNER,))
    assert VoiceOutcome.SKIPPED not in _outcomes(check).values()


# --- §6:5 to §6:8: grounds, verdict and addressees ----------------------------------


def test_a_call_passes_where_no_voice_falls_short_and_no_ground_was_found(
    open_search: KindTable,
) -> None:
    """§6:7."""
    check = _check(SEARCH, open_search, _score(_stamp(OWNER), _stamp(UNKNOWN), _stamp(HUB)))
    assert check.verdict is CheckVerdict.PASSES
    assert (check.addressees, check.refusal, check.fixed_grounds) == ((), None, ())


@pytest.mark.parametrize("ground", list(FixedGround))
def test_a_fixed_ground_requires_confirmed_of_every_voice(
    open_search: KindTable, ground: FixedGround
) -> None:
    """§6:5, §6:7; ADR-0441 §10:2: each voice that reads a row short by sureness of
    confirmed, Unknown's included; a skipped voice skipped; the ground recorded."""
    score = _score(_stamp(OWNER), _stamp(UNKNOWN), _stamp(HUB))
    check = _check(SEARCH, open_search, score, grounds=(ground,))
    assert check.verdict is CheckVerdict.ASKS
    assert check.fixed_grounds == (ground,)
    assert check.addressees == (OWNER,)
    assert check.voices == (
        VoiceCheck(speaker=HUB, sureness=Sureness.NORMAL, outcome=VoiceOutcome.SKIPPED),
        VoiceCheck(
            speaker=OWNER,
            sureness=Sureness.NORMAL,
            outcome=VoiceOutcome.SHORT_BY_SURENESS,
            row="row:default",
            threshold=Sureness.CONFIRMED,
        ),
        VoiceCheck(
            speaker=UNKNOWN,
            outcome=VoiceOutcome.SHORT_BY_SURENESS,
            row="row:unknown",
            threshold=Sureness.CONFIRMED,
        ),
    )


def test_under_a_fixed_ground_a_voice_reading_no_row_is_short_by_speaker() -> None:
    """ADR-0441 §10:2: a voice that reads no row ``short_by_speaker``."""
    table = _table(EMAIL, _default(EMAIL, Sureness.WEAK))
    score = _score(_stamp(OWNER), _stamp(UNKNOWN))
    check = _check(
        EMAIL, table, score, grounds=(FixedGround.PRIVACY_SHORTFALL, FixedGround.DELIBERATE_REPEAT)
    )
    assert _outcomes(check)[UNKNOWN] is VoiceOutcome.SHORT_BY_SPEAKER
    assert check.fixed_grounds == (FixedGround.DELIBERATE_REPEAT, FixedGround.PRIVACY_SHORTFALL)
    assert check.verdict is CheckVerdict.ASKS


def test_a_deliberate_repeat_in_a_work_of_unknown_alone_is_refused(open_search: KindTable) -> None:
    """§6:7, §6:8: no person requester, so no one to ask (ADR-0441 §12's repeat case)."""
    check = _check(
        SEARCH,
        open_search,
        _score(_stamp(UNKNOWN)),
        (UNKNOWN,),
        trusted={},
        grounds=(FixedGround.DELIBERATE_REPEAT,),
    )
    assert check.verdict is CheckVerdict.REFUSES
    assert check.refusal is RefusalGround.NO_ONE_TO_ASK


def test_a_call_short_with_no_person_requester_reading_a_row_is_refused() -> None:
    """§6:7, §6:8: Unknown, an entity and the hub are never asked."""
    table = _table(EMAIL, _default(EMAIL, Sureness.CONFIRMED))
    for requesters in ((UNKNOWN,), (WEATHER,), (HUB,)):
        speakers = [_stamp(one) for one in requesters]
        check = _check(EMAIL, table, _score(*speakers), requesters, trusted={})
        assert check.verdict is CheckVerdict.REFUSES, requesters
        assert check.refusal is RefusalGround.NO_ONE_TO_ASK
        assert check.addressees == ()


def test_addressees_are_the_person_requesters_who_read_a_row_in_their_order() -> None:
    """§6:8: each could make the call at confirmed; a requester who meets its row too."""
    own = _row(EMAIL, SECOND, Sureness.WEAK, row_id="row:second")
    table = _table(EMAIL, own)
    score = _score(_stamp(OWNER), _stamp(SECOND), _stamp(UNKNOWN), _stamp(WEATHER))
    requesters = (WEATHER, OWNER, SECOND, UNKNOWN)
    check = _check(EMAIL, table, score, requesters, trusted={OWNER: (), SECOND: ()})
    outcomes = _outcomes(check)
    assert outcomes[OWNER] is VoiceOutcome.SHORT_BY_SPEAKER
    assert outcomes[SECOND] is VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW
    assert check.verdict is CheckVerdict.ASKS
    assert check.addressees == (SECOND,)
    assert addressees_of(table, requesters) == (SECOND,)
    open_table = _table(EMAIL, own, _default(EMAIL, Sureness.CONFIRMED))
    assert addressees_of(open_table, requesters) == (OWNER, SECOND)


def test_a_mixed_work_finds_its_person_among_the_addressees(open_search: KindTable) -> None:
    """ADR-0441 §6:1: the verdict and addressees whatever the work is; whether the caller
    raises the ask is the caller's (§6:2)."""
    raised = _table(
        SEARCH,
        _row(SEARCH, OWNER, Sureness.CONFIRMED, row_id="row:own"),
        _default(SEARCH, Sureness.WEAK),
        _unknowns(SEARCH),
    )
    check = _check(SEARCH, raised, _score(_stamp(OWNER), _stamp(UNKNOWN)), (OWNER, UNKNOWN))
    assert check.verdict is CheckVerdict.ASKS
    assert check.addressees == (OWNER,)
    assert _outcomes(check)[UNKNOWN] is VoiceOutcome.ALLOWED_ON_NO_ROW


# --- §6:9, §6:10: a ticket's call ---------------------------------------------------


def test_a_tickets_call_passes_where_the_confirmer_reads_a_row() -> None:
    """§6:9: the voice (the confirmer, confirmed) meets every row read; rests on its own."""
    own = _row(EMAIL, OWNER, Sureness.CONFIRMED, row_id="row:own")
    with_own = check_confirmed(EMAIL, _table(EMAIL, own), confirmer=OWNER)
    assert with_own == AuthorityCheck(
        kind=EMAIL, verdict=CheckVerdict.PASSES, confirmer=OWNER, rests_on="row:own"
    )
    on_default = check_confirmed(
        EMAIL, _table(EMAIL, _default(EMAIL, Sureness.CONFIRMED)), confirmer=OWNER
    )
    assert on_default.verdict is CheckVerdict.PASSES
    assert on_default.rests_on is None
    on_unknowns = check_confirmed(SEARCH, _table(SEARCH, _unknowns(SEARCH)), confirmer=OWNER)
    assert on_unknowns.verdict is CheckVerdict.PASSES
    assert on_unknowns.rests_on is None


def test_a_tickets_call_is_refused_where_the_confirmer_reads_no_row() -> None:
    """§6:9: ``short_under_a_ticket``; the confirmer recorded and no voice (§6:10)."""
    for table in (None, _table(EMAIL, _row(EMAIL, SECOND, Sureness.WEAK, row_id="row:second"))):
        check = check_confirmed(EMAIL, table, confirmer=OWNER)
        assert check == AuthorityCheck(
            kind=EMAIL,
            verdict=CheckVerdict.REFUSES,
            confirmer=OWNER,
            refusal=RefusalGround.SHORT_UNDER_A_TICKET,
        )
        assert check.voices == ()
        assert check.fixed_grounds == ()


def test_a_ticket_whose_confirmer_is_unknown_is_refused_even_on_unknowns_row() -> None:
    """ADR-0441 §10:3: refused ``short_under_a_ticket``, though Unknown's row stands."""
    check = check_confirmed(SEARCH, _table(SEARCH, _unknowns(SEARCH)), confirmer=UNKNOWN)
    assert check.verdict is CheckVerdict.REFUSES
    assert check.refusal is RefusalGround.SHORT_UNDER_A_TICKET
    assert check.confirmer is UNKNOWN


def test_an_entity_confirmer_is_read_as_section_6_9_reads_any() -> None:
    """§6:9 as written: no mechanism serves an entity (§6:8, §7:3), and were one the
    confirmer, it passes where it reads a row; ADR-0441 §10:3 names Unknown alone."""
    table = _table(EMAIL, _default(EMAIL, Sureness.CONFIRMED))
    assert check_confirmed(EMAIL, table, confirmer=WEATHER).verdict is CheckVerdict.PASSES
    assert check_confirmed(EMAIL, None, confirmer=WEATHER).verdict is CheckVerdict.REFUSES


# --- §6:14: the row a passing call rests on -------------------------------------------


def test_a_passing_call_rests_on_the_earliest_made_speakers_row() -> None:
    """§6:14: of the speakers' rows voices are allowed on, the earliest made."""
    table = _table(
        SEARCH,
        _row(SEARCH, OWNER, Sureness.WEAK, row_id="row:b", made=5),
        _row(SEARCH, SECOND, Sureness.WEAK, row_id="row:a", made=9),
        _default(SEARCH, Sureness.WEAK),
    )
    score = _score(_stamp(OWNER), _stamp(SECOND), _stamp(WEATHER))
    check = _check(SEARCH, table, score, (OWNER, SECOND), trusted={OWNER: (), SECOND: ()})
    assert check.verdict is CheckVerdict.PASSES
    assert check.rests_on == "row:b"


def test_two_rows_made_at_one_instant_are_ordered_by_identifier() -> None:
    """§6:14: of two made at one instant, the one whose identifier sorts first."""
    table = _table(
        SEARCH,
        _row(SEARCH, OWNER, Sureness.WEAK, row_id="row:z", made=3),
        _row(SEARCH, SECOND, Sureness.WEAK, row_id="row:m", made=3),
    )
    score = _score(_stamp(OWNER), _stamp(SECOND))
    check = _check(SEARCH, table, score, (OWNER, SECOND), trusted={OWNER: (), SECOND: ()})
    assert check.rests_on == "row:m"


def test_the_default_row_and_unknowns_row_are_never_named(open_search: KindTable) -> None:
    """§6:14: a call allowed on those rows alone rests on none."""
    check = _check(SEARCH, open_search, _score(_stamp(OWNER), _stamp(UNKNOWN)))
    assert check.verdict is CheckVerdict.PASSES
    assert check.rests_on is None


def test_an_entitys_own_row_is_a_speakers_row() -> None:
    """§2:3, §6:14: an entity other than the hub may hold a row of its own."""
    table = _table(SEARCH, _row(SEARCH, WEATHER, Sureness.NORMAL, row_id="row:weather"))
    check = _check(SEARCH, table, _score(_stamp(WEATHER)), (WEATHER,), trusted={})
    assert _outcomes(check)[WEATHER] is VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW
    assert check.rests_on == "row:weather"


# --- ADR-0418 §11's worked examples -------------------------------------------------


def test_example_1_a_search_in_the_owners_chat() -> None:
    """§11's first example: with a cost entered it passes on no row; with none, it asks."""
    score = _score(_stamp(OWNER), _stamp(HUB))
    costed = _table(SEARCH, _default(SEARCH, Sureness.WEAK), _unknowns(SEARCH))
    check = _check(SEARCH, costed, score)
    assert _outcomes(check) == {
        HUB: VoiceOutcome.SKIPPED,
        OWNER: VoiceOutcome.ALLOWED_ON_NO_ROW,
    }
    assert (check.verdict, check.rests_on) == (CheckVerdict.PASSES, None)
    uncosted = _table(SEARCH, _default(SEARCH, Sureness.CONFIRMED))
    check = _check(SEARCH, uncosted, score)
    (owner,) = [one for one in check.voices if one.speaker == OWNER]
    assert (owner.outcome, owner.threshold) == (
        VoiceOutcome.SHORT_BY_SURENESS,
        Sureness.CONFIRMED,
    )
    assert (check.verdict, check.addressees) == (CheckVerdict.ASKS, (OWNER,))


def test_example_2_a_web_pages_text_asks_for_an_email() -> None:
    """§11's second example: the owner short of confirmed, Unknown short by speaker, the hub
    skipped; it asks the owner, and the approve's ticket passes for (owner, confirmed)."""
    table = _table(EMAIL, _default(EMAIL, Sureness.CONFIRMED))
    check = _check(EMAIL, table, _score(_stamp(OWNER), _stamp(UNKNOWN), _stamp(HUB)))
    assert _outcomes(check) == {
        HUB: VoiceOutcome.SKIPPED,
        OWNER: VoiceOutcome.SHORT_BY_SURENESS,
        UNKNOWN: VoiceOutcome.SHORT_BY_SPEAKER,
    }
    assert (check.verdict, check.addressees) == (CheckVerdict.ASKS, (OWNER,))
    ticket = check_confirmed(EMAIL, table, confirmer=OWNER)
    assert ticket.verdict is CheckVerdict.PASSES


def test_example_3_a_task_the_owner_set_texts_the_household() -> None:
    """§11's third example: the task's requesters are the owner's; its table is anyone."""
    table = _table(TO_HOUSEHOLD, _default(TO_HOUSEHOLD, Sureness.WEAK), _unknowns(TO_HOUSEHOLD))
    check = _check(TO_HOUSEHOLD, table, _score(_stamp(OWNER)))
    assert _outcomes(check) == {OWNER: VoiceOutcome.ALLOWED_ON_NO_ROW}
    assert check.verdict is CheckVerdict.PASSES


def test_example_4_a_row_that_asks_for_confirmed_and_the_tap() -> None:
    """§11's fourth example: the owner's own row at confirmed holds them short whatever
    the default and Unknown's rows say; the ticket passes resting on that row."""
    own = _row(SEARCH, OWNER, Sureness.CONFIRMED, row_id="row:own-confirmed")
    table = _table(SEARCH, own, _default(SEARCH, Sureness.WEAK), _unknowns(SEARCH))
    check = _check(SEARCH, table, _score(_stamp(OWNER), _stamp(HUB)))
    (owner,) = [one for one in check.voices if one.speaker == OWNER]
    assert owner == VoiceCheck(
        speaker=OWNER,
        sureness=Sureness.NORMAL,
        outcome=VoiceOutcome.SHORT_BY_SURENESS,
        row="row:own-confirmed",
        threshold=Sureness.CONFIRMED,
    )
    assert (check.verdict, check.addressees) == (CheckVerdict.ASKS, (OWNER,))
    ticket = check_confirmed(SEARCH, table, confirmer=OWNER)
    assert (ticket.verdict, ticket.rests_on) == (CheckVerdict.PASSES, "row:own-confirmed")


def test_example_5_a_trusted_entitys_voice_in_the_score() -> None:
    """§11's fifth example: trusted, the weather service is skipped; not trusted, it reads
    the default row and meets it at normal; beside a second requester who does not trust
    it, it is not skipped."""
    table = _table(NOTE, _default(NOTE, Sureness.WEAK))
    score = _score(_stamp(OWNER), _stamp(WEATHER), _stamp(HUB))
    trusted = _check(NOTE, table, score, trusted={OWNER: (WEATHER,)})
    assert _outcomes(trusted) == {
        HUB: VoiceOutcome.SKIPPED,
        OWNER: VoiceOutcome.ALLOWED_ON_NO_ROW,
        WEATHER: VoiceOutcome.SKIPPED,
    }
    assert trusted.verdict is CheckVerdict.PASSES
    untrusted = _check(NOTE, table, score, trusted={OWNER: ()})
    assert _outcomes(untrusted)[WEATHER] is VoiceOutcome.ALLOWED_ON_NO_ROW
    assert untrusted.verdict is CheckVerdict.PASSES
    two = _score(_stamp(OWNER), _stamp(SECOND), _stamp(WEATHER), _stamp(HUB))
    beside = _check(NOTE, table, two, (OWNER, SECOND), trusted={OWNER: (WEATHER,), SECOND: ()})
    assert _outcomes(beside)[WEATHER] is VoiceOutcome.ALLOWED_ON_NO_ROW
    assert _outcomes(beside)[HUB] is VoiceOutcome.SKIPPED


# --- the laws, over a seeded spread -----------------------------------------------------

_PERSONS: Final = (OWNER, SECOND, "person:third")
_ENTITIES: Final = (WEATHER, SHOP)
_SURENESSES: Final = (Sureness.WEAK, Sureness.NORMAL)
_THRESHOLDS: Final = (Sureness.WEAK, Sureness.NORMAL, Sureness.CONFIRMED)


def _spread_table(rng: random.Random) -> KindTable | None:
    if rng.random() < 0.1:
        return None
    rows: list[Row] = []
    for number, speaker in enumerate((*_PERSONS, *_ENTITIES)):
        if rng.random() < 0.4:
            rows.append(
                _row(
                    SEARCH,
                    speaker,
                    rng.choice(_THRESHOLDS),
                    row_id=f"row:{rng.randrange(1000):03d}-{number}",
                    made=rng.randrange(4),
                )
            )
    unknown_may = rng.random() < 0.5
    if unknown_may:
        rows.append(_unknowns(SEARCH))
    if rng.random() < 0.6:
        allowed = (Sureness.WEAK,) if unknown_may else _THRESHOLDS
        rows.append(_default(SEARCH, rng.choice(allowed)))
    return _table(SEARCH, *rows)


def _spread_case(
    rng: random.Random,
) -> tuple[
    KindTable | None,
    Score,
    tuple[Speaker, ...],
    dict[str, tuple[str, ...]],
    tuple[FixedGround, ...],
]:
    pool: list[Speaker] = [*_PERSONS, *_ENTITIES, HUB, UNKNOWN]
    speakers = rng.sample(pool, rng.randint(1, len(pool)))
    stamps: list[Stamp] = []
    for speaker in speakers:
        if isinstance(speaker, Unknown):
            stamps.append(_stamp(UNKNOWN))
            continue
        for _ in range(rng.randint(1, 2)):
            stamps.append(_stamp(speaker, rng.choice(_SURENESSES)))
    requesters = requesters_of(rng.sample(speakers, rng.randint(1, len(speakers))))
    trusted = {
        one: tuple(rng.sample(_ENTITIES, rng.randint(0, len(_ENTITIES))))
        for one in requesters
        if isinstance(one, str) and one.startswith("person:")
    }
    grounds = tuple(one for one in FixedGround if rng.random() < 0.15)
    return _spread_table(rng), Score.of(*stamps), requesters, trusted, grounds


def _trusts(requester: Speaker, entity: str, trusted: dict[str, tuple[str, ...]]) -> bool:
    return entity == HUB or entity in trusted.get(str(requester), ())


def _expected_outcome(
    table: KindTable | None,
    speaker: Speaker,
    sureness: Sureness | None,
    *,
    skipped: bool,
    grounded: bool,
) -> VoiceOutcome:
    """§2:11, §6:3, §6:5 read apart from the module."""
    if skipped:
        return VoiceOutcome.SKIPPED
    row = read_row(table, speaker)
    if row is None:
        return VoiceOutcome.SHORT_BY_SPEAKER
    if grounded:
        return VoiceOutcome.SHORT_BY_SURENESS
    meets = row.subject is UNKNOWN or (
        sureness is not None and row.threshold is not None and row.threshold <= sureness
    )
    if not meets:
        return VoiceOutcome.SHORT_BY_SURENESS
    if isinstance(row.subject, str) and row.subject == speaker:
        return VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW
    return VoiceOutcome.ALLOWED_ON_NO_ROW


@pytest.mark.parametrize("seed", range(300))
def test_the_laws_hold_over_a_seeded_spread(seed: int) -> None:
    """§6:2 to §6:8, §6:14: each law, against a reading written apart from the module."""
    rng = random.Random(seed)  # noqa: S311 — a seeded spread, not a secret
    table, score, requesters, trusted, grounds = _spread_case(rng)
    check = check_authority(
        SEARCH, table, score=score, requesters=requesters, trusted=trusted, fixed_grounds=grounds
    )
    speakers = requesters_of(one.speaker for one in score.stamps)
    # §6:2: one voice per speaker, in the requesters' one order, at the lowest sureness.
    assert tuple(one.speaker for one in check.voices) == speakers
    expected: dict[Speaker, VoiceOutcome] = {}
    for voice in check.voices:
        surenesses = [
            one.sureness for one in score.stamps if one.speaker == voice.speaker and one.sureness
        ]
        assert voice.sureness == (min(surenesses) if surenesses else None)
        skipped = (
            isinstance(voice.speaker, str)
            and voice.speaker.startswith("entity:")
            and voice.speaker not in requesters
            and voice.sureness is Sureness.NORMAL
            and all(_trusts(one, voice.speaker, trusted) for one in requesters)
        )
        expected[voice.speaker] = _expected_outcome(
            table, voice.speaker, voice.sureness, skipped=skipped, grounded=bool(grounds)
        )
    assert _outcomes(check) == expected
    short = any(
        one in {VoiceOutcome.SHORT_BY_SURENESS, VoiceOutcome.SHORT_BY_SPEAKER}
        for one in expected.values()
    )
    # §6:8: the person requesters who read a row, in the requesters' order.
    asked = tuple(
        one
        for one in requesters
        if isinstance(one, str) and one.startswith("person:") and read_row(table, one) is not None
    )
    skipped_voices = {one.speaker for one in check.voices if one.outcome is VoiceOutcome.SKIPPED}
    assert not skipped_voices & set(check.addressees)
    # §6:7: the verdict.
    if not short and not grounds:
        assert check.verdict is CheckVerdict.PASSES
        own = [
            row
            for row in (read_row(table, one.speaker) for one in check.voices)
            if row is not None
            and isinstance(row.subject, str)
            and expected.get(row.subject) is VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW
        ]
        # §6:14: the earliest made, ties by identifier; none where there is no such row.
        earliest = min(own, key=lambda row: (row.made_at, row.id)).id if own else None
        assert check.rests_on == earliest
    elif asked:
        assert (check.verdict, check.addressees) == (CheckVerdict.ASKS, asked)
    else:
        assert (check.verdict, check.refusal) == (CheckVerdict.REFUSES, RefusalGround.NO_ONE_TO_ASK)
    assert check.fixed_grounds == grounds
    assert AuthorityCheck.model_validate_json(check.model_dump_json()) == check


@pytest.mark.parametrize("seed", range(100))
def test_a_tickets_call_over_a_seeded_spread(seed: int) -> None:
    """§6:9: passes exactly where a known confirmer reads a row, resting on its own."""
    rng = random.Random(seed)  # noqa: S311 — a seeded spread, not a secret
    table = _spread_table(rng)
    pool: list[Speaker] = [*_PERSONS, *_ENTITIES, UNKNOWN]
    confirmer = rng.choice(pool)
    check = check_confirmed(SEARCH, table, confirmer=confirmer)
    row = read_row(table, confirmer)
    if row is None or isinstance(confirmer, Unknown):
        assert check.refusal is RefusalGround.SHORT_UNDER_A_TICKET
    else:
        assert check.verdict is CheckVerdict.PASSES
        assert check.rests_on == (row.id if row.subject == confirmer else None)
    assert (check.voices, check.addressees, check.confirmer) == ((), (), confirmer)
