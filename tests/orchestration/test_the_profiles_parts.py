"""A profile's parts, read through the sight and tested at a work's start, through the engine.

ADR-0454 (lane PI-b2, ADR-0449 §2:3) with ADR-0453 §3:4: each part of the owner's profile is
put in front of a work at its start only where ADR-0420 §10:4's test passes for every stamp of
its score, against the work's start, its starting privacy, its requesters and their trust
marks, and passes so without the requesters' live stamps too (§2:2; ADR-0453 §3:4), whatever
the mode (§2:5); every reader of the chosen profile takes it (§3:1); its verdict is held on the
one block and lifted once understanding's ask answers (§3:2); a part it leaves out is said
nothing of (§4:1); and a part the work's sight does not hold is read as never written (§2:1,
§4:2). Each case names the row of ADR-0454 §7 (or ADR-0453 §9's R11) it pins.

**The fixture takes production's shape** (ADR-0454 §10's harness notes): the identity store
links the owner's devices, the common providers' group has a member, the line's carrier is
linked to the line's connection and is a member of that group (ADR-0420 §14's step 5), the
person-model store withholds, and the engine is built in the composition root's modes, the
cut's and the check's both deciding, save the one case that pins the counting mode. A default
chat's starting viewers are then the owner and the group's members, so a part at the owner
alone is told from one at the owner and the providers.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from identity_support import owners_identities
from phases_support import (
    chat_turn,
    open_conversation,
    phases_harness,
    replies,
    replying,
    said,
    until,
    written,
)
from structlog.testing import capture_logs
from tables_support import started_tables
from task_support import AT as TASK_AT
from task_support import activation as task_activation
from task_support import seams, spawn_effect
from test_engine import AT
from test_phases_approvals import _ask, _frozen, _held, _Planner, _Policy, _tap, _until_requests
from test_phases_approvals import _harness as _approvals_harness
from test_phases_task_scheduler import _until_scheduled
from understanding_support import OWNERS_SIGHT, STATED_PROPOSAL, recall_stage, understanding_stage

from ai_assistant.core.errors import IdentityStoreError
from ai_assistant.core.types import (
    COMMON_PROVIDERS_GROUP_ID,
    LOWERS_NOTHING,
    OWNER_PERSON_ID,
    UNKNOWN,
    ChannelIdentity,
    ChannelInput,
    DueNow,
    LinkAct,
    LinkActHow,
    MessageAuthor,
    NewConversation,
    PeopleSet,
    PersonActHow,
    PersonModelAct,
    Placement,
    ProfileField,
    RecordedMessageScore,
    RoundResponse,
    Score,
    SightMode,
    Stamp,
    Sureness,
    TaskSpawn,
    TextChannelPayload,
    Viewers,
    WholeTextReply,
    converted_score,
    privacy_of,
    viewers_cover,
)
from ai_assistant.orchestration import engine as engine_module
from ai_assistant.orchestration import phase_path as phase_path_module
from ai_assistant.orchestration.activation_state import ActivationState, admit_channel
from ai_assistant.orchestration.approvals import THE_APPROVALS
from ai_assistant.orchestration.authorizer import AuthorizingStage
from ai_assistant.orchestration.channel_kinds import SenderReads, place_of
from ai_assistant.orchestration.cut import CutMode
from ai_assistant.orchestration.disclosure import UnboundedAudienceSupply
from ai_assistant.orchestration.person_block import (
    PersonBlock,
    PersonBlocks,
    StartTest,
    chosen_profile,
    start_test,
)
from ai_assistant.orchestration.phase_path import place_named
from ai_assistant.orchestration.place_acts import connection_account
from ai_assistant.orchestration.say_check import SayCheckMode
from ai_assistant.orchestration.send_check import SendCheckMode
from ai_assistant.orchestration.start_check import score_changes_nothing_at_start
from ai_assistant.orchestration.work_facts import ReadSender
from ai_assistant.testing import (
    OWNERS_SCORE,
    FakeIdentityStore,
    FakeMemoryStore,
    FakeModelProvider,
    FakePersonModelStore,
    FakePlaceSettingsStore,
    FakeToolCallingCompleter,
)
from ai_assistant.testing.memories import memory
from ai_assistant.testing.parties import OWNERS_FACTS
from ai_assistant.testing.scores import OWNERS_SAY
from ai_assistant.testing.tool_calling import DEFAULT_ROUND_TEXT

if TYPE_CHECKING:
    from collections.abc import Callable, MutableMapping, Sequence

    from test_engine import Harness

    from ai_assistant.core.types import OfferedTool, PlanningExchange, Sight
    from ai_assistant.orchestration.cut import ChosenBy
    from ai_assistant.orchestration.disclosure import TurnSupply

pytestmark = pytest.mark.anyio

PANEL: Final = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)
#: The line's connection, whose carrier production links and puts in the providers' group.
LINE_PLACE: Final = "telegram:poc-line"
#: Another person, whom a place's starting viewers may name by the owner's command.
OTHER: Final = "person:someone-else"
#: Understanding's first run asking to look narrower (ADR-0412 §4:3).
ASKING: Final = json.dumps({"understanding": "A question.", "look_narrower": True})

#: Each value a field is set to, distinct from every other text a stage renders.
NAME: Final = "Robinette"
ADDRESS: Final = "Bobbles"
ASSISTANT: Final = "Halbert"
LANGUAGE: Final = "Esperanto"
ZONE: Final = "Pacific/Chatham"
#: A part at privacy no one, which no sight holds (ADR-0448 §3:1's fault).
HIDDEN: Final = "Quenya"
#: A pinned memory's words.
PINNED: Final = "Eats no meat at all."


def _owners(viewers: Viewers, sureness: Sureness = Sureness.NORMAL) -> Score:
    """A part the owner's command wrote at ``viewers`` (ADR-0420 §9:1), at ``sureness``."""
    return Score.of(Stamp(speaker=OWNER_PERSON_ID, viewers=viewers, sureness=sureness))


ALONE: Final = _owners(Viewers.named((OWNER_PERSON_ID,)))
ANYONES: Final = _owners(Viewers.anyone())


