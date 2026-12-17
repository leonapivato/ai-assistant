"""ADR-0458 §2:2: the ``core`` values widening and vouching need, read by nothing.

PW-a0 adds, beside ADR-0420 §15's rows, the rows of ADR-0458 §3 marked PW-a0:
``FixedGround.holder_ticket`` (§4), a ``LabelKind`` member for a hub chat message (§5:7),
``vouched(score, voucher)`` (§6:1, ADR-0414 §11:3), ``Sight.person_requesters`` and
``Sight.takes_vouch(score)`` (§8:2, §8:4), and the widening's and the vouching's
capabilities in ``WORDED_CAPABILITIES`` (§9:4). Each is pinned here as a value, and a last
test pins that **nothing in ``src`` reads any of them** outside ``core/types.py``: their
readers are the later changes of ADR-0458 §2 (PW-a1 to PW-c2).
"""

from __future__ import annotations

import ast
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    WORDED_CAPABILITIES,
    CapabilityEffect,
    CostBasis,
    FixedGround,
    Idempotency,
    InputSender,
    LabelKind,
    PlanningLabel,
    RecordHome,
    RequestedCall,
    Reversibility,
    RiskLevel,
    Score,
    Sight,
    SightBound,
    SightReader,
    Speaker,
    Stamp,
    Sureness,
    ToolCost,
    ToolDefinition,
    Viewers,
    label_prefix,
    vouched,
)
from ai_assistant.testing import with_phase_declaration

if TYPE_CHECKING:
    from collections.abc import Iterator

#: A second person, as ADR-0414 §11's first example names one.
_SECOND: Final = "person:second"
_ENTITY: Final = "entity:a-provider"
_OWNER_SENDS: Final = InputSender(speaker=OWNER_PERSON_ID)
_SECOND_SENDS: Final = InputSender(speaker=_SECOND)
_NO_ONE_SENDS: Final = InputSender(speaker=UNKNOWN)
_THE_OWNER: Final = Viewers.named((OWNER_PERSON_ID,))
_THE_OWNER_AND_THE_SECOND: Final = Viewers.named((OWNER_PERSON_ID, _SECOND))

_SRC: Final = Path(__file__).resolve().parents[2] / "src" / "ai_assistant"


def _stamp(
    speaker: Speaker, viewers: Viewers, sureness: Sureness | None = Sureness.NORMAL
) -> Stamp:
    return Stamp(speaker=speaker, viewers=viewers, sureness=sureness)


# --- §4: holder_ticket ------------------------------------------------------------------


def test_holder_ticket_is_a_member_added_after_the_two_grounds() -> None:
    """§4:1, §4:2: the member is added, never renamed, after ADR-0415 §7:1's two."""
    assert FixedGround("holder_ticket") is FixedGround.HOLDER_TICKET
    assert list(FixedGround)[-1] is FixedGround.HOLDER_TICKET


def test_the_documentation_names_which_members_are_section_7_1s_grounds() -> None:
    """§4:2: each member a ground or a tool's own rule on which a call asks whatever its row
    says, naming which ADR-0415 §7:1 counts: its two, and not ``holder_ticket``."""
    enum_doc = " ".join((FixedGround.__doc__ or "").split())
    assert "a tool's own rule" in enum_doc
    assert "none of §7:1's grounds" in enum_doc
    assert "ADR-0415 §7:3" in enum_doc
    sources = ast.parse((_SRC / "core" / "types.py").read_text())
    docs = _member_docs(sources, "FixedGround")
    assert "one of ADR-0415 §7:1's two grounds" in docs["DELIBERATE_REPEAT"]
    assert "one of ADR-0415 §7:1's two grounds" in docs["PRIVACY_SHORTFALL"]
    assert "none of ADR-0415 §7:1's grounds" in docs["HOLDER_TICKET"]
    assert "ADR-0415 §7:3" in docs["HOLDER_TICKET"]


def _member_docs(module: ast.Module, name: str) -> dict[str, str]:
    """Each member of class ``name`` and the docstring that follows it, flattened."""
    (cls,) = (one for one in module.body if isinstance(one, ast.ClassDef) and one.name == name)
    docs: dict[str, str] = {}
    for first, second in zip(cls.body, cls.body[1:], strict=False):
        if (
            isinstance(first, ast.Assign)
            and isinstance(first.targets[0], ast.Name)
            and isinstance(second, ast.Expr)
            and isinstance(second.value, ast.Constant)
            and isinstance(second.value.value, str)
        ):
            docs[first.targets[0].id] = " ".join(second.value.value.split())
    return docs


