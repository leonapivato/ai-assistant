# 401. A record from before the authority switch is weak only where it, or its own work, brought outside content in

- Status: Proposed
- Date: 2026-12-01
- Scope: an amending decision of milestone 23 (acceptance
  [#3798](https://github.com/leonapivato/ai-assistant/issues/3798), batch
  [#3800](https://github.com/leonapivato/ai-assistant/issues/3800)) on
  [ADR-0395](0395-every-text-carries-the-say-and-the-level-it-was-written-under-set-by-code-when-it-is-written-or-arrives-and-a-work-keeps-both-from-what-each-of-its-models-is-shown.md)
  and
  [ADR-0371](0371-outside-text-holds-no-grants-code-sorts-every-read-by-its-source-raw-text-is-read-only-in-work-that-cannot-act-and-text-carries-its-level.md)
  §5:3: which records it reads again (§2), the rule in each store (§3, §4), how it is applied (§5),
  what stands (§6), what a person would see (§7), earlier decisions (§8), a build note (§9), what
  it leaves (§10) and whose each point is (§11).
- Authorization: no words of the owner's rule on it. Every point is **the coordinator's proposal,
  not an owner ruling** (§11), and **the owner reads this text before it is ratified**. The
  coordinator assigned 0401.
- **A decision only.** It changes no Protocol, type, field or code; it adds a step to each store's
  upgrades that may raise a stored level, so it takes the adversarial and architecture reviews.
- **Partially supersedes** ADR-0395 (§3's last row, §3:1, §3:5, §4:5, §5:6) and ADR-0371 (§5:3),
  each for the records and the one step this decision names, as §8 records.

## Context

ADR-0395 §3's last row, and ADR-0371 §5:3 before it, read a record from before its level could
be recorded as weak "where it is marked as resting on outside content" or is an outside episode.
Each store's upgrade wrote that row and logged `store_said_upgraded` (ADR-0395 §4:5; `said_levels`
and `outside_episode` in `memory/_says_upgrade.py`, restated in `planning/_says_upgrade.py`). The
old mark is sticky (#2798, #2856): `read_outside_content` in `orchestration/authorizer.py` makes
it an activation-wide fact, true when a work was only *shown* a marked episode or note, and that
fact set an episode's `Provenance.derived_from_external` and its rounds' `notes_marked`, a note's
`outside`, a task's `outside_content` and the `*_OVER_OUTSIDE` origins of a memory's supports. So
the mark spread far beyond the works that read outside content themselves.

**The evidence** (#3869 and its comment "Live counts"; counts only). On a copy of the live store
the upgrade gave weak to 56 of 74 episodes, 9 of 16 story notes and 22 of 25 summary versions. Of
ten ordinary works driven on the live hub at `c5bcfd179`, 8 would have re-run beyond the audience
(89 episodes, 27 matters and 1 message below the level cut), and all 10 ended at weak, an
arithmetic question among them, each storing its episode and its writes at weak (ADR-0398 §6:2).

**What the records tell apart** (`main` at `a3401385f`). An episode holds its inputs' parties
and levels, and evidence sourced by a result's label (`DigestingStage.digest_result`) or a memory's
(recall's digest, `digest_records`); a memory's supports name their episodes in the same file.
Every other store's link to a work names another store's file, which no store's upgrade reads.

**Words** are ADR-0395's. A **counted record** is one written while the re-run only counted, from
the first counting deploy (2026-12-01) to the deploy of §5:1's build. A **result as it arrived** is
one held as its text arrived (ADR-0308 §6:3), as against one held by the ids of the assistant's own
records (ADR-0308 §6:2). A bare section reference, such as §3:1, is to this decision.

## Decision

We will read every record that carries weak from before the authority switch again, once, store by
store: weak where it, or its own work, brought outside content in, and lowering nothing otherwise.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision rules a hub that admits the owner alone (ADR-0395 §1:2), and
> changes nothing the running hub reads, shows, allows, asks or sends before §5:1's build.

### 2. Which records it reads again

> **Normative.** The step reads again each record §3 and §4 name that carries weak when §5:1's
> step runs, a record from before the upgrade and a counted record alike. A record carrying none,
> normal, or lowering nothing keeps it.

> **Normative.** The step leaves every say as it is: it reads a level alone, and never lowers one.

A counted level was written with no re-run, lower than the deciding build would write; read as
the older history is (every old message lowers nothing), the counted days do not stand apart as
the one stretch that makes a chat re-run or ask. Weak is the one level the mark's spread writes; a
none comes from a stranger, a forward, a relay mark or an approval's work, left as they are (§10).

### 3. In the memory store

> **Normative.** An episode with a processing record is weak where an input it holds is stored at
> weak or below, where an input is outside by its parties read with its relay mark (ADR-0351 §5:1),
> or where one of its own digests holds an evidence item whose source is a result's label; it
> lowers nothing otherwise. An episode with no processing record keeps what it carries.

> **Normative.** A memory is weak where its band is not asserted and a support's origin is
> `EVIDENCE`, `OUTSIDE_INPUT` or `LEGACY_OUTSIDE`, or is `ASSISTANT_MESSAGE_OVER_OUTSIDE` or
> `REMEMBERED_OVER_OUTSIDE` on an episode §3:1 leaves weak; it lowers nothing otherwise.

> **Normative.** An episode's inputs and messages keep the levels they carry: each was set by its
> own parties or sender when it arrived.

`derived_from_external`, `notes_marked` and a digest over stored records alone weigh nothing: each
says what a work was shown or recalled. A counted task's own work keeps its input's weak.

### 4. In every other store

> **Normative.** In the story, conversation, plan, person-model and notification stores and the
> outbox, a record is weak where its own mark names an outside origin of its own, and lowers
> nothing otherwise.

> **Normative.** Such an origin is a suggestion's, or an observation record's framed memory's,
> `EVIDENCE`, `OUTSIDE_INPUT` or `LEGACY_OUTSIDE`; an observation record takes the lowest of its
> framed memories'. A note, a summary version, a task, an approval request, a message, a held
> notification and an outbox entry hold none.

> **Normative.** A profile change takes its suggestion's level, as §4:2 reads it, and a change
> with no suggestion lowers nothing. The profile takes its fields' as ADR-0400 §2:2 gives them
> from those changes.

### 5. How it is applied

> **Normative.** Each store named in §3 and §4 runs the step once, as an upgrade under ADR-0326
> §4 with its test (ADR-0326 §4:2), in the build in which ADR-0397 §7:6's switch lands or in a
> build never deployed without it, and advances its label by one.

> **Normative.** An earlier build refuses a file the step has run on (ADR-0326 §5:3), so undoing
> that deploy is a restore (ADR-0326 §5:4).

> **Normative.** Each store's step writes one log event: the store, and by kind of record how many
> it raised and how many it left weak. It carries no text, no identifier and no person's words,
> and goes to the hub's log alone (ADR-0383 §11:3).

No earlier, since while the re-run only counts the works that follow would undo it. The step is
no part of the switch: ADR-0397 §7:6 and ADR-0398 §6:6 ("changes nothing else") are read of the
modes, and stand.

### 6. What stands

> **Normative.** Every other row of ADR-0395 §3's table stands, its digest row among them: a
> digest's findings carry weak whatever it read (ADR-0371 §4:5, which the owner parked).

> **Normative.** ADR-0395 §5's keeping, ADR-0398 §4's re-run and its reading of a story member's
> level as it stands, ADR-0400, and every mark and what each mark routes stand.

### 7. What a person would see

Nothing before the switch. After it, ordinary works still recall the older history, a chat that
continues across the switch included, without starting again or asking for it. What a work itself
looked up on the web still counts as weak, and a request continuing it keeps weak and asks.

### 8. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacement on the status lines of ADR-0395 and
> ADR-0371 and in a dated header note on each, atomically with this ADR under ADR-0070 and
> ADR-0082, preserving their ratified bodies. It takes effect on this ADR's ratification.

| Clause | Becomes, for §2:1's records and §5:1's step alone |
| --- | --- |
| ADR-0395 §3's last row, ADR-0371 §5:3 | Its level is §3's or §4's |
| ADR-0395 §3:1, "and they are fixed after" | The step may raise a level once |
| ADR-0395 §3:5, "or raises its level" | The same |
| ADR-0395 §4:5, "steps once" | Each store steps a second time, for §5:1 |
| ADR-0395 §5:6, "and never rises" | An episode's level may rise at the step |

Read through and standing: ADR-0395 §1:2, §1:3, §3's other rows, §5:1 to §5:5; ADR-0371 §4:5;
ADR-0391 §2:5, §10:1; ADR-0398 §3, §4, §6; ADR-0397 §7:6; ADR-0400; ADR-0351 §5:1; ADR-0308 §6;
ADR-0326 §4, §5; ADR-0383 §11:3. `derived_from_external` stays written and shown (ADR-0398 §3).

### 9. A build note

An outline the coordinator redraws: a `memory/` lane (§3; §4 in its five stores) and a `planning/`
lane (§4 in the plan store), each with ADR-0326 §4:2's test, no `core` change and no
`PROTOCOL_VERSION` step; then the counts read again on a copy of the live store opened by it.

### 10. What this decision leaves

- **The owner:** whether an approval's own work, which starts at none (ADR-0392 §6:5), should
  lower later works through its episode (#3869's second question). And #3881: a recalled memory
  carrying the old mark still goes to a digest, whose findings are weak whatever it read, and
  recall's findings are not fetched (`fetched=one.result_id is not None` in
  `orchestration/planning.py`), so after the switch such a memory would be kept from an ordinary
  work's second pass: found in the code, not in the live counts, and on ADR-0371 §4:5, which the
  owner parked, so put to the owner before the switch.
- **Before the switch:** #3867 and #3880. **The memory decision:** a memory's mark (ADR-0398 §3:3).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 11. Whose each point is

**Every point is the coordinator's proposal, not an owner ruling**, §1 to §10; no words of the
owner's rule on any of it. **The owner reads this text before it is ratified.**

## Consequences

- **The limit, plainly.** For a record written before the switch, only the episode of a work that
  itself brought outside content in stays weak, with a memory resting on it. That work's reply, its
  note, its summary and its task read as lowering nothing, and so does an old episode that only
  continued a conversation about a look-up: outside words can reach a later work through them at
  normal. A story-linked cut still takes the weak episode (ADR-0398 §4:4). This is accepted for
  records from before the switch alone; from it on, every record carries what its work held.
- Seven store labels advance in the switch's build, so undoing it is a restore. **Revisit** if the
  counts on the copy still show most works re-running, or with the memory decision.

## Alternatives considered

- **A cross-store step**, an offline tool under ADR-0083 §10's pattern giving each record its
  work's episode level. Not taken: new store members and a new mechanism, for a few days' records.
- **Counted records keeping their level** (§2's note); **the step at a counting deploy** (§5's
  note); **a digest over stored records at the lowest of what it read**, which narrows ADR-0371
  §4:5, a point the owner parked (§10). Each set aside.
