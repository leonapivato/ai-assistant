# 404. The episode of a work that re-ran carries its second pass's say and level, and no model is shown what its re-run replaced

- Status: Accepted
- Date: 2026-12-01
- Scope: an amending decision of milestone 23 (acceptance #3798, batch #3800); it closes #3905.
- Authorization: the owner's words, verbatim, on 2026-11-29, "continue through m23 without me, im
  going to sleep, use you best judgment", and on 2026-12-01, "Go with your best judgment, im going
  to sleep". **The owner ruled nothing here** (§8). The coordinator assigned 0404.
- **A decision only.** It changes no Protocol, type, member or stored format; it takes both reviews.
- **Partially supersedes** ADR-0286 (§3:1), ADR-0358 (§10:3), ADR-0360 (§3:1), ADR-0394 (§4:7) and
  ADR-0395 (§5:5, §5:6), each for a work whose re-run was found owed alone (§6).

## Context

ADR-0395 §5:6 keeps "a re-run's first pass" in a work's episode, which never rises; so once ADR-0398
§4's grounds decide, a work that re-ran replies at its second pass's level, keeps an episode at its
first pass's, and every later work shown it re-runs too (#3905). **What is built** (`d2705b298`):
`Engine._recorded_and_cut` finds the re-run owed inside the understanding stage, before its end is
appended, so no write of the episode falls between the first pass's run and the finding; that append
holds the first pass's version unmarked, `rerun` being set when the second pass's recall ends.

## Decision

We will count the episode of a work that re-ran from its start and its second pass, write nothing of
it between that finding and its second pass's version, and show no model what the re-run replaced.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** It rules a hub that admits the owner alone (ADR-0395 §1:2), and it is built in or
> before the build in which ADR-0397 §7:6's switch lands.

### 2. The rule

> **Normative.** The episode of a work whose record holds its re-run (ADR-0394 §4:6's `rerun`) and a
> version of understanding recorded after it (a **re-run episode**) takes, at each write that holds
> both, the say and the level its state holds as ADR-0395 §5:5 counts them afresh, met with what its
> earlier writes carried; nothing its first pass's run was shown is met into any write of it,
> whichever ground the work re-ran on, the audience's included, and whatever mode made it answer.

> **Normative.** Every other write of a work's episode takes what ADR-0395 §5:6 gives it, the
> first pass's say and level met in: an episode whose pass ended before its record held both
> carries its first pass's.

> **Normative.** From the moment the cut finds a work's re-run owed (ADR-0394 §4:3) until the first
> write whose record holds both, no write of its open episode is made but the freezing write
> (ADR-0286 §4:1); that write carries every stage end since, as the next write carries an append
> the deadline cut short.

No stored level rises (ADR-0395 §3:5): writes before the cut hold the start and joins, which the
afresh count only meets further; a crash in the window leaves a record with no version, closed as it
stands (ADR-0286 §7). The owner's test (ADR-0395 §5): "At output, its just the authority it had at
write-time." What reaches a model from a re-run episode was written at its second pass's (§3).

### 3. What no model is shown

> **Normative.** The episode look-up's full view of a re-run episode (ADR-0358 §10:3) shows no
> version the re-run replaced: it says how many of the versions the record holds were replaced, and
> nothing of any, its meaning, its unclear points and its referents among them.

> **Normative.** Planning's news (ADR-0360 §3:1) shows no meaning of a running work from the moment
> its re-run is found owed until its second pass records a version.

> **Normative.** A record a replaced version points at keeps its own say, level and score wherever
> it is shown (ADR-0394 §2:1, ADR-0395 §5:3); and the owner's own inspection of an episode lists
> every version, replaced ones among them, as built.

Every other model reads a re-run episode's latest version alone, its second pass's (§2:3); the
observer takes from a replaced version only the ids it names (`_pointed_at`); the rest read a flag.

### 4. Records already written, and the audience's score

> **Normative.** An episode stored before this decision's build keeps what it carries.

> **Normative.** The audience's score is untouched: the write that ends §2:3's window takes the
> score ADR-0394 §4:7 gives, the first pass's mark met in as the withheld writes would have.

### 5. What a person would see

After a web search in a chat, a later request there that does not continue the search's matter still
re-runs once while the search's episode is in its window, is shown every exchange since, and its
record is as sure as its reply, so the next request does not re-run for it (OUT-09). One that
continues the matter keeps weak (OUT-10, unchanged).

### 6. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0286,
> ADR-0358, ADR-0360, ADR-0394 and ADR-0395 and in a dated header note on each, under ADR-0070 and
> ADR-0082, preserving their ratified bodies. They take effect on this ADR's ratification.

| Clause | Becomes |
| --- | --- |
| ADR-0395 §5:5, "what its episode already carries stays (§5:6)"; §5:6, "so the episode carries every retained part's write-time say and level, a re-run's first pass among them (ADR-0394 §4:7)"; each for a re-run episode | §2:1; "and never rises" stands |
| ADR-0394 §4:7, "and no part is left out of what a reader of the episode is shown", for a model's reading | §3:1, §3:2; its one score stands (§4:2) |
| ADR-0358 §10:3, "each version of understanding the record holds", for a re-run episode | §3:1 |
| ADR-0360 §3:1, "with its latest understanding's meaning where one is recorded" | §3:2 |
| ADR-0286 §3:1, "When a stage ends, the writer replaces the stored episode", in §2:3's window | §2:3 |

Read through and standing: ADR-0358 §11:5, its projection marking each version; ADR-0398 §4:7.

### 7. A build note

An outline; the coordinator redraws it. One `orchestration/` lane: `ActivationState` keeps the
first pass's say, level and mark at the finding (§2:2, §4:2), and `episode_said` folds none of a
re-run episode's; `ActivationWriter.append` writes nothing in §2:3's window; `full_view_parts` and
`PhasePath._works_now` take §3. No `core` type, member or stored format changes:
`ProjectedUnderstanding.replaced` marks each version. PR #3903's tests and `test_said.py` pin today's.

### 8. What it leaves, and whose each point is

- **Open:** the same chain on the audience's ground (#3906). For the owner alone every episode is
  scored no wider than the owner (ADR-0393 §2:3, §4:5): it needs a block scored no one.

> **Normative.** This decision may not be cited to settle any matter the list above leaves open.

**§2 to §7 are the coordinator's working-out under the delegation, not an owner ruling**, to be
shown to the owner; the owner's principle §2's note quotes stands.

## Consequences

One search re-runs the next unrelated request once, not every later one. Given up: a crash in §2:3's
window loses the first pass's version, and no model sees what a re-run replaced, only how many.

## Alternatives considered

- **Write the first pass's stage end at the work's start say and level.** Set aside: it stores the
  first pass's version unmarked above the level it was written at, for a crash or a peer to read.
