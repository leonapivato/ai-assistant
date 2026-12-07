# 430. A link the owner's command makes to a provider or to a person with no access is recorded against the bars on linking it crosses

- Status: Proposed
- Date: 2026-12-07
- Scope: a record decision of the one build of ADR-0413, ADR-0414 and ADR-0415. Two merged
  commands tie an account to an identity that is not the owner's, and neither decision recorded
  every bar on linking it crosses. ADR-0420 §8:8's `link_entity` crosses ADR-0373 §6:1
  ([#4043](https://github.com/leonapivato/ai-assistant/issues/4043)). ADR-0429 §3's
  `create_person` crosses ADR-0367 §1:5
  ([#4048](https://github.com/leonapivato/ai-assistant/issues/4048)). This decision says which
  clause gives way for `link_entity` (§2) and what stands (§3), what ADR-0367 §1:5 reaches and
  where it gives way (§4), what it changes for the build (§5), the records it writes (§6), whose
  each point is (§7) and what it leaves (§8).
- Authorization: the coordinator's rulings, given in the dispatch of this lane and in a widening
  of it; no owner sentence is quoted and none was asked. The work is owner-directed and under no
  milestone (the owner, 2026-12-06: "do the one build, no milestone needed"). The coordinator
  assigned 0430.
- **A decision only, on paper.** It adds no member, type, field or stored shape, changes no
  Protocol or code, and changes nothing a lane builds (§5), so the adversarial review is its
  required set.
- Partially supersedes: ADR-0373 (§6:1, for `AssistantEngine.link_entity` alone), in the scope §6
  gives.
- Partially supersedes: ADR-0367 (§1:5's last limb, for a link `AssistantEngine.create_person`
  makes), in the scope §6 gives.
- **Amends** ADR-0420 (its header's *Supersedes and amends nothing* and §16's first sentence) and
  ADR-0429 (its scope's *every earlier clause it touches (§11)* and §11's row on ADR-0366 §3:1 and
  §3:3), each on one point, in the scopes §6 gives.

## Context

ADR-0373 §6:1 rules:

> No member of `AssistantEngine` makes or undoes a link, adds or removes an account identifier, or
> changes the identity a link ties to.

ADR-0420 §8:8 adds, among the owner's three provider commands:

> `AssistantEngine.link_entity`, which ties the account of a connection the hub holds to an entity
> by `IdentityStore.link`, from an act of a new `LinkActHow` member, `command`, an owner's command,
> under which a link stands until a command ends it and which no following of the configuration or
> of a device's admission ends

That is a member of `AssistantEngine` that makes a link and adds an account identifier. ADR-0420's
header says it "Supersedes and amends nothing", and its §16 opens "This decision supersedes and
amends nothing, and writes no header note"; ADR-0420 does not cite ADR-0373 at all. ADR-0373 §6:2
opens "Until a later decision adds an act that makes a link", so §8:8 meets it; §6:1 has no such
condition, so nothing meets it, and both clauses are ratified. ADR-0429 replaced §6:1 for
`AssistantEngine.create_person` alone (ADR-0429 §11) and left `link_entity`'s case outside its
fence.

ADR-0366 §3:3 rules "Until a later decision says who holds the power §3:1 names, only the owner
links, and only accounts to the owner's own identity", and ADR-0367 §1:5 holds it past that point:

> Until §1:4's conditions are met, ADR-0366 §3:3 holds as written: only the owner links, and only
> accounts to the owner's own identity, whoever §7:1 says holds the power.

§1:4's conditions are those for admitting a person other than the owner, and they are not met.
ADR-0429 §3:1's `IdentityStore.create_person` ties each account it names to a person with no
access. ADR-0429 §11 reads ADR-0366 §3:3 by that clause's own *until* and does not cite ADR-0367.

The lanes that build `link_entity` (PA, ADR-0420 §15) and `create_person` (ADR-0429 §9) would
otherwise meet merged clauses that contradict each other.

## Decision

We will keep ADR-0420 §8:8 and ADR-0429 §3 as merged, replace ADR-0373 §6:1 for
`AssistantEngine.link_entity` alone and ADR-0367 §1:5's last limb for a link
`AssistantEngine.create_person` makes, and record each on the ADRs concerned.

### 1. Status and scope

> **Normative.** This decision adds no member, type, field or stored shape, and builds, wipes and
> migrates nothing.

### 2. The ruling on `link_entity`

> **Normative.** ADR-0420 §8:8 stands as merged: `AssistantEngine.link_entity` ties the account of
> a connection the hub holds to an entity by `IdentityStore.link`, from an act of
> `LinkActHow.command`, making a link and adding that account identifier.

> **Normative.** ADR-0373 §6:1 is replaced for `AssistantEngine.link_entity` alone: it bars that
> member neither from making the link ADR-0420 §8:8 gives it nor from adding that account
> identifier.

ADR-0420 §8:8 is the later, narrower clause, and an engine member that ties a provider's account
to its entity is what ADR-0420 §8 and its deploy step 5 (ADR-0420 §14) need. What was missing
is the record.

### 3. What stands of ADR-0373 §6

> **Normative.** ADR-0373 §6:1 binds every other member of `AssistantEngine` as written, save
> `AssistantEngine.create_person` as ADR-0429 §3:4 has it, and binds `link_entity` in its other
> limbs: no member undoes a link, removes an account identifier or changes the identity a link
> ties to.

`IdentityStore.link`, which `link_entity` calls, already refuses with `already_linked` where a
standing link ties the account to another identity, so `link_entity` changes no identity a link
ties to.

How ADR-0373 §6:2 and §6:3 read for a link `link_entity` makes, from ADR-0420 §8's own words and
deciding nothing new:

- **§6:2** binds "until a later decision adds an act that makes a link". ADR-0420 §8:8 is that
  decision for a `command` link, as ADR-0429 §11 reads it for `create_person`'s. So §6:2's *only to
  the owner's identity* does not reach a link `link_entity` makes.
- **§6:3** binds a link "recorded from such an act", one of §6:2's acts that name an account or a
  device as the owner's, such as a setting or a device's enrolment. A `command` link names an
  account as an entity's and is recorded from none of them. It stands as ADR-0420 §8:8 says, until
  a command ends it, and no following of the configuration or of a device's admission ends it.
  ADR-0420 §8's note adds that no command of the one build ends one. ADR-0420's text says no more
  than that, and this decision adds nothing.

ADR-0373 §2:1, the three members that decision gave `AssistantEngine` for links and levels, is
not touched: `link_entity` is ADR-0420's member, as `create_person` is ADR-0429's.

### 4. What ADR-0367 §1:5 reaches

> **Normative.** ADR-0367 §1:5's *and only accounts to the owner's own identity* is replaced for a
> link `AssistantEngine.create_person` makes, which ties an account to a person with no access
> (ADR-0429 §3:1), and ADR-0429 §3 stands as merged.

> **Normative.** ADR-0367 §1:5's *only the owner links* stands whole, and its *only accounts to the
> owner's own identity* still bars a link tying an account to any other person's identity: making
> one stays behind ADR-0367 §1:4's conditions.

> **Normative.** A link tying an account to an entity is outside ADR-0366 §3:3 and ADR-0367 §1:5,
> which bar links to a person's identity, so neither bars it and nothing is recorded against them
> for it.

**Why an entity's link is outside the limb.** In ADR-0366 an identity is a person's. Its
definitions say "An **identity** is the hub's record that one real person exists (§2)", and "A
**link** ties an account to an identity, so that what arrives by that account is from that person
(§3)". §2:1 makes every person one identity. §3:3 serves what §1's note says: "A person other than
the owner can be identified by a link only once a later decision says who may link one (§3:3)".
ADR-0367 §1:5 holds that clause "as written" under §1:4, whose subject is admitting a person.

An entity's identity rests on no clause of ADR-0366. ADR-0417 §3's note grounds "a person, on
ADR-0366 §2:1's identity; an entity, a speaker (ADR-0413 §6:1) with its own stable identity
(ADR-0414 §3:5)". So ADR-0417 §5:1's entity links and ADR-0420 §8:8's `link_entity` make no
sentence of ADR-0366 or ADR-0367 false. Under ADR-0082 §1 they are stacked additions, and no record
is owed for them.

A link `create_person` makes ties an account to a person, whom ADR-0366 §2:1 makes one identity
(ADR-0429 §11). So the limb reaches it, and §4:1 replaces it there.

**Who makes these links, as the merged text has it.** Each is the owner's command, so *only the
owner links* is met without being touched:

- `create_person`: ADR-0429 §3:4 calls the store with `by` the owner's identity.
- `link_entity`: ADR-0420 §8:8 makes it the owner's command, recording the owner as its maker.
- The one build gates both as ADR-0420's commands (ADR-0422 §1:3, ADR-0429 §3:4).
- The hub's own setup makes none of them: the store mints an entity "with no link"
  (`IdentityStore.create_entity`), and the deploy links each entity by `link_entity` (ADR-0420
  §14's step 5).

### 5. The build

> **Normative.** This decision changes no lane: PA builds `AssistantEngine.link_entity` as ADR-0420
> §8:8 and §15 have it, the lane ADR-0429 §9 names builds `create_person` as ADR-0429 §3 has it, and
> the deploy runs ADR-0420 §14's step 5 as written.

The one build lands ADR-0420's commands as written (ADR-0422 §1:3).

### 6. Records

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0373 and
> ADR-0367 and in a dated header note on each, and its corrections of ADR-0420 and ADR-0429 in a
> dated header note on each, with the `Status` qualifier ADR-0082 §1 owes on ADR-0429's,
> atomically with this ADR under ADR-0070 and ADR-0082, preserving every ratified body; each takes
> effect on this ADR's ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0373 §6:1 | Replaced for `link_entity` alone; binds every other member, save `create_person`, and `link_entity` in its other limbs | §2:2, §3:1 |
| ADR-0373 §6:2, §6:3 | §8:8 is the later decision §6:2 waits on; a `command` link stands as §8:8 says | §3's list |
| ADR-0420 §8:8 | Stands as merged | §2:1 |
| ADR-0420 header, §16's first sentence | Wrong on this one point; amended by a dated note | §6:1 |
| ADR-0367 §1:5's last limb | Replaced for a link `create_person` makes; bars a link to any other person's identity | §4:1, §4:2 |
| ADR-0367 §1:5's first limb | Stands whole | §4:2 |
| ADR-0366 §3:3; ADR-0367 §1:5 | Neither reaches an entity's link | §4:3 |
| ADR-0429 §3 | Stands as merged | §4:1 |
| ADR-0429 scope, *every earlier clause it touches (§11)*; §11's row on ADR-0366 §3:1, §3:3 | The table omits ADR-0367 §1:5, which holds §3:3 past its own *until*; amended by a dated note | §6:1 |

**Why the pairs name this decision, not ADR-0420 or ADR-0429.** The words that do the replacing
are ADR-0420 §8:8's and ADR-0429 §3:1's, but each pair names the ADR that states the replacement:

- ADR-0070 §4 has a consumer defer a pair's scope to the ADR it names, since "the authoritative
  extent of what was replaced is stated by the superseding ADR itself". ADR-0420 states none and
  says it supersedes nothing, and ADR-0429 never cites ADR-0367. A pair naming either would send a
  reader to a text that does not state the pair.
- Under ADR-0070 §1 a reader holding only ADR-0373 or ADR-0367 would now act differently, which
  takes "a new ADR that supersedes the old one". ADR-0082 §1 owes the record where "the later ADR
  amends a named clause … and the later ADR states which clause, in its own text". This decision is
  the one that names §6:1 and §1:5.
- ADR-0088 §4 makes `- Partially supersedes: ADR-A` in the superseding ADR's header the reverse
  record, read against ADR-A's status line. This decision carries one for each; ADR-0420 and
  ADR-0429, whose headers are not rewritten, cannot.
- ADR-0429 wrote the same pair, naming itself, for `create_person` against ADR-0373 §6:1.

**Why the pair is on ADR-0367, not ADR-0366.** ADR-0366 §3:3 binds "until a later decision says
who holds the power §3:1 names", and ADR-0367 §7:1 said it. What keeps the limb binding is ADR-0367
§1:5, "as written … whoever §7:1 says holds the power", so the clause replaced is §1:5's. Every
sentence of ADR-0366 stays true, and it takes no record (ADR-0082 §1).

**Why ADR-0420 and ADR-0429 get notes and no pair.** Nothing either decided changes: ADR-0420 §8:8
and ADR-0429 §3 stand. What is false is a statement about their relationships:
- ADR-0420's header, and the first sentence of its §16, say it supersedes nothing.
- ADR-0429's scope promises *every earlier clause it touches (§11)*. Its §11 reads ADR-0366 §3:3 as
  waiting on ADR-0429 for these links, and omits ADR-0367 §1:5, which held that clause past its own
  *until*.

Correcting either changes no decision, so under ADR-0070 §1 each is an amendment, recorded as an
appended dated note. ADR-0420's status line carries the leading `Partially superseded by` token,
so the note is the whole record there (ADR-0082 §2). ADR-0429's reads `Accepted`, so it also takes
the qualifier ADR-0082 §1 and §2 give such a line. No ratified sentence of either is rewritten.

**What takes no record.** ADR-0366: above. ADR-0417's *Supersedes and amends nothing* stays true,
since its entity links are outside the limb (§4:3).

### 7. Whose each point is

**The coordinator's:**
- That ADR-0420 §8:8 stands and ADR-0373 §6:1 gives way for `link_entity` alone (§2).
- That nothing else of ADR-0373 §6 moves (§3:1).
- That ADR-0367 §1:5's last limb gives way for the links these commands make and for no link to
  another person's identity, its first limb standing whole (§4:1, §4:2).
- That no lane changes (§5).

**This decision's own:**
- That the limb does not reach an entity's link, so for one it records nothing (§4:3, §4's notes).
- Which ADR each pair names and which ADR carries it, and which ADRs take a dated note (§6).
- The reading of §6:2 and §6:3 (§3's list) and of ADR-0373 §2:1.
- Every wording.

No point is the owner's.

### 8. What this decision leaves

- **Who may undo a link, and any member that does**: ADR-0367 §7:10, and ADR-0429 §12.
- **Linking an account to the identity of a person the hub admits, other than the owner**:
  ADR-0367 §1:4's.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

## Consequences

- The lanes that build `link_entity` and `create_person` each read one rule: ADR-0420 §8:8 and
  ADR-0429 §3, with ADR-0373 §6:1 and ADR-0367 §1:5 recorded as giving way where they cross.
- ADR-0373's status line now names every engine member that makes a link: `create_person` (ADR-0429)
  and `link_entity` (this decision).
- A link to the identity of any other person still waits on ADR-0367 §1:4.
- Nothing changes in what any lane builds or what the hub does.
- **Revisit** when a later decision adds a member that undoes a link or makes another kind of link,
  or provides for admitting a second person.

## Alternatives considered

- **Name ADR-0420 or ADR-0429 in the pairs**, since their clauses do the replacing. Rejected: §6's
  reasons. A pair would point at an ADR whose own text does not state it.
- **Record it on ADR-0373 alone, as a header edit with no ADR**, as #4043 offered. Rejected by the
  coordinator: a header record "presupposes the superseding ADR *exists*" (ADR-0070 §1), and no ADR
  states this replacement.
- **Replace ADR-0367 §1:5's limb for an entity's link too.** Rejected: the limb never reached one
  (§4's note), and a record where no sentence becomes false is a book-keeping record ADR-0082 §1
  forbids a reviewer to demand.
- **Put the pair on ADR-0366 §3:3.** Rejected: that clause's own condition has passed, and ADR-0367
  §1:5 is what binds (§6).
- **Supersede ADR-0420's header bullet or ADR-0429's scope.** Rejected: neither decides anything,
  so correcting them is an amendment (ADR-0070 §1).
