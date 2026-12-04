# 413. A voice is a speaker at a sureness, "always ask" is the same check at confirmed, a trusted entity's voice is skipped, and a model may lower its requester

- Status: Proposed
- Date: 2026-12-04
- Scope: the owner's authority rules of 2026-12-04, settled in a design exchange with the
  coordinator over the owner's design draft of 2026-12-03. It states what a voice is (§2), one
  check at every level and what becomes of "always ask" (§3), a confirmation request (§4), the
  ceiling (§5), entities, trust and the hub (§6), a model lowering its requester (§7) and what
  stays as built (§8); then the cases a person meets (§9), every clause it amends (§10), what
  building it would need (§11), what it leaves (§12) and whose each point is (§13).
- Authorization: the owner's words of 2026-12-04 (UTC), quoted verbatim in §13, and the owner's
  design draft of 2026-12-03, cited there without being reproduced. §13 marks every point that is
  **this decision's own, not an owner ruling**. The coordinator assigned 0413. It stands
  `Proposed` until the owner has read it.
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field or code. It
  decides what the closed level type holds (§2:2), what a grant's how and the action policy's
  confirm outcome mean (§3:5, §3:6) and what a stored text's voices are (§2:1, §6:10), so it takes
  the adversarial and the architecture review. Building it is a breaking change under golden rule
  5, through the changes §11 names.
- **Partially supersedes** ADR-0021 (§2's `CONFIRM`, §5's floors), ADR-0321 (§6:1, §6:2), ADR-0329
  (§5:2, §5:3), ADR-0351 (§6:1, §6:5), ADR-0364 (§7:5), ADR-0366 (§5:1, §5:4, §5:7), ADR-0367 (§3:1,
  §5:3 to §5:6), ADR-0368 (§3:2, §3:5, §3:6, §3:7, §7:3), ADR-0377 (§3:1, §3:2), ADR-0379 (§2:4),
  ADR-0392 (§2:2 to §2:5, §2:8, §4:1, §4:2, §4:4, §6:4), ADR-0395 (§2:4), ADR-0397 (§3:1, §3:2),
  ADR-0402 (§2:1, §2:2, §3:1), ADR-0407 (§2:1, §2:2, §3:1, §3:4, §4:4, §8:4, §10:1, §10:2) and
  ADR-0409 (§2:1), each in the scope §10 gives.

## Context

ADR-0407 made a work's authority the set of voices whose words it holds, each a person at a
strength or anyone, each checked on its own. Asking the owner's yes stayed spread over several
mechanisms of their own: a grant's "allowed with approval" (ADR-0367 §3:1), a register of tools
that always ask (ADR-0364 §7:5), the action policy's `CONFIRM` (ADR-0021 §2), a memory candidate
marked *confirm* (ADR-0329 §5:2) and a deliberate repeat the hub cannot match (ADR-0321 §6:1). The
ceiling of a work with several senders required every sender (ADR-0392 §4:1, ADR-0368 §7:3).
Nothing outside a person had a voice of its own: a source's words were anyone's (ADR-0407 §2:2).

On 2026-12-03 the owner wrote a design draft of their own for authority, and on 2026-12-04 they
settled the open points of it with the coordinator (§13). This decision states the result in the
corpus's clauses and names every merged clause it changes. It builds nothing.

**Words.** The owner's words are used from here on, each mapped once to the corpus's:

- A **voice** is a (speaker, sureness) pair, or **Unknown**. ADR-0407's voice is a person at a
  strength or anyone; **Unknown** is ADR-0407's *anyone's voice*, the merged decisions' stranger
  and member of anyone.
- A **speaker** is a person (ADR-0366 §2) or an **entity** (§6:1).
- **Sureness** is ADR-0366 §5:1's level, ADR-0407's *strength*, on the scale §2:2 gives.
- A **score** is a set of voices: a work's score is ADR-0407 §3:1's *work's voices*, the owner's
  "authority score".
- An **activation** is the merged decisions' **work**.
- A **requester** is one whose authority a work carries (ADR-0368 §2:2), as §5:2 bounds it.
- A **confirmation request** is the merged decisions' **card**: the first card and the second card
  (ADR-0392 §2) are each one (§4:1).
- A call's **requirement** is §3:1's.

A bare section reference, such as §3:2, is to this decision. Examples name the owner, a second
person, a weather service and a doorbell.

## Decision

We will hold a voice as a speaker at a sureness or Unknown, check every voice of a score against
each call's requirement for its speaker, make "always ask" that same check at confirmed, send one
kind of confirmation request to the requesters who could confirm, let a person mark an entity
trusted so that its voice is skipped, and let a model lower its own requester.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** Nothing is built from this decision until a build is agreed under the
> coordinator's planning, and nothing in it changes what the running hub reads, shows, offers,
> allows, asks or sends before that build is deployed.

> **Normative.** The change to what a stored text holds that §11 names is made once, together with
> whatever the owner's audience decision changes; until then every stored shape stays as ADR-0395
> §2 and ADR-0407 §5 give it.

> **Normative.** This decision admits no person, marks no entity trusted and makes no connection
> declare a voice: each is a later act or a later build.

### 2. Voices

> **Normative.** A **voice** is a pair of a speaker and a sureness, or **Unknown**, and a **score**
> is a set of voices.

> **Normative.** Sureness is one of four, ordered from least to most: none, weak, normal and
> confirmed. Strong is retired: no connection, no signal and no combination of signals gives it.

> **Normative.** Unknown carries no sureness and is the lowest voice: whatever Unknown may do,
> every speaker may do.

> **Normative.** A speaker at none names a speaker nothing establishes. It counts as Unknown in
> every check, since no permission to a speaker applies below weak (ADR-0367 §5:2, ADR-0407 §2:4),
> and it stays in the score as a voice of its own, a trace.

