"""A chat's own stamp and its classification, read by nothing yet (ADR-0459 §2:2).

Clause by clause: ADR-0453 §5:1 (what the stamp is formed from), §5:2 (each failed read, and
a fault never read as viewers that cover), ADR-0445 §7:1 (viewers not naming the record's
person), ADR-0445 §4:1, §4:2 and §7:2 (the classification), ADR-0453 §3:1 (a stamp that passes
only by a requester's live stamp is not kept), each over a hub chat conversation and the
line's chat; and the named test that nothing in ``src`` reads either function (ADR-0459 §2:2,
which PT-b2 rewrites to name its readers, §2:3).
"""

from __future__ import annotations

import ast
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import pytest

import ai_assistant
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    HUB_STAMP,
    OWNER_PERSON_ID,
    UNKNOWN,
    PlaceCarrier,
    Score,
    Stamp,
    Sureness,
    ThingKey,
    ThingKind,
    ThingRecord,
    Viewers,
)
from ai_assistant.orchestration.chat_stamp import (
    ChatShown,
    NotFormed,
    RecordUnread,
    Unread,
    ViewersUnread,
    chat_classified,
    chat_own_stamp,
)
from ai_assistant.orchestration.permission_check import place_connection
from ai_assistant.orchestration.person_block import StartTest, person_requesters
from ai_assistant.orchestration.place_acts import starting_viewers_of

_AT: Final = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
_PROVIDER: Final = "entity:a-provider"
_CARRIER: Final = "entity:the-lines-bot"
_OTHER: Final = "person:another"
_CONVERSATION: Final = "conversation:c-1"
_LINE: Final = "telegram:the-line"

_OWNER_ALONE: Final = Viewers.named((OWNER_PERSON_ID,))
_OWNER_AND_PROVIDER: Final = Viewers.named((OWNER_PERSON_ID, _PROVIDER))

#: A failed read of the chat's starting viewers: its settings, a group or its carrier's link,
#: which the caller's reader does not tell apart (ADR-0459 §3:1).
_VIEWERS_FAULT: Final[ViewersUnread] = Unread.VIEWERS


def _record(place: str) -> ThingRecord:
    """The thing record of ``place``'s connection, naming the owner (ADR-0381 §4:1)."""
    connection = place_connection(place)
    assert connection is not None
    key = ThingKey(kind=ThingKind.CONNECTION, identifier=connection)
    return ThingRecord(key=key, person=OWNER_PERSON_ID, recorded_at=_AT)


def _resolved(viewers: Viewers, members: tuple[str, ...]) -> Viewers:
    """``viewers`` with the common providers' group resolved to ``members``, as the caller
    resolves it before the stamp is formed (ADR-0417 §3:7)."""
    names = [one for one in viewers.names if one != COMMON_PROVIDERS_GROUP_ID]
    return Viewers.named((*names, *members))


def _default_viewers(place: str, carrier: PlaceCarrier, members: tuple[str, ...]) -> Viewers:
    """A default chat's starting viewers (no settings record), its group resolved."""
    named = starting_viewers_of(place, None, carrier)
    assert COMMON_PROVIDERS_GROUP_ID in named.names
    return _resolved(named, members)


def _owners(viewers: Viewers, sureness: Sureness = Sureness.NORMAL) -> Stamp:
    return Stamp(speaker=OWNER_PERSON_ID, viewers=viewers, sureness=sureness)


def _unknown(viewers: Viewers) -> Stamp:
    return Stamp(speaker=UNKNOWN, viewers=viewers)


def _test(
    *, start: Score, trigger: Score | None = None, privacy: Viewers, requesters: tuple[str, ...]
) -> StartTest:
    """The person block's test at a work's start (ADR-0454 §2:2): the start with the live
    stamps, and the trigger's score without them."""
    persons = person_requesters(requesters)
    return StartTest(
        start=start,
        trigger=start if trigger is None else trigger,
        start_privacy=privacy,
        requesters=tuple(requesters) if requesters else (UNKNOWN,),
        trusted={one: frozenset() for one in persons},
    )


