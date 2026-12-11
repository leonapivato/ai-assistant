"""ADR-0420 §4:1 to §4:3 and §4:6's check, as PO-c builds it: pure, and called by nothing.

``check_privacy`` is a function of its arguments alone (§4:1): the call's kind, its
audience as §3 finds it, the activation's score, the named records' scores (an argument,
ADR-0444 §6:2) and whether the call runs under a ticket. The cases below are ADR-0420 §4's
verdict table row by row (§4:3, §4:6), the score it compares (§4:2, ADR-0444 §6:1), ADR-0444
§6's table of the tools whose calls name a stored record and §6:3's limit, and the bound:
nothing in ``src`` calls it until PO-d (ADR-0444 §2:4, §2:7).
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Final

import pytest
from pydantic import ValidationError

import ai_assistant
from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    HUB_STAMP,
    OWNER_PERSON_ID,
    SOLE_KIND,
    UNKNOWN,
    CallAudience,
    CallKind,
    PrivacyCheck,
    PrivacyVerdict,
    Score,
    Stamp,
    Sureness,
    Viewers,
    privacy_of,
)
from ai_assistant.orchestration.privacy_check import (
    audience_covered,
    check_privacy,
    target_covered,
)
from ai_assistant.permissions.starting_tables import STARTING_ROWS

_SEARCH: Final = CallKind(capability="search_web", name=SOLE_KIND)
_PROVIDER: Final = "entity:search-provider"
_OTHER: Final = "person:someone-else"

_ANYONE: Final = Viewers.anyone()
_NO_ONE: Final = Viewers.no_one()
_OWNER: Final = Viewers.named((OWNER_PERSON_ID,))
_OWNER_AND_PROVIDER: Final = Viewers.named((OWNER_PERSON_ID, _PROVIDER))


def _stamp(viewers: Viewers) -> Stamp:
    return Stamp(speaker=OWNER_PERSON_ID, viewers=viewers, sureness=Sureness.NORMAL)


#: An activation's score whose privacy is each of the three the table reads.
_SCORE_OF: Final = {
    "anyone": Score.of(_stamp(_ANYONE), HUB_STAMP),
    "owner": Score.of(_stamp(_OWNER), HUB_STAMP),
    "owner-and-provider": Score.of(_stamp(_OWNER_AND_PROVIDER), HUB_STAMP),
}

#: A record narrower than anything: Unknown's words, seen by no one.
_NO_ONES: Final = Score.of(Stamp(speaker=UNKNOWN, viewers=_NO_ONE))


def _audience(
    stated: Viewers = _NO_ONE,
    provider: str | None = None,
    target: Viewers | str | None = None,
) -> CallAudience:
    return CallAudience.model_validate(
        {"stated_audience": stated, "provider": provider, "target_audience": target}
    )


#: ADR-0420 §4's verdict table (§4:3): each part of a call's audience against a privacy of
#: anyone, of the owner, and of the owner with the provider's entity. ``True`` is covered.
_TABLE: Final = [
    # The stated audience (§3:1), by ``viewers_cover``.
    ("stated no one", _audience(), {"anyone": True, "owner": True, "owner-and-provider": True}),
    (
        "stated the owner",
        _audience(stated=_OWNER),
        {"anyone": True, "owner": True, "owner-and-provider": True},
    ),
    (
        "stated anyone",
        _audience(stated=_ANYONE),
        {"anyone": True, "owner": False, "owner-and-provider": False},
    ),
    # The provider where it names one (§3:3), by ``viewers_cover`` of that entity.
    (
        "a named provider",
        _audience(provider=_PROVIDER),
        {"anyone": True, "owner": False, "owner-and-provider": True},
    ),
    # An unresolved provider, covered only by anyone (§3:5).
    (
        "an unresolved provider",
        _audience(provider="unresolved"),
        {"anyone": True, "owner": False, "owner-and-provider": False},
    ),
    # The target's audience where it is viewers (§3:4), by ``viewers_cover``.
    (
        "a target of no one",
        _audience(target=_NO_ONE),
        {"anyone": True, "owner": True, "owner-and-provider": True},
    ),
    (
        "a target of the owner",
        _audience(target=_OWNER),
        {"anyone": True, "owner": True, "owner-and-provider": True},
    ),
    (
        "a target naming someone else",
        _audience(target=Viewers.named((OWNER_PERSON_ID, _OTHER))),
        {"anyone": True, "owner": False, "owner-and-provider": False},
    ),
    (
        "a target of anyone",
        _audience(target=_ANYONE),
        {"anyone": True, "owner": False, "owner-and-provider": False},
    ),
    # An unidentified target, covered only by anyone (§3:5).
    (
        "an unidentified target",
        _audience(target="unidentified"),
        {"anyone": True, "owner": False, "owner-and-provider": False},
    ),
    # Every part at once: covered only where each is.
    (
        "a provider and a target",
        _audience(provider=_PROVIDER, target=_OWNER),
        {"anyone": True, "owner": False, "owner-and-provider": True},
    ),
    (
        "a stated audience short beside covered parts",
        _audience(stated=_ANYONE, provider=_PROVIDER, target=_OWNER),
        {"anyone": True, "owner": False, "owner-and-provider": False},
    ),
]

_ROWS: Final = [
    pytest.param(audience, privacy, covered, id=f"{name}-{privacy}")
    for name, audience, by_privacy in _TABLE
    for privacy, covered in by_privacy.items()
]


@pytest.mark.parametrize(("audience", "privacy", "covered"), _ROWS)
def test_the_verdict_table_row_by_row(audience: CallAudience, privacy: str, covered: bool) -> None:
    """§4:3: covered where the privacy covers every part, short otherwise; and §4:6: a call
    under a ticket that would be short is answered by its ticket, one covered stays so."""
    score = _SCORE_OF[privacy]

    plain = check_privacy(_SEARCH, audience, score, named=(), under_a_ticket=False)
    ticketed = check_privacy(_SEARCH, audience, score, named=(), under_a_ticket=True)

    assert plain.verdict is (PrivacyVerdict.COVERED if covered else PrivacyVerdict.SHORT)
    assert ticketed.verdict is (
        PrivacyVerdict.COVERED if covered else PrivacyVerdict.ANSWERED_BY_TICKET
    )
    assert audience_covered(privacy_of(score), audience) is covered
    for one in (plain, ticketed):
        assert (one.kind, one.privacy, one.audience) == (_SEARCH, privacy_of(score), audience)


@pytest.mark.parametrize(
    ("privacy", "covered"),
    [(_ANYONE, True), (_OWNER, False), (_NO_ONE, False), (_OWNER_AND_PROVIDER, False)],
)
def test_an_unidentified_target_is_covered_only_by_anyone(privacy: Viewers, covered: bool) -> None:
    """ADR-0420 §3:5; ADR-0444 §5:4: the covering of an unidentified target holds only
    where the present privacy is anyone, as §4:11's covering of a place reads it."""
    assert target_covered(privacy, "unidentified") is covered