> **Normative.** One speaker may hold two voices in one score. Both stay, and that speaker is
> checked at the lower; two different speakers are each checked at their own sureness.

> **Normative.** A connection stands at none, weak or normal, never at confirmed.

> **Normative.** Confirmed exists only while one confirmed call is checked (§4:4), and no stored
> record carries it.

> **Normative.** Nothing raises a voice's sureness. A confirmation raises none: it lets one call be
> checked at confirmed and changes no voice in the score.

> **Normative.** A limit naming a speaker (ADR-0367 §3:2, ADR-0379 §2:2) is the one merged rule
> under which a speaker may be refused what Unknown is allowed. Its removal is the permissions
> decision's; until that is built, limits stand as built (§1:2), and where one binds §2:3 gives
> way to it until then. Nothing here endorses them.

§2:3 was ADR-0407 §14's, there as that decision's own and with an exception for a limit a person
made on themselves; it is now the owner's, with no exception. The owner has ruled limits out
(§13): a limit is the one merged way a speaker could be lower than Unknown, which §2:3 does not
allow, as the owner had already said of anyone's voice (ADR-0406 §12); §2:9 keeps them only
until the permissions decision removes them. §2:4 reverses ADR-0407 §2:1's *no strength of none* (§13). Where a
merged clause reads a person at none as anyone (ADR-0407 §2:2), it still does in every check; what
§2:4 changes is that the voice is kept as a trace rather than replaced by Unknown, and that a model
has a rung below weak to lower to (§7:3).

### 3. One check, at every level

> **Normative.** A call's **requirement** is per speaker: the least sureness at which that speaker
> may make the call, its tool and its values together. A speaker no permission covers for the call,
> or that a limit covers while limits stand (§2:9), may not make it (ADR-0367 §4:2, ADR-0379 §2:2);
> for Unknown it is only may
> or may not.

> **Normative.** Every voice in a score is checked on its own against the requirement for its
> speaker, and a call is done only where every voice allows it or a confirmation (§4) stands in.

> **Normative.** A voice falls short **by sureness** where its speaker may make the call only at a
> sureness above the voice's, and **by speaker** where its speaker may not make it at all.

> **Normative.** "Always ask" is a call that requires confirmed. It always asks because no
> connection gives confirmed (§2:6): it is §3:2's check one level up, not an exception to it.

> **Normative.** Each of these stops being a thing of its own and becomes a statement of which
> calls require confirmed: a grant's "allowed with approval" (ADR-0367 §3:1, §5:6); the register
> of tools whose every call asks (ADR-0364 §7:5), `send_email` and the person model's three calls;
> the action policy's `CONFIRM` outcome (ADR-0021 §2), its floors and its rules by risk and by
> reversibility among it (ADR-0021 §5); a `remember` call with *confirm* set (ADR-0329 §5:2); and a
> deliberate repeat that matches an effect whose outcome is unknown or not yet written (ADR-0321
> §6:1).

> **Normative.** Which calls they pick does not change: a grant that allows with approval reads as
> a grant that allows at a bar of confirmed, and a call any other of §3:5's picks requires
> confirmed of every speaker whose requirement for it was lower, stays one a speaker may not make
> where that speaker could not make it before, and is one Unknown may not make.

> **Normative.** The two asks that are about audience are not touched: the yes a send needs whose
> audience reaches beyond its work's mark or privacy (ADR-0370 §5:3, ADR-0412 §5:2), and a text
> that needs a yes (ADR-0408 §2:1). They wait on the owner's audience decision.

> **Normative.** The outside-content stand-in (ADR-0306 §4:4) is none of §3:5's and stands as
> merged.

§3:1's "its tool and its values together" is what a requirement is about; which values a line
reads stays what the lines read today, a thing and a connection (ADR-0367 §3:3), and rules over a
call's parameters stay ADR-0407 §13's direction. A requirement is read from the lines as ADR-0379
§2 reads them: the least bar at which a covering grant applies; where a limit or no grant covers
the call, the speaker may not make it, as the merged rules already have it. With a grant that asks read as one at confirmed, ADR-0379 §2:3 still lets a
grant that allows at a lower bar decide first, which is why §3:6 changes no pick.

Where a grant that allows with approval needed the yes of someone who is not among the work's
requesters (ADR-0367 §5:6, ADR-0392 §2:4), that yes is asking someone else, which §12 leaves; until
it is decided such a call stays not done as ADR-0397 §3:7 has it.

### 4. A confirmation request

> **Normative.** There is one kind of **confirmation request**. It asks about one exact call, its
> tool and its values; every first card and second card the merged decisions name is one.

> **Normative.** A confirmation request goes only to the requesters who could make its call at
> confirmed. Where none could, the call is not done, saying why, and no one is asked.

> **Normative.** A confirmation's mechanism is the card (ADR-0361), and an approve on it gives
> confirmed, never weak.

> **Normative.** The first reply settles it: a deny ends it, and an approve's call is checked for
> (the confirmer, confirmed) alone, the rest of the score set aside.

> **Normative.** The approve itself is recorded at normal.

> **Normative.** What the confirmed call writes, its values and each record it makes, carries the
> score {(the confirmer, normal)} alone.

> **Normative.** How an approve reaches the run stays as built: a ticket for the one exact call,
> used once (ADR-0361 §5:1), run by the work the approve starts or the asking work that takes it
> (ADR-0402 §2:2, §3:1), and checked again when it runs.

> **Normative.** Answering a confirmation request requires its confirmer at normal, read from the
> connection the answer arrives by when it lands (ADR-0377 §2, §4:1), so a confirmation request is
> shown, and answered, only on a connection where its confirmer stands at normal; an answer that
> arrives below normal falls short of that requirement, as any act short of its requirement does.