#: An owner's work in a sensitive chat (starting viewers the owner alone).
_SENSITIVE_WORK: Final = _test(
    start=Score.of(_owners(_OWNER_ALONE), HUB_STAMP),
    privacy=_OWNER_ALONE,
    requesters=(OWNER_PERSON_ID,),
)
#: An owner's work in a default chat with a common provider.
_DEFAULT_WORK: Final = _test(
    start=Score.of(_owners(_OWNER_AND_PROVIDER), HUB_STAMP),
    privacy=_OWNER_AND_PROVIDER,
    requesters=(OWNER_PERSON_ID,),
)
#: A work every owner's stamp passes: its start holds the owner at `weak`, at a privacy of no
#: one, which every viewers cover.
_PASSES_ANY: Final = _test(
    start=Score.of(_owners(_OWNER_ALONE, Sureness.WEAK)),
    privacy=Viewers.no_one(),
    requesters=(OWNER_PERSON_ID,),
)


# --- ADR-0453 §5:1: what the stamp is formed from ---------------------------------------------


@pytest.mark.parametrize(
    ("place", "carrier", "added"),
    [
        pytest.param(_CONVERSATION, PlaceCarrier.hub(), (), id="a-hub-chat-conversation"),
        pytest.param(_LINE, PlaceCarrier.of(_CARRIER), (_CARRIER,), id="the-lines-chat"),
    ],
)
def test_a_chats_stamp_is_the_records_person_at_its_places_resolved_viewers(
    place: str, carrier: PlaceCarrier, added: tuple[str, ...]
) -> None:
    """§5:1, ADR-0420 §10:2, ADR-0424 §2:4: the person the connection's record names, the
    starting viewers of the chat's own place with its group resolved to its present members,
    and ``normal``; a carrier the place has is among its viewers."""
    viewers = _default_viewers(place, carrier, (_PROVIDER,))

    stamp = chat_own_stamp(viewers, _record(place))

    assert stamp == Stamp(
        speaker=OWNER_PERSON_ID,
        viewers=Viewers.named((OWNER_PERSON_ID, _PROVIDER, *added)),
        sureness=Sureness.NORMAL,
    )


def test_a_group_resolved_to_no_member_adds_no_one_and_is_no_fault() -> None:
    """ADR-0417 §3:7: a group with no present member names no one in the stamp; it is formed."""
    viewers = _default_viewers(_CONVERSATION, PlaceCarrier.hub(), ())

    assert chat_own_stamp(viewers, _record(_CONVERSATION)) == _owners(_OWNER_ALONE)


def test_a_place_whose_starting_viewers_are_anyone_forms_no_stamp() -> None:
    """ADR-0445 §7:1: a chat "whose starting viewers do not name the person its record names"
    is not shown with a stamp of its own, and ADR-0417 §3:5: "Viewers that are anyone name no
    one". Read together, as the coordinator ruled on this change's pre-review: not formed, and
    the owner's chat is shown by the entry (ADR-0445 §7:2)."""
    own = chat_own_stamp(Viewers.anyone(), _record(_CONVERSATION))

    assert own == NotFormed(holder=OWNER_PERSON_ID, unread=frozenset())
    assert chat_classified(own, test=_PASSES_ANY, origin_listed_or_asked=False) is (
        ChatShown.BY_THE_ENTRY
    )


def test_viewers_still_naming_a_group_are_refused() -> None:
    """The caller resolves each group before the stamp is formed (ADR-0417 §3:7)."""
    named = starting_viewers_of(_CONVERSATION, None, PlaceCarrier.hub())

    with pytest.raises(ValueError, match="resolved"):
        chat_own_stamp(named, _record(_CONVERSATION))


# --- ADR-0453 §5:2 and ADR-0445 §7:1: not formed ------------------------------------------------


def test_a_failed_read_of_the_viewers_leaves_the_stamp_not_formed() -> None:
    """§5:2: the place's settings, a group its starting viewers name, its carrier's link: one
    value, the caller's reader raising on each without saying which (ADR-0459 §3:1)."""
    assert chat_own_stamp(_VIEWERS_FAULT, _record(_CONVERSATION)) == NotFormed(
        holder=OWNER_PERSON_ID, unread=frozenset({Unread.VIEWERS})
    )


