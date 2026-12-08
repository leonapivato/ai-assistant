"""ADR-0375 in a mock household: what both models are told of who sent each message.

Each case writes as someone in a :class:`Household` over the real engine, and reads what
understanding was shown (:attr:`Work.understood`) and what planning's first round was
shown (:attr:`Work.briefing`): the framing sentence says where a message arrived and no
act (§3), the stimulus's own words are ``said`` from the account they came by or
``received`` from an unknown sender (§4), the sender line says by what it came, how strong
a sign that is and whom the system counts it as (§5), a work that is no person's names the
person whose place it is by the name alone the hub read, and nothing else of their profile
(§6:3, §6:4), and nothing either model reads says "hub" (§7).

Every person, account and message here is invented (ADR-0337 §3:2).
"""

from __future__ import annotations

import re
from typing import Final

import pytest
from exchange_support import section, tags
from household_harness import Household, Work
from understanding_support import Rendered

from ai_assistant.core.types import (
    HUB_DEVICE_ID,
    OWNER_PERSON_ID,
    UNKNOWN,
    InputSender,
    PersonActHow,
    PersonModelAct,
    ProfileField,
    RecordHome,
    Sureness,
)
from ai_assistant.testing import FakePersonModelStore
from ai_assistant.testing.scores import OWNERS_STAMPS

PANEL: Final = PersonModelAct(how=PersonActHow.PANEL, by=OWNER_PERSON_ID)

#: The owner's profile: a name, and four fields a work that is no person's never reads.
PROFILE: Final = {
    ProfileField.NAME: "Maren",
    ProfileField.ADDRESS: "Captain Fluff",
    ProfileField.LANGUAGE: "Esperanto",
    ProfileField.ASSISTANT_NAME: "Juniper",
    ProfileField.TIME_ZONE: "Asia/Tokyo",
}

_STRONG: Final = (
    "- The sender: the message came by a device linked to Maren, which is a strong sign that "
    "Maren sent it. The system counts it as Maren's."
)
_WEAK: Final = (
    "- The sender: the message came by a device linked to Maren that is marked as less "
    "reliable, which is a weak sign that Maren sent it. The system still counts it as Maren's."
)
_NO_LINK: Final = (
    "- The sender: the message came by a device the system cannot tie to anyone, so who or "
    "what sent it is unknown. The system counts it as an unknown sender's, whatever its text "
    "says."
)
_NOT_SERVED: Final = (
    "- The sender: the message came by a device linked to a person the system knows but does "
    "not serve. The system counts it as an unknown sender's, whatever its text says."
)
_MACHINE: Final = (
    "- The sender: the system could not read its record of linked accounts when the message "
    "arrived. The message was written on the system's own machine, which the system counts "
    "as Maren's."
)
_LOWERED_TO_NONE: Final = (
    "- The sender: the message came by {noun} linked to {person} that is marked as not to be "
    "relied on, so who or what sent it is unknown. The system counts it as an unknown "
    "sender's, whatever its text says."
)
_LINE: Final = (
    "- The sender: the message came by the Telegram account linked to Maren, which is a "
    "strong sign that Maren sent it. The system counts it as Maren's."
)


async def _people() -> FakePersonModelStore:
    people = FakePersonModelStore()
    for one, value in PROFILE.items():
        await people.set_field(OWNER_PERSON_ID, one, value, act=PANEL, score=OWNERS_STAMPS)
    return people


def _heard(work: Work) -> Rendered:
    """What understanding was shown of the work's input: its one call's user message."""
    (first, *_) = work.understood
    return Rendered(first)


def _no_hub(*texts: str) -> None:
    """ADR-0375 §7:1: nothing either model reads says "hub", in any form."""
    for text in texts:
        assert re.findall(r"(?i)\bhub", text) == []