§4:8 is the ordinary rule applied to the act of confirming, seen from both sides: what confirming
requires, and so where a request can be shown. It keeps apart what admits an answer, the sureness
it arrives at, normal, from what the confirmed call is checked at, confirmed: under ADR-0377 §3:2 a
tap had to arrive at the call's bar, which for a call that requires confirmed no connection
reaches (§2:6). §4:5 records the approve at normal, the sureness §4:8 requires of it, so no
approve is recorded above the sureness its own connection gave and §2:8 holds. Where a merged clause says a card goes to the person
whose authority a work carries, a call short on several grounds takes one card, or a ticket's call
is checked for its tapper at the tap's level, it now reads §4:1, §4:2 and §4:4.

### 5. The ceiling

> **Normative.** An activation's **ceiling** is its requesters, each at the highest sureness it can
> reach: a call is inside it where any one requester could confirm it.

> **Normative.** **Requesters** are only what the merged decisions call those whose authority a
> work carries (ADR-0368 §2:2): who sent the input that started it, by the connection it came by;
> a task's or a standing rule's author, in advance (ADR-0368 §6); the confirmer, for a work an
> approve starts (ADR-0402 §2:2); and the hub and Unknown where §6:15 and §6:17 name them. §5:6
> says who sent an input, whatever it holds.

> **Normative.** This decision does not decide what replaces whom a work is for (ADR-0368 §2:1),
> where records land, or a stranger's records: ADR-0368's *for* and ADR-0383 to ADR-0389 stand
> untouched until the owner's audience decision.

> **Normative.** An entity is not barred from confirming by design; one that no confirmation
> mechanism serves never confirms.

> **Normative.** ADR-0368 §8's *could use* reads this ceiling: a tool, a connection or a person is
> offered or shown where some call on it is inside the ceiling, or the check would not reach it,
> and every call is still checked (ADR-0368 §8:5).

> **Normative.** The requesters of an activation an input starts are the speakers who sent that
> input, by its connection, whatever it holds: a forward, a quote or relayed words inside it add
> their voices to the score, their writer's where the medium establishes them and Unknown's
> otherwise (ADR-0407 §4:2, §4:3), and neither add nor remove a requester. An unidentified
> sender's input, a forward among them, has Unknown as its requester.

"The highest sureness it can reach" is this decision's reading of the owner's "each at the
highest sureness" (§13): confirmed for a requester a confirmation mechanism serves, which is every
person today through the card; for a requester none serves, the sureness its own connection gives,
so a call such a requester could make only at confirmed is outside the ceiling and not offered.
Unknown, which carries no sureness, holds inside it what Unknown may do. The merged rule required
every sender (ADR-0392 §4:1, ADR-0368 §7:3); §5:1 requires any one, so with the owner and a second
person writing in one place, a call the owner could confirm is offered and asks the owner (§9).

§5:6 is the owner's draft's rule. Under the merged decisions an input from an identified sender
carried its author's authority only where it was sent as an instruction and its parties were its
author alone (ADR-0351 §6:1, ADR-0368 §3:2), widened so far as to an author whose input holds
forwarded, quoted or relayed words, those words' writers counting among its parties (ADR-0391
§5:2, ADR-0392 §6:4); every other such input carried none, and a relayed one none from the
understanding version that marks it (ADR-0351 §6:5). §5:6 removes every such condition for whose
authority a work carries, and nothing else: a party in what an author forwards still carries no
authority of its own (ADR-0351 §6:2), a yes in a forward still approves nothing (ADR-0351 §6:3),
and whom the work is for stands (§5:3).

### 6. Entities, trust and the hub

> **Normative.** A speaker is a person or an **entity**, a named source that is not a person. A
> voice is declared on the connection its words arrive by, and words whose connection declares no
> voice are Unknown's.

> **Normative.** An entity's identifier is the connection's own instance identifier.

> **Normative.** An entity not marked trusted is a speaker like any other, checked against its own
> permissions.

> **Normative.** A person may mark an entity **trusted**. Its voice stays in the score for the
> record, and in an activation it did not request its voice at normal is skipped: it never
> restricts a call and never authorizes one.

> **Normative.** As a requester, a trusted entity acts as any other entity does, on its own
> permissions.

> **Normative.** The trusted effect stands only at normal: at weak or at none a trusted entity's
> voice gets the ordinary check, at none as Unknown (§2:4). Confirmed does not arise for it.

> **Normative.** With several requesters, a trusted voice is skipped only where every requester
> trusts it.

> **Normative.** A requester trusts an entity where the requester is a person who marked it
> trusted; Unknown and an entity trust none but the hub (§6:11).

> **Normative.** A trusted voice is skipped wherever authority is read, the voices' ground of the
> re-run included (ADR-0409 §2:1, ADR-0406 §2, ADR-0410 §2:2).

> **Normative.** The hub is a built-in trusted entity: what its own code produces, with no model and
> no outside text, carries (the hub, normal), which replaces *adds no one* and *lowers nothing*
> (ADR-0395 §2:4) as the rule for such a text.

> **Normative.** Every requester trusts the hub, Unknown and an entity among them.

> **Normative.** A model has no voice of its own: what it writes carries the activation's score,
> never the hub's.

> **Normative.** Trust is about authority only: it changes nothing about who may see anything.

> **Normative.** Where a block's voices are compared rather than a call checked, on the voices'
> ground of the re-run (ADR-0409 §2:1) and in choosing what a work is shown without asking
> (ADR-0410 §2:2), a skipped voice is no voice: a block whose every voice is skipped is below no
> cut and left out of nothing on that ground.

