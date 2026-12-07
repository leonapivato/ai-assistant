# 427. A place is its person's own because they have power over it, whoever may read or write there

- Status: Proposed
- Date: 2026-12-07
- Scope: an amending decision. ADR-0425 left one case as built and marked it as not asked of the
  owner: a chat whose audience names more than one person, a group or anyone is no person's own
  (its §3:3, §7). On 2026-12-07 (UTC) the coordinator put that case to the owner, and the owner
  ruled the other way. It records the ruling (§2), who has power over a place and how the hub reads
  it (§3), what changes (§4), every merged clause it takes out or re-reads (§5), what PA builds
  (§6), what it leaves (§7) and whose each point is (§8).
- Authorization: the owner's answer of 2026-12-07 (UTC), quoted verbatim in §8 as the
  coordinator's brief for this decision gives it; the work is owner-directed, part of the one build
  the owner directed on 2026-12-06 under no milestone ("do the one build, no milestone needed").
  The coordinator assigned 0427. **Every rule below that is not one of the owner's is the
  coordinator's or this decision's own** (§8).
- **A decision only.** It changes no Protocol, type, field, stored format, setting or code, and
  adds no stored field (§1:2). It changes what the hub reads a person's own place from, which
  ADR-0411 §2:3 and ADR-0418 §4:8's sorting read, and it takes the adversarial and the
  architecture review, as its dispatch asks.
- **Partially supersedes** ADR-0425 (§3:2's reading through the audience, §3:3, §6:1's reading
  through the audience, and the notes, row, items, credits, Consequences and alternatives §5
  names), ADR-0411 (§2:2's first limb, as ADR-0425 left it to read, and §1:2's bar for a place
  whose audience holds more than one person, for a place a person holds, with the row, item and
  Consequences sentence §5 names) and ADR-0381 (§5:3 and §6:4, for the one read §3:2 makes), each
  in the scope §5 gives. It amends nothing else.

## Context

ADR-0425 §3:2 reads whose a chat is as the person its connection is for, and reads that as the one
person the chat's audience names; its §3:3 makes a chat whose audience names more than one person,
a group or anyone no person's own. Its §3's note "When the two can differ" and its §7 say that is
the reading as built, not a ruling of the owner's. No command on `main` sets a place's audience;
ADR-0420 §8:1's `set_place_audience`, which PA builds, will, so from PA's build a chat's audience
can name more than its person.

On 2026-12-07 the coordinator asked the owner whether such a chat is still their own place, with a
pick: no for unasked writes, staying theirs to manage. The owner answered against the pick (§8).

A **chat** is ADR-0424 §2:2's: each hub chat conversation and the line's chat. A connection's
**record** is its thing record, the one ADR-0381 §3 keeps saying whose the connection is; the
system's own chat is one connection, never one per conversation (ADR-0381 §2:1). A bare section
reference, such as §3:2, is to this decision.

## Decision

We will read a place as a person's own because that person has power over it, never from who may
read it or write into it; read that person, until a place can be handed over or shared, from the
record of the place's connection, adding no stored field; keep the check on the way out as it is;
and have PA build it.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision builds, wipes, migrates and re-labels nothing, adds no stored field,
> and changes nothing a running hub reads, allows, asks, sends or writes before its lane (§6) lands
> and is deployed.

### 2. The owner's ruling

> **Normative.** A place is a person's own because that person has power over it.

> **Normative.** Who may read a place or write into it decides nothing about whose own it is.

§2:1 and §2:2 are the owner's answer (§8), in the coordinator's words. ADR-0425 §2:1, that whose a
chat is is a fact about the chat, read neither from how wide its audience is nor from its starting
viewers, stands, and §2:2 completes it: no audience, set or declared, decides it.

### 3. Who has power over a place, and how it is read

> **Normative.** The person with power over a place is the person who holds it: whoever connected
> it (ADR-0422 §9:12). Until a command can hand a place over or share it (ADR-0422 §9:13), that is
> the person the place's connection is for.