@pytest.mark.parametrize(
    "record", [None, Unread.RECORD], ids=["record-missing", "record-unreadable"]
)
def test_a_record_missing_or_unreadable_leaves_the_stamp_not_formed(
    record: RecordUnread | None,
) -> None:
    """§5:2, ADR-0445 §7:1: a record missing and one that cannot be read are one case."""
    assert chat_own_stamp(_OWNER_ALONE, record) == NotFormed(
        holder=None, unread=frozenset({Unread.RECORD})
    )


def test_every_failed_read_is_said() -> None:
    """Both the record and a read of the viewers failed: both are said."""
    assert chat_own_stamp(_VIEWERS_FAULT, None) == NotFormed(
        holder=None, unread=frozenset({Unread.VIEWERS, Unread.RECORD})
    )


@pytest.mark.parametrize(
    ("holder", "unread"),
    [
        pytest.param(OWNER_PERSON_ID, {Unread.RECORD}, id="a-holder-with-the-record-unread"),
        pytest.param(None, set(), id="no-holder-with-the-record-read"),
        pytest.param(None, {Unread.VIEWERS}, id="no-holder-with-the-viewers-alone-unread"),
    ],
)
def test_a_stamp_not_formed_names_no_holder_exactly_where_its_record_was_not_read(
    holder: str | None, unread: set[Unread]
) -> None:
    """ADR-0445 §7:2 reads "the owner's own by a record that can be read": a record fault that
    still named a holder would show an unnamed chat by the entry."""
    with pytest.raises(ValueError, match="holder"):
        NotFormed(holder=holder, unread=frozenset(unread))


@pytest.mark.parametrize(
    "viewers",
    [Viewers.named((_PROVIDER,)), Viewers.no_one()],
    ids=["a-provider-alone", "no-one"],
)
def test_viewers_not_naming_the_records_person_leave_the_stamp_not_formed(
    viewers: Viewers,
) -> None:
    """ADR-0445 §7:1: starting viewers that do not name the person the record names."""
    assert chat_own_stamp(viewers, _record(_CONVERSATION)) == NotFormed(
        holder=OWNER_PERSON_ID, unread=frozenset()
    )


@pytest.mark.parametrize("named", [True, False])
@pytest.mark.parametrize(
    ("viewers", "record_read"),
    [
        pytest.param(_VIEWERS_FAULT, True, id="viewers-unread-record-read"),
        pytest.param(_VIEWERS_FAULT, False, id="viewers-unread-record-unread"),
        pytest.param(_OWNER_ALONE, False, id="viewers-read-record-unread"),
    ],
)
def test_a_fault_is_never_read_as_viewers_that_cover(
    viewers: Viewers | ViewersUnread, record_read: bool, named: bool
) -> None:
    """§5:2: in a work every owner's stamp would pass, a chat whose stamp could not be formed
    for a fault is never kept at a stamp of its own."""
    held: ThingRecord | RecordUnread = _record(_CONVERSATION) if record_read else Unread.RECORD

    own = chat_own_stamp(viewers, held)

    assert isinstance(own, NotFormed)
    shown = chat_classified(own, test=_PASSES_ANY, origin_listed_or_asked=named)
    assert shown is not ChatShown.KEPT


# --- ADR-0445 §4:1, §4:2: a stamp formed -----------------------------------------------------


def test_a_stamp_the_test_holds_for_is_kept() -> None:
    """ADR-0445 §4:1 (§13's row 2): a sensitive chat's work and a default chat, whose stamp
    changes nothing about the start."""
    own = chat_own_stamp(_OWNER_AND_PROVIDER, _record(_CONVERSATION))

    assert chat_classified(own, test=_SENSITIVE_WORK, origin_listed_or_asked=False) is (
        ChatShown.KEPT
    )


