# 395. Every text carries the say and the level it was written under, set by code when it is written or arrives, and a work keeps both from what each of its models is shown

- Status: Partially superseded by ADR-0400 (§3:5 and §4:5, each for the profile alone: a field counts at the say and the level of the write that set its present value, and the profile at its fields' taken together and the lowest of them) and ADR-0401 (§3's last row, §3:1, §3:5, §4:5 and §5:6, for each record written before the first start of the build in which ADR-0397 §7:6's switch lands, and for the one step ADR-0401 §3 runs in that build alone: a record's level is read again by ADR-0401 §2) and ADR-0402 (§3's row for an approval's outcome as its own work's input, and §3:3's last sentence, each for an outcome a tap made alone: its tapper's say taken together with its request's, at the lowest of the tap's level and its request's, which a take counts in the asking work) and ADR-0403 (§3's row for an approval's outcome as its own work's input, and §3:3's last sentence, each as ADR-0402 left it for an expiry: an expiry makes no input) and ADR-0404 (§5:5's *what its episode already carries stays* and §5:6's *a re-run's first pass among them*, for an episode holding its re-run and a later version: it carries the say and level its state holds counted afresh, and nothing of its first pass) and ADR-0407 (§2:3, §3:4, §3:5 and §5:1, in the lowest of levels; §3's table, in its digest, producer and last rows; §3:1's *fixed after*; §4:3 and §5:6, for a ticket's call; §5:4's *and at none*) and ADR-0413 (§2:4, as a rule: what the hub's code alone writes carries (the hub, normal), skipped as trusted; the stored forms stay until the stored-shape change)
- Date: 2026-11-29
- Scope: decision D3 of milestone 23, "Every place has an audience, and sends are checked"
  (acceptance [#3798](https://github.com/leonapivato/ai-assistant/issues/3798), batch
  [#3800](https://github.com/leonapivato/ai-assistant/issues/3800)), the first of the two contract
  decisions of its authority half: what every text carries. For a hub that admits the owner alone,
  it decides the say and the level as values (§2); what each text carries when it is written or
  arrives (§3); where it is stored (§4); a work's say and level, and how code keeps them (§5); its
  count (§6); and where the checking decision joins (§7). §8 records what it does to earlier
  decisions, §9 the `core` changes, §10 a build cut, §11 the open issues on this ground, §12 what it
  leaves, and §13 whose each point is.
- Authorization: the owner's words, verbatim. On 2026-11-29, "Yes, agreed", to "Do you agree this
  scope for milestone 23?", the scope being what #3798 records, put with seven picks of the
  coordinator's, which that answer accepted and nothing more. On 2026-11-29, "continue through m23
  without me, im going to sleep, use you best judgment", the delegation under which the coordinator
  ratifies this decision without showing it first. And the sentences of theirs that ADR-0391 and
  ADR-0392 quote, copied in §3 and §13. The owner ruled nothing about the values, the table, the
  fields or the keeping: every rule below is **the coordinator's proposal under delegated
  ratification, not an owner ruling** (§13). The coordinator assigned 0395 and ratifies it, under
  that delegation, once its reviews are green.
- **Contract-surface decision; a decision only.** This document changes no Protocol, type, field
  or code. It decides `core` types and the minting members of seven store Protocols (§9), so it
  takes the adversarial and the architecture review. Building it is a breaking change under golden
  rule 5.
- **Supersedes nothing** (§8:1).
- Partially superseded: 2026-12-01 by [ADR-0400](0400-a-profile-field-counts-at-the-write-that-set-it-and-the-profile-at-its-fields-as-they-stand.md) — §3:5, for the profile alone, in its words "gives it its say taken together with the say the write's own rule gives, and the lower of the two levels" and "and no write takes anyone out of a record's say or raises its level": a field that holds a value counts at the say and the level of its latest logged change, one that holds none adds no one and lowers nothing, and each write that changes a field gives the profile its fields' says taken together and the lowest of their levels, so a write may raise its level (ADR-0400 §2, §3:1). §4:5, for the profile alone: the person model's step writes that value from the profile's changes as it labels them, in place of §3's last row (ADR-0400 §3:2). Every other clause stands, §3:5 for every other record and §3:6 whole. This replacement takes effect on ratification of ADR-0400. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-01 by [ADR-0401](0401-a-record-from-before-the-authority-switch-counts-as-sure-save-what-arrived-from-outside.md) — §3's last row, for each record written before the first start of the build in which ADR-0397 §7:6's switch lands, and for the one step ADR-0401 §3 runs in that build alone: its first limb, "is marked as resting on outside content", gives no level, and its second, "is an outside episode", is read by the episode's own inputs alone; what arrived keeps what it arrived with, and every other record a work wrote is sure (ADR-0401 §2). §3:1, in "and they are fixed after", §3:5, in "or raises its level", §4:5, in "steps once", and §5:6, in "and never rises", each for that one step alone, run once in five stores (ADR-0401 §3). Every other clause stands, every other row of §3's table among them. This replacement takes effect on ratification of ADR-0401. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-01 by [ADR-0402](0402-a-tap-is-an-input-from-the-person-who-tapped-at-the-level-the-tap-came-by.md) — for an approval's outcome a person's tap made, approving or denying, alone: §3's row "An approval's outcome, as its own work's input": its tapper's say taken together with its request's, and the lowest of the tap's level and its request's (ADR-0402 §2:3). §3:3's last sentence: offered to the work that asked and taken, it counts there so, and lowers that work's level of context to the tap's level where lower (ADR-0402 §3:1). An expiry keeps the row, and every other clause stands. This replacement takes effect on ratification of ADR-0402. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-01 by [ADR-0403](0403-an-expired-card-starts-no-work-and-its-card-alone-says-it-expired.md) — §3's row "An approval's outcome, as its own work's input" and §3:3's last sentence, each as ADR-0402 left it for an expiry: a request that ends expired makes no input and is offered to no work, so they reach none (ADR-0403 §2:1, §3:1). Every other clause stands. This replacement takes effect on ratification of ADR-0403. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-01 by [ADR-0404](0404-the-episode-of-a-work-that-re-ran-carries-its-second-passs-say-and-level-and-no-model-is-shown-what-its-re-run-replaced.md) — §5:5, in "what its episode already carries stays (§5:6)", and §5:6, in "so the episode carries every retained part's write-time say and level, a re-run's first pass among them (ADR-0394 §4:7)", each for an episode whose record holds its re-run and a version of understanding recorded after it: at each write that holds both it takes the say and level its state holds as §5:5 counts them afresh, met with what its earlier writes carried, and nothing its first pass's run was shown (ADR-0404 §2:1). "And never rises", §3:5 and every other clause stand. This replacement takes effect on ratification of ADR-0404. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-02 by [ADR-0407](0407-a-works-authority-is-the-set-of-voices-whose-words-it-holds-each-checked-at-its-own-strength-a-fetch-is-an-ordinary-call-and-the-audience-alone-bounds-what-a-work-sees.md) — §2:3, §3:4, §3:5 and §5:1, in the lowest of levels: a text naming no person lowers no level (ADR-0407 §5:2). §3's table: the digest's row, open findings carry the voices of the text they were written from, anyone's for a source's text and the records' own for the hub's (ADR-0407 §4:4); the producer's row, the records it was written from and not everything read (ADR-0407 §4:6); the last row, ADR-0407 §11. §3:1's *fixed after*, for ADR-0407 §11's one step. §4:3 and §5:6, save what a ticket's call writes (ADR-0407 §4:5). §5:4's *and at none*: a relayed input's sender keeps its strength (ADR-0407 §4:3). Every other clause stands. This replacement takes effect on ratification of ADR-0407. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-04 by [ADR-0413](0413-a-voice-is-a-speaker-at-a-sureness-always-ask-is-the-same-check-at-confirmed-a-trusted-entitys-voice-is-skipped-and-a-model-may-lower-its-requester.md) — §2:4, *adds no one* and *lowers nothing* as the rule for a text: what the hub's own code produces, with no model and no outside text, carries (the hub, normal), skipped as a trusted voice (ADR-0413 §6:10); the stored forms stay until the one stored-shape change ADR-0413 §1:3 names. Every other clause stands. This replacement takes effect on ratification of ADR-0413. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0371 §5:1 has whatever a work writes carry the level of its context, and §6:1 makes that level
the lowest of the work's sureness and what its context holds. ADR-0391 §2 has every text carry,
beside that level, its **say**, whose say it was written under, and §3:1 makes a work's say
everyone whose say its blocks carry. ADR-0392 §6:1 leaves no say of none. Each names the `core`
changes and makes none (ADR-0371 §13, ADR-0391 §13, ADR-0392 §10). ADR-0393 §8:1 reserved two
names beside every score, the say and the level, and left their type, meaning and compatibility to
this half (ADR-0393 §8's note, §9:1). This decision fills them; the checking decision decides what
code then does with them.

**The code today** (`origin/main` at `2db70e693`). `Sureness` holds ADR-0366 §5:1's levels, and
code records one on each `InputSender` (ADR-0368 §2:6), on `WorkFacts`, and on a `ScheduledTask`
as `setting_level`, the setting work's sureness. No text carries a say or a level of its own. Marks
record what rests on outside content: `Provenance.derived_from_external`, `StoryNote.outside`,
`StorySummaryVersion.outside`, `PlanningRound.notes_marked`, `ScheduledTask.outside_content` and
`RecordedCall.marked`, which `read_outside_content` in `orchestration/authorizer.py` reads for the
stand-in (ADR-0306 §4:4). `PeopleSet` and the owner's two acts on a place (`AssistantEngine.places`,
`set_start_level`) are merged (#3800's A1, A2); no record yet carries a score.

**Words.** A say, a stranger and the relay mark are ADR-0391's and ADR-0392 §6's; a level, the
level of a work's context, a source, findings, separate work and a typed value ADR-0371's; a
work's sureness ADR-0368 §2:3's; a block, a run, the first pass and the cut ADR-0394's and
ADR-0372's; a score, a stored record and a home's people ADR-0390's and ADR-0393's; a producer and
a run of upkeep ADR-0383's and ADR-0384's. The **checking decision** is the second contract
decision of milestone 23's authority half, unwritten: the check for everyone in a work's say, the
read ceiling, the first card, the tool list, the reply line, the stand-in's retirement, the
re-run's second ground and a task's fetch. The "authority decision" of ADR-0393, ADR-0394 and
ADR-0396 is this decision and the checking decision together. A bare section reference, such as
§3:2, is to this decision.

## Decision

We will state the say as one new value and the level as ADR-0366's, set both by code on every text
when it is written or arrives, store them in the names ADR-0393 reserved, keep a work's from what
each of its models is shown, and write and count them from the first build while nothing reads
them to decide.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision rules a hub that admits the owner alone (ADR-0393 §1:2). It admits
> no one, and a group, another person's say, or a person's writing in another person's work
> (ADR-0391 §3:7, §3:8) is milestone 24's.

> **Normative.** Nothing in it changes what the running hub reads, shows, allows, asks or sends:
> the say and the level it writes are read to decide only from the checking decision's switch.

### 2. The say and the level, as values

> **Normative.** The **say** is one new `core/types.py` value: people the hub admits, each by
> identity id and each once, with or without a **stranger**, a member of anyone alone (ADR-0368
> §7:2). It names no group, and it is never none and never empty (ADR-0392 §6:1).

> **Normative.** Says combine by one `core` function, **taken together**: everyone either names,
> with a stranger where either holds one (ADR-0391 §3:1). It is the least of two says.

> **Normative.** The **level** is ADR-0366 §5:1's, the `core` value `Sureness`, and levels combine
> by the lowest of them (ADR-0371 §6:1).

> **Normative.** Each field this decision adds holds a say or **adds no one**, and a level or
> **lowers nothing**, the second form written explicitly where ADR-0391 §2:5 says a block adds no
> one to a say or ADR-0371 §3:2, §4:3, §5:2 or §5:3 says it lowers nothing. Taken together and the
> lowest pass over that form, and neither form is a say or a level.

> **Normative.** In this milestone every writer refuses, through one `core` function, as ADR-0393
> §2:3 refuses a people set, a say naming any person but the owner; so the says written are the
> owner's, a stranger's, and the owner's with a stranger.

> **Normative.** The say and ADR-0393 §2's people set are two types, and no function reads one as
> the other.

They are two because they mean and combine differently: a people set says who may see, a say
whose authority bounds a work. A stranger is one member of anyone alone, no people set's value; a
meet keeps whom both take in, and says taken together keep everyone either names, so one type
would let a meet narrow a say and raise a work's authority. No say is anyone, no one or a group.

ADR-0392 §6 already records on ADR-0391's status line that ADR-0391 §2:1's and §2:6's none is a
stranger's say, so this value has no none and this decision records nothing further on ADR-0391.
"Lowers nothing" is not strong: a level is a fact about who something comes from (ADR-0366 §5:8),
and strong, which no kind reaches (ADR-0375 §5:3), on a typed value would say the hub was sure of
its writer.

### 3. What each text carries

> **Normative.** Code sets each text's say and level when it is written or arrives, as the table
> below gives, and they are fixed after (ADR-0391 §2:1, §8:1); no model sets or changes either,
> and nothing a text says counts toward them (ADR-0366 §5:7, ADR-0368 §2:4).

| Text | Say | Level |
| --- | --- | --- |
| A message whose writer code establishes as a person the hub admits (ADR-0368 §2:6) | That person's (ADR-0391 §2:2) | Its sender's level, as recorded (ADR-0368 §2:6) |
| A message whose writer code does not establish: an unidentified sender's, or one whose links could not be read (ADR-0374 §2:2) | A stranger's (ADR-0391 §2:2) | None (ADR-0368 §3:4) |
| Words a medium marks as forwarded or quoted, where a kind establishes their writer (ADR-0391 §5:2) | That writer's | The most that kind declares for such a writer |
| The same, where nothing establishes their writer, as for every forward today (ADR-0351 §4:2) | A stranger's (ADR-0392 §6:2) | None |
| The forwarder's own words in the same input (ADR-0391 §5:3); words a person pastes or types into their own message (§5:1) | Its writer's | Its sender's level |
| What a work writes: a call's values, a message it sends, a note, an understanding version, a planning round, a digest's question, a memory, a task's instruction, an approval request's call, its episode | The work's say when written (§5) | The work's level of context when written (ADR-0371 §5:1) |
| A task's occurrence, as its work's input | Its task's instruction's (ADR-0391 §2:3, §7:1) | That instruction's (ADR-0371 §5:4) |
| An approval's outcome, as its own work's input (ADR-0382 §2) | Its request's (§4:1) | Its request's |
| A record a producer writes after a work has ended, or a run of upkeep writes: a summary version, a memory, a suggestion, a finding | Every record it was written from, taken together (ADR-0391 §2:4) | The lowest of theirs |
| A record a producer writes from a source's text read outside any work, as a held notification of a calendar entry | A stranger's | The most the source's kind declares, none where it declares none (ADR-0371 §3:5) |
| A record the owner's own act writes outside any work (ADR-0385 §3:1) | The owner's | Lowers nothing |
| A digest's findings, its answer and its evidence: today's separate work (ADR-0371 §4:5) | Adds no one (ADR-0391 §2:5) | Weak |
| A typed value; a value code sets, such as an outcome, a time, an identifier, a label or a state; text the code ships for every work alike | Adds no one | Lowers nothing (ADR-0371 §3:2, §5:2) |
| A source's text shown to a model by no rule of ADR-0371 §3 | A stranger's | None (ADR-0371 §6:1) |
| A stored record or an input from before its say and level could be recorded | Its home's people's, never a stranger's (ADR-0391 §2:4) | Weak where it is marked as resting on outside content, is an outside episode, or, for an input, is outside by its parties (ADR-0351 §5:1); lowers nothing otherwise (ADR-0371 §5:3) |

> **Normative.** Words a medium marks as forwarded or quoted are those code records so when the
> input arrives, a recorded message's `forwarded_from` among them; where no kind establishes their
> writer, their level is none, as ADR-0366 §5:1's none is "claimed or unknown", and their say a
> stranger's.

> **Normative.** A task's occurrence is no input ADR-0391 §4:1 reads as a signal: its work is
> checked at the level its task records (ADR-0391 §7:1), and its input carries its instruction's
> say and level. Offered to the work that asked, an approval's outcome adds no one and lowers
> nothing (ADR-0368 §4:1).

> **Normative.** A text holding parts of several of the table's rows carries each part's where its
> type records the parts apart, and their says taken together and the lowest of their levels as a
> whole.

> **Normative.** A write that changes or folds a stored record gives it its say taken together
> with the say the write's own rule gives, and the lower of the two levels; it is a new block
> (ADR-0391 §8:1), and no write takes anyone out of a record's say or raises its level.

> **Normative.** A profile field the owner accepts from a suggestion carries the suggestion's say
> and level: accepting is no review under ADR-0391 §10's pick, which stands parked and unbuilt.

> **Normative.** The relay mark changes no say or level recorded on a text (ADR-0392 §6:3); what a
> relayed input counts at in its work is §5:4's.

The forwarded row is ADR-0366 §5:1 read as a level is, of who words come from (ADR-0366 §5:8): a
forward's writer is claimed (ADR-0351 §4:2), and ADR-0371 §6:1, which ADR-0392 §6:6 leaves
standing, counts a source's text shown otherwise at none. At the forwarder's level instead,
the stranger the words add would hold every default grant, each of whose who is anyone (ADR-0376
§3:1), and a forward would act unasked. The owner, quoted in ADR-0392 §12: "A fowarded message
should take on the authority of that person, if its unverified, then it can be anyone". And on
pasted text, quoted in ADR-0391 §15: "If you mean copy and pasted in my own input, then there is no
way to verify it? so it should be treated at my authority unless the model decides that this
shouldnt be. right?"; the model's deciding is the relay mark (§5:4).

The digest's row is the owner's worked case, quoted in ADR-0392 §5: "Then it does the web search,
lowers the authority score". A web page's words reach planning only as findings (ADR-0307 §9:2),
which add no one and carry weak. A producer's or a run's record takes the lowest of what it read
because a further summary changes nothing (ADR-0371 §4:4), and otherwise a stranger's words would
reach a later work through a summary dressed as the assistant's own (ADR-0371 §5's note). The
owner's own act runs on their own surface, where no level enters (ADR-0385 §3:4).

### 4. Where it is stored

> **Normative.** Each record the table below names carries its say and its level in the two names
> ADR-0393 §8:1 reserved, beside its score or label, each a required field with no default, and each
> member that mints such a record takes both as required inputs. A record no writer of §3 puts
> text in, `StoryHeader`, `Conversation`, `ActivationEffect`, `Pin` and `StyleMark`, carries
> neither.

| Store (file) | Records carrying the say and the level |
| --- | --- |
| Memory (`memory.db`) | `EpisodicMemory` and `Memory`, through `RecordEnvelope`; in an episode, `RecordedChannelTrigger`, each `JoinedInput` and each `RecordedInputMessage` |
| Stories (`stories.db`) | Each `StoryNote` and `StorySummaryVersion`; a log line carries those of the record it logs |
| Conversations (`conversations.db`) | `TranscriptMessage` and `NewMessage` |
| Plans (`plans.db`) | `ScheduledTask`, its instruction's; `ApprovalRequest`, its call's; `ObservationRecord` |
| Person model (`person_model.db`) | The profile, each `PersonSuggestion` and each `ProfileChange` |
| Notifications (`notifications.db`) | `HeldNotification`, as its `NotificationCandidate` gives them |

> **Normative.** An input records them where it arrives: the trigger and each joined input for its
> words as a whole, and each recorded message its own. Every other part of an episode, a round, a
> call's values, a digest and an understanding version, is read at the episode's say and level, as
> one record is placed by one score (ADR-0390 §2:2).

> **Normative.** A task's instruction and an approval request's call take the say and level the
> setting or asking work's state holds when acting runs the call that sets or asks (ADR-0394
> §3:5's moment).

> **Normative.** `ScheduledTask.setting_level` stays the setting work's sureness, which its
> occurrence's work carries as ADR-0368 §6:1 built it; its level is its instruction's, and its
> occurrence's work's level of context starts there (ADR-0371 §12's row on ADR-0368 §6:1, §6:3).

> **Normative.** Each store's format steps once for the say and the level, with ADR-0326 §4's
> upgrade and test writing §3's last row onto every record it holds: within ADR-0393 §8:2's step
> for that store where this decision's build lands in the same release as that step, and in a step
> of its own otherwise. The upgrade reads the marks the Context names.

ADR-0393 §8's note is read as written: one step only where the release is one, and the audience
half's lanes (#3800's A3 to A5) write nothing into the reserved names. An episode's parts are read
at its say and level because a later reader sees it whole; its inputs keep their own, so a message
later shown from a place's window is read as it was said.

### 5. A work's say and level, and how code keeps them

> **Normative.** Code keeps a work's say and its level of context on the activation's state: at
> its start, its inputs' says taken together and the lowest of its sureness and its inputs'
> levels; then taken together and lowered with each block a run puts in front of its model, at the
> moment the run hands the model its rendering, and with each joined input and the sureness its
> facts record when it joins (ADR-0368 §2:5). No other step changes either.

> **Normative.** A digest's run is separate work (ADR-0371 §4:5) and is no run for §5:1: what its
> model is shown changes neither the asking work's say nor its level, and its findings count, as
> §3's row gives, when a later run of the work puts them in front of its model. ADR-0394 §3:1's
> mark still meets what the digest was shown.

> **Normative.** A block's say and level are: for a stored record or an input, those recorded on it
> (§3, §4); for a view or a result code builds from records, theirs taken together and the lowest;
> and for findings, a typed value, a value code sets, text the code ships and a source's text shown
> by no rule, §3's rows for them.

> **Normative.** From the understanding version that marks an input relayed, that input counts in
> its work with a stranger taken together with its say, and at none, each input by its own mark
> (ADR-0351 §5:6, §5:11, §5:14; ADR-0392 §6:3; ADR-0371 §6:1).

> **Normative.** Where a work re-ran, the say and level on its state are counted afresh from its
> start and from what its second pass and every later stage are shown, its first pass counting for
> nothing (ADR-0391 §8:4, ADR-0372 §6:8); what its episode already carries stays (§5:6).

> **Normative.** Every record a work writes takes the say and level its state holds when it writes
> it. Its episode takes them at every write of it, first pass included, each met with what it
> already carries as §3:5 has a fold, so the episode carries every retained part's write-time say
> and level, a re-run's first pass among them (ADR-0394 §4:7), and never rises.

> **Normative.** These values are kept and written from the first build, and no model is shown,
> sets or changes them (ADR-0391 §3:1, ADR-0371 §6:3).

This is ADR-0394 §3:1's moment and seam, so one pass over a rendering, a digest's aside, yields the mark, the say and
the level. It is taken here, not left to the checking decision, because the first build writes both
onto everything a work writes, and fixes them (§3:1). The owner, quoted in ADR-0391 §15: "The
difference is authority at input and output. At input, the authority is the least authority of all
of its inputs. At output, its just the authority it had at write-time."

### 6. The count

> **Normative.** This decision adds no mode: nothing it builds decides a read, a call, a send or
> what a model is shown. The checking decision's mode is the one beside ADR-0393 §7:1's, ADR-0394
> §6:1's and ADR-0396 §9:1's.

> **Normative.** From the first build, code writes one log event when a work's episode freezes:
> the work's kind and bounds as ADR-0383 §11:2 codes them; its say's kind (the owner, a stranger,
> or both); its sureness and its level of context, each by level; and how many blocks lowered its
> say and how many its level, by kind (an input, forwarded words, a relay mark, findings, a source's
> text shown by no rule, and a stored record by its kind).

> **Normative.** Each store's upgrade writes one log event: the store, and by kind of record how
> many it gave weak and how many lowers nothing.

> **Normative.** The events carry no record's text, no person's words and no identifier, and go to
> the hub's log alone, as ADR-0383 §11:3 has it.

The evidence before the checking decision's switch: no event of a work in a chat at the owner's own
level that read no outside content shows a stranger in its say or a level below its sureness; a
fall where the owner forwarded or pasted, or after a search, is what that switch will ask about.

### 7. Where the checking decision joins

> **Normative.** This decision decides none of the following, each the checking decision's, and
> each joins at the place named: the check for everyone in a work's say at its level of context
> and its card (ADR-0391 §3:2, §3:3), and the read ceiling with the sight made again as the say
> falls (ADR-0391 §3:4, §3:5), at §5:1's say and level when a call is authorized or a sight made;
> the first card's ground and bar and its joining with ADR-0396's request (ADR-0392 §2, §3; ADR-0396
> §7:2), at the request's say and level (§4:3); the tool list at the ceiling (ADR-0392 §4), at the
> work's facts; the reply line (ADR-0391 §6), at each kind's declaration; the stand-in's retirement
> (ADR-0371 §10), at the level of context; the say's ground for the re-run (ADR-0391 §8:3) and any
> ground for the level (ADR-0372 §6:11), at `rerun_due` (ADR-0394 §4:3) and the episodes' say and
> level; and a task's fetch (ADR-0391 §7), at its task's say and level and ADR-0394 §2:5.

### 8. Relationship to earlier decisions

> **Normative.** This decision supersedes nothing.

It fills ADR-0393 §8:1's names as its note left to this half, and states for one person what
ADR-0371 §5, ADR-0391 §2 and ADR-0392 §6 rule. Where they are silent it decides, replacing no
clause: a producer's level, the owner's own act, an accepted suggestion (§3:6), an episode's parts.

Read through and standing: ADR-0366 §5:1, §5:7, §5:8; ADR-0368 §2:3 to §2:6, §3:4, §4:1, §6:1,
§6:3, §7:2, §9:8; ADR-0371 §3, §4:4, §4:5, §5, §6:1 to §6:3, §10 and §12; ADR-0391 §2, §3:1, §3:5,
§5, §7:1, §8:1, §8:4 and §10; ADR-0392 §6; ADR-0351 §5:1, §5:6, §5:11, §5:14; ADR-0374 §2:2;
ADR-0376 §3:1; ADR-0382 §2; ADR-0384; ADR-0385 §3:1, §3:4; ADR-0390 §2:2; ADR-0393 §2:3, §8, §9;
ADR-0394 §3, §4:1; ADR-0326 §4; ADR-0383 §11:2, §11:3.

### 9. The `core` changes building it would need

Named so the build is scoped, and made by none of this decision. Golden rule 5 makes each breaking.

- **`core/types.py`:** the say, its taken-together function and §2:5's refusing function, and the
  two forms of §2:4 (§2); the say and the level on every type of §4:1's table, and on
  `NotificationCandidate`, each required (§4). `Sureness` is the level unchanged.
- **`core/protocols.py`:** on `MemoryStore`, `MemoryWriter`, `StoryStore`, `ConversationStore`,
  `PlanStore`, `PersonModelStore`, `NotificationStore` and `NotificationWriter`, every member that
  mints such a record taking its say and level as required inputs (§4:1), each conformance suite
  gaining it. No new Protocol, and no member of `AssistantEngine`.
- **Labels:** §4:5's steps, and `PROTOCOL_VERSION` once, in the lane that first puts a changed
  model on the wire (ADR-0124 §9:2).

The keeping and the events are `orchestration/`'s. Every other name is the build's.

### 10. A build cut

An outline, in order, each with what it touches in `core`; the coordinator redraws it.

1. The say and its two functions (`types`: the say, the two forms; no store).
2. The say and level in memory, inputs included (`types`: `RecordEnvelope`, the trigger, the joined
   input, the recorded message; `protocols`: the memory store and writer). Rides #3800's A3 step
   where it lands in A3's release.
3. In stories and conversations (`types`, `protocols`: their records and minting members). Rides
   A4's steps on the same terms.
4. In plans, the person model and notifications, a task's and a request's (the same). Rides A5's.
5. The keeping, the write sites and the count (`orchestration/`; no `core` change), after #3800's
   R2 and R3, which put the cut and the re-run on the activation's state. Deploy.

The checking decision's lanes follow; its switch is the first build in which any value decides.

### 11. Open issues on this ground

The table settles none in full; each is left to the checking decision, for the reason given.
**#2798**: a summary takes the lowest level it read, as sticky as the mark; whether it gates a call
is the stand-in's retirement, and cleaning ADR-0391 §14's further decision. **#2856**: an episode
in the window carries its level; whether it bears on an unrelated request is a re-run ground for
the level, and the memory gate is ADR-0371 §14's. **#3796**: the reply line's. **#2846, #2878**:
they go with the stand-in; §5:1 counts what a run is shown, planning's reading. **#3055**: its
findings carry weak as every digest's; whether it is digested is digesting's. **#3453**: its
instruction carries its setting work's level; the withholding is the mark's reader, the shed a
re-run ground. **#3514, #3515, #3516, #3560**: they decide what a reader shows, which no say or
level decides; §5:4 reads each input by its own mark.

### 12. What this decision leaves to others

- **The checking decision:** each point §7 names, and the issues of §11.
- **The owner:** ADR-0391 §10's two points, among them whether a review cleans a text.
- **ADR-0371's further decisions:** the direct reads (§3:6), the spawn and fixed shapes (§4:6).
- **Milestone 24:** a say naming another person or a group; a person's writing in another's work.
- **The decision on event-started work:** a signal's say and its connection's set (#3798, choice 2).
- **The next prompt review:** how a model is told a say or a level, if it is.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 13. Whose each point is

The owner's: the milestone's scope and the delegation, in the words the Authorization quotes, and
the four sentences §3 and §5 quote from ADR-0391 §15 and ADR-0392 §5 and §12, each as those
decisions record them and on which §3's forwarded, pasted and digest rows and §5:1 rest. **Everything
else is this decision's, the coordinator's proposal under delegated ratification, not an owner
ruling:** the say as a value apart from the people set, its two forms and the refusal (§2); every
row of §3's table and §3:2 to §3:7, the forwarded words' none, a task's occurrence and a producer's
level among them; the stores, fields and steps (§4); the keeping, taken here, the relay mark's none
and the episode's writes (§5); no mode, and the events (§6); and §7 to §12.

## Consequences

- Every text says whose say it was written under and how sure the hub is of its source; what a
  work writes after a page, a forward or a paste carries what the work then held.
- Nothing a person sees or is asked changes until the checking decision's switch; then a work
  holding a forward or a marked paste is at none, and one shown findings at weak.
- Labels are written from the first build and are fixed, so a fault in the keeping is not undone
  by a later fix; the count is how it is caught.
- **Revisit** with the checking decision, when a second person is admitted, or once the owner rules
  ADR-0391 §10.

## Alternatives considered

- **The say as a people set.** Set aside (§2): it combines the other way.
- **Forwarded words at the forwarder's level.** Set aside (§3's note): the stranger would act
  unasked under every default grant.
- **Keeping left to the checking decision, and the first build writing the home's people's say.**
  Set aside: it would fix the owner's say on every reply a forward's work writes.
- **A mode that holds the labels until a switch.** Set aside: labels only narrow what a later
  work may do, nothing reads them before the checking decision's switch, and records written in
  the meantime would carry the upgrade's reading for good.
- **Per-call fields in the episode.** Set aside: a later reader sees the episode whole, at its one
  say and level, and a call that leaves it, a task or a request, carries its own.
