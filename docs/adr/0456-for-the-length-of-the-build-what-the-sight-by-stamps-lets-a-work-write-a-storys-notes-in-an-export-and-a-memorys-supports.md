# 456. For the length of the build, what the sight by stamps lets a work write, a story's notes in an export, and a memory's supports

- Status: Partially superseded by ADR-0460 (§5:1, in *and the send's check*, from the merge of PO-d2, the way out's swap, for the length of the build: the privacy check, `check_privacy` against the call's audience, in its place)
- Date: 2026-12-12
- Scope: lane PI-a, the sight by stamps (ADR-0442 §3:2; draft PR #4115), and what its change does
  that ADR-0442 §14's rows, ADR-0448 §5's and ADR-0452 §9's do not name. Each point holds until the
  moment it names. It states its status and scope (§1); what an export places a carried record by
  (§2); a memory's supports (§3); a work that is no person's, and a story (§4); a checked write into
  a conversation a work holds through a message (§5); a memory write's conflict search (§6); a bound
  person-model store's `clear` (§7); what the coordinator owes (§8); the rows (§9); earlier
  decisions (§10); what it leaves (§11); and whose each point is (§12).
- Authorization: the coordinator's rulings of 2026-12-12, given to the lane that wrote this
  decision, which the coordinator assigned 0456, on three independent reviews of PI-a's draft (two
  of its whole change, one of its fix commits), two of the rulings given anew the same day on the
  last of them, and two reaches given during the lane on its stops and flags: §2:1's reach to a
  person's model's records, and §4:1's to a work's requesters and to unrecorded facts (§12). The work is owner-directed and under no milestone (the owner, 2026-12-06: "do
  the one build, no milestone needed"). No other owner sentence is quoted, and none was asked:
  **every rule below is the coordinator's ruling, and every wording this decision's own** (§12).
- **Contract-surface decision; a decision only.** It changes no Protocol member's signature, type,
  field, store, stored shape, wire frame or code. It fixes part of four Protocol members' documented
  meaning: `StoryStore.bound`'s and `PersonModelStore.bound`'s, in what a bound store's `export`
  gives back under `export_domain`'s sight (§2); `AssistantEngine.export_domain`'s, in *so a record
  of another home and a record with no home are in no part* (§2); and `PersonModelStore.bound`'s and
  `PersonModelStore.clear`'s, in what a bound `clear` erases and counts (§7). It names one `core`
  predicate §2:1 is decided by, which PI-a adds (§1:3). PI-a documents each with its conformance
  suites and canonical fakes (§1:4), so it takes the architecture review.
- **Partially supersedes**, each for the length of the build: ADR-0442 (§8:4, in *a record seen by
  that bound where `derived_home` gives its score that domain*, for a record held with a container);
  ADR-0448 (§4:1, in *by its `Person` and also by its stamps and derived home*, for the one-domain
  bound); ADR-0452 (§2:1, in *also sees that record's own score by its stamps*, for the one-domain
  bound); ADR-0338 (§10:5, in *its clear erases them all*, for a store bound to a sight); ADR-0383
  (§8:1, in *counts or reflects a record it does not hold*, and §8:3, in its evidence limb and in *no
  view marks one forgotten, missing or withheld*, each for what a held memory computes from and
  names in its supports and track record entries); ADR-0369 (§10:6, in *nothing marks, counts or
  names it*, for the same); and ADR-0420 (§6:6, from PI-b3, for the same) (§10). It **amends** the
  unmarked text of ADR-0442 (§9:3's note on `export_domain`'s export of a person's model, and §14's
  note on a `Conversation`) and ADR-0448 (§4's note on a person-model record with no stamp of the
  owner's, §5's row on it, §7's item on a bound `clear`, and a Consequence on what is lost) (§10). It
  amends nothing else.
- Partially superseded: 2026-12-15 by [ADR-0460](0460-for-the-length-of-the-build-how-the-authorizers-swap-is-read-and-what-it-changes-that-adr-0451s-rows-do-not-list.md) — for the length of the build alone, from the merge of PO-d2, the way out's swap. §5:1, in *and the send's check*: from that merge the hub runs no check of a send against the mark, so a work whose sight holds an owner's hub chat conversation through a message of it writes a text into it where the authority check and the privacy check, `check_privacy` against the call's audience (ADR-0420 §3, §4), pass the call (ADR-0460 §4:1); the row on a work of row A3 and such a conversation, *where the authority check and the send's check pass it*, reads the same. Every other limb of §5:1, and §5:2, stand. This replacement takes effect on ratification of ADR-0460. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.

## Context

ADR-0442 §14, ADR-0448 §5 and ADR-0452 §9 list in rows each case where what a model is shown, or
what a work does, changes against `main` as PI-a lands. Three independent reviews of PI-a's draft
on 2026-12-12 found outcomes in none of them, and two places where PI-a's head writes where `main`
refused with no merged text behind it. ADR-0442 §16:1, ADR-0448 §7:1 and ADR-0452 §11:1 bar citing
them for a case their rows do not name. The coordinator ruled each case; this decision names them,
so that PI-a's reviewers read merged text, and PI-a builds against it.

**As read**, on `main` at `a972f76c7` and on PI-a's branch, the one PR #4115 heads, at `f820c5802`,
thirty commits on `main` `a972f76c7`, and again at `6c99fe447`, thirty-three, for what changed since:
the guard §4 names and a bound `clear`'s docstring; neither store's export changed. The branch is not
merged, and nothing below says that it is.
*Read* means read in the code; *evaluated* means run by this lane, or by the review named, on the
code of the tree named; *not driven* means no run through the engine or the composition root
establishes it.

- **The sight from PI-a.** `Sight.sees` sees a stamped record where every bound sees it by its
  stamps (`SightBound.sees_record`, on PI-a's branch), or where a store records it as made by the sight's activation
  (ADR-0383 §7:4). A `person` or `entity` bound sees a record whose privacy is anyone or names that
  identity, an `anyone` bound one whose privacy is anyone; a `domain` bound sees a record where
  `derived_home` gives its score that domain (ADR-0442 §8:4). `export_domain` reads by
  `Sight.of_owners_act(domain)`: the owner's `person` bound and one `domain` bound. *Read.*
- **Who holds what that `main` did not.** On `main` an `anyone` bound saw no home, and a sender with
  no person had an `anyone` bound (`Sight._of_facts`), so a work with an unidentified sender, or an
  entity's, held no story, episode, task or note, and held a conversation only through a message
  scored anyone. From PI-a such a work holds every record whose privacy is anyone, and an entity's
  work every one whose privacy names that entity (ADR-0442 §14's rows A1 and A3). *Read.*
- **What a bound store answers.** A record its sight does not hold is answered as one never
  written, and a write that would change a record it does not give back is refused (ADR-0383 §7:2,
  §7:5, §8:2). A write to a record it does give back is a write ADR-0383 §7:5 lets through.

A bare section reference, such as §2:1, is to this decision.

## Decision

We will record that under `export_domain`'s sight a record held with a container is placed by its
container's home, so none is left out of both domains' exports; that a held memory's supports may
name an episode the reader's sight does not hold, which must end before any deploy; that a work
whose senders or requesters include an unidentified sender or an entity writes to no stored story,
as on `main`; that such a work's text into a conversation it holds through a message is written
where its checks pass it, as merged text already has it; that a memory write's conflict search is
ruled before any memory write is offered; and that a bound person-model `clear` leaves whole a
person keeping a record its sight does not hold. We also say what the coordinator owes.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §7 hold from this decision's merge, each until the moment it names, describe
> what the hub does from PI-a, and decide nothing about the finished design; each holds at the
> latest until the last lane, and §3 must have ended before any deploy.

> **Normative.** This decision adds no bound to a sight and changes no existing `Sight` or
> `SightBound` predicate: §2:1 is decided at every store by one `core` predicate PI-a adds to
> `Sight`, `Sight.sees_carried`, taking the record's score and the home the sight holds its container
> by, which sees the record where every bound but a `domain` bound sees it by its stamps and a
> `domain` bound's domain is that home; each store expresses it in its own query only where its
> answers equal the predicate's on every record (ADR-0383 §7:3), and this decision is that
> predicate's record.

> **Normative.** PI-a documents §2:1 in `StoryStore.bound`'s, `PersonModelStore.bound`'s and
> `AssistantEngine.export_domain`'s documented meaning, and §7:1 in `PersonModelStore.bound`'s and
> `PersonModelStore.clear`'s, each with its conformance suite and its canonical fake, in the one
> triad change ADR-0442 §10:1 names, and changes no member's signature;
> this decision, beside ADR-0442 §10:3, is the merged record golden rule 5 and ADR-0015 §5 ask for
> before it does.

### 2. What an export places a carried record by

> **Normative.** From PI-a until the last lane, a store bound to `export_domain`'s sight tests each
> record a merged clause holds with a container and also by its own stamps against the one-domain
> bound by the home that bound holds the container by, and against the owner's `person` bound by
> the record's own stamps: a story's note, its first note, a summary version and the summary it
> wrote, held with their story (ADR-0452 §2:1), by their story's derived home; a `ProfileChange`,
> `Pin`, `StyleMark` and `PersonSuggestion`, held with their `Person` (ADR-0442 §9:4), by that
> person's domain; and, from PI-b2, a profile's part, held with its `Person` and on its own score
> (ADR-0442 §9:4, ADR-0454 §2:1), by that person's domain. A conversation's message is not
> reached: no clause holds it with its conversation, which is held through it (ADR-0442 §9:2).

> **Normative.** §2:1 reaches `export_domain`'s sight alone: every other sight holds such a record
> with its container and by its own stamps, as ADR-0452 §2:1 and ADR-0442 §9:4 have it.

> **Normative.** §2:1 ends when the last lane builds export by holder (ADR-0442 §8:5, ADR-0417
> §7:6).

**The condition.** A record a merged clause holds with a container and also by its own stamps, whose
own derived home differs from the home the one-domain bound holds its container by. Under the
letter of ADR-0442 §8:4 with ADR-0452 §2:1 or ADR-0448 §4:1, the export of the container's domain
holds the container and fails the record's own derived home, and the export of the record's domain
does not hold the container, so the record is in neither. **The known cases; this list is not
exhaustive:**

| Case | `main` | PI-a's head | How established |
| --- | --- | --- | --- |
| A story's note or summary version whose derived home differs from its story's: a note scored Unknown on a story of the owner's home, or the reverse | Exported with its story: a note took its story's home (ADR-0383 §3:2) | Exported by neither domain (`_exported` filtering by `_note_seen` and `_version_seen`, store and fake alike), the owner able to see it and not to export it | *Evaluated* by the stores review of PI-a on both stores, its probe not kept; the converse and the versions read |
| The hub's seed of the owner's time zone: its `ProfileChange`, written once when the person-model file is created, at the hub's stamp alone (`_HUB_SCORE` in `memory/person_model_store.py`) | Exported by the owner's domain, a person-model record being homed by its person's domain | Exported by neither domain: the owner's export holds the owner's `Person` and does not see a score whose derived home is the shared things; the shared export sees it and does not hold the `Person` (`_export_sync`, `_seen_own`) | Read; *evaluated* by this lane on PI-a's `core`: `Sight.of_owners_act(RecordHome.owners())` does not see `Score.of(HUB_STAMP)` and holds the owner's person, `Sight.of_owners_act(RecordHome.shared())` the reverse |
| Any other change, pin, mark or suggestion with no stamp of the owner's, on the owner's `Person` | As above | As above | Read; ADR-0448 §4's note found no production writer of one, and missed the seed's change |
| From PI-b2, the hub's seeded time zone part, written at the hub's stamp alone (`_create`), and any part with no stamp of the owner's | Exported with its `Person` | PI-a's head exports a `Profile`'s fields with their person (`_seen("person_id")`); a PI-b2 that reads the export's fields by each part's score as well (ADR-0454 §10's point) leaves such a part out of both exports unless it builds §2:1's limb for a part | Read; the seed part's derived home *evaluated* as the shared things |

**Not reached** (*read*): a story's member entries and log lines are held with their story and
tested by nothing of their own (ADR-0442 §9:5), so each is exported with it; until PI-b2 a
`Profile`'s fields are held with their `Person` alone (ADR-0442 §9:4), so they are exported with it,
and from PI-b2 §2:1's limb for a part keeps them so, PI-b2 building it; tasks, approval requests,
effect records and observation records are held by their own stamps alone, with no container. **A
message of a hub chat conversation is not this case**, and §2:1 says so: a message is held by its own
stamps alone and the conversation through it (ADR-0442 §9:2),
and `export_domain` holds a conversation by its stored home (§9:1's last limb), so a message whose
derived home differs from its conversation's stored home, an unlinked device's message in the
owner's hub chat among them, is exported by neither domain, on `main` (`_message_home_seen`) as from
PI-a. It is no outcome of PI-a's change and §2:1 does not reach it; #4161 holds it.

**Why §2:1.** On `main` every record of a container took the container's home, so a domain's export
held the container whole. PI-a holds a carried record by its own stamps (ADR-0452 §2:1; ADR-0442
§9:4), which keeps it from a sight its stamps exclude, and under the one-domain bound those stamps
are read as a derived home. Testing that bound by the container's home keeps `main`'s placement for
the export alone, until ADR-0442 §8:4's domain bound goes, and the owner's `person` bound still reads
the record's own stamps, so the owner's export carries no record the owner may not see.

**ADR-0004 §6.** "The user can **view, export, and delete** their data." §2:1 exports to a domain
only a record whose container that domain's export already carries and whose privacy is anyone or
names the owner, which the owner's sight sees (ADR-0420 §6:9), so no domain's export carries a record
§6 would keep from it; and without §2:1 a record the owner can view would be in no export. ADR-0004
takes no record.

**`AssistantEngine.export_domain`'s documented meaning.** It says each part is that store's export,
"so a record of another home and a record with no home are in no part". From §2:1 a note whose own
score derives the owner's domain, on a story of the shared things, is in the shared part, and the
hub's seed's change, whose score derives the shared things, in the owner's: each a record of another
home by its own score. The sentence is true on `main` and on PI-a's head, and false once §2:1 is
built, so PI-a rewords it (§1:4): a record is in the part of the domain its container is placed in.

### 3. A memory's supports

> **Normative.** From PI-a, a bound memory store gives a memory it holds whole, its supports and
> its track record's entries included, so they may name an episode the same sight does not hold,
> and every value the memory computes from its supports and entries takes in such a support or entry
> as it takes in a held one; the owner's single-memory view shows such a support as gone, as for a
> support whose episode no longer resolves (ADR-0328 §15:7), and the owner's list marks a memory
> whose every support is so as gone.

> **Normative.** No text of such an episode is given: each support's part is resolved through the
> memory store bound to the same sight.

> **Normative.** §3:1 is accepted for the length of the build; it ends when a bound memory store
> leaves out of what it gives back every support and track record entry naming an episode its sight
> does not hold, and computes what it gives from what it gives back, with every write that writes
> back a memory it read merging what it did not give back and never replacing it, or when a decision
> ends it; and it must have ended before any deploy.

> **Normative.** Where §3:1 has not ended when a change of PI-b3 builds ADR-0420 §6:6, that change
> builds §6:6 for every read save what §3:1 names, and its pull request names that exception.

**Why it arises.** A memory's score takes in the activation's score at its write, while its
episode's takes in everything its work was shown afterwards (ADR-0417 §4:13), so an episode can be
narrower than a memory it supports. On `main` the cross-home refusal kept both in one home, so a
sight held both or neither (ADR-0383 §4:7, §8:3). A track record entry names the episode that relied
on the memory, and its episode can be narrower than the memory in the same way.

**The values computed from supports and entries, known; this list is not exhaustive** (*read*, the
members of `Memory` in `core/types.py`): its standing and band; its evidence summary; as of and
learned; its reading certainty; whether it rests on outside content; its standing's attestation,
the source details; its holders and partial supporters; whether it is unbacked; and its track
record's counts.

**What is given, and to whom; this list is not exhaustive** (*read*, on PI-a's branch; not driven):

| Where | What | How |
| --- | --- | --- |
| The owner's single-memory view (`Engine._belief`) | Each support's origin, direction, note, sureness, `when` and source details, the memory's own fields, with its part shown as gone | `_support_contents`, through the stores bound to the owner's sight; `Belief.supports` on the wire, printed by the CLI and the gateway |
| The owner's list (`belief_summary`) | Whether every support is gone (`supports_gone`, `_SupportReading.all_gone`) | As above |
| Planning's memory tag (`_memory_judged` and `_memory_holders` in `orchestration/planning.py`), to a model | "N for, M against, over K episodes, latest …", for a memory whose standing is inference; its reading certainty; "relied on N, held up …, let down …"; its holders | Computed by the memory (`evidence_summary`, `reading_certainty`, `track_summary`, `holders`) over every support and entry, held or not |
| Recall's item (`_item` in `orchestration/recall.py`), to a model | Its band, its provenance, whether it rests on recorded outside content, its attestation | `record_band`, `record_rests_on_outside_content`, `record_attestation` |
| The person block and the person panel (`orchestration/person_block.py`, `person_panel.py`) | A pinned memory kept out where it rests on outside content | `rests_on_outside_content` |

**Where it is reached.** The owner's sight misses an episode only by the routes ADR-0452 §3's table
lists (ADR-0448 §3:1's and §3:3's faults, row A4, a story narrowed to no one, the owner's forward on
the line); any other work's sight misses more. *Read*: no production path writes a
memory record in this build: `remember` is not registered (ADR-0416 §6:1;
`orchestration/remembering.py`), `MemoryWriteStage` is constructed by nothing, and
`BoundStores.writer` is called by nothing, so §3:1 is reached on memories a test writes and on any a
returning writer would write while it holds.

**The writes that write a memory back as read** (*read*; this list is not exhaustive), each of which
would drop what a bound read left out were the read to leave it out, so ending §3:1 needs each to
merge: `MemoryWriter.record_use`, which writes the memory as read with its entry added;
`MemoryWriter.apply`, an operation on a stored memory; `MemoryWriter.ingest`, where it supersedes or
folds onto a stored memory; each through `MemoryStore.write_atomic`'s `IF_UNCHANGED` mode; and
`Engine._place`, the owner's `unguard`, which writes the record it read back with the owner's score
taken in, reached by no derived placement (ADR-0431 §4:1). #4160 holds the ending, beside #4145.

**Why ADR-0383 §8:1, §8:3, ADR-0369 §10:6 and ADR-0420 §6:6 take records.** ADR-0383 §8:3 holds "so
no member, link, pin, mark, lineage, reply or evidence a reader is shown names a withheld record, and
no view marks one forgotten, missing or withheld"; ADR-0452's record on it claimed nothing of
evidence. §3:1 shows the owner evidence naming a withheld episode and marks it gone, so both limbs
are false for it. ADR-0383 §8:1 holds that "No total, count, page size, "more follows" hint, cursor's
next page or flag a bound store gives back counts or reflects a record it does not hold": the
evidence summary's counts, the track record's counts, and the flags whether a memory is unbacked or
rests on outside content, are values of the `Memory` the bound store gives back (ADR-0328 §7:1), and
each may reflect a withheld episode, so §8:1 is false for them too; ADR-0452 left §8:1 alone because
a story's member count is built by the engine, not given back by the store. ADR-0369 §10:6,
"nothing marks, counts or names it", is false for the same and for planning's counts. ADR-0420 §6:6, "no count, no label and no name of a record left out", is built by
PI-b3 (ADR-0449 §2:5), so §3:1 makes it false from then if it still holds, and §3:4 says what PI-b3
carries. Each is recorded as ADR-0452 §10 recorded them for a story's member entries, with the same
ending before any deploy, which ADR-0414 §10:15 and §1:2 require of a deployed hub.

### 4. A work that is no person's, and a story

> **Normative.** From PI-a, a work any of whose senders is unidentified or no person, any of whose
> requesters is an entity, the hub among them, or whose facts were not recorded, writes to no stored
> story and names in no story's write a record of another work, each such write answered in the
> words `main` answered it with: the links stage links its episode into no story and starts none
> naming an earlier episode; and planning's `note_matter`, `add_to_matter`, `remove_from_matter`,
> `move_to_matter`, `merge_matters`, `split_matter`, `group_matters` and `tidy_matter`, and a
> `start_matter` placed inside a larger story, write nothing. A requester that is Unknown does not by
> itself bring a work under §4:1.

> **Normative.** §4:1 leaves as built a start that holds the work's own episode alone, names no
> earlier episode and is placed inside no larger story, which `main` wrote, the episode being one its
> activation made (ADR-0383 §7:4); every read such a work makes, as rows A1 and A3 have it; and every
> work of row A2, an event's, an expiry's and a task's firing whose stored requesters are Unknown
> among them (this list is not exhaustive), as ADR-0448 §2 records it.

> **Normative.** §4:1 holds for the length of the build and ends with a decision that lists what
> such a work may write to a story.

**Why it is this decision's own rule.** Rows A1 and A3 record what such a work now holds, a story of
anyone among it (ADR-0452 §2:1's note), and no row of ADR-0442 §14, ADR-0448 §5 or ADR-0452 §9
lists that it may also write to it, under ADR-0383 §7:5, where `main` answered the write as one to a
story never written. A write to a story adds to it and narrows it (ADR-0433 §2:2), so §4:1 holds
that unlisted outcome at `main`'s.

**Why a check in front of the call is not enough.** The links stage is code, with no check in front
of it. Planning's story calls are checked (ADR-0418 §6; `AuthorizingStage`, and `ActingStage` runs an
`AuthorizedCall` alone), and the matter calls' starting rows are the default row at `weak` with
Unknown may not (`STARTING_ROWS`), so a work whose one voice is Unknown is refused them; but
`read_row` gives every known speaker, an entity among them, the default row, so an entity's work
whose sender's link stands at `weak` or higher passes it. *Evaluated* by the review of PI-a's fix
commits, through `StoryCalls.run` with its harness's ruling allowing the call: `add_to_matter` by
such a work into a story of anyone came back `succeeded`, adding its episode and narrowing the
story's score to Unknown at the hub and the owner. A link narrows a story to the privacy of
`rule_score` of the work's mark (`StoryCalls._score`, `ActivationState.score_for`), a people set
with entities left out; where an entity's input arrived at a label that leaves the owner out, by a
place's starting viewers the owner's commands set so or by a fault reading the place's settings
(`starting_viewers_now`), that narrowing leaves the story's starter out, ADR-0450 §2's kind of
outcome (*read*, not driven). So the call is held at `main`'s whatever its check says.

**`main`'s answers** (*read*): a link the links stage makes into a story the work does not hold,
`unknown_story`; a start the links stage makes naming an earlier episode the work does not hold,
`unknown_activation`; a planning call naming a story by a label, as for a story never written
(`StoryCalls._current_header`). A work whose facts were not recorded had one `anyone` bound and its
activation (ADR-0452 §5), which on `main` held no story; it is reached only by `record_started`'s
defect path.

**What PI-a's branch builds** (*read*). At `f820c5802`, `links_nothing` in
`orchestration/story_links.py`, keyed on the work's held senders, guarded `_Writes.link` alone, and
the review of PI-a's fix commits *evaluated* `_Writes.start` writing a new story of the shared things
for such a work where `main` refused `unknown_activation`. At `6c99fe447`, `links_nothing` takes the
senders, the requesters and whether the facts were recorded, and answers §4:1's condition: a sender
Unknown or not a person, a requester not Unknown and not a person, or facts not recorded; the links
stage's start naming an earlier episode and planning's writing story calls (`StoryCalls`,
`_writes_nothing`) read it. That branch is not merged.

### 5. A checked text into a conversation a work holds through a message

> **Normative.** From PI-a, a work whose sight holds an owner's hub chat conversation through a
> message of it, by that message's stamps (ADR-0442 §9:2), is listed it and writes a text into it
> through the store bound to its sight where the authority check and the send's check pass the
> call, as ADR-0445 §3:4 and ADR-0447 §2:3 have it; for a work of row A3 that is a conversation
> holding a message whose privacy names its entity, which `main`'s `anyone` bound for that sender
> did not hold.

> **Normative.** §5:1 is ADR-0383 §7:5's and ADR-0442 §9:2's own outcome and holds as ADR-0442 §9:2
> holds, ending with the lane that retires homes and at the latest the last lane (ADR-0442 §13); it
> reaches a call the authorizer checks, and no write code makes with no check in front of it.

**Why it follows, and is no later lane's arriving early.** ADR-0445 §3:4: "a text into one that is
not the work's own place is written through the store bound to its sight (ADR-0387 §3:2; from PI,
ADR-0442 §9:2's holding)". ADR-0447 §2:3 has a work whose sight does not hold the owner's hub chat
reach the owner, where the line is not connected, in "a hub chat conversation the work's sight holds
through a message it sees by its score", and §2:4 reads the same holding "From the sight by stamps,
as ADR-0442 §9:2 has it"; a message's score is read by its stamps from PI-a, so the clause stands as
written. The holding is PI-a's own, named by those merged clauses for PI; what PT-b adds (ADR-0445
§3:1) is the offer of every listed chat, not the holding or the write.

**What stands in front of it** (*read*): the authority check on the work's whole score
(`check_authority` in `AuthorizingStage._checked_now`), `send_text`'s kinds starting at anyone for a
reply, a text to oneself and one to the household and at `normal` for one to a contact
(`STARTING_ROWS`), so Unknown may make the first three and an entity reads the default row; and the
send's check of the call against its target's audience as built (`AuthorizingStage`'s
`send_outcome`). The privacy check ADR-0445 §5:2 names is not yet wired. **Against `main`**: a work
of row A1 holds the same conversations as on `main`, through a message whose privacy is anyone,
which `main` held by its score, so nothing moves for it; a work of row A3 holds more, a default chat
with that entity among the providers among them, and the conversations it now holds are listed
(ADR-0387 §4:1) and written into where `main` answered the text as not made. Which places a
`send_text` lists for such a work beyond the conversations it holds is not traced.

**The other checked writes, and why each is not this class** (*read*; not exhaustive): the Task
Scheduler's calls run only for a spawner, which only a person's work has (`Engine._scheduling`,
`current_spawner`); `request_approval`, which only a person's work makes (`PhasePath._asker`;
ADR-0452 §4); `stop_work` and `answer_offer` name the matter's own peers from the engine's
state, and a work whose author is not one identified person meets no other's standing
(`InputStanding.meets`); the person-model calls run under a ticket, in a person's work alone; and no
memory write is offered (§6).

### 6. A memory write's conflict search

> **Normative.** From PI-a a work of rows A1 or A3 that made a memory write would find memories of
> anyone, or naming its entity, in its writer's conflict search (ADR-0383 §7:6), so the reconciler
> could supersede or confirm one where `main` found none; before `remember`, `note_reliance` or any
> job that writes memory is offered or run again, that outcome is ruled by a decision.

**Not reachable today** (*read*, at `f820c5802`): `remember` and `note_reliance` are registered by
no hub (ADR-0416 §6:1, §6:2; `orchestration/remembering.py`; `starting_tables`'s docstring), the
observer and every content-reading job do not run (ADR-0416), `MemoryWriteStage` is constructed by
nothing in `src`, and `BoundStores.writer`, the one maker of a bound `MemoryWriter`, is called by
nothing.

### 7. A bound person-model store's `clear`

> **Normative.** From PI-a, a bound `PersonModelStore.clear` erases, and counts, each person its
> sight holds wholly, with every record of them, and leaves whole and uncounted a person who keeps
> any record of them its sight does not hold by its stamps, as ADR-0452 §3:2 leaves a conversation
> keeping a message its sight does not hold.

> **Normative.** §7:1 is part of `PersonModelStore.bound`'s and `PersonModelStore.clear`'s documented
> meaning (§1:4); it holds for the length of the build, as ADR-0452 §3:2 holds, ends with a decision
> that provides what a bound `clear` may do to a person keeping such a record, and is ruled, with
> ADR-0452 §3:3's ruling, before any deploy.

**Why it follows.** Erasing a person erases every record of them (the change log's trigger), so
erasing one who keeps a record the store does not give back changes that record, which ADR-0383
§7:5 refuses; ADR-0452 §3:2 read §7:5 so for a conversation, and §7:1 applies the same reading, with
ADR-0383 §7:2 and §8:1 read as ADR-0452 read them: the count leaves out a person left whole, who
stays held and is read back afterwards. **ADR-0338 §10:5 takes a record.** It reads: "Its export
carries every record it holds, and its clear erases them all." ADR-0383 §12:2 reads each earlier
clause of a bound store over the records that bound store holds, so a bound `clear` that leaves a
held person and their held records stands makes §10:5 false for it, and a reader holding ADR-0338
alone would build a clear that erases them; ADR-0452 recorded ADR-0293 §2:3 so for its §3:2, and
§10 records §10:5 superseded in part for a store bound to a sight. The Protocol's
`PersonModelStore.clear` docstring, "afterwards the store holds nothing", is reworded with it (§1:4).
From PI-b2 a profile's part is also held by its own score (ADR-0454 §2:1), and §7:1's condition,
any record of them, reaches it. ADR-0448 §7 left this point "to an issue" with "no decision behind it" (#4128); §7:1 is that
decision. **PI-a's branch builds it** (*read*, commit `a126464be`, and `f391d9c05` for the store's
`clear` docstring and tests; `_clear_sync` and the fake's `clear`, and `PersonModelStore.bound`'s
docstring). It is dormant: no production code calls a
person-model `clear`, bound or not (*read*, grep of `src`).

### 8. What the coordinator owes

Duties, not rules:

- **Before any deploy:** §3:1 ended (§3:3, #4160); §6:1's outcome ruled before any memory write is
  offered or run; §7:1 ruled with ADR-0452 §3:3's ruling (§7:2); the owner told, as outcomes they can
  overrule, §4:1 and §5:1 and row A3's write into a conversation; and ADR-0452 §3:3's ruling taking in
  that the owner's forget of a conversation marks in-flight captures for both homes before any read
  (*read*, on PI-a's branch: `Conversations.forget` calls `forgetting_conversation` for the owner's
  domain and the shared things before `episodes_on_place`), so it also suppresses a capture whose
  episode the owner's sight would not hold, as on `main`; and a ruling on #4161, a hub chat message exported by neither domain, on
  `main` as from PI-a (§2's note).
- **Before PI-a's Codex round:** PI-a's head builds §2:1, with `Sight.sees_carried` (§1:3), and
  §4:1, and documents §2:1 and §7:1 in the members §1:4 names.

**Points for PI-a**, not rules: add `Sight.sees_carried` and build §2:1 by it in the story store's
and the person-model store's `export`, store and fake, with a conformance case for a note of the
other derived home and for the hub's seed's change; reword `AssistantEngine.export_domain`'s and
`PersonModelStore.clear`'s docstrings; keep §4:1's guard on its condition as stated, answered in
`main`'s words, and cite §4 at the guard; cite §7 at `clear`; keep the engine's `senders=state.held_senders` pinned by a test the
review of PI-a's fix commits found missing; and name the rows of §9 in its tests and its pull
request.

**Points for PI-b2**, not rules: build §2:1's limb for a profile's part, so that under the export's
domain bound a part goes with its person, with a conformance case for the hub's seeded time zone
part.

### 9. The rows

Each row is a case where PI-a gives otherwise than `main`, or than a merged row says, beyond
ADR-0442 §14's, ADR-0448 §5's and ADR-0452 §9's rows, in production composition with one person
admitted. Marked with one of: *no change against `main`*; *only narrows what a work may write*;
*something is now given that was not*; *something is now written that was not*.

| Case | `main` | From PI-a, as this decision has it | Mark | Reached | Rests on | Read or evaluated |
| --- | --- | --- | --- | --- | --- | --- |
| A story's note or version, a person-model record, or from PI-b2 a profile's part, whose derived home differs from its container's, under `export_domain` | Exported with its container | Exported with its container, by §2:1 | No change against `main`; PI-a's head exports it by neither domain | A note or version so written (ADR-0452 §2's paths); the hub's seed's change, and its part from PI-b2, wherever a seed zone is set | §2:1 | The note evaluated by the stores review; the seed's change evaluated on `core` |
| A held memory's supports and track record entries naming an episode the reader's sight does not hold | Named only episodes of the memory's home, which the sight held whole | Given whole; the owner's view marks such a support gone; every value computed from them takes it in, shown to models by planning and recall; no text | Something is now given that was not: names, fields, counts and computed values | No memory written in production in this build; any a test or a returning writer writes | §3 | Read |
| A work with a sender unidentified or no person, a requester that is an entity, or unrecorded facts, and a write to a stored story | Answered as a write to a story never written, or `unknown_activation` | The same | No change against `main`; PI-a's branch at `f820c5802` linked nothing but started a story and passed planning's calls, and at `6c99fe447` guards both | The links stage on every such work; an entity's work's story calls on the starting rows | §4:1 | The start and `add_to_matter` evaluated by the review of PI-a's fix commits |
| A work of row A3 and an owner's hub chat conversation holding a message whose privacy names its entity | Not listed; a text into it not made | Listed; a text into it written where the authority check and the send's check pass it | Something is now written that was not | An entity-linked account's input where the owner's chats hold messages naming that entity, a default chat with it among the providers among them | §5:1; ADR-0442 §9:2; ADR-0445 §3:4 | Read |
| A work of row A1 and such a conversation holding a message of anyone | Listed; written where the checks pass | The same | No change against `main` | A stranger's work | §5:1 | Read |
| A bound person-model `clear` over a person keeping a record its sight does not hold | Erased and counted | Left whole, uncounted | Only narrows what a write reaches | No production caller | §7:1 | Read; the store and fake cases evaluated by the review of PI-a's fix commits |

**Changes that move no outcome here:** a memory write's conflict search, reached by no offered
write (§6); the Task Scheduler's, a matter's and the person model's calls, none of which a work of
rows A1 or A3 makes on a record it holds by its stamps (§5's note); a start holding the work's own
episode alone, naming no earlier episode and placed inside no larger story, and every work of row A2
(§4:2).

### 10. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0338, ADR-0369, ADR-0383, ADR-0420, ADR-0442, ADR-0448 and ADR-0452 and in a dated header note
> on each,
> and its amendments in dated header notes on ADR-0442 and ADR-0448, atomically with this ADR under
> ADR-0070 and ADR-0082, preserving their ratified bodies; the changes take effect on this ADR's
> ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0442 §8:4, in *a record seen by that bound where `derived_home` gives its score that domain* | **Partially superseded** until the last lane, for a record held with a container and also by its own stamps: seen by that bound where the home it holds the container by is that domain | §2:1 |
| ADR-0448 §4:1, in *by its `Person` and also by its stamps and derived home* | **Partially superseded** until the last lane: under the one-domain bound, by its `Person`'s domain | §2:1 |
| ADR-0452 §2:1, in *also sees that record's own score by its stamps* | **Partially superseded** until the last lane, for `export_domain`'s one-domain bound alone: a held story's note and version tested against it by their story's derived home | §2:1 |
| ADR-0338 §10:5, in *its clear erases them all* | **Partially superseded** for the length of the build, for a store bound to a sight: a person keeping a record its sight does not hold is left whole | §7 |
| ADR-0383 §8:1, in *counts or reflects a record it does not hold*, and §8:3, in *so no member, link, pin, mark, lineage, reply or evidence a reader is shown names a withheld record, and no view marks one forgotten, missing or withheld*, as ADR-0414's record keeps it | **Partially superseded** for the length of the build, for a held memory's supports and track record entries alone: they may name an episode the reader's sight does not hold, every value the memory computes from them may reflect one, and the owner's view marks such a support gone; it must have ended before any deploy | §3 |
| ADR-0369 §10:6, in *nothing marks, counts or names it* | **Partially superseded** with the same scope and ending, every value computed from supports and entries included | §3 |
| ADR-0420 §6:6, in *no count, no label and no name of a record left out* | **Partially superseded** from PI-b3's merge with the same scope, for as long as §3:1 holds | §3:4 |
| ADR-0442 §14's note *A `Conversation` (§9:2): ... any other work holds one where it holds a message of it, as `main` holds it by score* | **Amended**: unmarked text a fact makes false for a work of row A3, which holds a conversation through a message naming its entity | §5 |
| ADR-0448 §4's note *A person-model record with no stamp of the owner's cannot occur in production today*; §5's row on it, *Cannot occur: no production writer*; §7's item on a bound `clear`, *no decision is behind it*; its Consequence *no person-model record is lost in production today* | **Amended**: the hub's seed's change is such a record, written in production wherever a seed zone is set, and exported by neither domain until §2:1 is built; §7:1 is the decision | §2, §7 |
| ADR-0442 §9:3's note, *§9:1's last limb keeps `export_domain`'s export of a person's model and of the owner's conversations as built (§8:4)* | **Amended**: unmarked text a fact makes false, from PI-a's head until §2:1 is built, for a person-model record held also by its own stamps | §2 |
| ADR-0383 §7:5, §7:2, §8:1, §8:2; ADR-0452 §3:2 | Applied: a write to a held record, and what a bound `clear` leaves | §5, §7 |
| ADR-0442 §9:2, §9:4, §9:5, §9:1's last limb; ADR-0454 §2:1 | Applied: what is held with its container; a profile placed by its person's domain | §2 |
| ADR-0004 §6 | Read: it stays true; §2:1 restores what an export would lose | §2 |
| ADR-0328 §15:2, §15:7 | Read: each stays true; a withheld episode is shown as a gone one is | §3 |
| ADR-0414 §10:15, §1:2 | Read: they bind the deployed hub, so §3:1 ends before any deploy | §3 |
| ADR-0418 §6; ADR-0433 §2:2, §2:3; ADR-0450 §2:1; ADR-0442 §14's rows A1 to A3; ADR-0448 §2 | Applied: the check in front of a call, and what a write to a story narrows | §4 |
| ADR-0445 §3:4, §5:2; ADR-0447 §2:3, §2:4; ADR-0387 §3:2, §4:1 | Applied and read: each stands; a text into a conversation held through a message | §5 |
| ADR-0416 §6:1, §6:2; ADR-0383 §7:6 | Applied | §6 |
| ADR-0448 §7 | Its item on a bound `clear` answered | §7 |

**Why these records, and no others.** ADR-0082 §1's test, clause by clause:

- A reader holding ADR-0442, ADR-0448 or ADR-0452 alone would build an export that tests a carried
  record's own derived home and leaves it in neither export, which §2:1 does not.
- One holding ADR-0383, ADR-0369 or ADR-0420 alone would show no name or count of a withheld episode
  in a memory's evidence and mark none gone, which §3:1 does.
- One holding ADR-0338 alone would build a bound `clear` that erases every person it holds, which
  §7:1 does not.

Those are clauses each made false in a case, so each takes a partial supersession on its status line
and a dated note (ADR-0082 §1). ADR-0442 §14's note and ADR-0448 §4's and §5's text and §7's list are
unmarked and supply no obligation (ADR-0089 §3:1), as do ADR-0442 §9:3's note and ADR-0448's
Consequence; they state as fact what §5:1, §2's note and §7:1 make false, so they are amended under ADR-0070 §1 in dated notes, changing no decision, and no line
takes a qualifier for them beyond the supersession it already takes (ADR-0082 §2). §4:1 holds outcomes
at `main`'s and makes no merged clause false: no clause lets such a work write to a story, ADR-0383
§7:5 only letting a write through; §5:1 is what ADR-0445 §3:4 and ADR-0447 §2:3 already state; §6:1
asks a ruling before a write that does not run; §7:1 reads ADR-0383 §7:5 as ADR-0452 §3:2 did, and
takes ADR-0338 §10:5's record as ADR-0452 took ADR-0293 §2:3's.

### 11. What this decision leaves to others

- **The finished design**: what a work that is no person's may write to a story (§4:3); what an
  export holds once it is by holder (ADR-0417 §7:6); how a memory's evidence reads to a sight that
  does not hold every episode it rests on (§3).
- **The coordinator**: §8's duties.
- **PI-a's change**: every name, test and docstring; how §4:1's guard is placed, and the wording of
  each answer, `main`'s.
- **PI-b2's change**: building §2:1's limb for a profile's part (§8's points for PI-b2).
- **PI-b3's changes**: §3:4's exception, where §3:1 still holds.
- **The owner**: nothing is asked of the owner here.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 12. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling** of 2026-12-12:

- As first given, on the two reviews of PI-a's whole change, and verified by this decision's lane
  against the merged text and the code: §2:1 for a story's notes and versions; §3, as one outcome
  ending before any deploy, with #4145's sibling; §6:1; §7:1, with its place in the documented
  meaning; and §8's duties.
- Given anew on the review of PI-a's fix commits, which found the links stage's start and
  planning's story calls writing where `main` refused: §4, first given as the links stage alone, now
  every write to a story; and §5, first given as every checked write to a record held by its stamps,
  now the one class that is not a story write.
- Given during the lane, on its stops and flags: §2:1's reach to a person's model's records and,
  from PI-b2, a profile's part, the hub's seed being the known production case, with ADR-0448 §4:1
  recorded; §4:1's reach to a work's requesters and to one whose facts were not recorded, with a
  start holding the work's own episode alone kept as built; and §3's reach to every value computed
  from supports, with the records it takes on ADR-0369 and ADR-0420.
- Given on a pre-review of this decision's draft: §4:1's condition exactly as stated, an Unknown
  requester alone not counting; §7:1 by its condition and ending with ADR-0452 §3:2, with ADR-0338
  §10:5 recorded; §3:1 by its condition, with ADR-0383 §8:1 recorded; §5:1 ending with ADR-0442 §9:2;
  and the members §1:4 names, `Sight.sees_carried` among them.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and in
each section's notes; §5's reading of ADR-0447 §2:3; §9's rows and their marks; and
§10's account of why each record is owed and in which form.

## Consequences

- PI-a's reviewers read every outcome of its change in merged text: ADR-0442 §14's rows, ADR-0445
  §13's row 21, ADR-0448 §5's, ADR-0452 §9's and §9's here.
- Each domain's export carries every record its containers carry that the owner may see; a hub chat
  message whose derived home differs from its conversation's is in neither, on `main` as from PI-a,
  until #4161 is ruled.
- A held memory's evidence may name, and planning's counts may count, an episode the reader does not
  see; no text is given, and this must end before any deploy.
- A stranger's or an entity's work writes to no story, as on `main`, and may still start one holding
  its own episode alone; an event's work stays as ADR-0448 §2 records it.
- An entity's work may send a text into an owner's hub chat conversation that holds a message naming
  that entity, where its checks pass it; `main` did not list that conversation to it.
- A bound person-model `clear` leaves a person whole where it cannot erase them whole, until it is
  ruled before any deploy.
- **Revisit** if a memory writer returns (§3, §6), if a decision lists what a work that is no
  person's may write to a story (§4), if a second person is admitted, or if the build is deployed
  before the last lane.

## Alternatives considered

- **Leave the export by each record's own derived home (for §2).** Records the owner can see, a
  story's notes and the hub's seed's change among them, would be in no export.
- **Place a hub chat message by its conversation's stored home too (for §2).** It would export a
  message `main` exports by neither, a change no ruling made and no outcome of PI-a; #4161 holds it.
- **Leave supports out of a bound read now (for §3).** It needs every write-back of a memory to merge
  first, or a read and a write would drop supports; that is the ending §3:3 names, more than PI-a
  carries.
- **Record the story writes of rows A1 and A3 as outcomes behind their check (for §4).** An entity's
  work passes the default row, and its write can narrow a story so that its starter loses it.
- **Refuse a `start_matter` holding the work's own episode alone too (for §4).** It narrows against
  `main`, which wrote it, for no outcome the rows leave unlisted.
- **Erase a bound `clear`'s held persons whole regardless (for §7).** It destroys records the sight
  does not hold and counts them.
