# 416. For now no routine job that reads content runs: each is removed with a return, and `remember` is not offered while the observer is off

- Status: Accepted
- Date: 2026-12-06
- Scope: one ruling of the owner's of 2026-12-06, and what follows from it. It states its status
  and scope (§1), the rule (§2), the jobs that do not run (§3), what keeps running (§4), that not
  running is a removal with a return (§5), `remember` and `note_reliance` (§6) and the decision
  ADR-0414 waits on (§7); then the cases (§8), every clause it touches (§9), what building it would need (§10), what
  it leaves (§11) and whose each point is (§12).
- Authorization: the owner's words of 2026-12-06, quoted verbatim in §12. §12 marks every point
  that is **this decision's own, not an owner ruling**. The coordinator assigned 0416 and ratifies
  it under the owner's standing delegation, as the owner was told on 2026-12-06.
- **A decision only.** It changes no Protocol, type, field or code, and it builds, wipes and
  migrates nothing. It rules which of the hub's own jobs run, so it takes the adversarial and the
  architecture review.
- **Partially supersedes** ADR-0130 (§5:13, §5:14), ADR-0132 (§1:1), ADR-0300 (§9:3), ADR-0329
  (§7:6, §3:1 in that `remember` is offered, and §6:7 in that `note_reliance` is offered) and
  ADR-0358 (§4:1), each in the scope §9 gives: for as long as this decision stands.

## Context

ADR-0414 retires a record's home and gives every record holders, and it leaves open what the hub's
own work may read (its §8:4). Its §14:5 holds the build that retires the home until that is
decided, because every job of the hub's own that reads content sets the privacy and the voices of
what it writes, and how such a job stamps what it writes, what it may change in place and where its
domain goes once there is no home are undecided. Those questions belong to the memory decision,
which is not yet walked.

On 2026-12-06 the owner proposed switching those jobs off for a time and building the whole design
at once, and ruled it so (§12). This decision writes that ruling down. What an ordinary
activation writes and reads is fully decided in ADR-0414, and nothing an activation needs comes from
these jobs: the observer is not an activation, links nothing to a story and adds nothing the episode
selector reads (ADR-0329 §7:4).

**Words.** The owner says **routine jobs**; the merged decisions say **upkeep**, an **upkeep job**
and a **run** (ADR-0368, ADR-0384 §2), and ADR-0388 §7:1 calls the upcoming-event producer no upkeep
job. Here a routine job is any job the hub runs by itself with no person asking: a row of the
scheduler's table (`service.scheduler.jobs_for`) or a run the hub starts after an activation. A
routine job **reads content** where it reads what a stored record or a source says, to show it to a
model, to rule on it or to write a record from it; one that only closes, deletes, expires or hands
on records by their ids and instants does not. The owner's **scout and commit** is the observer
(ADR-0329), named by its two steps (its §9). **The memory decision** is the later decision on what
the hub learns and how, ADR-0399 §2:2's. A bare section reference, such as §3:1, is to this
decision.

## Decision

We will run, for now, no routine job that reads content; take each such job out of the build that
retires a record's home, to return rewritten under a later decision; and not offer `remember` while
the observer does not run.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision takes effect in the running hub only with the build that retires a
> record's home (ADR-0414 §14, §20); until that build is deployed every routine job runs as built
> (ADR-0414 §1:2).

> **Normative.** This decision wipes, migrates and deletes no stored record.

### 2. The rule

> **Normative.** For now, no routine job that reads content runs.

§2:1 is the owner's rule and no wider: it stops the jobs that read content, and it does not stop the
hub's own work that reads none (§4).

### 3. The jobs that do not run

> **Normative.** The jobs that do not run are: the observer, on both its triggers, the run each
> frozen episode starts and its scheduler row (ADR-0329 §7:6); the scheduled story tidy-up
> (ADR-0358 §4); the matters pass (ADR-0300 §9:3, ADR-0302 §5); the notification reconsideration
> (ADR-0130 §5); and the upcoming-event producer (ADR-0132).