def test_the_privacy_compared_takes_the_named_records_together_with_the_activation() -> None:
    """§4:2, ADR-0444 §6:1: ``privacy_of`` the activation's score taken together with each
    named record's: a record narrower than the activation narrows what is compared, for that
    call alone."""
    audience = _audience(provider=_PROVIDER)
    activation = _SCORE_OF["anyone"]
    record = Score.of(_stamp(_OWNER))

    alone = check_privacy(_SEARCH, audience, activation, named=(), under_a_ticket=False)
    with_record = check_privacy(
        _SEARCH, audience, activation, named=(record,), under_a_ticket=False
    )

    assert (alone.privacy, alone.verdict) == (_ANYONE, PrivacyVerdict.COVERED)
    assert (with_record.privacy, with_record.verdict) == (_OWNER, PrivacyVerdict.SHORT)


def test_several_named_records_are_each_taken_in() -> None:
    """§4:2: the score of *each* stored record the call names."""
    owners = Score.of(_stamp(_OWNER_AND_PROVIDER))
    narrower = Score.of(_stamp(_OWNER))

    checked = check_privacy(
        _SEARCH,
        _audience(provider=_PROVIDER),
        _SCORE_OF["anyone"],
        named=(owners, narrower),
        under_a_ticket=False,
    )

    assert checked.privacy == _OWNER
    assert checked.verdict is PrivacyVerdict.SHORT


