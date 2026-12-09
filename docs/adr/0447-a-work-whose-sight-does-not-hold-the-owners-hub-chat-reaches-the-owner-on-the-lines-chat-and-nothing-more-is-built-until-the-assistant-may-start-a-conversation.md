# 447. A work whose sight does not hold the owner's hub chat reaches the owner on the line's chat, and nothing more is built until the assistant may start a conversation

- Status: Proposed
- Date: 2026-12-09
- Scope: the decision ADR-0445 §15 owes, on a text into an owner's hub chat conversation the
  work's sight does not hold. It records the owner's ruling of 2026-12-09 that such a work reaches
  the owner on Telegram only for now. It states its status and scope (§1), the ruling and what
  follows from it (§2), the rule that stands (§3), what ADR-0445 said was owed (§4), what a later
  design must answer (§5), what changes against `main` (§6), earlier decisions (§7), what it leaves
  (§8) and whose each point is (§9).
- Authorization: the owner's answer of 2026-12-09, quoted verbatim with the question as it was put
  (§9); the owner's two answers of 2026-12-09 that ADR-0445 §16 quotes, cited from there; and the
  coordinator's reading of what follows from them, given to the lane that wrote this decision,
  which the coordinator assigned 0447 (§9). The work is owner-directed and under no milestone (the
  owner, 2026-12-06: "do the one build, no milestone needed"). **Every rule here that is not the
  owner's quoted answer is the coordinator's ruling, and every wording this decision's own** (§9),
  for the coordinator to ratify or turn back.
- **A decision only, and it builds nothing.** It changes no Protocol, type, field, store, stored
  shape, wire frame or code, and no lane follows from it.
- **Supersedes nothing.** It amends the unmarked text of ADR-0445 that said a write was owed, and
  adds a dated header note to ADR-0309 that changes no decision (§4, §7).

## Context

The owner ruled on 2026-12-09 that a work started by an event, a stranger or a shared chat may send
a message into the owner's own chat, checked like any other send (ADR-0445 §3, §16). ADR-0445 §3:4
kept what the merged decisions give: a hub chat conversation a work's sight does not hold is not
listed to it, and a text into one is not written. Its §15 said that write was "owed by a decision
and a lane of their own" before the build's deploy, and its §12 ended §3:4 "with the decision §15
owes".

This decision's lane wrote two designs for that write. In the first, a single hub chat entry led to
the owner's most recently active conversation. In the second, the entry opened a new conversation
for the work. A pre-review of the second found that the third limb of ADR-0307 §11's row on
ADR-0293 §6:10, §6:11 and §10:4, recorded on ADR-0293's header, still holds: "until the timers and
proactivity milestone ... the assistant starts no conversation".

- ADR-0307 is converted from proposal #2723, which the owner accepted on 2026-10-11 and whose content
  they ruled in a pass over it (its Authorization). Its own text says which of its clauses record a
  ruling, and it does not state its §11 row as ruled.
- No later decision has lifted that limb.
- A conversation opened for a text a model chose to send is what that limb postpones.

The coordinator put the choice to the owner, and the owner answered (§2, §9).

## Decision

We will record the owner's ruling that an event's or a stranger's work reaches the owner on
Telegram only for now. Nothing will be built for a text into an owner's hub chat conversation the
work's sight does not hold. ADR-0445 §3:4 and the rule that the assistant starts no conversation
both stand. Such a work reaches the owner through the line's chat, and a stranger's work also
through its own origin.

### 1. Status and scope

> **Normative.** This decision builds nothing: no lane follows from it, and there is no lane PS.

> **Normative.** §2 to §4 hold from this decision's merge, for the length of the build and after
> it, until a decision on the assistant starting a conversation, the timers and proactivity
> milestone ADR-0307 §11 names.

### 2. The owner's ruling, and what follows from it

> **Normative.** For the length of the build, and until a decision on the assistant starting a
> conversation, no write and no listing is built for a text into an owner's hub chat conversation
> the work's sight does not hold. ADR-0445 §3:4 stands and does not end with a lane of this build;
> before PT-b's merge, from which ADR-0445 §3:4 holds, what it states rests on ADR-0387 §3:2 and
> §4:3, which stand.

> **Normative.** Such a work reaches the owner through the line's chat where the line is
> connected, a text into it checked by the checks the hub builds for every text when it is sent
> (for the length of the build, ADR-0445 §5:2). A stranger's work also reaches the owner by
> replying into its own origin, written outside the filter as one of its own places (ADR-0387
> §3:1).

> **Normative.** Where the line is not connected, such a work reaches the owner in no chat, save a
> stranger's work in its own origin, and a hub chat conversation the work's sight holds through a
> message it sees by its score.