> **Normative.** The hub is the requester of upkeep run as a work (ADR-0368 §3:7), an activation its
> own code starts with no sender; as a requester its voice is not skipped (§6:5).

> **Normative.** Such a work carries the hub's authority and is for whom ADR-0368 §3:7 has it
> (§5:3); until a decision says which permissions the hub holds, its own calls stay as ADR-0368
> §3:7 and §7:5 have an upkeep job's, and nothing about upkeep changes in the running hub (§1:2).

> **Normative.** An input no person sent, whose connection declares no voice, has Unknown as its
> requester, never no one, save where a standing rule covers it (ADR-0368 §3:6 stands for that).

> **Normative.** Whether anything acts on an input no person sent stays ADR-0368 §3:6's first
> sentence: only a standing rule a person set acts on one. §6:5 and §6:17 say whose authority such
> a work carries where it acts, and a work on such an input that no standing rule covers acts no
> more than the merged decisions let it.

So a weather service the owner marked trusted, whose connection declares it at normal, puts its
voice in the score of every work that reads it, and that voice decides nothing in a work the owner
requested; it is the owner's voice that is checked. The same service not marked trusted is checked
on its own permissions, which today are what a grant to anyone gives it (§2:3). A web page whose
connection declares no voice is Unknown's, as it was anyone's (ADR-0407 §2:2).

No rule is needed for a score left with no voice after skipping. Every activation that has a
requester holds that requester's voice, and a requester's voice is never skipped (§6:5, §6:15).
With §5:6, §6:15 and §6:17 every way an activation starts gives it a requester, a person, an
entity, the hub or Unknown, save one: the work of a task that records no person (ADR-0368 §6),
which §12 leaves. Such a work holds no grant whatever its score (ADR-0368 §7:5 stands). A single
block holding trusted voices alone lowers nothing (§6:14).

§6:10 changes no outcome a merged rule gives where the hub is not the requester: the hub's voice
at normal is skipped, every requester trusting it (§6:11); in a check a skipped voice beside a
requester's adds no one, and where blocks are compared §6:14 keeps a block of trusted voices alone
from falling below anything, as *adds no one* did. The stored forms stay as §1:3 has it until the
build.

§6:12 reaches a typed value and fixed-shape findings a model wrote (ADR-0407 §4:4's last
sentence): they carry the activation's score, which in that activation adds no voice it did not
already hold.

### 7. A model lowers its requester

> **Normative.** A model may lower a requester's voice for its own activation where it is unsure it
> understood.

> **Normative.** It lowers a requester only, and only by adding the lower voice beside the first,
> which stays.

> **Normative.** It may lower by any downward step, normal to weak, normal to none or weak to none,
> and never up.

> **Normative.** A confirmed call in an activation whose requester a model lowered still writes at
> normal, as §4:6 gives.

> **Normative.** The model that lowers is understanding, the first to read the message.

> **Normative.** A model's lowering is held on the activation, with its other voices (ADR-0407
> §3:1): what the activation writes carries both voices, the first and the lower, save a confirmed
> call's writes (§7:4), and the incoming message keeps the voice it arrived with.

> **Normative.** The lowering sets no link's level and no input's level, and the re-run's cut stays
> as ADR-0409 §2:2 takes it.

With the owner at normal and a lower voice (the owner, weak) beside it, the owner is checked at
weak (§2:5), so a call that needs the owner at normal falls short by sureness and takes a
confirmation request, and what the activation writes otherwise carries both voices (§7:6).
Lowering only takes power away, so an input that talks a model into lowering gains nothing by it.

### 8. What stays as built

> **Normative.** What this decision does not name stays as merged: the relay mark (ADR-0407 §4:3);
> what a forward adds (ADR-0407 §4:2); the re-run as ADR-0406 and ADR-0409 have it, save §6:9; a
> person's work writing into that person's own place (ADR-0411 §2:3); limits, as built, until the
> permissions decision removes them (§2:9); a
> work that carries no authority holding no grant (ADR-0368 §7:5); and everything about whom a work
> is for and where records land (§5:3).

The owner, on what their draft leaves out: "The doc is only about specific authority design. The
lack of something in there shouldn't be evidence that it shouldn't exist."

### 9. The cases, as a person meets them

For the owner, whose own chat stands at normal. "Merged" is the merged decisions, ADR-0407 among
them, as they read on `main`; "after" is this decision built.

| Case | Merged | After |
| --- | --- | --- |
| The owner's own chat | The owner at normal; calls on the register, the policy's confirms, a candidate marked *confirm* and an unmatched repeat ask a card, each by its own mechanism | The owner at normal; the same calls ask, each because it requires confirmed; one confirmation request, the call checked as (the owner, confirmed), what it writes carrying (the owner, normal) |
| After a web search | The owner at normal and anyone; look-ups, search, forecast, time and the reply run; every write or send asks the first card | The same, the page being Unknown's: a write or send falls short by speaker and asks one confirmation request; what it writes carries (the owner, normal) alone |
| A call that always asks, an email from the owner's account | Asks by the register and the policy's floor, two mechanisms | Requires confirmed; (the owner, normal) falls short by sureness and asks one confirmation request |
| A trusted source read, then a write: the weather into a note | The forecast's findings carry anyone's voice; the note asks the first card | The weather service's voice at normal is skipped; the note is written unasked where the owner at normal may write it, and carries the owner's voice and the weather service's as a trace |
| A trusted device started the activation: a doorbell marked trusted rings | Carries no authority, at none; only a standing rule acts on it, carrying its author's authority | Where a standing rule covers the ring (ADR-0368 §3:6), the doorbell is the requester, checked on its own permissions; a call it could make only at confirmed is outside its ceiling, since no mechanism serves it; whom the work is for is unchanged |
| The owner forwards a message and asks for a write | Under ADR-0392 §6:4 the owner's authority with Unknown's voice, and the write asks the first card, as `main` builds it while the check decides; a build whose check only counts reads the input as not the owner's own words (`_own_words`) and gives it no authority: a reply only, no one asked | The owner is the requester; the score holds the owner's voice and the forward's; the write falls short by speaker and asks one confirmation request to the owner for the exact call |
| A model unsure it understood | No model lowers a level; the owner at normal throughout | Understanding adds (the owner, weak); the owner is checked at weak, so a call that needs normal asks one confirmation request; what that call writes carries (the owner, normal) |
| Two requesters, the owner and a second person in one place, where only the owner may make the call | The ceiling needs every sender: the call is not offered | Inside the ceiling, since the owner could confirm it; the second person's voice falls short by speaker; one confirmation request goes to the owner alone, the call checked as (the owner, confirmed) |