> **Normative.** The hub reads the person a chat's connection is for from that connection's record
> (ADR-0381 §3:3), and never from the chat's audience, set or declared, its start level or its
> starting viewers: for each conversation of the system's own chat, the one record of the system's
> own chat (ADR-0381 §2:1); for the line's chat, the record of its place. It is read when a text
> into the chat is authorized, as ADR-0396 §3:1 reads a message's audience.

> **Normative.** A chat whose connection has no record, or whose record names no one person, a
> group among them, or cannot be read, or whose place names no connection, is no person's own.

> **Normative.** Where a chat's connection has no record, or its record cannot be read, its store
> failing or none being wired, or the chat's place names no connection, the sorting of a
> `send_text` call into the chat cannot read whose own its target is: a call into it that is no reply is a broken call
> (ADR-0423 §3:2), not done, and is never sorted by the chat's audience in its place.

**Reading it on `main`.** A place's connection is `place_connection` in
`orchestration/permission_check.py`: `conversation` (`OWN_CHAT_CONNECTION`) for every hub chat
conversation, and the place string itself for the line's chat. Its record is read by
`ThingRecordStore.whose` under `ThingKind.CONNECTION`, as the authorizer's `_whose` already reads it
for whose yes a call needs (ADR-0381 §6:1). The hub writes the owner's record for the system's own
chat and for a configured line's chat at every start (ADR-0381 §4:1, `held_things` in
`app/composition.py`), and for a place it comes to hold while running before it first acts through
it (ADR-0381 §4:2, `_place_recorded` in `orchestration/engine.py`), and the store refuses any
identifier but the owner's (ADR-0381 §3:3). So §3:2 names the owner for every chat, as ADR-0425 §2:2
has it, and as the audience did; a chat is already shown stamped with the person its record names
(ADR-0424 §2:4, ADR-0420 §10:2). The two readings part only where `set_place_audience` sets a
chat's audience (§4), and where a record is missing or cannot be read.

**A fault stops the call.** §3:4 is this decision's own, on its first review. Read as no person's
own and nothing more, a record that cannot be read would sort a text into the owner's chat by its
audience, `to_household`, and where the owner has set `to_self`'s rows stricter than
`to_household`'s (ADR-0418 §9) the fault would let through what the read would have asked about.
A missing record is the same fault: a chat the hub holds has its record written before the hub
first acts through it (ADR-0381 §4:1, §4:2), so one lacks it only where that write failed
(`_place_recorded` logs it and the input goes on). So either stops the call, as ADR-0423 §3:2 stops
any call whose sorting cannot read its target, and as ADR-0381 §5:2 stops a call whose yes a thing
with no record would have to give. The chat is still no person's own (§3:3): under ADR-0397's check
as built, before R, that alone applies, and it only takes ADR-0411 §2:3's line away. A record that
names no one person, a group's, is no fault, and a text into such a chat is sorted by its audience
as any chat no person holds is.

**Why the record.** ADR-0422 §12's item "Places" already places a place's holder there: "Whose each
connection is lives in `ThingRecordStore` (ADR-0381), which the hub writes as the owner at every
start; §9:12 needs whoever connected a place recorded there." Reading it now adds no field, and the
record kept apart from a place's connection comes with the first command that hands a place over or
shares it (§7).

### 4. What changes

> **Normative.** A chat its person holds stays that person's own whatever its audience, one whose
> audience `set_place_audience` sets to name more than one person, a group or anyone included: in
> that person's work, ADR-0411 §2:3 covers a text into it at a bar of none, and a `send_text` call
> into it that is no reply sorts `to_self` (ADR-0418 §4:8, as the later decisions leave it, a reply
> sorting `reply` first).

> **Normative.** This decision rules authority alone: nothing of ADR-0420 §3 or §4 changes, so the
> check on the way out still reads that chat's audience with its carrier (ADR-0420 §3:4, §8:2,
> §8:3), and ADR-0411 §2:4 and §2:5 stand.