def test_the_owners_chat_the_test_fails_for_is_shown_by_the_entry() -> None:
    """ADR-0445 §3:1, §4:2 (§13's row 1): a default chat's work and a sensitive chat, whose
    viewers do not cover its starting privacy."""
    own = chat_own_stamp(_OWNER_ALONE, _record(_CONVERSATION))

    assert chat_classified(own, test=_DEFAULT_WORK, origin_listed_or_asked=False) is (
        ChatShown.BY_THE_ENTRY
    )


def test_another_persons_chat_the_test_fails_for_is_not_shown() -> None:
    """ADR-0420 §10:4: §3:1's offer is the owner's own chats alone. No record names anyone
    but the owner in this build (ADR-0381 §3:3), so the stamp is built by hand."""
    own = Stamp(speaker=_OTHER, viewers=Viewers.named((_OTHER,)), sureness=Sureness.NORMAL)

    assert chat_classified(own, test=_DEFAULT_WORK, origin_listed_or_asked=True) is (
        ChatShown.NOT_SHOWN
    )


# --- ADR-0453 §3:1: a stamp that passes only by a requester's live stamp ------------------------


def _shape_a() -> StartTest:
    """A hub chat message from a device linked to no one when it was written, its sender read
    as the owner when it was taken in (ADR-0453 §3's route): the trigger's score holds Unknown
    and no stamp of the owner, and the start holds the owner's live stamp beside it."""
    trigger = Score.of(_unknown(_OWNER_AND_PROVIDER), HUB_STAMP)
    live = _owners(Viewers.anyone())
    return _test(
        start=Score.of(*trigger.stamps, live),
        trigger=trigger,
        privacy=_OWNER_AND_PROVIDER,
        requesters=(OWNER_PERSON_ID,),
    )


def test_a_stamp_passing_only_by_a_live_stamp_is_shown_by_the_entry() -> None:
    """§3:1: not kept, and shown by the entry (ADR-0445 §4:2); against the start alone, with
    the live stamp, it would have passed, so the trigger's score is what decides."""
    own = chat_own_stamp(_OWNER_AND_PROVIDER, _record(_CONVERSATION))
    test = _shape_a()
    start_alone = replace(test, trigger=test.start)

    assert chat_classified(own, test=start_alone, origin_listed_or_asked=True) is ChatShown.KEPT
    assert chat_classified(own, test=test, origin_listed_or_asked=True) is (ChatShown.BY_THE_ENTRY)


@pytest.mark.parametrize("held", [Sureness.WEAK, Sureness.NORMAL])
def test_a_trigger_holding_the_speaker_keeps_the_stamp_whatever_live_stamp_stands(
    held: Sureness,
) -> None:
    """ADR-0453 §3's note: where the trigger's score holds a stamp of the chat's speaker, at
    ``weak`` or ``normal``, the chat's stamp passes on it alone: §3:1 does not reach it."""
    trigger = Score.of(_owners(_OWNER_AND_PROVIDER, held), HUB_STAMP)
    live = _owners(Viewers.anyone(), Sureness.WEAK)
    test = _test(
        start=Score.of(*trigger.stamps, live),
        trigger=trigger,
        privacy=_OWNER_AND_PROVIDER,
        requesters=(OWNER_PERSON_ID,),
    )
    own = chat_own_stamp(_OWNER_AND_PROVIDER, _record(_CONVERSATION))

    assert chat_classified(own, test=test, origin_listed_or_asked=False) is ChatShown.KEPT


def test_a_stranger_s_work_shows_the_owners_chat_by_the_entry() -> None:
    """ADR-0445 §13's rows 3 and 4: a work whose start holds Unknown alone, the owner not
    being in it, shows the owner's chats by the entry, its origin among them."""
    test = _test(
        start=Score.of(_unknown(_OWNER_AND_PROVIDER), HUB_STAMP),
        privacy=_OWNER_AND_PROVIDER,
        requesters=(),
    )
    own = chat_own_stamp(_OWNER_AND_PROVIDER, _record(_CONVERSATION))

    assert chat_classified(own, test=test, origin_listed_or_asked=True) is ChatShown.BY_THE_ENTRY


# --- ADR-0445 §7:2: a stamp not formed --------------------------------------------------------