The last row needs a second person admitted, which this decision does not do (§1:4).

### 10. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0021,
> ADR-0321, ADR-0329, ADR-0351, ADR-0364, ADR-0366, ADR-0367, ADR-0368, ADR-0377, ADR-0379,
> ADR-0392, ADR-0395, ADR-0397, ADR-0402, ADR-0407 and ADR-0409 and in a dated header note on each,
> atomically with this ADR under ADR-0070 and ADR-0082, preserving their ratified bodies. The
> replacements take effect on this ADR's ratification.

Replaced or narrowed:

| Clause | Becomes | By |
| --- | --- | --- |
| ADR-0021 §2's `CONFIRM`, as a policy outcome of its own; §5's floors and the default policy's rules by risk and reversibility, in what they rule | A requirement of confirmed for the calls they pick today | §3:5, §3:6 |
| ADR-0321 §6:1, §6:2, *needs you* and *under an approval* | The repeat requires confirmed; a confirmation stands for the approval | §3:5, §4 |
| ADR-0329 §5:2, §5:3, *needs you* and *a source of needs you* | The candidate requires confirmed; a confirmation stands for the yes | §3:5, §4 |
| ADR-0364 §7:5, *one register in code* | Which calls require confirmed, read by the effects line and by authorizing alike | §3:5 |
| ADR-0366 §5:1, the four levels | None, weak, normal and confirmed; strong retired | §2:2 |
| ADR-0366 §5:4, *never above strong* and *reaches strong* | Signals combined reach no further than normal | §2:2, §2:6 |
| ADR-0366 §5:7, in *lowers* | Understanding may add a lower voice of its requester, for its own activation | §7 |
| ADR-0367 §3:1, a grant's *how* | "Allowed with approval" reads as a grant at a bar of confirmed | §3:6 |
| ADR-0367 §5:3, the card *to the person whose authority the work carries* | A confirmation request to the requesters who could make the call at confirmed | §4:2 |
| ADR-0367 §5:4, a card offered and answered at the grant's bar | Shown and answered only where the confirmer stands at normal; an approve gives confirmed | §4:3, §4:8 |
| ADR-0367 §5:5, *at the level that tap came by* | At confirmed | §4:4 |
| ADR-0367 §5:6, *the yes of whoever its thing belongs to* | A requirement of confirmed; another's yes is asking someone else | §3:6, §12 |
| ADR-0351 §6:1, the conditions on the user's authority; ADR-0351 §6:5, *carries no authority* and *acts with no authority*, as ADR-0392 left them | An input carries its senders' authority whatever it holds; *a yes in it approves nothing* stands | §5:6 |
| ADR-0368 §3:2, *sent it as an instruction*, *its parties are that person alone* and *every other input from an identified sender carries none* | The same | §5:6 |
| ADR-0392 §6:4, *where its author is established as that person and sent it as an instruction, its parties being* | The same: whatever the input holds | §5:6 |
| ADR-0368 §3:5, *carries no authority* | Where its connection declares an entity's voice, that entity's authority at the sureness its connection gives; where it declares none, Unknown's | §5:2, §6:1, §6:5, §6:17 |
| ADR-0368 §3:7, *carries no authority* | The hub's authority; its own calls exempt as ADR-0368 §7:5 has them until the hub's permissions are decided | §6:15, §6:16 |
| ADR-0368 §3:6's second sentence, for an input whose connection declares an entity's voice | The entity is its requester, not the rule's author | §5:2, §6:5 |
| ADR-0368 §7:3, *at the work's level* | Each sender at its own sureness; the ceiling any one of them | §2:5, §5:1 |
| ADR-0377 §3:1, §3:2, *at or above the level the request's call needs*, for a confirmation request | Answering requires the confirmer at normal, read when it lands; its approve gives confirmed | §4:8 |
| ADR-0379 §2:4, a grant that asks | Read as a grant at confirmed: the outcome is §2:5's shortfall, at confirmed | §3:6 |
| ADR-0392 §2:2 to §2:5, the first card and the second | One confirmation request; a second card naming another person is asking someone else | §4:1, §4:2, §12 |
| ADR-0392 §2:8, the ticket's call at the tap's level | At confirmed | §4:4 |
| ADR-0392 §4:1, the ceiling *for each of its senders* | Any one requester, at the highest sureness it can reach | §5:1 |
| ADR-0392 §4:2, §4:4, *by the first card, by the second card*; a tool only asked for | By a confirmation request; a grant that asks read as one at confirmed | §4:1, §3:6, §5:5 |
| ADR-0395 §2:4, *adds no one* and *lowers nothing*, as a rule | (The hub, normal) for what code alone writes, skipped as trusted; the stored forms stay | §6:10, §1:3 |
| ADR-0397 §3:1, *to the person whose authority the work carries* | To the requesters who could make the call at confirmed | §4:2 |
| ADR-0397 §3:2, the bar and *as ADR-0367 §5:4 has a shortfall's card* | An approve gives confirmed; shown and answered as §4:8 requires | §4:3, §4:8 |
| ADR-0402 §2:1, §2:2, §3:1, *the level the tap came by*, for an approve | Normal | §4:5 |
| ADR-0407 §2:1, a person's strengths | None, weak, normal; strong retired; confirmed for one call's check alone | §2:2, §2:4, §2:7 |
| ADR-0407 §2:2, *a source's* and *a person at none is anyone* | A source's words carry the voice its connection declares; a person at none counts as Unknown in every check and stays a voice | §2:4, §6:1 |
| ADR-0407 §3:1, *no model sets them* | Understanding may add a lower voice of its requester | §7 |
| ADR-0407 §3:4, *the first card to that person* | A confirmation request to the requesters who could make the call at confirmed | §4:2 |
| ADR-0407 §4:4, *anyone's voice where that text is a source's*; its last sentence | The voice the source's connection declares; a value code alone sets carries (the hub, normal), a model's typed value the activation's score | §6:1, §6:10, §6:12 |
| ADR-0407 §8:4's second limb, the floor's ask | A requirement of confirmed | §3:5 |
| ADR-0407 §10:1, §10:2, the card and the tapper's strength | A confirmation request to the requesters; checked at confirmed; what it writes at (the confirmer, normal) | §4:2, §4:4, §4:6 |
| ADR-0409 §2:1, the voices' ground | A trusted voice is skipped on every limb, and a block of skipped voices alone is below no cut | §6:9, §6:14 |

