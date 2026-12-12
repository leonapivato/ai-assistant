# 452. For the length of the build, the sight's outcomes beyond the rows, a story's notes held by their own stamps, and a converted join

- Status: Partially superseded by ADR-0454 (§3:1, in *changes nothing*, for a profile field alone, for the length of the build: the owner's set of a field whose part the owner's sight does not hold replaces that part, logging no old value) and ADR-0455 (§8:1, in *it is shown records whose privacy covers that value*, for the length of the build, for a work a join narrows: not of the person block's assembly, the channel window, the episode window's ids and recall's searches made before that join) and ADR-0456 (§2:1, in *also sees that record's own score by its stamps*, for `export_domain`'s one-domain bound alone, until the last lane: a held story's note, first note, summary version and the summary it wrote are tested against that bound by their story's derived home) and ADR-0457 (§4:3, in *a sight of those bounds and its activation*, for the length of the build, for a live work whose activation's identifier was not minted: its checks read through the writing sight made for it by the producer's reader, which names no activation; and in *its replace and its wait*, from PI-b3b: a spawn's replace and wait are read through the work's sight, a task that sight does not hold answered as one never written)
- Date: 2026-12-11
- Scope: lane PI-a, the sight by stamps (ADR-0442 §3:2; draft PR #4115), and what its change does
  that ADR-0442 §14's rows and ADR-0448 §5's do not name; and lane PI-b3, the reads by stamps
  (ADR-0449 §2:5), for what it does that ADR-0449 §9's rows do not name and for how a request's and
  a task's write is checked once a work's sight carries a `covers` bound. Each point holds until the
  moment it names. It states its status and scope (§1); a story's notes and summaries (§2); the
  owner's acts on a record the owner's sight does not hold (§3); a request or a task its writer's
  sight would not see (§4); a work whose facts were not recorded (§5); what a held story names of a
  record its sight does not hold (§6); an entity requester and spawning (§7); a converted join, a
  work that starts from a conversion, and a fault on a default chat's own message (§8); the rows
  (§9); earlier decisions (§10); what it leaves (§11); and whose each point is (§12).
- Authorization: the coordinator's rulings of 2026-12-11, given to the lane that wrote this
  decision, which the coordinator assigned 0452, on two independent reviews of PI-a's draft and a
  pre-review of PI-b1's (draft PR #4143), and given anew twice the same day, after this lane stopped
  on its first draft and after a pre-review of its second (§12). The work is owner-directed and
  under no milestone (the owner, 2026-12-06: "do the one build, no milestone needed"). No other
  owner sentence is quoted, and none was asked: **every rule below is the coordinator's ruling, and
  every wording this decision's own** (§12).
- **Contract-surface decision; a decision only.** It changes no Protocol member's signature, type,
  field, store, stored shape, wire frame or code. It fixes part of one Protocol member's documented
  meaning, `StoryStore.bound`'s, in what §2 and §6:1 say a bound story store gives back and refuses,
  which PI-a documents with its conformance suite and canonical fake (§1:4), so it takes the
  architecture review. It adds no rule to what ADR-0442 §3 has PI-a build beyond stating, in §2,
  the reading of merged clauses PI-a builds a story's notes and summaries by, and adds one reading of
  a write's check for PI-b3 (§4:3).
- **Partially supersedes**: ADR-0004 (§6's view, export and delete limbs, for §3's records);
  ADR-0369 (§10:6, for what a held story names of a record its sight does not hold, and for what
  §4:6's write checks answer);
  ADR-0293 (§2:3, for a conversation keeping a message the owner's sight does not hold); ADR-0383
  (§8:3, for what a held story names of a record its sight does not hold); ADR-0388 (§5:1, in *and
  it sees nothing else*, until a decision provides otherwise; §6:2, in *the writer's sight*, for a
  request and a task); ADR-0420 (§6:6, from PI-b3, while §6:1 here holds and for what §4:6's write
  checks answer); and ADR-0449 (§8:1, in
  *is not shown*) (§10). Each but ADR-0388 §5:1's holds for the length of the build. It **amends**
  the unmarked text of ADR-0420 (§6's note and a Consequence on what a default chat reads),
  ADR-0442 (§2's note, §14's note on ADR-0420 §6:6, two of its Consequences), ADR-0448 (§4's note
  on spawning) and ADR-0449 (rows U1 and U3, §11's note on ADR-0442, two of its Consequences)
  (§10). It amends nothing else.
- Partially superseded: 2026-12-11 by [ADR-0454](0454-for-the-length-of-the-build-a-profiles-parts-are-read-through-the-sight-as-it-stands-and-tested-at-the-start-and-a-write-over-a-part-the-sight-does-not-hold-replaces-it.md) — for the length of the build alone, and for a profile field alone. §3:1, in *changes nothing*: where an owner's act names a field whose part (ADR-0419 §2:1) the owner's sight does not hold, it is decided as for a field holding no value: setting a value is written, its change logged with no old value at the score the act's write carries, and the field's value and part are replaced, the changes that wrote the hidden value staying in the log under their own stamps; clearing it answers as for a field holding no value and changes nothing (ADR-0454 §5:1 to §5:3). §3:1's *answers as for a record never written* stands, and so does every other act §3 lists. ADR-0454 §5:4 also adds such a part, which the owner can neither view, export nor clear, to what §3:3's ruling before any deploy reaches; §3's lists are not exhaustive, so no sentence of them changes. This replacement takes effect on ratification of ADR-0454. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Amended: 2026-12-11 by [ADR-0453](0453-for-the-length-of-the-build-how-tools-showns-swap-is-read-and-what-it-changes-that-adr-0445s-rows-do-not-list.md) — §7's note, where it says *The engine offers spawn only to a person's work* and *so an entity requester's work is offered no spawn*: from tools shown's swap, its PT-b, every work is offered spawn with every declaration (ADR-0445 §10:4), and a work that is no person's, an entity requester's among them, has its spawn refused as not here before anything is written (`Engine._scheduling`, `PhasePath._not_here`), so no production task carries an entity requester, as the note concludes, and its amendment of ADR-0448 §4's note stays true (ADR-0453 §11). The amended text was unmarked and supplied no obligation (ADR-0089 §3:1), so no decision here changes: an amendment under ADR-0070 §1 (ADR-0082 §1). It takes effect on ratification of ADR-0453. The ratified body below is preserved.
- Partially superseded: 2026-12-11 by [ADR-0455](0455-for-the-length-of-the-build-the-reads-by-stamps-swap-is-cut-in-three-and-reads-what-adr-0449-leaves-open.md) — for the length of the build alone. §8:1, in *it is shown records whose privacy covers that value*, for a work a join narrows: the person block is not assembled again at the join, and the channel window, the episode window's ids and recall's searches made before it through the wider bound are not made again, so a slot's memory, a suggestion, a window's record or a record recall would have found, of the owner alone, is not shown on their account; every look-up, a story's view, a later run of recall, planning's re-read of the profile and pins and each fetch by id are made through the sight made at the join and show such records, a pin the block left out reaching planning as ADR-0360 §4's news (ADR-0455 §5:3). A work whose starting privacy is such a conversion, an approve's work and a task's firing, is unchanged. It ends with the conversions, as §8:2 ends §8:1 (ADR-0455 §5:4). This replacement takes effect on ratification of ADR-0455. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Amended: 2026-12-11 by [ADR-0455](0455-for-the-length-of-the-build-the-reads-by-stamps-swap-is-cut-in-three-and-reads-what-adr-0449-leaves-open.md) — unmarked text a fact makes false, for the length of the build. §8's note *No change against `main`*, *from PI-b3 is shown in each route above and in §8:4's case as on `main`*, and §9's last two rows' *No change against `main`* do not hold, for a work a converted join narrows, of the person block's slot's memories and suggestions, the two windows and recall's searches made before the join (ADR-0455 §5:3, row X7). No marked clause changes by this note: an amendment under ADR-0070 §1, recorded in this note alone (ADR-0082 §1, §2). It takes effect on ratification of ADR-0455.
- Partially superseded: 2026-12-12 by [ADR-0456](0456-for-the-length-of-the-build-what-the-sight-by-stamps-lets-a-work-write-a-storys-notes-in-an-export-and-a-memorys-supports.md) — until the last lane. §2:1, in *also sees that record's own score by its stamps*, for `export_domain`'s one-domain bound alone: a store bound to `export_domain`'s sight tests a held story's note, its first note, a summary version and the summary it wrote against that bound by their story's derived home, and against the owner's `person` bound by their own stamps, so each is exported with its story and none is left out of both domains' exports (ADR-0456 §2:1). Every other sight holds them as §2:1 has it, and §2:2 to §2:5 stand. This replacement takes effect on ratification of ADR-0456. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-12 by [ADR-0457](0457-for-the-length-of-the-build-how-the-swap-is-read-the-counts-the-writing-sight-of-an-unminted-work-a-tasks-zone-the-links-stage-and-the-rows-it-owes.md) — for the length of the build alone, in two phrases. §4:3, in *a sight of those bounds and its activation*, for a live work whose activation's identifier was not minted: such a work's write checks, for a request and for a task, are read through a plan store bound to the writing sight ADR-0455 §3:3 makes for it, `Sight.of_unminted_work` handed no privacy, whose reader is the producer's and which names no activation, and answer as they answered through the sight `main` gave that work; no work is unminted in production composition (ADR-0457 §4:1). And from PI-b3b, for every work, §4:3 in *its replace and its wait*: a spawn's replace and its wait are read through the work's sight, its `covers` bound among its bounds, so where the task it replaces or a task it waits on is one that sight does not hold the whole spawn is refused before anything is written, in the words a task never written gets (`UNKNOWN_TASK` for the replace, `INVALID_WAIT` for the wait), with nothing of that task in the answer, the read-back or a refusal's reason (ADR-0457 §4:2). Read through the writing sight, the answer would carry such a task's places, parent, state or spawner, a trace that would set aside ADR-0369 §10:6 in *nothing marks, counts or names it*, which ADR-0369's Authorization ties to an owner's sentence: “On nothing resting on a model: ‘I thought the idea is that it doesnt tell because its filtered out of the context, not because we rely on it?’ (§10:6, §10:8)”; so §4:6's acceptance is not extended, and ADR-0420 §6:6 and ADR-0369 §10:6 stay whole (ADR-0457 §10). The write itself, the equal request already waiting, the chain and pending limits, and a replacement's wait on what the replaced task still waits on stay on the writing sight as §4:3 and §4:6 have them. Every other limb of §4:3 stands. This replacement takes effect on ratification of ADR-0457. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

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
`cfabeed04`. Neither branch is merged, and nothing below says that either is. *Read* means read in
the code; *evaluated* means run by this lane on `main`'s `core` functions; *not driven* means no run
through the engine or the composition root establishes it.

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
nothing, so the owner cannot view, export or delete such a record or delete a conversation keeping
one, which must be ruled before any deploy; that a request or a task its writer's sight would not
see is refused, and that from PI-b3 that check is read without the `covers` bound; that a work whose
facts were not recorded sees what anyone may see; that a held story names and counts records its
sight does not hold through its member entries, its lineage and its log lines, which must end
before any deploy; and that ADR-0448 §4 describes an entity requester's spawn the engine does not
offer. We will also record that from PI-b3 a work whose starting privacy or a join's privacy is one
of the build's conversions reads by that narrower value, and add cases to the test ADR-0449 §8:4
names.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §8 hold from this decision's merge, each until the moment it names, describe
> what the hub does from the change each names, and decide nothing about the finished design; each
> holds at the latest until the last lane, save §2:1 to §2:3's holding by a record's own stamps and
> §5, which are ADR-0420 §6:7's own, and §2:4 and §2:5, which are ADR-0383 §7:5's and §8:2's, each
> of which holds until a decision provides otherwise, and §3 and §6, which must be ruled or ended
> before any deploy.

> **Normative.** This decision adds no bound, exception or widening to the sight ADR-0420 §6:7 to
> §6:10, ADR-0442 §8 and §9 and ADR-0449 §4:1 give PI-a and PI-b3; §4:3 reads which of its bounds
> two write checks are read against, and changes none of them.

> **Normative.** PI-a documents §2:1 to §2:5 and §6:1 in `StoryStore.bound`'s documented meaning,
> with its conformance suite and its canonical fake, in the one triad change ADR-0442 §10:1 names, and
> changes no member's signature; this decision, beside ADR-0442 §10:3, is the merged record golden
> rule 5 and ADR-0015 §5 ask for before it does.

### 2. A story's notes and summaries

> **Normative.** From PI-a, a bound story store gives back a note, the first note among them, and a
> summary version, with the summary it wrote, only where its sight holds the story and also sees
> that record's own score by its stamps, read with no maker; a story's current summary is the
> newest version its sight holds, and its pending notes are those it holds.

> **Normative.** From PI-a, every read of a bound story store answers a note or a version it does
> not hold as one never written, applied before any page is cut, so it leaves no gap, no count and
> no cursor.

> **Normative.** From PI-a, a bound story store refuses a summary's write that takes in a note it
> does not hold, as a write to a record it does not hold.

> **Normative.** From PI-a, a split or a move that names a note a bound story store does not hold
> answers as for a note never written, and a merge whose absorbed story carries such a note is
> refused as a write to a story the store does not hold (ADR-0383 §7:5, §8:2).

> **Normative.** From PI-a, a flag's decision and a summary's draft that name a version a bound
> story store does not hold answer as for a version never written (ADR-0383 §8:2).

**Why it follows.** A note and a summary version each carry one score of their own (ADR-0417 §6's
`StoryNote, StoryFirstNote` and `StorySummaryVersion, StorySummaryDraft` rows), and a note's write
leaves its story's header as it is (ADR-0433 §2:3), so a story can carry a note narrower than
itself. ADR-0442 §9:5 holds only "A story's log lines and member entries" with their story, and
ADR-0420 §11:2 counts a `StoryNote` among the types of "stored record that is a CUB of its own".
Under ADR-0420 §6:7 and ADR-0442 §10:1 each is then seen by its own stamps; a note of a story the
sight does not hold cannot be named at all, the story being answered as never written (ADR-0383
§8:2). No store records a note or a version as made by an activation (ADR-0383 §7:4: "that
activation's episode, its effects, and the approval requests it asked"), so no maker applies.
ADR-0383 §7:5 refuses "a write that changes a record the bound store does not give back", and §8:2
has "a look-up, fetch or write that names a record its reader does not see" give "exactly what
naming a record never written gives".

**What PI-a's head builds** (*read*, at `d647d9971`; store and fake alike):

- **Every read.** Commit `7b2578768`, which no later commit on the branch touches in the story
  store, filters `notes`, `summary_versions`, `current_summary`, `summary_at` and `export` by
  `_note_seen` and `_version_seen`, each the sight's predicate over the record's own score with no
  maker, in the SQL before any `LIMIT`; `write_summary` refuses `not_held` for a note it takes in
  that is not held; `StoryStore.bound`'s documented meaning says so. That is §2:1 to §2:3.
- **The writes that carry a story's notes.** A split or a move picks the notes it names by
  `_named_notes`, which reads only whether the story holds them, so a named note the sight does not
  hold is moved to the other story, made pending there and logged `note_moved_out` and
  `note_moved_in`; a merge carries every note of the absorbed story by `_carry_notes`, which
  rewrites each note's story and pending position. Neither reads `_note_seen`.
- **The checks that read versions.** `_flag_refusal` reads a flag's version with no `_version_seen`,
  so a flag in a version the sight does not hold is decided, or answers `already_decided`, where one
  never written answers `unknown_flag`; `_draft_refusal` accepts a `read_pages` entry naming a
  version the sight does not hold, where one never written is refused. `summary_moved_on`, which
  reads the newest version over every version, is a revision check ADR-0383 §7:11 lets a write make
  over every record; `_written_from` takes in the newest version's score held or not, which only
  narrows what the new version may be seen by.

So PI-a's head builds §2:1 to §2:3 and does not yet build §2:4 and §2:5: a split's or a move's
named note is a write that changes a record the store does not give back, plainly ADR-0383 §7:5's,
and naming it is §8:2's; a merge rewrites each carried note's story and pending position, a change
to that note; and a flag's decision and a draft name a version, which §8:2 reaches. §2:4 is the
same reading of ADR-0383 §7:5 under which PI-a refuses the owner's delete of a conversation that
keeps a message its sight does not hold (`_stamp_deleted_sync`, §3:2). The production routes are narrow: a model names a note only by a label the work was
shown, so planning cannot name one it does not hold; the owner's `move_story_members` names notes
by identifier, and a merge is reached wherever a story is absorbed that carries a note narrower
than the merging sight. No note is shown to anyone by these paths: each keeps its own score.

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

**When it ends.** That a note and a version are held by their own stamps is ADR-0420 §6:7's, and
§2:4 and §2:5 are ADR-0383 §7:5's and §8:2's; none ends with the build, each holding until a
decision provides otherwise (§1:2). What ends, with ADR-0442 §9 and at the latest the last lane
(ADR-0442 §13), is the further condition that the story holding them is held.

### 3. The owner's acts on a record the owner's sight does not hold

> **Normative.** From PI-a, an owner's act on a record the owner's sight does not hold answers as for
> a record never written and changes nothing (ADR-0385 §5:3; ADR-0383 §7:5, §8:2), where `main`
> did its work.

> **Normative.** From PI-a, the owner's delete of a conversation that keeps a message, or a deleted
> message's marker, that the owner's sight does not hold deletes nothing of that conversation and
> answers `False`; and the owner's forgetting of a conversation forgets the episodes on its place
> that sight holds and leaves the others.

> **Normative.** §3:1 and §3:2 hold for the length of the build, end with a decision that provides
> what an owner's act may do to a record the owner's sight does not hold, and must be ruled, by the
> owner's word or by a decision, before any deploy.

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
| `pin_memory`, of a memory record | Refused `not_current`: the person block's pin reads the memory live and pins only a current one | Pinned | Read: `PersonBlocks.pin` |
| `forget_notification`; `dismiss_notification` | As for a notification never written | Destroyed; dismissed | Read: `Engine._forget`. No route to a notification the owner's sight does not hold is known: an admission is refused unless the admitting sight sees its score |
| `delete_message` | `False` | Deleted | Read: `_delete_message_sync` on PI-a's branch |
| `delete_conversation`, of a conversation keeping such a message or marker | `False`; nothing of the conversation deleted, what the owner can see included | Deleted whole | Read: `_stamp_deleted_sync` and `_keeps_unheld` on PI-a's branch; evaluated by the stores review of PI-a, whose probe is not kept |
| `forget_conversation` | Such episodes on the place left | Forgotten | Read: `Engine._forgetting_conversation` |
| `unpin_memory`; `remove_style_mark`; `accept_person_suggestion`, `dismiss_person_suggestion` | Refused `unknown_record` | Done | Read: the person-model store's `_remove_sync` and `_pending` on PI-a's branch. A style mark or a suggestion has no production writer (ADR-0448 §4), so the last three are not reached in production today |
| An owner's act on a story: `link_story`, `unlink_story`, `merge_stories`, `split_story`, `move_story_members`, `add_story_note` | Refused as for a story never written | Done | Read: each binds the story store to the owner's sight and leaves an unheld story to the store's own refusal |
| `create_story` or `link_story` naming an episode that sight does not hold | Refused `unknown_activation` | Created; linked | Read: `unknown_activation` in `orchestration/stories.py`, through the memory store bound to the owner's sight |
| `stop_activation`, of an activation that has ended whose episode that sight does not hold | `no_such_activation` | `already_ended` | Read: `Engine._stop`. A running activation is stopped whatever the sight sees, as on `main` |

**No act was dropped.** Each answers otherwise than `main` only on a record the condition names,
which `main`'s sight held. `unlink_story`, `split_story` and `move_story_members` may still move an
episode member the owner's sight does not hold, its member entry being held with its story (§6);
that changes no record of the episode and answers as `main` does. `tap_approval` and the approvals
panel are not in the list: every work that asks is a person's work (`PhasePath._asker`), and from
PI-a a request is written only where that work's bounds by requester and by sender see it (§4),
which hold the owner's `person` bound, so no written request is one the owner's sight does not
hold.

**What still removes such a record** (*read*, on `main`): `Engine.purge_expired` sweeps the memory
store and the notification store unbound, so an episode, whose `expires_at` capture stamps from the
retention horizon, a memory record with a deadline and a notification with a retention leave at
their deadline whatever their privacy. Nothing sweeps a conversation's messages, and the retention
reclaim never drops a conversation that holds one (ADR-0293 §5:4; `_drop_if_eligible_sync`), so a
conversation keeping such a message, and that message, stay; a story, a note, a pin and a
person-model record have no sweep either. Deleting the owner's data whole destroys the data
directory (ADR-0126). Nothing in the build ends §3:1's outcome.

**ADR-0004 §6 takes a record.** ADR-0004 §6 says: "The user can **view, export, and delete** their
data." For a record §3:1 names, from PI-a the owner can do none of the three: the owner's sight does
not show it, `export_domain` exports it by neither domain (ADR-0448 §3's note), and no delete reaches
it. A reader holding ADR-0004 alone would build a view, an export and a delete that reach it, so §10
records §6's view, export and delete limbs superseded in part, each only as it reaches a record
§3:1 names, as ADR-0268 and ADR-0314 recorded its view and export limbs and ADR-0124 its delete
clause, each for what it reached. §3:3 has the outcome ruled before any deploy, so ADR-0004 §6 is
not shipped false.

**ADR-0293 §2:3 takes a record.** ADR-0293 §2:3 reads: "Deleting a conversation is an act in the
medium that deletes the conversation and its transcript, and forgets nothing." The owner's sight
holds every conversation (ADR-0442 §9:2), so a conversation keeping a message that sight does not
hold is one the owner's delete names and sees, and §3:2 deletes nothing of it. ADR-0385 §5:3 answers
`False` only where "the item named is one the owner's sight does not see", which this conversation
is not; it is ADR-0383 §7:5 that refuses the delete, as a write that changes a record the bound
store does not give back. §10 records §2:3 superseded in part for the length of the build, yielding
to ADR-0383 §7:5 in that case. ADR-0293 §2:5, "Forgetting a conversation reaches the episodes on its
place whether or not the conversation still stands", speaks of whether the conversation stands, and
reaches the episodes the forgetting store holds, as ADR-0385 §5:4 already read it for another home's
episodes; it takes no record.

**ADR-0426.** ADR-0426 §4:7 reads: "A record nobody may see any more, every person who may see it
having removed themselves as a viewer, stays stored and is shown to no activation and no person and
held in no export: ADR-0422 §9:6 goes as a rule about holders." It speaks of a record its viewers
left; a record of privacy no one is like it in what becomes of it, and a record of row A4's kind,
which an entity may see, is not. ADR-0426 §4:10's "so `AssistantEngine.forget` and every built act
that erases a record stay as built" stays true: no act's code changes, only the sight ADR-0420 §6:9
gives it.

### 4. A request or a task its writer's sight would not see

> **Normative.** From PI-a, a work's new approval request or new task whose score that work's bounds
> by requester and by sender, as they stand at the write, do not see by its stamps, read with no
> maker, is not written, and the call is answered as where it is not offered (ADR-0388 §6:2), where
> `main` wrote it.

> **Normative.** §4:1 is accepted for the length of the build: it only narrows what a work may
> write, and, where the call would have asked, turns an ask into a call not offered and never a
> refusal into an ask.

> **Normative.** From PI-b3 for the length of the build, the write ADR-0388 §6:2 gates for a request
> and for a task, and the figures its store checks it against, whether an equal request is already
> waiting and a task's chain and pending limits, its replace and its wait, are read against the
> writing work's bounds by requester and by sender alone, through a plan store bound to a sight of
> those bounds and its activation, and never against its `covers` bound, as ADR-0442 §9:1 reads a
> record with no stamp.

> **Normative.** §4:3 ends when the build no longer scores a request and a task at a people set
> that names no entity (ADR-0449 §8's first source, ADR-0438 §3:4 for the plan store), and at the
> latest at the last lane.

> **Normative.** PI-b3 pins §4:3 by a test on a fixture whose common providers' group has a member
> and whose line's carrier is linked, in which a default-chat work asks for approval and spawns a
> task and both are written, and which pins what the check answers there when an equal request
> already waits.

> **Normative.** From PI-b3 for the length of the build, ending as §4:4 ends §4:3, what §4:3's checks
> answer a person's work, whose requester is the owner, may reflect a request or a task its `covers`
> bound leaves out: the answer that an equal request already waits for its answer, with the time it
> has waited since and that it is on the approvals panel, and a spawn's refusal because it would take
> the person's pending scheduled tasks past the pending limit, or the chain of steps past the chain
> limit.

**Why it follows, from PI-a.** ADR-0388 §6:2 has a write that a store checks against "whether an
equal record is already waiting", or against a chain or pending limit, "made only where the
writer's sight, as it stands at the write, ... sees the home the record lands in". From PI-a a bound
plan store holds a task and a request by their stamps, in place of the domain of the person each is
for (ADR-0442 §10:1, §14's note on tasks and requests), so §6:2 is read with stamps: the writer's
sight sees the record it writes. `ApprovalCalls._writing` tests `sight.sees(request.score)` and
`TaskManager._spawned` the task's score once made, before an id is minted (*read*, on PI-a's
branch). PI-a's sight has no `covers` bound, so its whole sight is its bounds by requester and by
sender. The guard reads with no maker because §6:2's test is whether the writer's sight sees where
the record lands, which ADR-0383 §7:4's holding of what an activation made does not answer; and
since only a person's work asks (`PhasePath._asker`: "only a person's work asks for a yes") and
spawns (`Engine._scheduling`), what it keeps is that the approvals panel, read by the owner's
sight, never holds a request the owner cannot see or tap.

**The condition from PI-a, and the routes known today; this list is not exhaustive.** A request or a
task takes in the activation's score (ADR-0438 §3:1), so the condition is a person's work whose
activation's score leaves the owner out of its privacy:

| Route | How established | Ends |
| --- | --- | --- |
| ADR-0448 §3:1's fault: privacy no one after a block whose reading is missing | Read; the privacy *evaluated* | As ADR-0448 §3:5 ends §3:1 for that block's source |
| The owner's forward on the line where the place's starting viewers leave the owner out, by ADR-0448 §3:3's fault or by the owner's own command (`set_starting_viewers` asks only that they cover the audience with its carrier): the forwarded words are stamped Unknown at those viewers (ADR-0450 §2's third route), the work stays the owner's (`persons_work`), and its writes take that stamp in | Read; not driven | No merged clause ends it: the stamp is the input's own, not a conversion |

So §4:1 is not reached on a fault alone: the owner's own command reaches it, and no merged clause
ends that route. On `main` the guard read the domain of the person each record is for, which the
owner's work saw, and both were written.

**Why §4:3, from PI-b3.** From PI-b3 a work's sight carries a `covers` bound made from its starting
privacy met with each join's (ADR-0449 §4:1), which in a default chat with providers names the owner
and the providers, while the build scores a request and a task at the work's mark, a people set
that names no entity (ADR-0449 §8's first source): *evaluated*, such a write's privacy is the owner
alone, which does not cover the bound. Read against the whole sight, §6:2's check would refuse every
request and every task in such a chat, and §8's routes that need one written would not exist. §4:3
reads the check as ADR-0442 §9:1 reads a record with no stamp, against the bounds by requester and by
sender alone. ADR-0449 §4, §5 and §7 make the bound and say what reads put in front of a model; none
speaks of a write's check, and ADR-0420 §6:3 bounds a read that puts a record in front of a model,
which a write's check is not. ADR-0388 §6:2 says "the writer's sight", so §10 records it superseded
in that phrase for a request and a task; §6:1, that such a figure is "a figure of the records the
bound store holds", holds of the store §4:3 binds.

**It lets no work learn of a waiting record in a way `main` does not.** Only a person's work asks or
spawns, and its bounds by requester and by sender are a `person` bound for the owner, which sees
every request and task whose privacy is anyone or names the owner: with one person admitted, every
one written (§3's note). `main`'s guard and store read the owner's domain, which held the same
records. So the figures, and an answer that an equal request already waits, are those `main` gives
(*verified* on `main`: `ApprovalCalls.run` and `TaskManager`'s refusal texts, read).
Under §4:3 a default-chat work's task is written and, its privacy being the owner alone, not listed
back to it, as ADR-0449's row U2 says.

**Why §4:6, and what the build's end does not settle.** ADR-0420 §6:6 asks for "no count, no label and
no name of a record left out", and ADR-0369 §10:6 that nothing "marks, counts or names" a withheld
record. From PI-b3, a default-chat work with providers asking for a call an equal request already
waits on, where that request's privacy does not cover the work's `covers` bound, is told that it
waits and since when (`"not asked again: the same request already waits for its answer"` with its
time, in `ApprovalCalls.run`); and a spawn refused by the pending or the chain limit counts tasks
that bound leaves out (`TaskManager`'s refusal texts). Each is a trace of a record left out, though
`main` tells the same work the same. Answering as though no equal request waits would write the
duplicate ADR-0388 §6:2 exists to prevent. So §4:6 records the answers, and §10 records ADR-0420
§6:6 and ADR-0369 §10:6 superseded in part for exactly them, ending as §4:4 ends §4:3. Once the build
no longer scores a request and a task at a people set that names no entity, a request asked in the
same default chat covers the bound and its answer tells nothing §6:6 forbids; but an equal request
rightly narrower, asked in a sensitive chat, would still be one the bound leaves out. What ADR-0388
§6:2's checks answer then, told at the price of a trace or not told at the price of a duplicate, is
left to a decision before the last lane is briefed (§11); this decision does not choose.

**ADR-0448 §3:1 stays true.** Its "every record the work writes afterwards carries privacy no one
and is seen by no sight but the writing activation's own" speaks of what the work writes; under
§4:1 the work writes no request and no task, and every record it does write is as §3:1 says.
ADR-0388 §6's note that "§6:2 refuses no write code makes today" is a snapshot of `main` at
`5e2e824bd`, true of that tree.

### 5. A work whose facts were not recorded

> **Normative.** From PI-a, a work whose facts were not recorded (ADR-0368 §2:4) has a work's sight
> of one `anyone` bound and its activation, so it sees its own records and every record whose
> privacy is anyone, and holds a `Conversation` through a message of it whose privacy is anyone
> (ADR-0442 §9:2).

> **Normative.** §5:1 is accepted, and holds until a decision provides otherwise: the sight, remade
> once the work's facts are recorded, is the meet of the two (ADR-0388 §5:2), so it keeps the
> `anyone` bound and never widens, and a record whose privacy is anyone is within every ceiling
> (ADR-0420 §6:1).

**As built on PI-a's branch** (*read*): `ActivationState._see` passes no requesters where the facts
are `None`, and `Sight.of_work` given none makes `(SightBound.anyone(),)` with the activation and
reads no sender (ADR-0388 §5:3); `had.meet(made)` keeps every bound it had. It is reached only by
`record_started`'s defect path, logged `work_facts_unrecorded` and `work_sight_degraded`.

**Against `main`.** On `main` an `anyone` bound saw no home, and saw by score a `TranscriptMessage`
whose score is anyone (`SightBound.sees_score`; `Sight.sees_by_score` true for every reader but the
owner's act), as ADR-0442 §14's row A1's `main` column has it. So `main`'s sight of such a work held
its own records and the transcript messages scored anyone; from PI-a it holds every record whose
privacy is anyone.

**Why ADR-0388 §5:1 takes a record.** ADR-0388 §5:1 has such a work's sight "an anyone bound alone,
and its activation", and ends "and it sees nothing else". ADR-0420 §6:7 has an `anyone` bound see
"one whose privacy is anyone", so from PI-a the limb *and it sees nothing else* is false for every
record of anyone; it was already false on `main` for a transcript message scored anyone, with no
record. ADR-0414's record on ADR-0388 retires what §2:3, §2:5, §3:2 and §7:1 rule by a home, not
§5:1. ADR-0442 §8:2 says the same of a producer's sight, an `anyone` bound alone where it records no
requesters, and not of a work's; its §8's note read ADR-0383 §6:7's "sees nothing" so, with no
record. A reader holding ADR-0388 alone would build a sight that sees nothing but its own (ADR-0082
§1), so §10 records §5:1 superseded in that limb. The cause is ADR-0420 §6:7, the finished design's
own rule for an `anyone` bound, and not a value of the build, so the record holds until a decision
provides otherwise, not for the length of the build alone. A record whose privacy is anyone is one
anyone may see, so nothing is shown to anyone its stamps exclude.

### 6. What a held story names of a record its sight does not hold

> **Normative.** From PI-a, a bound story store gives a story it holds whole in what it holds with
> that story, so its member entries (a view's member rows and member count, and its current
> summary's pending episodes), its log lines (ADR-0442 §9:5) and its header's `merged_into` may name
> or count an episode, a note or a story the same sight does not hold, and the owner's story view
> marks such an episode forgotten.

> **Normative.** No text of such a record is given by such a name, each episode being read through
> the memory store bound to the same sight, and a story's count of changes a model is shown counts
> only the pending episodes that store gives back.

> **Normative.** §6:1 is accepted for the length of the build, as the fields §6's table names; it
> ends when #4145 is closed by a change or a decision ends it, and must have ended before any
> deploy.

> **Normative.** Where #4145 is not fixed when PI-b3 is briefed, PI-b3's brief carries that PI-b3
> builds ADR-0420 §6:6 for every read save what §6:1 names, a held story's member entries, its log
> lines and its `merged_into` and the label planning mints from it, which stay as §6:1 has them, and
> that PI-b3's pull request names that exception.

**Why it happens.** A story's privacy is its creating write's, met with each later write that
narrows it (ADR-0433 §2:2), while an episode member's score takes in everything its work was shown
(ADR-0417 §4:13), so an episode linked into a story can be narrower than the story. A merge narrows
its target to the absorbed story's privacy and leaves the absorbed story's score as it was
(`_merge_writes`, `_narrow` on PI-a's branch), so an absorbed story can be held by a sight that does
not hold its target. A note is held by its own stamps (§2), while the log lines naming it are held
with their story. The store's merge refusal compares derived homes (`_merge_home_refusal`), and two
stories carrying the owner's stamp share a home whatever their privacies. On `main` the home rule
kept a story's members, lineage and lines in its home (ADR-0383 §4:7), so no sight held a story
without them. ADR-0442 §9:5 holds member entries and log lines with their story; it does not test
the record each names.

**What is given, field by field; this list is not exhaustive** (*read*, on PI-a's branch and
`main`, not driven through the production root):

| What | Given to the owner (over the wire, and printed by the inspection) | Shown to a model |
| --- | --- | --- |
| A member entry naming an episode the sight does not hold | `story()`'s `StoryMemberView`, from `resolved_view` in `orchestration/stories.py`: its position, its member's kind and identifier, its `linked_at` and its `actor`, with `forgotten` set, the episode being one the owner-bound memory store does not give back; the inspection prints "Activation `<id>`: forgotten" (`_member_line`) | Not rendered: a matter's standing builds its timeline over the episodes the bound memory store gives back (`_shown` in `orchestration/story_standing.py`) |
| A story's member count, those entries counted | `StoryView.member_count` | `StoryReads.members`, read in what a later pass is told left a matter, a member count that fell (`_Reread` in `orchestration/phase_path.py`); and a related story's count, "with N members" (`_member_count` in `orchestration/story_standing.py`, read in `orchestration/planning.py`) |
| The pending episodes' identifiers | Not given to the owner by this path | Not rendered: fetched through the bound memory store; the count of changes counts only those given back (`StoryReads._story`, PI-a's `a7ffcca87`) |
| `merged_into`, naming a target the sight does not hold | The story's header, in `story()` and the inspection | A label minted for the target, "- {label} was merged into {into}." (`_standing` in `orchestration/planning.py`); on a later pass "it was merged into" the target's label, or, where the mode decides and the work holds no label for it, "it was merged into another matter" |
| A log line's `member`, `other_story` or `note`, naming an episode, a story or a note the sight does not hold | `story_log()`, printed whole by the inspection (`_log_line`) | Read by the tidy-up's flag code (`read_log` in `orchestration/story_flags.py`); whether any of it reaches the tidy-up's model is not traced |

**Why ADR-0383 §8:3 takes a record.** ADR-0383 §8:3 holds "so no member, link, pin, mark, lineage,
reply or evidence a reader is shown names a withheld record, and no view marks one forgotten,
missing or withheld", and ADR-0414's record on it keeps that guarantee, holding "by leaving such a
name out (ADR-0414 §10:15)". §6:1 shows a reader member entries, lineage and log lines naming a
record withheld from it, and the owner's view marks a withheld episode forgotten, so both limbs are
false for them from PI-a. ADR-0442 §9:5, a later marked clause, holds the entries and lines with
their story and says nothing of §8:3, and its §14's note claims ADR-0420 §6:6 already holds because a
bound store "shows no name of it (ADR-0383 §8:2, §8:3)". §10 records §8:3's two limbs superseded in
part, for what §6:1 names, and amends that note. This lane checked §8:3's names against a story's
member entries, lineage and log lines alone, and no other name it lists (a link, a pin, a mark, a
reply, evidence); the record says so and claims nothing of them. PI-a's `StoryStore.bound`
docstring still rests the guarantee on "the refusals this store makes of a name across homes
(§4:7)", which under stamps no longer give it (§11).

**Why ADR-0369 §10:6 takes a record.** ADR-0369 §10:6 reads: "A record the filter withholds is
absent: nothing marks, counts or names it, and nothing is fetched in its place." No later decision
records it superseded, and ADR-0383 §8 is what it asks of a store, not its replacement. §6:1 marks,
counts and names a withheld record through what a held story gives with it, a model-visible member
count and merge-target label among them, so §10 records §10:6 superseded in part with the same scope
and ending as ADR-0383 §8:3's record: for what §6:1 names alone, for the length of the build, ending
before any deploy. Its last limb, that nothing is fetched in a withheld record's place, is not
touched.

**Why ADR-0420 §6:6 takes a record.** ADR-0420 §6:6, "no count, no label and no name of a record
left out", is built by PI-b3 (ADR-0449 §2:5), so §6:1 makes it false from PI-b3's merge if #4145 is
still open then. §10 records §6:6 superseded in part, for what §6:1 names, from PI-b3's merge for as
long as §6:1 holds, and §6:4 says what PI-b3's brief then carries.

**Why §6:1 must end before any deploy.** ADR-0414 §1:2 reads: "Nothing is built from this decision
until a build is agreed under the coordinator's planning, and nothing in it changes what the running
hub reads, shows, offers, allows, asks, sends or writes before that build is deployed." ADR-0414
§10:15 reads: "A reader is shown a CUB's names, a member, link, pin, mark, lineage, reply or
evidence, only where it sees the record named; a name of a record it does not see is left out, as
ADR-0383 §8:2 has a record never written, so no name a reader is shown names a record withheld from
it and no view marks one withheld (ADR-0383 §8:3)." So §10:15 binds the hub once the build is
deployed, and §6:1 makes it false; §6:3 has §6:1 end before then, and ADR-0414 takes no record, as
nothing is deployed before the last lane (ADR-0417 §9:5). Neither §6:1 nor its records make a record
visible to anyone its stamps exclude: names, fields of a member entry and a count are given, and no
record's text.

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

### 8. A converted join, a work that starts from a conversion, and a fault on a default chat's own message

> **Normative.** From PI-b3 for the length of the build, where a work's starting privacy, or the
> privacy of an input that joins it, is a score the build converted at a people set, which names no
> entity, its `covers` bound (ADR-0449 §4:1) is made from that narrower value, so within its ceiling
> and its bounds by sender it is shown records whose privacy covers that value, where its place's
> audience names providers the value leaves out; its present privacy, and so its way out, narrows
> with it.

> **Normative.** §8:1 is accepted: it ends with ADR-0449 §8's conversions, as ADR-0449 §8:1's
> outcome ends, and at the latest at the last lane, and ADR-0449 §8:2 applies to it as written.

> **Normative.** The test ADR-0449 §8:4 names also holds, for §8:1, one case per route of the table
> below whose work's ceiling holds a record of the owner alone and which production reaches, in
> which that work, on a fixture whose common providers' group has a member, is not shown a record
> whose privacy is the owner alone; a route found later adds a case, as ADR-0449 §8:5 has a source
> add a record, and §8:1 has ended when those cases pass.

> **Normative.** From PI-b3, a work whose own input a fault reading its place's settings fixed at
> viewers no one (ADR-0448 §3:3) starts at that input's privacy, its speaker alone (ADR-0417
> §4:3), and so, where that speaker is the owner, in a default chat with providers is shown records
> of the owner alone, as on `main`; it holds as ADR-0448 §3:3 holds, at the latest until the last
> lane.

**The case the pre-review of PI-b1 found.** ADR-0420 §7:2 makes the cut's privacy "the starting
privacy met with each join's", and ADR-0449 §4:1 makes the `covers` bound from it. A work that asks
for a yes commonly takes in its own approval's tap outcome as a joined input; the outcome's message
is scored at its request's mark (`said_score` of the tap's say and level at the label
`_admit_approval` hands it, the request's mark), and a mark is a people set with entities left out.
*Evaluated* on `main`'s `core`: in a default chat with one provider the owner's message has privacy
the owner and the provider; its people-set mark is the owner alone; the tap's message has privacy
the owner alone; the meet is the owner alone; and a record of the owner alone does not cover the
starting privacy but covers the meet. PI-b1's `ActivationState` meets each joined input's privacy so
in the cut's privacy (*read*, on PI-b1's branch). So after the owner's yes such a work is shown
records of the owner alone, a sensitive chat's and what an earlier default-chat work wrote among
them. Under §4:3 the request and the task such a work writes are written, so the routes below that
need one exist in production.

**The routes known today; this list is not exhaustive:**

| Route | The narrower value | Bounded by its ceiling too | How established |
| --- | --- | --- | --- |
| A work that takes in its own approval's tap outcome, asked in a default chat with providers | The owner alone, from the join | No: the owner's | The scores *evaluated*; the join read (the cut's privacy on PI-b1's branch); not driven |
| A work that takes in an older work's inputs by a take, one of them converted (`held_inputs` in `orchestration/matters.py` carries each with its own score) | That input's privacy, from the join | As the taking work's | Read; which takes production offers a default-chat work beyond its own approval's outcome is not traced |
| An approve's work of a request asked there | Its starting privacy, its request's privacy (ADR-0449 §3:1): the owner alone, the request being a §3 write at the mark taken with the activation's score | No: its tapper's | *Evaluated*: such a write's privacy is the owner alone; ADR-0449 §3's note found it equal to the trigger's |
| A task's firing, of a task spawned there | Its starting privacy, its instruction's score's (ADR-0420 §6:2), the same §3 write | No: its stored requesters', the owner | *Evaluated* as above; read |
| The asking work taking in its approval's outcome where the request carries no tap, scored adding no one and lowering nothing at the request's mark | The owner alone, from the join (*evaluated* by the pre-review of this decision: privacy the hub and the owner) | No | Not reached in production: an expiry makes no input (ADR-0403 §2:1; `_starts_work` in `orchestration/approval_sensor.py`; `approval_input` refuses one), and an answered request with no recorded tap is one no surface writes (ADR-0450 §3) |
| An informational event's work | Its start level converted, persons alone | Yes: Unknown's ceiling holds only what anyone may see (ADR-0420 §6:1) | *Evaluated*: an event at a label naming the owner has privacy the owner |
| A start level read past its deadline | No one (`Engine._arrived_labels`, ADR-0448 §3:3) | Yes, as above | *Evaluated* |

The last two are bounded by the ceiling: a covering bound narrower than anyone admits nothing an
`anyone` ceiling does not already hold back, so they take no case under §8:3; nor does the row not
reached in production.

**A fault on a default chat's own message (§8:4).** Where the place's settings cannot be read, the
owner's own message in a default chat with providers is fixed at viewers no one, and its stamp takes
its speaker among them (`speakers_under`, ADR-0417 §4:3), so its privacy is the owner alone
(ADR-0448 §3:3's note; *read*). That work's starting privacy, and its `covers` bound, is the owner
alone, and records of the owner alone are shown to it. It is neither a conversion nor a join, so it
is §8:4's own case, reached only on a fault, and ends as ADR-0448 §3:3 ends, not with the
conversions; it takes no case in §8:3's test. It touches ADR-0449 §8:1, whose supersession §10 records
for it too.

**No change against `main`.** `main`'s floor in a default chat is `derived_reach` of its inputs'
scores, entities left out (ADR-0442 §14's row B1's `main` column): *evaluated*, the owner alone. A
record of the owner alone is shown there on `main`, and from PI-b3 is shown in each route above and
in §8:4's case as on `main`. No record becomes visible to anyone its stamps exclude: each route's
work holds the owner among its requesters, or its ceiling bounds it, and its present privacy, which
its way out reads, narrows with the bound.

**Why ADR-0449 takes records.** ADR-0449 §8:1 has a record an earlier default-chat work wrote "not
shown" in a default chat with providers, and §8:1 and §8:4 here show it after a converted join or on
a fault on the work's own message, since the bound is the owner alone and that record's privacy is
the owner alone; §10 records §8:1 superseded in that phrase for such a work. Its Consequence, "a
default-chat work never reads the owner's sensitive-chat records, whatever converted block it saw",
its row U3's "Where it names the owner alone, a sensitive chat", its row U1's "Not shown" and its
Consequence on what a person would see are unmarked text §8:1 makes false, and §10 amends them. Row
U2 stays true under §4:3. ADR-0449 §8's list names the source already, "An approval's outcome ... at
its request's mark", and its note that "a join from the joined input" passes a narrowing on; what it
does not say is that a narrower bound shows more, which §8:1 says.

### 9. The rows

Each row is a case where PI-a or PI-b3 gives otherwise than `main`, or than a merged row says,
beyond ADR-0442 §14's, ADR-0448 §5's and ADR-0449 §9's rows, in production composition with one
person admitted. Marked with one of: *only narrows what is shown*; *only narrows what an act
reaches*; *only narrows what a work may write*; *something is now shown that was not*; *something is
now given that was not*; *no change against `main`*.

| Case | `main` | From | Mark | Reached | Rests on | Read or evaluated |
| --- | --- | --- | --- | --- | --- | --- |
| A held story's note, version or summary whose own score the sight does not see | Held with its story, by its home | PI-a: not given back by any read; the current summary is the newest held; a summary's write taking it in refused | Only narrows what is shown, beside rows A1 and A3 | Wherever a note is written narrower than its story (§2's paths) | §2; ADR-0420 §6:7; ADR-0442 §9:5 | Read |
| A split or move naming, or a merge carrying, a note the sight does not hold; a flag or draft naming a version it does not hold | Done | PI-a's head: done as on `main`; §2:4 and §2:5 have it answered as never written, or the merge refused | Only narrows what a write reaches, once built | A merge wherever an absorbed story carries a narrower note; the rest by identifier alone | §2:4, §2:5; ADR-0383 §7:5, §8:2 | Read |
| An owner's act on a record the owner's sight does not hold | Done | PI-a: answered as for a record never written; nothing changed | Only narrows what an act reaches; the owner cannot view, export or delete it | By §3's routes, a list not exhaustive | §3; ADR-0420 §6:9; ADR-0385 §5:3 | Read; the conversation's delete evaluated by the stores review |
| The owner's delete of a conversation keeping such a message | Deleted whole | PI-a: nothing deleted, `False` | Only narrows what an act reaches | As above | §3:2; ADR-0383 §7:5 | Read |
| A new request or task whose score its writer's bounds by requester and by sender do not see | Written | PI-a: not written; answered as not offered | Only narrows what a work may write | By §4's routes, a fault or the owner's own command | §4:1; ADR-0388 §6:2 | Read; the privacy evaluated |
| A request or task a default-chat work with providers writes, at the owner alone | Written | PI-b3: written, its check read without the `covers` bound | No change against `main` | Every such ask and spawn | §4:3 | The privacy evaluated; PI-b3's bound read from ADR-0449 §4:1 |
| What that check answers where an equal request waits, or a pending or chain limit refuses, over a record the `covers` bound leaves out | The same answer | PI-b3: the same answer, a trace of a record left out | No change against `main`; against ADR-0420 §6:6 and ADR-0369 §10:6, a trace | Wherever such a record exists | §4:6 | The answers read on `main` |
| A work whose facts were not recorded, and a record whose privacy is anyone | A transcript message scored anyone seen; nothing else of anyone | PI-a: every record of anyone seen | Something is now shown that was not, within every ceiling | `record_started`'s defect path alone | §5; ADR-0420 §6:7 | Read |
| A held story's member entries, log lines and `merged_into`, naming or counting a record the sight does not hold | Named only records of the story's home, which the sight held whole | PI-a: named and counted, the owner's view marking such an episode forgotten; no text | Something is now given that was not: names, fields and a count | Wherever an episode, a note or a merge target is narrower than the story holding it | §6; ADR-0442 §9:5 | Read |
| A work whose starting or join privacy is a conversion narrower than its place's audience, and a record of the owner alone | Shown: the floor is the owner alone | PI-b3: shown | No change against `main`; against ADR-0449's rows U1 and U3, shown where they say not | By §8's routes, a list not exhaustive | §8:1; ADR-0420 §7:2; ADR-0449 §4:1 | The scores evaluated on `core`; the join read |
| A default-chat work whose own message a fault fixed at no one, and a record of the owner alone | Shown: the floor is the owner alone | PI-b3: shown | No change against `main`; against ADR-0449 §8:1 | Only on a fault reading the place's settings | §8:4; ADR-0448 §3:3 | Read |

**Changes that move no outcome here:** a note whose own score the sight sees, in a story it holds
(§2); an owner's act on a record whose privacy is anyone or names the owner (§3); `tap_approval`
(§3's note); a request or a task an owner's work writes at a privacy naming the owner (§4); an
informational event's work and one whose start level was read late, under §8:1 (§8's note).

### 10. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0004, ADR-0293, ADR-0369, ADR-0383, ADR-0388, ADR-0420 and ADR-0449 and in a dated header note
> on each, and its amendments in dated header notes on ADR-0420, ADR-0442, ADR-0448 and ADR-0449,
> atomically with this ADR under ADR-0070 and ADR-0082, preserving their ratified bodies; the
> changes take effect on this ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0004 §6's view, export and delete limbs | **Partially superseded** for the length of the build, each only as it reaches a record the owner's sight does not hold, which §3:3 has ruled before any deploy | §3 |
| ADR-0293 §2:3 | **Partially superseded** for the length of the build: a conversation the owner's sight holds that keeps a message or marker it does not hold is not deleted, ADR-0383 §7:5 governing; ADR-0385 §5:3 covers only a conversation that sight does not see | §3:2 |
| ADR-0369 §10:6, in *nothing marks, counts or names it* | **Partially superseded** for the length of the build in two cases alone: what §6:1 names, with the same scope and ending as ADR-0383 §8:3's record; and from PI-b3 the answers §4:6 names, ending as §4:4 ends §4:3. Its last limb stands | §6, §4:6 |
| ADR-0383 §8:3, in *so no member, link, pin, mark, lineage, reply or evidence a reader is shown names a withheld record, and no view marks one forgotten, missing or withheld*, as ADR-0414's record keeps it | **Partially superseded** for the length of the build, for what §6:1 names alone: a held story's member entries, log lines and `merged_into` may name and count a record the reader's sight does not hold, and the owner's view marks such an episode forgotten; it must have ended before any deploy | §6 |
| ADR-0388 §5:1, in *and it sees nothing else* | **Partially superseded** until a decision provides otherwise: such a work's sight also sees every record whose privacy is anyone | §5 |
| ADR-0388 §6:2, in *the writer's sight*, for a request and a task | **Partially superseded** from PI-b3 for the length of the build: read as the writing work's bounds by requester and by sender alone, never its `covers` bound | §4:3 |
| ADR-0420 §6:6, in *no count, no label and no name of a record left out* | **Partially superseded** from PI-b3's merge in two cases alone: what §6:1 names, for as long as §6:1 holds, PI-b3's brief carrying the exception where #4145 is open (§6:4); and the answers §4:6 names, ending as §4:4 ends §4:3 | §6, §4:6 |
| ADR-0449 §8:1, in *is not shown* | **Partially superseded** for the length of the build, for a work from a join of an input the build converted at a people set, and for a work whose own message a fault fixed at no one: such a record is shown where §4:1's bound, made from the narrower value, finds it | §8 |
| ADR-0420 §6's note, *a default chat's activation reads nothing a sensitive chat wrote*, and its Consequence *a default chat reads nothing a sensitive chat wrote* | **Amended**: unmarked text §8:1 makes false for a work from a converted join, an approve's work and a task's firing, as `main`'s floor already does | §8 |
| ADR-0449's Consequences *A work's `covers` bound follows ... whatever converted block it saw* and *What a person would see ... a default chat that does not recall what default chats wrote*; row U1's *Not shown*; row U3's *Where it names the owner alone, a sensitive chat*; §11's note *ADR-0442 §2's note and its Consequences on what a default chat reads stay true under §4:1* | **Amended**: unmarked text §8:1 makes false | §8 |
| ADR-0442 §2's note *never in a default chat*; §14's note on ADR-0420 §6:6, §6:11 and §4:12, in *shows no name of it (ADR-0383 §8:2, §8:3)*; the Consequences *a default chat reads nothing a sensitive chat or the page wrote (B1)* and *Until PV, every page write ... is shown only in a sensitive chat at the owner alone or a work the ask made narrower* | **Amended**: unmarked text §6:1 and §8:1 make false | §6, §8 |
| ADR-0448 §4's note, *an entity requester's work may spawn a task on `spawn_task`'s starting default row* | **Amended**: unmarked text a fact of the code makes false | §7 |
| ADR-0442 §9:5; ADR-0417 §6's story rows; ADR-0433 §2:3; ADR-0420 §6:7, §11:2; ADR-0383 §7:4, §7:5, §7:11, §8:1, §8:2 | Applied: a note and a version held by their own stamps; §2:4 and §2:5 read from §7:5 and §8:2 | §2 |
| ADR-0442 §14's rows A1 to A4 | Read: row A1 completed for a note, its story held too; A2 to A4 hold | §2 |
| ADR-0420 §6:9; ADR-0385 §5:3; ADR-0383 §7:2, §7:5, §8:2; ADR-0442 §9:2 | Applied: what an owner's act reaches | §3 |
| ADR-0293 §2:5, §5:4; ADR-0385 §5:4; ADR-0426 §4:7, §4:10; ADR-0126 | Read: each stays true | §3 |
| ADR-0388 §6:1 | Applied: the figure of the store §4:3 binds | §4 |
| ADR-0448 §3:1, §3:5; ADR-0388 §6's note; ADR-0449's row U2 | Read: each stays true | §4 |
| ADR-0388 §5:2, §5:3; ADR-0442 §8:2 | Applied | §5 |
| ADR-0414 §10:15, §1:2 | Read: they bind the deployed hub, so §6:1 must end before any deploy (§6:3) | §6 |
| ADR-0448 §4:1 and §5's task row | Stand on their other limb | §7 |
| ADR-0420 §6:1, §6:2, §7:2; ADR-0449 §3:1, §4:1, §8:2, §8:4, §8:5; ADR-0448 §3:3; ADR-0403 §2:1 | Applied; §8:3 adds cases to §8:4's test, a stacked addition | §8 |

**Why these records, and no others.** ADR-0082 §1's test, clause by clause:

- A reader holding ADR-0004 alone would build a view, an export and a delete that reach a record the
  owner's sight does not hold, which §3 does not.
- One holding ADR-0293 alone would build a delete that deletes a conversation keeping such a
  message, which §3:2 refuses.
- One holding ADR-0383 or ADR-0369 alone would show no name or count of a withheld record and mark
  none forgotten, which §6:1 does.
- One holding ADR-0388 alone would build a degraded work's sight that sees nothing but its own, which
  §5:1 does not, and from PI-b3 would refuse every request and task in a default chat with providers,
  which §4:3 does not.
- One holding ADR-0420 or ADR-0369 alone would have PI-b3 build §6:6 for every read, a story's
  member entries, log lines and lineage among them, and have a write check tell no work of an equal
  request or a task its `covers` bound leaves out.
- One holding ADR-0449 alone would expect a default-chat work never to be shown what earlier
  default-chat works wrote at the owner alone, which §8:1 and §8:4 show.

Those are clauses each made false in a case, so each takes a partial supersession on its status line
and in a dated note (ADR-0082 §1). The other texts are unmarked and supply no obligation (ADR-0089
§3:1); they state as fact what §6:1, §7 and §8:1 make false, so they are amended under ADR-0070 §1
in dated notes, changing no decision, and no line takes a qualifier for them (ADR-0082 §1, §2).
§2:1 to §2:3, §3's other acts, §4:1 and §7's other limb make no clause false (their notes), and
§8:3 adds cases to the test ADR-0449 §8:4 names without making §8:4 false.

### 11. What this decision leaves to others

- **The finished design**: what an owner's act may do to a record the owner's sight does not hold
  (§3:3), and whether the owner's delete of a place of theirs removes the records in it that they
  cannot see; and whether a story's member entries, log lines and lineage are held by what each
  record they name lets a sight see (§6, #4145).
- **The coordinator**, as duties owed and not rules:
  - ruling #4145 before a second person is admitted, and, where it is not fixed when PI-b3 is
    briefed, carrying §6:4's exception in PI-b3's brief;
  - before the last lane is briefed: a decision on what ADR-0388 §6:2's checks answer where an
    equal waiting record is one the writer's `covers` bound leaves out, told at the price of a
    trace or not told at the price of a duplicate; this decision does not choose (§4's note);
  - before PI-a's Codex round: the orchestration test slice re-run whole on PI-a's head, its worker
    having re-run only three files after a revert;
  - before any deploy: the owner's word, or a decision, on whether the owner's delete of a place of
    theirs removes records in it they cannot see, and on §3's other acts (§3:3); #4145 fixed, or a
    decision that ends §6:1's outcome (§6:3); §8:3's cases passing through the real composition; the
    upgrade comparison CI runs (`just upgrade-check`; `_memory_seen_carry` in
    `scripts/upgrade_stores.py`), which judges what the base wrote by home and from PI-a reads it
    back by `export_domain`'s sight, passing on the deployed head; and a story's count of changes
    counting only the pending episodes the bound memory store gives back, and §2's notes withheld
    from a story view that `read_matter` shows a work with an unidentified sender, each driven
    through the production root, which the reviews of PI-a did not do.
- **PI-a's lane**, points and not rules: §2:4 and §2:5, which its head does not yet build
  (`_named_notes`, `_carry_notes`, `_flag_refusal`, `_draft_refusal`, store and fake); its
  `StoryStore.bound` docstring, which rests §8:3's guarantee on refusals across homes; and
  `TaskManager._spawned`'s docstring, "Read with no maker, unlike a request's guard", stale since
  its request guard reads with no maker too.
- **PI-a's and PI-b3's changes**: every name, test and docstring; whether PI-b3 pins §8:1 as it
  stands; and how PI-b3 makes the sight §4:3's store is bound to.
- **The owner**: nothing is asked of the owner here; §3:3's ruling before any deploy may be the
  owner's word or a decision.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 12. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling** of 2026-12-11:

- Given to this lane on the two reviews of PI-a and the pre-review of PI-b1: §2:1 to §2:3, as a
  reading of merged text; §3's outcome; §4:1's outcome; §5's outcome; §6's outcome, with #4145;
  §7's amendment; §8:1 to §8:3; and §11's duties.
- Given anew after this lane stopped on its first draft: §6's outcome ending before any deploy, with
  ADR-0383 §8:3 and ADR-0420 §6:6 superseded in part and PI-b3's brief carrying the exception;
  ADR-0449 §8:1 superseded in part, with the approve's work's and a task's firing's routes, each
  adding a case; ADR-0388 §5:1 superseded in part; §3's account of what still removes such a record
  and §4's routes, the owner's forward among them, as this lane found them; the fence widened to
  ADR-0420's header; and the duty to re-run PI-a's orchestration slice.
- Given anew after a pre-review of the second draft, and after this lane stopped on its §2:
  §2:4 and §2:5 as this lane read ADR-0383 §7:5 and §8:2, which PI-a's lane builds, with §2's
  account of what PI-a's head builds; §4:1 scoped to the bounds by requester and by sender, and §4:3
  to §4:5; ADR-0383 §8:3's second limb, and lineage and log lines, brought into §6; ADR-0293 §2:3
  and ADR-0004 §6 superseded in part, and §3 ruled before any deploy; ADR-0388 §5:1's record held
  until a decision; the take, the fault on a default chat's own message and the request with no
  tap, this last not reached in production and given no test case, brought into §8; §4's reason
  for reading with no maker; and §3's added acts.
- Given after the architecture review's round: §4:6, with ADR-0420 §6:6 and ADR-0369 §10:6
  superseded in part for its answers, and the decision §11 leaves on what those checks answer
  after the build; and ADR-0369 §10:6's record for §6:1 and §1:4, as this lane fixed them.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and in
each section's notes; the routes, acts and fields of §3, §4, §6 and §8 as found, each marked with
how it was established; the evaluations on `core`; §9's rows and their marks; and §10's account of
why each record is owed and in which form.

## Consequences

- PI-a's and PI-b3's reviewers read every outcome of their changes in merged text: ADR-0442 §14's
  rows, ADR-0445 §13's row 21, ADR-0448 §5's, ADR-0449 §9's and §9's here.
- **What a person would see**, were the build deployed between PI-a's merge and §3's ruling (it is
  not, ADR-0417 §9:5, and §3:3 has it ruled first): they cannot view, export or delete a record they
  cannot see, nor delete a conversation of theirs that holds a message they cannot see, and nothing
  in the build removes that conversation or that message; the memory and notification purges take
  an episode, a memory with a deadline and a notification with a retention at its deadline. Each
  such record reaches them by a fault, by a place their own command set without them, or by a story
  narrowed to no one.
- A work whose activation's score leaves the owner out, after a fault or a forward on a line place
  the owner set without the owner, cannot ask for a yes or set a task; no merged clause ends the
  forward's route. From PI-b3 a default-chat work with providers still asks and sets tasks.
- A degraded work with no recorded facts sees what anyone may see.
- A held story's member counts may count, and its member entries, log lines and lineage name,
  records the reader does not see, and the owner's story view calls such an episode forgotten; no
  record's text is given, and this must end before any deploy.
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
- **A note carried with its story read as no write to the note (for §2:4)**: a merge rewrites each
  carried note's story and pending position, and PI-a refuses the like delete of a conversation
  keeping a message it does not hold.
- **The owner's acts reading by an unbound store (for §3)**: an owner's act would destroy or widen a
  record the owner may not see, a rule beyond the rulings and the finished design's to decide (§11).
- **Deleting the parts of a conversation the owner's sight holds (for §3:2)**: it would leave a
  conversation the owner deleted standing with messages they cannot see, and changes what
  `delete_conversation` does, a rule beyond the rulings.
- **A request's guard read with its maker (for §4)**: ADR-0388 §6:2 asks whether the writer's sight
  sees where the record lands, which what an activation made does not answer, and the approvals
  panel could then hold a request the owner cannot see.
- **The guard read against the whole sight from PI-b3 (for §4:3)**: it refuses every request and task
  in a default chat with providers, a product change no ruling made, and leaves §8's routes with no
  request or task to start from.
- **Reading ADR-0388 §5:1's last limb with stamps and no record (for §5)**, as ADR-0442 §8's note
  read ADR-0383 §6:7: the limb is a marked obligation a reader could build to, and it is false.
- **Filtering a story's member entries, log lines and lineage by each named record's score in PI-a
  (for §6)**: a contract change of the story store or a read of every member through the memory
  store, more than a few lines and a decision of its own (#4145).
- **Making the `covers` bound leave the converted join out (for §8)**: a rule beyond ADR-0420 §7:2
  and ADR-0449 §4:1, in a lane not yet briefed; ADR-0449 §8:2 holds the lanes as merged.