# --- §5:7: a hub chat message's label --------------------------------------------------


def test_a_hub_chat_message_takes_a_label_of_its_own_kind_and_prefix() -> None:
    """§3's first row, §5:7: the kind, its prefix ``C`` and ``_LABEL_SHAPE`` admit it."""
    assert LabelKind("hub_chat_message") is LabelKind.HUB_CHAT_MESSAGE
    assert label_prefix(LabelKind.HUB_CHAT_MESSAGE) == "C"
    label = PlanningLabel(label="C12", kind=LabelKind.HUB_CHAT_MESSAGE, id="conversation:c-1:3")
    assert PlanningLabel.model_validate_json(label.model_dump_json()) == label


def test_no_other_kind_takes_the_c_prefix_and_a_c_label_names_no_other_kind() -> None:
    """ADR-0307 §5:1: each kind its own prefix, and a label carries its kind's."""
    assert [kind for kind in LabelKind if label_prefix(kind) == "C"] == [LabelKind.HUB_CHAT_MESSAGE]
    with pytest.raises(ValidationError, match="its kind's prefix"):
        PlanningLabel(label="C1", kind=LabelKind.PLACE, id="conversation:c-1")
    with pytest.raises(ValidationError, match="its kind's prefix"):
        PlanningLabel(label="L1", kind=LabelKind.HUB_CHAT_MESSAGE, id="conversation:c-1:3")


# --- §6:1: vouched, ADR-0414 §11:3 -----------------------------------------------------


def test_example_one_a_second_persons_stamp_becomes_the_vouchers_viewers_unchanged() -> None:
    """ADR-0414 §11's first example: (the second person, {the owner, the second person},
    normal) becomes (the owner, {the owner, the second person}, normal)."""
    score = Score.of(_stamp(_SECOND, _THE_OWNER_AND_THE_SECOND))
    assert vouched(score, OWNER_PERSON_ID) == Score.of(
        _stamp(OWNER_PERSON_ID, _THE_OWNER_AND_THE_SECOND)
    )


def test_example_two_the_owners_own_lowered_words_become_normal() -> None:
    """ADR-0414 §11's second example: (the owner, anyone, weak) becomes (the owner, anyone,
    normal): a person may vouch for their own lowered words (§11:3)."""
    score = Score.of(_stamp(OWNER_PERSON_ID, Viewers.anyone(), Sureness.WEAK))
    assert vouched(score, OWNER_PERSON_ID) == Score.of(_stamp(OWNER_PERSON_ID, Viewers.anyone()))


def test_every_stamp_is_made_the_vouchers_the_hubs_and_unknowns_among_them() -> None:
    """§11:3, ADR-0420 §11:8: the vouch names no other speaker, the hub none among them;
    each stamp keeps its viewers."""
    score = Score.of(
        _stamp(UNKNOWN, Viewers.anyone(), None),
        _stamp(HUB_ENTITY_ID, Viewers.named((HUB_ENTITY_ID, OWNER_PERSON_ID))),
        _stamp(_ENTITY, Viewers.named((_ENTITY, OWNER_PERSON_ID)), Sureness.WEAK),
        _stamp(OWNER_PERSON_ID, _THE_OWNER, Sureness.WEAK),
        _stamp(OWNER_PERSON_ID, _THE_OWNER),
    )
    result = vouched(score, OWNER_PERSON_ID)
    assert {one.speaker for one in result.stamps} == {OWNER_PERSON_ID}
    assert {one.sureness for one in result.stamps} == {Sureness.NORMAL}
    assert {one.viewers for one in result.stamps} == {one.viewers for one in score.stamps}


def test_a_stamp_whose_named_viewers_lack_the_voucher_is_refused() -> None:
    """§3, §6:1; ADR-0414 §11:1: a person vouches only for what they may see."""
    score = Score.of(
        _stamp(OWNER_PERSON_ID, _THE_OWNER), _stamp(_ENTITY, Viewers.named((_ENTITY,)))
    )
    with pytest.raises(ValueError, match="only for what they may see"):
        vouched(score, OWNER_PERSON_ID)
    with pytest.raises(ValueError, match="only for what they may see"):
        vouched(Score.of(_stamp(OWNER_PERSON_ID, _THE_OWNER)), _SECOND)


