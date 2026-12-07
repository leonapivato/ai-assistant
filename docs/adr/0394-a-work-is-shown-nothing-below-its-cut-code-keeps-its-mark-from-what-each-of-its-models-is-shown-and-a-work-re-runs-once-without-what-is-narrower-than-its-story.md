# 394. A work is shown nothing below its cut, code keeps its mark from what each of its models is shown, and a work re-runs once without what is narrower than its story

- Status: Partially superseded by ADR-0404 (§4:7's *no part is left out of what a reader of the episode is shown*, for a model's reading of an episode holding its re-run and a later version: no model is shown a replaced version's text; its one score stands) and ADR-0410 (§2:2, in *what they put in front of any work*, for what a work is shown without asking) and ADR-0412 (§2:2, in *unbounded by its floor*: the first pass is bounded by it; §4:1, on the audience's side: the cut is the floor, no link read; §4:3, in *on any ground*: the voices' ground and understanding's ask; §4:7, in the meet of the writes that recorded the episode: it is placed by the mark at freezing) and ADR-0432 (§5:1's `guard` and `unguard` row, in what it gives `unguard`, from the build's last lane: it does not stand)
- Date: 2026-11-29
- Scope: decision D2a of milestone 23, "Every place has an audience, and sends are checked"
  (acceptance [#3798](https://github.com/leonapivato/ai-assistant/issues/3798), batch
  [#3800](https://github.com/leonapivato/ai-assistant/issues/3800)), the reading side of the
  second contract decision of its audience half. For a hub that admits the owner alone, it decides
  what a work is shown and what it reaches only by a fetch (§2); how code keeps its mark (§3); the
  cut and the re-run by story (§4); what becomes of today's audience machinery (§5); what the first
  build counts, and the switch (§6); and where the sending and the authority decisions join (§7).
  §8 records what it does to earlier decisions, §9 the `core` changes, §10 the build cut, §11 what
  it leaves, and §12 whose each point is.
- Authorization: the owner's words, verbatim. On 2026-11-23, "Yes, scope milestone 1", to "Do you
  accept the five-milestone order for the build plan?"; the order is in #3798's first paragraph.
  On 2026-11-29, "Yes, agreed", to "Do you agree this scope for milestone 23?", the scope being what
  #3798 records with seven picks of the coordinator's, which that answer accepted and nothing more.
  On 2026-11-29, "continue through m23 without me, im going to sleep, use you best judgment", the
  delegation under which the coordinator ratifies this decision. The owner ruled nothing about what
  is shown, the cut, the re-run's mechanics or the machinery: every rule below is **the
  coordinator's proposal under delegated ratification, not an owner ruling** (§12). The coordinator
  assigned 0394 and ratifies it, under that delegation, once its reviews are green.
- **Contract-surface decision; a decision only.** This document changes no Protocol, type, field
  or code. It decides `core` types (§9), so it takes the adversarial and the architecture review.
  Building it is a breaking change under golden rule 5.
- **Partially supersedes** ADR-0286 (§3:3, in the addition alone), ADR-0309 (§3:1's table, in the
  addition alone), ADR-0390 (§8:1's `owner_records` row, in its reach) and ADR-0383 (§10:1, in
  `admits_owner_placed` alone; §10:3, in how the flag is made), as §8 records.
- Partially superseded: 2026-12-01 by [ADR-0404](0404-the-episode-of-a-work-that-re-ran-carries-its-second-passs-say-and-level-and-no-model-is-shown-what-its-re-run-replaced.md) — §4:7, in "and no part is left out of what a reader of the episode is shown", for a model's reading of an episode whose record holds its re-run and a version recorded after it: no model is shown a version the re-run replaced, the look-up's full view saying how many and the news showing no meaning while one is latest (ADR-0404 §3:1, §3:2). The episode's one score, the first pass's mark met in, stands (ADR-0404 §4:2), as does every other clause. This replacement takes effect on ratification of ADR-0404. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-02 by [ADR-0410](0410-what-a-work-is-shown-without-asking-is-chosen-by-the-voices-of-its-own-inputs-and-anyone-may-note-what-it-relied-on.md) — §2:2, in *what they put in front of any work*, for what a work is shown without asking alone (ADR-0410 §2:1): only what ADR-0410 §2:2 chooses by the voices of the work's own inputs; *unbounded by its floor* stands. Every other clause stands. This replacement takes effect on ratification of ADR-0410. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-03 by [ADR-0412](0412-privacy-is-who-may-see-a-thing-and-audience-who-will-see-a-place-a-work-starts-at-its-places-privacy-only-its-own-models-make-it-more-private-and-it-writes-only-where-its-privacy-covers-the-audience.md) — §2:2, in *unbounded by its floor*: the first pass is bounded by it (ADR-0412 §3:2). §4:1, on the audience's side: the cut is the floor, and no link's audience or score is read (ADR-0412 §3:3). §4:3, in *on any ground ADR-0372 §6:11 admits*: the voices' ground and understanding's ask, not the audience's (ADR-0412 §3:4, §4:3). §4:7, in *the meet ADR-0393 §4:3 and §4:5 give the writes that recorded them and the freezing*: the episode is placed by the mark at freezing (ADR-0412 §6:1). Every other clause stands. This replacement takes effect on ratification of ADR-0412. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-07 by [ADR-0432](0432-unguard-retires-with-the-builds-last-lane-and-nothing-replaces-it.md) — §5:1's `guard` and `unguard` row, in what it gives `unguard`, from the build's last lane: `unguard` does not stand, that lane removing it (ADR-0432 §2:1, §4:4). Every other clause stands. This replacement takes effect on ratification of ADR-0432. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0370 bounds what is put in front of a work by its floor (ADR-0370 §3:2), lets it reach anything
narrower only by a fetch, and has code keep its mark from what its episode records its models were
shown (ADR-0370 §4:5). ADR-0372 starts the floor at a place's start level (ADR-0372 §5:1), takes a
cut after the first pass from the stories it links, and re-runs a work once without what is below it
(ADR-0372 §6, §7). ADR-0390 made each stored record's one score its audience label (ADR-0390 §2:1)
and disposed of the posture and its flags (ADR-0390 §8:1). ADR-0393 put the score on every stored
record, recorded the floor, and kept room for the mark (ADR-0393 §4, §5:3), leaving how the mark is
kept, the posture, the re-run and their counts to the second decision of the half (ADR-0393 §9:1).
That decision is two documents: this one, the reading side, and ADR-0396, the sending side, which
merged first and reads the mark this one keeps (ADR-0396 §4:2).

**The code today** (`origin/main` at `4c643b2cc`). Every pass the engine starts mints
`BoundedAudienceSupply` (`Engine._line_turn`, `_phases_turn`, `_phases_event`, `_approval_turn`,
`_task_turn`), so `admitted_to_understanding` withholds nothing, and makes `owner_records` from it
by `admits_owner_placed`, so every note and summary `SummaryVisibility` decides is shown.
`project_episode` in `core/episode_encoding.py` takes `owner_records` as an argument. No stage
records what its model was shown beyond planning's labels (`EpisodeProcessingRecord.labels`,
ADR-0307 §5:7). The controller has no re-run rule, and `ActivationState` holds the activation's
working facts in memory alone.

**Words.** A work, a place, a floor, a mark, a ceiling, a fetch, to put in front and a send are
ADR-0370's; a block, an audience label, a start level, the first pass, the cut, a story's audience
and below the cut ADR-0372's; a score and a stored record ADR-0390's; a sight and a bound store
ADR-0383's; the people set and its meet ADR-0393 §2's; the posture ADR-0383 §10:1's. A block's
**people** are those who may see it for the mark (§2:1), and it is **below** a set where they do not
take in everyone in that set (ADR-0372 §6:4). A **run** is one run of a stage whose
model is shown a rendering: understanding, a planning round, a digest. The **sending decision** is
ADR-0396, which calls this one "the reading decision"; the **authority decision** is milestone 23's
contract decision for its authority half, unwritten. ADR-0393's "send decision" is this decision and
the sending decision together. A bare
section reference, such as §4:3, is to this decision.

## Decision

We will have every stage after a work's first pass put in front of it only what is not below its
cut, record what each run's model was shown and keep the mark from it, take the cut and re-run once
by a controller rule, retire the flags ADR-0390 retires, and count all of it before it decides.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision rules a hub that admits the owner alone (ADR-0393 §1:2). It admits
> no one, and a group or another person's place, record or bound is milestone 24's.

> **Normative.** Until the lanes it scopes have merged and §6's switch is deployed, nothing in it
> changes what the running hub reads, shows, asks or sends.

### 2. What a work is shown

> **Normative.** A block's people are: for a stored record, its score; for a work's input, a
> message shown from a place's window and a joined input, the audience label recorded on it
> (ADR-0393 §5:1, §5:2); for a view or a result code builds from records, the meet of theirs;
> for what a call reads through an account, the people ADR-0390 §3:4 gives a record brought in
> from it (ADR-0390 §6:2); for a task's occurrence and its instruction, the mark its task records,
> and for an approval's outcome, the mark its request records (ADR-0370 §4:3, ADR-0393 §5:4),
> which are also those inputs' labels and so their floors (ADR-0370 §3:1, ADR-0372 §5:1); and for
> outside text and the text code ships or the owner sets for every work alike, anyone (ADR-0370
> §4:4).

> **Normative.** On a work's first pass the stages put in front of it what they put in front of
> any work, within its sight (ADR-0383 §6) and its posture (§5:1), unbounded by its floor
> (ADR-0372 §6:1); save that a work with no sender is shown on its first pass only what is not
> below its floor (ADR-0370 §3:3).

> **Normative.** After the first pass, every stage that renders for a model of the work, the
> second pass's included, puts in front of it only blocks not below its cut (ADR-0372 §6:5),
> deciding record by record before it renders, so a view built from records is built from those
> not below the cut. A work's own inputs are never below it.

> **Normative.** A fetch is any look-up or pull planning makes (ADR-0307 §6:6, ADR-0358 §6), each
> read through the work's bound stores and bounded by its sight: nothing is left out of what a
> fetch returns for being below the cut, save that a work with no sender fetches only what is not
> below its floor (ADR-0370 §3:3). What it returns meets the mark when it is shown (§3:1).
> This milestone builds no further general call (ADR-0372 §5:3).

> **Normative.** A task's work and a standing rule's are works with no sender for §2:2 and §2:4
> until the authority decision builds ADR-0391 §7, which joins at their sight (ADR-0383 §6:5) and
> at those clauses' last limbs; an approval's outcome's work stays one.

The cut never takes out a work's input: the cut is no wider than the floor, which is the meet of its
inputs' labels. In this milestone a message's work has the owner as its floor unless its chat's
start level is set to anyone. A task's occurrence and an approval's outcome start at the mark their
record carries: the home's people while ADR-0393 §4:4 holds, and afterwards the setting or asking
work's mark, which is anyone where that work saw nothing narrower in a chat set to anyone. An
informational event's work starts at anyone, its place declared by no kind (ADR-0393 §3:2), so it is
shown only what is scored anyone; no connection pushes events (#3798, choice 2).

### 3. How code keeps the mark

> **Normative.** Code meets a work's mark with the people of each block a run puts in front of
> its model, at the moment the run hands the model its rendering, and with a joined input's label
> when it joins (ADR-0370 §4:2, §8). No other step meets it: recall, the story-links stage,
> authorizing and acting run no model, and a tidy-up is a run of upkeep (ADR-0384 §6:1) whose
> result never reaches the work (ADR-0307 §7:1).

> **Normative.** `ActivationUnderstanding`, `PlanningRound` and `ActivationDigest` each gain
> **shown**: the meet of the people of every block that run's rendering put in front of its model.
> The mark is the floor met with the shown of every run that counts (ADR-0372 §6:8) and with each
> joined input's label.

> **Normative.** From the first build, code keeps the mark on the activation's state, met at
> each point §3:1 names. Each shown, and `EpisodeProcessingRecord.mark` (ADR-0393 §5:3) as it
> stands after each run that follows the cut (§4:1) and at freezing, are written from the deploy in
> which ADR-0393 §4:4 ends, and not before; no mark is written before the cut is taken, so none is
> written that a re-run would widen (ADR-0393 §5:5).

> **Normative.** For ADR-0393 §4:4 and ADR-0396 §8:2, this decision's keeping of the mark is built
> in the build of §6's switch, in which its mode decides; the build in which it only counts is not
> it. So ADR-0393 §4:4 ends in the first build holding both that switch and ADR-0396 §9's, and from
> then a record a work writes is scored as ADR-0393 §4:3 rules.

> **Normative.** A task records as its mark (ADR-0393 §5:4) the mark of the work that set it,
> on the activation's state when acting runs the call that sets it; an approval request, the
> asking work's when acting runs the call that asks; each the home's people while ADR-0393 §4:4
> holds.

> **Normative.** No model is shown, sets or changes a mark or a shown (ADR-0370 §4:5); and nothing
> but a re-run (§4:4) takes anything out of what a mark has met.

The mark is in memory, on `ActivationState`, from the first build, so the sending decision's
check, and its count, read the mark as it stands when a call is authorized (ADR-0396 §4:2, §9:2). A pass the hub's stop
closes ends with its work (ADR-0286 §7), so nothing needs the mark across a restart before it is
written.

### 4. The cut and the re-run

> **Normative.** Code takes a work's cut once its first pass's understanding is recorded, on the
> activation's state: the meet of its floor and, for each member that version's `story_links`
> names (ADR-0300 §6:7), that story's audience or that activation's episode's score as it stands.
> With no link it is the floor. A later join meets it with the input's label (ADR-0372 §6:6).

> **Normative.** A story's audience (ADR-0372 §6:3) is the meet of the scores of its activation
> members' episodes and the audiences of its story members, each read as it stands through the
> work's bound stores; a member a bound store does not give back narrows nothing, as one whose
> episode is gone (ADR-0289 §4:7).

> **Normative.** `ControllerRule` gains `rerun_due`, its row immediately before `not_understood`,
> so it is decided before the story-links decision (ADR-0372 §7:1). It answers where the work's
> cut is taken, it has not re-run, and its first pass was put in front of any block below its cut
> on any ground ADR-0372 §6:11 admits; it makes `recall` due, and every understanding version the
> work has recorded by then is its first pass's, replaced by the re-run.

> **Normative.** On a work that re-ran, `not_understood` reads only versions recorded after it
> re-ran (ADR-0332 §3:9), so understanding runs once more; recall runs at most three times on its pass
> and understanding once more than its inputs (ADR-0308 §2:10, ADR-0332 §3:9, as ADR-0372 §7:2
> admits); and the mark is met afresh from the floor, its first pass's shown counting for nothing
> (ADR-0372 §6:8).

> **Normative.** The second pass's recall searches as the first run does and keeps only what is
> not below the cut; its understanding is shown its windows, candidates and recall as §2:3 has
> them, and nothing the first pass found or wrote (ADR-0372 §6:7). Every later stage reads the
> second pass's version and recall.

> **Normative.** `EpisodeProcessingRecord` gains `rerun`, unset until the second pass's run of
> recall ends and then set once, as ADR-0286 §3:3 admits a field taking a value: that run, beside
> `recall`, which keeps the first pass's; and how many understanding versions the work had
> recorded when it re-ran, elided ones counted (ADR-0276 §7:4), each a replaced version of its
> first pass (ADR-0372 §6:9). No recorded version changes. Planning is given `rerun`'s recall in
> place of `recall` where it is set.

> **Normative.** The episode of a work that re-ran is one stored record with one score (ADR-0390
> §2:1, §5:2): its first pass's parts are placed by that score (ADR-0390 §2:2), which is the
> meet ADR-0393 §4:3 and §4:5 give the writes that recorded them and the freezing, and no part
> is left out of what a reader of the episode is shown.

The re-run does what the owner ruled for the running work: what it sends and fetches is decided
from the second pass alone. The stored episode cannot follow: one score, set by its writes and never
widened but by a person (ADR-0390 §3:2, §4:1), already narrowed when the first pass was recorded,
and narrowed again along what it names (ADR-0390 §5:5). So a later work linking it starts at that
score. Placing the first pass apart within the episode was ADR-0372 §6:9's answer before ADR-0390
§5:2 ruled out a record seen in part (Alternatives).

### 5. Today's audience machinery

> **Normative.** Each mechanism the table names takes the disposition it gives, from §6's switch,
> and none changes before.

| Built | Decided by | Becomes |
| --- | --- | --- |
| `TurnSupply`, `BoundedAudienceSupply`, `UnboundedAudienceSupply`, `admitted_to_understanding` (`orchestration/disclosure.py`) | ADR-0199 §1, ADR-0204 §2, ADR-0217 §2, ADR-0383 §10:1 | Stands as who perceives a channel (ADR-0390 §8:1), minted at each pass as built, and applied before the cut as a conjunct |
| `_speakable` | ADR-0199 §3, ADR-0217 §2:1 | Stands; its fourth read is whether the score is anyone (ADR-0393 §4:1) |
| `admits_owner_placed` | ADR-0303 §3:9, ADR-0383 §10:3 | Removed (ADR-0390 §8:1) |
| `owner_records` at the five passes ADR-0383 §10:3 names, and `project_episode`'s argument | ADR-0307 §6:4, ADR-0312 §4:3 | Set true at those passes, not from the posture: one score places all of a record (ADR-0390 §2:2), so no audience a pass reads shows a record in part; the four projections ADR-0383 §10:4 leaves at `False` stay so (§5:3) |
| `SummaryVisibility` (`orchestration/story_privacy.py`) | ADR-0303 §3:9, ADR-0304 §4 | Removed: a note and a summary version are shown where their own score is not below the reader's cut, after the first pass, and otherwise as the posture admits them; ADR-0304 §4:2 stands |
| `SuppliedRecords.withheld` and the placement an episode is stamped with | ADR-0204 §2, §3 | Stand; the stamp meets the episode's score (ADR-0393 §4:5) |
| `guard` and `unguard` on `AssistantEngine` | ADR-0217 §7 | Stand as ADR-0390 §8:1's acts on a memory's score; the cut and the mark read the score they write |

> **Normative.** The posture and the cut are two conjuncts on what is put in front: neither is
> read for the other, and neither lifts what the other withholds.

> **Normative.** ADR-0390 §8:1's row retires `owner_records` as the five passes of ADR-0383 §10:3
> make it from the posture, and no further. At the four projections ADR-0383 §10:4 leaves at
> `False` the value is the same for every reader and reads no audience: it is a projection's choice
> of what it renders (ADR-0312 §4:3), not a gate on who may see and none of the reduced forms
> ADR-0390 §5:2 names, and it stands.

The posture is who perceives the place a work began in, every kind of this milestone declares its
places private but an event's, and an event's place takes no message (ADR-0276 §4), so every pass
stays bounded and the posture withholds nothing new. ADR-0370 §3:4's reading of the pass's audience
as the floor is §2:2 and §2:3, beside the posture rather than inside it. Which tools and offers a
work is shown, ADR-0324 §4:6's offer among them, is ADR-0392 §4's.

**Open issues on this ground.** #2846 and #2878 are about the outside-content mark,
`PlanningRound.notes_marked` and the authorizer's reading of it (ADR-0306 §4:4), which the authority
decision retires (ADR-0371 §10; #3798, B). §3:2's shown is the audience side, and settles neither;
both are left to that decision.

### 6. The count, and the switch

> **Normative.** Whether this decision's reads decide or only count is one value of
> orchestration's, beside `SightMode`, ADR-0393 §7:1's mode and ADR-0396 §9:1's and apart from
> each, fixed at construction by the composition root and read from no setting or running act; the build that adds the cut counts,
> and a later build switches it.

> **Normative.** While it counts, every stage puts in front of a work what it puts today,
> `rerun_due` never answers, and code takes the floor, the cut and the mark on the activation's
> state as §3 and §4 have them.

> **Normative.** While it counts, code writes one log event when it takes a work's cut: the
> floor's and the cut's kinds (anyone, the owner, no one), how many links the first pass named,
> whether the work would have re-run, and how many blocks of its first pass were below the cut,
> by kind of record; and one at each later run, of how many blocks the cut, or on a first pass a
> floor under §2:2, would have kept from that run, by kind; each with the work's kind and bounds
> as ADR-0383 §11:2 codes them.

> **Normative.** The events carry no record's text, no person's words and no identifier, and go
> to the hub's log alone, as ADR-0383 §11:3 has it.

> **Normative.** The switch puts in front only what §2 allows, lets `rerun_due` answer, and starts
> §5's dispositions; the writes of §3:3 start at the deploy §3:4 names.

The evidence before the switch is that no event of a work whose floor is the owner alone, a chat at
its own level, the line, and, while ADR-0393 §4:4 holds, every task and approval, counts a re-run or
a block kept back: its cut is the owner, and every record of this milestone takes the owner in.

### 7. Where the other decisions join

> **Normative.** This decision decides none of the following, each the sending decision's but
> the last two, the authority decision's, and each joins at the place named: which calls are
> sends, a send's audience, the check and its card, and its count, which ADR-0396 decides, at the
> mark on the activation's state (§3:3) and §3:4's build; a task's fetch, at §2:5; and the say's ground for the re-run
> (ADR-0391 §8:3) with the sight made again after it (ADR-0391 §8:4), at `rerun_due`'s "any ground"
> (§4:3), so one re-run serves both scores.

### 8. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0286,
> ADR-0309, ADR-0383 and ADR-0390 and in a dated header note on each, atomically with this ADR under ADR-0070 and
> ADR-0082, preserving their ratified bodies. They take effect on its ratification.

| Clause | Becomes |
| --- | --- |
| ADR-0286 §3:3, the differences a revision may carry | In the addition alone: `rerun` taking a value once (§4:6) |
| ADR-0309 §3:1's table, the controller's rules in order | In the addition alone: `rerun_due` immediately before `not_understood` (§4:3) |
| ADR-0383 §10:1, the posture untouched, `admits_owner_placed` among it | In `admits_owner_placed` alone: removed at this decision's switch (§5:1), as ADR-0390 §8:1 disposes |
| ADR-0383 §10:3, `owner_records` made from the posture by `admits_owner_placed` | In how the flag is made: set true at the five passes (§5:1); what it answers stands |
| ADR-0390 §8:1's row retiring `owner_records`, `admits_owner_placed` and `SummaryVisibility` | In its reach: `owner_records` as the five passes make it from the posture; the four projections ADR-0383 §10:4 leaves at `False` stand (§5:3) |

Read through and standing: ADR-0370 §3:1 to §3:4, §4:1 to §4:7, §8; ADR-0372 §5, §6, §7; ADR-0390
§2, §3, §4:1, §5:2, §5:5, §8 save its row above; ADR-0391 §7, §8; ADR-0392 §4; ADR-0393 §4:3 to §4:5, §5, §7, §9;
ADR-0396 §4:2, §8, §9;
ADR-0383 §6, §7:10, §10:2, §10:4, §11; ADR-0384 §6:1; ADR-0199 §1, §3; ADR-0204 §2, §3; ADR-0217
§2:2 to §2:4; ADR-0276 §4; ADR-0282; ADR-0286 §7; ADR-0289 §1:3, §4:7; ADR-0300 §6:7, §6:10, §6:11;
ADR-0303 §3:9 and ADR-0304 §4, each read through ADR-0390 §2:2; ADR-0307 §5:7, §6; ADR-0308 §2;
ADR-0309 §3; ADR-0312 §4; ADR-0332 §3:9 to §3:12; ADR-0358 §6, §10:3 to §10:5.

ADR-0393 §4:7 cites ADR-0307 §7 for a block's label; labels are ADR-0307 §5. ADR-0372 §6:9 places
each part of a first pass apart; ADR-0390 §2:2, as it supersedes that clause, places it by its
score, which §4:7 reads as the episode's.

### 9. The `core` changes building it would need

Named so the build is scoped, and made by none of this decision. Golden rule 5 makes each breaking.

- **`core/types.py`:** shown on `ActivationUnderstanding`, `PlanningRound` and `ActivationDigest`
  (§3:2); `rerun` on `EpisodeProcessingRecord`, with `episode_extends` admitting it (§4:6); `ControllerRule.rerun_due` (§4:3). The mode of §6:1 and its events are orchestration's.
- **`core/episode_encoding.py`:** `episode_extends` admitting `rerun` taking a value (ADR-0286
  §3:2); `project_episode` projecting `rerun` and which versions it replaced in its full view
  (ADR-0358 §10:3); its `owner_records` argument unchanged (§5:1).
- **`core/protocols.py`:** none. The cut reads `StoryStore` and `MemoryStore` through members they
  have; the mark and the cut are on `ActivationState`, in `orchestration/`.
- **Labels:** `MEMORY_RECORD_FORMAT` once for §3:2's and §4:6's fields, in ADR-0393 §8:2's step where
  both land in one release and in a step of their own otherwise, with ADR-0326 §4's upgrade and
  test; `PROTOCOL_VERSION` once, in the lane that first puts a changed model on the wire (ADR-0124
  §9:2).

Every other name is the build's.

### 10. A build cut

An outline, in order, each with what it touches in `core`; the coordinator redraws it.

1. The fields, the rule's member and the mode (`types`: the three runs, `EpisodeProcessingRecord`,
   `ControllerRule`; `episode_encoding`: `episode_extends`, the full view). Follows ADR-0393's lanes 1 to 3.
2. Each block's people at each stage that renders, the floor and the cut on the activation's
   state, and the count of what the cut would keep back (no `core` change).
3. The re-run: `rerun_due`, the counts that admit its runs, the second pass and `rerun`,
   counting (no `core` change).
4. The keeping: the mark at each point of §3:1, shown, a task's and a request's mark (no `core`
   change).
5. §5's dispositions behind the mode (no `core` change); deploy counting; read the counts; switch.

### 11. What this decision leaves to others

- **ADR-0396:** each point §7 names as the sending decision's.
- **The authority decision:** the say, its ground for the re-run and the sight after it, a task's
  fetch, the outside-content stand-in with #2846 and #2878, and which tools a work is shown.
- **Milestone 24:** a second person's place, record or bound; a group; a person's act on a score.
- **The next prompt review:** how a model is told its cut or that it re-ran, when it fetches, and
  the words of a fetch's result.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 12. Whose each point is

The owner's: the milestone's order and its scope, in the words the Authorization quotes, which
accepted #3798's scope and seven picks and nothing more, and the delegation. **Everything else is
this decision's, the coordinator's proposal under delegated ratification, not an owner ruling:** a
block's people, the first pass's bound and the cut's record-by-record reading, the fetch as the
look-ups planning has and no further call (§2); the meeting points, shown, the mark in memory until
ADR-0393 §4:4 ends and what ends it, and a task's and a request's mark (§3); where the cut is taken
and kept, a story's audience read through the bound stores, `rerun_due`, the counts, the episode's
fields, and the episode's one score (§4); every row of §5 that ADR-0390 §8:1 does not name, and the
reading of those it does; the mode and the events (§6); and §7 to §10.

## Consequences

- In a chat the owner left at its own level and on the line nothing a work is shown changes: the
  cut is the owner. A task's or an approval's work is the same while its record's mark is the
  owner; one set or asked by a work whose mark was anyone starts at anyone, shown and fetching only
  what is scored so.
- In a chat the owner set to anyone, a work on a new matter is shown, after its first pass, only
  what is scored anyone, the person block and earlier private turns included, and re-runs once
  where its first pass saw more; what it needs of the rest it fetches. A task's work, an approval's
  outcome's and an event's fetch nothing below their floor.
- A work that re-ran spends one more run of recall and of understanding; its stored episode keeps
  the score its first pass gave it, so a later work continuing that matter starts there.
- **Revisit** when a second person is admitted, or if re-runs fire on most works in a wide chat.

## Alternatives considered

- **Place a first pass's parts apart within the episode**, as ADR-0372 §6:9 first had it, so later
  readers keep the re-run's width. Set aside: a stored record has one score and no reduced form
  (ADR-0390 §2:1, §5:2), and an episode scored wider than the finds it records would break the rule
  along names (ADR-0390 §5:5) that keeps a shown name from pointing at a withheld record. It needs a
  decision amending ADR-0390, not this one.
- **Bound the posture by the floor**, minting `UnboundedAudienceSupply` where the floor is anyone.
  Set aside: the posture is who perceives (ADR-0390 §8:1), and ADR-0199 §3's classes would then
  withhold by the owner's own setting of a private chat's level.
- **A new general fetch call** (ADR-0372 §5:3). Not built: the look-ups planning has fetch any
  record, and a new call's words are the next prompt review's.
- **Keep the cut on the episode.** Not taken: nothing reads it after the work ends, and the counts
  carry what the switch needs.
