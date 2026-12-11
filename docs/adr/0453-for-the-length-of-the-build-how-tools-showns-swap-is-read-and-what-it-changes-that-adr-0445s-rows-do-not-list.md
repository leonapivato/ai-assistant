# 453. For the length of the build, how tools shown's swap is read, and what it changes that ADR-0445's rows do not list

- Status: Proposed
- Date: 2026-12-11
- Scope: lane PT-b, tools shown's swap (ADR-0445 §2:3), and what it does that ADR-0445 leaves
  open or §13's rows do not name, holding for the length of the build alone, each point until the
  moment §10 names for it. It states its status and scope (§1); the one change (§2); a chat whose
  speaker the start holds only by a live read (§3); when a chat's stamp is kept, and a takeover
  (§4); what a chat's stamp is formed from, and a stamp that cannot be formed (§5); the test's
  arguments, and what PT-b removes (§6); what a model is told (§7); outcomes ADR-0445 §13 does
  not list (§8); what changes against `main` (§9); what ends when (§10); earlier decisions (§11);
  what it leaves (§12); and whose each point is (§13).
- Authorization: the coordinator's rulings of 2026-12-11, given to the lane that wrote this
  decision, which the coordinator assigned 0453; two of them given anew, and two corrected, after
  that lane stopped on its check of them, and one given after it stopped on its first draft (§13). The work is owner-directed and under no milestone,
  by the owner's direction of 2026-12-06 that the one build needs none. No owner sentence is
  quoted here and none was asked: **every rule below is the coordinator's ruling, and every
  wording this decision's own** (§13).
- **A decision only; not a contract-surface decision.** It changes no Protocol, type, field,
  store, stored shape, wire frame or code, and fixes no Protocol member's documented meaning and
  no `core` type: every point is a reading of what PT-b builds in `orchestration/` and the
  composition root (§1:3).
