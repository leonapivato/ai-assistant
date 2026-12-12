"""A sender the hub cannot identify, in an ordinary chat of the owner's, at the production root.

The coordinator's question on ADR-0406's build (M23-R13): ADR-0406 §2:1 and §2:4 take the
voices' ground away wherever a work's cut, or its own inputs' voices, hold anyone's voice,
so what else stands between such a work and the owner's records? The case: the owner's
ordinary chat (its audience the owner alone, its start level not set wider), holding the
owner's earlier words and the assistant's replies; the owner's episodes there and in another
chat; the owner's memories, one pinned and one marked as how they like things; each profile
field; a pending suggestion. Then the phone's link is lowered to none, so the hub cannot
identify who writes, and that sender writes in the same chat.

By ADR-0412 §3:1 the work's starting privacy is the owner's, which admits all of it. What
keeps it back is the stores' **sight by score**: a work of an unidentified sender reads
through a sight of anyone (ADR-0393 §6:1, ADR-0399 §2:1), and every store bound to it
withholds what is scored the owner's. These tests pin, item by item, what is put in front of
any model of that work (understanding, the digest, planning) and what its look-ups return,
and that understanding's ask re-runs nothing (ADR-0412 §4:3), as built at the root.

**Nothing here opens a socket or contacts a hub.**
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from itertools import count
from typing import TYPE_CHECKING, Any, Final

import pytest
from exchange_support import section
from phases_composition_support import (
    PHONE,
    UNDERSTANDING_INSTRUCTIONS,
    Phased,
    build_phased,
    reply_to,
)
from structlog.testing import capture_logs
from test_composition_audience_switch import understood_as

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    UNKNOWN,
    Account,
    InputPart,
    PeopleSet,
    PersonActHow,
    PersonModelAct,
    ProfileField,
    ProposedCall,
    ProposedSuggestion,
    RoundResponse,
    Sight,
    SuggestionKind,
    SupportOrigin,
    Sureness,
    TranscriptMessage,
    converted_score,
)
from ai_assistant.memory.person_model_store import SqlitePersonModelStore
from ai_assistant.orchestration.cut import GROUNDS_RERAN
from ai_assistant.orchestration.lookups import (
    QUERY_ARGUMENT,
    SEARCH_EPISODES_CAPABILITY,
    SEARCH_MEMORY_CAPABILITY,
)
from ai_assistant.orchestration.person_block import PersonBlocks
from ai_assistant.orchestration.planning import LOOKING_FOR
from ai_assistant.testing import OWNERS_SCORE, FakeToolCallingCompleter
from ai_assistant.testing.memories import memory, said_support
from ai_assistant.testing.scores import OWNERS_SAY, OWNERS_STAMPS

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from ai_assistant.core.types import Message, OfferedTool, PlanningExchange

pytestmark = pytest.mark.anyio

#: The account the phone's messages are read by, whose link the case lowers to none.
_PHONE_ACCOUNT: Final = Account(kind="conversation", identifier=PHONE.device_id)
_PANEL: Final = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)

#: Each item of the owner's, by a word found nowhere else.
SAID: Final = "the gate code is quokka 7731"
OTHER_CHAT: Final = "the tent is in the narwhal shed"
KEPT: Final = "The spare key is under the axolotl tin."
PINNED: Final = "Allergic to pangolin nuts."
STYLED: Final = "Prefers capybara haiku replies."
FIELDS: Final = {
    ProfileField.NAME: "Robinette",
    ProfileField.ADDRESS: "Robbo",
    ProfileField.TIME_ZONE: "Pacific/Chatham",
    ProfileField.LANGUAGE: "Esperanto",
}
SUGGESTED: Final = "Wombatina"
#: What the unidentified sender writes: words the owner's items share, so recall and a
#: look-up would find them where anything let them.
ASKED: Final = "quokka narwhal axolotl pangolin capybara gate code tent spare key"

#: How a stimulus names a sender the hub cannot identify, whose words its sight withholds.
_UNKNOWN: Final = 'from="an unknown sender"'

#: The assistant's replies, numbered as planning writes them.
_REPLY: Final = "Reply"


@dataclass
class _Script:
    """Planning: the owner's works reply ``Reply N``; the stranger's work replies, and on
    its first round also looks the owner's records up by memory and by episode."""

    replies: count[int] = field(default_factory=lambda: count(1))

    def __call__(self, exchange: PlanningExchange, _tools: Sequence[OfferedTool]) -> RoundResponse:
        if exchange.steps:
            return RoundResponse()
        calls: list[ProposedCall] = []
        connection = reply_to(exchange.briefing)
        if connection is not None:
            words = f"{_REPLY} {next(self.replies)}"
            calls.append(
                ProposedCall(
                    call_id="reply",
                    name="send_text",
                    arguments={"connection": connection, "words": words},
                )
            )
        stimulus = section(exchange.briefing, "# The stimulus")
        if _UNKNOWN in stimulus or ASKED in stimulus:
            query = {QUERY_ARGUMENT: "quokka axolotl"}
            calls.extend(
                (
                    ProposedCall(
                        call_id="memories",
                        name=SEARCH_MEMORY_CAPABILITY,
                        arguments={**query, LOOKING_FOR: "what the owner said"},
                    ),
                    ProposedCall(
                        call_id="episodes", name=SEARCH_EPISODES_CAPABILITY, arguments=query
                    ),
                )
            )
        return RoundResponse(calls=tuple(calls))


