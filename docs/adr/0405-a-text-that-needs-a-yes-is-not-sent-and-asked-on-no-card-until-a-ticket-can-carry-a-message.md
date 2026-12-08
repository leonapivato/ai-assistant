# 405. A text that needs a yes is not sent and asked on no card, until a ticket can carry a message

- Status: Partially superseded by ADR-0408 (§1:2's first sentence, but for *the authorizer asks no card for one*: from ADR-0408's build, `request_approval` may carry a `send_text` call and it is a tool a work could use by a card) and ADR-0444 (§1:2's *and its mark*, from the way out's swap: no `send_text` call is checked against a mark)
- Date: 2026-12-01
- Scope: an amending decision of milestone 23 (acceptance #3798, batch #3800), its authority half:
  a `send_text` call that needs a yes at ADR-0397 §7:6's switch; #3907 asks the owner a question.
- Authorization: the coordinator's, under the owner's delegation for milestone 23, in the owner's
  words: on 2026-11-29, "continue through m23 without me, im going to sleep, use you best judgment";
  on 2026-12-01, "Go with your best judgment, im going to sleep". **The owner ruled nothing here**
  (§7), as ADR-0397 §14 has its §3:6 and §5:4. The coordinator assigned 0405.
- **A decision only.** It changes no Protocol, type, member, stored format or code: what it rules is
  what is built (§1). It takes both reviews.
- **Partially supersedes** ADR-0397 (§3:6's first sentence, §5:4's first limb and the clauses §5
  names) and ADR-0391 (§6:5's last limb), each for a `send_text` call alone (§5).
- Partially superseded: 2026-12-02 by [ADR-0408](0408-a-text-that-needs-a-yes-is-asked-on-a-card-as-any-call-is-its-request-holding-the-place-it-goes-into-and-its-ticket-spent-by-the-texts-own-record.md) — §1:2's first sentence, in *`send_text` stays a capability never asked about*, *planning refuses a `request_approval` whose call is one* and *no work could use it by a card (ADR-0392 §4:2)*: from ADR-0408's build, `request_approval` may carry a `send_text` call and it is a tool a work could use by a card (ADR-0408 §2:2). *The authorizer asks no card for one* stands (ADR-0408 §2:3). §1:1 ends at that build on its own terms, ADR-0408 being the decision §2 names. Every other clause stands. This replacement takes effect on ratification of ADR-0408. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-08 by [ADR-0444](0444-for-the-length-of-the-build-the-way-out-is-cut-in-five-and-reads-what-adr-0420s-way-out-leaves-open.md) — §1:2's *and its mark*: from the way out's swap a `send_text` call is checked on privacy as every call is and against no mark (ADR-0420 §4:1). Every other clause stands, and so does the supersession recorded above. This replacement takes effect on ratification of ADR-0444 and binds from the merge of the way out's swap, its PO-d (ADR-0444 §2:5); until then the clause stands as built. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0397 §3:6 asks a `send_text` call that needs a yes through `request_approval`, and its §5:4
has `send_text` a tool a work could use by a card, from its switch. No build inside
`orchestration/` can (#3907 names the code): a ticket is spent only by claiming a call, a text is
claimed as a message, and a request's `connection` is an `L` label, naming nothing in the work
running the ticket. **Built** (`main` at `d8ce13163`): such a text is not sent, under
`_MESSAGE_NOT_ASKED`, or `_NO_ONE_ASKED` in a work that is no person's, in either mode of ADR-0397's
check, and one beyond the mark under `_MESSAGE_BEYOND_THE_MARK` where ADR-0396's check decides;
planning's and `could_use`'s `_NEVER_ASKED` hold it never asked about; no rule in
`approval_rules.py` names it. A bare section reference, such as §2:1, is to this decision.

## Decision

We will switch with no text on a card: a text that needs a yes stays not sent, saying why.

### 1. The rule

> **Normative.** From ADR-0397 §7:6's switch until the decision §2 names is ratified and built, a
> `send_text` call that needs a yes, on any ground (the check for everyone in its work's say, a
> rule, or ADR-0396 §4's mark), is not sent and no one is asked, saying why under the reasons as
> built: `_MESSAGE_NOT_ASKED`, `_NO_ONE_ASKED` in a work that is no person's, and
> `_MESSAGE_BEYOND_THE_MARK` beyond the mark.

> **Normative.** `send_text` stays a capability never asked about: planning refuses a
> `request_approval` whose call is one, the authorizer asks no card for one, and no work could use
> it by a card (ADR-0392 §4:2). Every other rule ADR-0397 gives a `send_text` call holds from the
> switch: the check runs on it (ADR-0397 §6:4), a reply under its kind's reply line (ADR-0397
> §6:3), its place and its mark as built, and one that needs no yes is sent.

> **Normative.** ADR-0397 §3:6's second sentence stands: a round's own message is never asked
> about, and one that needs a yes is not sent, saying why.

### 2. What a later decision must settle

> **Normative.** A `send_text` call is asked on a card only from a decision that settles at least:
> a message's effect that may spend a ticket, and a plan-store claim that writes it and spends the
> ticket in one step (ADR-0361 §5:5); how a request records the place a text goes into, since a
> work's `L` label means nothing in the work that runs the ticket; and how its card names that
> place (ADR-0361 §2:11). This decision settles none of them.

ADR-0397 §10's "The rest is `orchestration/`'s" does not hold for its §3:6: the first two points
need a `core` type, a `PlanStore` member and a stored record. This decision corrects it so, and may
not be cited to settle any matter §2 or §7 leaves open.

### 3. What a person would see

On a one-owner hub with the default lines no work reaches that card: a text is offered at a bar of
weak, a reply goes under a reply line at none, no rule names `send_text`, and no text is beyond its
mark (ADR-0396 §4's closing note). A forward's work at none falls short on a text into a place none
of its inputs came from, but asks no card at all (`request_approval`'s own check falls short at
none). Only an owner's line on `send_text` that asks, or sets a bar above a work's level, brings
one: the text is not sent, the work is told "this message needs the person's yes, and a message is
not asked about, so it is not sent", and its reply can say so.

### 4. The acceptance line

Of #3798's half A, a send into a wider place "takes a card that shows the exact text" (AUD-04, read
for one person), the switch delivers: a call that is a send, an email among them, asks on its one
card, showing its exact words (ADR-0396 §5:2); a text beyond the mark is not sent, saying why; and
for the owner alone no text is beyond its mark. A text asked on a card waits on §2's decision.

### 5. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0391 and
> ADR-0397 and in a dated header note on each, under ADR-0070 and ADR-0082, preserving their
> ratified bodies. They take effect on this ADR's ratification.

| Clause, for a `send_text` call alone | Becomes |
| --- | --- |
| ADR-0397 §3:6's first sentence | From the decision §2 names; until then §1:1 |
| ADR-0397 §5:4's first limb, "from §7's switch" | "from the decision §2 of ADR-0405 names" |
| ADR-0397 §3:1, §3:5, §5:3's and §6:8's "takes the first card"; ADR-0391 §6:5's "takes ADR-0367 §5:3's card" | §1:1: not sent, no one asked |
| ADR-0397 §9's taking of ADR-0392 §9's row on `_call_message`; ADR-0397 §10's "The rest is `orchestration/`'s"; the Consequences' "A text needing a yes comes to the owner on a card" | §2 |

Read through and standing: ADR-0396 §4:8, "once a text can be asked about at all" being §2's
decision, and ADR-0396 §5 and §7, reaching calls that are no `send_text`; ADR-0392 §2:7, §9's
row on `_call_message` and §10's "`send_text` asked about as any call", built by §2's decision;
and ADR-0397 §2's table, §2:5 and §11, whose first card no `send_text` takes.

### 6. Consequences and alternatives

Gained: the switch needs no `core` change, and refuses a text that needs a yes. Given up: where an
owner's line on `send_text` asks, the text is refused, not asked. Set aside: building it before the
switch (a `core` type, a `PlanStore` member, a `planning/` store, a stored record, an offered
declaration and the card's naming of a place, for a card no default line reaches); and a call record
beside the message or a second `send_text` declaration (against ADR-0306 §2:7, ADR-0361 §5:4).

### 7. Whose each point is

The owner's: the delegation, in the Authorization's words, and nothing else. **Everything else is
the coordinator's proposal under delegated ratification, not an owner ruling**: §1 to §6. To show
the owner: that the switch goes without a text on a card. Left to the owner: whether §2's decision
is built before milestone 23 is accepted or after (#3907). Not here: a forward's work asking.
