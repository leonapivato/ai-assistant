# 435. A re-run episode leaves out its first pass's run of recall too, and a write at none keeps each stored person at its own viewers

- Status: Accepted
- Date: 2026-12-07
- Scope: one ruling completing ADR-0434 for the episode in ADR-0417's format step (#4021), for
  exactly as long as ADR-0434 holds. It states its scope (§1); a run of recall (§2); a write at
  none (§3); what follows (§4); earlier decisions (§5); and whose each point is (§6).
- Authorization: the coordinator's rulings of 2026-12-07 on the format step's readings 93 and 94
  ([#4021](https://github.com/leonapivato/ai-assistant/pull/4021#issuecomment-7496784198)), and
  the coordinator's correction of the same day to its ruling on when a run of recall is taken in,
  made on this decision's first review round (§2:2). The work is owner-directed and under no
  milestone (the owner, 2026-12-06: "do the one build, no milestone needed"). The coordinator
  assigned 0435. No owner sentence is quoted and none was asked: **every rule below is the
  coordinator's ruling, and every wording this decision's own** (§6).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store or
  code. It decides what an episode's stored score takes in, so it takes the adversarial and the
  architecture review.
- **Partially supersedes** ADR-0434 (§3:3; §2:1 and §4:1, each in the addition alone) and ADR-0417
  (§4:13, the law §4's closing paragraph names for it, and §6's `EpisodicMemory` row's *What goes
  into it* cell, each for an episode and in the addition alone), as §5 records.

## Context

The format step's holder built ADR-0434 and found two places where its text does not fit the build.

**A run of recall.** ADR-0404 §2:1 meets into no write of a re-run episode "nothing its first
pass's run was shown", and a pass's run of recall is shown to its understanding. ADR-0434 §2:1
leaves out of a re-run episode's score the versions its re-run replaced and their referents, and
§4:1 has ADR-0417 §4:13 give way "in nothing else", so the first pass's recall would be taken in:
#3905's stranger again. As built, what a run of recall showed counts into the work's say when a
run is handed it, not when the recall is recorded (ADR-0395 §5:1; `ActivationState.said_steps`,
`said_now`): the first run's records when understanding's run is handed them, which
`handed_understanding` in `orchestration/cut.py` keeps before `orchestration/engine.py` awaits the
model, whether or not the run then records a version; and the second run's
(`ActivationState.recall_second_run`), which understanding never reads (ADR-0308 §2:8), when a
planning round is handed them (`_found` in `orchestration/phase_path.py` fetches both runs'
records for planning, and `handed_round` keeps the round's blocks), or a later run their digest's
findings. The cut that finds a re-run owed is taken as the first pass's version is recorded,
before that stage's end is written (`rerun_found`, then `episode_withheld` in
`orchestration/activation_state.py`), so no write of a work that re-runs ever holds its first
pass's recall in its say.

**A write at none.** ADR-0434 §3:3 has no write of an episode drop or re-hold a stamp an earlier
write stored. As built, once ADR-0393 §4:4 has ended, `_scored` in
`orchestration/activation_writer.py` gives an open write the mark met with its home's people and
with the earlier writes' scores, and the freezing write the mark at freezing, unmet (ADR-0412
§6:1); `tests/orchestration/test_written_at_the_works_privacy.py` and
`tests/orchestration/test_mark_recorded_episode.py` hold a work at anyone freezing its episode
at anyone. So a later write replaces an earlier write's viewers, and keeping stored stamps whole
would keep the open writes' narrower viewers at a work's freeze. What the build keeps is the say:
the memory store refuses a write that takes anyone out of a stored episode's say
(`refuse_said_change` in `memory/_episode_guard.py`).

**Words** are ADR-0434's: a re-run episode, a work that stands at none, the format step, the build.
A bare section reference, such as §2:1, is to this decision.

## Decision

We will hold, for as long as ADR-0434 holds, that a re-run episode leaves out its first pass's run
of recall too, that an episode takes a run of recall in as the build counts it, and that a write at
none keeps each person its episode holds, at the write's own viewers.

### 1. Scope

> **Normative.** §2 and §3 hold for exactly as long as ADR-0434 §2 to §4 hold (ADR-0434 §1:2), and
> decide nothing about the finished design.

### 2. A run of recall

> **Normative.** A write of a re-run episode takes into its score no stamp of anything its first
> pass's run was shown (ADR-0404 §2:1), that pass's run of recall among it, beside the versions its
> re-run replaced and their referents (ADR-0434 §2:1).

> **Normative.** Where §2:1 does not leave it out, an episode takes a run of recall into its score
> from the first write at which the work's say, as the build counts it (ADR-0395 §5:1), takes in
> what that run showed, and not before: from the moment a run is handed it, whether or not the run
> handed it records a version.

> **Normative.** ADR-0434 §4:1's "and in nothing else" reads with the stamps §2:1 and §2:2 leave out
> among what ADR-0434 §2:1 leaves out.

So the first run of recall is taken in from the first write once understanding's run is handed
it, a failed run's included, and recall's second run, by the same rule, from the first write once
a planning round is handed its records or a later run their digest's findings; a pass that hands
them to no run never takes them in. A first pass's recall stays out of every write of a work that
re-runs once §2:1 governs, and no earlier write holds it: no write is made between its handing and
the cut that finds the re-run owed, and from the cut none but the freezing write until the episode
is a re-run episode (`rerun_found`, `episode_withheld`). A freeze in that window leaves an episode
that is no re-run episode, which carries its first pass's, as built (ADR-0404 §2:2).

### 3. A write at none

> **Normative.** In place of ADR-0434 §3:3: at a write at which its work stands at none (ADR-0434
> §3:1), the write's score is built as every write's is, ADR-0434 §3:1 applied, and holds besides,
> for each person the stored episode's score holds, one stamp of that person at that person's
> lowest sureness in it, with the write's own privacy as viewers, the person added where ADR-0417
> §4:3 forces it.

> **Normative.** No write of an episode takes a person out of its score, and none moves its derived
> home toward the shared things (ADR-0431 §2:4).

> **Normative.** What viewers a write's stamps carry is as built for every write, the freezing
> write's among them.

**A confirmed reading, nothing new.** An informational event's work, which no person sent, holds
a stranger's say at none, its trigger's (`test_an_event_is_a_sources_text_shown_by_no_rule` in
`tests/orchestration/test_arrival_said.py`; `started` in `orchestration/work_facts.py` gives it
level none), so it stands at none under ADR-0434 §3:1, and where its parts name no person, as its
say names none, ADR-0434 §3:1 changes nothing for it. ADR-0434 §3:2's hub case is a state whose
level is `LOWERS_NOTHING` alone.

### 4. What follows

ADR-0434's one case that comes back changed stands as it describes the say, level and home: the
stamps §3:1 adds keep each stored person at their lowest sureness, so the episode still derives
them with a stranger and its home does not move. Its privacy is the build's at every write; where
§3:1 adds the person to the write's privacy, that is ADR-0417 §9's listed "a person's reach of no
one (it comes back that person alone)". The case now follows from §3:1 and §3:2, not from a score
only gaining stamps (ADR-0434 §4's account, ADR-0431 §2's note, both unmarked).

**What changes against the build: nothing beyond ADR-0434's list.** §2 takes a run of recall in
when the build counts it into the say and leaves out what `episode_said` already leaves out. §3
keeps the build's viewers at every write, so the one change ADR-0434 §3:3 would have made, a work
at none from its start keeping its open writes' narrower privacy at its freeze, is not made. No
record is read by anyone the build keeps it from, and no level rises beyond ADR-0434's one case: a
work at none from its start stores no person's stamp (ADR-0434 §3:1), so §3:1 adds none for it.

### 5. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0434 and
> ADR-0417 and in a dated header note on each, atomically with this ADR under ADR-0070 and
> ADR-0082, preserving their ratified bodies; the replacements take effect on this ADR's
> ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0434 §3:3 | Replaced | §3:1 to §3:3 |
| ADR-0434 §2:1 and §4:1 | Completed: more stamps left out | §2 |
| ADR-0417 §4:13, its law and §6's `EpisodicMemory` row, for an episode | Give way further, in the stamps §2 leaves out and those §3:1 adds | §2, §3:1 |
| ADR-0434 §4's one case and §5's fourth row | Stand for say, level and home; privacy as built | §4 |
| ADR-0404 §2:1; ADR-0417 §4:3 and §9's list; ADR-0431 §2:4 | Applied | §2, §3, §4 |

ADR-0417 takes a record because its header's record of ADR-0434 says a re-run episode leaves out
versions and referents alone and that no write drops or re-holds a stored stamp; a reader holding
ADR-0417 alone would act on both. No other clause becomes false (ADR-0082 §1).

### 6. Whose each point is

The coordinator's rulings, 2026-12-07: §1 (how long it holds); §2:1 to §2:3 (a run of recall);
§3:1 to §3:3 (a write at none); and the confirmed reading in §3. §2:2 is the coordinator's
correction, on this decision's first review round, of its first wording ("from the first write
whose record holds a version of understanding recorded after that run"), which would have left
out a run of recall a failed understanding run was handed. **This decision's own, not a
ruling:** every wording; §4's account; the table and the records (§5).

## Consequences

- The format step's episode can be finished against merged text, with nothing changed against the
  build beyond ADR-0434's list.
- Harder: the at-none write's gate must accept a score that re-holds stored persons at the write's
  viewers, where ADR-0434 §3:3 had it keep their stamps whole.
- **Revisit** with ADR-0434.

## Alternatives considered

- **Keep ADR-0434 §3:3 for the writes at none alone.** It keeps the open writes' narrower viewers
  at a freeze, a change against the build no ruling made.
- **Take a run of recall in when it is recorded.** An open write before the cut would store
  stamps of a first pass's recall that §2:1 leaves out and no later write may drop.
- **Take it in only once a version of understanding is recorded after it.** It leaves out a run
  of recall a failed understanding run was handed, and recall's second run, raising the level the
  build holds.