> **Normative.** From the sight by stamps, as ADR-0442 §9:2 has it, an informational event's work
> holds an owner's hub chat conversation only through a message of it its sight sees by its score,
> and is listed and writes into no other (ADR-0445 §13's row 21). That stands, by this ruling,
> until the same decision.

§2:4 is read from the merged text of ADR-0442 and ADR-0445, not from PI-a's code, which is not on
`main`.

**"Telegram only"**, the owner's words, is read as no new route into the hub chat: the routes into
it that `main` builds, a stranger's reply into its own origin and a conversation the work's sight
holds, stay as built. That reading is the coordinator's.

**The line's path**, read on `main` at `0288cb18a`, from the code, and not run:

- `Engine._shown_connections` lists the line's chat wherever the line is wired, marked
  disconnected where its connection is not active (`Engine._line_connected`). It gives it a writer
  only where the connection is active (`Engine._place_target`, `TelegramWriter.for_place`).
- `AuthorizingStage._message` admits a text into it as a place the work was shown. The text is
  sorted (`_sorted_text`) and checked as any text is.
- `PhasePath._written` claims the text's effect record through the plan store bound to the work's
  sight, which refuses no claim by sight. `TelegramWriter.deliver` then sends the text, refusing
  only a chat other than the line's. No conversation store is on that path, and nothing on it
  refuses by sight.
- Where the connection is not active, `PhasePath._target` finds no writer for the line, so
  `PhasePath._written` writes nothing and the text comes back not done.
- Where the line is not wired, it is not listed at all.

A stranger's reply into its origin goes through `ChatWriter._store_for`'s unbound case
(`ActivationState.owns`). An event's own place takes no text (ADR-0307 §3:8, ADR-0445 §5:3). This
matches ADR-0445 §3's note and its §13's row 4, which carry the same mark: read from the code, not
run. Whether the check lets a given text through on the line, for a given work and score, was not
run either.

### 3. The rule that stands

> **Normative.** The third limb of ADR-0307 §11's row on ADR-0293 §6:10, §6:11 and §10:4, as
> ADR-0293's header records it, stands untouched: until the timers and proactivity milestone, the
> assistant starts no conversation.

ADR-0293 §6:11 reads "The assistant may start a conversation, with its first message, when nothing
existing fits, and that conversation is shown on 'my devices'". ADR-0293 §10:4 has "the assistant
starting a conversation" arrive with the phases. ADR-0307's row postpones both in its third limb.

Its first two limbs were lifted in substance by later decisions, read only this far:

- **The first limb**, "a message goes only into the place the input came from". ADR-0364 §9:3 lets
  a work send a text into any connection it was shown that takes one, lifting "the one-place rule of
  ADR-0306 §4:7", on which ADR-0307 §3:1 rests.
- **The second limb**, "an activation whose place takes no message writes none". ADR-0445 §3:1 and
  §3:3, from PT-b, with its record on ADR-0309 §5:6, offer an event's work the owner's chats as
  places to send into.

Neither lift is recorded on ADR-0293's header. That gap is older than this decision and is not this
decision's ([#4130](https://github.com/leonapivato/ai-assistant/issues/4130)). This decision rules on
the third limb alone.

### 4. What ADR-0445 said was owed

> **Normative.** This decision is the decision ADR-0445 §15 owes and that ADR-0445 §12's row on
> §3:4 names. It builds nothing, and ADR-0445 §3:4 does not end with it.

ADR-0445 §1:2's *save §3:4* says nothing of when §3:4 ends, so it stays true with §3:4 now holding
past the build. ADR-0445 §3:4 holds from PT-b's merge (ADR-0445 §1:2). Before that, what it states
rests on ADR-0387 §3:2 and §4:3, which this decision leaves standing (§2:1). ADR-0445 §3:4 itself
also stays true. What changes meaning is ADR-0445's unmarked text, which is read to say what a
marked clause means and never supplies an obligation (ADR-0089 §3:1). The affected passages are:

- §12's row on §3:4;
- §15's item on the write ("owed by a decision and a lane of their own ... before the build's
  deploy");
- §3's note, where it calls delivering the write owed;
- §14's row on ADR-0309, where it says "until the decision §15 owes is built";
- the Consequence *What the owner's ruling still lacks*.

No decision of ADR-0445 changes, and a reader acting on its marked clauses acts as before. So the
record is an amendment, not a supersession (ADR-0070 §1). It is written on ADR-0445's `Status` line,
which carries no leading token, and in an appended dated note (ADR-0082 §1, §2).

The record ADR-0445 wrote on ADR-0309 is that decision's header text, not a clause of ADR-0309, so no
record is owed on ADR-0309 (ADR-0082 §1). It says an event's work's write waits "until the decision
ADR-0445 §15 owes is built", and that decision is this one, which builds nothing. So a dated header
note on ADR-0309, which changes no decision (ADR-0070 §1), says so.

### 5. What a later design must answer

These notes are for the design of the assistant starting a conversation. They are not rulings.
They are the findings of the pre-review of this decision's second design:

- **The claim before the start.** A conversation started for a message is part of that message's
  effect. A message is claimed before it runs, under the stop (ADR-0306 §5:2, §5:4). Starting the
  conversation before the claim runs part of the effect outside the stop, and claiming first fixes
  the effect record's place before the conversation exists.
- **The standing rule.** ADR-0293 §6:11 as ADR-0307 postpones it (§3). An act in a medium comes
  from a device, with no model involved (ADR-0292 §4:5), so a start a model's call causes is no such
  act.
- **The audience of later texts.** A later text into a conversation the work made reads that
  conversation's own settings, which the owner can set once it exists, and from PO-d the check of a
  send reads them (ADR-0444 §2:5, §5:2). A check made against a conversation not yet made would not
  hold for it.
- **Which store starts the conversation.** Three candidates, each with a problem:
  - The unbound store: no other write is made outside the filter for a work (ADR-0387 §3:2, §7:4).
  - A store bound to the owner's sight: only the engine's members make that sight (ADR-0383 §9:2,
    as ADR-0385 left it).
  - The work's bound store: it holds no device row (`ConversationStore.bound`), so a conversation
    shown on "my devices" would rest on nothing its contract gives.

### 6. What changes against `main`

Nothing is built, so nothing a work does moves. Each row is read in production composition, with
one person admitted. "V" means read on `main` at `0288cb18a` or in the merged text; "U" means not
verified.

| Row | Case | What a text there does | Rests on | V/U |
| --- | --- | --- | --- | --- |
| 1 | An event's or a stranger's work, and the line's chat, connected | Listed; a text checked and sent | §2:2; ADR-0445 §5:2 | Read from the code, not run |
| 2 | The same, the line not connected | Listed disconnected; a text not done | §2:3 | V by reading |
| 3 | A stranger's work, and its own origin | Checked and written outside the filter | §2:2; ADR-0387 §3:1 | V |
| 4 | An event's or a stranger's work, and an owner's hub chat conversation its sight does not hold | Not listed; were one named, not written (ADR-0445 §13's row 20) | §2:1; ADR-0445 §3:4 | V by reading production's withholding stores |
| 5 | An informational event's work, from PI-a, and an owner's hub chat conversation | As row 4 (ADR-0445 §13's row 21) | §2:4 | ADR-0442 §9:2, read from the text, not PI-a's code |
| 6 | An owner's hub chat conversation the work's sight holds through a message it sees | Listed and written through the bound store, as on `main` | ADR-0387 §3:2, §4:3 | V |

### 7. Relationship to earlier decisions

> **Normative.** This numbered draft records its amendment on the status line of ADR-0445 and in a
> dated header note there, and adds a dated header note to ADR-0309 that changes no decision,
> atomically with this ADR under ADR-0070 and ADR-0082, preserving their ratified bodies; the
> amendment takes effect on this ADR's ratification.

| Clause | How this decision reads or applies it | Where |
| --- | --- | --- |
| ADR-0445 §12's row on §3:4, §15's item on the write, §3's note, §14's row on ADR-0309 and the Consequence *What the owner's ruling still lacks* | **Amended**: the owed decision is this one, and it builds nothing | §4 |
| ADR-0445 §1:2, §3:4, §5:2, §13's rows 4, 20 and 21 | Stand, and are applied | §2, §4 |
| ADR-0307 §11's row on ADR-0293 §6:10, §6:11 and §10:4, in its third limb, *the assistant starts no conversation*, as ADR-0293's header records it | Stands untouched: the rule that stands; its first two limbs were lifted in substance by ADR-0364 §9:3 and by ADR-0445 §3:1 and §3:3, unrecorded on ADR-0293 ([#4130](https://github.com/leonapivato/ai-assistant/issues/4130)) | §3 |
| ADR-0445's header record on ADR-0309 | Read: the decision it waits for is this one; a dated header note on ADR-0309 says so | §4 |
| ADR-0387 §3:1, §3:2, §4:3; ADR-0383 §8:2, §9:1; ADR-0442 §9:2; ADR-0364 §3:2, §3:5; ADR-0293 §2:2 | Stand: nothing here writes or lists outside them | §2 |
| ADR-0306 §5:2, §5:4; ADR-0292 §4:5; ADR-0444 §2:5, §5:2; ADR-0385 | Read, for §5's notes | §5 |
| ADR-0089 §3:1; ADR-0070 §1, §4; ADR-0082 §1, §2 | Applied: an amendment of unmarked text, recorded on the line and in a note | §4 |

ADR-0445 takes the record because a reader of its §12 and §15 would look for a lane, and expect
§3:4 to end, before the build's deploy. No other sentence becomes false (ADR-0082 §1).

### 8. What this decision leaves to others

- **The owner, at the design of the assistant starting a conversation** (the timers and
  proactivity milestone):
  - whether the assistant may open a conversation;
  - where a message from an event's or a stranger's work should land on the page;
  - whether such a message may join a conversation the owner is in.

  §5 lists what that design must answer.
- **The owner**: whether a work that is no person's may raise a confirmation request (ADR-0441
  §6:2 stands until then).
- **The owner**: the case where the line is not connected, in which such a work reaches the owner in
  no chat but a stranger's own origin and a conversation its sight holds (§2:3). It was not in the
  question put to the owner (§9).
- **The decision that admits a second person**: another person's chat as a send target.
- [#3918](https://github.com/leonapivato/ai-assistant/issues/3918) stays open.
- [#4130](https://github.com/leonapivato/ai-assistant/issues/4130): recording on ADR-0293's header
  that ADR-0307's postponement was lifted in its first two limbs (§3).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rulings do not name.

### 9. Whose each point is

**The owner's, verbatim.** On 2026-12-09 the coordinator told the owner of the rule in §3:1 and of
the pre-review's other three findings. The coordinator said that the owner's "Yes, checked" is already
met on the line's chat and in a stranger's own origin, and that what is missing is only the hub's
page and command-line chat. The coordinator then put: "Should an event's or a stranger's work reach
you on Telegram only for now: 'Yes, Telegram only' (my pick), or 'No, build it now'?" The owner,
2026-12-09: **"Yes, Telegram only"**.

What that answer rules, and no more: an event's or a stranger's work reaches the owner on Telegram
only for now, and nothing is built now for the hub's chat. The owner's earlier answers of
2026-12-09, "Yes, checked" and "Yes, replace it", are as ADR-0445 §16 quotes them.

The case where the line is not connected was not in the question put to the owner. The coordinator
told the owner of it only after the ruling, in the message reporting this decision's rewrite:
"Where Telegram is not connected, such a work reaches you in no chat." It is left to the owner
(§8).

**The coordinator's rulings**, given on 2026-12-09, reading what follows from the owner's answer:

- §1:1, there being no lane PS;
- §1:2's ending at the decision on the assistant starting a conversation, the owner having said
  "for now";
- §2:1 to §2:4, including that a stranger's origin is also a way to the owner;
- the reading of "Telegram only" as no new route into the hub chat (§2's note);
- §3, the third limb of ADR-0307's row as the rule that stands;
- the dated note on ADR-0309 (§4's note), widening the lane's fence for it;
- §4, this decision being the one ADR-0445 §15 owes;
- §5's four findings as notes for that design, not rulings;
- §8's points left to the owner;
- the alternatives.

**The lane's findings:**

- the pre-review's four findings (§5), on the lane's second design;
- the earlier four, on its first design: the checks read a place when the text is authorized; a
  listing must turn on nothing a store holds; the most recently active conversation can be one a
  stranger's device shows; ADR-0364 §3:2 names no entry for a connection as a whole.

**This decision's own:** every wording; §2's note on the line's path; §4's note on the record's
form; §6's rows; and §7.

## Consequences

- An event's work, a stranger's work and any other work whose sight does not hold the owner's hub
  chat conversations reaches the owner on the line's chat where it is connected. A stranger's work
  also reaches the owner in its own origin.
- Where the line is not connected, such a work reaches the owner in no chat, save a stranger's work
  in its own origin and a conversation its sight holds through a message it sees. From the sight by
  stamps, as ADR-0442 §9:2 has it, that includes an informational event's work, which on `main`
  before PI-a writes into the owner's hub chat conversations.
- Nothing is built, and nothing is shown or written differently from `main` as PI-a and ADR-0445
  leave it.
- **Revisit** at the decision on the assistant starting a conversation (§5, §8).

## Alternatives considered

- **A new conversation opened for the work's text (this decision's second text, withdrawn).** It is
  what ADR-0307's row postpones: the assistant starting a conversation, with no device asking. It
  also left the claim, the audience of later texts and the store that starts the conversation each
  against a merged clause (§5).
- **The owner's most recently active conversation (this decision's first text, withdrawn).** It
  can be a conversation a stranger's device is showing, and the checks would have read another
  place than the one written.
- **A write-only store handle.** A Protocol change, needing its own decision first, and it collides
  with the sight by stamps' changes to the same Protocol. It also writes into a conversation
  someone has to choose, which is the same question as above.
