# 438. For the length of the build a work's writes carry the activation's score beside the one the build gives them, a confirmed call's among them

- Status: Partially superseded by ADR-0444 (§3:1's *taken together with the build's score for that write*, and §3:4, for the records a confirmed send's own write mints: they carry the way out's sent score alone, and their derived values are read from it)
- Date: 2026-12-08
- Scope: the decision the build's writes lane (ADR-0417 §14's fourth item, "what an activation
  writes") is built from, holding for the length of the build alone. It states its status and
  scope (§1); the activation's score (§2); what a write carries (§3); a confirmed call's writes
  (§4); a run's score (§5); the tidy-up's summary (§6); what stays, and what later lanes may rely
  on (§7); what changes against the build (§8); the rows (§9); earlier decisions (§10); what
  building it would need (§11); what it leaves (§12); and whose each point is (§13).
- Authorization: the coordinator's brief of 2026-12-08 for this lane, which assigned 0438, named
  the points to settle and gave a lean as a starting point, not a ruling. The work is
  owner-directed and under no milestone (the owner, 2026-12-06: "do the one build, no milestone
  needed"). No owner sentence is quoted beyond that one and none was asked, and the coordinator
  ruled none of the rules below: **every rule and every wording is this decision's own** (§13),
  for the coordinator to ratify or turn back.
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store,
  stored shape, wire frame or code. It decides what the stored score of every record a work
  writes holds during the build, so it takes the adversarial and the architecture review.
- **Partially supersedes** ADR-0417 (§6's table, in the *What goes into it* cells of the rows for
  `TranscriptMessage, NewMessage`, `StoryHeader`, `StoryNote, StoryFirstNote`, `ActivationEffect`,
  `ScheduledTask, TaskSpawn`, `ApprovalRequest` and `ProfileChange, Pin, StyleMark,
  PersonSuggestion`, each for a record a work writes and for the length of the build) and
  ADR-0436 (§1:2, in the limb that ends §3), as §10 records.
- Partially superseded: 2026-12-08 by [ADR-0444](0444-for-the-length-of-the-build-the-way-out-is-cut-in-five-and-reads-what-adr-0420s-way-out-leaves-open.md) — §3:1's *taken together with the build's score for that write*, and §3:4, for the records a confirmed send's own write mints, the ticket's text's `TranscriptMessage`, the `ActivationEffect` claimed for it and the `ActivationEffect` acting claims for a ticketed call that sends: each carries ADR-0420 §5:4's score alone, an effect record with the hub's stamp, and its derived say, level, home and placement are read from that score (ADR-0444 §11:1, §11:2). §4:2 ends for the ticket's text as it says. A ticketed call that sends nothing keeps §3:1 and §4:1. Every other clause stands. This replacement takes effect on ratification of ADR-0444 and binds from the merge of the sent record's gain, its PO-e (ADR-0444 §2:6). This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Amended: 2026-12-12 by [ADR-0458](0458-for-the-length-of-the-build-widening-and-vouching-are-cut-in-seven-and-read-what-adr-0420s-widening-and-vouching-leave-open.md) — unmarked text a fact makes false, for the length of the build. The Consequence *a profile field, a pin, a note, a story or a task set on a yes after the work read outside content carries that content's voice and lowers every later work shown it, until vouching is built*: vouching as built names a story's note, a task's instruction and a hub chat message alone (ADR-0420 §11:2), so a profile field, a pin and a story header so set stay lowered for the length of the build, with no cure in it (ADR-0420 §11's note, §18; ADR-0432 §3:1; ADR-0458 §10's first question). No marked clause or ratified text below is rewritten; this line's `Status` carries the leading `Partially superseded by` token, so under ADR-0082 §2 no qualifier for this amendment is written there. The amendment takes effect on ratification of ADR-0458.

## Context

ADR-0414 §2:2 gives an activation a score, "the union of the stamps of everything it has seen",
and §5:1 has what it writes carry "the activation's score at that moment, every stamp of it".
ADR-0420 §2:3 places that score: it is the one "the writes lane holds on the activation".
ADR-0417 §6's rows give each record a work writes "the activation's score" or "the writing
activation's score", and ADR-0417 §14's fourth item names the lane that builds it. ADR-0418 §10:4
puts Q after that lane and M after it, ADR-0420 §12:2 puts PI after it, and ADR-0418 §7's closing
note ends #3944 with it. Those texts state the finished design. No merged text says how
that lane is built while the build still reads derived values (ADR-0417 §9:2).

**As built**, read at `main` `6ca5f295d`:

- No activation holds a score. `ActivationState` in `orchestration/activation_state.py` keeps a
  fold of say and level (`ActivationState.said_fold`, ADR-0395 §5:1) and a mark
  (`ActivationState.mark`), each derived each time from what the state keeps: its trigger, each
  joined input, each relay mark, and each block of every run, a `Block` in `orchestration/cut.py`
  holding a people set and a say and level (`people_of`, `said_of`) and no score.
- Every record a work writes outside its episode is scored by ADR-0417 §9's conversion
  (`converted_score` in `core/types.py`) of the work's say and level as the fold holds them at the
  write (`ActivationState.said_now`) at the work's mark (`ActivationState.score_at`), with the
  hub's stamp where hub code writes (`with_hubs_stamp`). Under a ticket, the story, task and
  person-model calls take the tapper's voice alone in place of the fold
  (`ActivationState.call_said`), and a ticket's text takes it too (`_ticket_text` in
  `orchestration/phase_path.py`), at the place's audience (`ActivationState.sent_score`).
