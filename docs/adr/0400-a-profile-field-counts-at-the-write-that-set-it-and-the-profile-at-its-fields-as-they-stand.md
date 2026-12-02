# 400. A profile field counts at the write that set it, and the profile at its fields as they stand

- Status: Partially superseded by ADR-0401 (§3:1, in "fixed", for each record written before the first start of the build in which ADR-0397 §7:6's switch lands, and for the one step ADR-0401 §3 runs in that build alone: a `ProfileChange` a work wrote is read again as sure) and ADR-0407 (§3:1, in "fixed", as ADR-0401 left it: ADR-0407 §11's step also gives a `ProfileChange` its say) and ADR-0410 (§2:2, in *wherever a work is shown any of it*)
- Date: 2026-12-01
- Scope: an amending decision of milestone 23 (acceptance
  [#3798](https://github.com/leonapivato/ai-assistant/issues/3798), batch
  [#3800](https://github.com/leonapivato/ai-assistant/issues/3800)) on
  [ADR-0395](0395-every-text-carries-the-say-and-the-level-it-was-written-under-set-by-code-when-it-is-written-or-arrives-and-a-work-keeps-both-from-what-each-of-its-models-is-shown.md)
  §3:5 and §4:5, for the profile alone: its say and level (§2), their storing (§3), what stands
  (§4), what a person would see (§5), earlier decisions (§6), a build note (§7), what it leaves (§8)
  and whose each point is (§9).
- Authorization: the owner's words, verbatim. On 2026-12-01, "Yes to both", to the coordinator's
  question whether to keep six other calls as they stood and to take the coordinator's pick on this
  one, put as "a field you set by your own act counts at that write alone, so re-setting it clears
  it"; the second yes is the ruling, the first not this decision's. On 2026-11-29, "continue through
  m23 without me, im going to sleep, use you best judgment", the delegation under which the
  coordinator ratifies this decision without showing its text first. Everything beyond the ruling
  is **the coordinator's proposal under delegated ratification, not an owner ruling** (§9). The
  coordinator assigned 0400.
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field or code. It
  changes what the say and level ADR-0395 §4:1 puts on the profile hold, and what a
  `PersonModelStore` write of a field owes, so it takes the adversarial and the architecture review.
- **Partially supersedes** ADR-0395 (§3:5 and §4:5, each for the profile alone), as §6 records.
- Partially superseded: 2026-12-01 by [ADR-0401](0401-a-record-from-before-the-authority-switch-counts-as-sure-save-what-arrived-from-outside.md) — §3:1, in "Each `ProfileChange` keeps its write's, fixed", for each record written before the first start of the build in which ADR-0397 §7:6's switch lands, and for the one step ADR-0401 §3 runs in that build alone: a change is read again as sure, and the profile takes its fields' from its changes as §2:2 gives them (ADR-0401 §2). Every other clause stands. This replacement takes effect on ratification of ADR-0401. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-02 by [ADR-0407](0407-a-works-authority-is-the-set-of-voices-whose-words-it-holds-each-checked-at-its-own-strength-a-fetch-is-an-ordinary-call-and-the-audience-alone-bounds-what-a-work-sees.md) — §3:1, in "fixed", as ADR-0401 left it: ADR-0407 §11's one step gives a `ProfileChange` a work wrote its home's people's voices at normal, its say among them. Every other clause stands. This replacement takes effect on ratification of ADR-0407. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-02 by [ADR-0410](0410-what-a-work-is-shown-without-asking-is-chosen-by-the-voices-of-its-own-inputs-and-anyone-may-note-what-it-relied-on.md) — §2:2, in *wherever a work is shown any of it*: a profile a work is shown with a field left out counts at the fields it shows (ADR-0410 §3:2); a producer's read and the profile as stored stand. Every other clause stands. This replacement takes effect on ratification of ADR-0410. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0395 §4:1 puts one say and one level on the profile, one record for ADR-0338 §3's five fields,
and their own on each `ProfileChange`; §3:5 folds each write into a stored record, "and no write
takes anyone out of a record's say or raises its level." So one field a work writes at weak, after
a search, leaves the profile weak for good, even once the owner sets that field again. Planning is
shown the profile every round (ADR-0338 §7:3), so from the checking decision's switch (ADR-0397
§7:6) every work would start at weak, and every call whose bar is normal would ask on a card.

The store (`main` at `9a9c87d16`) logs a `ProfileChange` in the same transaction as every write
that changes a field, the hub's seed included (`SqlitePersonModelStore._write_field`,
`SqlitePersonModelStore._prepare`); the log is append-only and read in the order written, and a
write of the value a field holds logs nothing (ADR-0338 §3:3). So a field's latest change is the
write that left it as it stands. **Words** are ADR-0395's; the **owner's own act** is its §3 row
for a record the owner's own act writes, here on the panel (ADR-0338 §8:2).

## Decision

We will count each profile field at the say and level of the write that set its present value, and
the profile at its fields' taken together and the lowest of them.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision rules a hub that admits the owner alone (ADR-0395 §1:2), and the
> profile alone; it changes nothing a work is shown of the profile or who may write it (ADR-0338
> §3:4, §7), and nothing it builds decides before the checking decision's switch (ADR-0395 §1:3).

### 2. The profile's say and level

> **Normative.** A field that holds a value counts at the say and level its latest logged change
> carries, as ADR-0395 §3 and §3:6 give that write; a field that holds none adds no one and lowers
> nothing (ADR-0395 §2:4).

> **Normative.** The profile's say is its fields' says taken together and its level the lowest of
> theirs, and it counts at those wherever a work is shown any of it or a producer reads it.

> **Normative.** A write that changes a field replaces that field's say and level and no other
> field's; a write of the value a field holds changes nothing (ADR-0338 §3:3).

So a field the owner sets by their own act counts at the owner's say and lowers nothing, and setting
it anew clears what an earlier write of it left. A level is a fact about who something comes from
(ADR-0366 §5:8), and the profile holds each field's present words and no others: a replaced value
is no longer held, no block counts any higher (ADR-0391 §8:1), and a yes adds nothing to the write
it runs (ADR-0397 §3:4). A field with no value is shown as not set (ADR-0338 §3:9), a value code
sets. Typing the value a field holds is no write, so a field a work set to the value the owner wants
is taken back by clearing it and setting it again.

### 3. How it is stored

> **Normative.** The profile's say and level, where ADR-0395 §4:1 puts them, hold §2:2's value,
> set by each write that changes a field in the same step as its change, so a write may raise the
> profile's level or take someone out of its say. Each `ProfileChange` keeps its write's, fixed.

> **Normative.** The person model's step under ADR-0395 §4:5 writes on the profile §2:2's value
> from its changes as that step labels them, in place of §3's last row, and this decision's build
> ships in the release that first carries that step, so it adds no format step.

Stored, because ADR-0395 §5:3 reads a stored record at what is recorded on it, so no reader changes;
a fold kept beside a per-field read would be a value no reader may use. The log already holds each
field's writes in order, each with its own say and level.

### 4. What stands

> **Normative.** ADR-0395 §3:5 stands for every record but the profile, and for the profile in its
> words "it is a new block (ADR-0391 §8:1)"; ADR-0395 §3:6 stands, a field accepted from a
> suggestion counting at the suggestion's say and level, and each `ProfileChange` and
> `PersonSuggestion` keeps its own.

> **Normative.** ADR-0391 §10 and ADR-0371 §7 stay parked as ADR-0391 §10:1 leaves them: nothing
> here makes a person's yes, seeing or review raise what another's words count at.

The owner typing a value is not that: the field's words are then the owner's own, and the words
they replaced are no longer held. A review would make another's words count at the reviewer's say;
accepting a suggestion keeps its words, so keeps their say and level. The profile's score stays as
ADR-0393 §4:5 rules it.

### 5. What a person would see

Nothing before the checking decision's switch. After it, once a work at weak, say after a search,
writes a field under the owner's yes (ADR-0338 §8:5), or the owner accepts a suggestion resting on
such a work, every later work is shown a weak profile and asks on a card for calls whose bar is
normal, and a field such a work writes is weak too. When the owner sets or clears each such field
themselves, the profile makes works ask no more; anything else a work is shown, an earlier episode
that held the weak profile among it, counts as ADR-0395 has it.

### 6. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacement on the status line of ADR-0395 and
> in a dated header note on it, atomically with this ADR under ADR-0070 and ADR-0082, preserving
> its ratified body. It takes effect on this ADR's ratification.

| Clause | Becomes |
| --- | --- |
| ADR-0395 §3:5, a write's fold | For the profile, "gives it its say taken together with the say the write's own rule gives, and the lower of the two levels" and "and no write takes anyone out of a record's say or raises its level" are superseded: a write gives it §2:2's value (§3:1) |
| ADR-0395 §4:5, the step's last row | For the profile alone: the step writes §2:2's value from its changes (§3:2) |

Read through and standing: ADR-0395 §1:2, §1:3, §2:4, §3:6, §4:1, §5:3; ADR-0391 §8:1, §10:1;
ADR-0371 §7; ADR-0397 §3:4, §7:6; ADR-0338 §3:3, §3:4, §3:9, §7, §8:2, §8:5; ADR-0393 §4:5.

### 7. A build note

An outline, landing before the checking decision's switch; the coordinator redraws it.

- **The person model store** sets the profile's say and level from each field's latest change at
  every write that changes a field, an accepted suggestion's included, and in its step (§3:2); the
  fake (`testing/person_model.py`) does the same, and the conformance suite
  (`tests/orchestration/person_model_contract.py`) gains a case for each of §2:1 to §2:3.
- **`core`:** no type or member changes; the profile's docstring says what the two values hold.
- **Readers:** the person block (ADR-0338 §7:1), a changed field's news (ADR-0360 §4:1) and the
  observer (ADR-0338 §7:4) read the profile's say and level as stored.

### 8. What this decision leaves

- **The owner:** ADR-0391 §10's two points. **Milestone 24:** another person's profile, and a field
  another person writes.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 9. Whose each point is

The owner's: the ruling and the delegation the Authorization quotes, which give §2's rule as it
reaches a field the owner sets by their own act: it counts at that write alone, and setting it anew
clears what an earlier write left. **Everything else is this decision's, the coordinator's proposal
under delegated ratification, not an owner ruling:** §2's rule for every other write, a field with
no value and the write of a held value among them; §3 and §6; and §1, §4, §5, §7 and §8.

## Consequences

- One weak write no longer lowers every work for good, and the owner's own act takes it back. The
  profile is the one record whose level may rise; nothing a work or an episode holds rises.
  **Revisit** when a second person is admitted.

## Alternatives considered

- **The fold kept, read per field by each reader.** Set aside (§3's note).
- **A cleared field at its clearing write's level.** Set aside: it holds no words.
- **A logged change for the owner re-typing a held value.** Set aside: it narrows ADR-0338 §3:3 and
  the `ProfileChange` type, and clearing then setting reaches the same.