class _Text(StrEnum):
    """Text of another type than ``str``, as a ``StrEnum`` member is."""

    OWNER = OWNER_PERSON_ID


@pytest.mark.parametrize(
    "voucher", [HUB_ENTITY_ID, _ENTITY, UNKNOWN, "not-an-identity", _Text.OWNER, None]
)
def test_a_voucher_is_a_person(voucher: object) -> None:
    """ADR-0420 §11:5: the voucher is a confirmer or a work's one person requester; a value
    that is not exactly a ``str``, a ``StrEnum`` member among them, is refused alike."""
    with pytest.raises(ValueError, match="a voucher is a person"):
        vouched(Score.of(_stamp(OWNER_PERSON_ID, Viewers.anyone())), voucher)  # type: ignore[arg-type]


def test_a_vouch_of_a_vouch_changes_nothing_more() -> None:
    """Every stamp of a vouch is already the voucher's at normal (ADR-0458 §6's note)."""
    score = Score.of(_stamp(_SECOND, _THE_OWNER_AND_THE_SECOND, Sureness.WEAK))
    once = vouched(score, OWNER_PERSON_ID)
    assert vouched(once, OWNER_PERSON_ID) == once


# --- §8:2: Sight.person_requesters ----------------------------------------------------


def test_a_works_sight_holds_the_persons_among_its_requesters() -> None:
    """§8:2: the persons among the recorded requesters; Unknown, the hub and an entity
    are no persons."""
    sight = Sight.of_work(
        (OWNER_PERSON_ID, UNKNOWN, HUB_ENTITY_ID, _ENTITY, _SECOND),
        (_OWNER_SENDS,),
        activation="a",
        covers=None,
        ask_answered=False,
    )
    assert sight.person_requesters == (OWNER_PERSON_ID, _SECOND)


def test_the_requesters_are_read_once_so_an_iterator_gives_both_bounds_and_persons() -> None:
    """No constructor gains an input (§3's row): the one ``requesters`` makes both."""

    def requesters() -> Iterator[str]:
        yield OWNER_PERSON_ID

    for made in (
        Sight.of_work(requesters(), (), activation="a", covers=None, ask_answered=False),
        Sight.of_unminted_work(requesters(), (), covers=None, ask_answered=False),
    ):
        assert made.person_requesters == (OWNER_PERSON_ID,)
        assert made.bounds == (SightBound.person(OWNER_PERSON_ID),)


def test_a_live_works_unminted_sight_holds_them_too() -> None:
    """§8:1, §8:2: ``of_unminted_work`` sets them as ``of_work`` does."""
    sight = Sight.of_unminted_work(
        (_SECOND, OWNER_PERSON_ID), (_NO_ONE_SENDS,), covers=None, ask_answered=False
    )
    assert sight.reader is SightReader.PRODUCER
    assert sight.person_requesters == (OWNER_PERSON_ID, _SECOND)


def test_a_work_whose_facts_were_not_recorded_holds_none() -> None:
    """§8:2: made from the recorded requesters, so none where none are recorded."""
    assert Sight.of_work(None, (), activation="a", covers=None, ask_answered=False) == Sight(
        reader=SightReader.WORK, bounds=(SightBound.anyone(),), activation="a"
    )
    assert Sight.of_unminted_work(None, (), covers=None, ask_answered=False).person_requesters == ()


def test_every_other_sight_holds_none() -> None:
    """§8:1, §8:2: a producer's, a run's and an owner's act's are not reached (O2)."""
    assert Sight.of_producer((OWNER_PERSON_ID,), (_OWNER_SENDS,)).person_requesters == ()
    assert Sight.of_run(RecordHome.owners()).person_requesters == ()
    assert Sight.of_owners_act(None).person_requesters == ()


def test_a_tidy_ups_sight_carries_the_works() -> None:
    """§8:1, §8:2: the tidy-up a work asks for reads by that work's own sight."""
    work = Sight.of_work(
        (OWNER_PERSON_ID,), (_OWNER_SENDS,), activation="a", covers=None, ask_answered=False
    )
    assert Sight.of_tidy_up(work).person_requesters == (OWNER_PERSON_ID,)


