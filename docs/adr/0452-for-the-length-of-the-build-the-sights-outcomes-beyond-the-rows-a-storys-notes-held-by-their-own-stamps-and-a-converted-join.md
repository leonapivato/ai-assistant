# 452. For the length of the build, the sight's outcomes beyond the rows, a story's notes held by their own stamps, and a converted join

- Status: Proposed
- Date: 2026-12-11
- Scope: lane PI-a, the sight by stamps (ADR-0442 §3:2; draft PR #4115), and what its change does
  that ADR-0442 §14's rows and ADR-0448 §5's do not name; and, for one outcome, lane PI-b3, the
  reads by stamps (ADR-0449 §2:5), and what it does that ADR-0449 §9's rows do not name. It holds
  for the length of the build alone, each point until the moment it names. It states its status
  and scope (§1); a story's notes and summaries (§2); the owner's acts on a record the owner's
  sight does not hold (§3); a request or a task a work's sight would not see (§4); a work whose
  facts were not recorded (§5); a held story's member entries (§6); an entity requester and
  spawning (§7); a converted join, and a work that starts from a conversion (§8); the rows (§9);
  earlier decisions (§10); what it leaves (§11); and whose each point is (§12).
- Authorization: the coordinator's rulings of 2026-12-11, given to the lane that wrote this
  decision, which the coordinator assigned 0452, on two independent reviews of PI-a's draft and a
  pre-review of PI-b1's (draft PR #4143). The work is owner-directed and under no milestone (the
  owner, 2026-12-06: "do the one build, no milestone needed"). No other owner sentence is quoted,
  and none was asked: **every rule below is the coordinator's ruling, and every wording this
  decision's own** (§12).
- **A decision only.** It changes no Protocol, type, field, store, stored shape, wire frame or
  code, and adds no rule to what ADR-0442 §3 has PI-a build beyond stating, in §2, the reading
  PI-a builds of a story's notes and summaries.