- The episode takes its parts' scores whole with ADR-0434's and ADR-0435's carve-outs, and the
  runs it records, an understanding version, a planning round and a digest, carry ADR-0436 §3's
  score (`ActivationState.run_score`).
- The tidy-up's summary is scored from the say and level of what its run read at the meet of
  their placements (`_checked` in `orchestration/story_tidy_up.py`), not from its work.
- Every check, the cut, the sight, homes and placements read derived say, level, home and
  placement, of the work (the fold, the mark) and of stored records (ADR-0417 §9's derivations),
  and a stored record's derived values feed every later work shown it (`said_of`, `people_of`).

Two things keep the lane from writing the union alone. The fold holds levels that have no stamp:
the work's sureness when it started, the sureness a joined input's facts record at its join, and
a tap's level (`ActivationState.sureness`, `_joined_steps`), and a person at none, which a stamp
cannot hold (ADR-0417 §4:2) and the conversion turns into Unknown (ADR-0417 §2:3). So a union of
stamps can derive a level above the fold's, as ADR-0434's Context shows for the owner at normal
beside Unknown while the work stands at none. And the mark meets what a digest's run was shown
(ADR-0394 §3:1), which the fold does not take in (ADR-0395 §5:2). Written alone, the union would
raise the derived level of records written at a voice-less level, and move derived values every
later work reads.

**Words** are ADR-0417's, ADR-0431's and ADR-0434's: the format step, the last lane, the build, a
derived value, a consumer lane, a work that stands at none. The **writes lane** is ADR-0417 §14's
fourth item's lane that "makes writes carry the activation's score" (ADR-0418 §10:4). **Q**, **M**,
**PI**, **PO** and **PT** are ADR-0418's and ADR-0420's lanes. **The build's score** for a
write is the score `main` gives it (§3:2). A bare section reference, such as §3:1, is to this
decision.

## Decision

We will hold, for the length of the build, an activation's score on its state as the union of
what its fold takes in, at the moment the fold takes it in; have every record a work writes
outside its episode carry that score taken together with the score the build gives it, the
work's persons held as Unknown while the work stands at none; give a confirmed call's writes the
work's voices; and leave the episode, its runs and a ticket's text as built until their own lanes.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §7 hold from the writes lane until the last lane at the latest, each
> ending earlier where it says, and decide nothing about the finished design.

> **Normative.** The lane that builds this decision changes no Protocol member, `core` type,
> field, stored shape or wire frame.

### 2. The activation's score

> **Normative.** The writes lane holds an activation's score on `ActivationState` as one `Score`
> (ADR-0417 §4:4), read through one member and derived each time from what the state keeps, as
> `ActivationState.said_fold` and `ActivationState.mark` are, so that it never drifts from what
> the fold took in.

> **Normative.** The score is the union (`scores_together`) of the contributions of exactly the
> steps ADR-0395 §5:1's fold takes in, each from the moment the fold takes it in: the trigger's
> score from admission, each joined input's score from its join, and each block of every run that
> counts for the work's say (`RunBlocks.counts_for_said`, `ActivationState.counted_runs`) from the
> moment that run is handed its rendering.

> **Normative.** A block's contribution is its source's own score where the source is a stored
> record or an input whose people and say the build reads from that score, `EpisodicMemory`,
> `Memory`, `TranscriptMessage`, `StoryNote`, `Profile`, `RecordedChannelTrigger` and
> `JoinedInput`; any other block, one rendered from a `ShortView`, an `InProgressEntry`, a
> `Ticket`, a `BuiltFrom`, `Findings`, a `RawResult`, a `Recorded`, a `SemanticMemory` or a
> `DeletedMessage`, contributes ADR-0417 §9's conversion of the people and the say and level the
> build gives that block (`people_of`, `said_of`); a block a run lists twice contributes each
> view's, taken together.

> **Normative.** The conversion §2:3 gives a source holds until a lane gives the shape that
> source is rendered from the score its reader read, and at the latest until the last lane.

> **Normative.** What the fold takes in that holds no stamp is not in the score: the work's
> sureness when it started, the sureness a joined input's facts record at its join, a tap's level
> as the work's sureness, and a relay mark (ADR-0395 §5:4, which ADR-0413 §7:7 keeps its own).

> **Normative.** Where a work re-runs, its score is counted afresh as the fold is (ADR-0395
> §5:5): its trigger and its joins still count, and no run the re-run discounted contributes.

So a digest's run contributes nothing, its findings contributing when a later run is shown them
(ADR-0395 §5:2), and no tool's, connection's or lowering's stamp is in the score before the lane
that adds it (§7:3). §2:2 is the moment ADR-0435 §2:2 names for an episode's run of recall, read
for every step; §2:6 is ADR-0434 §2:1 and ADR-0435 §2:1 carried from the episode to the work, and
whether the finished design's score keeps a replaced first pass is #4059's. `Score` is a
`core` type already (ADR-0417 §4:4); `ActivationState` and `Block` are orchestration's own, so
holding a score there and on each block changes no `core` type.

The contribution named for each source:

| Source | What the build reads its people and say from | Its contribution |
| --- | --- | --- |
| `RecordedChannelTrigger`, `JoinedInput` | Their score: labels derived from it, say and level derived from it | Their score |
| `EpisodicMemory`, `Memory`, `TranscriptMessage`, `StoryNote`, `Profile` | Their score: placement, say and level derived from it | Their score |
| `Ticket` | The request's mark, and adds no one and lowers nothing | The conversion, a hold of the hub's at the mark |
| `ShortView`, `InProgressEntry`, `BuiltFrom`, `Findings`, `Recorded` | Derived values their reader recorded | The conversion of those values |
| `RawResult` | Its capability's class and declaration | The conversion |
| `SemanticMemory`, `DeletedMessage` | A source's text by no rule; a value code sets | The conversion |

### 3. What a write carries

> **Normative.** A record a work writes at a site §9's table gives to §3 carries, as its score,
> the activation's score as it stands at the write (§2) taken together with the build's score for
> that write (§3:2), and no other stamp.

> **Normative.** The build's score for a write is ADR-0417 §9's conversion of the work's say and
> level as its state holds them at the write (`ActivationState.said_now`, ADR-0395 §5:6) at the
> privacy §9's table names for that write, with the hub's stamp where the table adds it; for a
> write a call run under a ticket makes, that conversion taken together with the score the build
> gives it as built, its tapper's voice alone at the tap's strength at the same privacy (§4:1).

> **Normative.** At a write at which the work stands at none (ADR-0434 §3:1: the level its state
> holds at the write being none as the fold keeps it, never as a level derived from a union of
> stamps, and a work whose state holds `LOWERS_NOTHING` not standing at none), the activation's
> score is taken in with every person's stamp held as Unknown at that stamp's viewers (ADR-0417
> §2:3).

> **Normative.** §3:2 and §3:3 hold for a store's records until nothing reads a derived say,
> level, home or placement of that store's records (ADR-0417 §9:2), and at the latest until the
> last lane; from then §3:1 takes the activation's score alone for that store's records.

> **Normative.** The lane that builds §3 holds by tests that every record §3:1 scores derives the
> say, level, home and placement the build gives it, save §8's changes, and stops and reports any
> case that derives otherwise.

**Why the derived values stay the build's.** With the owner the one person admitted, a score's
derived say is its persons with a stranger where Unknown or an entity other than the hub speaks,
its level its persons' lowest sureness, its placement the persons its privacy names, and its home
the owner's where the owner speaks (ADR-0417 §9's derivations). Each is read off a union the way
ADR-0407 §5:2 folds texts and a meet narrows a reach, so a union derives what its two sides'
derived values give taken together. The build's score derives the work's say and level and the
mark, ADR-0417 §9's listed losses applied. The activation's score derives no more: every step it
takes in is one the fold took in, so it names no person and no stranger the fold does not hold;
its persons' lowest sureness is never below the fold's level, which also takes in the levels with
no stamp (§2:5); and each block's privacy covers the people the build gives it (`people_of` reads
a stored record's placement from the same score, an input's labels are derived from its score,
and a conversion only adds a speaker to named viewers, ADR-0417 §4:3), so its privacy covers the
mark the build's score is at. Taken together, the build's score decides each derived value but
in §8's one case of the privacy. Where the work stands at none, the build's score names no person
but a ticketed write's tapper (§4:1), a person at none being held as Unknown by the conversion
(ADR-0417 §2:3), and §3:3 holds the activation's persons the same way, as ADR-0434 §3:1 holds an
episode's parts'. No stamp the
build's score adds carries a home the activation's score does not (ADR-0431 §2:2): its persons are
the fold's, which are the activation's.

