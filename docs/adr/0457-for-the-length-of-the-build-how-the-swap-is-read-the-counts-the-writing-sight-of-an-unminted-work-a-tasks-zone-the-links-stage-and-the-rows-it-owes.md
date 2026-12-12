# 457. For the length of the build, how the swap is read: the counts, the writing sight of an unminted work, a task's zone, the links stage, and the rows it owes

- Status: Proposed
- Date: 2026-12-12
- Scope: lane PI-b3b, the swap (ADR-0455 §2:3), and what its change does that ADR-0442 §14's,
  ADR-0449 §9's, ADR-0452 §9's, ADR-0454 §7's, ADR-0455 §9's and ADR-0456 §9's rows do not name,
  holding for the length of the build alone, each point until the moment §11 names for it. It
  states its status and scope (§1); the counts (§2); the readers of the mode that stay (§3); the
  write checks of a work whose activation was not minted, and a spawn's replace and wait (§4);
  the card a request is posted with
  (§5); a default chat with providers, and what more it stops reaching (§6); the readings a
  builder would otherwise guess (§7); what the coordinator owes (§8); what changes against
  `main` (§9); why the replace and the wait are read through the work's sight (§10); what ends when (§11); earlier decisions
  (§12); what it leaves (§13); and whose each point is (§14).
- Authorization: the coordinator's rulings of 2026-12-12, given to the lane that wrote this
  decision, which the coordinator assigned 0457, nine with its brief and three more during the
  lane, one of them given on a condition this lane found unmet (§14). The work is owner-directed
  and under no milestone, by the owner's direction of 2026-12-06 that the one build needs none. No
  owner ruling is recorded here and none was asked; one owner sentence is quoted, from ADR-0369's
  Authorization, as the reason §4:2 takes the reading it takes (§10). **Every rule below is the coordinator's
  ruling, and every wording this decision's own** (§14).
- **A decision only.** It changes no Protocol member, type, field, store, stored shape, wire frame
  or code, and fixes no member's documented meaning. It reads what ADR-0442, ADR-0449, ADR-0452,
  ADR-0454 and ADR-0455 leave open for PI-b3b, records the outcomes of that change no merged row
  names, and reads ADR-0455 §3:3's fence on the writing sight, which PI-b3a builds against
  `core`'s `Sight`; so it takes the architecture review.