def test_a_live_stamp_moves_no_privacy() -> None:
    """ADR-0444 §6's note, ADR-0441 §4:4: a live stamp's viewers are anyone, so the
    activation's score with one compares the privacy the score without it does; the caller
    hands the activation's score alone (§6:1)."""
    activation = _SCORE_OF["owner"]
    live = Score.of(
        *activation.stamps, Stamp(speaker=_OTHER, viewers=_ANYONE, sureness=Sureness.WEAK)
    )
    audience = _audience(provider=_PROVIDER)

    without = check_privacy(_SEARCH, audience, activation, named=(), under_a_ticket=False)
    with_live = check_privacy(_SEARCH, audience, live, named=(), under_a_ticket=False)

    assert with_live == without


@pytest.mark.parametrize("bad", ["a score", None, 3])
def test_a_score_that_is_none_is_refused(bad: object) -> None:
    """The scores are typed: a value that is no score is refused as an argument."""
    with pytest.raises(TypeError):
        check_privacy(_SEARCH, _audience(), bad, named=(), under_a_ticket=False)  # type: ignore[arg-type]  # the refusal under test
    with pytest.raises(TypeError):
        check_privacy(
            _SEARCH,
            _audience(),
            _SCORE_OF["owner"],
            named=(bad,),  # type: ignore[arg-type]  # the refusal under test
            under_a_ticket=False,
        )


#: ADR-0444 §6's table: the calls the declarations on ``main`` give that name a stored
#: record, by kind.
_NAMING_A_RECORD: Final = [
    *(
        (tool, SOLE_KIND)
        for tool in (
            "start_matter",
            "note_matter",
            "read_matter",
            "tidy_matter",
            "add_to_matter",
            "remove_from_matter",
            "merge_matters",
            "move_to_matter",
            "split_matter",
            "group_matters",
        )
    ),
    ("pin_memory", SOLE_KIND),
    ("unpin_memory", SOLE_KIND),
    ("read_episode", SOLE_KIND),
    ("stop_work", SOLE_KIND),
    ("answer_offer", SOLE_KIND),
    ("cancel_task", SOLE_KIND),
    ("spawn_task", "one_off"),
    ("spawn_task", "with_rule"),
    ("reread_result", SOLE_KIND),
]


def test_section_6s_table_names_kinds_the_starting_tables_hold() -> None:
    """ADR-0444 §6's table reads the declarations on ``main``: each kind it names is one
    ADR-0418 §3's starting table holds, so each starts at the stated audience no one
    (ADR-0420 §3:2, ADR-0444 §12:1)."""
    assert set(_NAMING_A_RECORD) <= set(STARTING_ROWS)


@pytest.mark.parametrize(
    ("capability", "name"),
    [pytest.param(*one, id=f"{one[0]}-{one[1]}") for one in _NAMING_A_RECORD],
)
@pytest.mark.parametrize("activation", sorted(_SCORE_OF))
def test_no_verdict_moves_by_a_named_record_at_the_starting_audience(
    capability: str, name: str, activation: str
) -> None:
    """ADR-0444 §6:3: while every kind whose calls name a stored record keeps its starting
    audience, no one, each such kind adds no provider and no target, so its calls are
    covered whatever the score, the narrowest named record included; the named records move
    only what ``PrivacyCheck.privacy`` records. What the check is given for such a call is
    its kind's stated audience alone, and the named records' scores PO-d supplies (§6:2)."""
    kind = CallKind(capability=capability, name=name)
    given = _audience()
    score = _SCORE_OF[activation]

    without = check_privacy(kind, given, score, named=(), under_a_ticket=False)
    with_records = check_privacy(
        kind, given, score, named=(_NO_ONES, Score.of(_stamp(_OWNER))), under_a_ticket=False
    )

    assert without.verdict is PrivacyVerdict.COVERED
    assert with_records.verdict is PrivacyVerdict.COVERED
    assert with_records.privacy == _NO_ONE
    assert without.privacy == privacy_of(score)


def test_a_stated_audience_widened_from_no_one_makes_a_named_record_ask() -> None:
    """ADR-0444 §15's row 15: once ``set_kind_audience`` widens such a kind's audience, a
    call naming a record narrower than it is short."""
    kind = CallKind(capability="read_episode", name=SOLE_KIND)
    widened = _audience(stated=_OWNER)

    checked = check_privacy(
        kind, widened, _SCORE_OF["anyone"], named=(_NO_ONES,), under_a_ticket=False
    )

    assert checked.verdict is PrivacyVerdict.SHORT


# --- the bound: called by nothing (ADR-0444 §2:4, §2:7) -------------------------------

