# 436. For the length of the build a narrowing is exact by a hold of the hub's, a run's score is its work's say and level with its shown, and a split's new story keeps its source's speakers

- Status: Partially superseded by ADR-0437 (§2:3, in *adds no stamp but §2:1's and §2:2's* and *Unknown and the other record's speakers among them*, for a write whose own rule also takes a score in, for as long as §2 holds: those words bound the stamps that carry the meet alone, and such a write takes that score in besides, whole) and ADR-0438 (§1:2, in the limb ending §3 when a lane gives an activation a score of its own: §3 holds past that lane, until the lane that builds an episode's score from its parts whole, and at the latest until the last lane)
- Date: 2026-12-07
- Scope: three rulings for ADR-0417's format step (#4021), holding for the length of the build
  alone. It states its scope (§1); a narrowing (§2); a run's score (§3); a split's new story (§4);
  the cases (§5); earlier decisions (§6); and whose each point is (§7).
- Authorization: the coordinator's rulings of 2026-12-07 on three disputes the format step's
  working review round raised
  ([#4021](https://github.com/leonapivato/ai-assistant/pull/4021#issuecomment-7500036163)), the
  first withdrawing the coordinator's earlier ruling
  ([#4021](https://github.com/leonapivato/ai-assistant/pull/4021#issuecomment-7495122718), point
  1). The work is owner-directed and under no milestone (the owner, 2026-12-06: "do the one build,
  no milestone needed"). The coordinator assigned 0436. No owner sentence is quoted and none was
  asked: **every rule below is the coordinator's ruling, and every wording this decision's own**
  (§7).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store or
  code. It decides what stored records' scores hold, so it takes the adversarial and the
  architecture review.
- Partially supersedes: ADR-0434 (§8's confirmed reading of a narrowing to no one), as §6 records.
- Partially supersedes: ADR-0433 (§2's closing note, in *a split's new story among them*), as §6
  records.
- Partially supersedes: ADR-0417 (§6's table, the `StoryHeader` row's *What goes into it* cell, for
  a split's new story when minted), as §6 records.
- Partially superseded: 2026-12-08 by [ADR-0437](0437-a-narrowing-write-still-takes-in-what-its-own-rule-gives.md) — §2:3, in *adds no stamp but §2:1's and §2:2's* and *Unknown and the other record's speakers among them*, for as long as §2 holds: §2:3 limits the stamps a write adds to carry the meet, §2:1's and §2:2's, and no other stamp for that purpose; where the same write, by its own rule, also takes a score in, it takes that score in besides, whole, as a memory a proposal folds into takes the proposal's (ADR-0395 §3:5; ADR-0417 §4:5 and §6's `Memory` row), and any other write §2:1 names takes in what its own row of ADR-0417 §6 or ADR-0395 §3 gives it, as built (ADR-0437 §1). A write whose rule gives it no other score, a reply and the message it replies to, a split's new story and the writing score (§4:1), still takes none of the other record's speakers, and no stored stamp is dropped. §2:1, §2:2 and every other clause stand. This replacement takes effect on ratification of ADR-0437. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-08 by [ADR-0438](0438-for-the-length-of-the-build-a-works-writes-carry-the-activations-score-beside-the-one-the-build-gives-them-a-confirmed-calls-among-them.md) — §1:2, in the limb ending §3 "until a lane gives an activation a score of its own (ADR-0417 §14's fourth item)": the writes lane gives an activation a score of its own, and §3 holds past it, an `ActivationUnderstanding`, a `PlanningRound` and an `ActivationDigest` keeping §3:1's score until the lane that builds ADR-0417 §4:13 whole for the episode (ADR-0434 §1:2), and at the latest until the last lane, since a run's score is a part of its episode's (ADR-0438 §5:1). §1:2's other limbs, §3:1 and every other clause stand. This replacement takes effect on ratification of ADR-0438. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

These merged texts meet where a write gives a record the meet of its score and other viewers:

- ADR-0390 §5:5 and ADR-0393 §4:3 and §4:5 give a reply, an acceptance's change and part, a
  replacing task, a fold and a split's new story the meet of the two scores. As built that is
  `Placement.narrowest_of` or `folded_with` (`memory/conversation_store.py`,
  `memory/person_model_store.py` `_accept_sync`, `planning/scheduled_tasks.py`,
  `memory/_placed.py` `_narrowed`, `memory/story_store.py` `_split_sync`), so an owner's record met
  with a record no one may see is seen by no one.
- ADR-0417 §4:3 forces a speaker other than Unknown among the named viewers of its own stamp, and
  ADR-0414 §3:3 makes a privacy the viewers of every hold, so a narrowing built from the record's
  own speakers alone cannot reach a privacy that leaves a speaker out.

On the format step's branch one helper narrows: for each speaker the record's score holds, one
stamp of that speaker at its lowest sureness with the handed viewers, the speaker added where
§4:3 forces it. An owner's reply to a message no one may see therefore came back the owner alone.
The coordinator's earlier ruling, which ADR-0434 §8 records as a confirmed reading, accepted that
under ADR-0417 §9's list; the architecture review disputed it under ADR-0390 §5:5 and ADR-0393
§4:3. The same round disputed two other readings of the branch: a run's score, and the score of the
story a split mints. A bare section reference, such as §2:1, is to this decision; **words** are
ADR-0417's and ADR-0434's (the format step, the build, the last lane, a derived value).

## Decision

We will hold, for the length of the build, that a narrowing's privacy is exactly the meet, by a
hold of the hub's where the record's own speakers cannot carry it; that a run's score is its work's
say and level with its shown; and that a split's new story keeps its source's speakers.

### 1. Scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 and §4 hold from the format step until the last lane, and §3 until a lane gives
> an activation a score of its own (ADR-0417 §14's fourth item) and at the latest until the last
> lane; none decides anything about the finished design.

### 2. A narrowing is exact

> **Normative.** Where a write gives a record the meet of its score and other viewers, a reply and
> the message it replies to, an acceptance's change and part and the suggestion, a replacing task
> and the task replaced, a fold's narrowing and a split's new story among them (ADR-0390 §5:5,
> ADR-0393 §4:3, §4:5), and the write is neither one of ADR-0433 §2:2's and §2:4's later writes to
> a stored story or notification nor a write of an episode, it adds, for each speaker the record's
> score holds, one stamp of that speaker at that speaker's lowest sureness in it (none for
> Unknown), with the handed viewers, that speaker added where ADR-0417 §4:3 forces it.

> **Normative.** Where the record's privacy would then name a speaker the meet does not, the write
> also adds one stamp of the hub: (`entity:hub`, the handed viewers with `entity:hub` added where
> they are named, `normal`).

> **Normative.** Such a write adds no stamp but §2:1's and §2:2's, so no stamp of a speaker the
> record's score does not hold, Unknown and the other record's speakers among them, save the hub's
> by §2:2; and it drops no stored stamp (ADR-0417 §4:5).

The privacy is then exactly the meet, save that it names `entity:hub` where the hub is the record's
only speaker (ADR-0417 §4's closing paragraph, as ADR-0433 §2's confirmed reading has it). The
hub's stamp is a hold of the hub's narrower than anyone, held by whoever may see the record
(ADR-0414 §3:8), added by the hub code that writes the meet (ADR-0417 §4:13, ADR-0414 §3:6). The
earlier ruling is withdrawn on two grounds: ADR-0414 §3:1 puts a holder among the viewers of their
own hold, not of the record ("A holder may have a hold on a record without being able to see it",
ADR-0414 §3:3); and ADR-0417 §9's list, "a person's reach of no one (it comes back that person
alone)", speaks of §9's conversion of built fields, not of a meet a write takes. ADR-0433 §2:1's
later writes to a stored story or notification stay as ADR-0433 words them ("it adds no other
stamp"), and an episode's writes as ADR-0434 and ADR-0435 rule them: §2:1's scope leaves out both.
A split's new story is minted, not a later write; the story it is split from takes ADR-0433 §2:1's
later write.

**What changes against the build: nothing.** The hub's voice beside a person's derives no say, no
level and no home (ADR-0417 §9's derivations), and no person's or stranger's voice is added, so the
derived say, level and home stay as built; the derived placement is the meet's persons, which is
what `narrowest_of` and `folded_with` give. §2 takes back the one widening the earlier ruling
accepted.

### 3. A run's score

> **Normative.** For ADR-0417 §6's row for `ActivationUnderstanding`, `PlanningRound` and
> `ActivationDigest`, the activation's score when that pass ran is the work's say and level as its
> state holds them when the run is recorded (ADR-0395 §5:6), with the run's shown as viewers, and
> anyone where no shown is written.

The site recording the run gives that score from the live work, as ADR-0417 §9:8 asks; it is not
§9:3's conversion of a stored record. ADR-0434 §3:1 reads a work's level from its state in the same
way, never from a union of stamps. While ADR-0393 §4:4 holds no shown is written (ADR-0394 §3:3):
`ActivationState.recorded_digest` drops a handed shown while the mark is not recorded, and
`mark_recorded` in `orchestration/mark_recording.py` says when it is.

**What changes against the build: nothing.** A run holds no say or level as built, and its viewers
are the shown the build writes, or anyone. Where a named shown lacks a person the say names,
ADR-0417 §4:3 adds that person to their stamp; no code on `main` reads a run's stored shown.

### 4. A split's new story

> **Normative.** The story a split mints takes the score of the story it is split from, narrowed by
> §2 to the privacy of the score the split is given, and none of that score's speakers.

As built, `_split_sync` mints the new story with the source's home and
`Placement.narrowest_of` of the write's placement and the source's, and a header holds a home and a
placement alone. Taking the writing score's speakers would move the new story's derived home where
the source holds no stamp of the owner's and the writing score does (ADR-0417 §9's derivations).
ADR-0386 §2:3, "The story a split mints takes the home of the story it is split from", is retired
by ADR-0414 with homes and binds no lane; the home it built is the one §4:1 derives, the new story
holding exactly its source's speakers and at most a hold of the hub's. A story `create` mints is
untouched.

**What changes against the build: nothing.** The derived home is the source's and the derived
placement the meet `_split_sync` takes.

### 5. The cases

| Case | By the earlier ruling | By this decision | By |
| --- | --- | --- | --- |
| An owner's reply to a message no one may see | The owner's stamp at the owner alone: privacy the owner, where the build gave no one | The owner's stamp at the owner alone and the hub's at `entity:hub` alone: privacy no one, as built; say, level and home as built | §2:1, §2:2 |
| An owner's record narrowed to the owner alone | The owner's stamp at the owner alone: privacy the owner | The same, and no hub's stamp, the meet naming the owner: as built | §2:1 |
| A record whose only speaker is the hub, narrowed to no one | The hub's stamp at `entity:hub` alone: privacy `entity:hub`, derived no one | The same, §2:2's stamp being that one: as built | §2:1, §2:2 |

### 6. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0434,
> ADR-0433 and ADR-0417 and in a dated header note on each, atomically with this ADR under ADR-0070
> and ADR-0082, preserving their ratified bodies; the replacements take effect on this ADR's
> ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0434 §8, the confirmed reading that a person's record narrowed to no one comes back that person alone | Withdrawn; a narrowing is exact | §2 |
| ADR-0433 §2's closing note, *a split's new story among them* | Gives way: the new story takes none of the writing score's speakers | §4:1 |
| ADR-0417 §6's `StoryHeader` row, for a split's new story when minted | Gives way the same | §4:1 |
| ADR-0390 §5:5; ADR-0393 §4:3, §4:5 | Applied: the meet, exactly | §2 |
| ADR-0414 §3:1, §3:3, §3:6, §3:8; ADR-0417 §4:3, §4:5, §4:13, §4's closing paragraph, §9's derivations and list | Applied; §9's list is the conversion's | §2 |
| ADR-0417 §6's row for runs, §9:8; ADR-0395 §5:6; ADR-0393 §4:4; ADR-0394 §3:3; ADR-0434 §3:1 | Read | §3 |
| ADR-0433 §2:1; ADR-0434 and ADR-0435 for an episode; ADR-0386 §2:3 | Untouched | §2, §4 |

Each record is owed because a reader holding that ADR alone would act on the replaced text
(ADR-0082 §1): ADR-0434 §8 would have a narrowing to no one come back its speaker alone; ADR-0433
§2's note and ADR-0417's record of ADR-0433, which says a header's score when minted stands, would
have a split's new story take the writing score's speakers. No other sentence becomes false:
ADR-0435 §4 reads ADR-0417 §9's list of an episode write's own privacy, which §2 does not reach.

### 7. Whose each point is

The coordinator's rulings, 2026-12-07: §1:2's lengths; §2:1 to §2:3 (a narrowing is exact, the
earlier ruling withdrawn), a resolution the format step's twelfth holder first proposed; §3:1 (a
run's score, the earlier ruling standing); and §4:1 (a split's new story, the holder's reading
standing). **This decision's own, not a ruling:** every wording; the readings in each section's
notes; §5's table; the records and the absence of any other (§6).

## Consequences

- The format step's final round reads merged text for all three disputes, and nothing changes
  against the build.
- A record narrowed past its own speakers, to no one among them, carries a hold of the hub's, so
  its holders name `entity:hub`; that hold is held by whoever may see the record (ADR-0414 §3:8).
- **Revisit** with ADR-0433 and ADR-0434, if the build is deployed before its last lane, or if a
  second person is admitted (ADR-0417 §9's derivations stop holding).

## Alternatives considered

- **Keep the earlier ruling.** A person's record narrowed to no one comes back that person alone,
  wider than the meet ADR-0390 §5:5 and ADR-0393 §4:5 give and the build keeps.
- **Add an Unknown stamp at the meet.** It makes the privacy exact, but adds a stranger's voice, so
  the derived say and level fall below the build's.
- **Take the writing score's speakers into a split's new story.** It reads ADR-0417 §6's row
  whole, but moves a derived home the build keeps at the source's.
