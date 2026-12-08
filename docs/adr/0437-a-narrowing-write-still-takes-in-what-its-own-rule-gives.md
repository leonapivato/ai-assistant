# 437. A narrowing write still takes in what its own rule gives

- Status: Proposed
- Date: 2026-12-08
- Scope: one ruling on ADR-0436 §2:3 for ADR-0417's format step (#4021), holding for exactly as
  long as ADR-0436 §2 holds. It states the ruling (§1); earlier decisions (§2); and whose each
  point is (§3).
- Authorization: the coordinator's ruling of 2026-12-08 on one sentence of ADR-0436 that the format
  step's thirteenth holder found wider than the build. The work is owner-directed and under no
  milestone (the owner, 2026-12-06: "do the one build, no milestone needed"). The coordinator
  assigned 0437. No owner sentence is quoted and none was asked: **the rule below is the
  coordinator's ruling, and every wording this decision's own** (§3).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store or
  code. It decides what stored records' scores hold, so it takes the adversarial and the
  architecture review.
- Partially supersedes: ADR-0436 (§2:3, in *adds no stamp but §2:1's and §2:2's* and *Unknown and
  the other record's speakers among them*, for a write whose own rule also takes a score in), as
  §2 records.

## Context

ADR-0436 §2:3 says a write that gives a record the meet of its score and other viewers "adds no
stamp but §2:1's and §2:2's, so no stamp of a speaker the record's score does not hold, Unknown and
the other record's speakers among them, save the hub's by §2:2". Read literally, it forbids a
memory a proposal folds into from taking the proposal's speakers in. ADR-0395 §3:5 has every write
that "changes or folds a stored record" give it "its say taken together with the say the write's
own rule gives, and the lower of the two levels", and ADR-0417 §6's `Memory` row gives a memory
"Everything that went into it". As built, `placed_write` in `memory/_placed.py` gives each memory a
proposal folds into the meet of the two placements (`_narrowed`) and, in the same write, its say
taken together with the proposal's at the lower level (`_said_into`, citing ADR-0395 §3:5). On the
format step's branch, under the coordinator's earlier ruling A4
([#4021](https://github.com/leonapivato/ai-assistant/pull/4021#issuecomment-7492390540): a
changing write takes `scores_together(stored, contribution)`, ADR-0417 §4:5), that memory takes the proposal's score in
whole besides §2's narrowing, which is the build's say taken into a score.

The other writes ADR-0436 §2:1 names, as built:

- **A reply** (`_reply_score`, `memory/conversation_store.py`): the meet of placements; its say and
  level are its own as handed, nothing of the message it replies to.
- **An acceptance** (`_accept_sync`, `memory/person_model_store.py`): the change takes the meet
  and the suggestion's say and level (ADR-0395 §3:6); the profile takes its fields' as they stand
  (ADR-0400 §2; ADR-0419 §2's part); the suggestion's say and level stay, its state and instant
  being values code sets.
- **A replacing task** (`planning/scheduled_tasks.py`): the meet with the replaced task's; its say
  and level the spawn's alone.
- **A split's new story** (`_split_sync`, `memory/story_store.py`): the source's home and the meet;
  a header holds no say, and ADR-0436 §4:1 takes none of the writing score's speakers.

A bare section reference, such as §1:2, is to this decision; **words** are ADR-0417's.

## Decision

We will read ADR-0436 §2:3 as bounding the narrowing alone.

### 1. What §2:3 bounds

> **Normative.** ADR-0436 §2:3 limits the stamps a write adds to carry the meet: §2:1's stamps
> under the record's own speakers and §2:2's hold of the hub's, and no other stamp for that
> purpose.

> **Normative.** Where the same write, by its own rule, also takes a score in, it takes that score
> in besides, whole: a memory a proposal folds into takes the proposal's score (ADR-0395 §3:5;
> ADR-0417 §4:5 and §6's `Memory` row), and any other write ADR-0436 §2:1 names takes in what its
> own row of ADR-0417 §6 or ADR-0395 §3 gives it, as built.

> **Normative.** ADR-0436 §2:3's "the other record's speakers among them" gives way that far and
> no further: a write whose rule gives it no other score, a reply and the message it replies to,
> a split's new story and the writing score (ADR-0436 §4:1), still takes none of the other
> record's speakers; and no stored stamp is dropped.

"Whole" keeps Unknown's stamp where the score taken in holds one, as `_said_into` takes a
stranger's say in. A row is read with the decisions that replace it (ADR-0070 §4's walk), the
profile's by ADR-0419 §2.

**What changes against the build: nothing.** The fold's derived say and level are the build's
(`_said_into`); its privacy is the meet, which the proposal's stamps taken in already give and
ADR-0436 §2's narrowing keeps exact. No write takes in a voice the build does not, and none is
read more widely.

### 2. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacement on ADR-0436's status line and in a
> dated header note there, atomically with this ADR under ADR-0070 and ADR-0082, preserving its
> ratified body; the replacement takes effect on this ADR's ratification.

A reader holding ADR-0436 alone would refuse a folded memory the proposal's speakers the build
gives it (ADR-0082 §1). No other sentence becomes false: ADR-0433's, ADR-0434's and ADR-0417's
records of ADR-0436 state its narrowing and a split's new story, which §1 leaves as they are.
ADR-0436 §2:1, §2:2 and §4:1, ADR-0395 §3:5 and §3:6, and ADR-0417 §4:5 and §6 are applied.

### 3. Whose each point is

The coordinator's ruling, 2026-12-08: §1:1 to §1:3, and that nothing changes against the build;
the format step's thirteenth holder found the sentence. **This decision's own, not a ruling:**
every wording; the survey in the Context; the reading of "whole" and of a replaced row in §1's
note; the record and the absence of any other (§2).

## Consequences

- The format step's fold reads merged text, and nothing changes against the build.
- **Revisit** with ADR-0436 §2.

## Alternatives considered

- **Keep §2:3 literal.** A folded memory would drop the proposal's voices from its score, raising
  its derived level above the build's `_said_into`.