The first three read stories, episodes and memories and run a model. The two notification jobs read
a calendar and the notifications made from it, lean on a record's home as the others do (ADR-0384
§3:4, ADR-0388 §7:1), and end in sends whose requesters a standing rule would need (ADR-0414 §16);
the reconsideration's only producer is the upcoming-event job. With the observer goes its pin pass
(ADR-0338 §9:6, ADR-0388 §4), so no `pinned` support is written; a pin still puts its memory in
front of the models, read from the person model as built (ADR-0338 §6), with no observer.

### 4. What keeps running

Each thing the hub's own work keeps doing is stated here with what it reads and tends once a record
has no home, so that nothing of it is left undecided (§7:1).

> **Normative.** The retention purge keeps running as built: it reads deadlines only, no content,
> and tends by no home.

> **Normative.** The conversation sweep keeps running as built, closing the episodes a dead process
> left open, carrying out deletions, reclaiming idle conversations, recovering delivery leases and
> reconciling the outbox: it selects what it acts on by a record's state, its deletion mark or its
> instants, reads no content, and tends by no home.

> **Normative.** The episode hub code writes for an activation is that activation's write and
> carries its stamps, as ADR-0414 §5:6 has it: "it carries everything the activation saw".

> **Normative.** A task's firing is no routine job: it starts an activation, whose requesters are
> the task's as ADR-0413 §5:6 has them, "A task's work has as its requesters those of the activation
> that set the task, a person, an entity, the hub or Unknown, and may do what they may", and which
> goes as ADR-0414 §6:11 and §10:11 have a task go.

> **Normative.** Planning's own matter calls inside an activation are that activation's calls: the
> summary run a `tidy_matter` call starts (`StoryTidyUp`, reached from `orchestration/story_calls.py`)
> is that activation's work, reads what the activation may read, and writes carrying the
> activation's score as ADR-0414 §5:1 has it.

> **Normative.** What this decision does not name stays as merged and built.

So planning still tidies, moves, merges, splits and groups a matter inside a conversation
(ADR-0358 §3). The domain a `tidy_matter` run is handed, the one it tends, has no meaning once there
is no home, and goes with the build (§10).

### 5. A removal with a return

> **Normative.** Not running is a removal, not a setting: in the build that retires a record's home,
> each job §3:1 names is taken out of what the hub wires and runs, its trigger and its tests with
> it, and no setting arms it.

> **Normative.** A job §3:1 names returns only under a later decision that rules what it may read,
> how it stamps what it writes and what it may change in place, for the observer, the story tidy-up
> and the matters pass the memory decision; none returns as it was built.

The observer cannot be stopped by a setting alone: `observer_interval` arms its scheduler row, and
nothing but its absence stops the run each finished activation starts.

**Nothing is lost by stopping.** The observer's queue is a query over the episodes that are due and
have no observation record (ADR-0329 §16:2), and `episode_retention` defaults to `None`, an episode
kept until it is forgotten (ADR-0287 §1). So when the observer returns it can take every episode
since the fresh start, as its catch-up does (ADR-0329 §17:1), or begin from the day it returns by
moving ADR-0329 §7:5's instant; that is the later decision's choice. A person's request to remember
made meanwhile is kept in its episode, where a returned observer can find it from the record alone
(ADR-0329 §9:1, §11:1). A deployment that sets a finite `episode_retention` loses what expires first.

### 6. `remember`

> **Normative.** While the observer does not run, `remember` is not offered.

As built, a `remember` call records a candidate and writes no memory (ADR-0329 §2:3), and its result
tells planning the candidate is recorded and pending (ADR-0329 §6:5); with no observer nothing would
turn it into a memory, and ADR-0329 §19:3 already forbids deploying a build in which `remember`
records candidates while the observer does not run. As this decision's own: the alternative of
having the `remember` call write the memory itself, inside its activation and carrying the
activation's score as any write does (ADR-0414 §5:1, §5:4), is both sessions' pick, waits on the
owner's word, and would be taken by a one-clause amendment of ADR-0329 §2:1 and §2:3 and ADR-0345
§2:4.

