# 406. A work sheds only what would lower it: anyone's voice is the lowest, a cut that holds it sheds nothing on the voices' ground, and a work that is no person's is checked as anyone alone

- Status: Proposed
- Date: 2026-12-03
- Scope: an amending decision of milestone 23's authority half (acceptance
  [#3798](https://github.com/leonapivato/ai-assistant/issues/3798), batch
  [#3800](https://github.com/leonapivato/ai-assistant/issues/3800)), answering
  [#3911](https://github.com/leonapivato/ai-assistant/issues/3911) (AUD-16) on the owner's rule of
  2026-12-03. It restates the voices' ground as what would lower a work (§2), says what kept words
  do to a work's voices (§3), how the check reads a work that holds anyone's voice (§4), that a
  stranger never needs a card (§5), the privacy side (§6), the cases a person meets (§7), the counts
  and the `core` changes (§8), its relationships (§9), a build cut (§10), what it leaves (§11) and
  whose each point is (§12).
- Authorization: the owner's words of 2026-12-03, quoted verbatim in §12. The rule, that anyone's
  voice is the lowest, and that a stranger never needs a card are the owner's; how the check reads
  a work that holds anyone's voice is the coordinator's inference, put to the owner and answered by
  the owner's fourth quote. Everything else is **this decision's own, not an owner ruling** (§12).
  The coordinator assigned 0406, reserved for #3911 by ADR-0407 §14. **Ratification:** the
  coordinator ratifies this decision under the owner's standing delegation of 2026-10-21 and the
  owner's answer of 2026-12-03 to "Shall I write ADR-0406 and build it before acceptance?": "Yes,
  and I agree, anyone must be the lowest, because if someone specific is lower, they can just act
  unidentified." The adversarial and the architecture review ran while it was `Proposed`, both
  green on one tree (`CONTRIBUTING.md` → "Finishing an ADR PR").
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, value, code,
  stored format, label or prompt. It decides what the re-run sheds (§2) and whom the check runs for
  (§4), so it takes the adversarial and the architecture review.
- **Partially supersedes** ADR-0391 (§8:3), ADR-0397 (§2:2, §2:6), ADR-0398 (§4:2), ADR-0407 (§3:2,
  §9:1, §14's paragraph on #3911, §15's table), ADR-0409 (§2:1) and ADR-0410 (§2:2), each in the
  scope §9 gives.

## Context

ADR-0407 is the voice model: a work holds every voice whose words it holds, each a person at a
strength or anyone, and the check runs once for each (§3:2). The re-run sheds, on the voices'
ground, a block holding a voice the work's cut does not: another person, anyone, or the same person
at a weaker strength (ADR-0409 §2:1, from ADR-0391 §8:3 and ADR-0398 §4:2).

**#3911.** In a chat the owner set to anyone, a sender the hub cannot identify writes. Its work's
own input holds anyone's voice alone. What the owner said in that chat names the owner, whom the
work's cut does not name unless its first pass links the owner's story (ADR-0409 §2:2), so the
work re-runs once and its second pass and planning are shown none of the owner's words there. The
switch lane pinned this as built. Keeping the words was tried and stopped: the owner then joins the
work's voices, the check runs for the owner too (`runs_for` in `orchestration/say_check.py`,
ADR-0397 §2:2), and two outcomes narrow. A limit the owner made naming themselves binds the
stranger's work. And a disclosing call that a made grant to anyone allows is not done, because a
ruling names a made grant only where the check ran for one alone (ADR-0397 §2:6, `rests_on` in
`worked_out`), so ADR-0021 §5's floor asks for a yes no one can be asked for in that work. The same
two narrowings already reach a stranger's work whose first pass links the owner's story, since the
link puts the owner in the cut and the work's voices.

**The owner's rule** (§12). A work re-runs on the voices' ground only where something in front of
it would lower its authority; anyone's voice is the lowest; a work that holds it cannot be lowered
further, so nothing is shed and nothing re-runs. The owner's reason that anyone is the lowest: "if
someone specific is lower, they can just act unidentified." ADR-0407 already holds the half of it
that grants give: a grant that applies to anyone applies to every person (§2:3, §2:4), so whatever
anyone's voice may do every person's may, with one exception, a limit a person made on themselves
(§14).

**What is built** (`main` `523cd52e0`), read for this decision:

- The cut's voices are `ActivationState.cut_said` in `orchestration/activation_state.py`: the work's
  own inputs' says and levels, its sureness, and what its first pass's links gave, in one fold.
  Each input that joins counts with them. A relay mark is left out of them (`_own_input_steps`).
- A block is below the cut on the people limb where its say names a person or holds a stranger the
  cut's does not (`say_below` in `orchestration/cut.py`), and on the strength limb where it names a
  person at a level below the cut's (`strength_below`). `TakenCut.below_on` reads both for the
  re-run, `Keeping.keeps` for every run after the cut, and `ChosenBy.puts_in_front` for what a work
  is shown without asking (ADR-0410 §2:2), against the own inputs' voices.
- `say_below` already reads whether the cut's say holds a stranger (`Say.stranger`), so "the cut's
  voices hold anyone's voice" is read off the code as built, from the moment the cut is taken.
- `runs_for` runs the check for each person whose authority the work would carry, anyone where it
  would carry an unidentified sender's, then each other person its say names, at the work's level
  of context, and anyone's voice at none. `worked_out` sets `rests_on`, the made grant a ruling
  names, only where there was one run (ADR-0397 §2:6).
- In a work that is no person's, every card is `NOT_DONE_NO_ONE_TO_ASK` (`worked_out`'s `asked`),
  and `request_approval` comes back refused (ADR-0361 §2:5).

**Words.** A **voice**, a work's **voices**, a **strength**, **anyone**, the **check**, a **grant**,
a **limit**, a **card**, the **first card**, the **cut**, a **block** and the **re-run** are
ADR-0407's. The owner's terms: **strength** is how sure the hub is of who is speaking; **authority**
is whose words steer a work, which gates calls; **privacy** is who may see a piece of content; the
**audience** is who will see what is written in a place (ADR-0412 §2). A work **no person's** is
ADR-0411 §2:1's. A bare section reference, such as §3:2, is to this decision.

## Decision

We will shed, on a work's one re-run, only what would lower its authority: where the cut's voices
hold anyone's voice, the lowest, nothing is below the cut on the voices' ground and nothing re-runs
on it. We will check a work that carries an unidentified sender's authority and no person's for
anyone alone, whatever else it holds, and let a ruling name the made grant the run for anyone's
voice rests on. A person's own limit keeps binding that person's own work.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision rules a hub that admits the owner alone (ADR-0407 §1:2), and changes
> nothing the running hub reads, shows, offers, allows, asks or sends before its build is deployed.

### 2. A work sheds only what would lower it

> **Normative.** Where the cut's voices (ADR-0409 §2:2) hold anyone's voice, no block is below the
> cut on the voices' ground, on any of its limbs: a block naming a person the cut's voices do not,
> one holding anyone's voice, and one naming a person at a strength below that person's in the cut
> are each kept, and the work does not re-run on that ground.

> **Normative.** Where the cut's voices hold no anyone's voice, the voices' ground stands as
> ADR-0409 §2 has it, each of its three limbs among it.

> **Normative.** Where a join brings anyone's voice into the cut's voices after the cut is taken
> (ADR-0409 §2:2's last limb), no block is below the cut on the voices' ground for every run after
> that join, and the join makes nothing re-run (ADR-0398 §4:5).

> **Normative.** ADR-0410 §2:2's choice reads the voices' ground as §2:1 has it: where the voices of
> a work's own inputs, taken with its sureness, hold anyone's voice, no item of ADR-0410 §2:1 is
> left out on that ground, and the work's starting privacy still decides whether it is put in front
> (ADR-0412 §3:5).

**Why this is the owner's rule.** A block is shed because keeping it would lower what the work may
do. Where the cut holds no anyone's voice, each limb names a real lowering: another person's words
bring the work to what both may do (ADR-0407 §3:2), a weaker voice of the same person to that
strength, and anyone's voice to what anyone may do. Where the cut holds anyone's voice, the work may
already do only what anyone may (§4 for a work that is no person's; §3's argument for a person's),
and no voice is below anyone's (ADR-0407 §2:3): another person's words, the same person's at any
strength, and more of anyone's each lower nothing. Two people neither of whom is lower than the
other is milestone 24's group decision, and §2:2 leaves it as built.

**Reading it.** "The cut's voices hold anyone's voice" is the cut's say holding a stranger
(`Say.stranger` on `ActivationState.cut_said`'s say), read where `TakenCut.below_on` and `Keeping`
read the cut's say today. A relay mark is not among the cut's voices (ADR-0409 §2:2 takes the own
inputs as recorded), so a work whose input a model marked relayed holds anyone's voice without its
cut holding it, and sheds as §2:2 has it.

**Every case for one person.** The cut holds anyone's voice in four cases. Only the first changes in
ordinary use.

| Case | Where anyone's voice comes from | What §2:1 changes |
| --- | --- | --- |
| An unidentified sender's work (#3911, AUD-16) | Its own input | The owner's words in front of it are kept: no re-run on the people limb. Its cut's level is `Sureness.NONE`, so the strength limb shed nothing there already |
| A forward of the owner's in their own chat | Its own input holds the forwarded words (ADR-0407 §4:2) | A block naming the owner at a strength below the cut's is kept. The people limb shed nothing there already: the owner and anyone are both in the cut |
| A request of the owner's whose first pass links a story holding anyone's voice (a web search, a forward, or an old record ADR-0409 §5:2 left anyone's) | The link (ADR-0409 §2:2) | The same as the forward |
| A request of the owner's that such an input joins after the cut | The join (§2:3) | The same, for every run after the join |

The last three change something only where a block names the owner at a strength below the cut's.
That needs a link the owner lowered to weak, since no kind gives weak (`_MOST_SURENESS` in
`core/channel_validation.py`, ADR-0409 §3). The owner's own chats with nothing from outside hold no
anyone's voice in their cut, and nothing in them changes.

### 3. What kept words do to a work's voices

> **Normative.** A block §2:1 keeps adds its voices to the work's voices, as every block put in
> front of a model does (ADR-0407 §3:1), and what the work writes carries them (ADR-0407 §4:5).

Two ways were open: (a) such a block's voices are not added to the work's voices; (b) they are
added, and the check reads a work holding anyone's voice as §4 has it, so adding them changes no
outcome. **This decision takes (b).** (a) would amend ADR-0407 §3:1, the owner's "everyone who
might have influenced the direction" (ADR-0407 §21, 02:20), and ADR-0395 §5:1's fold. It would
still leave a stranger's work that links the owner's story checked for the owner, because the
link's words are in the cut and not kept by §2:1, so §4:1 would be needed anyway. (b) needs §4:1 and
§4:3, which the case needs in any event, and amends nothing more.

**Adding them changes no outcome.** In a work that is no person's, §4:1 runs the check for anyone
alone, whatever its voices name. In a person's work holding anyone's voice, a kept block naming that
person at a weaker strength lowers that person's strength in the work (ADR-0407 §5:2), and no
outcome changes:

- A grant that applies to anyone applies to every person at every strength (ADR-0407 §2:3, §2:4).
  So where the run for anyone's voice allows a call, the person's run allows it at any strength,
  save where a limit covers it (ADR-0379 §2:2, §2:3).
- Where the run for anyone's voice does not allow it, the call takes the first card (ADR-0407
  §3:4), at a bar read for the person over every level (ADR-0397 §3:2), whatever the person's own
  run gives. The one exception is a person's run that refuses it, by a limit or by no grant.
- A limit and "no grant covers it" hold at every strength (ADR-0367 §3:2, ADR-0379 §2:6).

So the outcome of every call is the same at any strength of that person. The episode and what the
work writes carry the weaker strength with anyone's voice. A later work that does not continue
them sheds them on anyone's voice, as built.

### 4. The check in a work that holds anyone's voice

> **Normative.** In a work that carries an unidentified sender's authority and no person's
> (ADR-0368 §7:2), the check runs once for each call, for a member of anyone at none, whatever else
> the work's voices hold: no person its voices name is run for.

> **Normative.** In a person's work whose voices hold anyone's voice, the check runs for each of
> its voices as ADR-0407 §3:2 to §3:4 have it, and a limit naming that person still binds the work
> (ADR-0379 §2:2).

> **Normative.** Where the check allows a call and one of its runs was for anyone's voice and
> allowed it resting on a made grant (ADR-0379 §2:3, §2:8), the ruling names that grant (ADR-0379
> §4:1), whatever other runs the check made; otherwise a ruling names a made grant only where the
> check ran for one alone, as ADR-0397 §2:6 has it.

> **Normative.** Whom a shortfall asks, the first card and its bar, a tap, and a ticket's call
> checked for its tapper alone at the tap's strength stand as ADR-0397 §3, ADR-0402 and ADR-0407
> §10 have them.

**§4:1** is ADR-0368 §7:2 read again over ADR-0397 §2:2's addition: "For an unidentified sender,
the check runs for a member of anyone alone, so only grants to anyone apply." It is what #3911's
choice 3 wanted, reached by the owner's rule instead of a new exception. In such a work a grant to
anyone carries its call, a disclosing one among them (§4:3, ADR-0397 §2:6's one-alone limb), and
no limit naming a person binds it. A work that carries a person's authority and an unidentified
sender's together (a work of several senders, ADR-0368 §7:3) is not §4:1's. It stays as built (§11).

**A person's work.** The coordinator asked which outcomes would change in a person's work if the
run for anyone's voice alone decided. Walked over ADR-0407 §15's rows and the rows ADR-0409 §4,
ADR-0410 §5 and ADR-0411 §8 add to it: **no row changes**. Every row is read under the default
lines, every default line names anyone (ADR-0407 §2's note), and under them the run for anyone's
voice already decides (§3's argument). Two outcomes would change, and both come from a line a
person made:

1. **A disclosing call that a made grant to anyone allows.** Today the check runs twice, names no
   grant (ADR-0397 §2:6), and ADR-0021 §5's floor asks the person's yes. If anyone's run decided,
   it would be allowed, naming the grant. **Taken, by §4:3.** The lowest voice decides, and a
   stranger's work already runs that call (§4:1). The grant §4:3 names applies to anyone at none
   (ADR-0379 §2:3), so it applies to every voice the work holds (ADR-0407 §2:4).
2. **A call anyone may make that a limit naming the work's person covers.** Today it is not done
   (ADR-0379 §2:2, ADR-0392 §3:1). If anyone's run decided, it would be done. **Kept as built, by
   §4:2.** A limit a person made naming themselves is that person's setting on their own work, not
   a voice. ADR-0407 §14 already names it as the one exception to "what anyone may do, every person
   may do". It binds a work that is theirs because the work is theirs. The corpus says this without
   a new concept: a limit names a voice and covers it at every strength (ADR-0407 §2:4).

Taking the first amends ADR-0397 §2:6 and nothing else. ADR-0407 §8:4 still holds: with the default
lines `send_email` asks its person's yes. Only a grant to anyone the person made at none, which
already lets a stranger's work send, lets it go unasked.

### 5. A stranger never needs a card

> **Normative.** Nothing in this decision lets a work that is no person's write a card, to its
> sender or to any person.

This holds as built, and §5:1 rules nothing new. In a work that is no person's, a call that needs a
yes is not done, saying why: ADR-0368 §7:4, ADR-0397 §3:1, ADR-0407 §3:4 and §8:3, ADR-0411 §3:1,
and in code `worked_out`'s `NOT_DONE_NO_ONE_TO_ASK`. Its `request_approval` comes back refused
(ADR-0361 §2:5, ADR-0408 §2:4). A send beyond its mark is not done (ADR-0396 §4:5). ADR-0367 §6:3's
card to an account's person is for another person's work, and a second card to anyone but the
work's person is milestone 24's (ADR-0397 §1:2). No clause writes a card in a work that is no
person's.

### 6. The privacy side

This section rules nothing. The owner's sentence "if there's a story that has anyone's authority
and anyone privacy, then it should never need to be rerun since it cannot be lowered further" holds
as a consequence:

- **The voices' ground:** a cut holding anyone's voice has nothing below it (§2:1).
- **The audience's ground** retired: no work re-runs for having been shown a block its starting
  privacy does not admit (ADR-0412 §3:4).
- **Understanding's ask** re-runs only a person's work whose starting privacy is anyone or names
  another person; "Anywhere else the ask is read and nothing re-runs" (ADR-0412 §4:3). So an
  unidentified sender's work never re-runs.

A person's work at anyone's privacy that holds anyone's voice, such as the owner after a web search
in a chat they set to anyone, may still re-run on understanding's ask. That ask is the work's own
model choosing to be more private, the "raise the privacy" of the owner's own rule (§12, quote 3).
The voices and the audience never re-run it.

### 7. The cases a person meets

"As built" is `main` `523cd52e0`, read from the code named in the Context. "After" is this decision
built. A chat "set to anyone" is a place whose start level the owner set to anyone (ADR-0412 §6:2),
so what the owner says there may be seen by anyone.

| Case | As built | After |
| --- | --- | --- |
| A stranger in a chat set to anyone, continuing what the owner said there | Its first pass is shown the owner's words. Where the first pass links the owner's story, the cut names the owner, nothing re-runs, and the check also runs for the owner: a limit naming the owner binds, and a disclosing call a made grant to anyone allows is not done. Where it does not link, it re-runs once without the owner's words | The owner's words are kept on every pass, and nothing re-runs. It is checked as anyone alone: look-ups within what anyone may see, the web search, the forecast, the time and its reply run; every other write or send is not done, no one asked |
| A stranger there, on an unrelated subject | Its first pass is shown the owner's words; it re-runs once without them; checked as anyone alone | Kept, no re-run (one understanding pass); checked as anyone alone, the same calls run |
| A stranger there asking for something a grant to anyone allows, after the owner has spoken there | Re-run without the owner's words: allowed, a made grant named. Linked: a disclosing call is not done, and a limit naming the owner covering the call leaves it not done | Allowed, the grant named; no limit of the owner's binds it; nothing asks |
| The owner in their own chat continuing a web search (the request's story links the search) | The owner at normal and anyone. A block naming the owner at weak is shed with a re-run. Look-ups, the search and replies run; every other write or send asks the first card; a disclosing call a made grant to anyone allows asks the owner's yes | The same, save: a block naming the owner at weak is kept, with no re-run; and that disclosing call is allowed, the grant named. A limit naming the owner still binds |
| The owner's unrelated request after a web search | The search's episode and reply hold anyone's voice and are shed: one re-run, then the owner at normal alone; nothing asks | The same: the cut holds no anyone's voice |
| The owner on a weak link | The cut is the owner at weak; nothing is below it on strength; a call at a bar of normal asks the first card | The same |
| A forward of the owner's in their own chat | The owner at normal and anyone. A block, or an item shown without asking, naming the owner at weak is shed or left out | Kept and shown; the calls as in the web-search row |
| The owner's own chat, nothing from outside | The owner at normal alone; nothing re-runs; nothing asks | The same |

Each "As built" cell was read from `say_below`, `strength_below`, `TakenCut.below_on`,
`ChosenBy.puts_in_front` (`orchestration/cut.py`), `ActivationState.cut_said`, `runs_for` and
`worked_out` (`orchestration/say_check.py`), and the policy's disclosure floor (`decide` in
`permissions/policy.py`). Two "As built" cells hold only where the person made a line: a grant to
anyone covering a disclosing tool, or a limit naming the owner. The default lines make neither.

### 8. The counts, the mode and the `core` changes

> **Normative.** This decision adds no mode, no count and no event field: it decides from its
> build's deploy under the modes that already decide (`SAY_CHECK_MODE`, `CUT_MODE`, ADR-0409 §7:2),
> and `reading_grounds_reran` and `say_check_counted` are written as built.

**No count,** for ADR-0412 §12's reason. Nothing live can meet the stranger's case until a place is
set wider than its audience, which is the owner's act, and the coordinator reports none is
(ADR-0412's Context). The person's-work changes need a block naming the owner at weak, which needs
a link the owner lowered, or a grant to anyone the owner made covering a disclosing tool.

> **Normative.** No build of this decision is deployed before the coordinator has rehearsed it on a
> copy of the live store and read there: the owner's private chats unchanged, with no re-run where
> there was none and the same calls asked; in a chat set to anyone, an unidentified sender's work
> continuing what the owner said there and one on an unrelated subject, each keeping the owner's
> words with no re-run (no `reading_grounds_reran` naming the say); and that sender's calls checked
> as anyone alone.

> **Normative.** Before that deploy the coordinator reads the copy's links and made lines, and
> where a link is set below normal or a grant to anyone a person made covers a disclosing tool, the
> deploy waits for the coordinator's planning.

**`core`:** none. No Protocol, type, field or value changes; `Say.stranger`, `CheckedFor` and
`WouldCarry` serve as they stand. **Labels and stored formats:** none; nothing stored is written
differently in form. **Prompts:** no `*.txt` changes; no model is told anything new.

### 9. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0391,
> ADR-0397, ADR-0398, ADR-0407, ADR-0409 and ADR-0410 and in a dated header note on each,
> atomically with this ADR under ADR-0070 and ADR-0082, preserving their ratified bodies. The
> replacements take effect on this ADR's ratification.

| Clause | Becomes |
| --- | --- |
| ADR-0391 §8:3, ADR-0398 §4:2, ADR-0409 §2:1: a block below the cut on the voices' ground | Save where the cut's voices hold anyone's voice: then no block is below it on that ground (§2:1, §2:3) |
| ADR-0407 §9:1, the voices' ground it names, and its prose "a block naming a person, or holding anyone's voice, that neither the work's story nor its own inputs hold is shed" | The same, read through §2 |
| ADR-0407 §3:2, the check runs once for each of the work's voices; ADR-0397 §2:2, *each other person its say names* | For a work that carries an unidentified sender's authority and no person's: for anyone alone (§4:1) |
| ADR-0397 §2:6, a ruling names a made grant *only where the check ran for one alone* | Or where a run for anyone's voice allowed resting on one (§4:3) |
| ADR-0407 §14's paragraph on #3911, *does not dissolve* | Answered by this decision (§2, §4) |
| ADR-0407 §15's table | Rows added (§7) |
| ADR-0410 §2:2, the voices' ground it reads | As §2:1 has it (§2:4) |

**Read through and standing:** ADR-0367 §3:2; ADR-0368 §7:2, §7:3, §7:4; ADR-0379 §2, §4; ADR-0392
§3:1; ADR-0396 §4:5; ADR-0397 §2:5, §3; ADR-0398 §4:5, §4:6; ADR-0402; ADR-0404 §2; ADR-0407 §2:3,
§2:4, §3:1, §3:3, §3:4, §4:5, §5:2, §8, §10; ADR-0409 §2:2 to §2:6; ADR-0410 §2:1, §2:3; ADR-0411;
ADR-0412 §3:4, §3:5, §4:3, §4:5, §9:1. ADR-0412 restates no part of the voices' ground: §9:1 leaves
it, and §4:5 reads it through.

**Acceptance (#3798).** The as-built line "What was said in a place is seen by who was there, on the
first pass" becomes, once this decision is built: *What was said in a place is seen by who was
there. In a chat the owner set to anyone, an unidentified sender's work is shown what was said
there that anyone may see, the owner's own words included, on every pass, and nothing re-runs on
their account; it may still do only what anyone may.*

### 10. A build cut

One lane, `orchestration/`, by the one-subsystem rule: the cut and the place the check's runs are
chosen are both there. The coordinator redraws it.

1. `orchestration/cut.py`: §2. One test of whether the cut's say holds a stranger, read by
   `TakenCut.below_on`, `Keeping.keeps` and `ChosenBy.puts_in_front` before either limb
   (`say_below`, `strength_below`). The switch lane's test pinning #3911 as built is inverted.
2. `orchestration/say_check.py`: §4:1 in `runs_for` (a work carrying an unidentified sender's
   authority and no person's runs for anyone alone); §4:3 in `worked_out`'s `rests_on`. The
   authorizer's `_decided_by` docstring follows.
3. Tests under `tests/orchestration/` for each row of §7.
4. The rehearsal on a copy (§8), then the deploy.

`Closes #3911` belongs to that build's PR, not to this decision's.

### 11. What this decision leaves to others

- **Milestone 24:** two people in a cut neither of whom is lower than the other (the group
  decision, §2:2); a work carrying a person's authority and an unidentified sender's together
  (ADR-0368 §7:3), which §4:1 does not reach; a strength per person in a stored text (ADR-0407
  §5:4).
- **The owner's prompt review:** how a work that holds anyone's voice is told so, if at all; and
  what an unidentified sender's work is told about the owner's words it is now shown.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 12. Whose each point is

The owner's words, verbatim, from the conversation of 2026-12-03, about 15:45 to 16:00 UTC, in
order:

| # | The owner's words | Context |
| --- | --- | --- |
| 1 | "3911, why should a strangers voice not be carried by mine? If my previous message is not private at all, then it's fine for it to steer it, right or no?" | Opening #3911 |
| 2 | "Why can't we treat this like other cases, why is this different?" | To the coordinator's fix that kept the words and counted the owner's voice, with a side effect and a cost |
| 3 | "a strangers voice is the lowest right, so they should never need to get a card, does that hold. Also for the re-run, i thought that it only re-runs if its current work would raise the privacy/lower the authority of the story it's connected to, if it has other voices, and the story overall score wouldn't change, then the re-run doesn't have to go, does this make sense? So if there's a story that has anyone's authority and anyone privacy, then it should never need to be rerun since it cannot be lowered further, does that make sense/work out?" | The rule, anyone the lowest, no card |
| 4 | "Yes, and I agree, anyone must be the lowest, because if someone specific is lower, they can just act unidentified." | To the coordinator's answer (below) and its question "Shall I write ADR-0406 and build it before acceptance?" |

**The owner's:** the rule, that a work re-runs on the voices' ground only where something in front
of it would lower its authority, and that where it cannot be lowered further nothing is shed and
nothing re-runs (quote 3: §2:1, §2:3, §6); that anyone's voice is the lowest (quotes 3 and 4:
§2:1); that a stranger never needs a card (quote 3: §5); and that this is built before milestone
23's acceptance (quote 4).

**The coordinator's inference, put to the owner and answered by quote 4:** for "cannot be lowered
further" to hold exactly, a work holding anyone's voice is checked as anyone alone. It rests on one
assumption, that whatever anyone may do, every person may do. The coordinator also told the owner
that the build differs from the owner's rule in one place, the stranger's work with the owner's
words in front of it.

**This decision's own, not an owner ruling:** reading the inference as §4:1 for a work that is no
person's, and not for a person's work; keeping a person's own limit binding that person's work
(§4:2, the coordinator's lean in the brief, taken); §4:3, naming the grant anyone's run rests on;
(b) over (a) (§3); §2:3's join; §2:4, carrying the rule into ADR-0410 §2:2's choice; leaving a work
of several senders as built (§4, §11); §5:1's guard; §6's reading of the ask; §7's rows; §8 to §11;
and every wording. It is shown to the owner after.

## Consequences

- In a chat the owner set to anyone, a stranger's work keeps the owner's words there on every pass,
  takes one understanding pass instead of two, and may do only what anyone may.
- Grants to anyone work as the owner made them in every work holding anyone's voice. A disclosing
  call one of them allows no longer asks the owner's yes after a web search or a forward. A limit
  the owner made on themselves still binds their own work, and never a stranger's.
- In the owner's own chats with nothing from outside in front, nothing changes.
- A work continuing outside content keeps a weaker text of its person without a re-run. Its episode
  then carries that weaker strength with anyone's voice, and a later work that does not continue it
  sheds it on anyone's voice, as built.
- **Revisit** when a second person is admitted (§11), and if a person's own limit ought to bind a
  stranger's work in a place that is theirs.

## Alternatives considered

- **As built (#3911's choice 1).** Rejected by the owner's rule: the stranger's work loses words
  that could not lower it.
- **Keep the words and take the narrowing (choice 2).** Rejected: it checks a stranger's work for
  the owner, so the owner's limit binds a stranger and grants to anyone stop carrying disclosing
  calls. That lowers what anyone may do below anyone, which the owner's quote 4 rules out.
- **Choice 3 as written:** a ruling may name a grant where every run rests on it, or the owner's
  run is left out for a stranger's work, as a new exception. Not taken: the owner's rule reaches the
  same outcome without an exception, and ADR-0368 §7:2 already says it.
- **(a), kept words add no voice** (§3). Rejected: it amends the owner's own definition of a work's
  voices and still needs §4:1 for a linked story.
- **Anyone's run alone decides in a person's work too.** Rejected for a person's own limit (§4,
  point 2): it is the person's setting on their own work, not a voice.