class _Watched(PersonBlocks):
    """The person blocks the composition root builds, noting each assembly's start and block."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.assembled: list[tuple[StartTest | None, PersonBlock | None]] = []

    async def assemble(
        self,
        person_id: str | None,
        *,
        supply: TurnSupply,
        sight: Sight,
        chosen_by: ChosenBy | None = None,
        start: StartTest | None = None,
    ) -> PersonBlock | None:
        block = await super().assemble(
            person_id, supply=supply, sight=sight, chosen_by=chosen_by, start=start
        )
        self.assembled.append((start, block))
        return block


class _Hub:
    """The hub as production composes it for one person, with the person model wired."""

    def __init__(
        self,
        *,
        mode: CutMode = CutMode.DECIDE,
        decides: bool = True,
        model: FakeModelProvider | None = None,
        identities: FakeIdentityStore | None = None,
        planning: FakeToolCallingCompleter | None = None,
        **knobs: Any,
    ) -> None:
        self.store = FakeMemoryStore(now=lambda: AT)
        self.people = FakePersonModelStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
        self.model = model or _model(STATED_PROPOSAL)
        self.planning = replying() if planning is None else planning
        self.settings = FakePlaceSettingsStore()
        self.identities = owners_identities() if identities is None else identities
        self.blocks = _Watched(store=self.people, memory=self.store)
        self.harness: Harness = phases_harness(
            self.planning,
            memory=self.store,
            understanding=understanding_stage(model=self.model),
            recall=recall_stage(self.store),
            place_settings=self.settings,
            identities=self.identities,
            cut_mode=mode,
            person_blocks=self.blocks,
            phases={
                "authorizing": _authorizing(decides=decides and mode is CutMode.DECIDE),
                "tables": started_tables(),
            },
            **knobs,
        )
        deciding = decides and mode is CutMode.DECIDE
        # The premise: the engine reads the phases' modes as the composition root builds them.
        assert self.harness.engine._say_check is (
            SayCheckMode.DECIDE if deciding else SayCheckMode.COUNT
        )
        assert self.harness.engine._records_mark is deciding
        self.provider = ""
        self.carrier = ""
        self.conversation: str | None = None

    async def with_providers(self) -> _Hub:
        """A member in the common providers' group, and the line's carrier linked and one."""
        self.provider, self.carrier = await _providers(self.identities)
        return self

    @property
    def with_the_providers(self) -> Viewers:
        """The owner and the providers, as a command naming the group resolves them."""
        return Viewers.named((OWNER_PERSON_ID, self.provider, self.carrier))

    async def part(self, field: ProfileField, value: str, score: Score) -> _Hub:
        """A part of the owner's profile, written as a command or a fault leaves it."""
        written = await self.people.set_field(OWNER_PERSON_ID, field, value, act=PANEL, score=score)
        assert written.kind.value == "written"
        return self

    async def no_ones_part(self) -> _Hub:
        """The language at privacy no one, as ADR-0448 §3:1's fault leaves it."""
        return await self.part(
            ProfileField.LANGUAGE, HIDDEN, _no_one(self.provider or "entity:a-provider")
        )

    async def pinned(self, words: str, score: Score) -> _Hub:
        """A memory scored ``score``, pinned by the owner on the panel."""
        await self.store.add(memory("m-pinned", words, score=score))
        written = await self.people.add_pin(OWNER_PERSON_ID, "m-pinned", act=PANEL, score=ALONE)
        assert written.kind.value == "written"
        return self

    async def open(self, starting: Viewers | None = None) -> _Hub:
        """The owner's hub chat conversation, at ``starting`` viewers where the owner set them."""
        self.conversation = await open_conversation(self.harness)
        if starting is not None:
            await self.settings.set_starting_viewers(f"conversation:{self.conversation}", starting)
        return self

    async def turn(self, text: str = "what is planned") -> None:
        if self.conversation is None:
            await self.open()
        await chat_turn(self.harness, text, conversation=self.conversation, message_id="m-1")

    def understood(self, call: int = 0) -> str:
        """What understanding's ``call``-th run was shown, as rendered."""
        return str(self.model.calls[call].messages[1].content)

    def briefing(self, call: int = 0) -> str:
        return self.planning.calls[call].exchange.briefing

    def exchange(self, call: int) -> str:
        """Everything planning's ``call``-th round was handed, its news among it."""
        return self.planning.calls[call].exchange.model_dump_json()

    def shown_cover_the_start(self) -> None:
        """Every part every assembly put in front covers that work's starting privacy."""
        assert self.blocks.assembled, "the premise: a block was assembled"
        for start, block in self.blocks.assembled:
            assert start is not None
            assert block is not None
            for one in block.profile.parts:
                assert viewers_cover(privacy_of(one.score), start.start_privacy), one


def _no_one(entity: str) -> Score:
    """A part at privacy no one: no stamp names viewers of no one alone, so two stamps whose
    viewers meet in no one, the owner's and an entity's (ADR-0454 §10's harness note)."""
    hidden = Score.of(
        *ALONE.stamps,
        Stamp(speaker=entity, viewers=Viewers.named((entity,)), sureness=Sureness.NORMAL),
    )
    assert privacy_of(hidden) == Viewers.no_one(), "the premise"
    return hidden


def _authorizing(*, decides: bool = True) -> type[AuthorizingStage]:
    """The phases' authorizer as the composition root builds it where ``decides``: its check of
    everyone in a work's say and its check of a send both deciding (``SAY_CHECK_MODE``,
    ``SEND_CHECK_MODE``), so the engine reads the say check from it and records the mark
    (ADR-0397 §7:6; ADR-0393 §4:4's end, ``mark_recorded``); both counting otherwise."""
    say = SayCheckMode.DECIDE if decides else SayCheckMode.COUNT
    send = SendCheckMode.DECIDE if decides else SendCheckMode.COUNT

    def build(**seams: Any) -> AuthorizingStage:
        return AuthorizingStage(**seams, say_check=say, send_check=send)

    return cast("type[AuthorizingStage]", build)


def _model(*replies: str) -> FakeModelProvider:
    if len(replies) > 1:
        return FakeModelProvider.scripted(*replies)
    return FakeModelProvider(reply=replies[0])