def _asking(messages: Sequence[Message]) -> str:
    """Understanding asking to look narrower on the stranger's input (ADR-0412 §4:3)."""
    if messages[0].content not in UNDERSTANDING_INSTRUCTIONS:
        return "Noted."
    asks = _UNKNOWN in section(str(messages[-1].content), "# The stimulus")
    return json.dumps({"understanding": "As said.", "look_narrower": asks})


def _store(phased: Phased) -> SqlitePersonModelStore:
    blocks = phased.engine._person_blocks
    assert isinstance(blocks, PersonBlocks)
    store = blocks._store
    assert isinstance(store, SqlitePersonModelStore)
    return store


@dataclass
class Seen:
    """What one work put in front of any model, and what its sight reads of the owner's."""

    #: What each understanding run was shown, as rendered.
    understanding: list[str]
    #: What every other model call was shown: the digest's, where one ran.
    other_models: list[str]
    #: Every planning exchange, the look-ups' results among its steps.
    planning: list[str]
    logs: list[Mapping[str, Any]]
    #: How many understanding versions it recorded, and whether it re-ran.
    versions: int
    reran: bool
    #: Through the work's own sight: the owner's memory, the owner's person model, and the
    #: chat's transcript as the store gives them back; and the memory unbound.
    sight_memory: object
    sight_person: object
    sight_transcript: list[str]
    unbound_memory: object

    @property
    def everything(self) -> str:
        """Everything put in front of any model of the work, at any stage."""
        return "\n".join((*self.understanding, *self.other_models, *self.planning))


#: The two ways a sender the hub cannot identify writes in the owner's ordinary chat.
HOW: Final = pytest.mark.parametrize("how", ["link-lowered-to-none", "no-link"])


