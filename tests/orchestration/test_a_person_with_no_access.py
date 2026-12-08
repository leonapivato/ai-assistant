"""A person with no access is a target, not a voice (ADR-0429 §4).

Input arriving by an account ``create_person`` linked is read exactly as input by an account
no link ties: Unknown's, not identified, at no sureness, its message's stamp Unknown's
(§4:1; ADR-0439 §5:2). The one thing told apart is the sender line's, which names the link
for the running work alone and is never stored (ADR-0439 §5:4; ADR-0429 §4's note). No
command lowers such a link further or withdraws its lowering: the owner's link commands act
on the owner's links alone, as built (§4:2).
"""

from __future__ import annotations

from typing import Final

import pytest

from ai_assistant.core.channel_validation import arrived_message_score
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    Account,
    LowerLinkOutcome,
    LowerLinkRefusal,
    Sureness,
    Viewers,
    WithdrawLoweringOutcome,
)
from ai_assistant.orchestration import linked_accounts as owners_links
from ai_assistant.orchestration.place_acts import person_accounts
from ai_assistant.orchestration.work_facts import NO_LINK, line_account, sender_of, senders_of
from ai_assistant.testing import FakeIdentityStore

pytestmark = pytest.mark.anyio

#: A Telegram user id as the line reads one, and an email address as the owner gives it.
_THEIR_LINE: Final = line_account(777001)
_THEIR_MAIL: Final = Account(kind="email", identifier="robin@example.invalid")

#: Accounts of the same kinds that no link ties.
_UNLINKED: Final = {
    "telegram": line_account(777002),
    "email": Account(kind="email", identifier="nobody@example.invalid"),
}


async def _made() -> tuple[FakeIdentityStore, str]:
    """A store holding one person with no access, both of their accounts linked."""
    store = FakeIdentityStore()
    assert _THEIR_LINE is not None
    made = await store.create_person((_THEIR_LINE, _THEIR_MAIL), by=OWNER_PERSON_ID)
    assert made.record_id is not None
    return store, made.record_id


@pytest.mark.parametrize("account", [_THEIR_LINE, _THEIR_MAIL], ids=["telegram", "email"])
async def test_input_by_their_account_is_read_as_an_unlinked_senders(
    account: Account,
) -> None:
    """§4:1, ADR-0439 §5:2: the sender is Unknown, not identified, with no sureness."""
    store, person = await _made()

    linked = await sender_of(store, account, stage="intake")
    unlinked = await sender_of(store, _UNLINKED[account.kind], stage="intake")

    assert unlinked == NO_LINK
    assert linked.sender == unlinked.sender
    assert (linked.sureness, linked.identified, linked.person) == (None, False, None)
    # ADR-0439 §5:4: the sender line alone names the link, live, never stored.
    assert linked.lowered == person
    assert unlinked.lowered is None


async def test_a_message_by_their_account_is_stamped_as_an_unlinked_senders() -> None:
    """§4:1: its stamp's speaker Unknown, as a message no link ties is stamped."""
    store, _ = await _made()
    assert _THEIR_LINE is not None
    read = await senders_of(
        store, {"theirs": _THEIR_LINE, "nobody's": _UNLINKED["telegram"]}, stage="intake"
    )
    viewers = Viewers.named((OWNER_PERSON_ID,))

    theirs = arrived_message_score(read["theirs"].sender, read["theirs"].sureness, None, viewers)
    nobodys = arrived_message_score(
        read["nobody's"].sender, read["nobody's"].sureness, None, viewers
    )

    assert theirs == nobodys


async def test_no_owners_link_command_lowers_or_withdraws_on_their_links() -> None:
    """§4:2: ``lower_link`` and ``withdraw_lowering`` act on the owner's links alone."""
    store, person = await _made()
    held = await store.identity(person)
    assert held is not None
    before = await store.export()

    for link in held.links:
        lowered = await owners_links.lower_link(store, link.id, Sureness.WEAK)
        (lowering,) = link.standing_lowerings
        withdrawn = await owners_links.withdraw_lowering(store, lowering.id)

        assert (lowered.outcome, lowered.refusal) == (
            LowerLinkOutcome.REFUSED,
            LowerLinkRefusal.UNKNOWN_LINK,
        )
        assert withdrawn.outcome is WithdrawLoweringOutcome.NOT_STANDING

    assert await store.export() == before
    assert await owners_links.linked_accounts(store) == ()


def test_a_long_collection_of_accounts_is_read_in_one_pass() -> None:
    """The review's adversarial 1 on tree ``c4b82c29ea60``: each account taken once, in the
    order first named, over a collection the payload limit admits, without a quadratic scan."""
    accounts = [Account(kind="email", identifier=f"{one}@example.invalid") for one in range(20_000)]

    held = person_accounts([*accounts, *reversed(accounts)])

    assert held == tuple(accounts)