def test_a_sight_made_again_holds_every_person_it_held_and_those_it_is_made_from() -> None:
    """§8:2: never fewer within a work, as its bounds never widen (ADR-0383 §6:6)."""
    had = Sight.of_work((_SECOND,), (), activation="a", covers=None, ask_answered=False)
    again = Sight.of_work(
        (OWNER_PERSON_ID,), (), activation="a", had=had, covers=None, ask_answered=False
    )
    assert again.person_requesters == (OWNER_PERSON_ID, _SECOND)
    unrecorded = Sight.of_work(None, (), activation="a", had=had, covers=None, ask_answered=False)
    assert unrecorded.person_requesters == (_SECOND,)
    live = Sight.of_unminted_work((_SECOND,), (), covers=None, ask_answered=False)
    assert Sight.of_unminted_work(
        (OWNER_PERSON_ID,), (), had=live, covers=None, ask_answered=False
    ).person_requesters == (OWNER_PERSON_ID, _SECOND)


def test_a_meet_holds_every_person_either_side_holds() -> None:
    """§8:2."""
    one = Sight.of_work((_SECOND,), (), activation="a", covers=None, ask_answered=False)
    other = Sight.of_work((OWNER_PERSON_ID,), (), activation="a", covers=None, ask_answered=False)
    assert one.meet(other).person_requesters == (OWNER_PERSON_ID, _SECOND)
    assert other.meet(one).person_requesters == (OWNER_PERSON_ID, _SECOND)


def test_they_decide_nothing_a_sight_sees() -> None:
    """§8:2: no store's answer changes before PW-b; ``sees`` never reads them."""
    made = Sight.of_work(
        (OWNER_PERSON_ID,), (_OWNER_SENDS,), activation="a", covers=None, ask_answered=False
    )
    bare = made.model_copy(update={"person_requesters": ()})
    for score in (
        Score.of(_stamp(OWNER_PERSON_ID, _THE_OWNER)),
        Score.of(_stamp(_SECOND, Viewers.named((_SECOND,)))),
        Score.of(_stamp(HUB_ENTITY_ID, Viewers.anyone())),
    ):
        assert made.sees(score) == bare.sees(score)


def test_a_person_requester_is_a_person_and_only_a_works_or_live_works_sight_holds_one() -> None:
    """§8:2: the value as it is set, refused where no constructor would set it."""
    with pytest.raises(ValidationError, match="are persons"):
        Sight(
            reader=SightReader.WORK,
            bounds=(SightBound.anyone(),),
            activation="a",
            person_requesters=(_ENTITY,),
        )
    for reader in (SightReader.RUN, SightReader.OWNERS_ACT):
        with pytest.raises(ValidationError, match="carry person requesters"):
            Sight(
                reader=reader,
                bounds=(SightBound.person(OWNER_PERSON_ID),),
                person_requesters=(OWNER_PERSON_ID,),
            )


def test_they_are_held_once_in_order_and_a_dump_leaves_none_out() -> None:
    """Held as the bounds are; a sight holding none is written as it was before them."""
    sight = Sight(
        reader=SightReader.WORK,
        bounds=(SightBound.anyone(),),
        activation="a",
        person_requesters=(_SECOND, OWNER_PERSON_ID, _SECOND),
    )
    assert sight.person_requesters == (OWNER_PERSON_ID, _SECOND)
    assert Sight.model_validate_json(sight.model_dump_json()) == sight
    producer = Sight.of_producer((OWNER_PERSON_ID,), ())
    assert "person_requesters" not in producer.model_dump()


def test_a_person_requester_is_held_verbatim_as_its_speaker_is() -> None:
    """§8:2: the recorded requesters, never normalised, so a requester whose identifier
    carries whitespace is not taken for another person whose identifier does not."""
    spaced = "person:alice "
    for made in (
        Sight.of_work((spaced,), (), activation="a", covers=None, ask_answered=False),
        Sight.of_unminted_work((spaced,), (), covers=None, ask_answered=False),
    ):
        assert made.person_requesters == (spaced,)
        assert made.bounds == (SightBound.person(spaced),)
        assert Sight.model_validate_json(made.model_dump_json()) == made
        their_vouch = Score.of(_stamp(spaced, Viewers.anyone()))
        anothers_vouch = Score.of(_stamp("person:alice", Viewers.anyone()))
        assert made.takes_vouch(their_vouch)
        assert not made.takes_vouch(anothers_vouch)