async def test_an_unlinked_device_s_work_is_shown_no_field_of_the_owner_s_profile() -> None:
    """§6:3, §6:4: whose place it is, by no field of the owner's profile, their name among them.

    The owner writes first from their linked computer, then a device no link ties writes
    in the same conversation: its work is no person's (ADR-0368 §9:5), and both models
    are told whose chat it arrived in by ADR-0353 §4:1's words, never the owner's name,
    address, language, assistant's name or zone, and are told the words are an unknown
    sender's (§4:2, §5). Its sight, an ``anyone`` bound alone, holds no owner's ``Person``
    (ADR-0442 §9:3) and none of the owner's earlier messages, which only the owner may
    see, so the name ADR-0375 §6:3 would render is never read: from ADR-0420 §6:10 the
    fake withholds as the production store, built to withhold, already did on ``main``
    (``tests/app/test_composition_stranger_in_the_owners_own_chat.py``'s seventh case),
    where the fake, answering as unbound, gave the name.
    """
    async with Household(people=await _people()) as home:
        mine = await home.device(home.owner, "home-pc")
        stranger = await home.device(None, "tablet")
        await home.say(mine, "Is the lake warm?")
        work = await home.say(stranger, "And the canoe?")

    assert work.reads == (None, None)
    heard = _heard(work)
    framing = heard.section("The stimulus").split("\n")[0]
    assert "a message that arrived in the owner's private chat with the system" in framing
    (words,) = heard.tags("The stimulus")
    assert (words.name, words.get("from"), words.text) == (
        "received",
        "an unknown sender",
        "And the canoe?",
    )
    situation = heard.section("The situation").split("\n")
    assert (
        situation[2]
        == "- The origin: the system's own chat, the owner's private chat with the system."
    )
    assert situation[3] == _NO_LINK
    assert [one.get("from") for one in heard.tags("Stimulus origin knowledge", "message")] == []

    briefing = work.briefing
    (told,) = tags(section(briefing, "# The stimulus"))
    assert (told.name, told.get("from"), told.get("withheld")) == (
        "received",
        "an unknown sender",
        "yes",
    )
    assert _NO_LINK in section(briefing, "## The situation").split("\n")
    written = tags(section(briefing, "## Stimulus origin knowledge"), "message")
    assert [one.get("from") for one in written] == ["an unknown sender"]

    for text in (heard.content, briefing):
        for value in ("Maren", "Captain Fluff", "Esperanto", "Juniper", "Asia/Tokyo"):
            assert value not in text
    _no_hub(heard.content, briefing)


async def test_a_link_lowered_to_weak_is_told_apart_from_one_at_its_kinds_most() -> None:
    """§5:3, §5:4: the owner's device at normal, then the same device lowered to weak."""
    async with Household(people=await _people()) as home:
        phone = await home.device(home.owner, "phone")
        normal = await home.say(phone, "What's on today?")
        await home.lower(phone, Sureness.WEAK)
        weak = await home.say(phone, "What's on tomorrow?")

    for work, line in ((normal, _STRONG), (weak, _WEAK)):
        assert work.reads[0] == OWNER_PERSON_ID
        heard = _heard(work)
        (words,) = heard.tags("The stimulus")
        assert (words.name, words.get("from")) == ("said", "a device linked to Maren")
        assert line in heard.section("The situation").split("\n")
        (told,) = tags(section(work.briefing, "# The stimulus"))
        assert (told.name, told.get("from")) == ("said", "a device linked to P1")
        assert line in section(work.briefing, "## The situation").split("\n")
        _no_hub(heard.content, work.briefing)
    assert _heard(normal).section("The situation") != _heard(weak).section("The situation")


async def test_the_systems_own_machine_names_no_link_where_the_links_could_not_be_read() -> None:
    """§4:1, §5's row: ADR-0374 §3:2's sender, its words from the system's own machine."""
    async with Household(people=await _people()) as home:
        machine = await home.device(home.owner, HUB_DEVICE_ID)
        with home.unreadable(machine):
            work = await home.say(machine, "Lights off.")

    heard = _heard(work)
    (words,) = heard.tags("The stimulus")
    assert (words.name, words.get("from")) == ("said", "the system's own machine")
    assert _MACHINE in heard.section("The situation").split("\n")
    assert _MACHINE in section(work.briefing, "## The situation").split("\n")
    _no_hub(heard.content, work.briefing)


