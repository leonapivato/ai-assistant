"""Rounds over the stage and its canonical fakes, as the say check's tests built them.

The helpers ``test_authorizer_say_check`` held, kept for the tests that read them once the
counting arm and its tests left with lane Q2c (ADR-0418 §10:3, ADR-0441 §8:1): the tables a
hub here starts with, a stage over fakes, and rounds of calls and messages. What a round
once handed the built check, whom it ran for (``check_for``) and what the worked-out check
read (``say_check``), is handed now as the requesters and the score ADR-0418 §6's check
reads (ADR-0441 §4:1): :func:`_read` gives them for each work §2's table of ADR-0397 names,
and :func:`_calls` and :func:`_messages` take either keyword, the second's where both are
given, as the deciding check read it.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any, Final

from sight_support import SIGHT, holder
from test_authorizer import _AT, _call, _episode, _Ids, _now, _round, _tool
from test_authorizer_send_check import _Allowing, _email_values, _sends
from voices_support import NO_VOICES, handed, owners, unknowns, voiced

from ai_assistant.core.types import (
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    CallKind,
    KindTable,
    LevelField,
    PeopleSet,
    PlanningRound,
    ProposedCall,
    Say,
    StartingTable,
    Sureness,
    Viewers,
    reach_score,
)
from ai_assistant.orchestration.approvals import REQUEST_APPROVAL
from ai_assistant.orchestration.authorizer import (
    AuthorizingStage,
    RoundAuthorization,
    RoundMessage,
    RoundToAuthorize,
    WorkingRecord,
)
from ai_assistant.orchestration.message_tools import TEXT_CALL
from ai_assistant.orchestration.say_check import SayCheckMode, WouldCarry
from ai_assistant.permissions.starting_tables import starting_tables
from ai_assistant.testing import (
    FakeAuditTrail,
    FakeEgressBinder,
    FakeMemoryStore,
    FakePermissionTableStore,
    FakePlanStore,
    FakeStoryStore,
    FakeToolRegistry,
)
from ai_assistant.testing.scores import OWNERS_SAY
from ai_assistant.tools.send_email import EMAIL

if TYPE_CHECKING:
    from ai_assistant.core.types import Speaker

_CHAT: Final = "conversation:c1"
_LINE: Final = "telegram:conn-1:424242"
_APPROVALS: Final = "approvals:approvals"
_SCHEDULE: Final = "task_scheduler:schedule"
_WORDS: Final = "On my way."

#: A look-up, its one kind's table anyone, as every look-up's starts (ADR-0418 §3's table).
_LOOKUP: Final = _tool("lookup", kinds=("any",))
#: A booking whose kind has no rows: only a row the owner adds lets anyone make it.
_BOOK: Final = _tool("book", kinds=("any",))
_BOOK_KIND: Final = CallKind(capability="book", name="any")

#: The tables a hub here starts with: the look-up's anyone, the booking's none, and the
#: email's and ``text``'s as the starting values give them.
_STARTING: Final = (
    StartingTable(
        kind=CallKind(capability="lookup", name="any"),
        default_threshold=Sureness.WEAK,
        unknown_may=True,
        audience=Viewers.no_one(),
    ),
    StartingTable(
        kind=_BOOK_KIND, default_threshold=None, unknown_may=False, audience=Viewers.no_one()
    ),
    *starting_tables((EMAIL, TEXT_CALL)),
)


async def _started() -> tuple[KindTable, ...]:
    store = FakePermissionTableStore(now=_now)
    await store.write_starting_tables(_STARTING)
    return await store.tables()


#: :data:`_STARTING` as a store holds it.
_STARTING_TABLES: Final = asyncio.run(_started())

#: The owner's work at normal: what the built check ran for as the owner at normal.
_OWNER_AT_NORMAL: Final = owners(Sureness.NORMAL)
#: A work the built check ran for no one: handed no requesters, so the check fails closed.
_NO_ONE: Final[dict[str, Any]] = NO_VOICES
#: A work the built check ran for anyone alone: Unknown its one requester.
_ANYONE: Final = unknowns()
_OWNERS: Final = WouldCarry(persons=(OWNER_PERSON_ID,))
_OWNERS_AUDIENCE: Final = PeopleSet.owner()


def _read(
    say: Say = OWNERS_SAY,
    level: LevelField = Sureness.NORMAL,
    carries: WouldCarry = _OWNERS,
    sureness: Sureness = Sureness.NORMAL,
) -> dict[str, Any]:
    """The requesters and score of a work the deciding check read as these facts did.

    Its requesters whose authority it carried: each person, at the level of its context, a
    person at none read as Unknown; Unknown for an unidentified sender's. Each other person
    its say names is a voice at that level, and its say's stranger Unknown's voice. A work
    carrying no one's authority, which the built check ran for no one, has Unknown as its
    requester from lane Q2c (ADR-0418 §10's note, ADR-0413 §5:6).
    """
    del sureness
    if carries.carries_none:
        return unknowns()
    at = Sureness.NORMAL if level is LOWERS_NOTHING or level is Sureness.STRONG else level
    held: list[tuple[Speaker, Sureness | None]] = []
    requesters: list[Speaker] = []
    for person in carries.persons:
        if at is Sureness.NONE:
            requesters.append(UNKNOWN)
            held.append((UNKNOWN, None))
        else:
            requesters.append(person)
            held.append((person, at))
    if carries.unidentified:
        requesters.append(UNKNOWN)
        held.append((UNKNOWN, None))
    if isinstance(say, Say):
        for person in say.people:
            if person not in carries.persons:
                held.append((person, None) if at is Sureness.NONE else (person, at))
        if say.stranger:
            held.append((UNKNOWN, None))
    voices = [(UNKNOWN, None) if sure is None else (who, sure) for who, sure in held]
    ordered = list(dict.fromkeys(requesters))
    return voiced(*dict.fromkeys(voices), requesters=_ordered(ordered))


def _ordered(requesters: list[Speaker]) -> tuple[Speaker, ...]:
    """The requesters in their one order: persons by identifier, Unknown last."""
    persons = sorted(one for one in requesters if isinstance(one, str))
    return (*persons, *(one for one in requesters if not isinstance(one, str)))


#: §2's table of ADR-0397, row by row, as the round is handed what the check reads.
_OWN_WORDS: Final = _read()
_SEARCHED: Final = _read(level=Sureness.WEAK)
#: A forward in the owner's chat: the owner at normal and Unknown's voice.
_FORWARD: Final = _read(say=Say.owner_with_a_stranger())
_UNIDENTIFIED: Final = _read(
    say=Say.a_stranger(),
    level=Sureness.NONE,
    carries=WouldCarry(unidentified=True),
    sureness=Sureness.NONE,
)
_TASK_WITH_A_STRANGER: Final = _read(say=Say.owner_with_a_stranger())
_NO_AUTHORITY: Final = _read(level=Sureness.NONE, carries=WouldCarry(), sureness=Sureness.NONE)


class _Hub:
    """The stage, with a table store, the owner's email account bound, over fakes."""

    def __init__(self, tables: Any = None, *, identities: Any = None) -> None:
        self.tables: Any = FakePermissionTableStore(now=_now) if tables is None else tables
        binder = FakeEgressBinder()
        binder.register_egress(EMAIL, reference="conn-a", identity="me@example.invalid")
        self.memory = FakeMemoryStore(now=_now)
        self.plans = FakePlanStore()
        self.trail = FakeAuditTrail(now=_now, tables=self.tables)
        self.stage = AuthorizingStage(
            stores=holder(stories=FakeStoryStore(now=_now), memory=self.memory, plans=self.plans),
            registry=FakeToolRegistry((_LOOKUP, _BOOK, EMAIL, REQUEST_APPROVAL)),
            policy=_Allowing(),
            trail=self.trail,
            binder=binder,
            tables=self.tables,
            identities=identities,
            now=_now,
            new_decision_id=_Ids("decision"),
            new_effect_id=_Ids("effect"),
            say_check=SayCheckMode.COUNT,
        )

    async def authorize(self, given: RoundToAuthorize) -> RoundAuthorization:
        await self.tables.write_starting_tables(_STARTING)
        episode = _episode()
        if await self.memory.get(episode.id) is None:
            await self.memory.add(episode)
        return await self.stage.authorize(given, sight=SIGHT)


async def _own_row(tables: FakePermissionTableStore, kind: CallKind, at: Sureness) -> None:
    """The owner's own row on ``kind``, at ``at``."""
    await tables.write_starting_tables(_STARTING)
    await tables.add_row(kind, OWNER_PERSON_ID, by=OWNER_PERSON_ID)
    await tables.set_threshold(kind, OWNER_PERSON_ID, at, by=OWNER_PERSON_ID)


def _messages(
    *,
    place: str,
    input_place: str = _CHAT,
    own: bool = True,
    text: bool = True,
    audience: PeopleSet = _OWNERS_AUDIENCE,
    **facts: Any,
) -> RoundToAuthorize:
    """A ``send_text`` into ``place`` and the round's own message into it too, the work's
    input from ``input_place``, the place's audience ``audience``."""
    call = ProposedCall(call_id="t1", name="send_text", arguments={"words": _WORDS})
    return _sends(
        RoundToAuthorize(
            activation_id="act-1",
            round=PlanningRound(
                id="round:1",
                recorded_at=_AT,
                calls=(call,) if text else (),
                score=reach_score(None),
            ),
            working=WorkingRecord(),
            input_place=input_place,
            input_places=(input_place,),
            shown_places=(place,),
            message=RoundMessage(_WORDS, place, audience=audience) if own else None,
            call_messages=(RoundMessage(_WORDS, place, "t1", audience=audience),) if text else (),
        ),
        **handed(facts),
    )


def _calls(*names: str, **facts: Any) -> RoundToAuthorize:
    arguments = {"lookup": {"q": "trains to Lyon"}, "book": {"q": "a table"}}
    proposed = [
        _call(f"c{n}", name, **(_email_values() if name == "send_email" else arguments[name]))
        for n, name in enumerate(names, 1)
    ]
    return _sends(_round(*proposed), **handed(facts))