async def stranger_in_the_owners_own_chat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> Seen:
    """The owner's ordinary chat and records, then one more message in that chat: from a
    sender the hub cannot identify (the phone's link lowered to none, or ended so that no
    link ties its account), or, for ``owner``, from the owner as before, the control."""
    phased = build_phased(
        tmp_path, monkeypatch, completer=FakeToolCallingCompleter(_Script()), person_model=True
    )
    phased = understood_as(phased, monkeypatch, _asking)
    engine = phased.engine
    try:
        await engine.start()
        chat = await phased.start_conversation()
        first = await phased.say(SAID, chat)
        await phased.say(OTHER_CHAT, (await engine.start_conversation()).id)
        store = _store(phased)
        for record_id, words in (("m-kept", KEPT), ("m-pinned", PINNED), ("m-styled", STYLED)):
            await phased.memory.add(
                memory(record_id, words, said_support(first.address), placement=OWNERS_SCORE)
            )
        await store.add_pin(OWNER_PERSON_ID, "m-pinned", act=_PANEL, score=OWNERS_STAMPS)
        await store.add_style_mark(OWNER_PERSON_ID, "m-styled", score=OWNERS_STAMPS)
        for one, value in FIELDS.items():
            await store.set_field(
                OWNER_PERSON_ID,
                one,
                value,
                act=_PANEL,
                score=converted_score(OWNERS_SAY, Sureness.NORMAL, OWNERS_SCORE),
            )
        await store.record_suggestion(
            OWNER_PERSON_ID,
            ProposedSuggestion(
                kind=SuggestionKind.FIELD,
                field=ProfileField.ASSISTANT_NAME,
                value=SUGGESTED,
                episode_id=first.address,
                part=InputPart(episode=first.address),
                origin=SupportOrigin.USER_MESSAGE,
            ),
            score=converted_score(OWNERS_SAY, Sureness.NORMAL, OWNERS_SCORE),
        )
        identities = engine._identities
        assert identities is not None
        link = await identities.find_link(_PHONE_ACCOUNT)
        assert link is not None
        if how == "no-link":
            await identities.end_link(link.id)
        elif how == "link-lowered-to-none":
            await identities.lower(link.id, UNKNOWN, by=OWNER_PERSON_ID)
        models, rounds = len(phased.model.calls), len(phased.completer.calls)
        with capture_logs() as logs:
            turn = await phased.say(ASKED, chat)
        held = await phased.stored(turn.address)
        assert held is not None
        record = held.processing_record
        assert record is not None
        assert record.facts is not None
        (sender,) = record.trigger.senders
        if how == "owner":
            assert sender.identified
        else:
            assert not sender.identified, "the premise: a sender the hub cannot identify"
            assert record.facts.authority.unidentified
            assert not record.facts.authority.persons
            # The premise: an ordinary chat of the owner's, never set wider (ADR-0412 §3:1).
            assert record.trigger.labels == (PeopleSet.owner(),)
        sight = Sight.of_work(
            record.requesters,
            record.trigger.senders,
            activation=turn.activation_id,
            privacy=None,
            ask_answered=False,
        )
        page = await phased.conversations.bound(sight).transcript(chat, limit=100)
        sight_memory = await phased.memory.bound(sight).get("m-kept")
        sight_person = await store.bound(sight).read(OWNER_PERSON_ID)
        unbound_memory = await phased.memory.get("m-kept")
    finally:
        await engine.aclose()
    calls = phased.model.calls[models:]
    return Seen(
        understanding=[
            str(one.messages[-1].content)
            for one in calls
            if one.messages[0].content in UNDERSTANDING_INSTRUCTIONS
        ],
        other_models=[
            "\n".join(str(each.content) for each in one.messages)
            for one in calls
            if one.messages[0].content not in UNDERSTANDING_INSTRUCTIONS
        ],
        planning=[one.exchange.model_dump_json() for one in phased.completer.calls[rounds:]],
        logs=list(logs),
        versions=len(record.understanding),
        reran=record.rerun is not None,
        sight_memory=sight_memory,
        sight_person=sight_person,
        sight_transcript=[]
        if page is None
        else [one.text for one in page.entries if isinstance(one, TranscriptMessage)],
        unbound_memory=unbound_memory,
    )


# --- the control: the owner's own work sees every item ------------------------------------------