# --- §8:4: Sight.takes_vouch ------------------------------------------------------------


def test_a_vouch_stands_in_where_its_one_speaker_is_a_person_requester() -> None:
    """§3, §8:4: its one speaker among the sight's person requesters."""
    sight = Sight.of_work(
        (OWNER_PERSON_ID,), (_SECOND_SENDS,), activation="a", covers=None, ask_answered=False
    )
    owners = vouched(Score.of(_stamp(_SECOND, _THE_OWNER_AND_THE_SECOND)), OWNER_PERSON_ID)
    seconds = vouched(Score.of(_stamp(_SECOND, _THE_OWNER_AND_THE_SECOND)), _SECOND)
    assert sight.takes_vouch(owners)
    assert not sight.takes_vouch(seconds), "a sender is no requester"


def test_no_vouch_stands_in_for_a_sight_holding_no_person_requester() -> None:
    """§8:1: a producer's sight, and a work no person requests, are not reached."""
    owners = Score.of(_stamp(OWNER_PERSON_ID, _THE_OWNER))
    assert not Sight.of_producer((OWNER_PERSON_ID,), ()).takes_vouch(owners)
    assert not Sight.of_work(
        (UNKNOWN,), (), activation="a", covers=None, ask_answered=False
    ).takes_vouch(owners)


def test_a_score_of_more_than_one_speaker_or_of_unknown_is_taken_by_no_sight() -> None:
    """A vouch names its voucher alone (§6:1), so no other score stands in."""
    sight = Sight.of_work(
        (OWNER_PERSON_ID, _SECOND), (), activation="a", covers=None, ask_answered=False
    )
    both = Score.of(
        _stamp(OWNER_PERSON_ID, _THE_OWNER_AND_THE_SECOND),
        _stamp(_SECOND, _THE_OWNER_AND_THE_SECOND),
    )
    assert not sight.takes_vouch(both)
    assert not sight.takes_vouch(Score.of(_stamp(UNKNOWN, Viewers.anyone(), None)))


# --- §9:4: WORDED_CAPABILITIES ---------------------------------------------------------


def _tool(capability: str) -> ToolDefinition:
    fields: dict[str, object] = {
        "id": capability,
        "capability": capability,
        "description": f"The {capability} call.",
        "risk_level": RiskLevel.LOW,
        "reversibility": Reversibility.IRREVERSIBLE,
        "side_effecting": True,
        "effect": CapabilityEffect.OWN_RECORDS,
        "leaves_hub": False,
        "outcome_can_be_unknown": False,
        "safe_to_repeat": True,
        "reads": (),
        "writes": (),
        "discloses": (),
        "cost": ToolCost(basis=CostBasis.FREE),
        "idempotency": Idempotency.NATURAL,
        "parameters_schema": {
            "type": "object",
            "properties": {"record": {"type": "string"}},
            "required": ["record"],
        },
    }
    return ToolDefinition(**with_phase_declaration(fields))  # type: ignore[arg-type]  # heterogeneous test kwargs


@pytest.mark.parametrize("capability", ["widen_record", "vouch_for_record"])
def test_a_widenings_or_a_vouchs_requested_call_carries_the_records_text(
    capability: str,
) -> None:
    """§9:4: the card shows the named record's exact text by ``RequestedCall.wording``."""
    assert capability in WORDED_CAPABILITIES
    call = RequestedCall(
        tool=_tool(capability), values={"record": "N1"}, wording="Lunch at noon on Friday."
    )
    assert call.wording == "Lunch at noon on Friday."
    assert RequestedCall.model_validate_json(call.model_dump_json()) == call


def test_the_validators_refusal_names_no_memory() -> None:
    """§3's row: ``RequestedCall``'s validator words name no memory."""
    with pytest.raises(ValidationError) as refused:
        RequestedCall(tool=_tool("book_stay"), values={"record": "N1"}, wording="PRIVATE")
    message = str(refused.value)
    assert "memory" not in message
    assert "PRIVATE" not in message


# --- nothing in src reads what this change adds ------------------------------------------