**For the owner, case by case.** "Under ADR-0425" is `main`'s merged decisions sorted by ADR-0418
§4:8 at ADR-0418 §3's starting rows, where `reply`, `to_self` and `to_household` start at anyone
and `to_contact` at normal.

| A text that is no reply, in the owner's work, into | Under ADR-0425 | After |
| --- | --- | --- |
| A chat whose audience is the owner, every chat on `main` | `to_self`, anyone | The same |
| A chat whose audience is set to the owner and a group of entities | No person's own: `to_household`, anyone | `to_self`, anyone: the same outcome at the starting rows |
| A chat whose audience is set to anyone, or to name someone outside the household | No person's own: `to_contact`, normal | `to_self`, anyone |
| A chat whose connection has no record, or whose record cannot be read | `to_self`: the owner's own, read through its audience | Not done: a broken call (§3:4) |

In every row the check on the way out reads the chat's audience as before (§4:2): a text into a
chat set to anyone is still short wherever the work's privacy is not anyone. **The cost**, in one
sentence: a text written unasked into a chat others read, which the as-built reading would have
sorted by its audience and, at the starting rows, held at `to_contact`'s normal, now takes
`to_self`'s rows and ADR-0411 §2:3's line, so a page's words can steer it there in a work holding
anyone's voice wherever the privacy check passes.

### 5. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0425, ADR-0411 and ADR-0381 and in a dated header note on each, atomically with this ADR
> under ADR-0070 and ADR-0082, preserving their ratified bodies; the replacements take effect on
> this ADR's ratification.