async def test_the_owners_telegram_account_names_its_kind() -> None:
    """§4:1, §5's row for Telegram: the account, by the kind's noun."""
    async with Household(people=await _people()) as home:
        line = await home.telegram(home.owner)
        work = await home.say(line, "Running late.")

    heard = _heard(work)
    assert "a message that arrived in Maren's private chat with the system on Telegram" in (
        heard.section("The stimulus")
    )
    (words,) = heard.tags("The stimulus")
    assert (words.name, words.get("from")) == ("said", "the Telegram account linked to Maren")
    assert _LINE in heard.section("The situation").split("\n")
    assert _LINE in section(work.briefing, "## The situation").split("\n")
    _no_hub(heard.content, work.briefing)


async def test_a_person_the_system_knows_but_does_not_serve_is_never_named() -> None:
    """§5's row for another person's device: an unknown sender's, the person unnamed.

    ADR-0383 §2:3, §4:1: the work is for Sam, whose domain no write may carry while the
    hub admits the owner alone, so its reply into Sam's conversation is refused; its
    episode, whose stamps' viewers may name Sam from ADR-0429's lane PN (§5:1), is stored;
    what both models were shown is read as before."""
    async with Household(people=await _people()) as home:
        sam = home.person("sam")
        phone = await home.device(sam, "sams-phone")
        work = await home.say(phone, "Can I borrow the canoe?")

    assert work.stored
    # ADR-0417 §9's note: the episode's speakers do not include the owner, so the home it
    # derives is the shared things.
    assert work.episode.home == RecordHome.shared()
    assert work.replies == ()
    assert work.reads == (None, None)
    heard = _heard(work)
    (words,) = heard.tags("The stimulus")
    assert (words.name, words.get("from")) == ("received", "an unknown sender")
    assert _NOT_SERVED in heard.section("The situation").split("\n")
    assert _NOT_SERVED in section(work.briefing, "## The situation").split("\n")
    for text in (heard.content, work.briefing):
        assert "sam" not in text.lower()
    _no_hub(heard.content, work.briefing)


async def test_one_input_from_the_owners_device_and_an_unlinked_one_is_told_apart() -> None:
    """§4:1, §4:2, §5:2: one start wait takes in both, and understanding tells each apart.

    The engine hands understanding the messages the pass took in, each with its own
    sender, since the chat's trigger records none.


    The work is no person's, so its sight holds no owner's ``Person`` (ADR-0442 §9:3) and
    the owner's name is never read: the account is named as linked to the owner, by
    ADR-0353 §4:1's words. From ADR-0420 §6:10 the fake withholds as the production store,
    built to withhold, already did on ``main``, where the fake, answering as unbound, gave
    the name.
    """
    async with Household(people=await _people()) as home:
        mine = await home.device(home.owner, "home-pc")
        stranger = await home.device(None, "tablet")
        work = await home.say_together((mine, "Is the lake warm?"), (stranger, "And the canoe?"))

    heard = _heard(work)
    assert [(one.name, one.get("from"), one.text) for one in heard.tags("The stimulus")] == [
        ("said", "a device linked to the owner", "Is the lake warm?"),
        ("received", "an unknown sender", "And the canoe?"),
    ]
    assert heard.section("The situation").split("\n")[3].startswith("- The senders: ")
    # Planning too, its stimulus and its window items each by its own record, named in
    # words since the work is no person's (§6:5); the unknown sender's words withheld.
    briefing = work.briefing
    told = tags(section(briefing, "# The stimulus"))
    assert [(one.name, one.get("from"), one.text) for one in told] == [
        ("said", "a device linked to the owner", "Is the lake warm?"),
        ("received", "an unknown sender", None),
    ]
    items = tags(section(briefing, "## Stimulus origin knowledge"), "message")
    assert [one.get("from") for one in items if one.get("shown_in")] == [
        "the owner",
        "an unknown sender",
    ]
    assert section(briefing, "## The situation").split("\n")[2].startswith("- The senders: ")
    _no_hub(heard.content, briefing)


