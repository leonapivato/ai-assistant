# 446. A channel item's referent stored without its score takes its trigger's where its window came with the trigger, and its version's with its episode's otherwise

- Status: Proposed
- Date: 2026-12-09
- Scope: the score the memory store's upgrade gives a `channel_item` referent that holds a text
  and was stored with no score, in the step that first requires one (the change that closes
  #4081, draft PR #4119) and in any later step that meets such a row. It does not end with the
  build. It states its status and scope (§1); the two rules (§2); why neither score alone (§3);
  what it is and what it moves (§4); who holds such rows (§5); earlier decisions (§6); and whose
  each point is (§7).
- Authorization: the coordinator's ruling of 2026-12-09, given to the lane that wrote this
  decision, which the coordinator assigned 0446; its rule for a text whose score the stored
  episode does not record given anew after that lane stopped on the first one (§7). The work is
  owner-directed and under no milestone (the owner, 2026-12-06: "do the one build, no milestone
  needed"). No other owner sentence is quoted, and none was asked: **every rule below is the
  coordinator's ruling, and every wording this decision's own** (§7).
- **A decision only.** It changes no Protocol, type, field, store, stored shape, wire frame or
  code. It decides what one upgrade step writes into stored episodes, so it takes the adversarial
  and the architecture review.
- **Partially supersedes** ADR-0417 (§6:2, for such a referent alone), as §6 records.

## Context

ADR-0417 §6:2: "Every element of an episode's processing record that holds a text the activation
saw or wrote carries that text's score as one part". On `main` at `38441e8bf` an
`UnderstandingReferent` of kind `channel_item` carries one only where it names a stored transcript
message, the hub chat's, whose score the window read: `_supplied_item` gives a supplied item none,
`_message_item` gives a line's message none, and `episode_part_scores` takes in nothing from a
referent storing none (issue #4081). PR #4119 makes construction give each such referent the score
its text's block contributed to the activation's score (ADR-0438 §2:3): for a supplied item, and
for a line's message that came with the input, the trigger's; for a line's message listed as a
block of its own, that block's. Its type then requires the score, and the memory store's upgrade
has to give one to every such referent stored without.

**What a stored episode records of that score**, read at `38441e8bf`:

- **A supplied item: exactly.** An event's window is `SuppliedWindow(working.input.context)`
  (`Engine._windows_stage` in `orchestration/engine.py`); the trigger is admitted with
  `context=input.context` (`orchestration/activation_state.py`) and stores it on
  `RecordedChannelTrigger.context`; a `JoinedInput` holds no context, so no joined input brings a
  window. `understanding_blocks` lists the trigger as the input's block, which contributes its
  stored score (`score_of_block` in `orchestration/cut.py`).
- **A line's message: not at all.** Its block is its window's `LineMessage.people`, a `Recorded`
  that the window built from the reader's records or another episode's score. The processing
  record keeps of the referent only its `kind`, its `id` (`message:N`), its `source` and its
  `excerpt`, and the window's links to the episodes that took messages in are the reader's records,
  not the memory store's.
- **A quoted message: not told apart.** A line's message the input quotes is in the input's block,
  but `RecordedInputMessage` records no message it replies to, so a stored referent to one cannot be
  told from a referent to a message with a block of its own.

PR #4119's first upgrade gave every such referent its own version's score. Its architecture review
blocked on that: it "substitut[es] the understanding version's score for the cited text's score
without an ADR authorizing that substitution", and directed "Recover the input/source score where
recorded; ratify an explicit legacy fallback for cases where the original score cannot be
recovered." This decision is that record.

A bare section reference, such as §2:1, is to this decision.

## Decision

We will give a `channel_item` referent stored with a text and no score its trigger's stored score
where its window came with its trigger, and otherwise its own version's score taken together with
its episode's stored score: a bound on its text's score, not that score.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision binds the memory store's upgrade step that first requires a
> `channel_item` referent holding a text to carry a score, and any later upgrade step that meets
> such a referent stored with none; it does not end with the build.

> **Normative.** It decides nothing about a referent written from that step on, which carries its
> text's own score as ADR-0417 §6:2 has it.

### 2. The two rules

> **Normative.** A referent of kind `channel_item` whose excerpt is not empty, stored with no
> score, naming an item its episode's stored trigger supplied in its `context`, takes that
> trigger's stored score.

> **Normative.** Every other referent of kind `channel_item` whose excerpt is not empty, stored
> with no score, takes the score of the understanding version that holds it taken together with
> its episode's own stored score (`scores_together`, ADR-0417 §4:5).

> **Normative.** Where the upgrade cannot tell that an item came with its trigger, §2:2 applies to
> it.

> **Normative.** A referent stored with a score keeps it, and one whose excerpt is empty, a
> deleted message's marker among them, stays with none.

§2:1 recovers exactly the score PR #4119's construction gives such an item. §2:2 covers a line's
message, whose score was a conversion of a reading the memory store never kept, a message quoted
by the input, which a stored referent cannot be told from, and any item §2:1 cannot place. Where
§2:3 sends a supplied item to §2:2, the bound still holds it: its episode takes in its trigger's
score (ADR-0417 §6's `EpisodicMemory` row).

### 3. Why neither score alone

> **Normative.** The score §2:2 gives holds every speaker either of its two scores holds, each at
> its lowest sureness in either, and its privacy is the meet of theirs, no wider than either's
> (ADR-0417 §4:5, §4:6, §4:9, §4:10).

> **Normative.** That score is a bound on the text's own, not the text's own: it holds every
> speaker the text had wherever either of its two scores does, and its privacy is no wider than
> the text's wherever either one's is not.

**The episode's score alone can lack the text's speaker.** The text's score was never stored as a
part, so ADR-0417 §4:13 gives no bound on it; and §4:13 is already partly superseded for an episode
(ADR-0434 §4:1, ADR-0435). A work's cut is taken once its first pass's understanding is recorded
(`ActivationState.take_cut`), so that first run is shown the whole place window. A message below
the cut on the say's ground (ADR-0398 §4:2) makes a re-run owed, and the re-run keeps it back. The
history keeps version 1, which may cite it. The re-run episode's score takes in no stamp of that
replaced version or its referents (ADR-0434 §2:1) and takes the second pass's say alone (ADR-0404
§2:1, ADR-0395 §5:5); its privacy is met with the first pass's "on stamps of speakers its score
already holds, so it adds no speaker" (ADR-0434 §2:3). So a stored episode can hold no stamp of a
speaker only its first pass was shown. Its viewers still bound the text's, since the first pass's
mark is met in (ADR-0404 §4:2); and at a write at which the work stood at none it holds a person's
stamps as Unknown's (ADR-0434 §3:1).

**The version's score alone can name anyone.** A version's score is the work's say and level when
its run is recorded, with the run's shown as viewers, "and anyone where no shown is written"
(ADR-0436 §3:1); no shown is written while the mark is not recorded (ADR-0394 §3:3). Where it is
recorded, the score holds the say of every block its run was handed and names that run's shown
(`ActivationState.run_score`, `ActivationState.understood`), which bounds any text the run was
shown on both counts, a replaced first-pass version's included. Where it is not, the version names
anyone, and the episode's score names its home's people (ADR-0393 §4:4, `home_score`), which narrows
where the version's does not.

### 4. What it is, and what it moves

> **Normative.** §2 is a rule for rows stored before the step that first requires the score, and
> not a reading of what a text's score is.

> **Normative.** The upgrade writes no episode's own score, so no stored episode's score moves, and
> it drops nothing, so ADR-0326 §4:4's ruling is not engaged.

> **Normative.** After the upgrade, every stamp of a referent's new score is a stamp of its
> episode's own score, a stamp of its trigger's or its version's that that score holds, or one
> ADR-0434 excuses: a stamp of a version a re-run replaced, or of that version's referents
> (ADR-0434 §2:1), and a person's stamp held as Unknown at the same viewers, at a write at which
> the work stood at none (ADR-0434 §3:1, read with ADR-0435 §3:1).

> **Normative.** The upgrade's test under ADR-0326 §4:2 holds §4:2 and §4:3 for each of an episode
> a re-run replaced a version of, an episode written while its work stood at none, a line
> episode citing a message its input quoted, and an episode whose window its trigger supplied:
> each stored episode's score unchanged, and each upgraded record one the memory store's write
> check (`said_may_be_written`) admits.

§4:3 is what that check asks of an episode's parts (`_episode_holds_its_parts`, as ADR-0434 §2:1
and §3:1 and ADR-0435 shape it). The episode's own stamps are trivially in its score. A trigger is
a part every write takes in, and a version not replaced is too, so each of their stamps was one
the check required of the episode, or excused, when the episode was written. The check came in the
format step's change, so every episode the memory store holds in the stamp shapes passed it. No
stored episode was found whose score would have to move for it to hold its parts after the upgrade.

### 5. Who holds such rows

> **Normative.** `main` is not deployed to a person's hub before the build's last lane (ADR-0417
> §9:5), and the build deploys onto a fresh data directory (ADR-0428 §2:1), so no person's hub
> holds such a row; the upgrade and its test are owed all the same (ADR-0428 §5:2, ADR-0326 §4).

**Which rows are which, in practice.** The composition root wires the cut's mode and the send
check's to decide (`CUT_MODE` and `SEND_CHECK_MODE` in `app/composition.py`), from a commit that
precedes the format step's merge, so the engine it builds with its phases records the mark
(`mark_recorded`) on every episode it writes in the stamp shapes. There a version's score already
bounds a text its run was shown, and the episode's score adds to it only what §4:3 says it holds.
A row written with no mark recorded comes only from an engine built otherwise, as tests build one.

### 6. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersession of ADR-0417 §6:2 on that
> ADR's status line and in a dated header note on it, under ADR-0070 and ADR-0082, preserving its
> ratified body; the replacement takes effect on this ADR's ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0417 §6:2 | Applied to every referent written from the step on; for a `channel_item` referent stored with a text and no score before it, replaced by a stated fallback | §1:3, §2 |
| ADR-0417 §4:13 | Not the bound: the text's score was never a part, and the clause is partly superseded for an episode | §3 |
| ADR-0417 §4:5, §4:6, §4:9, §4:10 | Applied: what a union holds | §3:1 |
| ADR-0417 §8:9, §9:5; ADR-0428 §2:1, §5:2 | Applied | §5:1 |
| ADR-0326 §4 (§4:2, §4:4) | Applied: the step's upgrade and test; nothing dropped | §4 |
| ADR-0434 §2:1, §2:3, §3:1, §4:1; ADR-0435 §3:1 | Applied: what an episode's score leaves out or holds as Unknown | §3, §4:3 |
| ADR-0404 §2:1, §4:2; ADR-0395 §5:5; ADR-0398 §4:2 | Applied: a re-run's say and privacy | §3 |
| ADR-0436 §3:1; ADR-0394 §3:3; ADR-0393 §4:4 | Applied: a version's score, and the home's people where no mark is recorded | §3 |
| ADR-0438 §2:3 | Applied: what construction gives, which §2:1 recovers | §2 |

**Why a header record on ADR-0417 is owed.** ADR-0082 §1's test: would a reader holding ADR-0417
alone read one of its clauses more widely than it now holds? §6:2 says each element holding a text
"carries that text's score". From this decision's ratification a `channel_item` referent stored
before the step carries a bound on that score instead, so a reader of §6:2 alone would take such a
referent's score for its text's own. That changes what §6:2 decided for those rows, which is a
supersession and not an amendment (ADR-0070 §1). ADR-0417's status line is led by `Partially
superseded by`, so the record is a pair on that line (ADR-0070 §4), with no `ADR-NNNN` token inside
its parentheses, beside a dated note. No other sentence of ADR-0417 becomes false: §4:13 is not
moved by this decision, every other clause the table names is applied as merged, and no other
decision's sentence changes.

### 7. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling** of 2026-12-09:
§2:1, §4:1, §4:2 and §5:1 as first given; §2:2 and §3 as given anew after this lane stopped on
the first form of §2:2, which gave the episode's own score alone and reasoned from ADR-0417 §4:13;
and that §4:4 names its four cases.

**This decision's own, not a ruling:** every wording; §2:3 and §2:4; §4:3's statement of when the
episode's score holds its parts; the reading of the code in the Context, §3 and §5; and the record
and its form (§6).

## Consequences

- PR #4119's upgrade gives every stored text-holding `channel_item` referent a score, so its type
  can require one; its first form, the version's score alone, changes to §2.
- An upgraded referent's score can be wider in speakers and narrower in viewers than its text's
  own was. Nothing reads it as more than that: it holds at least the text's speakers, at their
  lowest sureness, behind viewers no wider than the text's, wherever either source bounds the text.
- No stored episode's own score, privacy, holders, level or home moves.

## Alternatives considered

- **The version's score alone**, PR #4119's first form: names anyone where no mark was recorded,
  wider than a text one person may see (ADR-0436 §3:1).
- **The episode's score alone**, this decision's first ruling: can lack the speaker of a text only
  a re-run's first pass was shown (§3).
- **Leaving such referents with no score**: the type could not then require one, and
  `episode_part_scores` would go on skipping them.
- **Dropping the excerpt or the episode**: loses stored data, which takes the owner's ruling
  (ADR-0326 §4:4).
