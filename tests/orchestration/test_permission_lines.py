"""The owner's permission lines, as the engine and the fake answer them (ADR-0376 §4).

What the shared contract cannot see from the surface: which connections among the things
the hub holds a line may name (§2:4), that the capabilities whose calls have a thing are the
ones the check derives a thing for (§2:3), that the phases declare ``text`` beside the
tools their registry holds, each once, and that the built listing holds no reply line before
ADR-0397 §7's switch (§1:3, §11's first item).
"""

from __future__ import annotations

import pytest
from permission_lines_contract import REPLY_BARS, assert_reply_lines

from ai_assistant.core.types import (
    ANYONE_GROUP_ID,
    APPROVALS_CONNECTION,
    OWN_CHAT_CONNECTION,
    SCHEDULE_CONNECTION,
    GrantHow,
    LineDeclarer,
    PermissionLineEntry,
    PermissionLineKind,
    Sureness,
    ThingKey,
    ThingKind,
)
from ai_assistant.orchestration.matter_calls import MATTER_CALLS
from ai_assistant.orchestration.message_tools import EMAIL_CAPABILITY, TEXT_CALL, TEXT_CAPABILITY
from ai_assistant.orchestration.permission_check import call_thing
from ai_assistant.orchestration.permission_lines import (
    THING_CAPABILITIES,
    nameable_connections,
    permission_lines,
)
from ai_assistant.orchestration.remembering import REMEMBER_CANDIDATE
from ai_assistant.testing import FakePermissionLineStore


def _connection(identifier: str) -> ThingKey:
    return ThingKey(kind=ThingKind.CONNECTION, identifier=identifier)


def test_a_line_may_name_each_held_connection_but_the_schedule_and_the_approvals() -> None:
    """§2:4: the system's own chat, a place and an account; never the two built-in places."""
    held = (
        _connection(OWN_CHAT_CONNECTION),
        _connection("telegram:conn-bot/42"),
        _connection(SCHEDULE_CONNECTION),
        _connection(APPROVALS_CONNECTION),
        _connection("account:mail-1"),
        ThingKey(kind=ThingKind.SOURCE, identifier="calendar"),
        ThingKey(kind=ThingKind.SOURCE, identifier="account:looks-like-one"),
    )

    assert nameable_connections(held) == {
        OWN_CHAT_CONNECTION,
        "telegram:conn-bot/42",
        "account:mail-1",
    }


def test_a_hub_holding_nothing_lets_a_line_name_no_connection() -> None:
    assert nameable_connections(()) == frozenset()


def test_the_capabilities_with_a_thing_are_the_two_message_calls() -> None:
    """§2:3: ``send_text``'s connection and ``send_email``'s account, and no other."""
    assert {TEXT_CAPABILITY, EMAIL_CAPABILITY} == THING_CAPABILITIES


@pytest.mark.parametrize("capability", ["remember_fact", "search_memories", "spawn_task"])
def test_the_check_derives_no_thing_for_a_capability_without_one(capability: str) -> None:
    """The check's ``call_thing`` agrees: a capability outside the two has none, even
    handed a place."""
    assert capability not in THING_CAPABILITIES
    assert call_thing(capability, place="telegram:conn-bot/42") is None


def test_the_check_derives_a_thing_for_each_capability_with_one() -> None:
    assert call_thing(TEXT_CAPABILITY, place="telegram:conn-bot/42") == "telegram:conn-bot/42"
    assert TEXT_CALL.capability == TEXT_CAPABILITY


async def test_the_built_listing_holds_no_reply_line_and_each_tools_default_as_before() -> None:
    """ADR-0397 §1:3, §11's first item: nothing lists a reply line until the switch, so the
    listing is each made line and each declared tool's default line, declared by that tool,
    as it was before the entry could carry a kind (§6:7)."""
    tools = (REMEMBER_CANDIDATE, *MATTER_CALLS, TEXT_CALL)

    listed = await permission_lines(FakePermissionLineStore(), tools)

    assert not any(one.reply_line for one in listed)
    expected = []
    for tool in tools:
        assert tool.default_grant is not None
        expected.append(
            PermissionLineEntry(
                kind=PermissionLineKind.GRANT,
                who=ANYONE_GROUP_ID,
                action=tool.capability,
                how=tool.default_grant.how,
                bar=tool.default_grant.bar,
                declared_by=LineDeclarer.tool(tool.id),
            )
        )
    assert listed == tuple(expected)
    assert [one.tool_id for one in listed] == [str(tool.id) for tool in tools]


def _reply_line(kind: str, bar: Sureness = Sureness.NONE) -> PermissionLineEntry:
    """A reply line's entry of ``kind`` at ``bar``, in ADR-0397 §6:2's shape."""
    return PermissionLineEntry(
        kind=PermissionLineKind.GRANT,
        who=ANYONE_GROUP_ID,
        action=TEXT_CAPABILITY,
        how=GrantHow.ALLOWED,
        bar=bar,
        declared_by=LineDeclarer.connection_kind(kind),
    )


def test_the_suite_admits_each_declared_reply_line_at_its_bar_and_none_at_all() -> None:
    """ADR-0397 §6:1, §6:2: the system's own chat and the line's chat, at none; and, before
    the switch, a listing holding no reply line (§1:3)."""
    assert_reply_lines(())
    assert_reply_lines([_reply_line(kind, bar) for kind, bar in REPLY_BARS.items()])
    assert set(REPLY_BARS) == {"conversation", "telegram"}


@pytest.mark.parametrize(
    "listed",
    [
        pytest.param([_reply_line("email")], id="an-account-kind"),
        pytest.param([_reply_line("approvals")], id="the-approvals"),
        pytest.param([_reply_line("task_scheduler")], id="the-schedule"),
        pytest.param([_reply_line("doorbell")], id="an-undeclared-kind"),
        pytest.param([_reply_line("telegram", Sureness.STRONG)], id="the-lines-chat-above-none"),
        pytest.param([_reply_line("conversation", Sureness.WEAK)], id="the-own-chat-above-none"),
        pytest.param([_reply_line("telegram"), _reply_line("telegram")], id="a-kind-twice"),
        pytest.param(
            [_reply_line("telegram").model_copy(update={"action": "send_email"})],
            id="another-capability",
        ),
    ],
)
def test_the_suite_refuses_a_reply_line_section_6_does_not_declare(
    listed: list[PermissionLineEntry],
) -> None:
    """ADR-0397 §6:1: no reply line for the schedule, the approvals, an account kind or a
    kind no ``ConnectionKind`` declares, and none at a bar other than its kind's."""
    with pytest.raises(AssertionError):
        assert_reply_lines(listed)