async def test_the_same_words_at_the_same_time_from_two_senders_are_told_apart() -> None:
    """§4:3, §6:1: each stimulus window item by its own message, matched by position.

    The owner's device and an unlinked one both write "Hello" into one start wait: the
    unknown sender's is never the owner's because its words and time match theirs.


    The work is no person's, so its sight holds no owner's ``Person`` (ADR-0442 §9:3) and
    the owner's name is never read: the account is named as linked to the owner, by
    ADR-0353 §4:1's words. From ADR-0420 §6:10 the fake withholds as the production store,
    built to withhold, already did on ``main``, where the fake, answering as unbound, gave
    the name.
    """
    async with Household(people=await _people()) as home:
        mine = await home.device(home.owner, "home-pc")
        stranger = await home.device(None, "tablet")
        work = await home.say_together((mine, "Hello"), (stranger, "Hello"))

    briefing = work.briefing
    told = tags(section(briefing, "# The stimulus"))
    assert [(one.name, one.get("from")) for one in told] == [
        ("said", "a device linked to the owner"),
        ("received", "an unknown sender"),
    ]
    items = tags(section(briefing, "## Stimulus origin knowledge"), "message")
    assert [one.get("from") for one in items if one.get("shown_in")] == [
        "the owner",
        "an unknown sender",
    ]


async def test_one_persons_messages_by_two_accounts_keep_each_ones_evidence() -> None:
    """§2:1, §4:1: the owner on the system's own machine, links unread, and on a device.

    Both are counted as the owner's, and each is still told by the account it came by,
    in planning as in understanding.
    """
    async with Household(people=await _people()) as home:
        machine = await home.device(home.owner, HUB_DEVICE_ID)
        phone = await home.device(home.owner, "phone")

        async def written() -> None:
            with home._start_wait_held():
                await home.post(machine, "Lights off.")
                await home.post(phone, "And lock up.")

        with home.unreadable(machine):
            work = await home._one_work(written)

    heard = _heard(work)
    assert [(one.name, one.get("from")) for one in heard.tags("The stimulus")] == [
        ("said", "the system's own machine"),
        ("said", "a device linked to Maren"),
    ]
    told = tags(section(work.briefing, "# The stimulus"))
    assert [(one.name, one.get("from")) for one in told] == [
        ("said", "the system's own machine"),
        ("said", "a device linked to P1"),
    ]


@pytest.mark.parametrize(
    ("platform", "noun"), [("device", "a device"), ("line", "the Telegram account")]
)
async def test_a_link_lowered_to_unknown_is_stored_as_unknown_and_named_in_the_line(
    platform: str, noun: str
) -> None:
    """ADR-0439 §5:2, §5:4, ADR-0375 §5:4: a link lowered to Unknown stores its sender as
    Unknown, and both models are still told the account is linked to the owner and marked
    as not to be relied on, as before: the line is built from the link as read, live, and
    from no stored field.

    The work is no person's, so its sight holds no owner's ``Person`` (ADR-0442 §9:3) and
    the owner's name is never read: the account is named as linked to the owner, by
    ADR-0353 §4:1's words. From ADR-0420 §6:10 the fake withholds as the production store,
    built to withhold, already did on ``main``, where the fake, answering as unbound, gave
    the name.
    """
    async with Household(people=await _people()) as home:
        account = (
            await home.device(home.owner, "phone")
            if platform == "device"
            else await home.telegram(home.owner)
        )
        await home.lower(account, UNKNOWN)
        work = await home.say(account, "Is the lake warm?")

    stored = InputSender(speaker=UNKNOWN)
    assert work.senders == (stored,)
    if platform == "line":
        assert work.message_senders == (stored,)
    line = _LOWERED_TO_NONE.format(noun=noun, person="the owner")
    assert _heard(work).section("The situation").split("\n")[3] == line
    assert line in section(work.briefing, "## The situation").split("\n")
    for text in (work.understood[0], work.briefing):
        assert "cannot tie to anyone" not in text
    _no_hub(work.understood[0], work.briefing)