@pytest.mark.parametrize("record", [None, Unread.RECORD])
def test_a_chat_whose_record_cannot_be_read_is_shown_by_the_entry_where_named_alone(
    record: RecordUnread | None,
) -> None:
    """§7:2 (§13's row 15): its origin, a list's place or an asked place by the entry; any
    other, not the owner's own by a record that can be read, not shown."""
    own = chat_own_stamp(_OWNER_AND_PROVIDER, record)

    assert chat_classified(own, test=_PASSES_ANY, origin_listed_or_asked=True) is (
        ChatShown.BY_THE_ENTRY
    )
    assert chat_classified(own, test=_PASSES_ANY, origin_listed_or_asked=False) is (
        ChatShown.NOT_SHOWN
    )


@pytest.mark.parametrize("named", [True, False])
@pytest.mark.parametrize("fault", [_VIEWERS_FAULT, None], ids=str)
def test_the_owners_chat_whose_stamp_is_not_formed_is_shown_by_the_entry(
    fault: ViewersUnread | None, named: bool
) -> None:
    """§7:2 (§13's row 16): the owner's own by a record that can be read, its settings, a
    group or its carrier unread, or its viewers not naming the owner, is shown by the entry."""
    viewers = Viewers.named((_PROVIDER,)) if fault is None else fault
    own = chat_own_stamp(viewers, _record(_CONVERSATION))

    assert chat_classified(own, test=_PASSES_ANY, origin_listed_or_asked=named) is (
        ChatShown.BY_THE_ENTRY
    )


def test_another_persons_chat_whose_stamp_is_not_formed_is_shown_only_where_named() -> None:
    """§7:2: a chat that is not the owner's own is shown by the entry only as an origin, a
    list's place or an asked place."""
    own = NotFormed(holder=_OTHER, unread=frozenset({Unread.VIEWERS}))

    assert chat_classified(own, test=_PASSES_ANY, origin_listed_or_asked=True) is (
        ChatShown.BY_THE_ENTRY
    )
    assert chat_classified(own, test=_PASSES_ANY, origin_listed_or_asked=False) is (
        ChatShown.NOT_SHOWN
    )


# --- ADR-0459 §2:2: nothing in src reads them ---------------------------------------------------

_MODULE: Final = "ai_assistant.orchestration.chat_stamp"
#: The two functions ADR-0459 §2:2 has nothing in ``src`` read.
_FUNCTIONS: Final = frozenset({"chat_own_stamp", "chat_classified"})
#: The modules in ``src`` that read them. None at PT-b1; PT-b2 names its readers here
#: (ADR-0459 §2:3).
_READERS: Final[frozenset[str]] = frozenset()


def _imports(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(one.name for one in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module)
            names.update(f"{node.module}.{one.name}" for one in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.update(one.name for one in node.names)
    return names


def _referred(tree: ast.Module) -> set[str]:
    """Every name the code refers to, as a name, an attribute or an imported name, an alias
    and the name it aliases both, and every text constant it holds."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            names.add(node.value)
        elif isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.ImportFrom | ast.Import):
            for one in node.names:
                names.add(one.name)
                if one.asname is not None:
                    names.add(one.asname)
    return names


def test_nothing_in_src_reads_a_chats_stamp_or_its_classification() -> None:
    """ADR-0459 §2:2: no module of the package but the stamp's own imports it, absolutely,
    relatively or under an alias, or refers to it or to either function by name, as a name,
    an attribute, an imported name or a text constant (a ``getattr`` by a literal among
    them); PT-b2 names its readers in ``_READERS`` (§2:3), and this fails on any other.

    What this cannot see: a name built at run time, such as a text joined from pieces."""
    package = Path(ai_assistant.__file__).parent
    leaf = _MODULE.rpartition(".")[2]
    for path in sorted(package.rglob("*.py")):
        module = ".".join(path.relative_to(package.parent).with_suffix("").parts)
        if module == _MODULE or module in _READERS:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported = {one for one in _imports(tree) if one.startswith(_MODULE) or one == leaf}
        assert not imported, module
        referred = _referred(tree)
        assert not ((_FUNCTIONS | {_MODULE, leaf}) & referred), module
