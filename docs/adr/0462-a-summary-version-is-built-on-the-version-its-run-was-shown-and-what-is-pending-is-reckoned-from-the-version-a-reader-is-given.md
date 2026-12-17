# 462. A summary version is built on the version its run was shown, and what is pending is reckoned from the version a reader is given

- Status: Proposed
- Date: 2026-12-17
- Scope: which version of a story's summary a tidy-up's write is built on and scored with, what
  is pending on a story for a reader whose sight holds an older version and not the newest, what
  a write takes in, and what the summary's revision checks tell a work. Issue #4182 and its lane's
  draft PR #4187.
- Authorization: the coordinator's rulings of 2026-12-17, given to the lane that writes this
  decision, which the coordinator assigned 0462. The work is owner-directed and under no
  milestone, by the owner's direction of 2026-12-06 that the one build needs none. No owner
  sentence is quoted here and none was asked: every rule below is the coordinator's ruling, and
  every wording this decision's own.
- **Draft, held at a stop.** The Decision is not yet written: the lane that writes it stopped on
  one ruling that did not hold when driven (see the draft PR's description). This file carries
  the Context, which every reading of the rulings shares.

## Context

ADR-0452 §2:1 has a bound story store give back a story's current summary as the newest version
its sight holds, and §2:2 has every read of it answer a version it does not hold as one never
written. What is pending on a story is still one column per note and per activation member,
cleared by whichever version took the record in (ADR-0300 §3:8; `pending_since` in
`memory/story_store.py`). #4182 reports that a work whose sight holds an older version and not the
newest therefore reads, as no longer pending, what only the unheld version took in.

**As read and driven**, on `main` at `687427076` and on the draft PR #4187's branch at
`36f2a0402`. *Read* means read in the code; *evaluated* means run on a model or on `core`
functions; *driven* means run through `StoryTidyUp.run`, production code unedited, on the SQLite
store and the canonical fake alike, with a scripted model.

- **What a tidy-up writes from.** The run reads the story's current summary, its pending notes and
  its pending frozen episodes through the store bound to its sight (`StoryTidyUp._run`), and the
  draft takes in exactly the pending notes and episodes it read (`_checked`). Its draft's score is
  the converted score of what it read taken together with the asking work's activation's score
  (`_summary_score`). *Read.*
- **What the store scores and clears.** `write_summary` takes in only what is pending store-wide at
  the draft's `as_of` (`_summary_writes`), and scores the version with the story's newest version
  store-wide, held or not (`_written_from`). *Read.*
- **The check.** `summary_moved_on` refuses a write where any version of the story, held or not, is
  newer than the read's `as_of` (`_draft_refusal`), a revision check ADR-0383 §7:11 lets a write
  make over every record. Planning is told only that the tidy-up wrote nothing, and the result's
  name (`StoryCalls._tidy`). *Read.*
- **Case one, driven.** A story with a version of anyone and a newer one of the owner alone, the
  newer having taken in a note and an episode of anyone and a note of the owner's alone. A work of
  the owner's whose `covers` bound is anyone holds the older version. On `main` it reads that
  version with nothing pending, and its tidy-up writes nothing. With #4187's read alone, it reads
  the anyone note and episode pending, and every tidy-up it asks writes a version taking in
  nothing, scored at the owner alone, which it never holds; the owner's current summary becomes
  that run's text, written without the owner's note, which is then pending for no one.
- **Case two, driven.** The same story on `main` with one more note of anyone pending: the work's
  tidy-up writes once, scored at the owner alone, and supersedes the owner's version for the
  owner without the owner's note; the work then reads its older version with nothing pending.
- **Case three, driven.** A work whose `covers` bound names the owner and a provider entity, on a
  story and a note at that privacy: its tidy-up's draft is converted at the owner alone
  (`converted_score` reads a placement whose reach names persons alone), so the version it writes is
  one its own sight does not hold, though no version before it exists to score it narrower.

A bare section reference is to this decision.

## Decision

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

The rest of the Decision is held: the lane writing it stopped on a ruling that did not hold when
driven (case three above), and waits for the coordinator's ruling before it records any rule.