async def _providers(identities: FakeIdentityStore) -> tuple[str, str]:
    """A provider and the line's carrier, both members of the common providers' group, the
    carrier linked to the line's connection: production's order (ADR-0420 §14's step 5)."""
    provider = (await identities.create_entity(by=OWNER_PERSON_ID)).record_id
    carrier = (await identities.create_entity(by=OWNER_PERSON_ID)).record_id
    assert provider is not None
    assert carrier is not None
    await identities.link(
        carrier,
        connection_account(LINE_PLACE),
        act=LinkAct(how=LinkActHow.COMMAND, by=OWNER_PERSON_ID),
    )
    await identities.set_group_members(
        COMMON_PROVIDERS_GROUP_ID, (provider, carrier), by=OWNER_PERSON_ID
    )
    return provider, carrier


async def _every_field_at(hub: _Hub, score: Score) -> _Hub:
    for field, value in (
        (ProfileField.NAME, NAME),
        (ProfileField.ADDRESS, ADDRESS),
        (ProfileField.ASSISTANT_NAME, ASSISTANT),
        (ProfileField.LANGUAGE, LANGUAGE),
        (ProfileField.TIME_ZONE, ZONE),
    ):
        await hub.part(field, value, score)
    return hub


def _says_nothing_of_the_fields(text: str) -> None:
    """§4:1 (ADR-0410 §2:6): no field's value, and no field said to be not set."""
    for value in (NAME, ADDRESS, ASSISTANT, LANGUAGE, ZONE):
        assert value not in text, value
    assert "has not set" not in text
    assert "not set a name for" not in text


#: How a stage renders each field whose part the work's sight does not hold (ADR-0454 §4:2).
NOT_SET: Final = (
    "has not set a name, nor one for the system",
    "has not set how they like to be addressed",
    "has not set the language they write in",
    "has not set a time zone, so every time below is in the system's zone",
)


def _renders_every_field_not_set(text: str) -> None:
    """ADR-0454 §4:2, row Y4: no field's value, and each field said to be not set."""
    for value in (NAME, ADDRESS, ASSISTANT, LANGUAGE, ZONE):
        assert value not in text, value
    for sentence in NOT_SET:
        assert sentence in text, sentence


def _event(logs: list[MutableMapping[str, Any]], name: str) -> list[MutableMapping[str, Any]]:
    return [one for one in logs if one["event"] == name]


# --- Y4 (W1's parts): a default chat with providers -------------------------------------------


async def test_y4_parts_at_the_owner_alone_render_as_not_set_in_a_default_chat_with_providers() -> (
    None
):
    """ADR-0457's row Y4 (W1's parts), ADR-0454 §4:2: in a default chat whose starting viewers
    name the providers, ``main``'s start test left every part at the owner alone out, rendered
    as withheld (said nothing of, row W1). From PI-b3b the store bound to the work's sight, its
    ``covers`` bound the owner and the providers, returns none of them, so the name, the name
    for the system, the address, the language and the time zone each render as not set, in
    understanding and planning, and the start test has nothing to leave out."""
    hub = await _every_field_at(await _Hub().with_providers(), ALONE)

    with capture_logs() as logs:
        await hub.turn()

    (start, block) = hub.blocks.assembled[0]
    assert start is not None
    assert start.start_privacy == hub.with_the_providers, "the premise: a default chat"
    assert block is not None
    assert block.at_start == block.withheld == frozenset()
    assert block.profile.parts == ()
    for shown in (hub.understood(), hub.briefing()):
        _renders_every_field_not_set(shown)
    (assembled,) = _event(logs, "person_block")
    assert assembled["start_left_out_fields"] == 0


async def test_y4_parts_at_the_owner_and_the_providers_are_shown_beside_one_not_set() -> None:
    """Row Y4 beside W1's other side, ADR-0454 §2:2 and §4:2: a part whose viewers name the
    owner and the providers covers the default chat's starting privacy and is shown, the zone
    with it. A part at the owner alone beside them was, on ``main``, left out by the start
    test and said nothing of; from PI-b3b the work's sight does not hold it, so its field
    renders as not set."""
    hub = await _Hub().with_providers()
    wide = _owners(hub.with_the_providers)
    await hub.part(ProfileField.NAME, NAME, wide)
    await hub.part(ProfileField.TIME_ZONE, ZONE, wide)
    await hub.part(ProfileField.ADDRESS, ADDRESS, ALONE)

    await hub.turn()

    for shown in (hub.understood(), hub.briefing()):
        assert NAME in shown
        assert ZONE in shown
        assert ADDRESS not in shown
        assert f"{NAME} has not set how they like to be addressed" in shown
    hub.shown_cover_the_start()


async def test_a_sensitive_chat_shows_every_part_at_the_owner_alone() -> None:
    """§7's rows that move nothing: a chat the owner set to themselves alone starts at the
    owner alone, which every part at the owner alone covers, so each is shown as on ``main``."""
    hub = await _every_field_at(await _Hub().with_providers(), ALONE)
    await hub.open(Viewers.named((OWNER_PERSON_ID,)))

    await hub.turn()

    for shown in (hub.understood(), hub.briefing()):
        for value in (NAME, ADDRESS, LANGUAGE, ZONE):
            assert value in shown, value
    hub.shown_cover_the_start()


async def test_u7_the_covers_bound_leaves_out_in_the_counting_mode_what_it_does_deciding() -> None:
    """ADR-0449's row U7 with ADR-0457's row Y9: the ``covers`` bound decides whatever the mode
    the engine was built in, while the voices' choice counts as built (§2:5). On ``main`` the
    counting build's start test left each part at the owner alone out of a default chat with
    providers, rendered as withheld, five fields counted left out at the start. From PI-b3b
    the store bound to the work's sight returns none of them in the counting build too, so
    each renders as not set (row Y4), the start test counts nothing left out, and the voices,
    counting over every kind (Y9), count nothing left out."""
    hub = await _every_field_at(
        await _Hub(mode=CutMode.COUNT, decides=False).with_providers(), ALONE
    )

    with capture_logs() as logs:
        await hub.turn()

    for shown in (hub.understood(), hub.briefing()):
        _renders_every_field_not_set(shown)
    (assembled,) = _event(logs, "person_block")
    assert (assembled["voices"], assembled["voices_left_out_fields"]) == ("count", 0)
    assert assembled["start_left_out_fields"] == 0