> **Normative.** While the observer does not run, `note_reliance` is not offered either.

A `note_reliance` call writes nothing, and only the observer reads it from its round, to decide a
track-record entry (ADR-0329 §6:7, §14:1). The option not taken is to keep offering it so its calls
wait on their rounds for a later return; it is not taken because nothing reads them while the
observer is off, and the memory decision redesigns learning, the track record with it.

### 7. What ADR-0414 waits on

> **Normative.** This decision is the one ADR-0414 §8:4 and §14:5 wait on: once a record has no
> home, the jobs §3:1 names read and tend nothing, as they do not run, and the hub's own work that
> keeps running reads and tends as §4:1 to §4:5 state; so nothing of the hub's own work is left
> undecided for ADR-0414 §14:5, and the build that retires a record's home may be deployed once this
> decision has merged `Accepted`.

> **Normative.** Once that build is deployed, ADR-0384 §3 to §6, ADR-0393 §6 and ADR-0399 §2 stand
> as ADR-0414 §19 leaves them, and every record an activation reads is seen by its stamps
> (ADR-0414 §3:3) with no further rule.

> **Normative.** Every merged clause that rules how a job §3:1 names runs, reads or writes has no
> subject while this decision stands; this decision rewrites none of them, and each is re-decided
> by the decision that returns its job (§5:2).

### 8. The cases

"As built" is the running hub; "under this decision" is the build that retires a record's home,
with this decision in it.

| Case | As built | Under this decision |
| --- | --- | --- |
| A conversation ends | Its episode is frozen and an observer run starts, and memories may be written from it once it leaves the window | Its episode is frozen and kept, and can be searched and read; nothing is learned from it (§3:1) |
| A person says "remember this" | `remember` records a candidate, the reply may say it will be remembered (ADR-0358 §2:3), and the observer keeps it (ADR-0329 §11:1) | `remember` is not offered (§6:1); the words stay in the episode, and no memory is written |
| A story grows, and planning tidies it | Planning's tidy-up call, and on a set interval the scheduled tidy-up and the matters pass | Planning's tidy-up call alone, writing as an activation writes (§4:5); a flag a tidy-up raises stays undecided |
| An event is coming up | Where the calendar job is set, a notification is produced and may be reconsidered | Nothing announces it; no notification is produced or reconsidered (§3:1) |
| The hub restarts | The sweep closes what a dead process left open, then the observer's row and the other rows arm | The sweep closes what was open, deletes, reclaims, recovers leases and reconciles the outbox; no job of §3:1 arms (§4:2) |

### 9. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0130,
> ADR-0132, ADR-0300, ADR-0329 and ADR-0358 and in a dated header note on each, and a dated header
> note on ADR-0302, ADR-0338, ADR-0384, ADR-0388 and ADR-0414, atomically with this ADR under
> ADR-0070 and ADR-0082, preserving their ratified bodies. The replacements take effect on this
> ADR's ratification.

Replaced, for as long as this decision stands, are the clauses that make a job run or arm it:

| Clause | Becomes | By |
| --- | --- | --- |
| ADR-0329 §7:6: a run on each frozen episode and on a scheduler row armed by default | No observer run starts, on either trigger | §3:1, §5:1 |
| ADR-0329 §3:1, in that `remember` is offered | Not offered while the observer does not run | §6:1 |
| ADR-0329 §6:7, in that `note_reliance` is offered | Not offered while the observer does not run | §6:2 |
| ADR-0130 §5:13, §5:14: the reconsideration driven by a scheduler job, shipped enabled | No such job runs | §3:1, §5:1 |
| ADR-0132 §1:1: the upcoming-event producer driven by a scheduler job | Not run | §3:1, §5:1 |
| ADR-0358 §4:1: the job table gains the scheduled tidy-up | No such row | §3:1, §5:1 |
| ADR-0300 §9:3: a matters pass on consolidation's schedule decides each flag | No matters pass runs, and a flag stays undecided | §3:1, §5:1 |

