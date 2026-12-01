# 403. An expired card starts no work, and its card alone says it expired

- Status: Accepted
- Date: 2026-12-01
- Scope: an amending decision of milestone 23 (acceptance #3798, batch #3800), its authority half;
  it closes #3888.
- Authorization: the owner's words, verbatim, on 2026-12-01, on #3888. Offered an expiry's record
  counting at its request's level, the owner asked: "what if expired cards just dont start an
  activation?" The coordinator answered that it is simpler and better, named what is gained and lost,
  and asked: "Do you rule it so: an expired card starts no work — yes, or keep the work and count its
  record at the request's level?" The owner: "yes". That rule is the owner's; everything else is
  **the coordinator's working-out, not an owner ruling** (§9). The coordinator assigned 0403.
- **A decision only.** It changes no Protocol, type, member or stored format; it takes both reviews.
- **Partially supersedes** ADR-0361 (§3:4, §3:7, §5:9, §6:1, §6:4), ADR-0364 (§9:4), ADR-0368 (§3's
  and §7's tables, §4:1), ADR-0382 (§2:1, §3:1, §3:3, §4:3 to §4:5), ADR-0392 (§6:5), ADR-0395 (§3's
  table, §3:3), ADR-0396 (§5:5), ADR-0397 (§2:4, §6:6), ADR-0398 (§5:3) and ADR-0402 (§4:1), each
  for an expiry alone (§6).

## Context

ADR-0361 §3:7 has a request answered or expired start one activation, and §5:9 has an expiry's input
say so. ADR-0402 §4:1 leaves an expiry's work with no authority, at none, so its episode is stored at
none (ADR-0395 §5:6) and every later work shown it falls to none (ADR-0395 §5:1), asking a card for
every call above none from the switch (ADR-0397 §7:6). **What is built** (`main` at `df9be781e`):
`ApprovalsSensor.look` ends a pending request past its expiry, then pushes each outcome
`PlanStore.due_approval_outcomes` returns, an expiry among them, by `Engine._push_outcome`;
`ApprovalsSensor.settle_restart` pushes again one never admitted. `TelegramCards.refresh` edits each
card to its request's state, and the panel reads the store: neither waits on that work. A bare
section reference, such as §2:1, is to this decision.

## Decision

We will start no work when a card expires: the request ends expired, its card says so, and no more.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** It is built in or before the build in which ADR-0397 §7:6's switch lands, so every
> expiry's episode is one ADR-0401 §2 reads (§4).

### 2. The rule

> **Normative.** A request that ends *expired* starts no activation and makes no input: the sensor
> pushes it nowhere and marks no push for it, and no work is admitted for it, offered it or takes it.

> **Normative.** It still ends *expired* as ADR-0361 §3:5 has it, the sensor still waking at the
> earliest expiry to end it (ADR-0361 §3:4); each card is still edited, and the panel still shows
> it, as expired (ADR-0361 §4:5, §4:6); and it grants no ticket (ADR-0361 §5:9).

> **Normative.** After a restart, an expiry marked pushed whose activation was never admitted is not
> pushed again, and a request that ended *expired* while the hub was down is ended at start and
> pushed nowhere.

### 3. The joined case

> **Normative.** An expiry offers the work that asked nothing (ADR-0361 §6:4), having no input.

No work waits on an expiry: the asking work has acted (ADR-0361 §6:4) and its pass ended within its
deadline (ADR-0280 §5:1; `PHASES_TURN_BUDGET`); 24 hours on, only ADR-0349 §7:4's following forward,
by absorptions and takes unbroken for the whole day, could reach running work, and no clause needs it.

### 4. Records already written

> **Normative.** This decision changes and removes no stored episode: an expiry's episode written
> before its build keeps what ADR-0401 §2 gives it, its trigger lowering nothing (ADR-0401 §2:4).

### 5. What a person would see

The card, on the line and on the panel, says that the request expired, as today; the assistant sends
no message about it and keeps no episode of it.

### 6. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0361,
> ADR-0364, ADR-0368, ADR-0382, ADR-0392, ADR-0395, ADR-0396, ADR-0397, ADR-0398 and ADR-0402 and
> in a dated header note on each, under ADR-0070 and ADR-0082, preserving their ratified bodies.
> They take effect on this ADR's ratification.

| Clause, for an expiry alone | Becomes |
| --- | --- |
| ADR-0361 §3:4, "pushes each request answered or expired"; §3:7, "A request answered or expired starts one activation", and its two restart limbs | §2:1, §2:3: an answered request alone |
| ADR-0361 §5:9, "and its input says that the request expired" | §2:1: no input; "An expiry grants none" stands |
| ADR-0361 §6:1's "so it carries no authority" and §6:4's "and no authority", as ADR-0402 left them; §6:4's offer | §2:1, §3:1: no input to carry or offer |
| ADR-0382 §2:1, "or expired"; ADR-0396 §5:5, "and the approval's work's message telling the outcome" | §2:1: no work, so no message |
| ADR-0364 §9:4, "Their inputs carry no person's authority"; ADR-0368 §3's and §7's rows for an approval's outcome and §4:1's example; ADR-0382 §3:1, §3:3, §4:3's and §4:4's refusals and §4:5; ADR-0392 §6:5's and ADR-0397 §2:4's "an approval's outcome's"; ADR-0397 §6:6; ADR-0395 §3's row "An approval's outcome, as its own work's input" and §3:3's last sentence; ADR-0398 §5:3's last limb; each as ADR-0402 left it | §2:1: it reaches no work |
| ADR-0402 §4:1, "An expiry stays as built" | §2:1; ADR-0402 §9's item is settled (§8) |

Read through and standing: ADR-0361 §3:5, §4 and §5 but §5:9's input; ADR-0362 §4:5's edit of each
card after a start; ADR-0402 for a tap's outcome; every clause naming *expired* as a request's state
or a ticket's end; and, each now reaching an answered request alone, ADR-0361 §6:2, §6:3, §6:5 to
§6:7; ADR-0362 §5:1; ADR-0370 §3:1, §4:3; ADR-0372 §5:1; ADR-0383 §6:5; ADR-0387 §2:2, §2:4, §6:3;
ADR-0394 §2:1, §2:5; ADR-0396 §4:6; ADR-0398 §5:3's first limb; ADR-0401 §2:4.

### 7. A build note

An outline; the coordinator redraws it. One `orchestration/` lane: `ApprovalsSensor.look` and
`settle_restart` push an answered outcome alone; `approval_input`, `APPROVALS_DESCRIPTION` and
`APPROVALS_KIND` drop the expired outcome, the description's words routed as planning's text is. No
`core` type, member or stored format changes: `PlanStore.due_approval_outcomes` still returns an
expiry among the outcomes no push has marked, as `ApprovalRequest.outcome_due` reads it, and the
sensor reads past it, so it stays unmarked. Tests: an expiry ended and its card edited with no work
admitted, at a look and at a start, and one marked pushed but never admitted left so.

### 8. What this decision leaves

- **Open:** no work is shown a request's present state (Consequences, #3889).
- **Settled:** ADR-0402 §9's item for the owner: no expiry has a work to lower later works.

> **Normative.** This decision may not be cited to settle any matter the list above leaves open.

### 9. Whose each point is

The owner's, in the words the Authorization quotes: an expired card starts no work. **Everything
else is the coordinator's working-out, not an owner ruling**: the clauses read and narrowed, the
restart (§2:3), the build's place (§1:2), the joined case, the records and the build note.

## Consequences

- **Gained.** No expiry's work runs at none to lower later works, and an expiry costs no model pass.
- **Given up.** Where the request was asked, no message says it expired (ADR-0382 §2:1); the card
  alone does. **Nor is a later work told**: as built, a work shown the asking work's episode sees its
  `request_approval` result as written (ADR-0364 §10:1, `_FIELDS_AS_THEY_ARE`), and no look-up reads a
  request's present state; only an expiry's own input said it expired. Left open, undecided: #3889.

## Alternatives considered

- **Keep the work, its record at its request's level** (proposed on #3888): set aside by the ruling.