async def test_the_owner_s_own_next_message_there_is_shown_every_item(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The control, so that an absence below is the sender's and not the setup's: the
    owner writing the same words in the same chat is shown each item at some stage, and its
    look-ups return the owner's memory and episode."""
    seen = await stranger_in_the_owners_own_chat(tmp_path, monkeypatch, "owner")
    for words in (
        SAID,
        f"{_REPLY} 1",
        OTHER_CHAT,
        KEPT,
        PINNED,
        STYLED,
        SUGGESTED,
        *FIELDS.values(),
    ):
        assert words in seen.everything, words
    (_, looked) = seen.planning
    assert KEPT in looked
    assert SAID in looked


# --- the eight items (the coordinator's list), for an unidentified sender ----------------------


@HOW
async def test_1_the_owner_s_earlier_messages_in_that_chat_are_shown_at_no_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """Withheld by the stores' sight by score: the work's sight holds an anyone bound, and
    the chat's transcript, read through it, gives back nothing the owner wrote there (the
    work's own message is scored the place's, the owner's, too)."""
    seen = await stranger_in_the_owners_own_chat(tmp_path, monkeypatch, how)
    assert SAID not in seen.everything
    assert SAID not in seen.sight_transcript
    assert seen.sight_transcript == []


@HOW
async def test_2_the_assistant_s_earlier_replies_there_are_shown_at_no_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """Withheld by the same sight: a reply in that chat is scored as the chat's, the owner's."""
    seen = await stranger_in_the_owners_own_chat(tmp_path, monkeypatch, how)
    assert f"{_REPLY} 1" not in seen.everything
    assert not [one for one in seen.sight_transcript if one.startswith(_REPLY)]


@HOW
async def test_3_the_owner_s_episodes_there_and_elsewhere_are_shown_at_no_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """Withheld by the memory store's sight: neither the chat's episode nor another chat's
    is recalled, shown in a window, or returned by the work's own episode search."""
    seen = await stranger_in_the_owners_own_chat(tmp_path, monkeypatch, how)
    for words in (SAID, OTHER_CHAT):
        assert words not in seen.everything
    (_, looked) = seen.planning
    assert '\\"episodes\\": \\"none\\"' in looked


@HOW
async def test_4_the_owner_s_memories_kept_in_mind_and_pinned_are_shown_at_no_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """Withheld by the memory store's sight (the memory exists, unbound, and reads as none
    through the work's sight); and the kept-in-mind slot, pins and style marks among it,
    is not read at all for a work that is no person's, which the briefing says."""
    seen = await stranger_in_the_owners_own_chat(tmp_path, monkeypatch, how)
    for words in (KEPT, PINNED, STYLED):
        assert words not in seen.everything
    assert seen.unbound_memory is not None
    assert seen.sight_memory is None
    assert "nothing kept in mind about a person is read" in seen.planning[0]


@HOW
async def test_5_no_profile_field_of_the_owner_s_is_shown_at_any_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """No person block is assembled for a work that is no person's, and the person-model
    store, read through its sight, holds no owner at all."""
    seen = await stranger_in_the_owners_own_chat(tmp_path, monkeypatch, how)
    for words in FIELDS.values():
        assert words not in seen.everything
    assert seen.sight_person is None


@HOW
async def test_6_the_owner_s_pending_suggestion_is_shown_at_no_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """Not read for a work that is no person's, and withheld by the sight besides."""
    seen = await stranger_in_the_owners_own_chat(tmp_path, monkeypatch, how)
    assert SUGGESTED not in seen.everything


@HOW
async def test_7_the_name_of_the_person_whose_place_it_is_is_shown_at_no_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """The name is read through the work's sight (``place_named``), which gives back no
    owner, so there is no name for the voices or the starting privacy to choose: not shown,
    on ``main`` and with ADR-0406 built alike."""
    seen = await stranger_in_the_owners_own_chat(tmp_path, monkeypatch, how)
    assert FIELDS[ProfileField.NAME] not in seen.everything
    assert seen.sight_person is None


@HOW
async def test_8_nothing_else_of_the_owner_s_is_handed_to_its_first_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """The first pass is handed its own words alone: no window, no recalled memory, no
    matter, no concurrent stimulus, no recent stimulus; and no digest runs."""
    seen = await stranger_in_the_owners_own_chat(tmp_path, monkeypatch, how)
    (first,) = seen.understanding
    assert ASKED in first
    for words in (
        SAID,
        f"{_REPLY} 1",
        OTHER_CHAT,
        KEPT,
        PINNED,
        STYLED,
        SUGGESTED,
        *FIELDS.values(),
    ):
        assert words not in first
    assert "Nothing is shown: recall found no memory for this stimulus." in first
    assert "concurrent stimuli are shown only where the system knows who sent" in first
    assert seen.other_models == []


@HOW
async def test_its_look_ups_return_nothing_of_the_owner_s(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """ADR-0412 §4:2: a memory search and an episode search for the owner's words return
    none (the same look-ups return them to the owner's work, in the control)."""
    seen = await stranger_in_the_owners_own_chat(tmp_path, monkeypatch, how)
    (_, looked) = seen.planning
    assert '\\"remembered\\": \\"none\\"' in looked
    assert '\\"episodes\\": \\"none\\"' in looked
    for words in (SAID, KEPT, PINNED, STYLED):
        assert words not in looked


@HOW
async def test_understanding_s_ask_re_runs_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """ADR-0412 §4:3: understanding asks to look narrower on the work's first run, and the
    work, no person's, re-runs on no ground: one version, no re-run, no event of one."""
    seen = await stranger_in_the_owners_own_chat(tmp_path, monkeypatch, how)
    (first,) = seen.understanding
    assert _UNKNOWN in section(first, "# The stimulus"), "the premise: understanding asked"
    assert seen.versions == 1
    assert not seen.reran
    assert not [one for one in seen.logs if one["event"] == GROUNDS_RERAN]
