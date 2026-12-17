# 457. For the length of the build, how the swap is read: the counts, the writing sight of an unminted work, a task's zone, the links stage, and the rows it owes

- Status: Partially superseded by ADR-0461 (§7:5, for the length of the build, for PI-b3b: its test is replaced by a test of the live part where production computes it and the planning stage's test of a stop's account below a work's floor, the case it describes being one no route reaches today)
- Date: 2026-12-12
- Scope: lane PI-b3b, the swap (ADR-0455 §2:3), and what its change does that ADR-0442 §14's,
  ADR-0449 §9's, ADR-0452 §9's, ADR-0454 §7's, ADR-0455 §9's and ADR-0456 §9's rows do not name,
  holding for the length of the build alone, each point until the moment §11 names for it. It
  states its status and scope (§1); the counts (§2); the readers of the mode that stay (§3); a
  spawn's step and a task's own fields (§4); the card and a task's zone (§5); a default chat with
  providers, and what more it stops reaching (§6); the kinds of block, and the readings a builder
  would otherwise guess (§7); what the coordinator owes (§8); what changes against `main` (§9); why
  a spawn naming a task the work's sight does not hold is read through that sight (§10); what ends
  when (§11); earlier decisions (§12); what it leaves (§13); and whose each point is (§14).
- Authorization: the coordinator's rulings of 2026-12-12 and 2026-12-15, given to the lane that
  wrote this decision, which the coordinator assigned 0457: nine with its brief, three more during
  the lane, and those given on a pre-review of its draft (§14). The work is owner-directed and under
  no milestone, by the owner's direction of 2026-12-06 that the one build needs none. Two owner
  answers of 2026-12-15 are recorded, each to a question the coordinator asked, quoted with it in
  §14: to “Reminder times where the chat cannot see your time zone. Showing times in your zone, as you ruled, lets that chat's providers work out roughly which zone you are in, even though your zone setting is hidden from them. Keep times in your zone there? My pick: yes, and at deploy set your zone so the common providers may see it, which removes the question.”, the owner: “Don't worry about the reminder times, if the design works out than future configurations can be made, it doesn't necessarily need to be perfect now, does that make sense. Essentially, if the design works, this is a configuration problem, which can be done later. Build for the future state”; and to “Safety refusals that reveal something exists. Your no-trace rule says a hidden record leaves no sign. Three safety checks can leave one: 'an identical request is already waiting', 'this was already done', and the limits on pending reminders. Dropping them would let the same message be sent twice or a duplicate request pile up. Keep these refusals as a stated exception to no-trace? My pick: yes.”, the owner: “Whatever you think”. §5:3 is the coordinator's reading of
  the first, and §4:7 the coordinator's pick under the second. Owner sentences are also quoted from
  ADR-0369's and ADR-0340's Authorizations (§5's note, §10). **Every rule below is the coordinator's
  ruling, and every wording this decision's own** (§14).
- **A decision only.** It changes no Protocol member, type, field, store, stored shape, wire frame
  or code, and fixes no member's documented meaning. It reads what ADR-0442, ADR-0449, ADR-0452,
  ADR-0454 and ADR-0455 leave open for PI-b3b, records the outcomes of that change no merged row
  names, and reads ADR-0455 §3:3's fence on the writing sight; so it takes the architecture review.
- **Partially supersedes**, for the length of the build: ADR-0452 (§4:3, in *a sight of those
  bounds and its activation*, for a live work whose activation's identifier was not minted; and in
  *are read against the writing work's bounds by requester and by sender alone*, for a spawn that
  names, or replaces a task waiting on, a task the work's sight does not hold); ADR-0455 (§3:3, in
  *by no other code*, for the Task Manager's read of the person's zone); ADR-0420 (§6:6, in *no
  count, no label and no name of a record left out*) and ADR-0369 (§10:6, in *nothing marks, counts
  or names it*), each for the claim's `ALREADY_DONE` answer alone (§4:7) (§12). It **amends** the
  unmarked text of ADR-0442 (§12's table, its first, second and seventh rows, and §12's note on
  `owner_records` and a view's posture) and ADR-0454 (§7's note on row W10 and §8's row W10)
  (§12). It amends nothing else.
- Partially superseded: 2026-12-17 by [ADR-0461](0461-for-the-length-of-the-build-outcomes-of-the-reads-by-stamps-swap-that-no-merged-row-lists.md) — for the length of the build alone, for PI-b3b. §7:5, its test: PI-b3b pins §7:4 by a test that `listings_scored` hands on the live part of a listing and a stop's account where production computes it, and by the planning stage's test that a stop's account below a work's floor is kept back as nothing set up; the case §7:5 describes, a work with no sender shown a stop's account whose running or starting activation is below its floor, is one no route reaches today, which the keeping §7:4 keeps still guards (ADR-0461 §9:2). §7:4 stands, and every other clause. This replacement takes effect on ratification of ADR-0461. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Amended: 2026-12-17 by [ADR-0461](0461-for-the-length-of-the-build-outcomes-of-the-reads-by-stamps-swap-that-no-merged-row-lists.md) — unmarked text a later decision makes false. §7's note on §7:4, in *an approve's work carries its tapper's authority now and is a work with no sender, so its stop's account was held to its floor on `main`*, and §9's row Y11, in its example *an approve's work's stop*: an approve's work is shown no stop's account, a stop's account being given only to a viewer whose input's author is established, which an approve's work's is not (`Matters.still_live`); no production route gives a work with no sender such an account, so row Y11 is an outcome no route reaches today, which the keeping guards (ADR-0461 §9:2). The amended text was unmarked and supplied no obligation (ADR-0089 §3:1), so no decision here changes: an amendment under ADR-0070 §1, recorded in this note alone. It takes effect on ratification of ADR-0461. The ratified body below is preserved.

## Context

ADR-0455 §2:3 gives lane PI-b3b the swap: the `covers` bound in the work's sight and in the sight
a live work borrows, and, in the same change, the replacement of the floor keeping over what a
bound store returns, with ADR-0449 §5, ADR-0420 §6:1 to §6:6, §6:11 and §4:12, ADR-0442 §4, §6, §7,
§9:1 and §12:2, ADR-0449 §7:1, §8:1 and §8:3, ADR-0452 §4:3 to §4:6, §6:4 and §8, ADR-0454's *from
PI-b3*, and ADR-0455 §4, §5, §7 and §8. A brief for that lane drafted on `main` `9d55f2b57`, with
its drafter's notes, found merged clauses that pull apart for it, outcomes that move against
`main` with no merged row, and points a builder would have to guess. ADR-0442 §16:1, ADR-0449
§12:1, ADR-0452 §11:1, ADR-0454 §10:1, ADR-0455 §12:1 and ADR-0456 §11:1 bar citing them for a case
their rows do not name. The coordinator ruled each point, one more found in PI-b3a's lane, and
those a pre-review of this decision's draft found; the lane writing this decision checked each
ruling against the merged text and the code, and searched for more of the same kinds (§14).
ADR-0449, ADR-0452, ADR-0454, ADR-0455 and ADR-0456 did the same for earlier lanes.

**As read**, on `main` at `34b8d1716`, which holds PI-b3a (PR #4166): its code and tests are the
tree of its branch at `9904c22cc`, first read for this decision, and one further commit changing
docstrings alone (*read*, `git diff`). "`main`" below, and in §9's `main` column, is that tree. Each
fact is marked *read* (from the text or the code), *evaluated* (by running `core`'s or the plan
store's pure functions), or *not driven* (no run through the engine or the composition root
establishes it).

- **The counts.** While the mode counts, `cut_counted` writes, as a work's cut is taken, how many
  first-pass blocks the cut would keep back by the floor keeping's people test, by kind (`below`),
  and whether the work would have re-run on it (`would_rerun`, `TakenCut.first_pass_below`);
  `run_counted` writes, at each later run and at a digest, how many of the run's blocks the cut, or
  a work with no sender's floor, would keep back, by kind; `counted_run`, `counted_round`,
  `counted_digest` and `_fetches_counted` call them. `grounds_cut_counted`, the voices' ground's
  event, writes `rerun_beyond_audience` from `TakenCut.first_pass_below` too. Each count reads
  `kept_back` or `fetch_kept_back` over every kind (`_by_kind`). Where the mode decides, each run's
  keeping writes `run_decided` (`Keeping.decided`), how many records it kept back by kind. *Read.*
- **The mode's readers beyond the keeping.** `ask_answers` answers only where the mode decides,
  reading the engine's mode in `Engine._recorded_and_cut`; `pass_owner_records` gives
  `owner_records` true where it decides and from the posture where it counts; `story_visibility`
  gives a story's notes and summary the posture where it decides and `owner_records` where it
  counts; `PhasePath.attach_cut_mode` and `StoryReads.attach_cut_mode` carry the mode to the
  keeping, `people_keeps`, `ChosenBy` (`shown_chosen_by`), the posture and the counts. *Read.*
- **A work whose activation was not minted.** `admit_channel` mints an activation's identifier
  through its `id_factory` and holds none where that factory fails or gives text that is not
  canonical UUID4 (`_metadata`, `activation_capture_degraded`). The readers' inputs are admitted
  with an identifier already minted, by `Engine._chat_activation_id`, which falls back to a fresh
  UUID4 where the engine's factory fails, and an approve's and a task's work by the identifier the
  engine holds; only an informational event's work is admitted through the engine's factory
  itself, whose default is `_uuid`, and the composition root passes none. Such a work's phases
  claim under a stand-in identifier (`Engine`'s event pass, `begin_event`). Spawn is offered only
  to a person's work started from a conversation, the line or the Task Scheduler
  (`Engine._scheduling`, `SPAWNING_KINDS`); a request is asked only by a person's work
  (`PhasePath._asker`); an event's work is for whoever its connection names and carries no
  authority (`orchestration/work_facts.py`). `ActivationState._see` makes, for such a work, its
  sight and its writing sight each by `Sight.of_unminted_work(requesters, senders, had=had,
  covers=None, ask_answered=False)`, `Sight.of_producer`'s bounds met with the bounds by requester
  and by sender of the sight it had, with `SightReader.PRODUCER` and no activation; for a minted
  work, by `Sight.of_work` with the same two inputs; and `writing_sight()` is read by
  `ApprovalCalls._writing` and `TaskManager.spawn`. *Read.*
- **A spawn's step.** `InMemoryPlanStore.write_scheduled_task` decides, in one step over the tasks
  the store as bound holds (`_schedule`, `_held_tasks`): the claim's stop (`ClaimStopped`), its
  backstop (`ALREADY_DONE`, matching the effects the store as bound holds, `_decided`), its spend
  (`ALREADY_USED`) and a ticket's refusal; then `decide_task_write`: a rule's author
  (`ASSISTANTS_RULE`), the replace (`_replace_refusal`: `UNKNOWN_TASK` for a task it holds none of),
  the wait (`_wait_allowed`: `INVALID_WAIT` where a named task is not held, and where a replaced
  task's waits not ended are not all named, a waited task the store does not hold counting as not
  ended), the chain and pending limits, then the write. A replacement takes the replaced task's
  places and parent (`places=replaced.places`, `parent=replaced.parent`). `TaskManager.spawn`
  refuses before the store where the work is no longer the spawner's person's, and `_spawned`
  where the writing sight does not see the task's score (`_NotOffered`). *Read*; the wait's two
  answers for a replaced task waiting on an ended task held by one sight and not the other
  *evaluated* on `decide_task_write` by the pre-review of this decision's draft.
- **A task's own fields.** A listing's entry carries `TaskEntry.waits_on`, the identifiers the
  task waits on, `TaskEntry.parent`, the activation that spawned it, which planning names by its
  episode's label, and `when_text`, which for a task whose waits have all ended reads "once the
  tasks it waits on ended, at" the instant the last of them ended (`_waits_ended`, `_release`); a
  spawn's read-back says "Now, since the tasks it waits on have all ended" (`read_back`). *Read.*
- **The card.** `ApprovalCalls.run_claiming` writes a request through the plan store
  `ApprovalCalls._writing` binds to the writing sight, then hands the same store to the card poster
  (`ApprovalCalls._card`, `CardPoster.post`). `TelegramCards.post` builds the card's text from the
  request in hand and the card's facts, sends it, and through that store makes one call,
  `record_approval_card` on that request (`TelegramCards._recorded`), whose answer it does not read;
  its edits read the plan store it was built with (`TelegramCards.refresh`). A bound plan store
  holds the requests its sight's activation asked whatever its bounds (ADR-0383 §7:4;
  `PlanStore.bound`; `InMemoryPlanStore._held_requests`'s `made_by`), and a request names the
  activation that asked it. *Read.*
- **A task's zone.** `TaskManager.zone_of` reads the person's zone through the person-model store
  bound to the work's sight (`PersonZones.of`), and the hub's zone where that store gives none; the
  spawn reads a local instant, and computes a rule's first occurrence, in it (`spawn_when`,
  `_rule`); the spawn's read-back, a listing, a cancel's description and a stop's account render
  in it (`read_back`, `TaskManager.listing`, `ScheduledTaskCalls._cancel`, `TaskManager.still_live`).
  A rule that names no zone stores none and follows the person's (`_rule_of`), and the Task
  Scheduler's push computes each later occurrence in the person's zone read unbound
  (`PersonZones.outside_a_work`, `rule_push`). A listing's times name the zone they are rendered in
  (`local_time`: "(" and the zone's key ")"), and a rule following the person's zone names it
  ("in the person's zone, which it follows (now" and the zone's key ")", `rule_text`); a
  read-back's instant names none save for a rule naming its own zone (`_moment`). *Read.*
- **The links stage.** `StoryLinksStage.record` reads and writes through the story and memory
  stores bound to the work's sight: a link names a story (`_Writes.link`); an earlier episode in no
  story the sight holds is started in a new story, refused `unknown_activation` where the memory
  store bound to that sight holds no record of it (`_Writes.start`, `unknown_activation`), and
  `StoryStore.create` does not refuse a member another story holds; a start holding the work's own
  episode alone is written; a story started carries the work's say and level converted at its
  placement, taken with the activation's score (`_started_score`, `converted_score`). Understanding's
  candidates are read through the same sight (`StoryCandidates.assemble`). *Read.*
- **The stop.** `stop_work` is named to a work carrying the user's authority, now or in advance
  (`PhasePath`'s offer: `working.authority`), and refused unless it names an activation the work
  was shown as running (`MatterCalls._refused_stop`); a stop's account of what is still live
  (`TaskManager.still_live`) reads the stopped work's tasks through the plan store bound to the
  work's sight (`TaskManager._below`) and the activations running or starting from them from the
  engine's live states (`TaskManager._live`). A listing's and a stop's account are one `task` block
  each, built from every entry's people (`TaskListing.built_from`, `_listed_from`), fetched. *Read.*
- **A person block's re-read.** `Engine._person_block` assembles the block once
  (`person_block_assembled`), through `PersonBlocks.assemble` with the work's `ChosenBy`
  (`shown_chosen_by`) and its start test, and lifts the start test's verdict once the ask has
  answered (`PersonBlock.lifted`), which returns the block itself where the start test left nothing
  out (`PersonBlock.chosen` is `None`). *Read.*
- **A record a tool or a reader mints.** A `SemanticMemory` is minted by `tools/web_search.py`,
  `tools/forecast.py`, `readers/files.py` and `readers/calendar.py`, and no store holds one; its
  block's people are anyone whatever it carries (`people_of`, its `SemanticMemory` case). *Read.*
- **Covering when a provider is added.** A record whose viewers are the owner and three entities
  covers a privacy of those four and not one of those and a fifth; one at anyone covers both; one at
  the owner alone covers neither (`viewers_cover`). *Evaluated.*

**Words** are ADR-0420's, ADR-0442's, ADR-0449's, ADR-0452's and ADR-0455's: the ceiling, the
starting privacy, the cut's privacy, the `covers` bound, the floor keeping, a block no bound store
returns, a default chat with providers, the writing sight, the build, the last lane; and
**PI-b3a**, **PI-b3b** and **PI-b3c** are ADR-0455 §2's. A work **whose activation was not minted**
is one `admit_channel` admitted with no activation identifier. **The three kinds** are `BlockKind`
`work`, `result` and `evidence`, the kinds no bound store returns (ADR-0449's Words). A spawn's
**step** is its one call of the plan store's `write_scheduled_task`. A task, an activation or an
episode the work's sight **does not hold** is one a store bound to that sight does not give back. A
bare section reference, such as §2:1, is to this decision.

## Decision

We will read PI-b3b's swap as removing the counts over every kind but the three; keep every other
reader of the mode as built; read ADR-0452 §4:3 for a work whose activation was not minted through
the writing sight ADR-0455 §3:3 makes it; make a spawn's whole step through the work's sight where
it names, or replaces a task waiting on, a task that sight does not hold; render a held task's
fields as though no task or activation the sight does not hold were written; hand the card poster
the work's sight; keep a task's zone the person's, as on `main`; keep the claim's backstop as built, as an exception to leaving no trace; keep the built
test over a task block's live part; record a task's zone, the links stage, a provider added later,
a field rendered as not set, a stop's account, a spawn's replace and wait and the claim's backstop
against `main`; add two cases to ADR-0455 §7:2's test; accept a story started on each default-chat
work as ADR-0449 §8:1's outcome; settle the points a builder would otherwise guess; and say what
the coordinator owes and when each point ends.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §7 hold from this decision's merge, each until the moment §11 names for it
> and at the latest until the last lane, and decide nothing about the finished design.

> **Normative.** A lane building this decision changes no Protocol member's signature and adds no
> `core` type, field, value, member, stored shape or wire frame.

### 2. The counts

> **Normative.** From PI-b3b, every count of what the floor keeping's people limb or its fetch
> floor would keep back, `cut_counted`'s, `run_counted`'s and those `counted_run`, `counted_round`,
> `counted_digest` and `_fetches_counted` make, `would_rerun` among them, counts the blocks of the
> three kinds, and the live part of a `task` block §7:4 keeps the built test over, alone, and
> counts nothing of any other kind; and every other reading of `TakenCut.first_pass_below`,
> `grounds_cut_counted`'s `rerun_beyond_audience` among them, reads those alone.

> **Normative.** From PI-b3b, the counts of the voices' ground (`grounds_cut_counted`,
> `grounds_run_counted`) stay over every kind, as built; what ADR-0455 §6:6 adds to them for the
> privacy ground is PI-b3c's.

**Why it is PI-b3b's.** ADR-0442 §12:2 has "PI-b removes each arm of `CutMode` whose mechanism PI-b
replaces", and ADR-0455 §2's table gives §12:2 to PI-b3b; ADR-0420 §12:1 has each lane swap "the
mechanism it replaces whole, leaving no reader of it". The counts read the floor keeping's own test
(`kept_back`, `fetch_kept_back`): over the kinds a bound store returns that test is the mechanism
PI-b3b replaces (ADR-0449 §5:2), so a count over them would be a reader of a mechanism removed.
ADR-0455's amendment of ADR-0442 §12's third row, "the counts stay over the blocks no bound store
returns, over which the keeping stays (ADR-0449 §5:1), and go over the rest", and ADR-0455 §6:6's
note, "its counts stay over those blocks and go over the rest", say what the counts become and
name no change; §6:6 itself, PI-b3c's, rules the privacy ground's count alone. So neither says
otherwise, no text becomes false, and none takes a record. *Read.* The counts are written only in
the counting mode, which production does not build (`app/composition.py`; row Y9).

**Why `would_rerun` and `rerun_beyond_audience` too.** Each reads `TakenCut.first_pass_below`,
which reads `kept_back` over the first pass (the Context). Left over every kind, they would count
by the people limb PI-b3b removes, the audience ground retired (ADR-0412 §3:4) and the privacy
ground not yet built; read over what the keeping keeps, they count what it would do.

**The deciding mode's event.** `run_decided`, written in production by every run a keeping bounds
(`Keeping.decided`), counts what that run's keeping kept back, by kind; from PI-b3b it changes with
the keeping, counting the people limb over what §2:1 names and the voices' keeping over every kind.
It goes to the hub's log alone and shows nothing to a person or a model. *Read.*

### 3. The readers of the mode that stay

> **Normative.** PI-b3b keeps as built `ask_answers`' reading of the mode in
> `Engine._recorded_and_cut` (ADR-0449 §6:1), `pass_owner_records` and `owner_records` at every
> reader, `search_connections` among them until PT-b ends it there (ADR-0449 §7:2), the story view's
> posture (`story_visibility`), `ChosenBy` and `shown_chosen_by`, and the members that carry the
> mode to the keeping, `ChosenBy`, the posture and the counts (`PhasePath.attach_cut_mode`,
> `StoryReads.attach_cut_mode`), with the one value production passes.

**Why.** ADR-0449 §7:2 is marked: "No change of PI-b removes the `owner_records` gate; PT-b removes
it from `search_connections` (ADR-0445 §9:1), and every other reader keeps it with the one value
production passes until the last lane (ADR-0442 §12:2)". ADR-0449 §6:1 is marked: the ask "answers
exactly where the built `ask_answers` does". ADR-0442 §12's table, unmarked, gives `ask_answers`
and both `attach_cut_mode` members "PI-b replaces: removed", and its note has `owner_records` and a
view's posture go "where PI-b's rebuilt scope or view stops carrying them". ADR-0449 amended the
first two rows to "replaced over what a bound store returns alone", which reads for the keeping
and leaves no sense for the ask or a carrier. A reader holding ADR-0442 alone would remove the
ask's mode arm, which ADR-0449 §6:1 keeps, the carriers the posture and `ChosenBy` read, and the
gate where a rebuilt `LookUpScope` stops carrying it, which ADR-0449 §7:2 keeps. §12 amends those
rows and that note. *Read.*

### 4. A spawn's step, and a task's own fields

> **Normative.** For a live work whose activation was not minted, ADR-0452 §4:3's checks read
> through a plan store bound to the writing sight ADR-0455 §3:3 makes for it, `Sight.of_unminted_work`
> handed no privacy, which names no activation, and answer as they answered through the sight
> `main` before PI-b3a gave that work (`Sight.of_producer`'s bounds met with those of the sight it
> had).

> **Normative.** From PI-b3b, where a task a spawn names in `replaces` or in its wait, or a task the
> task it replaces waits on, is one the work's sight does not hold, the spawn's whole step is made
> through the plan store bound to the work's sight, which answers in the store's own order, the
> claim's answers first, each such task as one never written and never as ended; otherwise the
> step is made through the plan store bound to the writing sight, as ADR-0452 §4:3 has it.

> **Normative.** §4:2's choice of store is made by `TaskManager.spawn`, after its own refusals and
> before the step, by reading the tasks the spawn names and the tasks the task it replaces waits on
> through the plan store bound to the work's sight; that read answers nothing and writes nothing.

> **Normative.** PI-b3b pins §4:2 and §4:3, on the fixture ADR-0452 §4:5 names, by a test in which a
> default-chat work with providers: names a task at the owner alone in `replaces`, answered
> `UNKNOWN_TASK`; names one in its wait, answered `INVALID_WAIT`; replaces a task it holds that waits
> on a task at the owner alone that has ended, answered `INVALID_WAIT` whether or not it names that
> task; and repeats a replace that was written, after the replaced task was tidied away, answered
> `ALREADY_DONE` as on `main`; in each, nothing is written.

> **Normative.** From PI-b3b, a task the work's sight holds is rendered to that work, in a listing,
> a spawn's read-back, a cancel's description and a stop's account, as though no task and no
> activation that sight does not hold were written: its wait names no task the sight does not hold,
> and where any task it waits on is one the sight does not hold, its due text reads "once every task
> it waits on has ended", with no instant, and its read-back says no waited task ended; and its
> parent is named only where the parent activation's episode is one the sight holds.

> **Normative.** PI-b3b pins §4:5 by a test in which a default-chat work with providers lists a task
> it holds whose waits include, or are all, tasks at the owner alone that have ended, and a task it
> holds whose parent's episode is at the owner alone.

> **Normative.** For the length of the build, from PI-b3b, it is accepted that a write the plan
> store's step decides through the plan store bound to the writing sight, a request's and a spawn's
> not under §4:2, answers `ALREADY_DONE` where the effect its claim matches, of an activation in a
> story this activation is in, as its sight reads them, is one that store holds and the work's sight
> does not;
> nothing else of that effect is given, and this reaches no other answer: a spawn's replace and wait
> stay as §4:2 has them, and ADR-0452 §6:1's and ADR-0456 §3's set-asides keep their endings.

**Why §4:1's supersession.** ADR-0452 §4:3 reads the checks "through a plan store bound to a sight
of those bounds and its activation". ADR-0455 §3:3, merged after it, makes the writing sight of such
a work by `Sight.of_unminted_work`, whose reader is the producer's and which "names no activation"
(ADR-0455 §3:1), and records ADR-0452 §4:3 as applied. No sight of a producer's reader can name an
activation (`Sight`'s validator, `Sight.of_unminted_work` refusing a `had` that names one; *read*),
so a builder holding ADR-0452 §4:3 alone could not build the writing sight ADR-0455 §3:3 asks for.
§12 records §4:3 superseded in that phrase for that work alone. In production composition no work
is unminted (the Context); where an engine is built with a failing factory, only an informational
event's work is, spawn is not offered to it, and whether `request_approval` is offered to it was
not traced. Row Y7.

**Why §4:2, and why the whole step.** Read through the writing sight, the wait answers by the state
of a task the work's sight does not hold: a replaced task R held by the work and waiting on a task T
it does not hold is written where T has ended and refused `INVALID_WAIT` where T is pending, while
with T never written it is refused either way (*evaluated*, the pre-review's probe on
`decide_task_write`). And a pre-read that refused ahead of the store would answer `UNKNOWN_TASK` or
`INVALID_WAIT` before the claim's own answers, so a repeat of a replace already written, after
`tidy` removed the replaced task, would be told "the Task Scheduler holds no such task" where `main`
answers `ALREADY_DONE`, and a stopped spawner a refusal's reason where `main` raises `ClaimStopped`
(*read*). Made whole through the work's sight, the step answers as for a task never written in the
store's own order: the claim, then the rule's author, the replace, the wait. The choice of store is
the only thing §4:3's read decides, and it decides it the same way for a task the sight does not
hold as for one never written, since neither is given back. **What the choice can change**: through
the work's sight the backstop matches only the effects that sight holds, so where the effect a
repeat would match belongs to an activation of a linked story the sight does not hold, the step
does not answer `ALREADY_DONE`; it then refuses on the replace or the wait, which §4:2's condition
makes certain, and writes nothing. Nothing reaches the limits through that store, so the limits'
answers are §4:3 of ADR-0452's as built. *Read.* No Protocol member changes: `TaskManager.spawn`
holds both sights' stores (`_work_plans`, and `writing_sight()`'s).

**The words equal a task never written.** A replace naming an identifier the store holds no task
for is refused `UNKNOWN_TASK` ("the Task Scheduler holds no such task"); a wait naming one is refused
`INVALID_WAIT` ("it waits on a task that is not the person's or not held, ..."); a replaced task's
wait on a task the store does not hold is counted not ended and refused `INVALID_WAIT` unless named,
and refused the same if named. Through the work's sight a task it does not hold is each of these.
*Read.*

**Why §4:5.** ADR-0420 §6:6, which PI-b3b builds, has a read leave a record out "without a trace in
what it shows: no count, no label and no name of a record left out". A held task's wait names the
tasks it waits on, its due instant is the instant the last of them ended, and its parent names an
activation by its episode's label (the Context): each tells of a record the sight may not hold.
Rendered as for a world where such a task or activation was never written, a wait on only such
tasks reads "once every task it waits on has ended", naming none and giving no instant, whatever
its own occurrence's state, which is the held task's own. A spawn's read-back meets §4:5 only for a
task whose waits it holds, since §4:2 makes every other spawn's step through the work's sight,
which refuses it. *Read.*

**No merged clause needs the replace to see past the bound.** ADR-0452 §4:5's test asks a
default-chat work to ask for approval and spawn a task, with no replace; ADR-0449's rows U1 and U2
and ADR-0455's row X1 have such a work not shown, not listing and not cancelling the task. *Read.*

**Why §4:7.** The claim's backstop matches the effects the store as bound holds (`_decided`), and
its `match` names the activations of the stories this activation is in, read through the work's
sight (`_story_activations`, `stories_of`; *read*), the work's own effects being held by their
maker whatever the bound; through the writing sight's store, from PI-b3b, it can match an effect the work's
sight does not hold, and its `ALREADY_DONE` then tells that work such an effect exists. It is the
hub's guard against running an effect twice (ADR-0321 §6:1; ADR-0415 §7:1's deliberate repeat), and
read through the work's sight it would let a done effect run again. The coordinator asked the owner
whether to keep "an identical request is already waiting", "this was already done" and "the limits
on pending reminders" as a stated exception to leaving no trace; the owner answered "Whatever you
think" (§14), and the coordinator's pick is to keep them. So
§4:7 accepts it, and §12 records ADR-0420 §6:6 and ADR-0369 §10:6 superseded in part for that answer
alone, in the form ADR-0452 recorded them for §4:6's. Its reach, by condition: a write through the
writing sight's store whose claim matches such an effect; known cases, a repeat of a call whose
effect a linked story's activation, held by the work's story and not by its sight, already made
(ADR-0452 §6:1's members), and a story in a place at anyone that a default-chat link did not narrow;
this list is not exhaustive (*read*, not driven). Of ADR-0452 §4:6's answers, the equal request and
the pending limit stay as ADR-0452 has them, on the same word; the chain limit, which the question
did not name, stays on ADR-0452 §4:6's own acceptance alone, and §8 tells the owner of it. The kept
refusals do not by themselves keep `main`'s answer to a call claimed through the work's sight: that
depends on the later work holding the earlier effect (row Y12). Row Y10.

### 5. The card, and a task's zone

> **Normative.** From PI-b3b, the card poster is handed the plan store bound to the work's sight
> (`ApprovalCalls._card`, `CardPoster.post`), and the writing sight is read by the two write checks
> ADR-0455 §3:3 names and, by §5:4, the Task Manager's read of the person's zone, and by no other
> code.

> **Normative.** PI-b3b pins §5:1 by a test on the fixture ADR-0455 §8:1 sets, in which a
> default-chat work's request is posted as a card and the card is recorded on it, and in which
> nothing reaches the plan store bound to the writing sight but the two write checks.

> **Normative.** For the length of the build, from PI-b3b, a task's zone is the person's, as on
> `main`: the instant a spawn reads, a rule's occurrences, the read-back, a listing, a cancel's
> description and a stop's account are computed and rendered in the zone ADR-0340 §3:3 names, read
> through no `covers` bound.

> **Normative.** As an exception for that one read, `TaskManager.zone_of` reads the person's zone
> through the person-model store bound to the writing sight, and that read is used to compute and
> render a task's times alone.

> **Normative.** From PI-b3b, where the zone the person-model store bound to the work's sight gives
> is not the zone §5:4's read gives, no rendering of a task's time to that work names the zone or its
> offset, and each such time is shown as a bare local time; where the two are the same, the zone is
> named as built. A rule naming its own zone is named in it, as built, that zone being the rule's.

> **Normative.** PI-b3b pins §5:4 and §5:5 by a test in which a default-chat work with providers,
> whose sight does not hold the person's zone's part, spawns and lists a task and is shown its times
> in that zone with no zone named, and by a test that fails where any read of the person-model store
> but `TaskManager.zone_of`'s is bound to the writing sight.

**The card.** A bound plan store holds the approval requests its sight's activation asked, whatever
its bounds (ADR-0383 §7:4: "A bound store also holds the records it records as made by its sight's
activation: that activation's episode, its effects, and the approval requests it asked"), so the
store bound to the work's sight holds the request a minted work just wrote, and
`record_approval_card` records the card on it. The poster needs nothing the work's sight does not
hold, and the writing sight keeps the readers ADR-0455 §3:3 fences it to. For a work whose
activation was not minted the sight names no activation and the request names the stand-in its
phases claim under, so the request is held only where its privacy covers that sight's `covers`
bound; where it does not, `record_approval_card` refuses, the poster logs
`approval_card_unrecorded`, and the card is posted unrecorded, where `main` records it. No
production work is unminted (the Context), so that case is test-only. *Read; not driven.* Row Y8.

**Why the zone stays the person's.** ADR-0340's Authorization records the owner's ruling: "The owner
reviewed this rewrite on 2026-10-25 and ruled: ... every scheduled task's times render in the
person's zone (§6:1)". ADR-0340 §6:1 has "Every rendering of a scheduled task's times, whoever set
it, is in the person's zone (§3:3)", and §3:3 the person's zone "their profile zone where it is
set". Read through the work's sight, in a default chat with providers whose `covers` bound leaves
the zone's part out, the zone would be the hub's, against the owner's ruling, and a rule's first
occurrence would be computed in it while the push computes the rest in the person's. §5:3 keeps
`main`'s outcome; nothing moves against `main` and there is no split.

**§5:4, and the fork it closes.** The read is a work's (ADR-0383 §7:7, "every read a work's stages
make ... is a read of a bound store, under the sight §6 gives that reader"), so it is made through a
bound store. The writing sight is the work's bounds by requester and by sender alone, which is the
sight `main` reads the zone through; read so, the zone is `main`'s in every case, a part at privacy
no one after ADR-0448 §3:1's fault among them. Read unbound, as the push reads it, would take a
record on ADR-0383 §7:7 and show a zone `main` does not in that fault case. So §5:4 adds one reader
to the writing sight, **an exception for this one read**, and §12 records ADR-0455 §3:3 superseded in
part for it alone. What the fence still protects: every other read through the writing sight, a
listing's tasks and every record shown to a model among them, stays the two write checks', and no
reader is admitted on the ground that it reads as `main` does. ADR-0455 §3:4's named test checks by
module, and `orchestration/task_manager.py` is already admitted, so §5:6's second test pins that the
zone's read is the only person-model read through the writing sight.

**§5:5, how the two are told apart.** `TaskManager.zone_of` reads the zone twice: through the
writing sight's person-model store, to compute and render, and through the work's sight's
(`PersonZones.of`), to tell whether that sight holds the part the zone came from. Where the second
read gives another zone, the hub's where it holds no part, the work's sight does not hold the part,
and no rendering names the zone. Where both give one zone, the work's sight holds the part, or no
part sets one and both give the hub's, and the zone is named as on `main`. **Where a task's time
names a zone or an offset today** (*read*; this list is not exhaustive): `local_time`, "(" and the
zone's key ")", in every listing time, a task's due text, its parent's description and a running
entry's start; `rule_text`, "in the person's zone, which it follows (now" and the zone's key ")";
`_elsewhere`, "and the ones after it at" the rule's time "in" the zone's key. `_moment` names a zone
only for a rule naming its own, which is the rule's and no part. No rendering found prints an offset.
A task's firing's input and the schedule's window render times as well, to the firing's work, whose
sight is its own; whether they name the zone was not traced, and §5:5 reaches them by its condition.

**What it costs, and the owner's word.** A task's times shown in a default chat with providers are
computed in a zone whose part that chat's sight does not hold, so a reader can work out roughly
which zone the person is in, though no rendering names it, beside a briefing, which reads the profile
through that sight, saying the person "has not set a time zone, so every time below is in the
system's zone" (row Y4). Two clauses resting on owner's rulings meet there: ADR-0340 §6:1, quoted
above, and ADR-0369 §10:6, "A record the filter withholds is absent: nothing marks, counts or names
it, and nothing is fetched in its place", which ADR-0369's Authorization ties to an owner's sentence
(§10); with ADR-0454 §2:1, "a person-model store bound to a work's sight holds each part of a
profile ... through the sight as it stands: ... and, from PI-b3, the `covers` bound ADR-0449 §4:1
makes". The coordinator put the question to the owner, and the owner answered (§14): “Don't worry about the reminder times, if the design works out than future configurations can be made, it doesn't necessarily need to be perfect now, does that make sense. Essentially, if the design works, this is a configuration problem, which can be done later. Build for the future state”. **The
coordinator's reading of it**: §5:3 is the rule for PI-b3b; what a chat can infer from a rendered
time is a matter of how the zone's viewers are configured, left to configuration, no bar on the
build and no duty before a deploy beyond the deploy's own setting of the profile's viewers (ADR-0420
§19's first question, still the owner's). The question asked was of rough inference, not of the
zone named outright, so the zone is not named (§5:5). ADR-0454's row W10 then stands from PI-b3b for
such a part too, the briefing in the system's zone and the task's times in the person's, and #4151
holds it as that configuration's. Rows Y1 and Y12.

**Why the remainder takes no record.** What is left is a clock time computed from a part the work's
sight does not hold. ADR-0420 §6:3 has "Every read that puts a record in front of a model ...
returns only a record ... whose privacy covers the activation's present privacy": §5:4's read puts
no record in front of a model, the part going to the Task Manager's computation alone, and with
§5:5 its value is in no rendering. ADR-0420 §6:6 asks of a read that leaves a record out "no count,
no label and no name of a record left out", and ADR-0369 §10:6 that "nothing marks, counts or names
it": a bare clock time is no count, label, name or mark. So no sentence of the three becomes false,
and none takes a record for it; what a reader may infer from the time is what the owner's word of
2026-12-15 answers. ADR-0414 §3:6, "A value computed from stored records carries those records'
stamps", is the owner's design and binds the deployed hub (ADR-0414 §1:2); the build's scoring of a
listing takes in its tasks' and entries' records and not the zone's part (*read*,
`TaskListing.built_from`), which nothing is deployed before the last lane to show (ADR-0417 §9:5).

### 6. A default chat with providers, and what more it stops reaching

> **Normative.** ADR-0455 §7:2's test, as its §7:3 adds to it, also holds these cases, on the
> fixture its §8:1 sets, each a later default-chat work and records an earlier default-chat work
> wrote after being shown a story's view, another work's entry or a line window's message: it is
> shown the story the earlier work started and its links stage links its episode into that story,
> starting none; its stop of the earlier work, running, accounts for the tasks the earlier work
> spawned that are still pending and the activations running or starting from them; and its repeat
> of a call the earlier work made that is not safe to repeat, a send among them, is answered
> `ALREADY_DONE` and nothing is sent.

> **Normative.** For the length of the build it is accepted, as ADR-0449 §8:1's outcome, that a
> default-chat work with providers whose understanding proposes a start writes a story at the owner
> alone that no later default-chat work is shown, so such works may each start a story where `main`
> grows one, and an earlier episode held by the work, in a story the bound leaves out, may be
> started into a second story (row Y2); it ends when ADR-0449 §8:4's test passes, §6:1's first case
> among it.

**Why they occur.** Each reads or writes through a store bound to the work's sight, which from
PI-b3b carries the `covers` bound of the owner and the providers' entities, while each record named
was written at a privacy of the owner alone (ADR-0449 §8's list): the links stage through the story
and memory stores bound to that sight (`StoryLinksStage.record`), so a story the bound leaves out is
neither a candidate nor written to, a write to it answered as one to a story never written (ADR-0383
§7:5); a stop's account through the plan store bound to that sight (`TaskManager._below`), so its
tasks, and the activations `TaskManager._live` reads from them, are not in it; and acting's claim of
a call through the plan store bound to that sight, whose match is the activations of the stories
the work is in as that sight reads them (`_story_activations`; ADR-0306 §5:9), so the earlier work's
effect, held by neither its story, which the later work does not join (row Y2), nor its sight (row
U1), matches nothing, and a call not safe to repeat runs again where `main` answers
`ALREADY_DONE`. *Read; not driven.*
ADR-0449's row U1 lists a story the earlier work started, and a task it spawned, as not shown;
neither row names the link not made or the stop's account, and ADR-0455 §7:3 has "A kind of read or
act found later to reach §8:1's records through a work's sight adds a case to §7:2's". The owner
still makes each from a sensitive chat at the owner alone, and sees every story and task on the
owner's own sight (ADR-0455 §7's note). Rows Y2, Y5 and Y12.

**What the links stage does instead, as read.** Understanding is shown no candidate of the story
the bound leaves out and no episode of the earlier work (row U1), so it may propose no link, or a
start: a story holding its own episode, and any earlier episode its sight holds. A start is written
at the work's say and level converted at its placement, taken with the activation's score, whose
privacy in a default chat with providers is the owner alone (ADR-0449's row U1, *a story or note it
started*), so no later default-chat work sees it either. An earlier episode the sight holds whose
story a default-chat link narrowed to the owner alone (ADR-0449 §8's list: a link narrows "the story
and every story holding it") is in no story the sight holds, so a start takes it into a second
story. **Where understanding proposes a start on each such work, each default-chat work with
providers starts a story of its own, and none links into another's, where `main` would hold one
story growing**; whether a model proposes a start where it is shown no story is the model's (*read*;
not driven). §6:2 accepts it as §8:1's outcome, and §6:1's first case is the test that shows it
ended: ADR-0455 §7:3 gives a case for a kind of act through a work's sight, which a link is, where
ADR-0449 §8:5 adds a record for a source of §8's list, which the link is not.

**Beside it, no rule.** Within one work, a story it started is not among what its activation holds
as its own (ADR-0383 §7:4), so ADR-0449's row U2 has its later note refused; across works, row Y2
has its later link not made. Both sit on the question ADR-0448 §7 leaves, whether a work holds a
story it made, "The coordinator's to bring to the owner if a use needs it" (as ADR-0455 §12 quotes
it). Nothing here answers it.

### 7. The kinds of block, and the readings a builder would otherwise guess

> **Normative.** ADR-0455 §5:1's episode that "ended after the first choice was made" is one whose
> processing record's end (`EpisodicMemory.processing_record`, `EpisodeProcessingRecord.ended_at`)
> is later than the first choice's moment; an episode the selector returns with no processing record,
> or with one not ended, is admitted to the second choice only where the first choice held its id.

> **Normative.** ADR-0449 §8:3's pins are tests that each assert §8:1's outcome as it stands, one
> for each record ADR-0449 §8:4, ADR-0455 §7:2 and §6:1 here name, each passing on PI-b3b's head and
> marked in its docstring as holding until the test §8:4 names passes; none is that test marked as
> an expected failure.

> **Normative.** The person block ADR-0454 §3:4 reads once more at the re-run's start is assembled
> by `PersonBlocks.assemble`, or what PI-b3b gives that role, through the re-run's sight, with the
> `ChosenBy` the work's state holds and no start test, so that `PersonBlock.lifted` returns it
> unchanged; it replaces the block the state held, it is assembled at no join, and the pinned
> memories it holds are those the work is then shown (`ActivationState.gave_person_memories`).

> **Normative.** From PI-b3b, the keeping as built, ADR-0449 §5:1's test with its exemptions and
> its fetch floor for a work with no sender, stays over the part of a `task` block built from the
> engine's live states, a listing's running entries and a stop's account's running and starting
> activations, as over a block of the three kinds; a `task` block is kept or left out whole, so where
> its live part fails that test the whole block is kept back, as on `main`.

> **Normative.** PI-b3b pins §7:4 by a test in which a work with no sender stops a running work and
> is not shown its account where an activation running from that work's tasks is below its floor.

**The kinds, one by one** (*read*, at each site that makes a block of the kind). "The list of kinds
decides" (ADR-0449's Words), so each kind is either one a bound store returns, over which the
`covers` bound replaces the people limb, or one the built test stays over:

| Kind | What it is rendered from | A bound store returns all of it |
| --- | --- | --- |
| `input` | The work's own input | Never kept back (ADR-0394 §2:3) |
| `message` | A hub chat's transcript (the conversation store), a line's person messages (the memory store's episodes), the hub's own lines (the plan store's effects), a deleted message's marker (anyone's) | Yes |
| `episode` | The memory store | Yes |
| `memory` | A stored `Memory` (the memory store), or a `SemanticMemory` a tool or a reader mints, whose people are anyone | Yes, and a minted one is below nothing |
| `matter`, `note`, `summary` | The story store | Yes, its member entries as ADR-0452 §6 has them |
| `standing` | The story, memory and plan stores (`story_standing_scored`) | Yes |
| `profile`, `suggestion` | The person-model store | Yes |
| `ticket` | The plan store (`Engine._tickets_held`) | Yes |
| `work` | Another work's live state | No: one of the three kinds |
| `result`, `evidence` | A tool's output; a model's digest | No: two of the three kinds |
| `task` | Its tasks and recent works from the plan and memory stores; its running entries and a stop's account's running and starting activations from the engine's live states (`TaskManager.running`, `TaskManager._live`) | In part: §7:4 keeps the built test over the live part |

**§7:4, and the route.** On `main` a call's listing and a stop's account are fetched blocks
(*read*), so the cut never keeps them back and a work with no sender's fetch floor does. A listing's
running part is given only to a work whose standing names an author, a reader's input (`sees_running`,
*read*), so no work with no sender is shown one. A stop is named to a work carrying the user's
authority now or in advance and only for a work it was shown running (the Context): a task's
firing of a task the person set carries it in advance and is a work with a sender (`has_a_sender`),
whose fetches no floor keeps back; an approve's work carries its tapper's authority now and is a
work with no sender, so its stop's account was held to its floor on `main`. Its live part comes
from no bound store, so the `covers` bound cannot hold it; §7:4 keeps the floor there, and ADR-0449's
row U5b, "Cannot occur as a change", stays true. *Read; not driven.* Row Y11.

**§7:1, from the text.** ADR-0455 §5's note bounds the line's read by "the first read's moment,
admitting no episode whose processing ended after it" (`EpisodeProcessingRecord.ended_at`) and the
selector "likewise, admitting no episode that ended after the first choice". An episode ends when
its processing record ends; `EpisodicMemory.occurred_at` is when it occurred, not when it ended. An
episode with no end recorded tells no moment, so it is admitted only where the first choice could be
shown to have held it, as §5's note asks: "never one the first read could not have held".

**§7:2, from the text.** ADR-0449 §8:3: "PI-b3 pins §8:1's outcome as it stands by tests on a
fixture whose common providers' group has a member and whose line's carrier is linked, each marked
as holding until the test §8:4 names passes, and the lane that makes that test pass turns them."
§8:4: "§8:1's outcome has ended when, on such a fixture, a later default-chat work is returned each
of these records". A test marked as an expected failure passes whenever it fails, for any cause, a
broken fixture among them, so it pins nothing "as it stands"; and "turns them" reads as the later
lane inverting what each asserts. So the pins are §8:4's records asserted not returned.

**§7:3, the lane's within it.** ADR-0454 §3:4 fixes what is read and by which voices; which member
holds the call, and whether `person_block_assembled` is reset or a branch of its own reads it, is
PI-b3b's to choose. What it must pin: the re-read is made once, at the re-run's start, before the
re-run's recall searches; at a join no block is assembled again (ADR-0455 §5:3); §2:2's test is not
applied, so `PersonBlock.lifted` changes nothing; and `PersonBlocks.still_held` reads it as it reads
the first.

**What is the lane's to choose, and what it must pin.**

- **How the pass holds the channel's reader, the input and the first read's moment for ADR-0455
  §5:2**, which ADR-0455 §12 leaves to it: on the pass or on the work's state, as it chooses, read
  by the reader's `windowed` and by nothing else. It pins ADR-0455 §5's bound per reader: the hub
  chat's transcript read before the input's last position plus one
  (`ConversationStore.transcript`'s `before`); the line's episodes and cards none ended or written
  after the first read's moment (`EpisodeProcessingRecord.ended_at`, `ApprovalRequest.written_at`);
  and a message, an episode and a card arriving between the first read and the re-run's start in
  neither second read.
- **The counts' names and fields**, under §2: it pins that a count over a kind a bound store returns
  is zero where its record would have been below the cut, and that the voices' counts still count it.

### 8. What the coordinator owes

Duties, not rules:

- **Before any deploy:**
  - Told to the owner as outcomes they can overrule: row Y2, each default-chat work starting a story
    at the owner alone that no later default-chat work is shown, where `main` grows one, and an
    earlier episode taken into a second story; row Y3, as ADR-0420 §19's fifth question already left
    to the owner; row Y4; row Y6, with the second task a model may then spawn; row Y12, a call not
    safe to repeat, a send among them, run again in a later default-chat work where `main` answers
    `ALREADY_DONE`; and row Y1's narrowing, a task's times shown with no zone named.
  - Told to the owner, and asked whether either is to end sooner: that two merged clauses of the
    build set ADR-0369 §10:6's *nothing marks, counts or names it*, which rests on an owner's
    sentence, aside for the build's length: ADR-0452 §6:1, a held story's member entries, log lines
    and lineage, ending when #4145 is closed and before any deploy (ADR-0452 §6:3); and ADR-0456 §3,
    a held memory's supports and track record entries, ending before any deploy (ADR-0456 §3:3).
    And ADR-0452 §4:6's chain limit, which stays on that clause's own acceptance, ending as its
    §4:4 ends §4:3. The equal request, the pending limit and §4:7's `ALREADY_DONE` are kept on the
    owner's word of 2026-12-15 (§14).
  - §6:1's cases passing through the real composition with ADR-0449 §8:4's test and ADR-0455
    §7:2's, the second default-chat work shown the first's story and linking its episode into it,
    starting none, and its repeat of the first's send answered `ALREADY_DONE`, nothing sent, among
    them.
- **Before PI-b3b is dispatched:** its brief told §2's counts, §3's readers, §4's step and fields
  and their tests, §4:7's acceptance, §5's card and zone and their tests, §6:1's cases, §7's readings and §7:4's test,
  and the rows of §9.
- **Points for PI-b3b's brief**, not rules: the rows of §9 by condition, each pinned by a test named
  for its row; §4:3's choice of store and where it sits (after `persons_work`'s check and
  `_NotOffered`, before the store's step); §4:4's and §4:6's tests; the card poster handed
  `_work_plans` or its equal (§5:1); `TaskManager.zone_of` through the person-model store bound to
  the writing sight to compute, and through the work's sight's to tell whether to name the zone
  (§5:4, §5:5), with §5:6's two tests; §6:1's cases among ADR-0449
  §8:3's pins (§7:2); §7:4's live part of a `task` block and its test; that the links stage and
  `TaskManager.still_live` read through the work's sight and are changed by none of its code; and
  PI-b3a's names as merged.
- **Points for PI-b3c's brief**: §2:2's voices' counts, to which ADR-0455 §6:6 adds the privacy
  ground's; and that §2:1 has `TakenCut.first_pass_below` read what the keeping keeps alone.
- **Points for the last lane's**: §2's counts and §3's readers go with `CutMode` (ADR-0442 §12:2).

### 9. What changes against `main`

Each row is a case where what a model is shown, what a work does or writes, or what a person is
told, changes as PI-b3b lands, or does not though a reader might expect it to, in production
composition with one person admitted, against `main` at `34b8d1716`. Marked with one of: *only
narrows what is shown*; *only narrows what a work does*; *a work writes otherwise*; *no change
against `main`*; *test-only*; *a send `main` holds back goes out*. "Listed" says whether a merged row lists it.

| Row | Case | `main` | From PI-b3b | Mark | Rests on | Listed | Fact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Y1 | A default-chat work with providers, the person's time zone a part its sight does not hold (a part at the owner alone a command wrote; a part a yes wrote while the build converts at a people set; a part written before a provider joined; not exhaustive), and a task it spawns, lists, cancels or a stop accounts for | Read, computed and rendered in the person's zone; a listing's times, a rule and a re-computed occurrence name it | Computed in the person's zone (§5:3, §5:4), shown as bare local times with no zone named (§5:5), beside a briefing that says the person has not set a time zone (row Y4) | Only narrows what is shown: a time with no zone named; the briefing and the task disagree (ADR-0454's W10), a reader able to work out roughly which zone, left to configuration on the owner's word | §5:3 to §5:5; ADR-0340 §3:3, §6:1 | ADR-0454's W10, which ADR-0457 amends | Read, not driven |
| Y2 | A default-chat work with providers, and a story an earlier default-chat work started or wrote into | Linked into, its episode a member | Not a candidate and not linked into; understanding may start a story of its own episode at the owner alone, which no later default-chat work sees, so each such work may start a story where `main` grows one; an earlier episode it holds, in a story so narrowed, may be started into a second story; whether a model proposes the start is not driven | Only narrows what is shown; a work writes otherwise | §6:1, §6:2; ADR-0449 §8:1; ADR-0383 §7:5 | No: ADR-0449's U1 names the story not shown | Read, not driven |
| Y3 | A common provider added to the group after records were written, and a later default-chat work | Shown: the floor keeping reads people sets, entities left out | Not shown: every record whose privacy names the owner and the group's members as resolved when it was written and not the new one (the default hub chat's earlier person messages, a profile part set at those viewers; not exhaustive); shown as before: a record at anyone, and a record written since; not shown already: a record at the owner alone (U1, B1); a sensitive chat at the owner alone reads them all; removing a provider hides nothing | Only narrows what is shown | ADR-0420 §8's note and §19's fifth question; ADR-0449 §4:1 | ADR-0420 §8's note and §19's fifth question, as the owner's open question; no row | Covering evaluated; the records' stamps read; not driven |
| Y4 | A default-chat work with providers, and a profile field whose part its sight does not hold (W1's parts; not exhaustive) | Rendered as withheld (W1) | Rendered as not set (ADR-0454 §4:2): the briefing says the person "has not set" the name, the name for the system, the address or the language, and the time zone sentence says the person has not set one, in understanding and planning; `place_named` unchanged, reading no `Person` for a work that is no person's | Only narrows what is shown; a model may ask the person again, and a ticketed set is ADR-0454 §5's write, row W14 | ADR-0454 §4:2 and §4's note | No: W1 says withheld, at PI-b2 | Read; planning's news on such a part not traced |
| Y5 | A default-chat work with providers stopping an earlier default-chat work that is running, and the tasks the earlier work spawned, pending, with the activations running or starting from them | Listed as still live | Not listed | Only narrows what is shown | §6:1; ADR-0449 §8:1 | No: ADR-0455's X5 names an ended work's stop | Read, not driven |
| Y6 | A default-chat work with providers, and a spawn that replaces, or waits on, a task its `covers` bound leaves out, or replaces a task it holds that waits on one (a task it spawned earlier in the same work, its identifier from that spawn's answer; an earlier default-chat work's task; not exhaustive) | Replaced, or waited on; a replace of a held task waiting on an ended unheld one written | Refused whole, nothing written, as for a task never written, the claim's answers first; the earlier task stands; whether a model then spawns again with no `replaces`, leaving two, is not driven | Only narrows what a work does: a call `main` runs is not done; beside ADR-0455's X1 for a cancel | §4:2, §4:3; ADR-0452 §4:3 as §12 records it | No | Read; the wait's answer evaluated by the pre-review; not driven |
| Y7 | A work whose activation was not minted, and ADR-0452 §4:3's checks | Through `Sight.of_unminted_work`, handed no privacy (PI-b3a) | The same | No change against `main`; test-only: no production work is unminted | §4:1 | No | Read |
| Y8 | A work's request, and its card on the line | Posted and recorded through the writing sight's store (PI-b3a) | Posted and recorded through the work's sight's store, which holds the request its activation asked; for a work whose activation was not minted, recorded only where the request covers the sight's `covers` bound | No change against `main` for a minted work; test-only for an unminted one | §5:1; ADR-0383 §7:4 | No | Read, not driven |
| Y9 | An engine built in the counting mode, and the counts of the floor keeping | Over every kind | Over what the keeping keeps (§2:1); the voices' counts over every kind | Test-only: production decides (`app/composition.py`) | §2 | No | Read |
| Y10 | A spawn or a request whose claim matches an effect, of the work or a linked story's activation, that the work's sight does not hold, its step through the writing sight | `ALREADY_DONE` | The same: the backstop matches the effects the writing sight's store holds | No change against `main`; an answer that can tell an unseen effect exists, accepted on the owner's word (§4:7) | §4:7; ADR-0321 §6:1; ADR-0415 §7:1; ADR-0452 §4:3 | No | Read, not driven |
| Y11 | A work with no sender shown a stop's account whose running or starting activation is below its floor (an approve's work's stop; not exhaustive) | The account kept back by the fetch floor | Kept back as built (§7:4) | No change against `main` | §7:4; ADR-0449 §5:1, U5b | ADR-0449's U5b | Read, not driven |
| Y12 | A later default-chat work with providers repeating a call an earlier default-chat work made that is not safe to repeat, a send among them (where on `main` the later work's links stage would join the earlier work's story; not exhaustive) | `ALREADY_DONE`: acting's match takes in the earlier activation through the story, whose effect the work's sight holds | Runs again: the later work is in no story of the earlier one (row Y2) and its sight does not hold the earlier effect (row U1), so the match is the work's own | A send `main` holds back goes out; told to the owner (§8) | §6:1's third case; ADR-0449 §8:1; ADR-0306 §5:9 | No | Read, not driven |

**Changes that move nothing shown:** §3's readers, kept; `owner_records` through PI-b3b; a record a
tool or a reader mints (§7's table); §4:5's renderings, which are ADR-0420 §6:6's own; and the
person block's re-read and the second windows against the readings ADR-0455 §5 and §7:1 here
already state.

### 10. Why a spawn naming a task the work's sight does not hold is read through that sight

ADR-0452 §4:3 reads "its replace and its wait" against the writing sight, and its §4:6 accepts that
the checks' answers "may reflect a request or a task its `covers` bound leaves out" for the equal
request already waiting and the pending and chain limits alone, recording ADR-0420 §6:6 and
ADR-0369 §10:6 superseded in part for exactly them. Read through the writing sight, a replace or a
wait of a task the `covers` bound leaves out would be answered as `main` answers it, a trace of a
record left out that no merged clause accepts.

**What that answer would carry, as read.** A replace or a wait that takes is answered with the new
task's entry (`TaskManager.described`, `TaskManager.entry`), which carries, beside the new task's own
instruction and times: the replaced task's places, which the new task takes, and its read-back names
them; the replaced task's parent activation, as `TaskEntry.parent`; and, for a wait, whether the
tasks it waits on have all ended, "When the tasks it waits on have all ended" or "Now, since the
tasks it waits on have all ended" (`read_back`, `_waits_ended`). One refused on that task's account
carries its reason (`_REFUSAL_TEXT`): "nothing of that task is pending", its state; "this activation
may cancel or replace only a task it spawned, ...", whose spawn it was; and "that task is another
person's". And whether the replacement of a held task is written can tell whether an unheld task it
waits on has ended (§4's note).

**Why the trace is not accepted.** Accepting it would set aside ADR-0369 §10:6 in *nothing marks,
counts or names it* for it, and ADR-0369's Authorization ties §10:6 to an owner's sentence: "On
nothing resting on a model: “I thought the idea is that it doesnt tell because its filtered out of
the context, not because we rely on it?” (§10:6, §10:8)". That is not a coordinator's to set
aside, and earlier partial supersessions of the same limb do not make it so (§8 owes the owner
the two that remain). Read through the work's sight, a task the bound leaves out is answered as one never written,
so §4:2 adds no answer that reflects such a task and takes its record on ADR-0452 §4:3 alone, the
build's own clause. **Which answers still reflect a record the work's sight does not hold**, from
PI-b3b, for a spawn whose step goes through the writing sight: ADR-0452 §4:6's, the equal request
already waiting and the pending and chain limits; and the claim's backstop, `ALREADY_DONE` for an
effect that store holds and the work's sight does not (row Y10), as built. Each is a safety
refusal: the equal request, the pending limit and `ALREADY_DONE` kept on the owner's word of
2026-12-15 and the coordinator's pick (§4:7, §14), the chain limit on ADR-0452 §4:6's own merged
acceptance; that word is no release from ADR-0369 §10:6 for any other answer, and a spawn's replace
and wait leave no trace (§4:2). Nor do the kept refusals keep `main`'s `ALREADY_DONE` for a call
acting claims through the work's sight: that answer depends on the later work holding the earlier
effect, which in a default chat with providers it does not (row Y12).

**What it costs.** A default-chat work with providers cannot replace or wait on a task its `covers`
bound leaves out, its own earlier spawn among them, nor replace a task it holds that waits on one,
where `main` does (row Y6). The spawn is refused whole before anything is written, so the earlier
task stands and no second is written; a second task, both firing, follows only where the model then
spawns again with no `replaces`, which is the model's (*read*; not driven). The owner still replaces
it from a sensitive chat at the owner alone.

### 11. What ends when

| Point | Ends |
| --- | --- |
| §2, §3 and row Y9 | With `CutMode`, at the last lane (ADR-0442 §12:2) |
| §4:1 and row Y7 | As ADR-0452 §4:4 ends §4:3, and at the latest the last lane |
| §4:2 to §4:4 | As ADR-0452 §4:4 ends §4:3, and at the latest the last lane |
| Row Y6 | For an earlier default-chat work's task, when ADR-0449 §8:4's test passes, which has such a later work returned the task (*a task it spawned*), so held; for a task the same work spawned, as ADR-0455 §10 ends row X1 for one; for any other, with §4:2 |
| §4:5, §4:6 | Never by a lane of the build: ADR-0420 §6:6's own outcome |
| §5:1, §5:2 and row Y8 | At the latest the last lane, with ADR-0455 §3:3 |
| §5:3 to §5:6 and row Y1 | At the latest the last lane |
| §6 and rows Y2, Y5 | When ADR-0449 §8:4's test passes, §6:1's cases among it (§6:2) |
| §7:1, §7:3 | With ADR-0455 §5:1 and ADR-0454 §3:4, at the latest the last lane |
| §7:2 | When ADR-0449 §8:4's test passes |
| §7:4, §7:5 and row Y11 | With ADR-0449 §5:1, at the latest the last lane |
| Row Y3 | Never by a lane of the build: ADR-0420 §8's own outcome, left to the owner (§19's fifth question) |
| Row Y4 | Never by a lane of the build, as ADR-0454 §8 has row W1: ADR-0383 §8:2's and ADR-0420 §9:4's own outcome; for a part whose viewers cover the default chat, once it is so set |
| §4:7 and row Y10 | As ADR-0452 §4:4 ends §4:3, and at the latest the last lane |
| Row Y12 | When ADR-0449 §8:4's test passes, §6:1's third case among it |

### 12. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0452, ADR-0455, ADR-0420 and ADR-0369 and in a dated header note on each, and its amendments in dated header notes
> on ADR-0442 and ADR-0454 alone, atomically with this ADR under ADR-0070 and ADR-0082, preserving
> their ratified bodies; the changes take effect on this ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0452 §4:3, in *a sight of those bounds and its activation* | **Partially superseded** for the length of the build, for a live work whose activation was not minted: through the writing sight ADR-0455 §3:3 makes it, which names no activation | §4:1 |
| ADR-0452 §4:3, in *are read against the writing work's bounds by requester and by sender alone* | **Partially superseded** for the length of the build, from PI-b3b, for a spawn that names in `replaces` or its wait, or replaces a task waiting on, a task the work's sight does not hold: its whole step through the plan store bound to the work's sight | §4:2, §4:3 |
| ADR-0420 §6:6, in *no count, no label and no name of a record left out*; ADR-0369 §10:6, in *nothing marks, counts or names it* | **Partially superseded** for the length of the build, from PI-b3b, for the claim's `ALREADY_DONE` answer alone, through the writing sight's store, where its effect is one the work's sight does not hold | §4:7 |
| ADR-0455 §3:3, in *by no other code* | **Partially superseded** for the length of the build, from PI-b3b, as an exception for one read: `TaskManager.zone_of` also reads the writing sight's person-model store, to compute and render a task's times alone | §5:4 |
| ADR-0442 §12's table, its first row's *PI-b replaces: removed* for `ask_answers`, its second's for `PhasePath.attach_cut_mode`, `StoryReads.attach_cut_mode` and `Engine._recorded_and_cut`'s ask, its seventh's *save where PI-b's `LookUpScope` or story view no longer reads it*; §12's note, *where PI-b's rebuilt scope or view stops carrying them they go with it* | **Amended**: each stays with the one value production passes until the last lane | §3:1 |
| ADR-0454 §3's note, *the person's zone ... (`PersonZones.of`, through the work's sight ...)*; §7's note on row W10, *From PI-b3, where a part is left out by its viewers, the `covers` bound leaves it out of the sight too, and the spawn agrees with the briefing*; §8's row W10, *PI-b3 ends it at the spawn for a part left out by its viewers*; §10's point, *PI-b3's change: ... and row W10 at the spawn* | **Amended**: from PI-b3b the Task Manager computes a task's times in the person's zone read through the writing sight, naming no zone where the work's sight does not hold the part, so the disagreement with the briefing stays for a part left out by its viewers too (§5) | §5:3 to §5:5 |
| ADR-0442 §12:2; ADR-0420 §12:1; ADR-0449 §5:2; ADR-0455 §2's table, §6:6 and its note, and its amendment of ADR-0442 §12's third row | Applied and read: the counts over the kinds a bound store returns go with PI-b3b; no text says otherwise | §2 |
| ADR-0449 §6:1, §7:2; ADR-0445 §9:1 | Applied | §3:1 |
| ADR-0455 §3:1; ADR-0442 §8:2; ADR-0449 §7:1 | Applied: the unminted work's writing sight | §4:1 |
| ADR-0452 §4:5, §4:6, §10; ADR-0420 §20; ADR-0369's Authorization; ADR-0449's rows U1, U2; ADR-0455's row X1; ADR-0321 §6:1; ADR-0415 §7:1 | Read: §4:2 and §4:5 leave no trace, ADR-0369 §10:6 resting on an owner's sentence; nothing needs the replace past the bound | §4's notes, §10 |
| ADR-0383 §7:4, §7:7; ADR-0455 §3:3, §3:4 | Applied: the card through the work's sight; the zone's read bound | §5 |
| ADR-0340 §3:3, §4:3, §6:1 and its Authorization; ADR-0454 §2:1; ADR-0420 §19's first question; ADR-0383 §7:8 | Read: the zone stays the person's; the owner's word of 2026-12-15 leaves what a chat infers to configuration | §5's notes |
| ADR-0455 §7:2, §7:3, §8:1; ADR-0449 §8:1, §8:4, §8:5; ADR-0383 §7:5 | Applied: two cases added to §7:2's test, as §7:3 has it | §6:1 |
| ADR-0448 §7; ADR-0449's row U2; ADR-0383 §7:4 | Read: row Y2 sits beside the owner's open question; nothing answers it | §6's note |
| ADR-0455 §5:1 and §5's note; ADR-0449 §8:3, §8:4; ADR-0454 §3:4, §2:2; ADR-0338 §7:10 | Read: each in the one way §7 states | §7 |
| ADR-0449's Words, §5:1, row U5b; ADR-0412 §4:2; ADR-0394 §2:3 | Applied: the kinds, and the built test over a task block's live part; U5b stays true | §7:4 |
| ADR-0454 §4:2 and §4's note, §7's W1 and W14, §8's row W1 | Read: row Y4 | §9 |
| ADR-0420 §8's note, §19's first and fifth questions; ADR-0417 §3:7 | Read: row Y3 | §9 |

**Why these records, and no others.** ADR-0082 §1's test, clause by clause:

- A reader holding ADR-0452 §4:3 alone would bind the write checks of a work whose activation was
  not minted to a sight naming an activation, which no producer's sight can, and which §4:1 and
  ADR-0455 §3:3 do not; ADR-0455 recorded §4:3 as applied and wrote no record for this case. And one
  holding it alone would make every spawn's step through the writing sight, past the work's `covers`
  bound, which §4:2 does not where the spawn names, or replaces a task waiting on, a task that sight
  does not hold.
- A reader holding ADR-0455 §3:3 alone would keep every code but the two write checks from the
  writing sight, which §5:4 does not for the Task Manager's zone.
- A reader holding ADR-0420 §6:6 or ADR-0369 §10:6 alone would leave no answer that reflects a record
  the work's sight does not hold, which §4:7 does for the claim's `ALREADY_DONE`.
- Those take partial supersessions on their status lines and in dated notes.
- A reader holding ADR-0442 §12's table and note alone would remove the ask's reading of the mode,
  the mode's carriers and `owner_records` where a rebuilt scope stops carrying it, which ADR-0449
  §6:1 and §7:2 and §3:1 here keep. A reader holding ADR-0454 §7's note on W10 and §8's row alone
  would expect PI-b3 to end the disagreement at the spawn and the zone to be read through the
  work's sight, which §5:3 and §5:4 do not. Those texts
  are unmarked and supply no obligation (ADR-0089 §3:1); they state as fact what marked clauses
  make false, so they are amended under ADR-0070 §1 in dated notes, changing no decision, and no
  status line takes a qualifier for them (ADR-0082 §2).

**What takes no record, and why.** ADR-0455 §6:6's note and its amendment of ADR-0442 §12's third
row say what the counts become and name no change (§2's note). ADR-0420 §6:6 and ADR-0369 §10:6
take records for §4:7 alone; §4:2 and §4:5 add nothing to them. ADR-0340 §6:1 stays true under §5:3.
ADR-0454 §2:1 stays true: it speaks of a person-model store bound to a work's sight, and §5:4 reads
through the writing sight; what that costs is §5's note. ADR-0420 §6:3 and §6:6 and ADR-0369 §10:6
take no record for a task's bare clock time (§5's note on the remainder). ADR-0383 §7:4 and §7:7 stay true under
§5:1 and §5:4. ADR-0449's row U5b stays true under §7:4. ADR-0454 §4's note already has such a field
render "as not set" from PI-b3; row Y4 states it against `main`. ADR-0455 §7:2's cases are added
under its own §7:3, which makes no sentence of it false; ADR-0455 recorded its own additions to
ADR-0449 §8:4 the same way, with no record on ADR-0449. ADR-0420 §8's note states row Y3's outcome
as it is. ADR-0449 §8:3 and §8:4 read one way (§7:2). **What was searched**: ADR-0455 and ADR-0449
whole; ADR-0442 §3 to §9, §12 to §14; ADR-0452 §4 and its header; ADR-0454 §2 to §4, §6 to §8 and
§10; ADR-0456 §3, §4, §8 to §12; ADR-0420 §6, §8's note, §12, §19 and §20; ADR-0383 §7; ADR-0340's
Authorization, §3:3, §4:3 and §6:1; ADR-0369's Authorization and §10.

### 13. What this decision leaves to others

- **The coordinator**: §8's duties.
- **PI-b3b's change**: every name, module and test; what §7 leaves to it.
- **PI-b3c's change**: ADR-0455 §6:6's count of the privacy ground, beside §2:2's.
- **The last lane**: `CutMode`, the counts §2 leaves and §3's readers (ADR-0442 §12:2).
- **The owner**, through the coordinator: §8's two set-asides; and, as the merged decisions already
  leave to them, ADR-0420 §19's first question, the deploy's setting of the profile's viewers, which
  the owner's word of 2026-12-15 leaves a task's zone to, and the viewers a command's write
  which ends row Y4 for a field set so; and its fifth, whose *Adding a common provider later
  hides every earlier default-chat record from the default chats* row Y3 states by condition.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 14. Whose each point is

**The owner's words**, of 2026-12-15, each to a question the coordinator asked, quoted exactly:

- To “Reminder times where the chat cannot see your time zone. Showing times in your zone, as you ruled, lets that chat's providers work out roughly which zone you are in, even though your zone setting is hidden from them. Keep times in your zone there? My pick: yes, and at deploy set your zone so the common providers may see it, which removes the question.”, the owner: “Don't worry about the reminder times, if the design works out than future configurations can be made, it doesn't necessarily need to be perfect now, does that make sense. Essentially, if the design works, this is a configuration problem, which can be done later. Build for the future state”
- To “Safety refusals that reveal something exists. Your no-trace rule says a hidden record leaves no sign. Three safety checks can leave one: 'an identical request is already waiting', 'this was already done', and the limits on pending reminders. Dropping them would let the same message be sent twice or a duplicate request pile up. Keep these refusals as a stated exception to no-trace? My pick: yes.”, the owner: “Whatever you think”

**Each rule is the coordinator's ruling**:

- Of 2026-12-12, as given with this decision's brief, and verified by its lane against the merged
  text and the code: the counts (§2), with the lane's reach to `would_rerun` and
  `rerun_beyond_audience`; `owner_records` (§3), with the lane's reach to the ask's reading of the
  mode and the mode's carriers, which follow from ADR-0449 §6:1; the writing sight of a work whose
  activation was not minted (§4:1); the links stage, recorded as row Y2 with a case added under
  ADR-0455 §7:3; a provider added later, recorded as row Y3 with no rule; "not set", recorded as row
  Y4; the builder's readings (§7:1 to §7:3), §7:1 and §7:2 ruled from their text and the rest left to
  the lane; and §8's duties.
- Of 2026-12-12, during the lane: row Y2's starts accepted as ADR-0449 §8:1's outcome until §8:4's
  test passes (§6:2); and a spawn's replace and wait, first given as ADR-0452 §4:6's acceptance
  extended, on the condition that neither clause it would supersede records an owner's ruling in
  that limb, then, the lane finding that ADR-0369 §10:6 does, withdrawn and given anew as the replace
  and the wait read through the work's sight, with the lane's correction that nothing is then
  written twice.
- Of 2026-12-15, on a pre-review of this decision's draft, given anew or new: the spawn's whole step
  through the work's sight where it names, or replaces a task waiting on, a task that sight does not
  hold (§4:2 to §4:4), the pre-review having found the wait's answer reflecting an unheld task's
  state and a pre-read answering ahead of the claim; a held task's fields (§4:5, §4:6); the card
  through the work's sight (§5:1, §5:2), the pre-review having found the draft's ground false
  (ADR-0383 §7:4); a task's zone kept the person's (§5:3), first given pending the owner, the pre-review having
  found the draft's row Y1 against ADR-0340 §6:1, the owner's ruling; the built test over a task
  block's live part (§7:4, §7:5); §4:2's ending; and §8's duties on the standing set-asides of
  ADR-0369 §10:6.
- Of 2026-12-15, on the owner's two answers: §5:3 as the rule for PI-b3b, the coordinator's reading
  of the first, with what a chat can infer from a rendered time left to configuration; and §4:7, the
  coordinator's pick under the second, the claim's `ALREADY_DONE` kept with the equal request and
  the pending limit, the answers the question named, the chain limit staying on ADR-0452 §4:6 alone,
  and that pick no release from ADR-0369 §10:6 for any other answer, nor a keeping of `main`'s answer
  to a call claimed through the work's sight (row Y12).
- Of 2026-12-15, on a second read of this decision's draft: §5:4 as an exception for that one read,
  confirmed; §5:5, no rendering naming the zone where the work's sight does not hold its part, the
  question put to the owner having been of rough inference and not of the zone named outright; §5:6's
  tests; row Y12 and §6:1's third case, recorded and not mended; and the wording of §4:4, §4:7 and
  §7:4.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and
the notes; §5:4's choice of the writing sight for the zone's read, as the one that keeps `main`'s
outcome with every read bound; the stop's account (§6:1's second case, row Y5), found by this lane;
§7's table of kinds; §9's rows and their marks; §11's endings; and §12's account of why each record
is owed and in which form.

## Consequences

- PI-b3b can be briefed against merged text for its counts, the readers it keeps, a spawn's step, a
  task's fields, the card, the zone, a task block's live part and the reads after the ask, each
  pinned by a named test.
- **What a person would see**, were `main` deployed between PI-b3b's merge and ADR-0449 §8:4's test
  passing with providers in the group (it is not, ADR-0417 §9:5), beyond ADR-0449's and ADR-0455's
  Consequences: a default chat that starts new stories where an earlier one would have grown; a
  default chat that says the person has not set a field the person set, beside a task listing that
  names the zone it says is not set, until the zone's viewers are configured; a stop there that accounts for no task the stopped work set; a
  default chat that cannot replace or wait on a task it set, its spawn refused as naming no task;
  and, after a provider is added, a default hub chat whose earlier messages are no longer in its
  window. Each is done or seen from a sensitive chat or the owner's own sight.
- **Revisit** when the profile's viewers are configured at deploy, if the owner ends either set-aside §8 names sooner,
  or if a read or act not in ADR-0455 §7 or §6:1 here is found to reach ADR-0449 §8:1's records.

## Alternatives considered

- **The counts left to PI-b3c (for §2).** ADR-0455 §6:6 rules the privacy ground's count alone, and
  a count over a removed mechanism would leave a reader of it, against ADR-0420 §12:1.
- **The counts kept over every kind until the last lane (for §2).** They would count by a people
  limb no stage applies, and read as what the deciding mode keeps back, which it no longer does.
- **ADR-0452 §4:3 read as written for an unminted work (for §4:1).** No sight of a producer's reader
  names an activation, and a work's sight cannot be made for a work with none.
- **ADR-0452 §4:6's acceptance extended to the replace and the wait (for §4:2).** The answer would
  carry a trace of a task the `covers` bound leaves out, and accepting it would set aside ADR-0369
  §10:6 in *nothing marks, counts or names it*, which rests on an owner's sentence (§10). The ground
  first given against the reading taken, that the earlier task would stand beside a second that
  fires twice, does not hold: the spawn is refused whole before anything is written, and a second
  task follows only where a model spawns again with no `replaces`.
- **A pre-read that refuses ahead of the store (for §4:2).** It answers before the claim, so a repeat
  of a written replace is told no such task where `main` answers `ALREADY_DONE`, and a stopped
  spawner a reason where `main` stops it; and, kept beside a wait check on the writing sight, it
  leaves that check's answer depending on an unheld task's state.
- **The replace and the wait read through the work's sight inside the store's step (for §4:2).**
  `decide_task_write` reads one bound store's tasks for every check, so it would need a second
  sight in a Protocol member's call.
- **Acting's claim read through the writing sight (for row Y12, not ruled).** It would not by itself
  keep `main`'s answer: the match is the activations of the stories the work is in, read through the
  work's sight, and the later work joins no story of the earlier one (row Y2), so the earlier
  activation is not in the match whatever store the claim is made through; it would also take a
  record on ADR-0455 §3:3. Row Y12 ends with the test that has the later work hold both.
- **The zone named where the work's sight does not hold its part (for §5:5).** The rendering would
  print the part's value, which the owner's word, asked of rough inference, does not reach.
- **The claim's backstop read through the work's sight (for §4:7).** It would leave no trace, and let
  an effect already done run again where its record is one the work's sight does not hold.
- **The card kept on the writing sight's store (for §5:1).** The work's sight already holds the
  request its activation asked (ADR-0383 §7:4), so the writing sight would have a reader ADR-0455
  §3:3 does not name, for nothing.
- **A task's zone read through the work's sight (for §5:3).** In a default chat with providers it
  renders a task's times in the system's zone against ADR-0340 §6:1, the owner's ruling, and splits
  a rule's first occurrence from the rest.
- **The zone read unbound, as the push reads it (for §5:4).** It takes a record on ADR-0383 §7:7, and
  shows a zone `main` does not where a fault left the part at privacy no one.
- **The `covers` bound over a task block's live part (for §7:4).** No bound store returns it, so the
  bound cannot hold it, and a work with no sender would be shown a running activation below its
  floor where `main` keeps the account back.
- **ADR-0449 §8:3's pins as §8:4's test marked as an expected failure (for §7:2).** It passes on any
  failure, a broken fixture among them, and pins no outcome as it stands.
- **The selector bounded by when an episode occurred (for §7:1).** An episode can occur before the
  first choice and end after it, which the first choice could not have held.