- **Partially supersedes**, each for the length of the build: ADR-0383 (§8:3, in *so no member
  ... a reader is shown names a withheld record*, for a held story's member entries); ADR-0420
  (§6:6, in *no count ... and no name of a record left out*, for a held story's member entries,
  from PI-b3 while §6:1 here holds); ADR-0388 (§5:1, in *and it sees nothing else*); and ADR-0449
  (§8:1, in *is not shown*, for a work after a join of a converted input) (§10). It **amends** the
  unmarked text of ADR-0420 (§6's note and a Consequence on what a default chat reads), ADR-0442
  (§2's note, §14's note on ADR-0420 §6:6, two of its Consequences), ADR-0448 (§4's note on
  spawning) and ADR-0449 (rows U1 and U3, §11's note on ADR-0442, two of its Consequences) (§10).
  It amends nothing else.

## Context

ADR-0442 §14, ADR-0448 §5 and ADR-0449 §9 list in rows each case where what a model is shown, or
what a work does, changes against `main` as PI's changes land. Two independent reviews of PI-a's
draft on 2026-12-11 found outcomes that are in none of them, and one defect, since fixed on that
branch, whose rule the merged text should state plainly; a pre-review of PI-b1's draft found a
case that makes a Consequence of ADR-0449 false. ADR-0442 §16:1, ADR-0448 §7:1 and ADR-0449 §12:1
bar citing them for a case their rows do not name. The coordinator ruled each case; this decision
names them, so that PI-a's and PI-b3's reviewers read merged text.

**As read**, on PI-a's branch, the one PR #4115 heads, at `d647d9971`, nineteen commits on `main`
`cfabeed04`; on PI-b1's branch, the one PR #4143 heads, at `e03b23e14`; and on `main` at
`cfabeed04`. Neither branch is merged, and nothing below says that either is.
*Read* means read in the code; *evaluated* means run by this lane on `main`'s `core` functions;
*not driven* means no run through the engine or the composition root establishes it.

- **The sight from PI-a.** `Sight.sees` sees a stamped record where every bound sees it by its
  stamps (ADR-0420 §6:7), or where a store records it as made by the sight's activation, given as
  `made_by` (ADR-0383 §7:4). An owner's act's sight is one `person` bound for the owner (ADR-0420
  §6:9), which sees a record whose privacy is anyone or names the owner; it holds every
  `Conversation` (ADR-0442 §9:2). On `main` the owner's sight from none saw the owner's domain and
  the shared things, which with one person admitted held every record.
- **What a bound store answers.** A record its sight does not hold is answered as one never
  written, and a write that would change a record it does not give back is refused as a write to
  one it does not hold (ADR-0383 §7:2, §7:5, §8:2; ADR-0385 §5:3). PI-a changes neither rule; it
  changes the sight they are read through.
- **What a work's writes carry.** A record a work writes carries the activation's score taken
  together with the build's score for that write (ADR-0438 §3:1, §3:2), so a work whose
  activation's score has privacy no one writes every record at privacy no one (ADR-0448 §3:1).
  *Evaluated*: the owner's stamp taken together with Unknown at viewers no one has privacy no one.

A bare section reference, such as §2:1, is to this decision.

## Decision

We will record that from PI-a a story's notes and summary versions are held by their own stamps as
well as with their story; that an owner's act on a record the owner's sight does not hold changes
nothing, so the owner cannot delete such a record or a conversation keeping one; that a request or
a task its writer's sight would not see is refused; that a work whose facts were not recorded sees
what anyone may see; that a held story's member entries name and count episodes its sight does not
hold; and that ADR-0448 §4 describes an entity requester's spawn the engine does not offer. We will
also record that from PI-b3 a work whose starting privacy or a join's privacy is one of the build's
conversions reads by that narrower value, and add a case to the test ADR-0449 §8:4 names.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §8 hold from this decision's merge for the length of the build, each until
> the moment it names, describe what the hub does from the change each names, and decide nothing
> about the finished design.

> **Normative.** This decision adds no bound, exception or widening to the sight ADR-0420 §6:7 to
> §6:10, ADR-0442 §8 and §9 and ADR-0449 §4:1 give PI-a and PI-b3.

### 2. A story's notes and summaries

> **Normative.** From PI-a, a bound story store gives back a note, the first note among them, and a
> summary version, with the summary it wrote, only where its sight holds the story and also sees
> that record's own score by its stamps, read with no maker; a story's current summary is the
> newest version its sight holds, and its pending notes are those it holds.

> **Normative.** From PI-a, a note or a version a bound story store does not hold is answered as one
> never written, applied before any page is cut, so it leaves no gap, no count and no cursor.

> **Normative.** From PI-a, a bound story store refuses a summary's write that takes in a note it
> does not hold, as a write to a record it does not hold.

**Why it follows.** A note and a summary version each carry one score of their own (ADR-0417 §6's
`StoryNote, StoryFirstNote` and `StorySummaryVersion, StorySummaryDraft` rows), and a note's write
leaves its story's header as it is (ADR-0433 §2:3), so a story can carry a note narrower than
itself. ADR-0442 §9:5 holds only "A story's log lines and member entries" with their story, and
ADR-0420 §11:2 counts a `StoryNote` among the types of "stored record that is a CUB of its own".
Under ADR-0420 §6:7 and ADR-0442 §10:1 each is then seen by its own stamps; a note of a story the
sight does not hold cannot be named at all, the story being answered as never written (ADR-0383 §8:2). No store records
a note or a version as made by an activation (ADR-0383 §7:4: "that activation's episode, its
effects, and the approval requests it asked"), so no maker applies. A summary's write that takes in
a note marks it taken in, a change to a record the store does not give back (ADR-0383 §7:5).

**As built on PI-a's branch** (*read*): commit `7b2578768`, which no later commit on the branch
touches in the story store, filters `notes`, `summary_versions`, `current_summary`, `summary_at`
and `export` by `_note_seen` and `_version_seen`, each the sight's predicate over the record's own
score with no maker, in the SQL before any `LIMIT`, and `write_summary` refuses `not_held` for a
note it takes in that is not held; `FakeStoryStore` does the same, and `StoryStore.bound`'s
documented meaning says so.

**The production paths that write a note narrower than its story** (*read*, on `main`):

- planning's `note_matter` call (`StoryCalls._note` in `orchestration/story_calls.py`), which scores
  the note with the work's say at the story's home's people taken with the activation's score as it
  stands at the write, so a note written after the work read something narrower than the story is
  narrower than it;
- the owner's `add_story_note` (`Engine._owners_note`), which scores the note with the command's own
  stamp at the viewers the owner names (`command_score`), whatever the story's privacy.

**No merged sentence becomes false.** ADR-0442 §10's table quotes `main`'s documented meaning, as a
record of it. ADR-0442 §14's row A1 lists "a note" among the records of anyone a work with an
unidentified sender holds "where its other bounds see it"; §2:1 adds that its story is held too,
which the row leaves out and which is unmarked text (ADR-0089 §3:1), read as completed here. Row A2,
"Not held" for a record whose privacy is not anyone, holds of a note from §2:1, and rows A3 and A4
likewise. It is a reading of merged clauses, recorded so that a reviewer has it in one place, and
takes no record on any earlier decision.

**When it ends.** It is a reading of ADR-0420 §6:7 and ADR-0442 §9:5, and ends with ADR-0442 §9,
with the lane that retires homes and at the latest the last lane (ADR-0442 §13).

### 3. The owner's acts on a record the owner's sight does not hold

> **Normative.** From PI-a, an owner's act on a record the owner's sight does not hold answers as for
> a record never written and changes nothing (ADR-0385 §5:3; ADR-0383 §7:5, §8:2), where `main`
> did its work.

> **Normative.** From PI-a, the owner's delete of a conversation that keeps a message, or a deleted
> message's marker, that the owner's sight does not hold deletes nothing of that conversation and
> answers `False`; and the owner's forgetting of a conversation forgets the episodes on its place
> that sight holds and leaves the others.

> **Normative.** §3:1 and §3:2 are accepted for the length of the build, and end only with a
> decision that provides what an owner's act may do to a record the owner's sight does not hold;
> no merged decision ends them before the last lane.

**The condition.** The owner's sight holds a record whose privacy is anyone or names the owner
(ADR-0420 §6:9: "so an owner's own act sees what the owner may see"), and every `Conversation`
(ADR-0442 §9:2). A record whose privacy is neither is the condition, however it came to be. **The
routes to such a record known today; this list is not exhaustive:**

| Route | How established |
| --- | --- |
| ADR-0448 §3:1's fault: every record a work writes after it is shown a block whose reading is missing carries privacy no one, a reply in the hub chat, a remembered memory, its episode, a story it starts or notes and a ticketed pin among them | Read; *evaluated*: the owner's stamp taken with Unknown at no one has privacy no one |
| ADR-0448 §3:3's fault: an event's or an unidentified sender's input whose place's settings cannot be read when it arrives, its episode and what its work writes, and an unlinked device's message in a hub chat so fixed | Read |
| ADR-0442 §14's row A4: a record a place or a connection gives whose starting viewers the owner's commands set without the owner | Read |
| From PT-a, a story narrowed to no one (ADR-0450 §2), and what a later work shown it by a fetch writes (ADR-0450 §5's third row) | Read |

**The acts, each against `main`; this list is not exhaustive.** Each reads and writes through the
store bound to `Engine._owners_sight(None)`, unchanged on PI-a's branch; what changes is that sight.

| Act | From PI-a, on such a record | On `main` | How established |
| --- | --- | --- | --- |
| `forget`, of a memory record or an episode | `False`; nothing destroyed | Destroyed | Read: `Engine._forgotten`; the memory store's `_delete_sync` on PI-a's branch |
| `unguard`, of a memory record | `None`, as an id naming nothing live | Widened to anyone | Read: `Engine._place` |
| `forget_notification`; `dismiss_notification` | As for a notification never written | Destroyed; dismissed | Read: `Engine._forget`. No route to a notification the owner's sight does not hold is known: an admission is refused unless the admitting sight sees its score |
| `delete_message` | `False` | Deleted | Read: `_delete_message_sync` on PI-a's branch |
| `delete_conversation`, of a conversation keeping such a message or marker | `False`; nothing of the conversation deleted, what the owner can see included | Deleted whole | Read: `_stamp_deleted_sync` and `_keeps_unheld` on PI-a's branch; evaluated by the stores review of PI-a, whose probe is not kept |
| `forget_conversation` | Such episodes on the place left | Forgotten | Read: `Engine._forgetting_conversation` |
| `unpin_memory`; `remove_style_mark`; `accept_person_suggestion`, `dismiss_person_suggestion` | Refused `unknown_record` | Done | Read: the person-model store's `_remove_sync` and `_pending` on PI-a's branch. A style mark or a suggestion has no production writer (ADR-0448 §4), so the last three are not reached in production today |
| An owner's act on a story: `link_story`, `unlink_story`, `merge_stories`, `split_story`, `move_story_members`, `add_story_note` | Refused as for a story never written | Done | Read: each binds the story store to the owner's sight and leaves an unheld story to the store's own refusal |
| `stop_activation`, of an activation that has ended whose episode that sight does not hold | `no_such_activation` | `already_ended` | Read: `Engine._stop`. A running activation is stopped whatever the sight sees, as on `main` |

**No act was dropped.** Each answers otherwise than `main` only on a record the condition names,
which `main`'s sight held. `tap_approval` and the approvals panel are not in the list: from PI-a a
request is written only where its writer's sight sees it (§4), and every work that may ask is a
person's work whose sight holds the owner's `person` bound, so no written request is one the
owner's sight does not hold.

**What still removes such a record** (*read*, on `main`): `Engine.purge_expired` sweeps the memory
store and the notification store unbound, so an episode, whose `expires_at` capture stamps from the
retention horizon, a memory record with a deadline and a notification with a retention leave at
their deadline whatever their privacy. Nothing sweeps a conversation's messages, and the retention
reclaim never drops a conversation that holds one (ADR-0293 §5:4; `_drop_if_eligible_sync`), so a
conversation keeping such a message, and that message, stay; a story, a note, a pin and a person-model
record have no sweep either. Deleting the owner's data whole destroys the data directory
(ADR-0126). Nothing in the build ends §3:1's outcome.

**Against ADR-0004 §6.** ADR-0004 §6 says: "The user can **view, export, and delete** their data."
For a record §3:1 names, from PI-a the owner can do none of the three: the owner's sight does not
show it, `export_domain` exports it by neither domain (ADR-0448 §3's note), and no delete reaches
it. The tension is plain and is not argued away: §3:3 accepts it for the length of the build, on
the routes above, each a fault, a place the owner's own command set without the owner, or a story
PT-a narrows to no one. It is the way ADR-0426 §4:7 already has the finished design treat a record
nobody may see: it "stays stored and is shown to no activation and no person and held in no
export".

**Readings, not rulings.** ADR-0293 §2:3 has deleting a conversation delete "the conversation and
its transcript", and §2:5 has forgetting reach "the episodes on its place"; each describes the act
done over what the acting store holds (ADR-0383 §7:2), as ADR-0385 §5:3 already answers `False` for a
conversation the owner's sight does not see, so neither becomes false. ADR-0426 §4:10's "so
`AssistantEngine.forget` and every built act that erases a record stay as built" stays true: no act's
code changes, only the sight ADR-0420 §6:9 gives it.

### 4. A request or a task its writer's sight would not see

> **Normative.** From PI-a, a work's new approval request or new task whose score that work's sight,
> as it stands at the write, does not see by its stamps, read with no maker, is not written, and the
> call is answered as where it is not offered (ADR-0388 §6:2), where `main` wrote it.

> **Normative.** §4:1 is accepted for the length of the build: it only narrows what a work may
> write, and, where the call would have asked, turns an ask into a call not offered and never a
> refusal into an ask.

**Why it follows.** ADR-0388 §6:2 has a write that a store checks against "whether an equal record
is already waiting", or against a chain or pending limit, "made only where the writer's sight, as it
stands at the write, ... sees the home the record lands in". From PI-a a bound plan store holds a
task and a request by their stamps, in place of the domain of the person each is for (ADR-0442
§10:1, §14's note on tasks and requests), so the figure it checks is of the records the writer's
sight sees by their stamps, and §6:2 is read so: `ApprovalCalls._writing` tests
`sight.sees(request.score)` and `TaskManager._spawned` the task's score once made, before an id is
minted (*read*, on PI-a's branch). Read with a maker, every request a work writes would be its own
(ADR-0383 §7:4), so a stranger's work, whose sight does not see the owner's requests, would write a
duplicate of one the owner's work already waits on, which `main` refuses; the guard reads with no
maker for that reason.

**The condition, and the routes known today; this list is not exhaustive.** A request or a task
takes in the activation's score (ADR-0438 §3:1), so the condition is a person's work whose
activation's score leaves the owner out of its privacy:

| Route | How established | Ends |
| --- | --- | --- |
| ADR-0448 §3:1's fault: privacy no one after a block whose reading is missing | Read; the privacy *evaluated* | As ADR-0448 §3:5 ends §3:1 for that block's source |
| The owner's forward on the line where the place's starting viewers leave the owner out, by ADR-0448 §3:3's fault or by the owner's own command (`set_starting_viewers` asks only that they cover the audience with its carrier): the forwarded words are stamped Unknown at those viewers (ADR-0450 §2's third route), the work stays the owner's (`persons_work`), and its writes take that stamp in | Read; not driven | No merged clause ends it: the stamp is the input's own, not a conversion |

So §4:1 is not reached on a fault alone: the owner's own command reaches it. On `main` the guard read
the domain of the person each record is for, which the owner's work saw, and both were written.

**ADR-0448 §3:1 stays true.** Its "every record the work writes afterwards carries privacy no one
and is seen by no sight but the writing activation's own" speaks of what the work writes; under
§4:1 the work writes no request and no task, and every record it does write is as §3:1 says.
ADR-0388 §6's note that "§6:2 refuses no write code makes today" is a snapshot of `main` at
`5e2e824bd`, true of that tree.

### 5. A work whose facts were not recorded

> **Normative.** From PI-a, a work whose facts were not recorded (ADR-0368 §2:4) has a work's sight
> of one `anyone` bound and its activation, so it sees its own records and every record whose
> privacy is anyone, where `main`'s sight of that work saw its own records alone.

> **Normative.** §5:1 is accepted for the length of the build: the sight, remade once the work's
> facts are recorded, is the meet of the two (ADR-0388 §5:2), so it keeps the `anyone` bound and
> never widens, and a record whose privacy is anyone is within every ceiling (ADR-0420 §6:1).

**As built on PI-a's branch** (*read*): `ActivationState._see` passes no requesters where the facts
are `None`, and `Sight.of_work` given none makes `(SightBound.anyone(),)` with the activation and
reads no sender (ADR-0388 §5:3); `had.meet(made)` keeps every bound it had. It is reached only by
`record_started`'s defect path, logged `work_facts_unrecorded` and `work_sight_degraded`.

**Why ADR-0388 §5:1 takes a record.** ADR-0388 §5:1 has such a work's sight "an anyone bound alone,
and its activation", and ends "and it sees nothing else". ADR-0420 §6:7 has an `anyone` bound see
"one whose privacy is anyone", so from PI-a the sight §5:1 names sees records of anyone, and the
limb *and it sees nothing else*, which held while an `anyone` bound saw no home, is false. ADR-0414's
record on ADR-0388 retires what §2:3, §2:5, §3:2 and §7:1 rule by a home, not §5:1. ADR-0442 §8:2
says the same of a producer's sight, an `anyone` bound alone where it records no requesters, and not
of a work's; its §8's note read ADR-0383 §6:7's "sees nothing" so, with no record. A reader holding
ADR-0388 alone would build a sight that sees nothing but its own (ADR-0082 §1), so §10 records §5:1
superseded in that limb. A record whose privacy is anyone is one anyone may see, so nothing is shown
to anyone its stamps exclude.

### 6. A held story's member entries

> **Normative.** From PI-a, a bound story store gives a story it holds its member entries whole, as
> ADR-0442 §9:5 holds them with their story: a view's member rows and member count, and its current
> summary's pending episodes, name and count episode members whose own score the same sight does not
> see.

> **Normative.** No text of an episode a sight does not hold is given by such a name, each episode
> being read through the memory store bound to the same sight, and a story's count of changes a
> model is shown counts only the pending episodes that store gives back.

> **Normative.** §6:1 is accepted for the length of the build, as identifiers and a count; it ends
> when #4145 is closed by a change or a decision ends it, and must have ended before any deploy.

> **Normative.** Where #4145 is not fixed when PI-b3 is briefed, PI-b3's brief carries that PI-b3
> builds ADR-0420 §6:6 for every read save a held story's member entries, which stay as §6:1 has
> them, and that PI-b3's pull request names that exception.

**Why it happens.** A story's privacy is its creating write's, met with each later write that
narrows it (ADR-0433 §2:2), while an episode member's score takes in everything its work was shown
(ADR-0417 §4:13), so an episode linked into a story can be narrower than the story. On `main` the
home rule kept a story's members in its home (ADR-0383 §4:7), so no sight held a story without its
members. ADR-0442 §9:5 holds member entries with their story; it does not test the episode each
names.

**What reaches a model, the routes known today; this list is not exhaustive** (*read*, not driven
through the production root):

| What | Where | Shown |
| --- | --- | --- |
| A story's member count | `StoryViewPage.member_count`, read by `StoryReads.members` | In what a later pass is told left a matter, a member count that fell (`_Reread.members` in `orchestration/planning.py`) |
| A related story's member count in a matter's standing | `_member_count` in `orchestration/story_standing.py`, from the related story's view | "with N members" |
| The pending episodes' identifiers | `StorySummaryState.pending_episodes` from `current_summary` | Not rendered: fetched through the bound memory store, which gives back only what it holds |
| The member rows | `view`'s entries | The standing's timeline is built over the episodes the bound memory store gives back (`_shown`), so its counts are over those |

The count of changes, `changes` in `StoryReads._story`, counted every pending episode before PI-a's
`a7ffcca87` and counts those the bound memory store gives back after it (*read*).

**Why ADR-0383 §8:3 takes a record.** ADR-0383 §8:3 holds that "no member, link, pin, mark, lineage,
reply or evidence a reader is shown names a withheld record", and ADR-0414's record on it keeps that
guarantee, holding "by leaving such a name out (ADR-0414 §10:15)". §6:1 gives a reader member rows
and pending episodes naming an episode withheld from it, so the guarantee is false for them from
PI-a. ADR-0442 §9:5, a later marked clause, holds the entries with their story and says nothing of
§8:3, and its §14's note claims ADR-0420 §6:6 already holds because a bound store "shows no name of
it (ADR-0383 §8:2, §8:3)". §10 records §8:3 superseded in part, for a held story's member entries
alone, and amends that note.

**Why ADR-0420 §6:6 takes a record.** ADR-0420 §6:6, "no count, no label and no name of a record
left out", is built by PI-b3 (ADR-0449 §2:5), so §6:1 makes it false from PI-b3's merge if #4145 is
still open then. §10 records §6:6 superseded in part, for a held story's member entries alone, from
PI-b3's merge for as long as §6:1 holds, and §6:4 says what PI-b3's brief then carries.

**Why §6:1 must end before any deploy.** ADR-0414 §1:2 reads: "Nothing is built from this decision
until a build is agreed under the coordinator's planning, and nothing in it changes what the running
hub reads, shows, offers, allows, asks, sends or writes before that build is deployed." ADR-0414
§10:15 reads: "A reader is shown a CUB's names, a member, link, pin, mark, lineage, reply or
evidence, only where it sees the record named; a name of a record it does not see is left out, as
ADR-0383 §8:2 has a record never written, so no name a reader is shown names a record withheld from
it and no view marks one withheld (ADR-0383 §8:3)." So §10:15 binds the hub once the build is
deployed, and §6:1 makes it false; §6:3 has §6:1 end before then, and ADR-0414 takes no record, as
nothing is deployed before the last lane (ADR-0417 §9:5). Neither §6:1 nor its records make a record
visible to anyone its stamps exclude: a name and a count are given, and no episode.

### 7. An entity requester and spawning

ADR-0448 §4's note reads: "By reading, not driven: an entity requester's work may spawn a task on
`spawn_task`'s starting default row (ADR-0441 §12's first row; `STARTING_ROWS`)". The engine offers
spawn only to a person's work (`Engine._scheduling`: "spawn is offered only to a person's work"),
and `persons_work` is `None` for a work with an unidentified sender, a sender with no person among
them, so an entity requester's work is offered no spawn and no production task carries an entity
requester (*read*). The sentence is unmarked text a fact of the code makes false, and §10 amends it.
Its other limb, a person's work standing at none (ADR-0438 §3:3) where a row lets its call run,
stands: a work whose level falls to none keeps its senders and its facts, so it stays a person's
work. ADR-0448 §4:1 and §5's row on a task with no stamp of the owner's stand on that limb. No rule
changes.

### 8. A converted join, and a work that starts from a conversion

> **Normative.** From PI-b3 for the length of the build, where a work's starting privacy, or the
> privacy of an input that joins it, is a score the build converted at a people set, which names no
> entity, its `covers` bound (ADR-0449 §4:1) is made from that narrower value, so within its ceiling
> and its bounds by sender it is shown records whose privacy covers that value, where its place's
> audience names providers the value leaves out; its present privacy, and so its way out, narrows
> with it.

> **Normative.** §8:1 is accepted: it ends with ADR-0449 §8's conversions, as ADR-0449 §8:1's
> outcome ends, and at the latest at the last lane, and ADR-0449 §8:2 applies to it as written.

> **Normative.** The test ADR-0449 §8:4 names also holds, for §8:1, one case per route of the table
> below whose work's ceiling holds a record of the owner alone, in which that work, on a fixture
> whose common providers' group has a member, is not shown a record whose privacy is the owner
> alone; a route found later adds a case, as ADR-0449 §8:5 has a source add a record, and §8:1 has
> ended when those cases pass.

**The case the pre-review found.** ADR-0420 §7:2 makes the cut's privacy "the starting privacy met
with each join's", and ADR-0449 §4:1 makes the `covers` bound from it. A work that asks for a yes
commonly takes in its own approval's tap outcome as a joined input; the outcome's message is scored
at its request's mark (`said_score` of the tap's say and level at the label `_admit_approval` hands
it, the request's mark), and a mark is a people set with entities left out. *Evaluated* on `main`'s
`core`: in a default chat with one provider the owner's message has privacy the owner and the
provider; its people-set mark is the owner alone; the tap's message has privacy the owner alone; the
meet is the owner alone; and a record of the owner alone does not cover the starting privacy but
covers the meet. PI-b1's `ActivationState` meets each joined input's privacy so in the cut's
privacy (*read*, on PI-b1's branch). So after the owner's yes such a work is shown records of the owner alone, a
sensitive chat's and what an earlier default-chat work wrote among them.

**The routes known today; this list is not exhaustive:**

| Route | The narrower value | Bounded by its ceiling too | How established |
| --- | --- | --- | --- |
| A work that takes in its own approval's tap outcome, asked in a default chat with providers | The owner alone, from the join | No: the owner's | The scores *evaluated*; the join read (the cut's privacy on PI-b1's branch); not driven |
| An approve's work of a request asked there | Its starting privacy, its request's privacy (ADR-0449 §3:1): the owner alone, the request being a §3 write at the mark taken with the activation's score | No: its tapper's | *Evaluated*: such a write's privacy is the owner alone; ADR-0449 §3's note found it equal to the trigger's |
| A task's firing, of a task spawned there | Its starting privacy, its instruction's score's (ADR-0420 §6:2), the same §3 write | No: its stored requesters', the owner | *Evaluated* as above; read |
| An informational event's work | Its start level converted, persons alone | Yes: Unknown's ceiling holds only what anyone may see (ADR-0420 §6:1) | *Evaluated*: an event at a label naming the owner has privacy the owner |
| A start level read past its deadline | No one (`Engine._arrived_labels`, ADR-0448 §3:3) | Yes, as above | *Evaluated* |

The last two are bounded by the ceiling: a covering bound narrower than anyone admits nothing an
`anyone` ceiling does not already hold back, so they take no case under §8:3.

**No change against `main`.** `main`'s floor in a default chat is `derived_reach` of its inputs'
scores, entities left out (ADR-0442 §14's row B1's `main` column): *evaluated*, the owner alone. A
record of the owner alone is shown there on `main`, and from PI-b3 is shown in each route above as on
`main`. No record becomes visible to anyone its stamps exclude: each route's work holds the owner
among its requesters, or its ceiling bounds it, and its present privacy, which its way out reads,
narrows with the bound.

**Why ADR-0449 takes records.** ADR-0449 §8:1 has a record an earlier default-chat work wrote "not
shown" in a default chat with providers, and §8:1 here shows it after a converted join, since the
bound is the owner alone and that record's privacy is the owner alone; §10 records §8:1 superseded in
that phrase for such a work. Its Consequence, "a default-chat work never reads the owner's
sensitive-chat records, whatever converted block it saw", its row U3's "Where it names the owner
alone, a sensitive chat", its row U1's "Not shown" and its Consequence on what a person would see are
unmarked text §8:1 makes false, and §10 amends them. ADR-0449 §8's list names the source already,
"An approval's outcome ... at its request's mark", and its note that "a join from the joined input"
passes a narrowing on; what it does not say is that a narrower bound shows more, which §8:1 says.

**The two other values of the class.** The pre-review named an informational event's starting
privacy and a start level read past its deadline. Each is a conversion narrower than the place's
audience, and each work's requester is Unknown, whose ceiling holds only a record whose privacy is
anyone, so its narrower bound shows nothing more.

### 9. The rows

Each row is a case where PI-a or PI-b3 gives otherwise than `main`, or than a merged row says,
beyond ADR-0442 §14's, ADR-0448 §5's and ADR-0449 §9's rows, in production composition with one
person admitted. Marked with one of: *only narrows what is shown*; *only narrows what an act
reaches*; *only narrows what a work may write*; *something is now shown that was not*; *something is
now given that was not*; *no change against `main`*.

| Case | `main` | From | Mark | Reached | Rests on | Read or evaluated |
| --- | --- | --- | --- | --- | --- | --- |
| A held story's note, version or summary whose own score the sight does not see | Held with its story, by its home | PI-a: not given back; the current summary is the newest held; a summary's write taking it in refused | Only narrows what is shown, beside rows A1 and A3 | Wherever a note is written narrower than its story (§2's paths) | §2; ADR-0420 §6:7; ADR-0442 §9:5 | Read |
| An owner's act on a record the owner's sight does not hold | Done | PI-a: answered as for a record never written; nothing changed | Only narrows what an act reaches; the owner cannot delete it | By §3's routes, a list not exhaustive | §3; ADR-0420 §6:9; ADR-0385 §5:3 | Read; the conversation's delete evaluated by the stores review |
| The owner's delete of a conversation keeping such a message | Deleted whole | PI-a: nothing deleted, `False` | Only narrows what an act reaches | As above | §3:2; ADR-0383 §7:5 | Read |
| A new request or task whose score its writer's sight does not see | Written | PI-a: not written; answered as not offered | Only narrows what a work may write | By §4's routes, a fault or the owner's own command | §4; ADR-0388 §6:2 | Read; the privacy evaluated |
| A work whose facts were not recorded, and a record whose privacy is anyone | Not seen | PI-a: seen | Something is now shown that was not, within every ceiling | `record_started`'s defect path alone | §5; ADR-0420 §6:7 | Read |
| A held story's member rows, member count and pending episodes, naming an episode the sight does not hold | Named only members of the story's home, which the sight held whole | PI-a: named and counted; no text | Something is now given that was not: identifiers and a count | Wherever an episode linked into a story is narrower than the story | §6; ADR-0442 §9:5 | Read |
| A work whose starting or join privacy is a conversion narrower than its place's audience, and a record of the owner alone | Shown: the floor is the owner alone | PI-b3: shown | No change against `main`; against ADR-0449's rows U1 and U3, shown where they say not | By §8's routes, a list not exhaustive | §8; ADR-0420 §7:2; ADR-0449 §4:1 | The scores evaluated on `core`; the join read |

**Changes that move no outcome here:** a note whose own score the sight sees, in a story it holds
(§2); an owner's act on a record whose privacy is anyone or names the owner (§3); `tap_approval`
(§3's note); a request or a task an owner's work writes at a privacy naming the owner (§4); an
informational event's work and one whose start level was read late, under §8:1 (§8's note).

### 10. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0383, ADR-0388, ADR-0420 and ADR-0449 and in a dated header note on each, and its amendments
> in dated header notes on ADR-0420, ADR-0442, ADR-0448 and ADR-0449, with the qualifier on
> ADR-0448's status line,
> atomically with this ADR under ADR-0070 and ADR-0082, preserving their ratified bodies; the
> changes take effect on this ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0383 §8:3, in *so no member, link, pin, mark, lineage, reply or evidence a reader is shown names a withheld record*, as ADR-0414's record keeps it | **Partially superseded** for the length of the build, for a held story's member entries alone: a view's member rows and count and its pending episodes may name and count an episode the reader's sight does not hold | §6 |
| ADR-0420 §6:6, in *no count, no label and no name of a record left out* | **Partially superseded** from PI-b3's merge for as long as §6:1 holds, for a held story's member entries alone: their rows and count and a story's pending episodes may name and count an episode left out; PI-b3's brief carries the exception where #4145 is open (§6:4) | §6 |
| ADR-0420 §6's note, *a default chat's activation reads nothing a sensitive chat wrote*, and its Consequence *a default chat reads nothing a sensitive chat wrote* | **Amended**: unmarked text §8:1 makes false for a work from a converted join, an approve's work and a task's firing, as `main`'s floor already does | §8 |
| ADR-0388 §5:1, in *and it sees nothing else* | **Partially superseded** for the length of the build: such a work's sight also sees every record whose privacy is anyone | §5 |
| ADR-0449 §8:1, in *is not shown* | **Partially superseded** for the length of the build, for a work from a join of an input the build converted at a people set: from that join it shows such a record where §4:1's bound, made from the narrowed value, finds it | §8 |
| ADR-0449's Consequences *A work's `covers` bound follows ... whatever converted block it saw* and *What a person would see ... a default chat that does not recall what default chats wrote*; row U1's *Not shown*; row U3's *Where it names the owner alone, a sensitive chat*; §11's note *ADR-0442 §2's note and its Consequences on what a default chat reads stay true under §4:1* | **Amended**: unmarked text §8:1 makes false | §8 |
| ADR-0442 §2's note *never in a default chat*; §14's note on ADR-0420 §6:6, §6:11 and §4:12, in *shows no name of it (ADR-0383 §8:2, §8:3)*; the Consequences *a default chat reads nothing a sensitive chat or the page wrote (B1)* and *Until PV, every page write ... is shown only in a sensitive chat at the owner alone or a work the ask made narrower* | **Amended**: unmarked text §6:1 and §8:1 make false | §6, §8 |
| ADR-0448 §4's note, *an entity requester's work may spawn a task on `spawn_task`'s starting default row* | **Amended**: unmarked text a fact of the code makes false | §7 |
| ADR-0442 §9:5; ADR-0417 §6's story rows; ADR-0433 §2:3; ADR-0420 §6:7, §11:2; ADR-0383 §7:4, §7:5, §8:1, §8:2 | Applied: a note and a version held by their own stamps | §2 |
| ADR-0442 §14's rows A1 to A4 | Read: row A1 completed for a note, its story held too; A2 to A4 hold | §2 |
| ADR-0420 §6:9; ADR-0385 §5:3; ADR-0383 §7:2, §7:5, §8:2; ADR-0442 §9:2 | Applied: what an owner's act reaches | §3 |
| ADR-0293 §2:3, §2:5, §5:4; ADR-0426 §4:7, §4:10; ADR-0126 | Read: each stays true | §3 |
| ADR-0004 §6 | Read: in tension with §3:1 for the records it names, stated plainly | §3 |
| ADR-0388 §6:2 | Applied, read with stamps: *the home the record lands in* read as the record by its stamps, with no maker | §4 |
| ADR-0448 §3:1, §3:5; ADR-0388 §6's note | Read: each stays true | §4 |
| ADR-0388 §5:2, §5:3; ADR-0442 §8:2 | Applied | §5 |
| ADR-0414 §10:15, §1:2 | Read: they bind the deployed hub, so §6:1 must end before any deploy (§6:3) | §6 |
| ADR-0448 §4:1 and §5's task row | Stand on their other limb | §7 |
| ADR-0420 §6:1, §6:2, §7:2; ADR-0449 §3:1, §4:1, §8:2, §8:4, §8:5 | Applied; §8:3 adds cases to §8:4's test, a stacked addition | §8 |

**Why these records, and no others.** A reader holding ADR-0383 alone would give a reader no member
naming a withheld episode, which §6:1 gives, and one holding ADR-0420 alone would have PI-b3 build
§6:6 for every read, a story's member entries among them; one holding ADR-0388 alone would build a degraded work's
sight that sees nothing but its own, which §5:1 does not; one holding ADR-0449 alone would expect a
default-chat work never to be shown what earlier default-chat works wrote at the owner alone, which
§8:1 shows after a converted join. Those are marked clauses each made false in a case, so each takes
a partial supersession on its status line and in a dated note (ADR-0082 §1). The other texts are
unmarked and supply no obligation (ADR-0089 §3:1); they state as fact what §6:1, §7 and §8:1 make
false, so they are amended under ADR-0070 §1, changing no decision. On ADR-0420's and ADR-0442's
lines, led by `Partially superseded by`, and on ADR-0449's once this records its supersession, the
amendments sit in the dated notes alone (ADR-0082 §2), while each partial supersession takes its pair
on the line; ADR-0448's line reads `Accepted`, so its amendment takes a
qualifier there as well. §2's reading, §3, §4 and §7's other limb make no marked clause false (their
notes), and §8:3 adds cases to the test ADR-0449 §8:4 names without making §8:4 false.

**ADR-0420.** §8:1 also makes ADR-0420's unmarked §6 note, "a default chat's activation reads nothing
a sensitive chat wrote", and its Consequence "a default chat reads nothing a sensitive chat wrote"
false in a case, which on `main` they already are, the floor being the owner alone; and §6:1 makes
its marked §6:6 false from PI-b3 while #4145 is open (§6's note). Each takes its record there.

### 11. What this decision leaves to others

- **The finished design**: what an owner's act may do to a record the owner's sight does not hold
  (§3:3), and whether the owner's delete of a place of theirs removes the records in it that they
  cannot see; and whether a story's member entries are held by what each member's own score lets a
  sight see (§6, #4145).
- **The coordinator**, as duties owed and not rules:
  - ruling #4145 before a second person is admitted, and, where it is not fixed when PI-b3 is
    briefed, carrying §6:4's exception in PI-b3's brief;
  - before PI-a's Codex round: the orchestration test slice re-run whole on PI-a's head, its worker
    having re-run only three files after a revert;
  - before any deploy: #4145 fixed, or a decision that ends §6:1's outcome (§6:3); §8:3's cases
    passing through the real composition; the upgrade comparison CI runs (`just upgrade-check`;
    `_memory_seen_carry` in `scripts/upgrade_stores.py`), which judges what the base wrote by home
    and from PI-a reads it back by `export_domain`'s sight, passing on the deployed head; and a
    story's count of changes counting only the pending episodes the bound memory store gives back,
    and §2's notes withheld from a story view that `read_matter` shows a work with an unidentified
    sender, each driven through the production root, which the reviews of PI-a did not do.
- **PI-a's and PI-b3's changes**: every name, test and docstring; whether PI-b3 pins §8:1 as it
  stands.
- **The owner**: nothing.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 12. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling** of 2026-12-11, given to
this lane on the two reviews of PI-a and the pre-review of PI-b1: §2, as a reading of merged text;
§3's outcome, with what still removes such a record left to this lane to verify and the open point
of the design; §4's outcome; §5's outcome; §6's outcome, as identifiers and a count, with #4145;
§7's amendment; §8's outcome, its ending and its case in ADR-0449 §8:4's test; and §11's duties.
Given anew the same day, after this lane stopped on its draft: §6's outcome ending before any deploy
(§6:3), with ADR-0383 §8:3 and ADR-0420 §6:6 superseded in part and PI-b3's brief carrying the
exception (§6:4); ADR-0449 §8:1 superseded in part, with the approve's work's and a task's firing's
routes, each adding a case (§8); ADR-0388 §5:1 superseded in part (§5); §3's account of what still
removes such a record and §4's routes, the owner's forward among them, as this lane found them; the
fence widened to ADR-0420's header; and the duty to re-run PI-a's orchestration slice (§11).

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and in
each section's notes; the routes and acts of §3, §4, §6 and §8 as found, each marked with how it was
established; the evaluations on `core`; §9's rows and their marks; and §10's account of why each
record is owed and in which form, the partial supersession of ADR-0420 §6:6 taking its pair on that
status line among them.

## Consequences

- PI-a's and PI-b3's reviewers read every outcome of their changes in merged text: ADR-0442 §14's
  rows, ADR-0445 §13's row 21, ADR-0448 §5's, ADR-0449 §9's and §9's here.
- **What a person would see**, were the build deployed between PI-a's merge and the end of §3 (it is
  not, ADR-0417 §9:5): they cannot delete a conversation of theirs that holds a message they cannot
  see, and nothing in the build removes that conversation or that message; the same holds of a
  memory record, a story or a pin they cannot see, save that the memory and notification purges
  take an episode, a memory with a deadline and a notification with a retention at its deadline.
  Each such record reaches them by a fault, by a place their own command set without them, or by a
  story narrowed to no one.
- A work whose activation's score leaves the owner out, after a fault or a forward on a line place
  the owner set without the owner, cannot ask for a yes or set a task; no merged clause ends the
  forward's route.
- A degraded work with no recorded facts sees what anyone may see.
- A story's member counts may count, and its member entries name, episodes the reader does not see;
  no episode's text is given.
- From PI-b3, a default-chat work with providers that took in its own approval's yes, an approve's
  work and a task's firing of a request or a task written there read what the owner alone may see,
  as on `main`, until the conversions end. **What a person would see**, were `main` deployed between
  PI-b3 and the last lane (it is not): a reminder set in a default chat, firing later, may be shown
  what a sensitive chat wrote, as on `main` today, and its way out narrows with it.
- **Revisit** if a second person is admitted (§6, #4145), if a route not in §3's, §4's or §8's
  tables is found, if a decision provides what an owner's act may do to a record the owner's sight
  does not hold, or if the build is deployed before the last lane.

## Alternatives considered

- **A story's notes held with their story (for §2)**, as PI-a's draft first built them: a story at
  anyone carries a note of the owner alone, which a stranger's work would be shown, against ADR-0420
  §6:7 and ADR-0442 §9:5's list.
- **The owner's acts reading by an unbound store (for §3)**: an owner's act would destroy or widen a
  record the owner may not see, a rule beyond the rulings and the finished design's to decide (§11).
- **Deleting the parts of a conversation the owner's sight holds (for §3:2)**: it would leave a
  conversation the owner deleted standing with messages they cannot see, and changes what
  `delete_conversation` does, a rule beyond the rulings.
- **A request's guard read with its maker (for §4)**: every request a work writes is its own, so a
  stranger's work would write a duplicate of one the owner's work waits on, which `main` refuses.
- **Reading ADR-0388 §5:1's last limb with stamps and no record (for §5)**, as ADR-0442 §8's note
  read ADR-0383 §6:7: the limb is a marked obligation a reader could build to, and it is false.
- **Filtering a story's member entries by each episode's score in PI-a (for §6)**: a contract change
  of the story store or a read of every member through the memory store, more than a few lines and a
  decision of its own (#4145).
- **Making the `covers` bound leave the converted join out (for §8)**: a rule beyond ADR-0420 §7:2
  and ADR-0449 §4:1, in a lane not yet briefed; ADR-0449 §8:2 holds the lanes as merged.
