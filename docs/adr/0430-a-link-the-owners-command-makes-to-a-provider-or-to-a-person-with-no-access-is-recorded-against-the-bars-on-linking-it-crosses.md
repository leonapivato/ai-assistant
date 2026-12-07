# 430. `link_entity` makes a link, and ADR-0373 §6:1's bar on linking gives way for it alone

- Status: Proposed
- Date: 2026-12-07
- Scope: a record decision of the one build of ADR-0413, ADR-0414 and ADR-0415. ADR-0420 §8:8 adds
  an engine member that makes a link, against ADR-0373 §6:1, and ADR-0420 records no supersession
  ([#4043](https://github.com/leonapivato/ai-assistant/issues/4043)). This decision says which
  clause gives way (§2), what stands (§3), what it changes for the build (§4), the records it
  writes (§5), whose each point is (§6) and what it leaves (§7).
- Authorization: the coordinator's ruling, given in the dispatch of this lane; no owner sentence
  is quoted and none was asked. The work is owner-directed and under no milestone (the owner,
  2026-12-06: "do the one build, no milestone needed"). The coordinator assigned 0430.
- **A decision only, on paper.** It adds no member, type, field or stored shape, changes no
  Protocol or code, and changes nothing a lane builds (§4), so the adversarial review is its
  required set.
- Partially supersedes: ADR-0373 (§6:1, for `AssistantEngine.link_entity` alone), in the scope §5
  gives.
- **Amends** ADR-0420 (its header's *Supersedes and amends nothing* and §16's first sentence, on
  that one point), in the scope §5 gives.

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
condition, so nothing meets it, and both clauses are ratified.

ADR-0429 replaced §6:1 for `AssistantEngine.create_person` alone (ADR-0429 §11) and left
`link_entity`'s case outside its fence. The lane that builds `link_entity`, PA (ADR-0420 §15),
would otherwise meet two merged clauses that contradict each other.

## Decision

We will keep ADR-0420 §8:8 as merged, replace ADR-0373 §6:1 for `AssistantEngine.link_entity`
alone, and record both on the two ADRs.

### 1. Status and scope

> **Normative.** This decision adds no member, type, field or stored shape, and builds, wipes and
> migrates nothing.

### 2. The ruling

> **Normative.** ADR-0420 §8:8 stands as merged: `AssistantEngine.link_entity` ties the account of
> a connection the hub holds to an entity by `IdentityStore.link`, from an act of
> `LinkActHow.command`, making a link and adding that account identifier.

> **Normative.** ADR-0373 §6:1 is replaced for `AssistantEngine.link_entity` alone: it bars that
> member neither from making the link ADR-0420 §8:8 gives it nor from adding that account
> identifier.

ADR-0420 §8:8 is the later, narrower clause, and an engine member that ties a provider's account
to its entity is what ADR-0420 §8 and its deploy step 5 (ADR-0420 §14) need. What was missing
is the record.

### 3. What stands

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
  account as an entity's and is recorded from none of them. It stands as ADR-0420
  §8:8 says, until a command ends it, and no following of the configuration or of a device's
  admission ends it. ADR-0420 §8's note adds that no command of the one build ends one.
  ADR-0420's text says no more than that, and this decision adds nothing.

ADR-0373 §2:1, the three members that decision gave `AssistantEngine` for links and levels, is
not touched: `link_entity` is ADR-0420's member, as `create_person` is ADR-0429's.

### 4. The build

> **Normative.** This decision changes no lane: PA builds `AssistantEngine.link_entity` as ADR-0420
> §8:8 and §15 have it, and the deploy runs ADR-0420 §14's step 5 as written.

The one build lands ADR-0420's commands as written (ADR-0422 §1:3).

### 5. Records

> **Normative.** This numbered draft records its replacement on the status line of ADR-0373 and in
> a dated header note there, and its correction of ADR-0420's statement in a dated header note on
> ADR-0420, atomically with this ADR under ADR-0070 and ADR-0082, preserving both ratified bodies;
> each takes effect on this ADR's ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0373 §6:1 | Replaced for `link_entity` alone; binds every other member, save `create_person`, and `link_entity` in its other limbs | §2:2, §3:1 |
| ADR-0373 §6:2, §6:3 | §8:8 is the later decision §6:2 waits on; a `command` link stands as §8:8 says | §3's list |
| ADR-0420 §8:8 | Stands as merged | §2:1 |
| ADR-0420 header, §16's first sentence | Wrong on this one point; amended by a dated note | §5:1 |

**Why the pair on ADR-0373 names this decision, not ADR-0420.** The words that do the replacing
are ADR-0420 §8:8's, but the pair names the ADR that states the replacement:

- ADR-0070 §4 has a consumer defer a pair's scope to the ADR it names, since "the authoritative
  extent of what was replaced is stated by the superseding ADR itself". ADR-0420 states none and
  says it supersedes nothing, so a pair naming it would send a reader to a text that denies the
  pair.
- Under ADR-0070 §1 a reader holding only ADR-0373 would now act differently, which takes "a new
  ADR that supersedes the old one". ADR-0082 §1 owes the record where "the later ADR amends a named
  clause … and the later ADR states which clause, in its own text". This decision is the one that
  names §6:1.
- ADR-0088 §4 makes `- Partially supersedes: ADR-A` in the superseding ADR's header the reverse
  record, read against ADR-A's status line. This decision carries one; ADR-0420, whose header is
  not rewritten, cannot.
- ADR-0429 wrote the same pair, naming itself, for `create_person`.

**Why ADR-0420 gets a dated note and no status pair.** Nothing ADR-0420 decided changes: §8:8
stands. What is false is its statement, in the header and in §16's first sentence, that it
supersedes nothing. Correcting that changes no decision, so under ADR-0070 §1 it is an amendment,
recorded as an appended dated note. ADR-0420's status line carries the leading `Partially
superseded by` token, so under ADR-0082 §2 the note is the whole record. No ratified sentence of
ADR-0420 is rewritten.

### 6. Whose each point is

**The coordinator's:** that ADR-0420 §8:8 stands and ADR-0373 §6:1 gives way for `link_entity`
alone (§2); that nothing else of ADR-0373 §6 moves (§3:1); and that no lane changes (§4).

**This decision's own:** which ADR the pair on ADR-0373 names, and that ADR-0420 takes a dated note
rather than a pair (§5); the reading of §6:2 and §6:3 (§3's list) and of ADR-0373 §2:1; and every
wording.

No point is the owner's.

### 7. What this decision leaves

- **ADR-0366 §3:3 as ADR-0367 §1:5 holds it**, "only accounts to the owner's own identity", against
  the links to entities (ADR-0417 §5:1, ADR-0420 §8:8) and to a person with no access (ADR-0429
  §3:1). That is [#4048](https://github.com/leonapivato/ai-assistant/issues/4048), outside this
  decision.
- **Who may undo a link, and any member that does**: ADR-0367 §7:10, and ADR-0429 §12.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

## Consequences

- The lane that builds `link_entity` reads one rule: ADR-0420 §8:8, with ADR-0373 §6:1 recorded as
  giving way for that member.
- ADR-0373's status line now names every engine member that makes a link: `create_person` (ADR-0429)
  and `link_entity` (this decision).
- Nothing changes in what any lane builds or what the hub does.
- **Revisit** when a later decision adds a member that undoes a link, or another member that
  makes one.

## Alternatives considered

- **Name ADR-0420 in the pair on ADR-0373**, since its clause does the replacing. Rejected: §5's
  reasons. A pair would point at an ADR whose own text says it supersedes nothing.
- **Record it on ADR-0373 alone, as a header edit with no ADR**, as #4043 offered. Rejected by the
  coordinator: a header record "presupposes the superseding ADR *exists*" (ADR-0070 §1), and no ADR
  states this replacement.
- **Supersede ADR-0420's header bullet.** Rejected: the bullet decides nothing, so correcting it
  is an amendment (ADR-0070 §1).