# --- W8: the present privacy ------------------------------------------------------------------


async def _present_privacy(monkeypatch: pytest.MonkeyPatch, *, parts: bool) -> Viewers:
    """The present privacy of an owner's work in a default chat with providers, once it ends,
    the work's state spied as the engine admits it."""
    admitted: list[ActivationState] = []
    real: Callable[..., ActivationState] = admit_channel

    def spy(*args: Any, **kwargs: Any) -> ActivationState:
        state = real(*args, **kwargs)
        admitted.append(state)
        return state

    monkeypatch.setattr(engine_module, "admit_channel", spy)
    hub = await _Hub().with_providers()
    if parts:
        await _every_field_at(hub, ALONE)
    await hub.turn()
    (state,) = admitted
    return state.present_privacy


async def test_w8_a_shown_profile_no_longer_narrows_the_present_privacy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Row W8, §3:3: the block contributes the profile the run is shown, every part of which
    covers the starting privacy, so a profile of parts at the owner alone narrows the work's
    present privacy no more than no profile does; on ``main`` its score narrowed it to the
    owner alone."""
    with_parts = await _present_privacy(monkeypatch, parts=True)
    without = await _present_privacy(monkeypatch, parts=False)

    assert with_parts == without
    assert with_parts != Viewers.named((OWNER_PERSON_ID,))


# --- W3: a place whose starting viewers are anyone or name another person ----------------------


async def test_w3_a_place_at_anyone_shows_the_name_and_renders_narrower_parts_not_set() -> None:
    """Row W3 (ADR-0454 §6, §8: its outcome stays) with §4:2: in a place the owner set to
    anyone the block is shown with the name at anyone. On ``main`` the start test left the
    parts at the owner alone out, rendered as withheld (said nothing of); from PI-b3b the
    store bound to the work's sight, its ``covers`` bound anyone, does not return them, so
    the address and the time zone render as not set. Every part shown covers the start."""
    hub = await _Hub().with_providers()
    await hub.part(ProfileField.NAME, NAME, ANYONES)
    await hub.part(ProfileField.ADDRESS, ADDRESS, ALONE)
    await hub.part(ProfileField.TIME_ZONE, ZONE, ALONE)
    await hub.open(Viewers.anyone())

    await hub.turn()

    for shown in (hub.understood(), hub.briefing()):
        assert NAME in shown
        assert ADDRESS not in shown
        assert ZONE not in shown
        assert f"{NAME} has not set how they like to be addressed" in shown
        assert f"{NAME} has not set a time zone" in shown
    (_, block) = hub.blocks.assembled[0]
    assert block is not None
    assert block.at_start == frozenset(), "left out by the store's sight, not by the test"
    hub.shown_cover_the_start()


async def test_w3p_a_pin_at_two_persons_is_not_shown_in_a_place_naming_them_and_the_providers() -> (
    None
):
    """Row W3p, ended "With PI-b3's `covers` bound on the memory store bound to the work's
    sight" (ADR-0454 §8, §6's note: row B1's kind for a pin): in a place whose starting viewers
    name the owner, another person and the common providers, ``main`` showed a pin whose memory
    names the two persons, kept by the keeping on people sets. From PI-b3b the memory store
    bound to the work's sight does not return that memory, whose viewers do not cover the
    starting privacy, so it is shown neither as a pin nor otherwise; the block is shown, the
    address at the owner alone rendered as not set (ADR-0454 §4:2)."""
    hub = await _Hub().with_providers()
    await hub.part(ProfileField.NAME, NAME, ANYONES)
    await hub.part(ProfileField.ADDRESS, ADDRESS, ALONE)
    two = _owners(Viewers.named((OWNER_PERSON_ID, OTHER)))
    await hub.pinned(PINNED, two)
    await hub.open(Viewers.named((OWNER_PERSON_ID, OTHER, COMMON_PROVIDERS_GROUP_ID)))

    await hub.turn()

    for shown in (hub.understood(), hub.briefing()):
        assert NAME in shown
        assert PINNED not in shown
        assert ADDRESS not in shown
    assert f"{NAME} has pinned nothing for the system to keep in mind" in hub.understood()
    (start, _) = hub.blocks.assembled[0]
    assert start is not None
    assert not viewers_cover(privacy_of(two), start.start_privacy), "the premise of W3p"
    hub.shown_cover_the_start()


# --- ADR-0461's row T3 (in draft): the narrowing in a default chat with providers -----------


@pytest.mark.parametrize(
    "with_providers", [False, True], ids=["owner-and-another", "and-providers"]
)
async def test_row_t3_a_record_naming_the_owner_and_another_and_not_the_providers_is_not_shown(
    *, with_providers: bool
) -> None:
    """ADR-0461's row T3 (in draft), only a narrowing: in the owner's default chat with
    providers, a record whose privacy names the owner and another person and not the
    providers, a pinned memory and a profile part alike, does not cover the work's
    ``covers`` bound, so the stores bound to its sight do not return it and it is shown
    nowhere, the part rendering as not set (ADR-0454 §4:2); the same records naming the
    providers too are shown. On ``main`` the stores bound to the owner's sight returned both
    (its bound by requester sees a record naming the owner), and what the stages then showed
    of them was the start test's and the floor keeping's (ADR-0454's rows W1, W5p)."""
    hub = await _Hub().with_providers()
    named = (OWNER_PERSON_ID, OTHER, *((hub.provider, hub.carrier) if with_providers else ()))
    await hub.part(ProfileField.NAME, NAME, ANYONES)
    await hub.part(ProfileField.ADDRESS, ADDRESS, _owners(Viewers.named(named)))
    # The memory and the owner's pin of it alike at those viewers.
    await hub.store.add(memory("m-pinned", PINNED, score=_owners(Viewers.named(named))))
    pin = await hub.people.add_pin(
        OWNER_PERSON_ID, "m-pinned", act=PANEL, score=_owners(Viewers.named(named))
    )
    assert pin.kind.value == "written"
    await hub.open()

    await hub.turn()

    for shown in (hub.understood(), hub.briefing()):
        assert NAME in shown
        assert (ADDRESS in shown) is with_providers
        assert (PINNED in shown) is with_providers
    if not with_providers:
        assert f"{NAME} has not set how they like to be addressed" in hub.understood()
    # ADR-0461 §3:4: and its reply is sent, in both cases.
    assert hub.conversation is not None
    sent = await written(hub.harness, hub.conversation)
    assert [one.text for one in sent if one.author is MessageAuthor.ASSISTANT] == [
        DEFAULT_ROUND_TEXT
    ]


# --- W4 and §3:2: the verdict lifted at the ask, and not before -------------------------------


async def test_the_verdict_is_lifted_once_the_ask_answers_and_not_before() -> None:
    """Row W4, §3:2: in a place at anyone the first pass is not shown the address at the
    owner alone; understanding asks to look narrower, the work re-runs, and its second pass
    and planning are shown what its sight admits, the address among it, as ``main`` shows."""
    hub = await _Hub(model=_model(ASKING, STATED_PROPOSAL)).with_providers()
    await hub.part(ProfileField.NAME, NAME, ANYONES)
    await hub.part(ProfileField.ADDRESS, ADDRESS, ALONE)
    await hub.open(Viewers.anyone())

    await hub.turn()

    assert len(hub.model.calls) == 2, "the premise: the ask re-ran the work"
    assert NAME in hub.understood(0)
    assert ADDRESS not in hub.understood(0)
    assert ADDRESS in hub.understood(1)
    assert ADDRESS in hub.briefing()


# --- W5: a part at privacy no one -------------------------------------------------------------


async def test_w5_a_part_at_no_one_is_left_out_and_its_siblings_shown_after_the_cut() -> None:
    """Row W5, §2:1, §4:2: the owner's own chat's work's sight does not hold a part at
    privacy no one, so it is left out of every stage, read as never written and so rendered
    as a field not set; its sibling is
    shown to understanding and, after the cut, to planning, where ``main`` kept the whole
    profile back for it."""
    hub = await (await _Hub().with_providers()).no_ones_part()
    await hub.part(ProfileField.NAME, NAME, ALONE)
    await hub.open(Viewers.named((OWNER_PERSON_ID,)))

    await hub.turn()

    for shown in (hub.understood(), hub.briefing()):
        assert NAME in shown
        assert HIDDEN not in shown
    (_, block) = hub.blocks.assembled[0]
    assert block is not None
    # §4:2: left out by the store's sight, not by a filter, so read as never written.
    assert ProfileField.LANGUAGE not in block.withheld
    assert "has not set the language they write in" in hub.understood()


async def test_w5p_a_pin_at_the_owner_alone_is_not_shown_in_a_default_chat() -> None:
    """Row W5p, ended "With PI-b3's `covers` bound on the memory store bound to the work's
    sight" (ADR-0454 §8, §6's note: row B1's kind for a pin): in a default chat with providers,
    with a part at no one beside a name at the owner and the providers, ``main`` showed the
    block after the cut with its pin at the owner alone, kept by the people-set keeping. From
    PI-b3b the memory store bound to the work's sight, its ``covers`` bound the owner and the
    providers, does not return that memory, so the pin is shown to neither understanding nor
    planning; the name is shown and the part at no one renders as not set (row W5, §4:2)."""
    hub = await (await _Hub().with_providers()).no_ones_part()
    await hub.part(ProfileField.NAME, NAME, _owners(hub.with_the_providers))
    await hub.pinned(PINNED, ALONE)

    await hub.turn()

    for shown in (hub.understood(), hub.briefing()):
        assert NAME in shown
        assert PINNED not in shown
        assert HIDDEN not in shown
        assert f"{NAME} has not set the language they write in" in shown
    assert f"{NAME} keeps nothing in mind for the system yet" in hub.briefing()


# --- §3:1: planning's re-read tells no part the start left out as news ------------------------


async def test_y4_the_news_re_read_tells_no_part_the_sight_does_not_hold() -> None:
    """Row Y4 at planning's re-read for news, with §3:1 and §4:2: on ``main`` the re-read took
    the same start, so no round named a part at the owner alone, nor said any field not set.
    From PI-b3b the store bound to the work's sight does not hold those parts, so every
    round's briefing renders each field as not set, and no round's news names one."""
    hub = await _every_field_at(await _Hub().with_providers(), ALONE)

    await hub.turn()

    assert len(hub.planning.calls) >= 2, "the premise: a later round with its news"
    for call in range(len(hub.planning.calls)):
        exchange = hub.planning.calls[call].exchange
        _renders_every_field_not_set(exchange.briefing)
        news = json.dumps([step.model_dump(mode="json") for step in exchange.steps])
        _says_nothing_of_the_fields(news)
    assert "Nothing else has changed since the last round" in hub.exchange(1)


# --- a work that is no person's ---------------------------------------------------------------


async def test_a_work_that_is_no_persons_is_given_no_block_and_nothing_moves() -> None:
    """§7's rows that move nothing: an unidentified sender's work is given no block
    (``persons_work``), so nothing is assembled and no part reaches a stage."""
    hub = await _every_field_at(
        await _Hub(identities=FakeIdentityStore()).with_providers(), ANYONES
    )

    with capture_logs() as logs:
        await hub.turn()

    assert [block for _, block in hub.blocks.assembled] == [None]
    assert not _event(logs, "person_block")
    _says_nothing_of_the_fields(hub.understood())


# --- a task's firing and an approve's work ----------------------------------------------------


def _task(score: Score) -> TaskSpawn:
    return TaskSpawn(
        id="task:parts",
        requesters=(OWNER_PERSON_ID,),
        setting_connection=None,
        when=DueNow(),
        instruction="check the listings",
        set_in=ChannelIdentity(channel_type="conversation", instance_id="c-1"),
        set_at=TASK_AT,
        score=score,
    )


@pytest.mark.parametrize("row", ["w3", "w5"])
async def test_a_tasks_firing_is_shown_the_parts_that_cover_its_start(row: str) -> None:
    """Rows W3 and W5 for a task's firing, a person's work, under production's modes.

    The task is the owner's, so its work has a sender from the check's switch (ADR-0398 §5:1,
    ``has_a_sender``). W3: a task set in a place at anyone starts at anyone, so its keeping
    holds it to that floor from its first pass, where ``main`` kept the whole profile back for
    the address at the owner alone; it is shown the name at anyone and not the address. W5: a
    task at the owner alone starts where the owner's own chats do, so nothing is kept back
    before the cut, where ``main`` showed the whole profile, the part at no one among it, and
    kept it back after the cut; from PI-b2 the work's sight never holds the part at no one,
    and its sibling is shown (§2:1). Every part shown covers the starting privacy."""
    hub = await _Hub(task_scheduler=seams()).with_providers()
    if row == "w3":
        await hub.part(ProfileField.NAME, NAME, ANYONES)
        await hub.part(ProfileField.ADDRESS, ADDRESS, ALONE)
        placement = Placement()
    else:
        await hub.no_ones_part()
        await hub.part(ProfileField.NAME, NAME, ALONE)
        placement = OWNERS_SCORE
    spawned = await hub.harness.plans.write_scheduled_task(
        _task(converted_score(OWNERS_SAY, LOWERS_NOTHING, placement)),
        spawn_effect(task_activation()),
        match=None,
        replace_any=True,
        chain_limit=10,
        pending_limit=50,
    )
    assert spawned.task is not None
    await hub.harness.engine.start()
    try:
        await _until_scheduled(hub.harness, 1)
    finally:
        await hub.harness.engine.aclose()

    briefing = hub.briefing()
    assert NAME in briefing
    assert ADDRESS not in briefing
    assert HIDDEN not in briefing
    hub.shown_cover_the_start()


@pytest.mark.parametrize("row", ["w3", "w5"])
async def test_an_approves_work_is_shown_the_parts_that_cover_its_requests_privacy(
    row: str,
) -> None:
    """Rows W3 and W5 for an approve's work, a person's work held to its floor from its first
    pass. W3: the owner asks in a place set to anyone, so the request, and the approve's work
    it starts, are at anyone, and that work is shown the name at anyone and not the address
    at the owner alone. W5: the owner asks in their own chat with a part at no one in the
    profile, and the approve's work is shown its sibling and not that part. ``main`` kept the
    whole profile back in both. Every part shown covers the work's starting privacy."""
    approvals: list[PlanningExchange] = []

    async def person(exchange: PlanningExchange) -> RoundResponse:
        return RoundResponse(calls=(_ask(),)) if not exchange.steps else RoundResponse()

    async def approval(exchange: PlanningExchange) -> RoundResponse:
        approvals.append(exchange)
        return RoundResponse()

    memory_store = FakeMemoryStore(now=lambda: AT)
    people = FakePersonModelStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
    blocks = _Watched(store=people, memory=memory_store)
    identities = owners_identities()
    provider, _ = await _providers(identities)
    settings = FakePlaceSettingsStore()
    if row == "w3":
        place = Viewers.anyone()
        # The approvals, a connection the asking work reaches, set wide too, so nothing the
        # asking work is shown narrows its mark below the place's.
        await settings.set_starting_viewers(place_of(THE_APPROVALS), place)
        parts = ((ProfileField.NAME, NAME, ANYONES), (ProfileField.ADDRESS, ADDRESS, ALONE))
    else:
        place = Viewers.named((OWNER_PERSON_ID,))
        parts = (
            (ProfileField.NAME, NAME, ALONE),
            (ProfileField.LANGUAGE, HIDDEN, _no_one(provider)),
        )
    for field, value, score in parts:
        await people.set_field(OWNER_PERSON_ID, field, value, act=PANEL, score=score)
    harness = _approvals_harness(
        _Planner(person, approval),
        memory=memory_store,
        person_blocks=blocks,
        identities=identities,
        place_settings=settings,
        understanding=understanding_stage(),
        recall=recall_stage(memory_store),
        cut_mode=CutMode.DECIDE,
        phases={
            "policy": _Policy(),
            "round_limit": 8,
            "authorizing": _authorizing(),
            "tables": started_tables(),
        },
    )
    await harness.engine.start()
    try:
        conversation = await open_conversation(harness)
        await settings.set_starting_viewers(f"conversation:{conversation}", place)
        await _start_in(harness, conversation)
        (request,) = await _until_requests(harness, 1)
        await _frozen(harness, str(request.activation_id))
        await _tap(harness, request)

        async def pushed() -> bool:
            return (await _held(harness, str(request.id))).pushed_to is not None

        await until(pushed, what="the outcome to be pushed")
        outcome = (await _held(harness, str(request.id))).pushed_to
        assert outcome is not None
        await _frozen(harness, outcome)
    finally:
        await harness.engine.aclose()

    assert privacy_of(request.score) == place, "the premise: the request is at the place's"
    assert approvals
    assert NAME in approvals[0].briefing
    assert ADDRESS not in approvals[0].briefing
    assert HIDDEN not in approvals[0].briefing
    for start, block in blocks.assembled:
        assert start is not None
        assert block is not None
        for one in block.profile.parts:
            assert viewers_cover(privacy_of(one.score), start.start_privacy)


async def _start_in(harness: Harness, conversation: str) -> None:
    await harness.engine.write_message(conversation, message=said("m-1", "book the table"))


# --- R11 and place_named, at the readers ------------------------------------------------------


def _taken_in(read_as: Sureness) -> ActivationState:
    """A hub chat message stamped the owner at normal, at the owner alone, its sender read at
    take-in at ``read_as``, as ``Engine._read_in`` admits it and ``Engine._phases_turn`` holds
    the read (ADR-0439 §5:4, §8:2)."""
    read = ReadSender.of(OWNER_PERSON_ID, read_as)
    state = admit_channel(
        ChannelInput(target=NewConversation(), payload=TextChannelPayload(text="book it")),
        WholeTextReply(),
        clock=lambda: AT,
        id_factory=lambda: "7d2e3f4a-5b6c-4d7e-8f9a-0b1c2d3e4f5a",
        senders=(read,),
        labels=(PeopleSet.owner(),),
        message_scores=(RecordedMessageScore(position=1, score=ALONE),),
        check_decides=True,
    )
    state.sender_reads = SenderReads(trigger={1: read.link})
    return state


async def test_r11_a_part_that_passes_only_by_the_live_stamp_is_left_out() -> None:
    """ADR-0453 §3:4, row R11, at the block's assembly and the readers' one choice (not driven
    through the engine: no driven path lowers a link between arrival and take-in): the
    trigger's score holds the owner at normal, the live read is weak, and a part stamped
    (the owner, anyone, weak) passes the test against the start only by that live stamp, so
    it is left out, withheld; the same part at normal passes on the trigger's score alone and
    is shown."""
    state = _taken_in(Sureness.WEAK)
    test = start_test(state, trusted=None)
    assert test is not None
    weak = _owners(Viewers.anyone(), Sureness.WEAK)
    assert score_changes_nothing_at_start(
        weak,
        start=state.start_score,
        starting_privacy=state.starting_privacy,
        requesters=(OWNER_PERSON_ID,),
        trusted={OWNER_PERSON_ID: ()},
    ), "the premise: it passes against the start, by the live stamp"
    people = FakePersonModelStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
    await people.set_field(OWNER_PERSON_ID, ProfileField.NAME, NAME, act=PANEL, score=weak)
    await people.set_field(OWNER_PERSON_ID, ProfileField.ADDRESS, ADDRESS, act=PANEL, score=ANYONES)
    blocks = PersonBlocks(store=people, memory=FakeMemoryStore(now=lambda: AT))

    block = await blocks.assemble(
        OWNER_PERSON_ID,
        supply=UnboundedAudienceSupply(speakable_attested_sources=frozenset()),
        sight=OWNERS_SIGHT,
        start=test,
    )

    assert block is not None
    assert block.profile.name is None
    assert block.profile.address == ADDRESS
    assert block.at_start == frozenset({ProfileField.NAME})
    assert ProfileField.NAME in block.withheld
    lifted = block.lifted()
    assert lifted.profile.name == NAME
    assert ProfileField.NAME not in lifted.withheld


async def test_place_named_takes_the_works_start() -> None:
    """§3:1: the name of the person whose place a work that is no person's is at is given only
    where the start test shows its part, as the block's is (read with the owner's sight, which
    no production work that is no person's holds: §7's last rows)."""
    people = FakePersonModelStore(now=lambda: AT, sight_mode=SightMode.WITHHOLD)
    blocks = PersonBlocks(store=people, memory=FakeMemoryStore(now=lambda: AT))
    start = StartTest(
        start=ALONE,
        trigger=ALONE,
        start_privacy=Viewers.named((OWNER_PERSON_ID, "entity:a-provider")),
        requesters=(OWNER_PERSON_ID,),
        trusted={OWNER_PERSON_ID: frozenset()},
    )

    await people.set_field(OWNER_PERSON_ID, ProfileField.NAME, NAME, act=PANEL, score=ALONE)
    left_out = await place_named(blocks, OWNERS_FACTS, sight=OWNERS_SIGHT, stage="t", start=start)
    untested = await place_named(blocks, OWNERS_FACTS, sight=OWNERS_SIGHT, stage="t")
    wide = _owners(Viewers.named((OWNER_PERSON_ID, "entity:a-provider")))
    await people.set_field(OWNER_PERSON_ID, ProfileField.NAME, ADDRESS, act=PANEL, score=wide)
    shown = await place_named(blocks, OWNERS_FACTS, sight=OWNERS_SIGHT, stage="t", start=start)

    assert left_out is None
    assert untested is not None
    assert untested[0] == NAME
    assert shown is not None
    assert shown[0] == ADDRESS


async def test_the_chosen_profile_holds_the_verdict_beside_the_voices_view() -> None:
    """§3:2, §4:1: the readers' one choice clears a part the test leaves out from the view,
    withholds it, and keeps the voices' view whole for the lift."""
    people = FakePersonModelStore(now=lambda: AT)
    await people.set_field(OWNER_PERSON_ID, ProfileField.NAME, NAME, act=PANEL, score=ANYONES)
    await people.set_field(OWNER_PERSON_ID, ProfileField.ADDRESS, ADDRESS, act=PANEL, score=ALONE)
    model = await people.read(OWNER_PERSON_ID)
    assert model is not None
    start = StartTest(
        start=ALONE,
        trigger=ALONE,
        start_privacy=Viewers.anyone(),
        requesters=(OWNER_PERSON_ID,),
        trusted={OWNER_PERSON_ID: frozenset()},
    )

    chosen = chosen_profile(model, None, start=start)

    assert chosen.profile.name == NAME
    assert chosen.profile.address is None
    assert chosen.withheld == chosen.at_start == frozenset({ProfileField.ADDRESS})
    assert chosen.chosen == model.profile


# --- §3:1 at each call of the place name (the pre-review's m1) --------------------------------


async def test_both_calls_of_the_place_name_hand_it_the_works_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§3:1: understanding's call of the place name (the engine's) and planning's (the
    phases') each hand it the work's start test, the one the work's start gives.

    Production cannot reach a name here today: a work that is no person's holds no
    ``Person`` in its sight from PI-a (§7's last rows), so each call reads none whatever it is
    handed. So this pins each call at the nearest seam that would fail, the start each hands
    ``place_named``, in an unidentified sender's work driven through the engine."""
    handed: list[tuple[str, StartTest | None]] = []
    admitted: list[ActivationState] = []
    real_named = place_named
    real_admit: Callable[..., ActivationState] = admit_channel

    async def spied(*args: Any, **kwargs: Any) -> tuple[str, Any] | None:
        handed.append((kwargs["stage"], kwargs.get("start")))
        return await real_named(*args, **kwargs)

    def admit(*args: Any, **kwargs: Any) -> ActivationState:
        state = real_admit(*args, **kwargs)
        admitted.append(state)
        return state

    monkeypatch.setattr(engine_module, "place_named", spied)
    monkeypatch.setattr(phase_path_module, "place_named", spied)
    monkeypatch.setattr(engine_module, "admit_channel", admit)
    hub = await _Hub(identities=FakeIdentityStore()).with_providers()

    await hub.turn()

    (state,) = admitted
    assert {stage for stage, _ in handed} == {"understanding", "planning"}
    for stage, start in handed:
        assert start is not None, stage
        assert start.start == state.start_score, stage
        assert start.trigger == state.trigger.score, stage
        assert start.start_privacy == state.starting_privacy, stage


# --- §2:4: the trust marks the engine reads (the pre-review's m2) ------------------------------


def _providers_part(hub: _Hub) -> Score:
    """A part in the provider's voice at anyone: it changes nothing at the start only where
    every requester trusts the provider, its voice then skipped (ADR-0418 §6:3, §6:4)."""
    return Score.of(Stamp(speaker=hub.provider, viewers=Viewers.anyone(), sureness=Sureness.NORMAL))


@pytest.mark.parametrize("trusts", [True, False], ids=["trusted", "not-trusted"])
async def test_an_entitys_part_is_shown_only_where_the_owner_trusts_the_entity(
    *, trusts: bool
) -> None:
    """§2:4: the engine reads each person requester's trust marks from the identity store, as
    the authority check reads them, so a part in an entity's voice is shown in the owner's
    work where the owner marked that entity trusted, and left out where they did not."""
    hub = await _Hub(mode=CutMode.COUNT, decides=False).with_providers()
    if trusts:
        marked = await hub.identities.mark_trusted(hub.provider, by=OWNER_PERSON_ID)
        assert marked.kind.value == "written"
    await hub.part(ProfileField.NAME, NAME, _providers_part(hub))
    await hub.open(Viewers.named((OWNER_PERSON_ID,)))

    await hub.turn()

    assert (NAME in hub.understood()) is trusts
    (_, block) = hub.blocks.assembled[0]
    assert block is not None
    assert (ProfileField.NAME in block.at_start) is not trusts


async def test_trust_marks_that_cannot_be_read_give_each_person_requester_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§2:4's fault: where the identity store cannot be read for the trust marks, each person
    requester is given no trusted entity, the narrowest answer, so the entity's part is left
    out though the owner trusts it; the fault is logged under a fixed event name with a
    code-owned reason alone."""
    hub = await _Hub(mode=CutMode.COUNT, decides=False).with_providers()
    await hub.identities.mark_trusted(hub.provider, by=OWNER_PERSON_ID)
    await hub.part(ProfileField.NAME, NAME, _providers_part(hub))
    await hub.open(Viewers.named((OWNER_PERSON_ID,)))

    async def unread(person_id: str) -> tuple[str, ...]:
        del person_id
        msg = "the identity store cannot be read"
        raise IdentityStoreError(msg)

    monkeypatch.setattr(hub.identities, "trusted_by", unread)

    with capture_logs() as logs:
        await hub.turn()

    assert NAME not in hub.understood()
    (unread_event, *_) = _event(logs, "start_trust_unread")
    assert (unread_event["stage"], unread_event["reason"]) == ("understanding", "trust_unread")
    assert set(unread_event) <= {"event", "stage", "reason", "log_level"}


# --- §3:2 for planning's re-read (the pre-review's m3) ----------------------------------------

#: The address the owner sets while the work's first round runs.
LATER: Final = "Wanderling"


class _ChangingMidWork(FakeToolCallingCompleter):
    """Planning that, as the work's first round is asked, sees the owner set the address at
    the owner alone, so the next round's re-read finds a field changed since it was shown."""

    def __init__(self) -> None:
        super().__init__(response=replies("On it."))
        self.people: FakePersonModelStore | None = None

    async def respond(
        self, exchange: PlanningExchange, tools: Sequence[OfferedTool], *, model: str | None = None
    ) -> RoundResponse:
        if not exchange.steps and self.people is not None:
            await self.people.set_field(
                OWNER_PERSON_ID, ProfileField.ADDRESS, LATER, act=PANEL, score=ALONE
            )
        return await super().respond(exchange, tools, model=model)


@pytest.mark.parametrize("asks", [True, False], ids=["the-ask-answers", "no-ask"])
async def test_the_re_read_tells_a_changed_part_as_news_only_once_the_ask_answers(
    *, asks: bool
) -> None:
    """§3:2 for planning's re-read: in a place at anyone the address at the owner alone is
    left out at the start. Where understanding's ask answers, the work re-runs and its re-read
    is shown each part its sight holds, so the address the owner sets while the first round
    runs is told as news in the next; where it does not, the re-read takes the start test, and
    the change is not told (§3:1)."""
    changing = _ChangingMidWork()
    told = (ASKING, STATED_PROPOSAL) if asks else (STATED_PROPOSAL,)
    hub = await _Hub(model=_model(*told), planning=changing).with_providers()
    changing.people = hub.people
    await hub.part(ProfileField.NAME, NAME, ANYONES)
    await hub.part(ProfileField.ADDRESS, ADDRESS, ALONE)
    await hub.open(Viewers.anyone())

    await hub.turn()

    assert len(hub.planning.calls) >= 2, "the premise: a later round with its news"
    assert (LATER in hub.exchange(1)) is asks


# --- W11: a part holding Unknown (ADR-0442 §14's B4) ------------------------------------------


@pytest.mark.parametrize("deciding", [True, False], ids=["deciding", "counting"])
async def test_w11_a_part_holding_unknown_is_left_out_of_a_work_holding_none(
    *, deciding: bool
) -> None:
    """Row W11: a part holding Unknown, at the start of the owner's work in their own chat,
    which holds no Unknown, is left out by both filters where the voices decide, and by the
    start test alone where they count (§2:5)."""
    mode = CutMode.DECIDE if deciding else CutMode.COUNT
    hub = await _Hub(mode=mode, decides=deciding).with_providers()
    await hub.part(
        ProfileField.NAME, NAME, Score.of(Stamp(speaker=UNKNOWN, viewers=Viewers.anyone()))
    )
    await hub.open(Viewers.named((OWNER_PERSON_ID,)))

    with capture_logs() as logs:
        await hub.turn()

    assert NAME not in hub.understood()
    assert NAME not in hub.briefing()
    (assembled,) = _event(logs, "person_block")
    assert assembled["start_left_out_fields"] == (0 if deciding else 1)