What the build's score carries that the activation's score does not, for as long as §3:2 holds:
the levels with no stamp (§2:5), a relay mark's stranger, what a digest's run was shown, through
the mark, and the say and level of a block whose conversion loses them (ADR-0417 §9's list).

### 4. A confirmed call's writes

> **Normative.** A write a call run under a ticket makes, save §4:2's, carries what §3:1 gives
> every write: the activation's score and the work's say and level, beside the tapper's voice the
> build gives it (§3:2), and never its tapper's voice alone (ADR-0414 §5:2).

> **Normative.** A ticket's text, the `TranscriptMessage` a `send_text` call run under a ticket
> writes into a place, keeps the build's score as built, its tapper's voice alone at the place's
> audience (ADR-0412 §5:5), until PO builds ADR-0420 §5:4 for it.

§4:1 is ADR-0414 §5:2: "a confirmation lets one exact call run, clears no voice and removes no
stamp, and what the confirmed call writes carries the activation's score". The tapper's voice
alone was ADR-0407 §10:2's, which ADR-0413 replaced with the confirmer at normal (its §4:6) and
ADR-0414 §5:2 replaced in turn. A ticket's call runs in the tap's outcome's work, whose input
carries its tapper's voice with its request's (`tap_said` in `orchestration/approvals.py`), so the
fold already holds the tapper; the tapper's voice is kept beside it (§3:2) because a later join
at none can leave the work standing at none while its tap stood above it, and §3:3 then holds
every person of the fold and of the activation's score as Unknown: the tapper's voice, which the
build's score for that write already is, keeps its derived home the build's, the owner's, so a
story it starts is not refused as of another home than its work's episode
(`StoryCalls._same_home`), and keeps its derived level the tap's, as built. It adds no person the
build's score did not hold, so it carries no home the build's did not (ADR-0431 §2:2). ADR-0414
§5's note records the cost: "a record confirmed after a
web search stays lowered, its page's Unknown stamp on it, until someone vouches for it". Every
person-model call runs under a ticket alone (`PersonModelCalls.run` in
`orchestration/person_calls.py`), so every profile field and pin a work sets takes §4:1.

§4:2 is the one row that cannot carry the activation's score whole before a later lane: a
ticket's text is sent on a yes to its place's audience, wider than its work's mark (ADR-0412
§5:5, `ActivationState.sent_score`), and the activation's score would narrow the stored message
below the audience that received it. ADR-0420 §5:4 decides that write's score, the confirmer's
stamps gaining the call's audience, and is PO's. The effect record a ticket's send is claimed
under carries §3:1's score, as every effect record does, its privacy the mark's as built, until
PO builds §5:4 for it too.