Without a subject while this decision stands, and rewritten by none of it (§7:3), are the clauses
that say how a job runs, what it reads or writes, or where it lives:

| Clause | Why |
| --- | --- |
| ADR-0329 §3 to §5 (§3:1 save as replaced above), §6:1 save its story-note limb, §6:2 to §6:6, §6:7 save as replaced above, §6:8, §6:9, and §8 to §18 save §18:2 | No candidate is recorded, reliance is not noted and no observer run starts; §6:1's story-note limb keeps its subject in planning's matter calls (§4:5, ADR-0357 §7:2, ADR-0358 §2), and §18:2's read stays and finds none (§10) |
| ADR-0338 §9 | The observer's reads of a person, its suggestions, its style marks and its pin pass |
| ADR-0388 §4, §7 | The pin pass and the upcoming-event producer as runs |
| ADR-0130 §5:8 to §5:12, and every notification it rules | No notification is produced; the rest of ADR-0130 stands |
| ADR-0132, every clause but §1:1 | The producer is not run |
| ADR-0358 §4:2 to §4:8 | The scheduled tidy-up |
| ADR-0300 §9:5's *or the matters pass*; ADR-0302 §5 | The matters pass |
| ADR-0384 §2:1's runs but planning's tidy-up call; §3, §5, and §7 for those runs | Those runs; §6 and §7 keep their subject in planning's tidy-up call, as ADR-0414 §19 leaves them |
| Every other merged clause that rules a job §3:1 names, those ADR-0329's status line lists for the observer among them | §7:3, with no header note of this decision's |

Read through and standing: ADR-0329 §2:1 and §2:3, planning writes no memory and `remember` none
(§6:1 keeps them, and the alternative of §6 would amend them); ADR-0329 §7:5's instant and §17:1's
catch-up, for the later decision (§5); ADR-0329 §19:3, which §6:1 keeps; ADR-0345 §2:4, which
only the alternative of §6 would amend; ADR-0413 §6:16 as ADR-0415 leaves it, whose subject is
upkeep run as a work, which none of §3:1's jobs is (ADR-0384 §3:3), its last limb on the permissions
the hub holds being ADR-0415's; and ADR-0414 §8:4, §14:5 and §22's line on the hub's own work, which §7:1 answers for now.

### 10. What building it would need

Read on `main` at `377934495`, and made by none of this decision.

- **The scheduler.** `service.scheduler.jobs_for` arms seven rows. The rows `notification_reconsider`,
  `calendar_upcoming`, `observer`, `scheduled_tidy_up` and `matters_pass` go; `retention_purge` and
  `conversation_sweep` stay.
- **Settings.** A setting that does nothing but arm a removed job goes with that job, its validator
  with it, such as `observer_interval`, `notification_reconsider_interval` and
  `calendar_upcoming_interval`, and `consolidation_interval` where it arms nothing else. A
  configuration that still names one loads as built, since `Settings` ignores names it does not
  know (`extra="ignore"`). The build lane verifies both.
- **The trigger after an activation.** The engine calls `_observe_soon` once an activation's episode
  is frozen (ADR-0329 §7:6). It returns at once where no observer is wired, as `observe_episodes`
  does, so not wiring the `Observer` the composition root builds stops both triggers, and the pin
  pass inside its run with them. `Engine.start` runs none of these jobs and is unchanged.
- **The other jobs' bodies.** `Engine.tidy_stories`, `Engine.decide_story_flags`,
  `Engine.reconsider_notifications`, `Engine.notice_upcoming_events` and the `UpcomingEventStage`
  the composition root builds go. `StoryTidyUp` stays, for planning's tidy-up call
  (`orchestration/story_calls.py`); the domain it is handed, `tends`, and `UPKEEP_DOMAINS`
  (`orchestration/upkeep.py`, imported by `orchestration/story_tidy_up.py`) go with the home.