- **Partially supersedes**, for the length of the build: ADR-0452 (§4:3, in *a sight of those
  bounds and its activation*, for a live work whose activation's identifier was not minted; and in
  *its replace and its wait*, which from PI-b3b are read through the work's sight) (§12).
  It **amends** the unmarked text of ADR-0442 (§12's table, its first, second and seventh rows,
  and §12's note on `owner_records` and a view's posture) (§12). It amends nothing else.

## Context

ADR-0455 §2:3 gives lane PI-b3b the swap: the `covers` bound in the work's sight and in the sight
a live work borrows, and, in the same change, the replacement of the floor keeping over what a
bound store returns, with ADR-0449 §5, ADR-0420 §6:1 to §6:6, §6:11 and §4:12, ADR-0442 §4, §6, §7,
§9:1 and §12:2, ADR-0449 §7:1, §8:1 and §8:3, ADR-0452 §4:3 to §4:6, §6:4 and §8, ADR-0454's *from
PI-b3*, and ADR-0455 §4, §5, §7 and §8. A brief for that lane drafted on `main` `9d55f2b57`, with
its drafter's notes, found merged clauses that pull apart for it, outcomes that move against
`main` with no merged row, and points a builder would have to guess. ADR-0442 §16:1, ADR-0449
§12:1, ADR-0452 §11:1, ADR-0454 §10:1, ADR-0455 §12:1 and ADR-0456 §11:1 bar citing them for a case
their rows do not name. The coordinator ruled each point and one more found in PI-b3a's lane; the
lane writing this decision checked each ruling against the merged text and the code, and searched
for more of the same kinds (§14). ADR-0449, ADR-0452, ADR-0454, ADR-0455 and ADR-0456 did the same
for earlier lanes.

**As read**, on `main` at `9d55f2b57`, and on PI-b3a's branch (core/the-covers-bound-documented,
PR #4166) at `9904c22cc`, which sat on `9d55f2b57`. PI-b3a has merged since, `main` at `34b8d1716`,
its code and tests that branch's tree and one further commit changing docstrings alone (*read*,
`git diff`); so what this decision cites "on PI-b3a's branch" stands on `main` there. Each fact is marked *read* (from
the text or the code), *evaluated* (by running `core`'s pure functions on `main`), or *not driven*
(no run through the engine or the composition root establishes it).

- **The counts.** While the mode counts, `cut_counted` writes, as a work's cut is taken, how many
  first-pass blocks the cut would keep back by the floor keeping's people test, by kind (`below`),
  and whether the work would have re-run on it (`would_rerun`, `TakenCut.first_pass_below`);
  `run_counted` writes, at each later run and at a digest, how many of the run's blocks the cut, or
  a work with no sender's floor, would keep back, by kind; `counted_run`, `counted_round`,
  `counted_digest` and `_fetches_counted` call them. `grounds_cut_counted`, the voices' ground's
  event, writes `rerun_beyond_audience` from `TakenCut.first_pass_below` too. Each count reads
  `kept_back` or `fetch_kept_back` over every kind (`_by_kind`). *Read.*
- **The mode's readers beyond the keeping.** `ask_answers` answers only where the mode decides;
  `pass_owner_records` gives `owner_records` true where it decides and from the posture where it
  counts; `story_visibility` gives a story's notes and summary the posture where it decides and
  `owner_records` where it counts; `PhasePath.attach_cut_mode` and `StoryReads.attach_cut_mode`
  carry the mode to the keeping, `ChosenBy` (`shown_chosen_by`), the posture and the counts.
  *Read.*
- **A work whose activation was not minted.** `admit_channel` mints an activation's identifier
  through its `id_factory` and holds none where that factory fails or gives text that is not
  canonical UUID4 (`_metadata`, `activation_capture_degraded`). The readers' inputs are admitted
  with an identifier already minted, by `Engine._chat_activation_id`, which falls back to a fresh
  UUID4 where the engine's factory fails, and an approve's and a task's work by the identifier the
  engine holds; only an informational event's work is admitted through the engine's factory
  itself, whose default is `_uuid`, and the composition root passes none. Such a work's phases
  claim under a stand-in identifier (`Engine`'s event pass, `begin_event`). Spawn is offered only
  to a person's work started from a conversation, the line or the Task Scheduler (`Engine._scheduling`,
  `SPAWNING_KINDS`); a request is asked only by a person's work (`PhasePath._asker`); an event's
  work is for whoever its connection names and carries no authority (`orchestration/work_facts.py`).
  On PI-b3a's branch `ActivationState._see` makes, for such a work, its sight and its writing sight
  each by `Sight.of_unminted_work(requesters, senders, had=had, covers=None, ask_answered=False)`,
  which makes `Sight.of_producer`'s bounds met with the bounds by requester and by sender of the
  sight it had, with `SightReader.PRODUCER` and no activation; for a minted work, by `Sight.of_work`
  with the same two inputs; and `writing_sight()` in `orchestration/activation_state.py` is read by
  `ApprovalCalls._writing` and `TaskManager.spawn`. *Read.*
- **The card.** `ApprovalCalls.run_claiming` writes a request through the plan store
  `ApprovalCalls._writing` binds, then hands the same store to the card poster
  (`ApprovalCalls._card`, `CardPoster.post`). `TelegramCards.post` builds the card's text from the
  request in hand and the card's facts (`card_text`, `card_notice`), sends it, and through that store
  makes one call, `record_approval_card` on that request (`TelegramCards._recorded`), whose answer
  it does not read; its later edits read the plan store it was built with (`TelegramCards.refresh`),
  not that one. A plan store that does not hold the request refuses `record_approval_card` ("the
  store holds no such request", `PlanStore.record_approval_card`). *Read.*
- **A task's zone.** `TaskManager.zone_of` reads the person's zone through the person-model store
  bound to the work's sight (`PersonZones.of`), and the hub's zone where that store gives none; the
  spawn reads a local instant, and computes a rule's first occurrence, in it (`spawn_when`,
  `_rule`); the spawn's read-back, a listing, a cancel's description and a stop's account of what
  is still live render in it (`read_back`, `TaskManager.listing`, `ScheduledTaskCalls._cancel`,
  `TaskManager.still_live`). A rule that names no zone stores none and follows the person's
  (`_rule_of`), and the Task Scheduler's push computes each later occurrence in the person's zone
  read unbound (`PersonZones.outside_a_work`, `rule_push`). A rendering of an occurrence computed in
  a zone other than the one it is rendered in adds that it "comes at" the rule's time in that zone
  "and the ones after it at" that time in the rendering's zone (`_elsewhere`). *Read.*
- **The links stage.** `StoryLinksStage.record` reads and writes through the story and memory
  stores bound to the work's sight: a link names a story (`_Writes.link`), and an earlier episode in
  no story the sight holds is started in a new story, refused `unknown_activation` where the memory
  store bound to that sight holds no record of it (`_Writes.start`, `unknown_activation`); a start
  holding the work's own episode alone is written; a story started carries the work's say and level
  converted at its placement, taken with the activation's score (`_started_score`, `converted_score`).
  Understanding's candidates are read through the same sight (`StoryCandidates.assemble`). *Read.*
- **A person block's re-read.** `Engine._person_block` assembles the block once
  (`person_block_assembled`), through `PersonBlocks.assemble` with the work's `ChosenBy`
  (`shown_chosen_by`) and its start test, and lifts the start test's verdict once the ask has
  answered (`PersonBlock.lifted`), which returns the block itself where the start test left nothing
  out (`PersonBlock.chosen` is `None`). *Read.*
- **A record a tool or a reader mints.** A `SemanticMemory` is minted by `tools/web_search.py`,
  `tools/forecast.py`, `readers/files.py` and `readers/calendar.py`, and no store holds one
  (`SemanticMemory`'s docstring); its block's people are anyone whatever it carries (`people_of`,
  its `SemanticMemory` case). *Read.*
- **Covering when a provider is added.** A record whose viewers are the owner and three entities
  covers a privacy of those four and not one of those and a fifth; one at anyone covers both; one at
  the owner alone covers neither (`viewers_cover`). *Evaluated.*

**Words** are ADR-0420's, ADR-0442's, ADR-0449's, ADR-0452's and ADR-0455's: the ceiling, the
starting privacy, the cut's privacy, the `covers` bound, the floor keeping, a block no bound store
returns, a default chat with providers, the writing sight, the build, the last lane; and
**PI-b3a**, **PI-b3b** and **PI-b3c** are ADR-0455 §2's. A work **whose activation was not minted**
is one `admit_channel` admitted with no activation identifier. **The three kinds** are `BlockKind`
`work`, `result` and `evidence`, the kinds no bound store returns (ADR-0449's Words). A bare
section reference, such as §2:1, is to this decision.

## Decision

We will read PI-b3b's swap as removing the counts over every kind but the three; keep every other
reader of the mode as built; read ADR-0452 §4:3 for a work whose activation was not minted through
the writing sight ADR-0455 §3:3 makes it, and a spawn's replace and wait through the work's sight; hold the card poster to the one write the writing sight
serves; record a task's zone, the links stage, a provider added later, a field rendered as not set
and a stop's account of what is still live as outcomes against `main`; add two cases to ADR-0455
§7:2's test; settle the points a builder would otherwise guess; accept a story started on each
default-chat work as ADR-0449 §8:1's outcome; and say what the coordinator owes, what is left for
a ruling, and when each point ends.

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
> three kinds alone and counts nothing of any other kind; and every other reading of
> `TakenCut.first_pass_below`, `grounds_cut_counted`'s `rerun_beyond_audience` among them, reads
> the three kinds alone.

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
ground not yet built; read over the three kinds, they count what the keeping that stays would do.

### 3. The readers of the mode that stay

> **Normative.** PI-b3b keeps as built `ask_answers`' and `Engine._recorded_and_cut`'s reading of
> the mode (ADR-0449 §6:1), `pass_owner_records` and `owner_records` at every reader save
> `search_connections`, the story view's posture (`story_visibility`), `ChosenBy` and
> `shown_chosen_by`, and the carriers of the mode to them (`PhasePath.attach_cut_mode`,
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

### 4. What the write checks read through

> **Normative.** For a live work whose activation was not minted, ADR-0452 §4:3's checks read
> through a plan store bound to the writing sight ADR-0455 §3:3 makes for it, `Sight.of_unminted_work`
> handed no privacy, which names no activation, and answer as they answered through the sight
> `main` gave that work (`Sight.of_producer`'s bounds met with those of the sight it had).

**Why the supersession.** ADR-0452 §4:3 reads the checks "through a plan store bound to a sight of
those bounds and its activation". ADR-0455 §3:3, merged after it, makes the writing sight of such a
work by `Sight.of_unminted_work`, whose reader is the producer's and which "names no activation"
(ADR-0455 §3:1), and records ADR-0452 §4:3 as applied. No sight of a producer's reader can name an
activation (`Sight`'s validator, `Sight.of_unminted_work` refusing a `had` that names one; *read*,
on PI-b3a's branch), so a builder holding ADR-0452 §4:3 alone could not build the writing sight
ADR-0455 §3:3 asks for. §12 records §4:3 superseded in that phrase for that work alone.

**What the checks answer for it, as read.** In production composition no work is unminted: the
readers' identifiers fall back to a fresh UUID4, and the event pass's factory is `_uuid` (the
Context). Where an engine is built with a failing factory, only an informational event's work is
unminted; spawn is not offered to it (`SPAWNING_KINDS`); it asks for approval only where its
connection names a person, so that it is a person's work (`persons_work`), and whether
`request_approval` is offered to an event's work was not traced. Where it asks, its writing sight
holds the bounds `main`'s sight for it held, and no `covers` bound, so the check answers as on
`main`. Row Y7.

> **Normative.** From PI-b3b, a spawn's replace and its wait are read through the work's sight, its
> `covers` bound among its bounds: where the task it replaces, or a task it waits on, is one that
> sight does not hold, the whole spawn is refused before anything is written, in the words a task
> never written is refused in (`UNKNOWN_TASK` for the replace, `INVALID_WAIT` for the wait, as
> `decide_task_write` answers them), and nothing of that task is in the answer, the read-back or a
> refusal's reason: not its places, its parent, its state, whose spawn it was or what it waits on.

> **Normative.** §4:2 leaves on the writing sight, as ADR-0452 §4:3 and §4:6 have them, the write
> itself, the equal request already waiting, the chain and pending limits, and, for a replace of a
> task the work's sight holds, the check that the replacement waits on each task the replaced one
> still waits on.

> **Normative.** PI-b3b pins §4:2, on the fixture ADR-0452 §4:5 names, by a test in which a
> default-chat work with providers names a task at the owner alone in `replaces` and, in another
> spawn, in its wait: each is answered as for an identifier never written, and nothing is written.

**How it is built, as read.** `decide_task_write` decides the replace, the wait and both limits in
one step over the tasks the bound store holds (`InMemoryPlanStore._schedule`, its `_held_tasks`), so
one store bound to one sight cannot read the replace through one sight and the limits through
another. `TaskManager.spawn` can: before it writes, it reads the task the spawn replaces and each
task it waits on through the plan store bound to the work's sight (`TaskManager._work_plans`,
`PlanStore.scheduled_tasks`), and refuses where any is not held; then it writes, as on PI-b3a's
branch, through the plan store bound to the writing sight, whose step decides the rest. No Protocol
member changes. A task the work's sight holds keeps its score, so the two reads cannot disagree on
it but by its removal between them, which the write step answers `UNKNOWN_TASK` as built. *Read, on
`main` and on PI-b3a's branch, whose `spawn` changes only the sight it writes through; not driven.*

**The words equal a task never written.** A replace naming an identifier the store holds no task
for is refused `UNKNOWN_TASK` ("the Task Scheduler holds no such task", `_replace_refusal`); a wait
naming one is refused `INVALID_WAIT` (`_wait_allowed`, its words "it waits on a task that is not the
person's or not held, ..."). So §4:2 answers a task the work's sight does not hold with the same
words, for each limb. Where a task the work's sight holds is replaced and it waits on a task the
sight does not hold, §4:3's check refuses the replacement `INVALID_WAIT` unless it names that task,
which §4:2 refuses in the same words; where that task was never written, `_wait_allowed` counts it
not ended and answers the same, so the answer is the one a task never written gets. A listing that
shows the held task's waits names that task's identifier (`TaskEntry.waits_on`), which ADR-0420
§6:6, as PI-b3b builds it, leaves out (§8's points). *Read.*

**No merged clause needs the replace to see past the bound.** ADR-0452 §4:5's test asks a
default-chat work to ask for approval and spawn a task, with no replace; ADR-0449's rows U1 and U2
and ADR-0455's row X1 have such a work not shown, not listing and not cancelling the task. *Read.*

### 5. The card a request is posted with

> **Normative.** From PI-b3b, the plan store bound to the writing sight that a request is written
> through is used by the card poster for the one write that records the card on that request
> (`record_approval_card`), whose answer is shown to no person and no model; any other read or write
> a card's post makes goes through a store bound to the work's sight.

> **Normative.** PI-b3b pins §5:1 by a test on the fixture ADR-0455 §8:1 sets, in which a
> default-chat work's request is posted as a card and the card is recorded on it, and by a test that
> fails where the card poster calls any member of the store it is handed but `record_approval_card`.

**Why it stays within ADR-0455 §3:3.** §3:3 has the writing sight read "by the write checks ADR-0452
§4:3 names and the plan store they write through alone, and by no other code". The card poster
reads no record through it: it builds the card from the request in hand and its facts, and through
the store makes the one write that records the card on that request, discarding the answer (the
Context). That write is part of the request's write: the card is the request's own, and its record
carries the token its buttons name (ADR-0361 §4:10), by which a tap finds the request. Through the work's sight instead, in a default chat
with providers, the request, which the build scores at the owner alone (ADR-0452 §4:3's note), is
one the store does not hold, so `record_approval_card` would refuse it and the card would be posted
and left unrecorded, a tap on it answering nothing, where `main` records it. So the card's record
goes through the writing sight's store, and nothing else does. *Read; not driven.* Nothing the
poster shows a person or a model comes from that store, so no merged clause beyond ADR-0452 §4:5
and §4:6 is needed. Row Y8.

### 6. A default chat with providers, and what more it stops reaching

> **Normative.** ADR-0455 §7:2's test, as its §7:3 adds to it, also holds these cases, on the
> fixture its §8:1 sets, each a later default-chat work and records an earlier default-chat work
> wrote after being shown a story's view, another work's entry or a line window's message: it is
> shown the story the earlier work started and its links stage links its episode into that story,
> starting none; and its stop of the earlier work, running, accounts for the tasks the earlier work
> spawned that are still pending.

> **Normative.** For the length of the build it is accepted, as ADR-0449 §8:1's outcome, that a
> default-chat work with providers whose understanding proposes a start writes a story at the owner
> alone that no later default-chat work is shown, so such works may each start a story where `main`
> grows one (row Y2); it ends when ADR-0449 §8:4's test passes, §6:1's first case among it.

**Why they occur.** Each reads or writes through a store bound to the work's sight, which from
PI-b3b carries the `covers` bound of the owner and the providers' entities, while each record named
was written at a privacy of the owner alone (ADR-0449 §8's list): the links stage through the story
and memory stores bound to that sight (`StoryLinksStage.record`), so a story the bound leaves out is
neither a candidate nor written to, a write to it answered as one to a story never written (ADR-0383
§7:5); a stop's account through the plan store bound to that sight (`TaskManager._below`, read by
`TaskManager.still_live`). *Read; not driven.* ADR-0449's row U1 lists a story the earlier work
started, and a task it spawned, as not shown; neither row names the link not made or the stop's
account, and ADR-0455 §7:3 has "A kind of read or act found later to reach §8:1's records through a
work's sight adds a case to §7:2's". The owner still makes each from a sensitive chat at the owner
alone, whose `covers` bound the owner alone is, and sees every story and task on the owner's own
sight (ADR-0455 §7's note). Rows Y2 and Y5.

**What the links stage does instead, as read.** Understanding is shown no candidate of the story
the bound leaves out and no episode of the earlier work (row U1), so it may propose no link, or a
start: a story holding its own episode, and any earlier episode its sight holds. A start is written
at the work's say and level converted at its placement, taken with the activation's score, whose
privacy in a default chat with providers is the owner alone (ADR-0449's row U1, *a story or note it
started*), so no later default-chat work sees it either. **Where understanding proposes a start on
each such work, each default-chat work with providers starts a story of its own, and none links into
another's, where `main` would hold one story growing**; whether a model proposes a start where it
is shown no story is the model's (*read*; not driven). §6:2 accepts it as §8:1's outcome, and
§6:1's first case is the test that shows it ended: ADR-0455 §7:3 gives a case for a kind of act
through a work's sight, which a link is, where ADR-0449 §8:5 adds a record for a source of §8's
list, which the link is not.

**Beside it, no rule.** Within one work, a story it started is not among what its activation holds
as its own (ADR-0383 §7:4), so ADR-0449's row U2 has its later note refused; across works, row Y2
has its later link not made. Both sit on the question ADR-0448 §7 leaves, whether a work holds a
story it made, "The coordinator's to bring to the owner if a use needs it" (as ADR-0455 §12 quotes
it). Nothing here answers it.

### 7. The readings a builder would otherwise guess

> **Normative.** ADR-0455 §5:1's episode that "ended after the first choice was made" is one whose
> processing record's end (`EpisodicMemory.processing_record`, `EpisodeProcessingRecord.ended_at`)
> is later than the first choice's moment; an episode the selector returns with no processing record,
> or with one not ended, is admitted to the second choice only where the first choice held its id.

> **Normative.** ADR-0449 §8:3's pins are tests that each assert §8:1's outcome as it stands, one
> for each record ADR-0449 §8:4 and ADR-0455 §7:2 name, each passing on PI-b3b's head and marked in
> its docstring as holding until the test §8:4 names passes; none is that test marked as an
> expected failure.

> **Normative.** The person block ADR-0454 §3:4 reads once more at the re-run's start is assembled
> by `PersonBlocks.assemble`, or what PI-b3b gives that role, through the re-run's sight, with the
> `ChosenBy` the work's state holds and no start test, so that `PersonBlock.lifted` returns it
> unchanged; it replaces the block the state held, it is assembled at no join, and the pinned
> memories it holds are those the work is then shown (`ActivationState.gave_person_memories`).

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
- **A record a tool or a reader mints** (`BlockKind.MEMORY` for a `SemanticMemory`): its people are
  anyone whatever it carries (`people_of`), so no people limb keeps one back on `main`, and removing
  that limb over the kind moves nothing (*read*). Every other block of the kind is a stored
  `Memory` a bound store returns (the person block's pins, recall's and planning's memories, a
  digest's records, *read*). No such record carries a people set narrower than anyone, so no record
  of it is kept from a pass by the `covers` bound that the people limb kept on `main`.

### 8. What the coordinator owes

Duties, not rules:

- **Before any deploy:** row Y1 fixed or ruled, with #4151; rows Y1, Y2, Y3 and Y4 told to the
  owner as outcomes they can overrule, Y1 with its first-against-later split and that a task may
  fire at a time its read-back did not state, Y2 as each default-chat work starting a story at the
  owner alone that no later default-chat work is shown, where `main` grows one, Y3 as ADR-0420
  §19's fifth question already left to the owner; §6:1's cases passing through the real
  composition with ADR-0449 §8:4's test and ADR-0455 §7:2's, the second default-chat work shown the
  first's story and linking its episode into it, starting none, among them; and row Y6 told to the
  owner as an outcome they can overrule, with the second task a model may then spawn.
- **Before PI-b3b is dispatched:** its
  brief told §2's counts, §3's readers, §4:2's replace and wait and its test, §5's card and its tests, §6:1's cases, §7's readings and the
  rows of §9.
- **Points for PI-b3b's brief**, not rules: the rows of §9 by condition, each pinned by a test named
  for its row; the two sights in the spawn's step, the replace and the wait read through the work's
  sight before the write, the write through the writing sight's store (§4:2's note); §4:3's test; a
  listing leaving out a waited task's identifier its sight does not hold (ADR-0420 §6:6); the card's
  two tests (§5:2); §6:1's cases among ADR-0449 §8:3's pins (§7:2); that the
  links stage and `TaskManager.still_live` read through the work's sight and are changed by none of
  its code; that `writing_sight()` reaches the card poster through `ApprovalCalls._card` and no other
  path; and PI-b3a's names as merged, not as this decision cites them.
- **Points for PI-b3c's brief**: §2:2's voices' counts, to which ADR-0455 §6:6 adds the privacy
  ground's; and that §2:1 has `TakenCut.first_pass_below` read the three kinds alone.
- **Points for the last lane's**: §2's counts and §3's readers go with `CutMode` (ADR-0442 §12:2).

### 9. What changes against `main`

Each row is a case where what a model is shown, what a work does or writes, or what a person is
told, changes as PI-b3b lands, or does not though a reader might expect it to, in production
composition with one person admitted. Marked with one of: *only narrows what is shown*; *only
narrows what a work does*; *a task's times move*; *no change against `main`*; *test-only*.
"Listed" says whether a merged row lists it.

| Row | Case | `main` | From PI-b3b | Mark | Rests on | Listed | Fact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Y1 | A default-chat work with providers, the person's time zone a part its sight does not hold (a part at the owner alone a command wrote; a part a yes wrote while the build converts at a people set; a part written before a provider joined; not exhaustive), and a task it spawns, lists, cancels or a stop accounts for | Read, computed and rendered in the person's zone through the sight | A local instant read, a rule's first occurrence computed, and the read-back, a listing, a cancel's description and a stop's account rendered in the hub's zone; every later occurrence of a rule naming no zone computed by the push in the person's zone; a listing from such a chat then says the pending one "comes at" the rule's time in another zone "and the ones after it at" that time in the hub's | A task's times move: a rule's first occurrence and its later ones fall at the rule's time in two zones, so one of them comes at a time its read-back did not state | ADR-0454 §2:1; ADR-0449 §4:1; ADR-0340 §3:3, §4:3 | No: ADR-0454's W10 names the disagreement with the briefing, which ends at the spawn | Read, not driven |
| Y2 | A default-chat work with providers, and a story an earlier default-chat work started | Linked into, its episode a member | Not a candidate and not linked into; understanding may start a story of its own episode, at the owner alone, which no later default-chat work sees, so each such work may start a story at the owner alone where `main` grows one; whether a model proposes the start is not driven | Only narrows what is shown and what a work writes | §6:1, §6:2; ADR-0449 §8:1; ADR-0383 §7:5 | No: ADR-0449's U1 names the story not shown | Read, not driven |
| Y3 | A common provider added to the group after records were written, and a later default-chat work | Shown: the floor keeping reads people sets, entities left out | Not shown: every record whose privacy names the owner and the group's members as resolved when it was written and not the new one (the default hub chat's earlier person messages, a profile part set at those viewers; not exhaustive); shown as before: a record at anyone, and a record written since; not shown already: a record at the owner alone (U1, B1); a sensitive chat at the owner alone reads them all; removing a provider hides nothing | Only narrows what is shown | ADR-0420 §8's note and §19's fifth question; ADR-0449 §4:1 | ADR-0420 §8's note and §19's fifth question, as the owner's open question; no row | Covering evaluated; the records' stamps read; not driven |
| Y4 | A default-chat work with providers, and a profile field whose part its sight does not hold (W1's parts; not exhaustive) | Shown | Rendered as not set (ADR-0454 §4:2): the briefing says the person "has not set" the name, the name for the system, the address or the language, and the time zone sentence says the person has not set one, in understanding and planning; `place_named` unchanged, reading no `Person` for a work that is no person's | Only narrows what is shown; a model may ask the person again, and a ticketed set is ADR-0454 §5's write, row W14 | ADR-0454 §4:2 and §4's note | No: W1 says withheld, at PI-b2 | Read; planning's news on such a part not traced |
| Y5 | A default-chat work with providers stopping an earlier default-chat work that is running, and the tasks the earlier work spawned, pending | Listed as still live | Not listed | Only narrows what is shown | §6:1; ADR-0449 §8:1 | No: ADR-0455's X5 names an ended work's stop | Read, not driven |
| Y6 | A default-chat work with providers, and a spawn that replaces, or waits on, a task its `covers` bound leaves out (a task it spawned earlier in the same work, its identifier from that spawn's answer; an earlier default-chat work's task; not exhaustive) | Replaced, or waited on | Refused whole, nothing written, in the words a task never written gets; the earlier task stands; whether a model then spawns again with no `replaces`, leaving two, is not driven | Only narrows what a work does: a call `main` runs is not done; beside ADR-0455's X1 for a cancel | §4:2; ADR-0452 §4:3 as §12 records it | No | Read, not driven |
| Y7 | A work whose activation was not minted, and ADR-0452 §4:3's checks | Through `Sight.of_producer`'s bounds met with the sight it had | Through `Sight.of_unminted_work`'s, the same bounds and no activation | No change against `main`; test-only: no production work is unminted | §4:1 | No | Read |
| Y8 | A default-chat work's request, and its card on the line | Posted and recorded | Posted and recorded, through the writing sight's store | No change against `main` | §5:1 | No | Read, not driven |
| Y9 | An engine built in the counting mode, and the counts of the floor keeping | Over every kind | Over the three kinds; the voices' counts over every kind | Test-only: production decides (`app/composition.py`) | §2 | No | Read |

**Changes that move nothing shown:** §3's readers, kept; `owner_records` through PI-b3b; a record a
tool or a reader mints (§7's list); and the person block's re-read, the second windows and the
card's record against the readings ADR-0455 §5 and §5:1 here already state.

### 10. Why the replace and the wait are read through the work's sight

ADR-0452 §4:3 reads "its replace and its wait" against the writing sight, and its §4:6 accepts that
the checks' answers "may reflect a request or a task its `covers` bound leaves out" for the equal
request already waiting and the pending and chain limits alone, recording ADR-0420 §6:6 and
ADR-0369 §10:6 superseded in part for exactly them. Read through the writing sight, a replace or a
wait of a task the `covers` bound leaves out would be answered as `main` answers it, a trace of a
record left out that no merged clause accepts.

**What that answer would carry, as read** (on `main`, and on PI-b3a's branch). A replace or a wait
that takes is answered with the new task's entry (`TaskManager.described`, `TaskManager.entry`),
which carries, beside the new task's own instruction and times: the replaced task's places, which
the new task takes (`decide_task_write`, `places=replaced.places`), and its read-back names them;
the replaced task's parent activation (`parent=replaced.parent`), as `TaskEntry.parent`; and, for a
wait, whether the tasks it waits on have all ended, "When the tasks it waits on have all ended" or
"Now, since the tasks it waits on have all ended" (`read_back`, `_waits_ended`). One refused on that
task's account carries its reason (`_REFUSAL_TEXT`): "nothing of that task is pending", its state;
"this activation may cancel or replace only a task it spawned, ...", whose spawn it was; and "that
task is another person's".

**Why the trace is not accepted.** Accepting it would set aside ADR-0369 §10:6 in *nothing marks,
counts or names it* for it, and ADR-0369's Authorization ties §10:6 to an owner's sentence: "On
nothing resting on a model: “I thought the idea is that it doesnt tell because its filtered out of
the context, not because we rely on it?” (§10:6, §10:8)". That is not a coordinator's to set
aside, and earlier partial supersessions of the same limb do not make it so. Read through the work's
sight, a task the bound leaves out is answered as one never written, so §4:2 leaves no trace, keeps
ADR-0420 §6:6 and ADR-0369 §10:6 whole, and takes its record on ADR-0452 §4:3 alone, the build's own
clause.

**What it costs.** A default-chat work with providers cannot replace or wait on a task its `covers`
bound leaves out, its own earlier spawn among them, where `main` does (row Y6). The spawn is refused
whole before anything is written (`decide_task_write` refuses on `_replace_refusal`'s `UNKNOWN_TASK`
before any write), so the earlier task stands and no second is written; a second task, both firing,
follows only where the model then spawns again with no `replaces`, which is the model's (*read*;
not driven). The owner still replaces it from a sensitive chat at the owner alone, or by the
approvals and schedule acts on the owner's own sight.

### 11. What ends when

| Point | Ends |
| --- | --- |
| §2, §3 and row Y9 | With `CutMode`, at the last lane (ADR-0442 §12:2) |
| §4 and row Y7 | As ADR-0452 §4:4 ends §4:3, and at the latest the last lane |
| §5 and row Y8 | As ADR-0452 §4:4 ends §4:3, and at the latest the last lane |
| §6 and rows Y2, Y5 | When ADR-0449 §8:4's test passes, §6:1's cases among it (§6:2) |
| §7:1, §7:3 | With ADR-0455 §5:1 and ADR-0454 §3:4, at the latest the last lane |
| §7:2 | When ADR-0449 §8:4's test passes |
| Row Y1 | No merged clause ends it; it must be fixed or ruled before any deploy (§8), and it ends for a part whose viewers are set to cover the default chat (ADR-0420 §19's first question, ADR-0454 §10's command) |
| Row Y3 | Never by a lane of the build: ADR-0420 §8's own outcome, left to the owner (§19's fifth question) |
| Row Y4 | As ADR-0454 §8 ends §4; for a part whose viewers cover the default chat, once it is so set |
| §4:2, §4:3 and row Y6 | For an earlier default-chat work's task, when ADR-0449 §8:4's test passes, which has such a later work returned the task (*a task it spawned*), so held; for a task the same work spawned, as ADR-0455 §10 ends row X1 for one, with a decision that a work holds what it made or once the build no longer scores a task at a people set narrower than the cut's privacy; at the latest the last lane |

### 12. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersession on the status line of
> ADR-0452 and in a dated header note on it, and its amendments in a dated header note on ADR-0442
> alone, atomically with this ADR under ADR-0070 and ADR-0082, preserving their ratified bodies;
> the changes take effect on this ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0452 §4:3, in *a sight of those bounds and its activation* | **Partially superseded** for the length of the build, for a live work whose activation was not minted: through the writing sight ADR-0455 §3:3 makes it, which names no activation | §4:1 |
| ADR-0442 §12's table, its first row's *PI-b replaces: removed* for `ask_answers`, its second's for `PhasePath.attach_cut_mode`, `StoryReads.attach_cut_mode` and `Engine._recorded_and_cut`'s ask, its seventh's *save where PI-b's `LookUpScope` or story view no longer reads it*; §12's note, *where PI-b's rebuilt scope or view stops carrying them they go with it* | **Amended**: each stays with the one value production passes until the last lane | §3:1 |
| ADR-0442 §12:2; ADR-0420 §12:1; ADR-0449 §5:2; ADR-0455 §2's table, §6:6 and its note, and its amendment of ADR-0442 §12's third row | Applied and read: the counts over the kinds a bound store returns go with PI-b3b; no text says otherwise | §2 |
| ADR-0449 §6:1, §7:2; ADR-0445 §9:1 | Applied | §3:1 |
| ADR-0455 §3:1, §3:3; ADR-0442 §8:2; ADR-0449 §7:1 | Applied: the unminted work's writing sight | §4 |
| ADR-0455 §3:3; ADR-0452 §4:3, §4:5, §4:6; ADR-0361 §4:10; ADR-0383 §7:5 | Applied and read: the card's record is part of the request's write | §5 |
| ADR-0455 §7:2, §7:3, §8:1; ADR-0449 §8:1, §8:4; ADR-0383 §7:5 | Applied: two cases added to §7:2's test, as §7:3 has it | §6:1 |
| ADR-0455 §5:1 and §5's note; ADR-0449 §8:3, §8:4; ADR-0454 §3:4, §2:2; ADR-0338 §7:10 | Read: each in the one way §7 states | §7 |
| ADR-0454 §2:1, §4:2 and §4's note, §7's W1, W10 and W14, §8's row W10, §10; ADR-0340 §3:3, §4:3; ADR-0383 §7:8 | Read: rows Y1 and Y4; §8's *PI-b3 ends it at the spawn* stays true | §9 |
| ADR-0420 §8's note, §19's first and fifth questions; ADR-0417 §3:7 | Read: row Y3 | §9 |
| ADR-0452 §4:3, in *its replace and its wait* | **Partially superseded** for the length of the build, from PI-b3b: read through the work's sight, a task it does not hold answered as one never written | §4:2 |
| ADR-0452 §4:5, §4:6, §10; ADR-0420 §6:6, §20; ADR-0369 §10:6 and its Authorization; ADR-0449's rows U1, U2; ADR-0455's row X1 | Read: §4:2 keeps ADR-0420 §6:6 and ADR-0369 §10:6 whole, the latter resting on an owner's sentence; nothing needs the replace past the bound | §4's notes, §10 |
| ADR-0448 §7; ADR-0449's row U2; ADR-0383 §7:4 | Read: row Y2 sits beside the owner's open question; nothing answers it | §6's note |

**Why these records, and no others.** ADR-0082 §1's test, clause by clause:

- A reader holding ADR-0452 §4:3 alone would bind the write checks of a work whose activation was
  not minted to a sight naming an activation, which no producer's sight can, and which §4:1 and
  ADR-0455 §3:3 do not. ADR-0455 recorded §4:3 as applied and wrote no record for this case. And
  one holding it alone would read a spawn's replace and wait through the writing sight, past the
  work's `covers` bound, which §4:2 does not. Each takes a partial supersession on the status line
  and in a dated note.
- A reader holding ADR-0442 §12's table and note alone would remove the ask's reading of the mode,
  the mode's carriers and `owner_records` where a rebuilt scope stops carrying it, which ADR-0449
  §6:1 and §7:2 and §3:1 here keep. The table and note are unmarked and supply no obligation
  (ADR-0089 §3:1); they state as fact what those marked clauses make false, so they are amended
  under ADR-0070 §1 in a dated note, changing no decision, and the status line takes no qualifier
  for them (ADR-0082 §2).

**What takes no record, and why.** ADR-0455 §6:6's note and its amendment of ADR-0442 §12's third
row say what the counts become and name no change (§2's note). ADR-0420 §6:6 and ADR-0369 §10:6
stay whole under §4:2, so neither takes a record. ADR-0454 §8's *PI-b3 ends it at the
spawn for a part left out by its viewers* stays true: at the spawn the task's zone and the
briefing's agree, both the hub's, and W10's note already has the push compute a rule's later
occurrences "whatever the work saw"; row Y1 states the move against `main` and the split as a row
of its own, which no sentence of ADR-0454 denies. ADR-0454 §4's note already has such a field
render "as not set" from PI-b3; row Y4 states it against `main`. ADR-0455 §7:2's cases are added
under its own §7:3, which makes no sentence of it false; ADR-0455 recorded its own additions to
ADR-0449 §8:4 the same way, with no record on ADR-0449. ADR-0420 §8's note states row Y3's outcome
as it is. ADR-0449 §8:3 and §8:4 read one way (§7:2). **What was searched**: ADR-0455 and ADR-0449
whole; ADR-0442 §3 to §9, §12 to §14; ADR-0452 §4 and its header; ADR-0454 §2 to §4, §6 to §8 and
§10; ADR-0456 §3, §4, §8 to §12; ADR-0420 §8's note, §12 and §19.

### 13. What this decision leaves to others

- **The coordinator**: §8's duties.
- **PI-b3b's change**: every name, module and test; what §7 leaves to it.
- **PI-b3c's change**: ADR-0455 §6:6's count of the privacy ground, beside §2:2's.
- **The last lane**: `CutMode`, the counts §2 leaves and §3's readers (ADR-0442 §12:2).
- **The owner**, as the merged decisions already leave to them: ADR-0420 §19's first question, the
  viewers a command's write takes, which ends row Y1 and row Y4 for a field set so; and its fifth,
  whose *Adding a common provider later hides every earlier default-chat record from the default
  chats* row Y3 states by condition. Nothing is asked of the owner here.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 14. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling** of 2026-12-12:

- As given with this decision's brief, and verified by its lane against the merged text and the
  code: the counts (§2), with the lane's reach to `would_rerun` and `rerun_beyond_audience`;
  `owner_records` (§3), with the lane's reach to the ask's reading of the mode and the mode's
  carriers, which follow from ADR-0449 §6:1; the writing sight of a work whose activation was not
  minted (§4); a task's zone, recorded as row Y1 and not mended; the links stage, recorded as row Y2
  with a case added under ADR-0455 §7:3; a provider added later, recorded as row Y3 with no rule;
  "not set", recorded as row Y4; the builder's readings (§7), §7:1 and §7:2 ruled from their text
  and the rest left to the lane; and §8's duties.
- Given during the lane, on PI-b3a's report: the card poster (§5), what it does through the writing
  sight's store being part of the write ADR-0452 §4:3 names, and confined to it.
- Given during the lane, on the lane's two open points: row Y2's starts accepted as ADR-0449 §8:1's
  outcome until §8:4's test passes, with §6:1's first case the test that ends it (§6:2); and row Y6,
  first given as ADR-0452 §4:6's acceptance extended to the replace and the wait on the condition
  that neither clause it would supersede records an owner's ruling in that limb, then, the lane
  finding that ADR-0369 §10:6 does, withdrawn and given anew as the replace and the wait read
  through the work's sight (§4:2 to §4:3), with the lane's correction that nothing is then written
  twice.

**Found by this decision's lane, and not ruled:** the stop's account (§6:1's second case, row Y5),
added under ADR-0455 §7:3 as the links stage's case is; and the trace a replace and a wait would
carry through the writing sight (§10).

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and
the notes; §9's rows and their marks; §11's endings; and §12's account of why each record is owed
and in which form.

## Consequences

- PI-b3b can be briefed against merged text for its counts, the readers it keeps, the unminted
  work's writing sight, the card's record and the reads after the ask, each pinned by a named test.
- **What a person would see**, were `main` deployed between PI-b3b's merge and ADR-0449 §8:4's test
  passing with providers in the group (it is not, ADR-0417 §9:5), beyond ADR-0449's and ADR-0455's
  Consequences: a task set in a default chat whose first time is read in the hub's zone and whose
  later times follow the person's; a default chat that starts new stories where an earlier one
  would have grown; a default chat that says the person has not set a field the person set; a stop
  there that accounts for no task the stopped work set; a default chat that cannot replace or wait
  on a task it set, its spawn refused as naming no task; and, after a provider is added, a default
  hub chat whose earlier messages are no longer in its window. Each is done or seen from a sensitive
  chat or the owner's own sight.
- **Revisit** if a deploy is planned before row Y1 is fixed or ruled, if §4:2 is ruled
  otherwise, or if a read or act not in ADR-0455 §7 or §6:1 here is found to reach ADR-0449 §8:1's
  records.

## Alternatives considered

- **The counts left to PI-b3c (for §2).** ADR-0455 §6:6 rules the privacy ground's count alone, and
  a count over a removed mechanism would leave a reader of it, against ADR-0420 §12:1.
- **The counts kept over every kind until the last lane (for §2).** They would count by a people
  limb no stage applies, and read as what the deciding mode keeps back, which it no longer does.
- **ADR-0452 §4:6's acceptance extended to the replace and the wait (for §4:2).** The answer would
  carry a trace of a task the `covers` bound leaves out, and accepting it would set aside ADR-0369
  §10:6 in *nothing marks, counts or names it*, which rests on an owner's sentence (§10). The ground
  first given against the reading taken, that the earlier task would stand beside a second that
  fires twice, does not hold: the spawn is refused whole before anything is written, and a second
  task follows only where a model spawns again with no `replaces`.
- **The replace and the wait read through the work's sight inside the store's step (for §4:2).**
  `decide_task_write` reads one bound store's tasks for every check, so it would need a second
  sight in a Protocol member's call; read by `TaskManager.spawn` before the write, it needs none.
- **ADR-0452 §4:3 read as written for an unminted work (for §4).** No sight of a producer's reader
  names an activation, and a work's sight cannot be made for a work with none.
- **The card recorded through the work's sight (for §5).** In a default chat with providers the
  store would refuse the request it does not hold, and the card would go unrecorded where `main`
  records it.
- **ADR-0449 §8:3's pins as §8:4's test marked as an expected failure (for §7:2).** It passes on any
  failure, a broken fixture among them, and pins no outcome as it stands.
- **The selector bounded by when an episode occurred (for §7:1).** An episode can occur before the
  first choice and end after it, which the first choice could not have held.