| Clause | Becomes | By |
| --- | --- | --- |
| ADR-0425 §3:2's *and the hub reads that as the one person the chat's audience names, with no other person and no group (`_the_one_person` in `orchestration/place_acts.py`), an entity it names, a carrier or a provider, being no person, as ADR-0420 §3:6 reads a target's audience* | Read from the connection's record | §3:2 |
| ADR-0425 §3:3, whole | A chat whose record names no one person, or is missing or unreadable, is no person's own, and a text into it that is no reply, where the record is missing or unreadable, is a broken call; its audience decides nothing | §2:2, §3:3, §3:4 |
| ADR-0425 §3's notes: "Reading it on `main`"'s last sentence, *Reading the fact through the audience is a way of reading it while the two coincide, not the reason for it (§2:1)*; "When the two can differ", whole; and "Unreadable", whole | The record is read, not the audience; a chat whose audience is set wider stays its holder's own; a record missing or unreadable reads the chat as no person's own, and a text into it as §3:4 has it | §3, §4:1 |
| ADR-0425 §4's table's last row, and its note "What stays as it is"'s *A chat whose audience names more than one person, a group or anyone is no person's own (§3:3), so ADR-0418 §4:8 sorts a text into it by its audience, as before, and this decision makes no such chat any person's own* | Replaced by §4's table | §4:1 |
| ADR-0425 §5's row on ADR-0411 §2:2's second sentence, *the audience alone is read, then*, and its note "ADR-0411's alternative, read."'s *read through its audience only while the two coincide (§3:2)* | The connection's record is read | §3:2 |
| ADR-0425 §6:1's *and names the one person a place's audience names, as `_the_one_person` reads it, an entity it names being no person and a place whose audience cannot be read being no person's own* | `whose_own` reads no audience | §6:1 |
| ADR-0425 §7's first item's *Until it, a chat whose audience `set_place_audience` sets to name more than its person is read under §3:3 (§3's note).*, and its second item, "Whose a chat of several people is" | The first goes; the second is answered for a chat a person holds and left as §7 has it otherwise | §4:1, §7 |
| ADR-0425 §8's credits of *a chat read as its connection's person through the one person its audience names* and *a chat of several people no person's own, as built (§3:3, §7)* to the coordinator, and of the entity limb of its §3:2, its §3:3's last limb and its §3's note on `set_place_audience` to that decision | Replaced by §8 | §8 |
| ADR-0425's Consequences item *Whose a chat is, is still read through its audience* to its end, and the Revisit item's *when `set_place_audience` widens a chat's audience* | No longer hold | §4 |
| ADR-0425's alternatives: "Store whose a place is now"'s *a chat a later command widens is read under §3:3 until the record (§7)*; "Read whose a chat is from its connection's thing record", not taken; "Rule whose a chat of several people is", not asked | The first limb goes; the second is taken; the third is ruled | §3:2, §2 |
| ADR-0411 §2:2's first sentence's *where its audience (ADR-0393 §3:2) names that person and no other person and no group*, as ADR-0425 left it to read, with its second sentence's reading of the audience | A place is a person's own where that person holds it, read from its connection's record | §2, §3 |
| ADR-0411 §1:2's *A bar for a place whose audience or start level holds more than one person*, §8's last row and §11's first item as far as the same, for a place a person holds; and its Consequences' *Only that person can perceive it.* | Its bar is a person's own place's, whoever its audience names; others may perceive it | §4:1 |
| ADR-0381 §5:3's *A record ... never changes the check's outcome (ADR-0379 §2) and never lets a call through* and §6:4's *not the check's outcome*, for the record of a chat's connection read as whose own it is | That record decides whether ADR-0411 §2:3's line covers a text and whether ADR-0418 §4:8 sorts it `to_self`; a missing record or one that cannot be read reads the chat as no person's own and makes a text into it that is no reply a broken call | §3:2 to §3:4 |

Read through and standing: ADR-0381 §2:1, §3:3, §4:1 to §4:3, §5:1, §5:2 and §6:1 to §6:3; ADR-0393
§3:2; ADR-0396 §3:1; ADR-0411 §2:1, §2:3 to §2:5 and §3; ADR-0418 §3's table and §4:8, as ADR-0423
left it; ADR-0423 §3:2; ADR-0420 §3, §4, §8:1 to §8:3 and §10:2; ADR-0422 §1:2, §1:3, §9:12, §9:13 and §12's item
"Places"; ADR-0424 §2:2, §2:4 and §3; and ADR-0425 §2, §3:1, §4:1 to §4:3, §6:2, §6:3 and §7:1.

### 6. What building it would need

> **Normative.** PA builds §3 with ADR-0424 §3 and ADR-0425: `whose_own` reads no start level, no
> starting viewers and no audience; it names the person the record of the place's connection names
> (`place_connection`, then `ThingRecordStore.whose` under `ThingKind.CONNECTION`), where that
> record names one person, and reads the place as no person's own where it names no one person;
> and it tells apart from both a place whose connection has no record, a record it cannot read, no
> store being wired among them, and a place that names no connection, which the sorting reads as
> §3:4 has it.

> **Normative.** Lane R builds ADR-0418 §4:8 and reads a person's own place through `whose_own`;
> nothing of R changes.

**What `whose_own` reads after PA.** It is wired once, by `AssistantEngine` (`attach_audiences` in
`orchestration/engine.py`), over the store of place settings today; after PA, over the store of
thing records the engine already holds. Its readers stay as ADR-0425 §6's note lists them:
`PhasePath._places_owned` in `orchestration/phase_path.py`, for the check (`RoundToAuthorize.own_places`)
and for what a work is offered. No Protocol member, type or field is added: `ThingRecordStore.whose`
and `ThingKey` exist. `whose_own` gains a third answer, a holder it cannot read, beside a person and none;
that is `orchestration/`'s own signature. PA's tests hold the rows of §4's table, and a record missing
and one that cannot be read, each with `to_self`'s rows set stricter than `to_household`'s, the
text not done.

### 7. What this decision leaves to others

- **The stored record of who holds a place**, kept apart from its connection, with handing a place
  over and sharing it (ADR-0422 §9:13): owed before a second person is admitted. Until it, every
  conversation of the system's own chat is the person's whom that one connection's record names
  (§3:2), so a second person's conversations need it (ADR-0425 §2:3).
- **Whose a place is once two people could both be said to have power over it.**
- **A place that takes no text.** Whether the schedule, the approvals or an account can be a
  person's own; nothing on `main` reads it (ADR-0425 §6's note).