#: The modules PO-c builds, which nothing in ``src`` imports until PO-d.
_UNWIRED: Final = (
    "ai_assistant.orchestration.privacy_check",
    "ai_assistant.orchestration.call_audience",
)


def _imports(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(one.name for one in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module)
            names.update(f"{node.module}.{one.name}" for one in node.names)
    return names


def _referred(tree: ast.Module) -> set[str]:
    """Every name the code refers to, as a name, an attribute or an imported name."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.ImportFrom | ast.Import):
            names.update(one.asname or one.name for one in node.names)
    return names


def test_nothing_in_src_calls_the_check_or_the_look_up() -> None:
    """ADR-0444 §2:4: the check and the look-up are called by nothing until PO-d. No module
    of the package but the two imports either, and no code elsewhere refers to a name of
    theirs; a docstring or comment naming the check is no call."""
    package = Path(ai_assistant.__file__).parent
    names = (
        "check_privacy",
        "audience_covered",
        "target_covered",
        "call_audience",
        "place_target_audience",
        "reach_of",
        "CallReach",
        "AUDIENCE_UNREAD",
        "PROVIDER_ACCOUNT_KINDS",
    )
    for path in sorted(package.rglob("*.py")):
        module = ".".join(path.relative_to(package.parent).with_suffix("").parts)
        if module in _UNWIRED:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        assert not any(one.startswith(_UNWIRED) for one in _imports(tree)), module
        assert not set(names) & _referred(tree), module


# --- the covering rule's two copies agree (ADR-0420 §4:3) ------------------------------

_HUB: Final = HUB_ENTITY_ID
_OTHER_ENTITY: Final = "entity:another-provider"

#: The privacies the grid compares: anyone, no one, and named sets of persons and entities.
_GRID_PRIVACIES: Final = (
    _ANYONE,
    _NO_ONE,
    _OWNER,
    _OWNER_AND_PROVIDER,
    Viewers.named((_PROVIDER,)),
    Viewers.named((_OTHER,)),
    Viewers.named((OWNER_PERSON_ID, _OTHER)),
    Viewers.named((OWNER_PERSON_ID, _HUB)),
)
_GRID_STATED: Final = (
    _NO_ONE,
    _OWNER,
    _ANYONE,
    Viewers.named((_OTHER,)),
    Viewers.named((OWNER_PERSON_ID, _OTHER)),
    Viewers.named((_PROVIDER,)),
)
_GRID_PROVIDERS: Final = (None, "unresolved", _PROVIDER, _OTHER_ENTITY, _HUB)
_GRID_TARGETS: Final = (
    None,
    "unidentified",
    _NO_ONE,
    _OWNER,
    _ANYONE,
    Viewers.named((_OTHER,)),
    Viewers.named((OWNER_PERSON_ID, _OTHER)),
    Viewers.named((_PROVIDER,)),
    _OWNER_AND_PROVIDER,
)


def test_cores_covering_rule_and_the_checks_agree_over_the_whole_grid() -> None:
    """§4:3 is written twice, in ``PrivacyCheck``'s validator, since ``core`` imports no
    ``orchestration``, and in :func:`audience_covered`: over every privacy, stated audience,
    provider and target of the grid, a record accepts ``covered`` exactly where the check's
    copy covers, and a verdict of short exactly where it does not, so the copies cannot
    drift apart unseen."""
    seen = 0
    for privacy in _GRID_PRIVACIES:
        for stated in _GRID_STATED:
            for provider in _GRID_PROVIDERS:
                for target in _GRID_TARGETS:
                    audience = _audience(stated, provider, target)
                    covered = audience_covered(privacy, audience)
                    for verdict in (PrivacyVerdict.COVERED, PrivacyVerdict.SHORT):
                        accepted = _accepted(privacy, audience, verdict)
                        assert accepted is (covered is (verdict is PrivacyVerdict.COVERED)), (
                            privacy,
                            audience,
                            verdict,
                        )
                    seen += 1
    assert seen == 8 * 6 * 5 * 9


def _accepted(privacy: Viewers, audience: CallAudience, verdict: PrivacyVerdict) -> bool:
    """Whether ``core``'s record accepts ``verdict`` of ``audience`` under ``privacy``."""
    try:
        PrivacyCheck(kind=_SEARCH, privacy=privacy, audience=audience, verdict=verdict)
    except ValidationError:
        return False
    return True