Read through and standing: ADR-0366 §5:2, §5:3, §5:5, §5:6; ADR-0367 §4:2, §5:1, §5:2 and §11;
ADR-0351 §6:2, §6:3; ADR-0368 §2:1, §2:2's *or none*, §3:1, §3:3, §3:4, §3:6's first sentence (§6:18), §7:5 and §7:4, the last until a mechanism serves a requester that is
not a person (§5:4); ADR-0370 §5:3; ADR-0379 §2:2, §2:3, §2:5; ADR-0392 §2:7, §3:1, §4:3, §4:5;
ADR-0395 §2:1 to §2:3 as the stored form (§1:3); ADR-0397 §3:4, §3:7; ADR-0406; ADR-0407 §2:3,
§2:4, §3:2, §3:3, §4:2, §4:3, §4:5, §5, §13 and §14, whose rule is now the owner's without its
limit exception (§2:3, §2:9);
ADR-0408; ADR-0410, which reads ADR-0409 §2:1; ADR-0411; ADR-0412.

### 11. What building it would need

Named so a build can be scoped, each read on `main` at `2d8560743`, and made by none of this
decision. Golden rule 5 makes each `core` change breaking.

- **The level.** `Sureness` in `core/types.py` is a closed four-value enum, none, weak, normal and
  strong. It is carried on the wire (`wire/envelope.py`, in `InputSender` and in a line's frame
  beside `GrantHow`) and in Protocol signatures in `core/protocols.py` (`lower_link`, a grant's
  `bar`, `lower`). Strong goes, and confirmed is a value a check reads and no record stores
  (§2:7). Nothing on `main` gives strong or reads it: `Sureness.STRONG` appears nowhere but its
  declaration, though a line made by hand may name it as a bar.
- **A grant's how.** `GrantHow` holds `allowed` and `with_approval`, and the check's outcome
  `CheckOutcomeKind.NEEDS_YES_WITH_APPROVAL`. With approval exists only on lines made by hand (the
  CLI's `--how`); no `DefaultGrant` declares it.
- **The register and the policy.** The register is `ALWAYS_NEEDS_APPROVAL` in
  `orchestration/approval_rules.py`, read through `approval_rule` by `_needs_you_by_rule` in
  `orchestration/authorizer.py`. `PermissionOutcome.CONFIRM` is a `core` value and `ActionPolicy` a
  Protocol; the default policy in `permissions/policy.py` confirms on its disclosure floor, its
  unknown-cost floor and its `confirm_at_risk` and `confirm_at_reversibility` rules. Retiring the
  outcome changes a Protocol's meaning and ADR-0021 §5's conformance obligations. A candidate's
  *confirm* and an unmatched repeat are read in `orchestration/authorizer.py`.
- **What a text holds.** A stored text holds a `Say` (people and a `stranger` flag) and one level
  (`SayField`, `LevelField`), not pairs. A score of pairs, an entity, a speaker at none kept as a
  trace and two voices of one speaker need a new shape: the one change §1:3 makes with the audience
  decision.
- **No voice.** `AddsNoOne` and `LowersNothing` (`ADDS_NO_ONE`, `LOWERS_NOTHING`) are set per
  category in eleven modules under `src/`, with no single predicate for "the hub's own code, no
  model, no outside text"; §6:10 needs one.
- **The check and the ceiling.** `runs_for` in `orchestration/say_check.py` runs for whose
  authority the work carries, then each other voice, each person at the work's level of context:
  it needs each voice at its own sureness and the skipping of §6. `orchestration/could_use.py`
  counts a tool usable only where the check allows it for every one it runs for: §5:1 needs any one
  requester at the highest sureness it can reach.
- **Whose authority an input carries.** In `orchestration/work_facts.py`, `_carries_its_authors`
  reads an input as its senders' own words by `_own_words` while the check's mode counts, where a
  forward makes it no one's, and once the mode decides, as `SAY_CHECK_MODE` does on `main`, by its
  parties' kinds (`_AUTHORS_WORDS`), where unknown or empty parties or the assistant's statement
  make it no one's; `_authority(..., own=False)` then gives it no authority. §5:6 needs an input's
  senders' authority whatever it holds, so `_own_words` and the parties' test leave whose
  authority it carries.
- **A tap.** `tap_runs_for` in `orchestration/work_facts.py` gives a ticket's call its tapper at the
  tap's level; §4:4 needs confirmed, and §4:5 and §4:6 the writes at normal.
- **A model lowering.** No model's output lowers a level on `main`: the only lowering is a person's
  act on a link (`lower_link`, `orchestration/linked_accounts.py`). §7 needs understanding's output
  to carry a lowering and the activation's state to hold the voice.
- **Entities and trust.** No type names a speaker that is not a person, nothing marks one trusted,
  and no connection declares a voice.

### 12. What this decision leaves to others

- **The owner's audience decision:** requesters in place of *for*, and where records land; a
  stranger's records; the two audience asks (§3:7).
- **Asking someone else:** a confirmation request to one who is not a requester, and a grant that
  asks whose yes is another's (§3); ADR-0367 §11 stands until it is decided.
- **What replaces limits, and their removal** (§2:9): the permissions decision's.
- **What a permission is,** an entity's among them, and each tool's default; and **which permissions
  the hub holds** as a requester (§6:16). The owner, in the permissions exchange of 2026-12-04:
  "Let's leave permissions to just tools."
- **The requester of a task that records no person** (ADR-0368 §6, one the assistant set): its
  work has none, and holds no grant (ADR-0368 §7:5).
- **The background memory step's voices** (ADR-0329's observer).
- **Groups.**
- **Other ways than the re-run** to keep authority from being lowered.
- **The outside-content stand-in** (§3:8) and rules over a call's parameters (ADR-0407 §13).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 13. Whose each point is