- **`remember` and `note_reliance`.** `REMEMBER_CANDIDATE` (`orchestration/remembering.py`) and
  `NOTE_RELIANCE` (`orchestration/reliance.py`) are not offered, and the lines their descriptions
  carry go with them. `AssistantEngine.pending_candidates` stays and reads
  none, so no Protocol changes.
- **Pins** stay: `standing_pins` is read in `orchestration/phase_path.py` without the observer.

### 11. What this decision leaves to others

- **The memory decision:** what a job that reads content may read, how it stamps what it writes, what
  it may change in place, where learning starts when it returns (§5), and whether `remember` writes
  a memory (§6).
- **Forgetting** (ADR-0414 §22).
- **The notification jobs' return**, and whom a notification goes to.
- **The permissions decision:** which permissions the hub holds (ADR-0413 §6:16).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 12. Whose each point is

The owner's words are verbatim, from the coordinator's record of 2026-12-06.

| Point | The owner's words |
| --- | --- |
| The rule (§2:1) | "what if we just have routine jobs stop working temporarily, then can we build the whole thing?", and, ruling it, to the coordinator's question whether to switch the routine jobs off for now and build the whole design as one or in two stages, "do the one build, no milestone needed, can you ratify when the permissions is done and work overnight" |
| The fresh start (Consequences) | "wipe is fine", for the build; this decision wipes nothing (§1:3) |
| `remember` (§6:1) | None: the owner was asked on 2026-12-06 whether "remember this" should keep working while the memory job is off, and has not answered, so the default the coordinator set applies |

**This decision's own, not an owner ruling:** §3:1's naming of the jobs, the owner having been shown
the observer, the story tidy-up and the matters pass by name and told the calendar job is already
off, and the two notification jobs added by the two sessions for the reasons §3 gives; §4, what keeps
running, as built, and what each reads and tends, ruled by the coordinator on 2026-12-06; §5:1 and
§5:2, a removal with a return; §6:1, `remember` not offered, the default while the owner has not
answered, and the one sentence on its alternative, both sessions' pick; §6:2, `note_reliance` not
offered, the coordinator's ruling of 2026-12-06, not shown to the owner; §10's note on settings, the
coordinator's; §7,
the reading of ADR-0414 §8:4 and §14:5; the pins, read from the source; that nothing is lost by
stopping; the definition of reading content; the cases (§8); every clause §9 names; §10; §11; and
every wording.

## Consequences

- The hub learns no long-term memory by itself while this decision stands. With the fresh start the
  owner allowed for the build, memory begins empty; this decision wipes nothing.
- Scheduled summaries and scheduled merging of stories stop. Planning still tidies and merges inside
  a conversation, so a story is tidied only when planning does it, and a flag a tidy-up raises stays
  undecided.
- No notification is produced or reconsidered.
- A pin points at a stored memory (ADR-0338 §4:2), so with memory begun empty there is none to pin
  until learning returns.
- As this decision's reading of the build, not spelled in ADR-0414: a summary planning writes in a
  narrow place carries that place's score, so a reader in a wider place gets the latest version it
  may see, or none.
- Conversations and their episodes stay, and can be searched and read.
- What brings the jobs back is the memory decision, owed before a second person is admitted.

**Revisit** when the memory decision lands, when the owner answers on `remember` (§6), and before a
second person is admitted.

## Alternatives considered

- **Switch the jobs off by their settings.** Not taken: the observer's run after each activation
  has no setting, and a job left wired would be built against the home a build retires (§5).
- **"The hub's own work reads and tends nothing."** Wider than the owner's rule: it would also stop
  the purge and the sweep, which read no content (§2).
- **Keep `remember` as built.** It would record candidates that nothing turns into memories, which
  ADR-0329 §19:3 forbids deploying (§6).
- **Build in two stages**, the permissions and the authority check first and stamps with the home
  retired second. Put to the owner, who chose one build.
