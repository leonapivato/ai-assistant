# 397. The check runs for everyone in a work's say at its level, a shortfall asks on one first card, a stranger in the say caps what a work reads, its tools stay at its ceiling, and a reply goes under its place's reply line

- Status: Partially superseded by ADR-0402 (§2:4's *an approval's outcome's* and §6:6's *and for ADR-0391 §6:4*, each for an outcome a tap made: its work carries its tapper's authority and its reply is checked as ADR-0391 §6:1 has every reply) and ADR-0403 (§2:4's *an approval's outcome's* and §6:6, each as ADR-0402 left it for an expiry: an expiry starts no work) and ADR-0405 (§3:6's first sentence; §5:4's first limb, *from §7's switch*; §3:1, §3:5, §5:3's and §6:8's *takes the first card*; §9's taking of ADR-0392 §9's row on `_call_message`; §10's *The rest is `orchestration/`'s*, for §3:6; each for a `send_text` call alone: one that needs a yes is not sent and no one is asked, until a later decision gives a ticket a message) and ADR-0407 (§2:2, in anyone at the work's level; §2's table and §4, whole; §6:3, in the addition alone, a task's place list; §7:4's first event; §7:6's *§2 to §6*) and ADR-0408 (§3:6's first sentence; §3:1, §3:5, §5:3's and §6:8's *takes the first card*; §5:4's first limb; §9's taking of ADR-0392 §9's row on `_call_message`; each for a `send_text` call as ADR-0405 left it: from ADR-0408's build such a call is asked through `request_approval` as any call is, its request recording its place and its ticket spent by its message) and ADR-0411 (§6:3, in *only where it is a reply*, and §6:6, each for a person's work and a text into a place that is that person's own: the line its kind declares covers such a text at none, a reply or not) and ADR-0412 (§3:6's second sentence, for a round's own message the check of a send holds: it comes back to planning) and ADR-0406 (§2:2's *each other person its say names*, for a work that carries an unidentified sender's authority and no person's: the check runs for anyone alone; §2:6's *only where the check ran for one alone*: a ruling also names the made grant a run for anyone's voice allowed the call resting on) and ADR-0413 (§3:1 and §3:2: a confirmation request to the requesters who could make the call at confirmed, an approve giving confirmed) and ADR-0414 (§5:1 and §5:2: the tools a work is shown are chosen by their stamps) and ADR-0415 (§6:1 and §6:2: a reply is a kind of `send_text` whose starting rows let anyone, in the hub's table, in place of a reply line each kind of connection declares) and ADR-0444 (§6:4's *and its mark*, from the way out's swap: no message is checked against a mark)
- Date: 2026-11-29
- Scope: decision D4 of milestone 23, "Every place has an audience, and sends are checked"
  (acceptance [#3798](https://github.com/leonapivato/ai-assistant/issues/3798), batch
  [#3800](https://github.com/leonapivato/ai-assistant/issues/3800)), the first of the two decisions
  that finish its authority half: the check. For a hub that admits the owner alone, it decides the
  check for everyone in a work's say at the level of its context, and the authority a forward's or
  relayed work carries for every reader of it (§2); the first card, and its joining with ADR-0396's
  request (§3); the read ceiling, and the sight made again after a re-run (§4); the tool list at
  the ceiling (§5); the reply line (§6); and its count and switch (§7). §8 says where ADR-0398
  joins, §9 what this decision does to earlier ones, §10 the `core` changes, §11 a build cut, §12
  the open issues on this ground, §13 what it leaves, and §14 whose each point is.
- Authorization: the owner's words, verbatim. On 2026-11-29, "Yes, agreed", to "Do you agree this
  scope for milestone 23?", the scope being what #3798 records, put with seven picks of the
  coordinator's, which that answer accepted and nothing more. On 2026-11-29, "continue through m23
  without me, im going to sleep, use you best judgment", the delegation under which the coordinator
  ratifies this decision without showing it first. And the sentences of theirs that ADR-0391 and
  ADR-0392 quote, copied in §14. The owner ruled nothing about how the outcomes join, the card's
  bar, the sight's remaking, the reply line's form or the count: every rule below is **the
  coordinator's proposal under delegated ratification, not an owner ruling** (§14). The coordinator
  assigned 0397 and ratifies it, under that delegation, once its reviews are green.
- **Contract-surface decision; a decision only.** This document changes no Protocol, type, field
  or code. It decides a `core` constructor, a check run's value, a wire-carried entry and a
  member's documented listing (§10), so it takes the adversarial and the architecture review.
  Building it is a breaking change under golden rule 5.
- **Partially supersedes** ADR-0376 (§3:1, §3:2, §4:2 and §5:1, each in the addition alone),
  ADR-0382 (§2:1, in *stays outside the check*) and ADR-0368 (§7:5, in the exception ADR-0382 added
  to it), as §9 records.
- Partially superseded: 2026-12-01 by [ADR-0402](0402-a-tap-is-an-input-from-the-person-who-tapped-at-the-level-the-tap-came-by.md) — for an approval's outcome a person's tap made, approving or denying, alone: §2:4, in "an approval's outcome's": its work's facts give it its tapper's authority (ADR-0402 §2:2). §6:6, in "and for ADR-0391 §6:4": its message there is a reply checked as ADR-0391 §6:1 has every reply (ADR-0402 §2:5). An expiry's work keeps both, and every other clause stands. This replacement takes effect on ratification of ADR-0402. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-01 by [ADR-0403](0403-an-expired-card-starts-no-work-and-its-card-alone-says-it-expired.md) — §2:4, in "an approval's outcome's", and §6:6, each as ADR-0402 left it for an expiry's work: an expiry starts no work, so they reach none (ADR-0403 §2:1). Every other clause stands. This replacement takes effect on ratification of ADR-0403. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-01 by [ADR-0405](0405-a-text-that-needs-a-yes-is-not-sent-and-asked-on-no-card-until-a-ticket-can-carry-a-message.md) — for a `send_text` call alone: §3:6's first sentence, and §3:1, §3:5, §5:3's and §6:8's *takes the first card*: from ADR-0397 §7:6's switch until the decision ADR-0405 §2 names, a `send_text` call that needs a yes is not sent and no one is asked, under the reasons as built (ADR-0405 §1:1). §5:4's first limb, *from §7's switch*: from the decision §2 of ADR-0405 names. §9's taking of ADR-0392 §9's row on `_call_message`, §10's *The rest is `orchestration/`'s* for §3:6, and the Consequences' text on a card: as ADR-0405 §2 has them. §3:6's second sentence and every other clause stand. This replacement takes effect on ratification of ADR-0405. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-02 by [ADR-0407](0407-a-works-authority-is-the-set-of-voices-whose-words-it-holds-each-checked-at-its-own-strength-a-fetch-is-an-ordinary-call-and-the-audience-alone-bounds-what-a-work-sees.md) — §2:2, in a member of anyone at the level of the work's context: anyone's voice is checked at none (ADR-0407 §3:3). §2's table, whole (ADR-0407 §15). §4, whole: the read ceiling goes (ADR-0407 §7). §6:3, in the addition alone: in a task's work, a message into a place on its place list (ADR-0350 §6:7) is also a reply (ADR-0407 §8:5). §7:4's first event is no longer written (ADR-0407 §16:3). §7:6's *§2 to §6*, without §4 and with ADR-0407 (ADR-0407 §16:1). Every other clause stands. This replacement takes effect on ratification of ADR-0407. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-02 by [ADR-0408](0408-a-text-that-needs-a-yes-is-asked-on-a-card-as-any-call-is-its-request-holding-the-place-it-goes-into-and-its-ticket-spent-by-the-texts-own-record.md) — for a `send_text` call, as ADR-0405 left each: §3:6's first sentence; §3:1, §3:5, §5:3's and §6:8's *takes the first card*; §5:4's first limb; and §9's taking of ADR-0392 §9's row on `_call_message`. From ADR-0408's build, ADR-0405's replacement of each ends: such a call is asked through `request_approval` as any call is, its request recording the place it goes into and its ticket spent by its own message (ADR-0408 §1:2, §2 to §6). §10's *The rest is `orchestration/`'s*, for §3:6, stays as ADR-0405 §2 corrected it (ADR-0408 §6, §7). Every other clause stands. This replacement takes effect on ratification of ADR-0408. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-02 by [ADR-0411](0411-a-persons-work-may-write-into-that-persons-own-place-at-no-authority-whatever-voices-it-holds.md) — §6:3, in *only where it is a reply (ADR-0391 §6:1) into a place of its kind, one of the places `places_inputs_came_from` reads for the work*: in a person's work, the line also covers a text into a place of its kind that is that person's own, at none, whatever voices the work holds (ADR-0411 §2:3); for every other text it stands (ADR-0411 §3). §6:6: where the asking work's place is the tapper's own, ADR-0411 §2:3 covers the message; elsewhere it stands. Every other clause stands, §6:5 among them. This replacement takes effect on ratification of ADR-0411. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-03 by [ADR-0412](0412-privacy-is-who-may-see-a-thing-and-audience-who-will-see-a-place-a-work-starts-at-its-places-privacy-only-its-own-models-make-it-more-private-and-it-writes-only-where-its-privacy-covers-the-audience.md) — §3:6's second sentence, for a round's own message the check of a send holds alone: it comes back to planning as not sent, a further round being due (ADR-0412 §5:3); for every other ground it stands. Every other clause stands. This replacement takes effect on ratification of ADR-0412. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-03 by [ADR-0406](0406-a-work-sheds-only-what-would-lower-it-anyones-voice-is-the-lowest-and-a-work-that-is-no-persons-is-checked-as-anyone-alone.md) — §2:2's *each other person its say names*, for a work that carries an unidentified sender's authority and no person's: the check runs once for each call, for a member of anyone at none, whatever else the work's voices hold (ADR-0406 §4:1, as ADR-0368 §7:2 has it). §2:6's *only where the check ran for one alone*: where the check allows a call and a run for anyone's voice allowed it resting on a made grant, the ruling names that grant, whatever other runs the check made (ADR-0406 §4:3); otherwise §2:6 stands. Every other clause stands. This replacement takes effect on ratification of ADR-0406. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-04 by [ADR-0413](0413-a-voice-is-a-speaker-at-a-sureness-always-ask-is-the-same-check-at-confirmed-a-trusted-entitys-voice-is-skipped-and-a-model-may-lower-its-requester.md) — §3:1, *to the person whose authority the work carries*: to the requesters who could make the call at confirmed (ADR-0413 §4:2). §3:2, its bar and *as ADR-0367 §5:4 has a shortfall's card*: an approve gives confirmed, and answering it requires the confirmer at normal, so the request is shown and answered only where the confirmer stands at normal (ADR-0413 §4:3, §4:8). Every other clause stands. This replacement takes effect on ratification of ADR-0413. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-05 by [ADR-0414](0414-every-block-a-model-is-shown-has-a-stamp-privacy-is-the-viewers-of-every-hold-widening-and-vouching-are-calls-and-a-record-has-holders-in-place-of-a-home.md) — §5:1 and §5:2: the capabilities, connections and people a work is shown are chosen by their stamps, not weighed for its ceiling's authority: a tool is shown at the start only where its stamp would change nothing about the activation as it starts, and an activation may look for any other (ADR-0414 §15:3, §15:6). Every other clause stands. This replacement takes effect on ratification of ADR-0414. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-06 by [ADR-0415](0415-a-permission-is-a-row-a-tool-sorts-each-call-into-a-kind-whose-table-holds-each-speakers-least-sureness-and-its-audience-and-every-tool-is-the-hubs-for-now.md) — §6:1 and §6:2: a reply into the place the request came from is a kind of `send_text` whose starting rows let anyone, held in the hub's table, in place of a reply line each kind of connection declares (ADR-0415 §5:7, §6:12). Every other clause stands. This replacement takes effect on ratification of ADR-0415. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-08 by [ADR-0444](0444-for-the-length-of-the-build-the-way-out-is-cut-in-five-and-reads-what-adr-0420s-way-out-leaves-open.md) — §6:4's *and its mark*: from the way out's swap a message is checked on privacy as every call is and against no mark (ADR-0420 §4:1, §4:8). Every other clause stands. This replacement takes effect on ratification of ADR-0444 and binds from the merge of the way out's swap, its PO-d (ADR-0444 §2:5); until then the clause stands as built. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0391 §3:2 runs the check for everyone in a work's say, at the level of its context, and §3:4
caps what a work reads by the same say; §6 brings every reply under a reply line. ADR-0392 §2 asks
two things of a call in order and sends a shortfall on the first to one card, §4 fixes the tools a
work is shown at its ceiling, and §6 gives words no one is established for a stranger's say.
ADR-0395 put a say and a level on every text and on the activation's state, and left to this half's
checking decision what code then does with them (ADR-0395 §7). That ground is two decisions: this
one, and ADR-0398, which retires the stand-in, adds the re-run's grounds and decides a task's fetch.

**The code today** (`origin/main` at `d2112ad9b`). `check_runs_for` in
`orchestration/work_facts.py` runs the check for the work's facts at its sureness, and for no one
where its input is not its sender's own words or is relayed. `_decided` in
`orchestration/authorizer.py` refuses a call where any run is not done, and `_yes_needed` asks a
shortfall's card of the work's person. `_outside_the_check` keeps a `text` into an input's place,
and an approval's work's message where the request was asked, outside the check (ADR-0367 §4:7,
ADR-0382 §2:1); the round's own message is checked by its place alone; and `_call_message` sends
no `text` that needs a yes (`_MESSAGE_NOT_ASKED`). The offered set is weighed for the check's
subject, and `Sight.of_work` makes a sight from a work's facts and senders.

**Words.** A say, a stranger, the relay mark and a reply are ADR-0391's; the first card, the second
card and a work's ceiling ADR-0392's; a level, the level of a work's context and the stand-in
ADR-0371's; a line, a grant, a limit, a bar, the check and a card ADR-0367's; an outcome ADR-0379's;
a sight and a bound ADR-0383's; a request and a ticket ADR-0361's; the mark and a send ADR-0370's
and ADR-0396's. A **run** of the check is its outcome for one it runs for (ADR-0379 §3:2). A bare
section reference, such as §2:4, is to this decision.

## Decision

We will check every call for everyone in its work's say at the level of its context, ask one
first card of the work's person where it falls short, cap what a work reads by a stranger in its
say, keep its tools at its ceiling, check every reply under its place's reply line, and count all
of it before it decides.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision rules a hub that admits the owner alone (ADR-0393 §1:2). It admits
> no one, and another person in a say, a group, or the second card to anyone but the work's person
> is milestone 24's.

> **Normative.** Nothing in it changes what the running hub reads, shows, offers, allows, asks or
> sends until §7's switch.

### 2. The check for everyone in a work's say

> **Normative.** For each round authorizing takes, the check reads the say and the level of
> context the activation's state holds when authorizing takes it (ADR-0395 §5:1), once for every
> call of that round. A call run under a ticket reads neither: it is checked for its tapper alone,
> at the tap's level (ADR-0367 §5:5, ADR-0392 §2:3).

> **Normative.** The check runs for each call, at the level of the work's context (ADR-0371
> §6:2, ADR-0391 §3:2), once for each of these: each person whose authority the work carries
> (ADR-0368 §2:2) and each other person its say names; and a member of anyone alone, where the work
> carries an unidentified sender's authority (ADR-0368 §7:2) or its say holds a stranger.

> **Normative.** A forward's input, and one holding words no medium establishes, carries the
> authority ADR-0392 §6:4 gives its author: `started` and `joined` in `orchestration/work_facts.py`
> record it so in the work's facts, and the stranger such words add reaches the check through the
> say alone (ADR-0395 §5:1, §5:4), never through the facts. A relay mark changes no fact (ADR-0368
> §2:4).

> **Normative.** A work whose facts give no authority, an approval's outcome's, a signal's or
> upkeep's, stays as ADR-0368 §7:5 and ADR-0392 §6:5 rule it, its replies as §6:5 has them.

> **Normative.** A call's runs decide it in this order, the first that applies deciding: not done,
> asking no one, where a limit covers it, or no grant covers it, for one whose authority the work
> carries (ADR-0367 §4:2, ADR-0392 §3:1); the **first card** (§3), where a run for one whose
> authority the work carries is a shortfall (ADR-0379 §2:5), or a run for another in the say is
> not done or needs a yes (ADR-0391 §3:3, ADR-0392 §2:2, §2:3); the second card, where a run for
> one whose authority the work carries is *needs a yes: a grant allows with approval* (ADR-0379
> §2:4, ADR-0392 §2:4); and allowed otherwise.

> **Normative.** A ruling names a made grant only where the check ran for one alone (ADR-0379
> §4:1), as built, so ADR-0021 §5's floor still sends a disclosing call to its person's yes in a
> work whose say holds a stranger.

> **Normative.** `persons_authority` in `orchestration/work_facts.py`, and every reader built on
> it, reads a forward's or a relayed input's work as carrying the authority ADR-0392 §6:4 gives its
> author, and a task such a work sets takes that author as its author (ADR-0368 §6:1); the stranger
> such words add reaches each of them through the say alone (ADR-0395 §5:1, §5:4).

For one owner the work kinds come to this:

| Work | Say | Level of context | The check runs for | A call that falls short |
| --- | --- | --- | --- | --- |
| The owner's own words, nothing outside | The owner's | Its sureness | The owner | As today |
| The same, after a web search | The owner's (findings add no one) | Weak | The owner, at weak | A bar of normal: the first card (OUT-03); a bar of weak runs (OUT-02) |
| A forward, or a paste its model marks relayed | The owner's with a stranger | None | The owner at none, and a member of anyone | Every bar above none: the first card (OUT-06, as amended) |
| An unidentified sender's | A stranger's | None | A member of anyone | Not done, no one asked (ADR-0368 §7:4), as today |
| A task's | Its instruction's | Its instruction's | Its author, and anyone where its say holds a stranger | The first card, to its author |

At none only grants to anyone apply (ADR-0367 §5:2), so in a forward's work the owner's own run
falls short of every grant naming them, and its first card's bar is §3:2's: at least weak, and
normal for a call whose covering grants all sit at normal. §2:5 joins several runs,
which ADR-0379 §8 left open: a limit or a missing grant for the work's own person is never carded,
another's shortfall or asking grant is (ADR-0391 §3:3), and a second card is for the work's own
person's asking grant, coming on the first card's ticket where both are needed (ADR-0392 §2:5).
§2:7 changes one thing a person sees: today a task a forward's or relayed work sets has no author,
as that work carries none; from §7's switch its author is the owner and its instruction's say holds
the stranger (ADR-0395 §3), so a reminder it sends asks the first card when it fires.

### 3. The first card

> **Normative.** The first card is ADR-0367 §5:3's card: the call comes back as ADR-0361 §2:4 has
> one ruled to need the person, and is asked through `request_approval` as one request for its
> exact call (ADR-0361 §2:6), to the person whose authority the work carries, where the work is
> that person's (ADR-0368 §9:5). In a work that is no person's the call is not done, saying why
> (ADR-0368 §7:4).

> **Normative.** Its bar is the least level at which a grant covering the call applies for that
> person (ADR-0379 §2:5, ADR-0367 §5:1, §5:2), whichever ground asked it, and it is offered and
> answered only as ADR-0367 §5:4 has a shortfall's card.

> **Normative.** It shows what ADR-0361 §2:11's card shows, as built, and nothing more: no line
> names which text lowered the work or who else is in its say.

> **Normative.** A yes grants a ticket for the one exact call, used once (ADR-0361 §5:1), and
> raises nothing: neither the work's say, its level, its mark, nor any record's score, say or
> level (ADR-0368 §2:5, ADR-0391 §8:1, ADR-0396 §6:1).

> **Normative.** Where a call needs both the first card and the mark's yes, the two are one
> request and one card (ADR-0392 §2:7, ADR-0396 §7:1), coming back under the check's reason
> (ADR-0396 §4:4); a tap answers it only at §3:2's bar, and its ticket passes the mark (ADR-0396
> §4:7).

> **Normative.** A `send_text` call that needs a yes is asked through `request_approval` as any
> call is (ADR-0392 §9's row on `_call_message`, ADR-0396 §4:8). A round's own message, which no
> card can carry, is never asked about: one that needs a yes is not sent, saying why.

> **Normative.** Where the second check names a person other than the work's own, the call stays
> not done as `_yes_needed` builds it; the second card to that person joins there, with ADR-0367
> §16's approvals change, when a second person is admitted (ADR-0392 §10).

The card is milestone 19's. One email after a search is one card, as today: the shortfall, the
mark's yes and ADR-0021 §5's floor ride one request.

### 4. The read ceiling

> **Normative.** A work's sight has, beside the bounds ADR-0383 §6:4 and §6:5 give it, a person
> bound for each person in its say and an anyone bound where its say holds a stranger (ADR-0391
> §3:4), and `Sight.of_work` takes the work's say to make them.

> **Normative.** Code makes a work's sight again, as the meet of the sight it had and the one its
> facts and say now give (ADR-0383 §6:6), at each step at which ADR-0395 §5:1 or §5:4 changes the
> work's say, and before any read the work makes after it.

> **Normative.** Nothing a work was shown before its sight narrowed is taken out of its context,
> and its mark keeps it (ADR-0391 §3:5); only its later reads are bounded.

> **Normative.** An anyone bound sees what ADR-0383 §6:2 and ADR-0393 §6:1 give it: a record
> scored anyone, where sight by score decides, and otherwise nothing; a work still sees its own
> records (ADR-0383 §7:4).

> **Normative.** A producer reading for an ended work, and a run of upkeep, read by the sights
> ADR-0383 §6:7 and §6:8 give, which this decision does not change.

> **Normative.** Where a work re-ran, its sight is made again from its inputs and the say its
> second pass counts, not met with the sight its first pass held (ADR-0391 §8:4, ADR-0383 §6:6), at
> ADR-0398 §4:6's second pass.

An unidentified sender's work already has an anyone bound for its sender (ADR-0383 §6:4), so
nothing changes for it: in a chat set to anyone it is shown what was said there (ADR-0393 §6:2),
and elsewhere nothing of the owner's. A forward's work, or one whose model marked a paste relayed,
reads from then on as such a sender's does (ADR-0391 §12, ADR-0392 §6's note).

### 5. The tool list at the ceiling

> **Normative.** The capabilities offered to a work, its Connections section and its People
> section (ADR-0368 §8:1 to §8:3) are weighed for the work's ceiling (ADR-0392 §4:1): for each
> one whose authority it carries, as §2:3 records it, at its sureness, with no one else in its say
> counted; never for the check's subject.

> **Normative.** They are fixed when its first round is briefed and do not change for the work
> (ADR-0368 §8:1): a fall in its level or its say hides nothing and shows nothing (ADR-0392 §4:3).

> **Normative.** A call on a shown tool that the work no longer reaches takes the first card, in a
> person's work, and is not done, saying why, in any other (ADR-0392 §4:3, ADR-0368 §7:4); a call
> on a tool not shown is still checked (ADR-0368 §8:5).

> **Normative.** `send_text` is a tool a work's authority could use by a card as any tool is
> (ADR-0392 §4:2), from §7's switch; `request_approval` stays one never asked about (ADR-0361
> §2:9).

So a forward's work is shown its author's tools (ADR-0392 §6's note), and a search hides nothing.

### 6. The reply line

> **Normative.** Each kind of connection declares in code, in its `ConnectionKind`, a reply line
> or none (ADR-0391 §6:2, §6:3): the system's own chat and the line's chat a reply line at a bar of
> none; the schedule, the approvals, each account kind, a person's own mailbox among them, and a
> kind no `ConnectionKind` declares, none.

> **Normative.** A reply line is a default line: who, anyone; action, the `text` capability; no
> thing; how, allowed; its kind's bar; no condition. It is held by its kind's declaration and not
> the store, has no identifier, and is named in no ruling (ADR-0376 §3:3, ADR-0379 §4:2).

> **Normative.** A reply line covers a call only where it is a reply (ADR-0391 §6:1) into a place
> of its kind, one of the places `places_inputs_came_from` reads for the work, and is weighed beside
> every other line as ADR-0379 §2 weighs a default line, so a limit still covers a reply (ADR-0379
> §2:2).

> **Normative.** The check runs on a round's own message as on a `send_text` call into the place
> it names, and on every `send_text` call, so no message is outside the check (ADR-0391 §6:1); its
> place and its mark are checked as built and as ADR-0396 has them.

> **Normative.** In a work whose facts give no authority, the check runs for a reply alone as for
> a member of anyone at none (ADR-0391 §6:4), and every other call stays as ADR-0368 §7:5 rules it.

> **Normative.** In an approval's work, a message into a place an input of the asking activation
> came from (ADR-0382 §2:1) is a reply for this section and for ADR-0391 §6:4, in place of staying
> outside the check; ADR-0382 §2:2 to §2:5 stand.

> **Normative.** `permission_lines` lists each reply line as the default line of the kind that
> declares it, its entry carrying that kind in place of a tool's id (ADR-0376 §4:2, §5:1).

> **Normative.** A reply no line covers is not done, saying why (ADR-0391 §6:5); one a line covers
> but for its bar takes the first card where it is a call, and is not sent where it is a round's
> own message (§3:6).

Every place an input comes from today is the system's own chat or the line's chat, so every reply
goes at any level and with any say, a forward's and an unidentified sender's included; only a limit
the owner made on `text` through that chat now stops one. With no thing, one line covers each place
of its kind (ADR-0376 §2:5), and a person changes it for one place by a line of their own (ADR-0376
§3:4). It replaces milestone 21's exemption at each site ADR-0391 §12 names: `_outside_the_check`
keeps nothing out, `CallCheckKind.OUTSIDE` is no longer written, and `could_use` reads a message
into an input's place as the reply line covers it. With §6:6, no message is outside the check.

### 7. The count, and the switch

> **Normative.** Whether this decision's check decides or only counts is one value of
> orchestration's, beside `SightMode`, ADR-0393 §7:1's mode, ADR-0394 §6:1's and ADR-0396 §9:1's
> and apart from each, fixed at construction by the composition root and read from no setting or
> running act; the build that adds it counts, and a later build switches it.

> **Normative.** While it counts, every call, message, read and offer runs as built, and code
> works out beside each call and each round's own message the outcome §2 and §6 would give it, from
> the say and level ADR-0395 §5 keeps.

> **Normative.** While it counts, code writes one log event for each call or round's own message
> whose worked-out outcome differs from the built one: the work's kind and bounds as ADR-0383 §11:2
> codes them; the tool; whether it is a reply; the say's kind (the owner, a stranger, or both); the
> sureness and the level of context, each by level; the built outcome (allowed, needs a yes, not
> done); the worked-out one (allowed; the first card on the level, on another in the say, or on
> both; the second card; not done; not done, no one to ask); and whether the mark's yes or a rule's
> yes is also needed.

> **Normative.** While it counts, code also writes one log event when a work's episode freezes
> where its say came to hold a stranger while its sight held no anyone bound: the step at which it
> did (its start, a run, a join, a relay mark) and how many reads its stages made after it, by
> store; and one when a work's first round is briefed where the ceiling would offer capabilities
> other than the built set: how many it would add and how many take away.

> **Normative.** The events carry no text, no person's words and no identifier, a place's
> included, and go to the hub's log alone, as ADR-0383 §11:3 has it; a call under a ticket writes
> none.

> **Normative.** The switch makes §2 to §6 decide together and changes nothing else. It lands in
> one build with ADR-0398's switch (ADR-0398 §2:1, §6:1), since ADR-0371 §10:1 retires the
> stand-in only once this check runs, and in a build that holds ADR-0394 §6's switch, so a re-run
> sheds what a work's story does not need before a fall in its level or say asks (ADR-0391 §8:3).

The evidence before the switch: no event of a work in a chat at the owner's own level that read no
outside content and holds no forward. An event after a search, a forward or a relay mark is what
the switch will newly ask, and the freezing event how much a capped sight would have kept back.

### 8. Where ADR-0398 joins

> **Normative.** This decision decides none of the following, each ADR-0398's, and each joins at
> the place named: the stand-in's retirement and what it takes with it (ADR-0398 §2), at §2:1's
> check, which runs at the level of the work's context for every call the stand-in reaches, and at
> §7's switch; what becomes of each built reader and writer of today's outside-content and relay
> marks but the readers for authority §2:2, §2:3 and §2:7 name (ADR-0398 §3), the card's line for a
> work that read outside content among them, on §3:3's card; the re-run's grounds from the say and
> the level (ADR-0398 §4), at the say and level §2:1 reads and at §4:6's sight; a task's fetch and
> an approval's work's (ADR-0398 §5), at §4:1's sight; and its count, beside §7's (ADR-0398 §6).

### 9. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0368,
> ADR-0376 and ADR-0382 and in a dated header note on each, atomically with this ADR under ADR-0070
> and ADR-0082, preserving their ratified bodies. They take effect on its ratification.

| Clause | Becomes |
| --- | --- |
| ADR-0376 §3:1, a tool's default grant | In the addition alone: a kind of connection also declares a default line, its reply line (§6:1, §6:2) |
| ADR-0376 §3:2, a default line covers calls through its tool alone | In the addition alone: a reply line covers a reply into a place of its kind alone, whichever call makes it (§6:3) |
| ADR-0376 §4:2, the lines `permission_lines` returns | In the addition alone: and each kind's reply line (§6:7) |
| ADR-0376 §5:1, a default line's entry | In the addition alone: a reply line's carries its kind in place of a tool's id (§6:7) |
| ADR-0382 §2:1, an approval's work's message outside the check | In *stays outside the check*: a reply, checked as ADR-0391 §6:4 has it; its place check stands (§6:6) |
| ADR-0368 §7:5's exception, as ADR-0382 widened it | In that addition: ADR-0391 §6:4, as ADR-0391 made it of the rest (§6:6) |

Taken, with nothing superseded: ADR-0379 §8's join of several runs (§2:5); the orchestration rows
of ADR-0391 §12 and §13 and ADR-0392 §9 and §10; ADR-0396 §4:6's and §4:8's limbs for the
authority decision; and #3796. Read through and standing: ADR-0367 §4:2, §5 and §12:1; ADR-0368
§2, §7, §8 and §9:5; ADR-0371 §6 and §10; ADR-0376 §2 and §3:3, §3:4; ADR-0379 §2, §4; ADR-0382
§2:2 to §2:5; ADR-0383 §6, §7:4, §11; ADR-0391 §3, §6, §8; ADR-0392 §2 to §6; ADR-0393 §6, §7;
ADR-0394 §6; ADR-0395 §2, §5, §7; ADR-0396 §4, §6, §7; ADR-0361 §2, §5:1; ADR-0021 §5.

### 10. The `core` changes building it would need

Named so the build is scoped, and made by none of this decision. Golden rule 5 makes each breaking.

- **`core/types.py`:** `Sight.of_work` taking the work's say (§4:1); `PermissionLineEntry`
  carrying a reply line's kind in place of a tool's id (§6:7). The say, and the say and level on the
  activation's state, are ADR-0395's. `CheckedFor` admits a member of anyone at a level above none,
  so §2:2 runs it at the level of the work's context (its validator refuses that today); `WorkFacts`
  and `CallCheck` are unchanged, and `CallCheckKind.OUTSIDE` stays a value, written by no build from
  the switch.
- **`core/protocols.py`:** `AssistantEngine.permission_lines`'s documented listing gaining the reply
  lines (§6:7), with its conformance suite. No new Protocol and no new member.
- **Labels:** `PROTOCOL_VERSION` once, for the entry (ADR-0124 §9:2). No store's format steps.

The rest is `orchestration/`'s, the mode's value fixed in `app/`. Every other name is the build's.

### 11. A build cut

An outline, in order, each with what it touches in `core`; the coordinator redraws it.

1. The entry, the constructor and the run (`types`: `PermissionLineEntry`, `Sight.of_work`,
   `CheckedFor`; `protocols`: `permission_lines`'s documentation; the wire step), after ADR-0395's
   first lane. Nothing lists a reply line or reads a say until the switch.
2. The check, counting (`orchestration/`, `app/`; no `core` change): the subject from the say and
   level, the join, the first card's bar, the reply lines weighed, the sight a stranger would cap,
   the ceiling's offer, and §7's events. After ADR-0395's keeping lane and ADR-0396's check.
3. Deploy, counting; read the events.
4. The switch (`orchestration/`, `app/`; no `core` change), with ADR-0398's, in a
   build holding ADR-0394's switch. Deploy.

### 12. Open issues on this ground

**#3796** is taken whole (§6:6); nothing changes for one owner, since every place it reaches is a
chat at a reply line's bar of none. **#2798, #2856, #2846, #2878, #3055, #3453, #3514, #3515,
#3516, #3560** are ADR-0398's: each reads today's outside-content or relay mark, and
none is settled by who the check runs for. **#3707** and **#3801** are no part of the check.

### 13. What this decision leaves to others

- **ADR-0398:** each point §8 names.
- **The owner:** every bar (ADR-0367 §4:4), among them the look-ups' and the search's, which decide
  how often a searching or a forward's work asks; a card that shows which text lowered the work
  (ADR-0392 §11); a member that changes a reply line in place (ADR-0376 §3:4).
- **Milestone 24:** another person or a group in a say; the second card to another person; a
  person's writing in another's work (ADR-0391 §3:7, §3:8).
- **The decision on event-started work:** a signal's work and whom it asks (ADR-0391 §4:3; #3798,
  choice 2).
- **The next prompt review:** the words of each reason a call comes back with, and how a model is
  told a call it was shown now takes a card.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 14. Whose each point is

The owner's: the milestone's scope and the delegation, in the words the Authorization quotes, and
these sentences, each as ADR-0391 §15 and ADR-0392 §12 record them. On the two checks, on which §2:5
and §3 rest: "I would frame it like this. The first check is can this tool even be called with the
current authority. Thats the card to the person whose work is currently be run. Then there is can
the tool even be run, which is the ask permission to x person. Right?". On a card, §3:4: "it should
cover one call". On a forward, §2:3: "A fowarded message should take on the authority of that
person, if its unverified, then it can be anyone". On the read ceiling, §4: "also its important
that it can only grow to the lowest write-time authority of all of its inputs." On the tool list,
§5, from ADR-0392 §5: "The model sees only the tools that are within the ceiling of authority for
that work." On a reply, §6: "I think the rule that a work can always answer its own sender where
the requied arrived is just wrong"; then "Yes, replace it". **Everything else is this decision's,
the coordinator's proposal under delegated ratification, not an owner ruling:** what the check
reads, a forward's facts, the join, the ruling's grant, and the readers for authority and a task's
author a forward's work sets (§2); the card's bar, what it shows, a text asked and where the second
card joins (§3); the sight's bounds, its remaking, the producer left as built and the sight after
a re-run (§4); the ceiling's reading (§5); the reply line's form and kinds, the round's
message checked, #3796 and the listing (§6); the mode, the events and the switch's order (§7); and
§8 to §13.

## Consequences

- For the owner on their own private chats, with no outside content, nothing changes: the check
  runs for them at their sureness, every reply goes under a bar of none, and their tools are as
  today.
- After a web search a call whose bar is normal asks on one card; after a forward or a relay mark
  every call whose bar is above none does, a memory look-up included, and the work reads what
  anyone may see. A forward no longer leaves a work unable to act.
- A text needing a yes comes to the owner on a card instead of being dropped, and an approval's
  outcome message is checked like every other message.
- Until the re-run sheds it, a stranger's say or a low level written into a chat's window or a
  story reaches later works there (#3798, choice 5), which is why the switch waits on the re-run.
- **Revisit** when a second person is admitted, if first cards become habit in a searching work,
  or once the owner rules ADR-0391 §10.

## Alternatives considered

- **The reply line as `send_text`'s default grant.** Set aside: a tool's default line covers every
  text into every place and cannot carry a kind's bar, and a round's own message is no tool's call.
- **Leaving reply lines out of `permission_lines`.** Set aside: ADR-0376 §4:2 lists every line that
  stands, and a line that decides calls unlisted is one the owner cannot find to limit.
- **A look-up that falls short refused rather than carded.** Set aside: ADR-0392 §2:2 and §6's note
  card every call its author may make; how often that asks is where the owner sets the bars.
- **Counting a capped read record by record.** Set aside: every store would read twice, and
  ADR-0393 §7's count already says what an anyone bound sees.
- **Switching apart from ADR-0398.** Set aside (§7:6).
