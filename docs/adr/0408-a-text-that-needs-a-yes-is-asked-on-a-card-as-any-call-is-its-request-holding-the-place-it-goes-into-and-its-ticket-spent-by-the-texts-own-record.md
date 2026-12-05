# 408. A text that needs a yes is asked on a card as any call is, its request holding the place it goes into and its ticket spent by the text's own record

- Status: Partially superseded by ADR-0412 (§2:4's first limb, for a round's own message the check of a send holds: it comes back to planning) and ADR-0414 (§2:1, for a text short on privacy: not done, the model told why)
- Date: 2026-12-02
- Scope: the decision ADR-0405 §2 names, inside the redo of milestone 23's authority half
  (acceptance #3798, batch #3800): how a `send_text` call that needs a yes is asked on a card, what
  its request records, what its card shows, how its ticket runs and what that costs in `core`,
  `planning/` and the plan store's label.
- Authorization: the owner's, on 2026-12-02. To the coordinator's question "Should a text to another
  chat be askable on a card, inside this redo? Today such a text is just not sent and no one is
  asked. Your own worked case needs it: search, then 'text Sam', then a card to you. My pick: yes
  ...", the owner answered: "I like all of your picks". The worked case is the owner's, verbatim in
  ADR-0392 §5. **That a text is asked on a card in this redo is the owner's ruling; every rule below
  is the coordinator's proposal under delegated ratification** (§12). The coordinator assigned
  0408.
- **Contract-surface decision; a decision only.** It changes no Protocol, type, member, stored
  format or code. It decides a `core` type change, a `PlanStore` member, a stored record and a step
  of the plan store's label (§6, §7), so it takes the adversarial and the architecture review.
  Building it is a breaking change under golden rule 5, through the `PlanStore` member.
- **Partially supersedes** ADR-0405 (§1:2's first sentence, in part), and, each in the additions
  alone, ADR-0321 (§2:5, §2:7), ADR-0350 (§6:7), ADR-0356 (§7:7, §7:8), ADR-0361 (§2:6, §2:8,
  §2:11, §6:7, §8:1, §8:2), ADR-0364 (§9:4) and ADR-0402 (§5:1); and it ends, at its build, the
  replacements ADR-0405 made in ADR-0391 and ADR-0397 (§10).
- Partially superseded: 2026-12-03 by [ADR-0412](0412-privacy-is-who-may-see-a-thing-and-audience-who-will-see-a-place-a-work-starts-at-its-places-privacy-only-its-own-models-make-it-more-private-and-it-writes-only-where-its-privacy-covers-the-audience.md) — §2:4's first limb, for a round's own message the check of a send holds alone: it comes back to planning as not sent, a further round being due (ADR-0412 §5:3). Every other clause stands. This replacement takes effect on ratification of ADR-0412. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-05 by [ADR-0414](0414-every-block-a-model-is-shown-has-a-stamp-privacy-is-the-viewers-of-every-hold-widening-and-vouching-are-calls-and-a-record-has-holders-in-place-of-a-home.md) — §2:1, for a `send_text` that falls short on privacy: it is not done and the model is told why, and it is not asked through `request_approval`; widening is a call of its own (ADR-0414 §6:8, §10). For every other ground it stands. Every other clause stands. This replacement takes effect on ratification of ADR-0414. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0405 switched milestone 23 with no text on a card: from ADR-0397 §7:6's switch, a `send_text`
call that needs a yes, on any ground, is not sent and no one is asked (ADR-0405 §1:1), until a
decision settles what its §2 lists. This is that decision.

**The code today** (`origin/main` at `b1f4ffb65`), read for this draft:

- `ActivationEffect._a_call_or_a_message` in `core/types.py` refuses a message's effect that
  carries a ticket ("a message's effect spends no question part or ticket and writes no request").
- `PlanStore.claim_ticket_call` takes a call alone: `checked_ticket_effect` in
  `planning/approvals.py` refuses a message's record with `PlanningError`.
- `send_text`'s `connection` is an `L` label (`CONNECTION_ARGUMENT` and `TEXT_CALL`'s
  `parameters_schema` in `orchestration/message_tools.py`, pattern `^L[1-9][0-9]*$`), and
  `RequestedCall` checks its values against that schema (`ActionRequest`). A request records no
  place, so a label written in the asking work names nothing in the work that runs the ticket.
- `card_text` in `orchestration/approval_calls.py` shows `exact_line`'s rendering of the request's
  call, which would show that label.
- Further, beyond what ADR-0405 §2 lists: planning refuses a `request_approval` whose call is a
  `send_text` (`_NEVER_ASKED` in `orchestration/planning.py`); `could_use` counts no work able to
  use `send_text` by a card (its own `_NEVER_ASKED`); the authorizer checks every text with
  `askable=False` (`_message_decided`), so a card outcome comes back `_MESSAGE_NOT_ASKED`; and the
  phases take a call out of the round's calls as a message only by its name being `send_text`, so a
  `run_approved` holding one would reach acting as a call no tool is bound to.

What ADR-0405 says happens today is what the code does. **Words.** A request, a ticket, a card and
`run_approved` are ADR-0361's; the first card and the second card ADR-0392's; the mark and a send
ADR-0370's and ADR-0396's; a place, as a message's effect record names it (`<channel type>:<instance
id>`), ADR-0306's; a call's thing ADR-0376's; a label ADR-0364's. **This decision's build** is the
build holding the last of §9's lanes. A bare section reference, such as §2:1, is to this decision.

## Decision

We will ask a text that needs a yes as any call is asked: through `request_approval`, its request
recording the place the text goes into, its card naming that place and showing the text, and its
ticket spent by the text's own effect record in one plan-store step.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden rule
> 5, ADR-0015 §5).

> **Normative.** Until this decision's build, ADR-0405 §1 holds as merged; from it, §2 to §6 rule a
> `send_text` call that needs a yes.

> **Normative.** This decision adds nothing to how a call comes to need a yes, to whom a card goes,
> or to how a call run under a ticket is checked: a text takes, on each, whatever rule governs every
> call, as it stands when it applies.

### 2. One path: a text is asked through `request_approval`

> **Normative.** A `send_text` call that needs a yes, on any ground (ADR-0405 §1:1), runs nothing and
> comes back as ADR-0361 §2:4 has any call ruled to need the person, under the reason that ground
> gives a call, and is asked through `request_approval` with the same arguments.

> **Normative.** `request_approval` may carry a `send_text` call: planning checks it as it checks any
> nested call (ADR-0361 §2:2), and `send_text` is a tool a work could use by a card as any tool is
> (ADR-0392 §4:2, ADR-0397 §5:4).

> **Normative.** The authorizer asks no card by itself, for a text as for any call:
> `request_approval` is the one route to a card (ADR-0361 §2:10).

> **Normative.** These stand as ADR-0405 has them: a round's own message is never asked about, and
> one that needs a yes is not sent, saying why (ADR-0397 §3:6's second sentence); a reply is checked
> under its kind's reply line (ADR-0397 §6:3, ADR-0407 §8:5); and a work that is no person's asks no one, its
> `request_approval` refused (ADR-0361 §2:5) and its text that needs a yes not sent, saying why.

A model needs one way to get a yes, and every other call has it: the call comes back, and the model
asks with `request_approval`, writing the `why` the card shows (ADR-0361 §2:1). A card the
authorizer raised by itself would be the only card with no `why`, and a second route the model's
instructions would have to describe beside "there is no other route" (ADR-0361 §2:10).

### 3. The request records the place

> **Normative.** Where `request_approval`'s call is a `send_text`, code resolves its `connection`'s
> `L` label in the asking work as it resolves a direct `send_text` call's, and the request's call
> records the place that label names, as a message's effect record names a place, set by code and
> never by a model.

> **Normative.** That nested call is ruled as a direct `send_text` call into that place would be in
> the asking work (ADR-0361 §2:3): where a check leaves it not done, rather than needing a yes, no
> request is written and the result says why; and where its words hold an exact part ADR-0364 §9:8
> refuses, it comes back not done, writing nothing (ADR-0361 §2:2).

> **Normative.** A requested `send_text` call carries its place, and no requested call of another
> capability carries one; a request's call that breaks either is refused, writing nothing.

> **Normative.** Two requested calls are the same call (ADR-0361 §2:8) only where their places are
> the same as well as their capability, values and binding.

> **Normative.** The `L` label stays in the request's values as planning sent it, and no work reads it
> again: the ticket's text goes into the place the request records, and its thing is the connection
> that place is in (ADR-0376 §2:3, the place being what the label named).

> **Normative.** A requested `send_text` is written only where the name §4:1 gives its place tells it
> apart from every other place a text could go into, on every surface its card is shown on: where
> its place is the only place of its connection kind the hub holds a connection for, that kind
> declaring a name for a person reading a card. Any other is not written, and comes back not done,
> saying why.

> **Normative.** The system's own chat, whose conversations are many places of one connection
> (ADR-0376 §2:4), is never the only place of its kind.

### 4. The card names the place and shows the text

> **Normative.** A `send_text` call's exact line (ADR-0321 §2:5, ADR-0361 §2:11) shows, in place of
> its connection's `L` label, its place named for a person reading a card by its connection kind, as
> the card already names where it was asked; never by the place's identifier (ADR-0323 §12:4).

> **Normative.** It shows, in place of the words planning wrote, the text the send will carry: the
> words with their exact parts read out and their tags removed, as ADR-0364 §9:6 to §9:9 send them
> (ADR-0396 §5:2).

> **Normative.** A text sent under a ticket is the text its card showed, character for character.

> **Normative.** Nothing else on the card changes: it shows what ADR-0361 §2:11's card shows, as
> built, and no line for the mark (ADR-0396 §5:2) or for who else is in the work's say (ADR-0397
> §3:3).

> **Normative.** The level a tap must reach to answer a request for a text (ADR-0377 §3:2) is
> computed with the call's thing read from the place the request records.

**The words a person reads (worked wording, not normative).** On a hub with the hub chat and the
line's chat, a card for a text into the line's chat, asked from the hub chat, reads:

```text
Approval needed:
send_text — connection: "Telegram"; words: "Running late, back by six."

Why: You asked me to send this to your Telegram chat.
Asked in the hub chat.
Expires 2026-12-03 18:04 UTC.

Waiting for your answer.
```

A text into a hub chat conversation is not asked (§3:6, §3:7): "the hub chat" names every
conversation alike, the card is shown on the line and on the panel, never inside a conversation,
and neither would tell the person which conversation the yes sends into. The kind's words follow the card's own
"Asked …" line, `OriginKind.where_for_a_person` without its preposition: "Telegram" for the line's
chat. The words follow ADR-0338 §8:6's precedent, a `pin`'s exact line showing a memory's wording in place
of its label. The exact words are the building lane's within §4:1 and §4:2. The wording step, which
ADR-0357 §4:5 leaves to a later decision and no build has, would word a text before its card shows
it, since §4:3 and ADR-0396 §5:2 have the card show the text the send carries; that is the later
decision's to settle.

### 5. The ticket's text

> **Normative.** A `run_approved` whose ticket holds a `send_text` call sends that call's text as a
> message of the work running the ticket, into the place the request records: the phases take it
> out of the round's calls as they take a `send_text` call (ADR-0356 §7:7), and code fills in the
> place and the words the request records (ADR-0361 §5:2).

> **Normative.** It runs only where ADR-0361 §5:3's checks hold, as for any ticket; where one fails,
> it runs nothing, saying why, and its ticket stays as ADR-0361 §5:7 leaves an unused one.

> **Normative.** Its place is checked again as it stands when the ticket runs: the place check admits
> the place the request records, for that text alone and whatever place list or places the work
> running the ticket holds (ADR-0350 §6:7, ADR-0361 §6:7, ADR-0364 §9:4), where that place's
> connection still takes a text message and is neither gone nor disconnected; otherwise the text is
> not sent, saying why, as ADR-0350 §6:7 refuses a place gone since a list was built.

> **Normative.** Every other message of the work running the ticket, its round's own and each other
> `send_text` call, keeps the place list and the places that work holds as merged.

> **Normative.** §5:3 admits the request's place to the place check alone: it puts no place on a
> work's place list and makes no text a reply, which stays as ADR-0397 §6:3 and ADR-0407 §8:5 have
> it.

> **Normative.** The check and the mark run on it as on every call run under a ticket, when it runs,
> the place's audience read then (ADR-0396 §3:1), the check for its tapper's voice alone as ADR-0407
> §10:1 has it; this decision adds no rule to either.

> **Normative.** A ticket's text that a check then leaves needing another yes runs nothing and comes
> back as every ticket's call that needs another yes does.

> **Normative.** It is claimed by the step §6:2 names and finished as every message is (ADR-0306
> §6:4), and its work records it as it records a `send_text` call's message, what it contributes
> carrying its tapper's voice alone, as ADR-0407 §10:2 has every ticket's call's contribution.

### 6. The record and the spend

> **Normative.** `ActivationEffect` admits a message's effect that carries a ticket, the request whose
> ticket it spends; a message's effect still carries no question part and no request, and a call's
> effect keeps every rule it has.

> **Normative.** `PlanStore` gains a member that claims a message under a ticket, in one indivisible
> step, in this order: the stop and the id, as `claim_activation_effect` decides them; the ticket, as
> `claim_ticket_call` decides it, answering `not_granted`, `used`, `void` or `expired`; and otherwise
> it writes the message's record, carrying no outcome and no position, marks the ticket used by it,
> and answers `claimed`.

> **Normative.** That member runs no duplicate backstop and never answers `already_done`: a message
> carries no capability or values digest for the backstop to compare (ADR-0306 §6:2).

> **Normative.** It refuses with `PlanningError`, writing nothing, an effect that is a call, a message
> naming no ticket, one carrying an outcome, a reason, a position, or a home or score no write may
> carry (ADR-0386 §6, ADR-0393 §2:3), one whose id is held, one whose ticket's call is not a
> `send_text`, and one whose place is not the place that request records.

> **Normative.** `claim_activation_effect` and `claim_ticket_call` keep refusing a message's effect
> that carries a ticket.

> **Normative.** A store bound to a sight answers the member as it answers `claim_ticket_call`: the
> claim's own checks read every record, and the record it writes is held by its sight's activation
> (ADR-0383 §7:4, §7:11).

> **Normative.** `RequestedCall` gains the place §3:1 records, left out of a dump where it is unset,
> so every request already stored reads and is stored as it was.

> **Normative.** The member, the two type changes and the conformance suite's cases for each land as
> one triad (`CONTRIBUTING.md` → "Adding a Protocol"), with the canonical fake, the in-memory store
> and `SqlitePlanStore` as its primary production implementation (ADR-0137 §2).

Exact names are the triad's, as ADR-0361 §8:1 left its own: `RequestedCall.place` and
`PlanStore.claim_ticket_message` are this draft's suggestions. A new member, not a widened
`claim_ticket_call`: the call's member keeps its backstop, its `deliberate_repeat` and its refusal of
a message, and every existing case of its suite stands, while the text's step has none of the
three.

### 7. The store's label, and the undo

> **Normative.** `SqlitePlanStore`'s label advances from 25 to 26: a build reading 25 refuses a
> request's place as extra and a message carrying a ticket, so it must refuse a file at 26 at the
> open (ADR-0326 §5:3), as versions 14 and 17 did.

> **Normative.** A file at 25 is upgraded in place by the label alone, every record carried as it
> stands (ADR-0326 §4:1, §4:4): no stored request holds a `send_text` call and no stored message
> carries a ticket. The step ships ADR-0326 §4:2's test.

> **Normative.** `PlanExport.schema_version` advances, as it did for each earlier change to a record
> it carries; `PROTOCOL_VERSION` advances where a changed shape is one the wire carries (ADR-0124
> §9), which the triad's lane checks.

> **Normative.** Undoing the build is ADR-0326 §5:4's restore of the deploy's backup, as for every
> schema change; the build adds no mode and no count.

### 8. What a person sees

Under ADR-0407 a text reaches a card with the default lines. A work that holds anyone's voice, as
after a web search or in a forward the owner sends (ADR-0407 §4:4, §6:2), falls short on a
`send_text` at its bar of weak, save a reply, which runs under its kind's reply line at none
(ADR-0397 §6, ADR-0407 §8:5); ADR-0407 §15's third row has that text not sent until this decision
is built. An owner's line on `send_text` that asks, or sets a bar above a voice's strength, brings
one too. From this decision's build such a text runs nothing; the work asks with
`request_approval`, which anyone's voice may call (ADR-0407 §8:2), and the owner gets one card, on the line where its audience allows and always on the panel (ADR-0396 §5:3), naming where
the text goes ("Telegram") and showing the exact text. A text into a hub chat conversation is not
asked, and stays not sent, saying why, as ADR-0405 has every text today; a reply into the
conversation the work came from needs no card. A no or an expiry sends nothing. A yes lets the approval's work send that text, once, into that place: if the place's
connection is gone or disconnected by then, it is not sent, saying why; if a line changed, the check
decides as it stands, and a text that now needs another yes is not sent until it gets one; a place
whose audience changed is checked against the mark as every call under a ticket is (ADR-0396 §4:7).
Where both the mark and the first card ask, the one card answers both (ADR-0392 §2:7).

### 9. The build cut

> **Normative.** Three lanes, in this order, each briefed after the one before it has merged (ADR-0137
> §4:1): **A**, the triad of §6 with the store step of §7 (`core/`, `ai_assistant/testing/`,
> `planning/`, `tests/`); **B**, in `orchestration/`, running a ticket's text (§5); and **C**, in
> `orchestration/`, asking for one and its card (§2 to §4).

> **Normative.** No build lets `request_approval` carry a `send_text` call before lane B has merged,
> so no ticket is granted for a text that no build can run.

Lane B changes nothing a person sees: no request holds a text until lane C. Lane C's build is this
decision's build, from which ADR-0405 §1:1 ends on its own terms.

### 10. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0321,
> ADR-0350, ADR-0356, ADR-0361, ADR-0364, ADR-0391, ADR-0397, ADR-0402 and ADR-0405 and in a dated
> header note on each, under
> ADR-0070 and ADR-0082, preserving their ratified bodies. They take effect on this ADR's
> ratification.

ADR-0405 §5's table, clause by clause:

| ADR-0405 §5's row, for a `send_text` call alone | From this decision's build |
| --- | --- |
| ADR-0397 §3:6's first sentence | Its own text again: asked through `request_approval` as any call (§2:1) |
| ADR-0397 §5:4's first limb, "from the decision §2 of ADR-0405 names" | This decision's build (§2:2) |
| ADR-0397 §3:1, §3:5, §5:3's and §6:8's "takes the first card"; ADR-0391 §6:5's "takes ADR-0367 §5:3's card" | Their own text again (§2:1) |
| ADR-0397 §9's taking of ADR-0392 §9's row on `_call_message` | Built by §2 to §6 |
| ADR-0397 §10's "The rest is `orchestration/`'s", for §3:6 | Stays as ADR-0405 §2 corrected it: §6 and §7 name the `core` and `planning/` changes |
| ADR-0397's Consequences, "A text needing a yes comes to the owner on a card" | True of this decision's build (§8) |

Its own replacements:

| Clause | Becomes |
| --- | --- |
| ADR-0405 §1:2's first sentence, in "`send_text` stays a capability never asked about", "planning refuses a `request_approval` whose call is one" and "no work could use it by a card" | From this decision's build, §2:2; "the authorizer asks no card for one" stands (§2:3) |
| ADR-0361 §2:6, §2:8 | In the additions alone: a requested `send_text` records its place (§3:1), and sameness compares it (§3:4) |
| ADR-0361 §2:11; ADR-0321 §2:5, §2:7 | In the additions alone: a `send_text`'s exact line shows its place's kind and the text it carries (§4:1, §4:2), which §2:7's test reads as the arguments the call sends |
| ADR-0361 §8:1, §8:2 | In the additions alone: a message's effect may name a ticket, and `PlanStore` claims a text under one (§6) |
| ADR-0356 §7:7, §7:8 | In the additions alone: a text run under a ticket goes into its request's place, checked again (§5:3), and is claimed by §6:2's step, its record naming the ticket |
| ADR-0350 §6:7's *and into none off it*; ADR-0361 §6:7's *into places on that list alone*; ADR-0364 §9:4's *still send only where*; ADR-0402 §5:1's *an approval's work's place list* | In the addition alone: the text a ticket holds also goes into the place its request records, checked again as it stands (§5:3); every other message keeps the list (§5:4) |

Read through and standing: ADR-0405 §1:1, which ends at this decision's build on its own terms, §1:3
and §2; ADR-0396 §4:4, §4:7, §4:8, whose "once a text can be asked about at all" is this decision's
build, §5 and §6; ADR-0392 §2, §4, §5's owner's words (its reading in the corpus's terms being ADR-0407 §15's third
row) and §10's "`send_text` asked about as any call"; ADR-0397 §3:7; ADR-0361 §2:2 to §2:5, §2:10,
§5; ADR-0367 §5:5; ADR-0391 §3:3; ADR-0326 §4, §5; ADR-0407 §6:2 and §8:2, under which a forward's
work the owner sends may ask, so ADR-0405 §7's "a forward's work asking" is no longer open; ADR-0407
§8:3, whose exception for a `send_text` call is ADR-0405 §1's and ends with it at this decision's
build; and ADR-0407 §10 and §12, §12 naming this decision.

### 11. What this decision leaves to others

> **Normative.** This decision may not be cited to settle any matter the list below leaves to
> another.

- How a call comes to need a yes, and for whom a ticket's call is checked: ADR-0407 §3 and §10 and
  the decisions that govern every call (§1:3).
- A card naming a place well enough to tell two places of one kind apart on every surface it is
  shown on, such as two hub chat conversations, so that a text into one can be asked (§3:6).
- The wording step (ADR-0357 §4:5).

### 12. Whose each point is

The owner's: that a text is asked on a card inside this redo ("I like all of your picks", to the
question the Authorization quotes), and the worked case of ADR-0392 §5. **Everything else is the
coordinator's proposal under delegated ratification, not an owner ruling**: §1 to §11, the card's
words among them. To show the owner: the card's words (§4) and what a person sees (§8).

## Consequences

- The owner's worked case runs to its first card: a text the work falls short on reaches the
  person on one card, which shows where it goes and its exact text, and a yes sends it once.
- A model has one rule for every call that needs a yes, a text included.
- Building it costs a `core` type change, a `PlanStore` member with its triad, a plan-store label and
  three lanes; undoing it is a restore.
- A card names a place by its kind alone, so only a text into a kind's one place is asked; a text
  into a hub chat conversation is not asked, as today, until a name tells conversations apart on
  the line and the panel (§3:6, §11).

## Alternatives considered

- **The authorizer asking the first card for a text by itself.** Rejected (§2): a second route to a
  card, and a card with no `why`.
- **Widening `claim_ticket_call` to take a message.** Rejected (§6): its backstop, its repeat mark
  and its refusal of a message are the call's, and its suite would change under every existing case.
- **A call record beside the message, or a second `send_text` declaration that takes a place.**
  Set aside by ADR-0405 §6 (against ADR-0306 §2:7, ADR-0361 §5:4); not revisited.
- **Rewriting the request's `connection` to the place.** `send_text`'s schema admits an `L` label
  alone, and `RequestedCall` checks its values against it; a place beside the values keeps the call
  the call the model wrote.
- **Naming a hub chat conversation by its kind, as where it was asked, or by when it started.** The
  first names every conversation alike (§3:7); the second does too on the line and the panel, which
  show no conversation; the third is no name a person chose.
- **Holding a text whose place's audience widened after the yes.** Not taken: ADR-0396 §4:7 passes
  the mark for every call under a ticket its person answered, and §1:3 adds nothing to it.