The owner's words are verbatim, from the exchange of 2026-12-04 (UTC), as the coordinator's record
holds them. Points the owner's design draft of 2026-12-03 states are cited to it without being
reproduced.

| Point | The owner's words |
| --- | --- |
| A voice is a pair, a score a set (§2:1); one speaker, two voices (§2:5's first sentence); one exact call (§4:1); the first reply, checked as the confirmer at confirmed (§4:4); what the confirmed call writes (§4:6); a voice declared on its connection (§6:1); a trusted entity's voice stays and is skipped (§6:4); the hub (§6:10); the model has no voice (§6:12); a model lowers (§7:1) | The owner's design draft of 2026-12-03 states each |
| Strong retired, none kept (§2:2, §2:4) | "Yes, although I'm not fully convinced we should get rid of None. Maybe speaker at none is equal to unknown, but it gives the model a chance to lower it there, and can act as a trace."; later "I thought none was settled" |
| Whatever Unknown may do, every speaker may do (§2:3) | "Yes", to "Whatever Unknown may do, every speaker may do." |
| Limits ruled out (§2:3, §2:9) | "Btw limits don't make sense because unknown has to be the bottom", in the permissions exchange of 2026-12-04 |
| Two speakers, each at their own sureness (§2:5) | "yes they should each be checked at their own sureness" |
| A connection never confirmed; the approve at normal (§2:6, §2:7, §4:5) | "Your pick is right for lines 13 and 43", to: a connection stands at weak or normal only; confirmed exists only for the check of the one call; the approve itself is recorded at normal |
| Nothing raises a voice (§2:8) | "it might be the wrong framing because it only raises it for the call, and not anything else.", of "only a confirmation raises sureness" |
| The requirement per speaker, each voice checked (§3:1 to §3:3) | "The requirement per call is also about the speaker right, since it checks each voice in the score?" |
| "Always ask" (§3:4) | "always ask is a requirement of confirmed sureness. The idea is that it's not an exception, it's the normal rules, applied at another level." |
| The four become "requires confirmed" (§3:5, §3:6) | "Yes", to "Do those four also become plain 'requires confirmed', or do the risk rules stay separate?" (the four: the email and profile list, the risk rules, a candidate marked confirm, an unmatched repeat) |
| To the requesters who could, at confirmed (§4:2, §4:3) | "A confirmation request cannot come from a weak, it comes from confirmation sureness. For the requester thing, yes it goes to only the requesters that can do it." |
| The card (§4:3) | "Right now it's just the card mechanism." |
| What the confirmed call writes (§4:6, §7:2, §7:4) | "Your interpretation is correct. Model only lowers a requester by adding the weaker voice beside it. A card call writes as normal." |
| How an approve reaches the run (§4:7) | "Same as today, right?" |
| The ceiling (§5:1) | "How is the ceiling defined in the doc? Does that answer your question?" |
| An entity may confirm (§5:4) | "I don't see the purpose in excluding it by design, maybe in practice tho there isn't any use for it. But why exclude here?" |
| A trusted entity in a score, and as a requester (§6:4, §6:5) | "I think that a trusted entity doesn't affect anything when it's attached to a score, but does act like a normal entity when it's a request or, does that work?" |
| Trust at normal only (§6:6) | "The trusted effect should only stand at normal sureness, so if it's weak or none it does its normal check, and confirmed is only for request or so doesn't apply here, does that make sense?" |
| Several requesters (§6:7) | "I didn't think about this, I think your pick is right", to: with several requesters a trusted voice is skipped only if every requester trusts it |
| Skipped in the re-run too (§6:9) | "Yes the purpose of the re-run is to prevent authority from being lowed, the trusted voice isn't lowering authority" |
| Confirming requires normal (§4:8) | "I think we said that a confirmation request much come in as normal sureness, so it's not that it doesn't count otherwise, it requires to." |
| Who trusts an entity (§6:8, §6:11) | "yes", to the coordinator's summary: "Who 'trusts' an entity. Only a person's mark counts. So when Unknown or another entity is the requester, a trusted source's voice is not skipped. Every requester trusts the hub." |
| No rule for an empty score (§6's note) | "I agree", to the coordinator's proposal to drop the draft's sentence that a score with no other voice counts as Unknown |
| The lowering held on the activation (§7:6) | "yes", to the coordinator's summary: "A model's lowering is held on the activation. What the activation writes carries both voices. The incoming message keeps the voice it arrived with." |
| An input's senders are its requesters, whatever it holds (§5:6) | The owner's design draft of 2026-12-03 states it; then "Isn't the doc the correct behavior?", when told that their draft makes a message's sender its requester with or without a forward inside, while the build gives a message holding a forward no authority |
| The hub as requester (§6:15) | "The hub entity would be the requester, no?", when told that an activation nobody requested, the hub's own upkeep, can hold only the hub's voices |
| Any downward step (§7:3) | "It can lower it, from normal to weak normal to none or weak to none. Anything in that direction" |
| What stays (§8) | "The doc is only about specific authority design. The lack of something in there shouldn't be evidence that it shouldn't exist." |

§2:4 reverses the owner's own earlier ruling. On 2026-12-02 they asked "1. What if we got rid of
the None strength option? What's the purpose of it? The user and link comes from a preset
connection, in what case would I set a connection like that?" (ADR-0407 §21), and ADR-0407 §2:1
recorded *no strength of none* on it. On 2026-12-04 they kept none, in the words above.

**This decision's own, not an owner ruling:** in §4:8, that a confirmation request is therefore
shown only on a connection where its confirmer stands at normal, which is the coordinator's
reading of the owner's requirement, told to the owner, who did not object; §6:2, an entity's
identifier, the coordinator's and unruled; §6:13, trust changing nothing about who may see, the
coordinator's and unruled; §7:5, understanding as the model that lowers, the coordinator's and
unruled; §6:14, a block whose every voice is skipped below no cut where blocks are compared, read
from the owner's "the trusted voice isn't lowering authority"; and, as this decision's: in §3:1,
§3:3 and §3:6, the wording of what follows where no permission covers a speaker or a limit covers
the call, which restates the merged rules (ADR-0367 §4:2, ADR-0379 §2:2); "the highest sureness
it can reach" and its reading for a requester no mechanism serves (§5:1); requesters including a
standing rule's author and a confirmer (§5:2), and an entity as the requester of an input under a
standing rule (§10's row on ADR-0368 §3:6); the scope §5:6 is read to reach, and what it leaves
standing (§5's note, §10); a grant that asks read as one at confirmed, and a call another's yes
was needed for left to asking someone else (§3:6, §3); the outside-content stand-in standing
(§3:8); the stored forms read as (the hub, normal) and a model's typed value carrying the
activation's score (§6's notes); the re-run's cut unchanged by a lowering (§7:7); §6:16, the
hub's work's calls exempt until its permissions are decided, and whom it is for untouched; §6:17,
Unknown as the requester of an input whose connection declares no voice, a standing rule's author
kept where one covers it; §6:18, ADR-0368 §3:6's first sentence standing; §2:9, limits standing as built until the
permissions decision removes them; and every wording, §1, §3:7's citations, §5:5, §9 to §12.

**What was first put to the owner, and corrected.** The owner's design draft held that a score
with no other voice left after skipping counts as Unknown. On 2026-12-04 the owner agreed to drop
it ("I agree", above). They were first told that the case cannot arise for an activation at all;
then that it can, for an activation nobody requested, the hub's own upkeep, holding only the hub's
voices; and they then ruled the hub that activation's requester (§6:15). The reasoning in §6's
note as it now stands, the one remaining case without a requester and that such a work holds no
grant (ADR-0368 §7:5) among it, is this decision's own, not the owner's. The coordinator's first
statement of the requirement (§3:1) also listed "never" beside the sureness levels and called it
the owner's; when it was put to them as one more level, the owner said: "No, no never, when did I
say that?" No requirement here is "never"; a speaker no permission covers simply may not make
the call, as the merged rules have it.

## Consequences

- One check decides every call, at every level: "always ask" is a call that requires confirmed,
  and five mechanisms that asked on their own become statements of which calls require it. Which
  calls ask does not change.
- One kind of confirmation request, to the requesters who could confirm; an approve checks the
  one call at confirmed and writes at normal, and no record carries confirmed.
- A named source can carry its own voice, and a person can mark it trusted so that reading it
  takes no power away; an untrusted source is checked on its own permissions, and a source with no
  declared voice is Unknown, as before.
- A model that is unsure it understood can take power away from its own activation, never add it.
- Whoever sent an input is its requester whatever it holds, a forward or relayed words adding
  voices and no requester; the hub is the requester of its own upkeep.
- With several requesters a call any one could confirm is offered, where before every sender had to
  be able to make it.
- Harder: every place that reads a level, a card or a "no voice" form changes when it is built, and
  the stored shape changes once with the audience decision (§1:3, §11).
- **Revisit** when the audience decision lands, when a second person or an entity is admitted, when
  a confirmation mechanism other than the card exists, and if the owner rules §6:2, §6:13, §7:5 or
  §4:8's showing otherwise.

## Alternatives considered

- **Keeping strong as a level a connection can give.** Retired by the owner (§2:2): confirmed takes
  its place at the top, and no connection gives it.
- **Keeping the separate asks.** The owner ruled them one rule at confirmed (§3:4, §3:5).
- **A confirmation that raises the score.** Set aside by the owner (§2:8): it raises one call, and
  nothing else.
- **Dropping none.** ADR-0407 §2:1's; reversed by the owner (§2:4).
- **The ceiling at every sender.** The merged rule; replaced by any one requester (§5:1).