So #3944 ends with the writes lane for every write a confirmed call makes but the
ticket's text, which ends with PO; ADR-0418 §7's note gives the observer's limb to ADR-0416.

### 5. A run's score

> **Normative.** ADR-0436 §3:1 holds past the writes lane: an `ActivationUnderstanding`, a
> `PlanningRound` and an `ActivationDigest` keep its score until the lane that builds ADR-0417
> §4:13 whole for the episode (ADR-0434 §1:2), and at the latest until the last lane.

A run is recorded in its episode's processing record, and every run's score is a part whose
every stamp the episode's score holds (ADR-0417 §4:13, `episode_part_scores` in
`core/types.py`). Giving a run the activation's score changes what an episode takes in, which
ADR-0434 and ADR-0435 hold for the build until that lane, and ADR-0434 §1:3 lets that lane build
§4:13 whole only once nothing reads an episode's derived say, level or home. So the runs move
with their episode: from that lane each carries "the activation's score when that pass ran"
(ADR-0417 §6's row).

### 6. The tidy-up's summary

> **Normative.** A `StorySummaryDraft` a `tidy_matter` call's run writes, and the summary version
> the story store makes of it as built, carries the activation's score as it stands when the
> draft is written (§2, §3:3 applied) taken together with the score the build gives it from what
> the run read (`_checked` in `orchestration/story_tidy_up.py`).

ADR-0416 §4:5 makes the summary run "that activation's work", reading "what the activation may
read", and writing "carrying the activation's score as ADR-0414 §5:1 has it"; ADR-0417 §6's row
gives it "Everything its writer read" (ADR-0414 §4:3, §5:3). Both hold: a model wrote it inside
the activation, so it carries the activation's whole score (ADR-0414 §4:3), and its writer read
both what the activation was shown and what the run was shown, which no run of the fold counts
(§2:2), so the run's reads are taken in as the build scores them. This is the one row whose
build's score is not its work's fold (§3:2), so its derived values move (§8). `remember` is not
offered while the observer does not run (ADR-0416 §6:1), so no work writes a `Memory` and no
`Memory` row is built here.

### 7. What stays, and what later lanes may rely on

> **Normative.** The writes lane leaves as built: every write of an episode (ADR-0434, ADR-0435,
> and #4059 parked); a run's score (§5); ADR-0433's later writes to a stored story or notification;
> ADR-0436 §2 and §4 and ADR-0437's narrowing writes; the memory store's `taken_with`; the check
> (`say_check_facts`, the authorizer, `runs_for`) and the cut (`ActivationState.cut_said`,
> `ActivationState.rerun_grounds`); what a model is shown and offered; and every write no work
> makes.

> **Normative.** Q, M, PI, PO and PT may rely on the score §2 holds as the activation's score
> their decisions read (ADR-0418 §6:1, §8:3; ADR-0420 §2:3, §5:4, §10:6), and on every write §3:1
> scores taking it in whole save §3:3's re-holding at none, so that a stamp a later lane adds to
> it reaches those writes.

> **Normative.** A lane that adds a stamp to the activation's score, M's lowering (ADR-0418 §8:3)
> and PT's tool and connection stamps (ADR-0420 §10:6) among them, adds it as a kept step of §2:1's
> derivation, and what that stamp changes in a write's derived values is that lane's, under the
> clause that adds it.

None of them may rely on the score holding what §2:5 and §2:6 leave out: a level with no stamp, a
relay mark, a digest's run before its findings are shown, or a re-run's first pass. The fold keeps
every reader it has: this lane removes none, the writes reading it still through §3:2. ADR-0431's
rulings stand, each write's derived home being its score's (§2:1 there) and no stamp carrying one
(§2:2 there).

### 8. What changes against the build

Every other derived value of every record this decision scores is the build's (§3's note).

| Case | As built | During the build, by this decision | Rests on |
| --- | --- | --- | --- |
| A story started, a note, a grouping story, a task, a profile field or a pin written by a call run under a ticket whose tap stood above none, its work not at none | The tapper alone at the tap's strength; placement and home the build's | The work's say and level: the tapper's voice with its request's and every block the work took in, at the lowest of their levels; placement and home as built | §4:1; ADR-0414 §5:2; ADR-0418 §7's note |
| The same, its work standing at none after a join at none | The tapper alone at the tap's strength | The tapper at the tap's strength with a stranger beside: the say gains a stranger, the level and the home stay the build's | §3:2, §3:3, §4:1 |
| The same at a tap at none | A stranger at none | The same | §3:3 |
| A write whose work was shown a stored record whose privacy names no person, the build's score naming the owner alone with the mark no one | The owner alone, ADR-0417 §9's "a person's reach of no one (it comes back that person alone)" | No one, the record's hold of the hub's carried in | §3:1; ADR-0414 §3:3, §5:1; ADR-0436 §2 |
| A tidy-up's summary | The say and level of what its run read, at the meet of their placements | Those taken together with the activation's: its voices added, its level the lower, its placement met with the activation's privacy | §6:1; ADR-0416 §4:5 |
| A work whose mark is not recorded (`ActivationState.records_mark` false, which only a test builds) | The home's people | The home's people met with the activation's privacy | §3:1 |

What the changes cost a later reader. A record lowered by §4:1 or §6:1 lowers each later work it
is shown, as ADR-0414 §5:2 accepts: a call the build ran may ask or be refused, and no call runs
that the build refused. A record narrowed by the third or fifth row is seen by fewer, never by
more. No stamp names a person other than the owner (ADR-0417 §10:2), and no derived home moves,
so no store refuses a write the build accepts. `main` is not deployed meanwhile (ADR-0417 §9:5).

### 9. The rows

Each site of the survey made for this lane, named by its symbol. "The mark at" is
`ActivationState.score_at` at that reading, the work's mark where it is recorded.

| Record | Written by | ADR-0417 §6's row | The build's score's privacy | Hub's stamp | By |
| --- | --- | --- | --- | --- | --- |
| `ActivationEffect` of a call | `_running_scores` in `orchestration/phase_path.py`, handed to acting | The activation's score when the call was claimed, and the hub's stamp | The mark at the claim | Yes | §3 |
| `ActivationEffect` of a message, a ticket's text and *couldn't finish* among them | `PhasePath._written` | The same | The mark at the claim | Yes | §3, §4:2's note |
| `NewMessage` of the work's own message | `_ConversationWriter.deliver` | The writing activation's score | The mark (`ActivationState.sent_score`) | No | §3 |
| `NewMessage` of *couldn't finish* | `_ConversationWriter.deliver`, shipped | The same, and the hub's stamp | The mark | Yes | §3 |
| `NewMessage` of a ticket's text | `_ConversationWriter.deliver`, `_ticket_text` | The same | As built | As built | §4:2 |
| `ApprovalRequest` | `ApprovalCalls.run_claiming` | The asking activation's score when it asked | The asking work's mark at the write | No | §3 |
| `TaskSpawn`, and the `ScheduledTask` it sets | `TaskManager._spawned` | The setting activation's score | The setting work's mark at the spawn | No | §3, §4:1 |
| `StoryHeader` and `StoryFirstNote` of a story a call starts | `StoryCalls._start` | The records it was made from; the writing activation's score | The mark (`ActivationState.score_for`) | No | §3, §4:1 |
| `StoryNote` | `StoryCalls._note` | The writing activation's score | The mark | No | §3, §4:1 |
| `StoryHeader` of a grouping story | `StoryCalls._group` | The records it was made from | The mark | No | §3, §4:1 |
| `StoryHeader` and note of a story the links stage starts | `StoryLinksStage.record` | The same | The mark | No | §3 |
| `ProfileChange`, `Pin`, and an unpin | `PersonModelCalls._ticketed` | The score of the activation that wrote it | The mark | No | §3, §4:1 |
| `StorySummaryDraft` and its version | `_checked` in `orchestration/story_tidy_up.py` | Everything its writer read | The meet of what the run read | No | §6:1 |
| `ActivationUnderstanding`, `PlanningRound`, `ActivationDigest` | `ActivationState.run_score`, `running_run_score` | The activation's score when that pass ran | As built | As built | §5:1 |
| `EpisodicMemory` | `orchestration/activation_writer.py` | Its parts' scores and the hub's stamp | As built | As built | §7:1 |
| A later write to a stored `StoryHeader` | `rule_score` at `StoryCalls` and `StoryLinksStage` | Given way by ADR-0433 | As built | As built | §7:1 |

`StyleMark` and `PersonSuggestion` share a row with `ProfileChange` and `Pin` and no work writes
them on `main`. No work writes a `Memory` (§6's note). Every write outside a work, an owner's act,
an inbound message, a notification admitted or an observation record, is no activation's write
and is untouched.

### 10. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0417 and
> ADR-0436 and in a dated header note on each, atomically with this ADR under ADR-0070 and
> ADR-0082, preserving their ratified bodies; the replacements take effect on this ADR's
> ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0417 §6's rows for `TranscriptMessage, NewMessage`, `StoryHeader`, `StoryNote, StoryFirstNote`, `ActivationEffect`, `ScheduledTask, TaskSpawn`, `ApprovalRequest` and `ProfileChange, Pin, StyleMark, PersonSuggestion` | Give way for a record a work writes, for the length of the build: the build's score taken in besides; the activation's persons held as Unknown at none; a ticket's text as built until PO | §3:1 to §3:3, §4:2 |
| ADR-0436 §1:2, the limb ending §3 | Gives way: §3 holds until the episode's consumer lane | §5:1 |
| ADR-0436 §3:1; ADR-0417 §6's row for runs | Stand, the longer | §5 |
| ADR-0414 §2:2, §5:1, §5:3, §4:3 | Applied for the build: the union of what the fold takes in, carried by every write | §2, §3, §6 |
| ADR-0414 §5:2 and its note; ADR-0413 §4:6; ADR-0407 §10:2 | §5:2 applied; the older two already replaced | §4:1 |
| ADR-0418 §7's closing note on #3944 | Read: ends here for every write but the ticket's text | §4 |
| ADR-0420 §5:4; ADR-0412 §5:5 | §5:4 PO's, for a ticket's send; §5:5 as built until then | §4:2 |
| ADR-0416 §4:5; ADR-0417 §6's `StorySummaryVersion, StorySummaryDraft` row | Both applied | §6:1 |
| ADR-0434 §1:2, §1:3, §3:1; ADR-0435 | §3:1's shape applied to every write; the episode untouched | §3:3, §5, §7:1 |
| ADR-0395 §5:1, §5:2, §5:4, §5:5, §5:6; ADR-0435 §2:2's moment | Applied: the score takes in what the fold takes in, when it does | §2 |
| ADR-0417 §2:3, §4:2, §4:3, §4:4, §9:2, §9:5 and §9's derivations and list | Applied | §2, §3, §8 |
| ADR-0418 §8:3, §10:4; ADR-0420 §2:3, §10:6, §12:2 | Read: what later lanes add and rely on | §7 |
| ADR-0431 §2:1, §2:2; ADR-0433; ADR-0436 §2, §4; ADR-0437 | Untouched; no stamp carries a home | §3, §7 |

ADR-0417 takes a record because a reader holding it alone would give each row's record the
activation's score and no other stamp, a work at none's persons included, and a ticket's text
the activation's score, where §3 and §4:2 give otherwise for the build. ADR-0436 takes one
because a reader holding it alone would end §3 with this lane. No other sentence becomes false
(ADR-0082 §1). ADR-0414's clauses bind the finished design and nothing the running hub does before
the build is deployed (ADR-0414 §1:2), and what the build's writes carry meanwhile is ADR-0417 §6's
and §9's, which take the record, as ADR-0434 and ADR-0435 wrote theirs on ADR-0417 alone.
ADR-0418 §7's note and ADR-0420's ordering prose are unmarked; ADR-0418 §10:4 and ADR-0420 §12:2
are met, the writes lane landing before Q, M and PI.

### 11. What building it would need

Named so the lane can be briefed, and made by none of this decision. One lane, in
`orchestration/` alone, after the format step and before Q, M and PI (ADR-0418 §10:4, ADR-0420
§12:2).

- **Deliverables.** `Block` gains its contribution as a `Score`, set where its people and say
  are, by one sibling of `people_of` and `said_of` (§2:3). `ActivationState` gains one read-only
  member giving the activation's score, derived by the same walk as
  `ActivationState.placed_said_steps` (§2:1, §2:2, §2:6). Each write §9's table scores by §3 takes
  `scores_together` of that score, re-held at none (§3:3), and the score it builds as built. A
  ticketed write, through `StoryCalls._said`, `_call_said` in `orchestration/task_manager.py` and
  `_work_said` in `orchestration/person_calls.py`, takes `ActivationState.said_now`'s conversion
  beside `ActivationState.call_said`'s (§3:2, §4:1); `_ticket_text`'s voice and `Fitted.said` stay
  for a ticket's text (§4:2). The tidy-up's `_checked` takes the running work's score in (§6:1).
- **What it must not touch**: §7:1's list; `core/`; every store and its guards; the wire; the run
  records' scoring (§5:1).
- **Contracts.** No Protocol member, `core` type, field, stored shape or wire frame changes
  (§1:3): `Score` and the functions over it exist (ADR-0417 §4), and the stored records already
  hold a score. No `PROTOCOL_VERSION` bump, since no frame changes shape or meaning (ADR-0124
  §9:2), and no upgrade, since no stored shape changes (ADR-0326 §4, ADR-0417 §8:9). A helper the
  lane needs is orchestration's own; a lane that finds it needs a `core` change stops.
- **Tests.** For each row of §9 scored by §3: the record's score holds every stamp of the
  activation's score at the write, and its derived say, level, home and placement are the build's
  (§3:5) in each case §2:5 and §2:6 name, a work at none, a tap at none, a relay mark, a sureness
  below its messages', a digest's run before and after its findings are shown, a re-run, and a
  block converted from derived values; §8's rows asserted as cases; the episode, the runs and
  ADR-0433's later writes asserted unchanged; and the score's moments, a step taken in at the
  fold's moment and not before; and a ticketed write whose work stands at none after a join at
  none, its tap above none, keeping the build's home and level. Tests asserting a ticketed write's
  tapper-alone voice are adapted by the lane.

### 12. What this decision leaves to others

- **The finished design**: an activation's score as the union of everything it has seen, a
  digest's run and a replaced first pass among it (#4059), every write carrying it
  whole (ADR-0414 §2:2, §5:1).
- **Whether present privacy reads what the score leaves out for the build** (§2:5, §2:6), a
  digest's run before its findings are shown among it: PI's, under ADR-0420 §2:3 and §6.
- **A ticket's send's records**: PO's, under ADR-0420 §5:4 (§4:2).
- **The runs and the episode**: the lane that builds ADR-0417 §4:13 whole for the episode (§5:1;
  ADR-0434 §1:2).
- **Which lane ends the reads of each store's derived values** (§3:4), which no merged clause
  names beyond the last lane.
- **`remember` writing a memory itself** (ADR-0416 §6's note), and the observer's return.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 13. Whose each point is

No owner ruling is recorded here, and no point is the coordinator's ruling. **The coordinator's
lean, a starting point, followed:** the score held on the activation's state beside the fold,
taking each thing in at the moment the fold takes it in (§2:1, §2:2); ADR-0417 §9's conversion for
a source holding no score (§2:3); a person's stamp held as Unknown while the work stands at none
(§3:3); and the fold keeping every reader it has (§7's note).

**The lean, changed here, each with its ground:** the lean had one rule of ADR-0434 §3:1's shape
keep the fold's say and level for every write. That shape reaches only a work at none, and the
fold also holds levels above none with no stamp, a relay mark's stranger, and, in the mark, what a
digest's run was shown (§2:5, Context), so §3:1 takes the build's score in besides, ADR-0437
§1:2's shape, and keeps §3:3 for none alone. The lean had the lane remove the writes' own
conversion as a reader of the fold; §3:2 keeps it, so the lane removes no reader of the fold, and
`ActivationState.call_said`'s ticket arm stays, read beside the fold for a ticketed write (§4:1).

**This decision's own:** every wording; §2's contributions and §2:6's re-run; §3's note and its
argument; §4:2's ticket's text left to PO; §5:1's runs left with their episode; §6:1's reading of
the two clauses; §7; §8's and §9's tables; the records and the absence of any other (§10); §11 and
§12.

## Consequences

- The writes lane can be briefed against merged text: the activation's score exists for Q, M, PI
  and PT to read and add to, and every write outside the episode carries it.
- A confirmed call's writes carry the work's voices, so a profile field, a pin, a note, a story or
  a task set on a yes after the work read outside content carries that content's voice and lowers
  every later work shown it, until vouching is built (ADR-0414 §5's note, §11). This is the
  change the build will feel most.
- A tidy-up's summary carries the activation's voices and privacy, so a story tidied from a
  narrower chat keeps a summary only that chat's privacy may read.
- Every other derived value stays the build's, at the cost of two scores in every write while the
  derived values are read: the stamps the activation saw and the build's conversion beside them.
- Harder: the episode's consumer lane carries the runs with it (§5:1); PO carries a ticket's text
  (§4:2); and each lane ending a store's derived reads drops §3:2 and §3:3 for that store.
- **Revisit** with ADR-0434, if the build is deployed before its last lane, or if a second person
  is admitted (ADR-0417 §9's derivations stop holding, and §3's note with them).

## Alternatives considered

- **Write the union alone.** It carries ADR-0414 §5:1 whole now, but raises the derived level of
  every record written at a level with no stamp, drops a relay mark's stranger, and widens
  writes past the mark a digest's run narrowed: derived values every later work reads move up.
- **One rule of ADR-0434 §3:1's shape for every write.** It keeps a work at none at none, but not
  a work whose sureness or a join's stands at weak above its messages' stamps, nor a relay mark.
- **A carry rule per derived value** (a stamp at the fold's level for each person, a stranger for
  a relay mark, a hold of the hub's at the mark). It does what the build's score does in three
  rules and can still miss a value; the build's score is one score whose derived values are the
  build's by construction.
- **Give the runs the activation's score now.** It changes what an episode's score takes in, which
  ADR-0434 and ADR-0435 hold until the episode's own lane.
- **Give a ticket's text the activation's score now.** It narrows a message below the audience it
  was sent to, the confirmer's stamps not yet gaining it (ADR-0420 §5:4).
- **Leave the tidy-up's summary as built.** ADR-0416 §4:5 has it carry the activation's score, and
  it narrows and lowers only.