#: What PW-a0 adds, by the attribute, name or string a reader would use, and the modules
#: allowed to name it: ``core/types.py`` alone, where it is defined.
_ADDED: Final = frozenset(
    {
        "person_requesters",
        "takes_vouch",
        "vouched",
        "HOLDER_TICKET",
        "holder_ticket",
        "HUB_CHAT_MESSAGE",
        "hub_chat_message",
        "widen_record",
        "vouch_for_record",
    }
)
_DEFINED_IN: Final = "core/types.py"

#: PW-a1 (ADR-0458 §2:3) has the conversation store and its canonical fake make a message's
#: vouch's score, ``vouched`` of the stored original's, inside ``vouch_message``'s step, as
#: the coordinator ruled on the pre-review's B1 (ADR-0420 §11:6, ADR-0458 §6:1): those two
#: modules call ``vouched``, and their member is itself called by nothing before PW-c2
#: (``tests/memory/test_nothing_calls_the_conversation_stores_widening.py``).
_CALLS_VOUCHED: Final = frozenset({"memory/conversation_store.py", "testing/conversations.py"})

#: ``orchestration/person_block.py`` has a function ``person_requesters`` of its own, over a
#: work's stored requesters, which reads no sight: it is called and imported by its bare
#: name (``engine.py`` among the importers), and named by a string in its own ``__all__``.
#: So a bare name or an import of ``person_requesters`` is passed over everywhere, and a
#: string of it in that one module; an attribute read of it, and a string of it anywhere
#: else, is a read.
_NAMESAKE: Final = "person_requesters"
_NAMESAKES_MODULE: Final = "orchestration/person_block.py"


def _names_used(tree: ast.AST, module: str = "") -> Iterator[str]:
    """Every name, attribute and string constant a module's code holds, docstrings aside.

    :data:`_NAMESAKE` is passed over as a bare name or an import anywhere, and as a string
    in :data:`_NAMESAKES_MODULE` alone.
    """
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            yield node.attr
        elif isinstance(node, ast.Name):
            if node.id != _NAMESAKE:
                yield node.id
        elif isinstance(node, ast.alias):
            yield from (one for one in (node.name, node.asname or node.name) if one != _NAMESAKE)
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
            and not (node.value == _NAMESAKE and module == _NAMESAKES_MODULE)
        ):
            yield node.value


def test_nothing_in_src_reads_what_this_change_adds() -> None:
    """ADR-0458 §2:2, §8:2: no store reads ``person_requesters`` or calls ``takes_vouch``
    before PW-b, nothing hands ``holder_ticket`` before PW-c1, nothing mints a hub chat
    message's label before PW-c1, nothing calls ``vouched`` before PW-c2, and no tool
    declares either capability.

    **What it cannot see**, being a reading of each module's code: a name built at run time
    (``FixedGround("holder_" + "ticket")``); an enumeration of an enum, which reaches every
    member without naming one (``for kind in LabelKind``, as planning's label book counts
    each kind's labels); and a dump of a whole model, which carries every field without
    naming one (``sight.model_dump_json()``, as ``sight_key`` binds a sight in the memory
    and plan stores). Neither of the last two decides anything by the new values.
    """
    found: dict[str, set[str]] = {}
    for path in sorted(_SRC.rglob("*.py")):
        module = path.relative_to(_SRC).as_posix()
        if module == _DEFINED_IN:
            continue
        for name in _names_used(ast.parse(path.read_text()), module):
            if name in _ADDED and not (name == "vouched" and module in _CALLS_VOUCHED):
                found.setdefault(name, set()).add(module)
    assert found == {}


def test_the_scan_finds_a_read_and_passes_over_the_namesake_alone() -> None:
    """The scan above sees a reader by attribute, by name and by string, and passes over
    ``person_block``'s function alone."""
    read = set(
        _names_used(
            ast.parse(
                "sight.person_requesters\nvouched(s, v)\n"
                "getattr(sight, 'takes_vouch')\nsight.model_dump()['person_requesters']\n"
                "g = FixedGround('holder_ticket')"
            ),
            "memory/conversation_store.py",
        )
    )
    assert {"person_requesters", "takes_vouch", "vouched", "holder_ticket"} <= read
    namesake = (
        "from x import person_requesters\nperson_requesters(())\n__all__ = ['person_requesters']"
    )
    assert "person_requesters" not in set(_names_used(ast.parse(namesake), _NAMESAKES_MODULE))
    assert "person_requesters" in set(_names_used(ast.parse(namesake), "orchestration/engine.py"))