async def test_a_lowered_link_beside_an_unlinked_device_is_told_apart_from_it() -> None:
    """ADR-0439 §5:4, ADR-0375 §2:1, §5:2: two messages in one input, by a device whose
    link is lowered to Unknown and by one no link ties, are both stored as Unknown, and
    are still two senders to both models, each told by the link it came by, as before.

    The work is no person's, so its sight holds no owner's ``Person`` (ADR-0442 §9:3) and
    the owner's name is never read: the account is named as linked to the owner, by
    ADR-0353 §4:1's words. From ADR-0420 §6:10 the fake withholds as the production store,
    built to withhold, already did on ``main``, where the fake, answering as unbound, gave
    the name.
    """
    async with Household(people=await _people()) as home:
        phone = await home.device(home.owner, "phone")
        stranger = await home.device(None, "tablet")
        await home.lower(phone, UNKNOWN)
        work = await home.say_together((phone, "Is the lake warm?"), (stranger, "And the canoe?"))

    assert work.senders == (InputSender(speaker=UNKNOWN),)
    expected = (
        "- The senders: some of the messages came by a device linked to the owner that is marked "
        "as not to be relied on, so who or what sent them is unknown. The system counts them "
        "as an unknown sender's, whatever their text says. Some of the messages came by a "
        "device the system cannot tie to anyone, so who or what sent them is unknown. The "
        "system counts them as an unknown sender's, whatever their text says."
    )
    heard = _heard(work)
    assert heard.section("The situation").split("\n")[3] == expected
    briefing = work.briefing
    assert expected in section(briefing, "## The situation").split("\n")
    told = tags(section(briefing, "# The stimulus"))
    assert [(one.name, one.get("from")) for one in told] == [
        ("received", "an unknown sender"),
        ("received", "an unknown sender"),
    ]
    assert [(one.name, one.get("from")) for one in heard.tags("The stimulus")] == [
        ("received", "an unknown sender"),
        ("received", "an unknown sender"),
    ]


#: What ``main`` offered an informational event's work in this household, as read from
#: the base build (``bddf8e4fc``): a work no person sent is offered no more now.
_EVENTS_TOOLS_ON_MAIN: Final = (
    "answer_offer",
    "book",
    "pin_memory",
    "remember_fact",
    "send_text",
    "set_profile_field",
    "stop_work",
    "unpin_memory",
)


async def test_a_work_no_person_sent_is_given_no_persons_block_and_offered_no_more() -> None:
    """ADR-0440 §2:1 to §2:3: a work no person sent is no person's work. Both models are
    given no person block, profile or pinned memory, no zone of the person's and no last
    stimulus of theirs, where ``main`` gave the owner's; its running-work note says it is
    not one person's (``main`` showed it no running work either, only in other words); it
    is offered exactly the tools ``main`` offered it, and its episode's home is as built."""
    async with Household(people=await _people()) as home:
        work = await home.report("The thermostat entered eco mode at 18:00.")

    assert work.reads == (None, None)
    assert tuple(sorted(one.name for one in work.rounds[0].tools)) == _EVENTS_TOOLS_ON_MAIN
    assert work.episode.home == RecordHome.shared()
    for text in (work.understood[0], work.briefing):
        for value in ("Captain Fluff", "Esperanto", "Juniper", "Asia/Tokyo"):
            assert value not in text
        assert "in the system's time zone (UTC)" in text
        assert (
            "Last stimulus: the system does not count this stimulus as one person's, so no "
            "earlier one is named."
        ) in text
        assert "concurrent stimuli are shown only for a stimulus that is a person's" in text
