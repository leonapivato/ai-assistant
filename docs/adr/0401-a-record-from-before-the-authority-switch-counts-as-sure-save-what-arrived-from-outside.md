# 401. A record from before the authority switch counts as sure, save what arrived from outside

- Status: Partially superseded by ADR-0407 (§2, whole, and §4:1's digest row: a record from before the switch is its home's people's at normal, save what arrived from no established person)
- Date: 2026-12-01
- Scope: an amending decision of milestone 23 (acceptance #3798, batch #3800) on the level of a
  record written before the authority half decides.
- Authorization: the owner's words, verbatim, on 2026-12-01. They asked, "Would it be easier if
  we just assumed that old records were just always sure or always unsure?"; the coordinator
  answered that "always sure" would be, named what it gives up, and asked whether to rewrite this
  decision so, as a one-off exception to ADR-0391 §8:1; the owner answered "do always sure". That
  rule and that exception are the owner's; everything else is **the coordinator's reading, not an
  owner ruling** (§9). The owner reads this text before it is ratified. The coordinator assigned 0401.
- **A decision only.** It changes no Protocol, type, field or code; it adds a step to five stores'
  upgrades that rewrites stored levels, so it takes both reviews.
- **Partially supersedes** ADR-0395 (§3's last row, §3:1, §3:5, §4:5, §5:6), ADR-0371 (§5:3),
  ADR-0391 (§8:1) and ADR-0400 (§3:1), each for §2's records and §3's one step alone (§6).
- Partially superseded: 2026-12-02 by [ADR-0407](0407-a-works-authority-is-the-set-of-voices-whose-words-it-holds-each-checked-at-its-own-strength-a-fetch-is-an-ordinary-call-and-the-audience-alone-bounds-what-a-work-sees.md) — §2, whole: the step gives every record from before the switch its home's people's voices at normal, its say among them; an input and a held record keep the voices they arrived with, and an episode takes its own inputs' with its home's people's (ADR-0407 §11). §4:1's *the digest row among it*: the digest row is ADR-0407 §4:4's. §3's step and its event stand, under ADR-0407 §11's rule. Every other clause stands. This replacement takes effect on ratification of ADR-0407. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below are preserved.

## Context

ADR-0395 §3's last row and ADR-0371 §5:3 give an old record weak "where it is marked as resting
on outside content, is an outside episode, or, for an input, is outside by its parties", as each
store's upgrade wrote (`memory/_says_upgrade.py`). The first two are sticky (#2798, #2856): a work only
*shown* a marked record took the mark (`read_outside_content`), so it spread far and wide.

**The evidence** (#3869 and its comments; counts only). On a copy of the live store the upgrade
gave weak to 56 of 74 episodes, 9 of 16 story notes and 22 of 25 summary versions. Of ten ordinary
works driven on the live hub, 8 would have re-run beyond the audience, and all 10, an arithmetic
question among them, ended and stored their writes at weak while the re-run only counts.

**What is recorded** (`main` at `65820ac1b`). An episode holds each input's channel, parties and
level, and its relay mark; a transcript message its author; every held notification and outbox
entry comes from a source read outside any work (`orchestration/upcoming.py`). **Sure** is a level
that lowers nothing (ADR-0395 §2:4); a bare section reference, such as §2:1, is to this decision.

## Decision

We will count every record from before the authority half decides as sure, save what arrived from
outside and an episode its own inputs lower, by one step in each store at that build.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision rules a hub that admits the owner alone (ADR-0395 §1:2), and
> changes nothing the running hub reads, shows, allows, asks or sends before §3:1's build.

### 2. The rule

> **Normative.** The step reads again the level of every record written before §3:1's build
> first starts, those written while the re-run only counted included, and changes no say.

> **Normative.** What arrived keeps what it arrived with: an input and its messages, a user's
> transcript message, and a held notification or outbox entry a producer wrote from a source
> read outside any work.

> **Normative.** An episode is below sure only by its own inputs, its trigger and each joined
> input: it takes the lowest of weak, where one is outside by its parties read with its relay
> mark (ADR-0351 §5:1, §5:7), and each level recorded on them, save as §2:4 gives, and is sure
> where none is lower. Nothing it was shown, called, digested or recalled lowers it.

> **Normative.** An approval's outcome or a task's occurrence that starts an episode does not lower
> it, and an episode with no processing record is weak only where its provenance's source is
> external.

> **Normative.** Every other record is sure: a memory whatever its supports, a note, a summary
> version, a task, an approval request, an observation record, a suggestion and its change, and a
> message the assistant sent. The profile takes its fields' as ADR-0400 §2:2 gives them.

In ADR-0395 §3's last row the first limb ("is marked as resting on outside content") gives no
level, and the second ("is an outside episode") is read by the episode's own inputs alone. The
marks stay stored and shown wherever they are (ADR-0398 §3); only their reading as a level ends.

### 3. How it is applied

> **Normative.** The memory, story, conversation, plan and person-model stores each run the step
> once, as an upgrade under ADR-0326 §4 with its test (ADR-0326 §4:2), reading only its own file,
> in the build in which ADR-0397 §7:6's switch lands or one never deployed without it, and each
> advances its label by one. The notification store and the outbox hold only what arrived, so
> neither steps.

> **Normative.** Each store's step writes one log event: the store, and by kind of record how many
> levels it changed and how many it kept. It carries no text, no identifier and no person's
> words, and goes to the hub's log alone (ADR-0383 §11:3).

An earlier build refuses a stepped file (ADR-0326 §5:3), so undoing is a restore. No earlier
build steps, as counting works would write weak again; the counts before the switch are read on a
copy. The step is no part of the switch, read of the modes by ADR-0397 §7:6 and ADR-0398 §6:6.

### 4. What stands

> **Normative.** Every other row of ADR-0395 §3's table stands, the digest row among it (ADR-0371
> §4:5, which the owner parked), and so do ADR-0395 §5's keeping, ADR-0398 §4's re-run, and every
> mark and what it routes.

### 5. What a person would see

Nothing before the switch; after it, the assistant recalls its whole earlier history in ordinary
works without re-running.

### 6. Relationship to earlier decisions

> **Normative.** This draft records its replacement on the status lines of ADR-0391, ADR-0395,
> ADR-0371 and ADR-0400 and in a dated header note on each, under ADR-0070 and ADR-0082,
> preserving their ratified bodies. It takes effect on this ADR's ratification.

| Clause | Becomes, for §2's records and §3's step alone |
| --- | --- |
| ADR-0391 §8:1, "No code and no model changes the say or the level an existing block counts at" | The step changes a level once |
| ADR-0395 §3's last row, ADR-0371 §5:3 | First limb dropped; an outside episode by its own inputs (§2) |
| ADR-0395 §3:1 "fixed after", §3:5 "or raises its level", §5:6 "never rises" | The step may change a level once |
| ADR-0395 §4:5, "steps once" | Five stores step a second time (§3:1) |
| ADR-0400 §3:1, a `ProfileChange` "fixed" | A change's level is §2:5's |

ADR-0391 §8:1 is excepted on the owner's word, and on this ground: the levels the step changes were
written by the upgrade of 2026-12-01 and by works that only counted, never by a person's act, and
it raises nothing that arrived from outside. ADR-0391 §2:5 and §10:1 stand.

### 7. A build note

An outline: a `memory/` lane (four stores) and a `planning/` lane, no `core` change, then a copy.

### 8. What this decision leaves

- **The owner:** #3869's second question (whether an approval's own work, at none by ADR-0392
  §6:5, lowers later works, from the switch on) and #3881 (on ADR-0371 §4:5, parked). Before the
  switch: #3867 and #3880.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 9. Whose each point is

The owner's, in the words the Authorization quotes: that old records count as sure, and that this
holds although ADR-0391 §8:1 stands. **Everything else is the coordinator's reading, not an owner
ruling**, what arrived keeping its own and an episode by its inputs among it.

## Consequences

- **What it gives up.** Words an old work took from a web look-up or a page it read, and a memory
  learned from them, count as sure in a later work, so a call that would have asked may not; for
  history from before the switch alone (ADR-0395 §5 from it on). Undoing the build is a restore.

## Alternatives considered

- **The finer rule**, each episode by its own calls and each memory by its supports: more exact,
  far more to build, and it already let a look-up work's reply and note read as sure.
- **Always unsure:** every work that recalls anything old would re-run without it.
- **The owner's own act in place of a step:** none of theirs reaches every old record.