- **Partially supersedes**, for the length of the build, ADR-0445 (§2:3, in *as a kept step where
  §10:4's test holds for it*, and §4:1, each for a chat whose own stamp passes the test only
  because the start holds its speaker by a requester's live stamp: §3); and **amends** ADR-0445's
  unmarked Consequence *What changes for a person is little, and it is listed in §13* (§8, §9)
  and ADR-0452's unmarked §7, where it says the engine offers spawn only to a person's work (§11).
  It amends nothing else.

## Context

ADR-0445 §2:3 gives lane PT-b "the rest: every chat's own stamp as ADR-0420 §10:2 and ADR-0424 §2:4
have it, as a kept step where §10:4's test holds for it; ADR-0420 §10:4's test over the stamps,
reusing the test PI-b builds for ADR-0420 §9:5 where it is the same test; §3 to §5 and §7 of this
decision; ADR-0420 §10:5 with §11; §8; and §9." PT-a has merged. A read-only survey of `main` for
PT-b, made before any of its code, found points the merged text leaves open and outcomes ADR-0445
§13 does not list; ADR-0445 §15:1 bars citing it for a case its rulings do not name. The
coordinator ruled each point; the lane writing this decision checked each ruling against the
merged text and the code, stopped on two, and on a third once drafted, and the coordinator ruled them anew (§13). ADR-0450,
ADR-0451 and ADR-0452 did the same for earlier lanes.

**As read**, on `main` at `e41d442b4`; on PI-b1's branch (orchestration/the-privacies-a-work-holds,
draft PR #4143) at `e03b23e14`, based on `eb1d79202`; and on PI-a's (core/the-sight-by-stamps,
draft PR #4115) and PO-d1's (orchestration/the-swaps-reads, draft PR #4147). None of the three is
merged, and nothing below says that any is. *Read* means read in the text or the code; *evaluated*
means run by this lane on `main`'s `core` functions and on PI-b1's branch text of its test, loaded
beside `main`'s private skip rule; *not driven* means no run through the engine or the composition
root establishes it.

- **Where connections are listed.** Every planning round lists the work's connections afresh
  (`PhasePath._scheduled`, "every round of every work is shown its connections", ADR-0364 §3:1),
  through `Engine._shown_connections`, which reads the recent conversations through the store
  bound to the work's sight. Nothing lists them at admission. *Read.*
- **A label once minted.** A `send_text` names a place by its `L` label from the work's label
  book (`PhasePath._text_place`), and a work that keeps no list may send into any labelled place
  that takes a text (`shown_places`, built from the book in `PhasePath._authorize`): a label from
  an earlier round resolves at a later one. *Read.*
- **The start test.** PI-b1's branch builds `start_check.changes_nothing_at_start(stamp, *, start,
  starting_privacy, requesters, trusted)`: the stamp's viewers cover the starting privacy, and its
  voice is skipped or its speaker is held in `start` at a lowest sureness no higher than the
  stamp's own. The `start` it is handed is `ActivationState.start_score`, the trigger's score
  taken together with a live stamp of each of the trigger's senders as the authority check reads
  them (ADR-0441 §4:2), so a requester's voice is held there whether or not the trigger's score
  holds a stamp of theirs. Its `trusted` must name each person requester and no one else, or it
  raises. *Read.*
- **Who the start holds.** ADR-0445 §6:1 has the start hold "the starting stamps ADR-0420 §6:2
  gives and the work's requesters"; a stored stamp holds no `strong` and no `confirmed` (`Sureness`'s
  documentation). *Read.*
- **Where a chat's stamp is read from.** One thing record serves the system's chat, whichever
  conversation (`place_connection` gives `OWN_CHAT_CONNECTION`); place settings are kept per place
  (`place_acts.starting_viewers_of`). *Read.*
- **The reads that swallow a fault.** `place_acts.starting_viewers_now` reads a fault reading the
  settings as viewers of no one and a fault reading the carrier as an unidentified carrier;
  `place_acts.viewers_resolved` reads a fault reading a group as no members. Each is narrower than
  the truth. *Read.*
- **What the phase holds.** `PhasePath` is given a table store and a thing record store and no
  identity store and no place settings store; its `tables` is read by `PhasePath._narrowed` and
  `PhasePath._tables_now` alone. *Read.*
- **The words.** Planning's judge refuses a call naming no offered capability with "no capability
  of that name was offered" (`RefusedCall` in `orchestration/planning.py`), and `_text_place`
  answers a label naming no connection with "names no connection you were shown" and the
  connections the work may name. *Read.*
- **An item's `where`.** `_Request._where` gives an item's place a label, and the Connections
  section an entry for it, where `PlanningInputs.shows` lets it; on `main` that is `CouldUse.shows`,
  which weighs the system's chat as one connection. *Read.*
- **A name in an entry.** In a work that is no person's, `_Naming.reaches` gives the name the
  phase read for the owner (`place_name`), and `_Request._entry` prints it as a connection's
  `reaches` where its kind reaches people and as the email account's "of …'s". *Read.*
- **Test helpers.** PI-b1's tests import `tests/orchestration/test_phases_approval_outcome.py`,
  which imports `_DECLARED_BOOK` from `tests/orchestration/test_phases_could_use.py`; 79 of the 87
  test files that build a phase harness or an engine harness wire no thing record store (by grep).
  *Read; the count evaluated.*

**Words** are ADR-0420's, ADR-0424's and ADR-0445's: a declaration, a connection, a **chat** and
**no chat** (ADR-0424 §2:2), a stamp, the start, the starting privacy, **the entry** (ADR-0445
§4:2), a work that is no person's, the build, the last lane. **The test** is ADR-0420 §10:4's,
over a stamp. A **live stamp** is a requester's stamp as ADR-0441 §4:2 has the authority check read
it. A chat's **classification** is whether it is kept at its own stamp, shown by the entry, or not
shown (ADR-0445 §7:2). **Shape A** is a work whose trigger's score holds no stamp of a speaker that
its requesters' live stamps hold. A bare section reference, such as §3:1, is to this decision.

## Decision

We will build PT-b as one change; leave unkept, and show by the entry, a chat whose own stamp
passes the test only through a requester's live stamp; keep and classify each chat's stamp at the
first round that shows it, once for the work, and give a taking work none of the stopped work's;
form a hub chat conversation's stamp from its own place's starting viewers, and read every fault in
forming it as a stamp not formed; hand the test the requesters' trust marks, or none; answer a
call naming what was not shown as one naming nothing; give an item's `where` an entry by the same
test; say whose an entry is in the hub's words in a work that is no person's; and record seven
outcomes ADR-0445 §13 does not list. We will also say when each point ends and what each changes
against `main`.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §8 hold from this decision's merge, each until the moment §10 names for it
> and at the latest until the last lane, describe what the hub does from PT-b's merge, and decide
> nothing about the finished design.

> **Normative.** A lane building this decision changes no Protocol member and adds no `core` type,
> field, value, stored shape or wire frame.

§1:3 holds PT-b to no more than ADR-0445 §1:3 does. What PT-b adds to say where a chat's stamp
comes from, a `ShownSource` member and the place beside a kept step, is `orchestration/`'s and
held in memory, "stored by no record" (`ShownStamp`, *read*).

### 2. One change

> **Normative.** PT-b is built as the one change ADR-0445 §2:1 and §2:3 name, one lane and one
> pull request, and is not cut into a change of values read by nothing and a swap.

**Why.** The one cut the survey found is values first: each chat's stamp formed and classified by
the test, read by nothing, then the swap. It buys review size and not merge order: the first piece
imports PI-b1's test, and PI-b1 merges after PI-a (ADR-0449 §2:6). No other piece leaves `main`
working and moves nothing: §8 of ADR-0445 alone would refuse at the judge a call `main` checks and
runs (its row 7, an entity requester's call made anyway), so it alters what a call does and is
bound by ADR-0445 §2:5's *after PI*. The one piece that moves no production outcome is the branch
`LookUps._connections_search` takes where `owner_records` is false, which production never passes
where the cut decides (`pass_owner_records`): one reader, not a part. *Read.*

**A reading.** ADR-0445 §2:3's bare "§11" is ADR-0445's own §11, by its rule that a bare section
reference is to that decision; PT-b builds nothing of ADR-0420 §11.

### 3. A chat whose speaker the start holds only by a live read

> **Normative.** For the length of the build, where a chat's own stamp passes the test only because
> the start holds its speaker by a requester's live stamp, and the trigger's score holds no stamp
> of that speaker, the stamp is not kept and the chat is shown by the entry (ADR-0445 §4:2).

> **Normative.** §3:1 ends with a decision, made at the last lane at the latest, on what a
> requester's live stamp is in the finished design; this decision does not choose it.

**Why it is a supersession, not a reading.** ADR-0445 §6:1 puts the work's requesters in the start,
so in shape A the speaker is held there, the test holds, and ADR-0445 §4:1 has the chat "shown ...
with its own stamp", a clause §1:2 there says does not end with the build; ADR-0445 §2:3 has PT-b
keep that stamp. §3:1 does neither, so §11 records both superseded in part for the case.

**Why the stamp is not kept.** Kept, it would move the activation's derived values. *Evaluated* on
`main`'s `core`, a trigger's score of Unknown at a chat's viewers with `HUB_STAMP`, taken together
with that chat's own stamp (the owner, the same viewers, `normal`): `derived_say` goes from no
people to the owner, `derived_level` from none to `normal`, and `derived_home` from shared to the
owner's, while `privacy_of` does not move; the holders and the home of every write that takes in
the activation's score (ADR-0438 §3:1) would move with them (read, not driven), while no verdict
of the authority check would, the live stamp already holding the owner in the score it reads
(ADR-0441 §4:1). That held for a
hub default chat with providers, a hub sensitive chat and a sensitive line chat. Where the trigger's
score holds a stamp of the speaker, at `weak` or `normal`, a kept chat stamp moves no derived value
(*evaluated*), so §3:1's condition is exactly the case that moves. Not kept, the chat is shown by
the entry, whose `HUB_STAMP` every activation's score already holds from PT-a, so the score is
`main`'s; ADR-0445 §6's note, "its speaker is held in the start at a sureness no higher, so no
lowest sureness moves", stays true of every stamp PT-b keeps; and the survey's outcome N1 does not
occur.

**Where it is reached; this list is not exhaustive.** A work whose message was stamped Unknown when
it was written and whose sender was read as a person when it was taken in:

| Route | How established |
| --- | --- |
| The owner's forward on the line: the forwarded words are stamped Unknown at the place's viewers (ADR-0450 §2's third route, ADR-0452 §4's table), the work stays the owner's, and the owner is in the start by a live stamp alone | Read; not driven |
| A hub chat message from a device linked to no one when it was written, its sender read as the owner when it was taken in | Read (PI-b1's own test builds it by `admit_channel`); not driven |

**What it costs.** Such a work is shown its chats by the entry where they would pass, so its search
does not return them (ADR-0445 §5:1: "never a chat for its entry alone"); a text into one is
offered and checked as ADR-0445 §3:1 and §5:2 have it. It only narrows what is shown.

### 4. When a chat's stamp is kept, and a takeover

> **Normative.** A chat's own stamp is formed, tested and, where the test holds and §3:1 does not
> reach it, kept, at the first of planning's rounds that lists that chat; its classification is
> fixed then for the work, and no later round classifies it again.

> **Normative.** A chat first shown by a search's result or by an item's `where` is classified when
> it is first shown, as §4:1 has it, and fixed so.

> **Normative.** A work that takes another's inputs takes none of the stopped work's shown chat
> stamps: it lists and classifies its own chats as §4:1 has it.

**A reading of ADR-0445 §6:2.** §6:2 reads: "The stamps of what a work is shown at its start enter
the activation's score at admission, as kept steps that a re-run keeps; a chat first shown later, a
search's result or a conversation made during the work, enters when it is shown". No chat is
listed at admission: the Connections section is built at each planning round (the Context), and
ADR-0445 §6:1 sets the start, fixed at admission, against "the score as it stands when planning is
first briefed". So every chat is first shown later than the start, and §6:2's second limb is the
one that applies; its first limb reaches what PT-a keeps from admission (ADR-0450's Context).

**The strongest objection.** That same contrast in §6:1 shows ADR-0445 knew admission from
planning's first briefing and still wrote "at admission"; and §6:2's "a chat first shown later"
implies that some chats are shown at the start. Read so, §4:1 is a partial supersession of §6:2's
*at admission* for chats, recorded on ADR-0445's status line and in a dated note, with the same
outcome. A reviewer who holds that reading should have §11 take that record; nothing else here
changes with it.

**What it costs.** A write made before planning's first round, the episode's admission write and
what understanding writes, holds no chat's stamp. Every stamp PT-b keeps changes no derived value
(§3's evaluation), so only those writes' stamps differ, not their derived values; the owner's
inspection and export, which print a record's score whole (ADR-0450 §4), show the difference.

**Why a chat is classified once.** A kept step is never taken out. A chat made sensitive, or whose
record faults, after the round that classified it keeps its classification, and its label still
resolves for a `send_text`, which reaches the checks; on `main` a label once minted resolves at
every later round too (the Context). A later round lists the chat again and adds nothing.

**A re-run and a join.** A re-run keeps the kept steps (ADR-0445 §6:2) and classifies nothing
again. A join leaves the start as it was (ADR-0445 §6:1; PI-b1's `start_score` holds no joined
input's sender, *read*); a chat a join brings, such as the joined input's own place, is first
listed at a later round and classified then against that start. A join narrows the work's privacy
within the starting privacy, so a stamp whose viewers cover the starting privacy covers it still.

**A takeover (§4:3).** ADR-0445 §6's note left it to PT-b's brief. `ActivationState.take_inputs`
carries the stopped work's lowering alone (*read*); the stopped work's shown stamps are already on
its writes, and a stamp that passed its test might not pass the taking work's.

### 5. What a chat's stamp is formed from, and a stamp that cannot be formed

> **Normative.** A hub chat conversation's own stamp takes the starting viewers of that
> conversation's own place, and the line's chat's those of the line's place, each group they name
> resolved to its present members (ADR-0417 §3:7), and takes as its speaker the person the
> connection's thing record names.

> **Normative.** Where a read a chat's own stamp needs fails, of its place's settings, of a group
> its starting viewers name, of its carrier's link or of its thing record, the stamp is not formed,
> the fault is never read as viewers that cover, and the chat is shown as ADR-0445 §7:2 has it.

**§5:1, a reading.** ADR-0420 §10:2 stamps a connection with "the connection's starting viewers";
ADR-0424 §2:2 makes "each hub chat conversation" a chat, and ADR-0445 §7:1 asks whether a chat's
"settings cannot be read", which are per place (the Context). **The strongest objection:** the
stamp then takes its speaker per connection, from the one record of the system's chat, and its
viewers per place, two granularities in one stamp.

**§5:2, read with ADR-0445 §7.** ADR-0445 §7:1 reads: "A chat whose thing record is missing or
cannot be read, whose settings cannot be read, or whose starting viewers do not name the person its
record names, is not shown with a stamp of its own." §7:2: "Such a chat is shown by the entry
where it is the work's own origin, a place on the list of a work that keeps one, or a place where
an approval's request was asked, a text into it reaching the checks as on `main`; any other such
chat is shown by the entry only where it is the owner's own by a record that can be read, and is
otherwise not shown, a call through it answered as one through no such connection." So a fault
reading the settings, a group or the carrier's link, the record being readable, shows the chat by
the entry; a thing-record fault shows it by the entry only where it is the origin, a list place or
an asked place, and otherwise not at all. §5:2 adds the group and the carrier to §7:1's faults.

**Why the entry is the narrower outcome.** The entry and a chat shown at its own stamp are rendered
by the same `_Request._entry` (*read*); the entry says whose the chat is in the hub's words where
§7:3 reaches, holds nothing stored in the chat or written by a person (ADR-0445 §4:2), and is never
returned by `search_connections` (§5:1 there); a text into it is offered and checked, and written
only through the store bound to the work's sight (ADR-0445 §3:4). Read as the functions give it
instead, a group or carrier fault would keep a stamp whose viewers are narrower than the truth
wherever they still cover the starting privacy: *evaluated*, an owner's sensitive-chat work would
keep a hub default chat at the owner alone. No fault makes reachable a chat that would not be
reachable without it: every listed chat of the owner's is shown (ADR-0445 §3:1).

### 6. The test's arguments, and what PT-b removes

> **Normative.** PT-b's caller hands the test the requesters' trust marks as the authority check
> reads them; where the phase that calls it holds no identity store to read them, it hands each
> person requester an empty set of trusted entities, and no one else.

> **Normative.** PT-b removes `PhasePath`'s `tables` parameter, which loses its last reader with
> `PhasePath._narrowed`, with the argument `app/composition.py` passes it, and keeps its `things`
> to read a chat's record, the authorizer's own table store, and the audience callable
> `PhasePath.attach_audiences` keeps.

**§6:1, evaluated** on PI-b1's branch text of the test. An empty mapping where a person requester
stands raises `ValueError`, so "none" is each person requester mapped to an empty set. Handed none,
the test answers as with the marks for `HUB_STAMP` (the hub is trusted by every requester,
ADR-0418 §6:4) and for the owner's chat stamp, and answers false for an entity's stamp the marks
would pass: none can only narrow. No chat's speaker is an entity in this build (the thing record
store refuses one, ADR-0381 §3:3) and every declaration and every connection that is no chat is at
`HUB_STAMP`, so no answer changes in this build.

**§6:2 and what PO-d2 removes.** ADR-0445 §2:5 and ADR-0451 §2:6 leave to whichever of PT-b and
PO-d2 merges second the readers the first left. By symbol: PT-b removes ADR-0445 §11:2's list and
`PhasePath._narrowed` with its read of `self._audience`; PO-d2 removes ADR-0451 §7:1's and the
send check's readers ADR-0444 §2:5 names; neither removes the callable, which `PhasePath._written`
reads for the sent score PO-e builds (ADR-0451 §12). `channel_kinds.asked_on_a_card` keeps a reader
in `channel_kinds.card_places` and is no one's to remove. *Read.* §6:2 touches `app/` for one
argument, as ADR-0445 §11's note foresaw (*"`PhasePath`'s `tables` reader goes as the offer's"*).

### 7. What a model is told

> **Normative.** A call naming a tool the work was not shown is answered in the words a call naming
> a capability the hub never offers is answered with, and a `send_text` naming a chat the work was
> not shown in the words a label never minted is answered with; nothing in either answer tells
> the two apart.

> **Normative.** Where an item's `where` names a conversation of the owner's that the hub's recent
> listing does not hold, the conversation takes an entry and a label by §4:2 and ADR-0445 §7:2,
> and is a place a text may be sent into, the text reaching the checks and written only through
> the store bound to the work's sight (ADR-0445 §3:4).

> **Normative.** In a work that is no person's, every Connections entry, a chat's shown at its own
> stamp or by the entry and a connection's that is no chat, says whose it is in the hub's own words
> and prints no person's profile name.

**§7:1.** ADR-0420 §10:4's tail reads: "a tool not shown is not offered, a call naming it is
answered as a call naming no tool is, a call that would act through a connection not shown is
answered as one through no such connection, and `search_connections` returns only what §10:4 would
show." ADR-0445 §15 left the judge's words to PT's briefs; §7:1 settles them. A chat not shown has
no label (§7:2 gives one only to a chat shown), so its call already meets a label never minted.

**§7:2.** ADR-0364 §3:5 reads: "The section also shows the origin, every single-place connection,
and every connection an item elsewhere in the briefing names by `where`, so every `L` label the
briefing shows names an entry in it." With ADR-0445 §9:2, "takes a label where its place is shown
by §10:4's test or by the entry, and otherwise none", and §6:2's "a chat first shown later", such a
conversation is shown, at its own stamp or by the entry, and so is among the chats the hub lists to
the work (ADR-0445 §3:1). Where its own stamp fails the test, it shows an entry and a label that
`search_connections` would not return; the entry holds nothing stored (ADR-0445 §4:2), and the
item whose `where` names it was already shown to the work. Row R8 of §9 states what it changes.

**§7:3.** ADR-0445 §4:2 has the entry say whose a chat is "in the hub's own words, never by a name
a person wrote"; §7:3 reaches every entry. ADR-0338 §2:3, "no field of any profile reaches its
models", is replaced by ADR-0375 §6:3 for the name alone in three roles: "whose place it is (the
origin's description and the framing sentence that uses it), whose account or device an input came
by (the sender line and a `from`), and who wrote an earlier item the work is shown". A connection's
`reaches` and the email account's "of …'s" are none of those, so §7:3 brings the entry to merged
text. **PT-b builds it.** Whether PI-b2's read of a profile's parts (ADR-0449 §2:3) would also
remove the name is **not established**: PI-b2 is on no branch, and by ADR-0420 §9:5 its test would
not remove the name where the start holds the owner, a work whose requesters hold the owner beside
Unknown among them.

### 8. Outcomes ADR-0445 §13 does not list

> **Normative.** From PT-b, rows R1 to R8 of §9 stand for the length of the build as outcomes of
> tools shown's swap, in production composition with one person admitted.

**The survey's N1 does not occur.** Under §3:1 a chat in shape A is shown by the entry, and the
activation's score is `main`'s (§3's evaluation). Row R1 records it.

**What such a work can in fact run (row R6).** ADR-0420 §10:5 reads: "From PT, nothing filters what
a work is offered or shown by authority: ... a work is offered every declaration the hub offers
save as ADR-0416 §6 has it, subject to §10:4 alone". Authority still checks every call
(`check_authority`, ADR-0418), and every text is checked on privacy (ADR-0445 §5:2). Unknown's
starting rows (`STARTING_ROWS` in `permissions/starting_tables.py`, *read*) let Unknown run the
look-ups, a `send_text` sorted `reply`, `to_self` or `to_household`, and a search or a forecast
whose cost is entered; every other kind has no row for Unknown, and a search or a forecast with no
cost entered starts at `confirmed` with Unknown let in by none. So such a work runs what it ran on
`main`; each newly offered call is refused by `PhasePath._not_here` or comes back not done with no
request raised (ADR-0441 §6:2). On `main` a call naming what the work was not offered reached the
same check (ADR-0368 §8:5).

### 9. What changes against `main`

Each row is a case where PT-b gives a work otherwise than `main`, beyond ADR-0445 §13's rows, in
production composition with one person admitted, marked as ADR-0445 §13 marks: *only narrows what
is shown*; *something is now shown or offered that was not*; *a refusal becomes an ask*; *test-only*;
or — where nothing moves; and, for row R8's one case, *a work can now name, and send into, a
place `main` would not let it name*. "§13" says whether a row there lists it.

| Row | Case | `main` | From PT-b | Mark | Rests on | §13 | Fact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R1 | Shape A, the owner's forward on the line among its routes, and a chat of the owner's whose viewers cover its starting privacy | No chat stamp; the score holds Unknown and the hub, the owner only live | Shown by the entry; the score as on `main` | — | §3:1 | Not listed | Evaluated on `core`; routes read, not driven |
| R2 | An owner's work in the line's chat made sensitive (the owner and the carrier), and a hub chat whose viewers do not cover them, a sensitive one (the owner alone) among them | Shown; found by a search | Shown by the entry; not found | Only narrows what is shown | ADR-0445 §4:2, §5:1 | Not listed: rows 1 and 2 name a sensitive chat at the owner alone | Evaluated on PI-b1's test |
| R3 | Before the common providers' group has members, the carrier linked, or the carrier linked and no member of it: the line's chat's work (the owner and the carrier), and each hub chat conversation (the owner) | Shown; found | Shown by the entry; not found; the line's chat from a hub chat's work at its own stamp | Only narrows what is shown | ADR-0445 §4:2, §5:1 | Not listed | Evaluated on PI-b1's test |
| R4 | A work that is no person's, an informational event's, a stranger's, an unidentified sender's or an entity requester's, and `search_connections` | Finds what the ceiling and its sight allow | Finds no conversation: every chat fails the test, and a search returns none for its entry alone | Only narrows what is shown | ADR-0445 §5:1 | Not listed: row 12 names a default chat's work | Evaluated on PI-b1's test |
| R5 | A work that is no person's, and every Connections entry: the owner's chats, the approvals and the email account | The owner's profile name where the phase read one | The hub's own words | Only narrows what is shown | §7:3 | Not listed; ADR-0445 §4's note for a chat | Read |
| R6 | A stranger's or an unidentified sender's work, and every declaration Unknown has no row for | Not offered | Offered; each call refused by `PhasePath._not_here` or not done, no request raised | Something is now offered that was not; no call moves | ADR-0420 §10:5; §8's note | By ADR-0445 §10:3's condition only: row 5 names an event's work | Read |
| R7 | A chat whose group or carrier's link cannot be read when its stamp is formed, its record readable | Shown as the filter weighs it, its viewers read narrower | Shown by the entry | Only narrows what is shown | §5:2 | Not listed: ADR-0445 §7:1 names a record's and a settings' fault | Read; the narrower viewers evaluated |
| R8 | An item's `where` naming a conversation of the owner's the recent listing does not hold, whose own stamp fails the test | An entry and a label where `CouldUse.shows` lets the system's chat be shown; otherwise no `where` | An entry and a label; a text into it reaching the checks and written only through the store bound to the work's sight | Something is now shown that was not; and, in the one case its note names, a work can now name, and send into, a conversation `main` would not let it name | §7:2; ADR-0364 §3:5; ADR-0445 §9:2; ADR-0445 §13's row 7 | Not listed | Read; not driven |

**Row R8: the one row that names, and can send, where `main` does not.** `CouldUse.shows` weighs the system's chat as
one connection, by whether any `send_text` into it could run at the work's ceiling. Where the
ceiling could not and the check can, which ADR-0445 §13's row 7 names for an entity requester's
work on a kind whose default row its sureness meets, `main` neither lists a conversation to it nor
lets it name one by a `where`; from PT-b row 7 offers the listed ones, and R8 the one an item names.
A text into such a conversation is then sent where the authority check and the privacy check pass
and the work's sight holds the conversation, through a message of it its sight sees by its score
(ADR-0442 §9:2). With the starting rows, `to_household` lets Unknown in and the ceiling meets it, so
the case needs the owner's command to make `to_household` stricter while leaving a default row the
entity's sureness meets, and an entity requester's work in production, which ADR-0445 §13's row 7
marks unverified. *Read; not driven.* The case stands as recorded: it is the outcome ADR-0445 §13's
row 7 already accepts for a listed conversation, and no rule here bars the label (§13).

**Changes that move no call's outcome:**

- §2, §4:3, §5:1, §6 and §7:1 move nothing a call does; §7:1 fixes words a model reads.
- §4:1 and §4:2: a chat's classification is fixed for the work, and a label once minted resolves
  at every later round, as on `main`; the writes before planning's first round hold no chat stamp
  and no derived value of theirs moves (§4's note).
- No row is *a refusal becomes an ask*.

### 10. What ends when

| Point | Ends |
| --- | --- |
| §2 | When PT-b merges |
| §3:1, row R1 | With the decision §3:2 names, at the latest at the last lane |
| §4, §5, §6:1 | At the latest the last lane |
| §6:2 | When PT-b merges |
| §7 | At the latest the last lane, or earlier with a decision that rules what a work is shown of a chat it may send into, or that admits a second person's chats as send targets (ADR-0445 §12's row on §3 and §4) |
| §8, rows R2 to R8 | At the latest the last lane |

### 11. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on ADR-0445's status line
> and in a dated header note there, and its amendments in dated header notes on ADR-0445 and
> ADR-0452 alone, atomically with this ADR under ADR-0070 and ADR-0082, preserving their ratified
> bodies; the changes take effect on this ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0445 §4:1 | **Partially superseded** for the length of the build, for a chat whose own stamp passes the test only because the start holds its speaker by a requester's live stamp and the trigger's score holds no stamp of that speaker: it is shown by the entry | §3:1 |
| ADR-0445 §2:3, in *as a kept step where §10:4's test holds for it* | **Partially superseded** for the same case: the stamp is not kept | §3:1 |
| ADR-0445's Consequence *What changes for a person is little, and it is listed in §13* | **Amended**: rows R1 to R8 are not in §13 | §8, §9 |
| ADR-0452 §7, *The engine offers spawn only to a person's work* and *so an entity requester's work is offered no spawn* | **Amended**: from PT-b every work is offered spawn with every declaration (ADR-0445 §10:4), and a work that is no person's has its spawn refused as not here; no production task carries an entity requester, as §7 says | §11's note |
| ADR-0445 §6:1, §6:2 | Read: the start holds the requesters; every chat is first shown after admission, so §6:2's second limb applies (§4's note states the objection and the record a reviewer may require) | §3, §4 |
| ADR-0445 §6's note | Stays true under §3:1; its takeover is left no longer | §3, §4:3 |
| ADR-0445 §7:1, §7:2, §7:4; ADR-0427 §3:4 | Applied: a stamp not formed, the chat shown as §7:2 has it | §5:2 |
| ADR-0420 §10:2; ADR-0424 §2:2; ADR-0417 §3:7, §4:3 | Read: a conversation's stamp takes its own place's viewers, groups resolved | §5:1 |
| ADR-0441 §4:2; ADR-0418 §6:3, §6:4; ADR-0381 §3:3 | Applied: the trust marks, or none | §6:1 |
| ADR-0445 §2:5, §11:2 and its note; ADR-0451 §2:6, §7:1, §12 | Applied: who removes what, by symbol | §6:2 |
| ADR-0420 §10:4's tail; ADR-0445 §8, §15 | Applied: the words | §7:1 |
| ADR-0364 §3:5; ADR-0445 §3:1, §3:4, §6:2, §9:2 | Applied: an item's `where` | §7:2 |
| ADR-0445 §4:2; ADR-0338 §2:3; ADR-0375 §6:3, §6:4; ADR-0449 §2:3; ADR-0420 §9:5 | Applied: the hub's words in every entry of a work that is no person's | §7:3 |
| ADR-0420 §10:5; ADR-0418; ADR-0441 §6:2; ADR-0368 §8:5; ADR-0416 §6 | Applied: what a work that is no person's runs | §8's note |
| ADR-0445 §2:1, §2:3, §2:5; ADR-0449 §2:2, §2:6, §2:7 | Read: one change, its bare "§11" ADR-0445's own | §2 |

**Why these records, and no others.** ADR-0082 §1's test, clause by clause. A reader holding
ADR-0445 alone would show a shape A chat at its own stamp and keep it, which §3:1 does not: §4:1
and §2:3 are marked, so each takes a partial supersession on the status line and in a dated note.
The Consequence that what changes for a person "is listed in §13" is unmarked text rows R1 to R8
make false, and ADR-0452 §7's account of the engine's spawn offer is unmarked text ADR-0445 §10:4
makes false from PT-b; each supplies no obligation (ADR-0089 §3:1), so each is amended under
ADR-0070 §1 in a dated note alone. ADR-0445's line carries the leading `Partially superseded by`
token, so its amendment sits in the note (ADR-0082 §2); ADR-0452's line takes no qualifier for an
amendment of unmarked text, as ADR-0452 §10 wrote its own on ADR-0448. §4, §5 and §7 read ADR-0445
§6:2, §7 and §9:2 and change none of them; ADR-0445 §15's items on the judge's words and a
takeover's stamps are settled by this decision's own clauses, a stacked addition, and take no
record.

### 12. What this decision leaves to others

- **PT-b's brief**, as points and not rules:
  - Every name, module and test.
  - **The harness trap.** Most harnesses wire no thing record store (the Context's count), so from
    PT-b they hide every chat but the origin, a list place and an asked place (ADR-0445 §7:2), an
    outcome production does not have: production writes a record for every connection at every
    start (ADR-0381 §4:1). PT-b's fixtures wire one (`owners_things` in
    `tests/orchestration/phases_support.py`), with a member in the common providers' group and the
    line's carrier linked, or a default chat reads as a sensitive one and rows R2 and R3 cannot be
    told apart from ADR-0445's rows 1 and 2.
  - **The faults.** `place_acts.starting_viewers_now` and `place_acts.viewers_resolved` swallow the
    faults §5:2 needs, so PT-b reads each fault itself.
  - **The trust marks' shape** (§6:1): each person requester mapped to an empty set, never an empty
    mapping.
  - **Test helpers.** `_DECLARED_BOOK` stays importable where PI-b1's tests reach it through
    `test_phases_approval_outcome.py`; the helpers ADR-0451 §12 names are rewired by whichever of
    PT-b and PO-d2 merges second.
  - **A comment made false.** `Engine._scheduling`'s "spawn is offered only to a person's work".
- **The coordinator**: row R8, with ADR-0445 §13's row 7, told to the owner as outcomes they can
  overrule.
- **The last lane**: what a requester's live stamp is in the finished design (§3:2).
- **The owner**, as earlier decisions left it and this decision does not touch: ADR-0445 §15,
  "whether a work that is no person's may raise a confirmation request (ADR-0441 §6:2 stands until
  then); and another person's chat as a send target, once a second person is admitted"; ADR-0451
  §12, ADR-0420 §19's fifth question, "Which other providers get an entity at deploy, the email
  account's among them?"; and ADR-0424 §7, "When a tool that reads a person's account exists, its
  stamp, that person's with the viewers they chose (ADR-0414 §15:2), comes back by its own
  decision."

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 13. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling** of 2026-12-11:

- As first given and checked by this lane against the merged text and the code: the one change
  (§2); when a chat's stamp is kept and a takeover (§4); a conversation's own place's viewers (§5:1);
  the trust marks (§6:1); the smaller records (§6:2, §2's reading of "§11", §11's record on
  ADR-0452); the words (§7:1); an item's `where` (§7:2); the hub's words (§7:3); the rows of §9; and
  the harness trap as a point for the brief.
- Given anew after this lane stopped on them: §3, first given as a reading, which ADR-0445 §4:1 and
  §6:1 make a partial supersession, now recorded with the reason, the route and when it ends; and
  §5:2, first given as showing every chat whose stamp cannot be formed by the entry, which ADR-0445
  §7:2 does not for a thing-record fault outside the origin, a list place or an asked place, now
  read with §7:2.
- Given after this lane stopped on it, on writing §7:2: row R8's case of an entity requester's work
  whose ceiling `main` hid the system's chat from stands as recorded, the outcome ADR-0445 §13's
  row 7 accepts for a listed conversation, with no rule barring the label, and is told to the owner
  with row 7 as outcomes they can overrule (§12).
- Corrected on the lane's report: §4's reading, with the objection and the record it would take
  stated; and §7:2, whose entry a search would not return where the stamp fails the test.
- Accepted from the lane's report: §6:1's precision, an empty set per person requester; §7:3's
  reach to every entry, with PI-b2's effect not established; and the survey's objection to §5:1.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and
the notes; the evaluations on `core` and on PI-b1's test; §9's rows and their marks; row R8's note;
§10's endings; and §11's account of the records.

## Consequences

- PT-b's reviewers read every outcome of its change in merged text: ADR-0445 §13's rows and §9's.
- A work whose speaker is held in its start only by a live read is shown its chats by the entry and
  its score moves nowhere; the owner's forward on the line is the known route.
- A chat's classification is fixed for the work at the round that first shows it; a fault reading
  what its stamp needs leaves it shown by the entry, or not shown where ADR-0445 §7:2 says so.
- In a work that is no person's, no Connections entry names the owner by a name a person wrote.
- One row shows an entry a search would not return (R8), and in one case reached only by an owner's
  command and an entity requester's work lets a work name, and send into, a conversation `main`
  would not let it name, as ADR-0445 §13's row 7 already does for a listed one; both are told to
  the owner as outcomes they can overrule.
- No `core` value, Protocol member or wire frame moves with PT-b.
- **Revisit** if a decision rules what a live requester stamp is (§3:2), if a route to shape A not
  in §3's table is found, if PI-b2 removes a name §7:3 reaches, or if the build is deployed before
  the last lane.

## Alternatives considered

- **Cutting PT-b into values first and the swap (for §2).** It buys review size and no merge
  order, the first piece needing PI-b1's test.
- **Keeping a shape A chat's stamp and recording the movement (for §3).** Every later write's
  holders and home would gain the owner where `main`'s hold a stranger alone, and ADR-0445 §6's
  note would be false, for a voice the start holds only by a read of a link.
- **Testing against the trigger's score alone (for §3).** It would read two starts where ADR-0445
  §6:1 has one, and hide a chat at its own stamp from every requester the trigger does not stamp.
- **Listing a work's chats at admission (for §4).** It reads §6:2's first limb literally, at the
  price of a listing nothing shows before planning's first round.
- **Classifying a chat again at every round (for §4).** A kept step is never taken out, so a later
  round could show by the entry a chat whose own stamp the score already holds.
- **A takeover taking the stopped work's shown stamps (for §4:3).** A stamp that passed one work's
  test may not pass another's.
- **Reading a group or carrier fault as the functions give it (for §5:2).** It keeps a stamp known to
  be narrower than the truth.
- **A distinct refusal for a tool or a chat not shown (for §7:1).** It would tell a model that the
  thing exists.
- **Only listed chats taking a `where` label (for §7:2).** ADR-0364 §3:5 shows every connection an
  item names, so every `L` label names an entry.
- **Leaving the name in the no-chat entries (for §7:3).** ADR-0338 §2:3, as ADR-0375 §6:3 replaced
  it, keeps a profile's fields from a work that is no person's outside three roles, and an entry is
  none of them.