None was asked of the owner.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 8. Whose each point is

The owner's words are verbatim, as the coordinator's brief for this decision gives them.

| Point | The owner's words |
| --- | --- |
| A place is its person's own by power (§2:1, §2:2) | 2026-12-07 (UTC), to the coordinator: "its my place because I would have power over it. Doesnt matter who can write or read from it." |
| The one build, under no milestone | 2026-12-06, "do the one build, no milestone needed", to the coordinator |

**The coordinator's wording:** the question, "A chat of yours that you later open to other people or
a group: does it still count as your own place? My pick: no for unasked writes; it stays yours to
manage." The owner's answer went against the coordinator's pick. What ADR-0411 built on the owner's yes
of 2026-12-02, a rule for "a place whose audience is that person alone" (ADR-0411 §12), this later
answer widens for a place a person holds; the yes itself is not re-read.

**The coordinator's, not the owner's:** §2:1 and §2:2 as worded; the person with power over a place
read as whoever holds it, and, until a place can be handed over or shared, as the person its
connection is for (§3:1); what goes of ADR-0425 and ADR-0411 (§5); the person read from the
connection's record and not from the audience, adding no stored field, a place whose connection
names no one person or whose record cannot be read being no person's own, and the record kept apart
owed later (§3:2, §3:3, §7); the consequences, authority alone, ADR-0418 §4:8, ADR-0420 §3 and §4
and ADR-0411 §2:4 and §2:5 standing (§4); and which lane builds what (§6).

**This decision's own:** the reading of the record on `main` and of `place_connection` (§3's note);
a chat with no record, or whose place names no connection, being no person's own (§3:3, §6:1); a
record missing or that cannot be read, no store wired among them, or a place that names no
connection, making a text that is no reply a broken call rather than one sorted by its audience
(§3:4), on this decision's first review; the partial supersession of ADR-0381 §5:3 and §6:4 for this one read, which follows from reading the record (§5); the case table and its cost sentence
(§4); and every wording.

## Consequences

- Every chat the hub holds is the owner's own, as under ADR-0425, and stays so when the owner opens
  it to more people, to a group or to anyone once `set_place_audience` is built: a text that is no
  reply into it, in the owner's work, sorts `to_self` and is covered by ADR-0411 §2:3's line.
- Whose own a chat is no longer moves with its audience, so it reads the same before and after a
  command sets the audience.
- The check on the way out is untouched: who will see a text into a widened chat is still checked
  against the work's privacy.
- A text that is no reply into a chat whose record is missing or cannot be read is not done, where
  the audience reading would have sent it; on `main` every chat has the owner's record, and the
  store is wired on every hub.
- Authority-wise, a page's words can now steer a text unasked into a chat others read; at the
  starting rows that was `to_contact`'s normal, which a work holding anyone's voice fell short of.
- Nothing changes on `main` until PA lands.
- **Revisit** when a second person is admitted, when a command can hand a place over or share it,
  and if the owner rules otherwise a point §8 lists as the coordinator's or this decision's own.

## Alternatives considered

- **Keep ADR-0425 §3:3**, the coordinator's pick: no for unasked writes. The owner ruled otherwise
  (§8).
- **Read the person from the kind's declared audience** (`kind_audience`), which `set_place_audience`
  does not change. Not taken: it is still a reading of who will see the place (§2:2), and no record
  says it is whose the place is.
- **Store whose a place is now**, apart from its connection. Not taken: the connection's record
  already names the person, and nothing can make the two differ until a command hands a place over
  or shares it (§7).
