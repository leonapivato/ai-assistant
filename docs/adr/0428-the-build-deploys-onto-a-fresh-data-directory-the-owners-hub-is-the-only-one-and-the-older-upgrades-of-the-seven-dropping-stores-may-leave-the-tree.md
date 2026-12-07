# 428. The build deploys onto a fresh data directory, the owner's hub is the only one, and the older upgrades of the seven dropping stores may leave the tree

- Status: Partially superseded by ADR-0431 (§3:2, for the memory store alone, in the addition alone: its older steps also take in the step that moved its label from 33 to 34, the code only that step calls, and its test)
- Date: 2026-12-07
- Scope: an amending decision. On 2026-12-07 (UTC) the owner answered three of the questions
  ADR-0417 §16 left them (its second, third and fourth). It records the three answers (§2); what
  they change in ADR-0417 §8:8 (§3); what the format step then does with a file at an earlier label
  and which refusals survive (§4); what does not change (§5); what the upgrade check needs (§6);
  who builds it (§7); every earlier clause it touches (§8); what it leaves (§9); and whose each
  point is (§10).
- Authorization: the owner's answer of 2026-12-07 (UTC), typed to the coordinator and recorded on
  [#3998](https://github.com/leonapivato/ai-assistant/issues/3998#issuecomment-7471142820), quoted
  verbatim in §10. The work is owner-directed and under no milestone (the owner, 2026-12-06: "do
  the one build, no milestone needed"). The coordinator assigned 0428. **Every rule below that is
  not the owner's answer is the coordinator's or this decision's own** (§10).
- **A decision only.** It changes no Protocol, type, field, store or code, and removes no upgrade
  itself. It is no contract-surface decision; it takes the adversarial and the architecture review
  at the coordinator's direction.
- **Partially supersedes** ADR-0417 (§8:8's first limb, for §8:3's seven dropping stores alone), in
  the scope §3 gives. It supersedes and amends nothing of ADR-0326, which it applies (§8).
- Partially superseded: 2026-12-07 by [ADR-0431](0431-for-the-length-of-the-build-a-derived-home-follows-its-score-a-derived-floor-is-always-a-reach-unguard-lifts-nothing-while-no-setter-is-stored-and-the-rows-lanes-memory-step-leaves-with-the-older-steps.md) — §3:2, for the memory store alone, in the addition alone: the rows lane's step that moved the memory store's label from 33 to 34, with the code only it calls and its test, is one of that store's older steps and leaves with them in one change (§3:3); the store's format step moves its label from 34 to 35 and drops a file at 33 or 34 whole under §4:1, and `CheckOutcome.bar` admitting `confirmed` stays (ADR-0431 §5:1 to §5:3). Every other clause stands, and §3:2 is unchanged for every other store. This replacement takes effect on ratification of ADR-0431. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.

## Context

ADR-0417 §8:3 has the format step's upgrade drop every record of seven stores (memory,
conversations, stories, plans, the person model, notifications and the outbox), and the owner's
ruling that it may do so is recorded on #3998, as §8:6 requires. ADR-0417 §8:8 then has the step
keep every older upgrade:

> The format step removes no upgrade already in the tree, and each store's step runs after them,
> in order (ADR-0326 §4:5, §4:6).

ADR-0326 §4:6 lets an upgrade leave the tree only once the owner has ruled, on an issue, that no
person's hub holds a file at the version it upgrades from. ADR-0417 §16 put that to the owner as
its fourth question, beside the second (whether their hub is the only one the drop reaches) and
the third (a fresh or the carried data directory at the build's deploy). Its note on ADR-0326
§3:4 read "wipe is fine" as direction, not the recorded ruling. The owner answered all three on
2026-12-07, and the coordinator recorded the answer on #3998 the same day.

**What the older upgrades are.** At `origin/main` `fb67b366c`, each dropping store opens a file at
its own label or at any label it upgrades from, and brings an older one forward step by step before
any read:

| Store | Its label | Earlier labels it upgrades |
| --- | --- | --- |
| Memory, `memory/sqlite_store.py` | `MEMORY_RECORD_FORMAT` 33 | 12 to 32 (`MEMORY_RECORD_FORMATS`), by `SqliteMemoryStore._upgrade`'s steps, after the unlabelled `_migrate_records` and `_migrate_walk_key` |
| Conversations, `memory/conversation_store.py` | `CONVERSATION_RECORD_FORMAT` 19 | 12 to 18 (`CONVERSATION_RECORD_FORMATS`), after the unlabelled `_migrate_search_draw` |
| Stories, `memory/story_store.py` | `user_version` 10 | 1 to 9, by `_migrate` |
| Plans, `planning/sqlite_store.py` | `schema_version` 26 | 12 to 25 (`_UPGRADABLE`) |
| Person model, `memory/person_model_store.py` | `PERSON_MODEL_SCHEMA_VERSION` 4 | 1 to 3 |
| Notifications, `memory/notification_store.py` | `NOTIFICATION_SCHEMA_VERSION` 3 | an unlabelled file holding its records' table, 1 and 2 |
| Outbox, `memory/notification_outbox.py` | `OUTBOX_SCHEMA_VERSION` 1 | an unlabelled file holding its `outbox` table |

**What keeping them costs.** The format step's pull request,
[#4021](https://github.com/leonapivato/ai-assistant/pull/4021), has moved five of these stores (the
person model, notifications, the outbox, stories and plans), and conversations and memory are not
started. Because §8:8 keeps every older step and runs the format step after them, each older step
that decoded a record through a type the format step changes has to go on doing what it did at the
base: the lane froze private copies of the base's shapes for them on its branch (its readings 25,
40 and 41: a frozen notification candidate for the notification and outbox steps, and built shapes
for the plan store's) and pinned each older step's output in tests of its own, and its reading 41
says the memory store's step will need the same for a framed memory. All of that work exists only
so that steps whose output the format step then drops, in the same transaction, keep running.

**Why removing them is safe here.** No build of `main` reaches a person's hub between the format
step's merge and the build's last lane (ADR-0417 §9:5), and the owner has ruled that the build's
deploy is onto a fresh data directory, on their hub alone (§2). CI's upgrade check writes every
store with the base build, at the base's own labels, and opens it with the head
(`scripts/upgrade_check.py`), so it never runs a step from a label below the base's (§6).

## Decision

We will record the owner's three answers; let the upgrades the seven dropping stores carried
before the format step leave the tree, the format step then dropping a file at any earlier label
whole; and change nothing else.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision removes, builds, wipes and deploys nothing itself; §3 allows
> removals that the lanes of §7 make.

### 2. The owner's three answers

> **Normative.** The build's deploy to the owner's hub is onto a fresh data directory, as the owner
> ruled under ADR-0326 §3:4 (ADR-0417 §16, its third question), and under ADR-0326 §3:5 it takes
> the backup of the directory it leaves and deletes nothing; this rules the kind of that deploy,
> not its go-ahead.

> **Normative.** No lane reads this decision, or the rulings on #3998, as reaching a person's hub
> other than the owner's: the owner ruled that their hub is the only person's hub that will open
> these stores at their present labels (ADR-0417 §16, its second question).

> **Normative.** The upgrades the seven stores of ADR-0417 §8:3 carried before the format step may
> leave the tree, as the owner ruled under ADR-0326 §4:6 (ADR-0417 §16, its fourth question).

The owner's ruling and its recording on #3998 meet both conditions ADR-0326 sets. §3:4 asks a
fresh directory "for that hub and that deploy, recorded on a GitHub issue before the deploy": the
hub is the owner's, the deploy the build's, and the record precedes it. §4:6 asks that the owner
has ruled, on an issue, "that no person's hub holds a file at the version it upgrades from": #3998
records that no person's hub holds, or will hold after that deploy, a file at the versions the
older upgrades start from.

### 3. What changes in ADR-0417 §8:8

> **Normative.** ADR-0417 §8:8's first limb, "The format step removes no upgrade already in the
> tree", no longer binds memory, conversations, stories, plans, the person model, notifications or
> the outbox: their older steps may be removed, by the format step's lane for a store it has not
> yet moved, and by a later lane for the rest.

> **Normative.** A store's **older steps** are every part of its code that brings a file written by
> an earlier release toward the label the format step's base writes, labelled steps and the
> unlabelled ones that run on every open alike, together with the code only they call.

> **Normative.** A lane removes a store's older steps all in one change or not at all, so that the
> store either runs every older step before its format step or runs none.

> **Normative.** Where a store keeps its older steps, §8:8's second limb binds it as it stands: its
> format step runs after them, in order.

### 4. What the format step then does

> **Normative.** Where a store's older steps are removed, its format step's upgrade drops every
> record of a file at any earlier label that store's code upgraded before, without running an
> earlier step, and leaves the store at its new label as ADR-0417 §8:3 leaves a file at the label
> the step's base writes.

> **Normative.** ADR-0417 §8:7's test stands, over a file the store's code at the lane's base
> wrote; and the lane that removes a store's older steps also opens with its format step every
> file at an earlier label of that store the tree keeps as a test fixture, each found open at the
> new label holding what a store first created holds and no other record or table, and taking a
> read and a write after a reopen.

> **Normative.** A refusal raised by code that is not an older step of the store, whether of a
> label newer than the store's code, of a label it never upgraded (one from before ADR-0309 §6:1's
> deploy among them) or of a file no release of that store wrote, each as ADR-0326 §5:1 permits,
> stands as built and where it stands in the open.

> **Normative.** A file an older step would have refused midway as damaged is refused only where a
> refusal that remains (§4:3) refuses it first, and is otherwise dropped whole under §4:1.

> **Normative.** Where the order of a remaining check and the drop is the lane's own to set, as in
> a store whose format step is not yet built, the lane sets it so that a file at an earlier label
> is refused only where it cannot be read as that store's file at all (its label unreadable,
> ambiguous or none that store upgraded, or a table that store's code does not create at that
> label), and is otherwise dropped whole.

**Which refusals survive, store by store**, read at `fb67b366c`. The refusals that remain are those
the store's open raises before its first older step, or on every open whatever the label; those
that go are raised inside an older step.

| Store | Remain (§4:3) | Go with the older steps, the file then dropped whole (§4:4) |
| --- | --- | --- |
| Memory | `inspect_existing` and `stored_format` (`memory/_episode_format.py`): a marker missing, not one row, or outside the labels the store opens; the inspection's own refusals of a changing file or a multi-database journal. `SqliteMemoryStore._verify_or_init_meta`'s refusal of a store another embedder built runs on every open, after the steps today: the memory lane sets it against the drop under §4:5, so that a file at an earlier label built by another embedder is dropped, not refused | The `MemoryStoreError` an older step raises on a record it cannot decode: in `_migrate_records` (`_micros_from_json`), `_upgrade_to_memories` (`_upgrade_row`), `_upgrade_to_placed`, `_upgrade_to_continuing`, `_upgrade_to_parties` (`_carry_parties`), `_upgrade_to_understood`, `_upgrade_to_called` and `_upgrade_to_facts` |
| Conversations | `inspect_existing` and `stored_format`, as for memory; `SqliteConversationStore._set_foreign_keys` | None: no older step refuses at open; each leaves a row it cannot read for the read to refuse, and such a row is now dropped with the file |
| Stories | `SqliteStoryStore._setup`'s refusal of a `user_version` it neither writes nor upgrades | `_migrate`'s, through `_migrate_3` and `_named_in`: a summary record of layouts 2 and 3 that the earlier layout did not write |
| Plans | `SqlitePlanStore._verify_or_init_meta`: an ambiguous or unparseable marker (`_read_meta`, `_meta_int`), a label newer than the code or below 12; `_refuse_foreign_tables`, a table the code does not create at the file's label, the retired cascade table admitted at 17 or below; `_verify_record_tables`, run on every open before the record steps | The `PlanningError` `_record_scores`, `_record_says` and `_record_voices` raise on a record they cannot carry |
| Person model | `SqlitePersonModelStore._prepare`: tables under a label it neither writes nor upgrades, or a label with no tables | None: no older step refuses at open; each leaves a row it cannot read for the read to refuse |
| Notifications | `SqliteNotificationStore._prepare`'s refusal of a label it neither writes nor upgrades | None, as for the person model |
| Outbox | `SqliteNotificationOutbox._prepare`'s refusal of a label it neither writes nor upgrades | `_upgrade_to_said`'s refusal of an unlabelled file holding an entry that already carries a say and a level |

### 5. What does not change

> **Normative.** Telegram intake and place settings keep every upgrade they carry (ADR-0417 §8:4),
> the identity store is untouched (ADR-0417 §8:5), and nothing an upgrade of any of the three calls
> is removed with another store's older steps.

> **Normative.** ADR-0417 §8:9 stands: a later lane of this build that changes a stored shape
> again ships its own upgrade and test under ADR-0326 §4, whether or not a deploy lies between,
> since ADR-0326 §4:1 binds every schema change and the upgrade check opens what the base wrote.

> **Normative.** Removing a store's older steps is allowed, not required: the five dropping stores
> #4021 has moved keep theirs until a lane removes them, and the frozen base shapes and the
> earlier-steps tests kept for them may leave with them, the earlier-label fixtures staying as
> §4:2's inputs.

### 6. What the upgrade check needs

Nothing beyond what `scripts/upgrade_stores.py`'s docstring already provides for a drop "under
the owner's ruling (ADR-0326 §4:4)": the format step raises a dropping store's shape and adds a
carry from the old one, which restates the drop to no records (ADR-0417 §8's note on ADR-0326
§7:2). That carry is the same whether or not the store's older steps leave, since the base build
writes every store at its own label and its read-back is carried from that shape alone.

Removing an older step does not change what the check applies. `carried` in
`scripts/upgrade_check.py` runs the carries from the base's shape up, and `applied_label_carries`
only a label carry whose step is above the label the base left. A later lane that removes the older
steps of a store already moved opens, in the check, a file at that store's own label, which no step
moves, so its read-back needs no new carry. The older carries are then never reached; whether they
stay is not this decision's.

> **Normative.** A lane that removes a store's older steps keeps CI's `upgrade` job green on its own
> pull request, and changes `scripts/upgrade_stores.py` only as that file's docstring provides.

### 7. Who builds it

> **Normative.** The format step's lane may remove the older steps of each store it has not moved
> when this decision merges, conversations and memory as far as it has not built them; a later
> cleanup lane, unscheduled, may remove those of the stores already moved.

> **Normative.** No deploy follows from this decision: the build's deploy waits on the owner's
> go-ahead, and ADR-0417 §9:5 stands.

### 8. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacement on ADR-0417's status line and in a
> dated header note on it, atomically with this ADR under ADR-0070 and ADR-0082, preserving its
> ratified body; the replacement takes effect on this ADR's ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0417 §8:8, first limb | Goes for the seven dropping stores; stands for the two converting stores | §3:1, §5:1 |
| ADR-0417 §8:8, second limb | Stands where a store keeps its older steps | §3:4 |
| ADR-0417 §8:3 | Its outcome unchanged; reached from any earlier label | §4:1 |
| ADR-0417 §8:4, §8:5 | Stand | §5:1 |
| ADR-0417 §8:6 | Met on #3998, as before | §2 |
| ADR-0417 §8:7 | Stands, over a file the base wrote | §4:2 |
| ADR-0417 §8:9 | Stands | §5:2 |
| ADR-0417 §9:5 | Stands; the deploy waits on the owner | §7:2 |
| ADR-0326 §3:4, §3:5 | Applied: the owner's fresh directory for the build's deploy, with its backup | §2:1 |
| ADR-0326 §4:6 | Applied: the owner's ruling on #3998 lets the older upgrades leave | §2:3, §3:1 |
| ADR-0326 §4:4 | A file at an earlier label dropped under the drop ruling #3998 records | §4:1 |
| ADR-0326 §4:5 | Stands: a build still opens a file any release since ADR-0309 §6:1's deploy wrote, by the one upgrade left from that file's label | §4:1 |
| ADR-0326 §4:7 | Not used: an earlier label is dropped, not refused | §4:1, §4:3 |
| ADR-0326 §5:1 | Every remaining refusal is one it permits; a damaged file at an earlier label is dropped where nothing that remains refuses it | §4:3, §4:4 |
| ADR-0326 §7:2 | The drop's carry, as `scripts/upgrade_stores.py` provides | §6 |

ADR-0326 takes no header note: this decision applies §3:4, §3:5 and §4:6 and supersedes none of
it. ADR-0417's note "ADR-0326, clause by clause" reads as this decision gives where it speaks of
§4:6 and §8:8, and its §14 item 3 is unchanged in what it delivers; the later cleanup lane of §7:1
is outside §14's list.

**ADR-0417 §16 after this decision**, one line each:

1. Answered on #3998 (the drop ruling).
2. Answered on #3998, recorded here (§2:2).
3. Answered on #3998, recorded here (§2:1).
4. Answered on #3998, recorded here (§2:3, §3).
5. Answered on ADR-0417's pull request,
   [#3994](https://github.com/leonapivato/ai-assistant/pull/3994#issuecomment-7461816779) and
   [its later comment](https://github.com/leonapivato/ai-assistant/pull/3994#issuecomment-7463076166).
6. Answered "Yes" on 2026-12-07, and owed a decision of its own.
7. Answered through ADR-0420 §8:8, §8:9 and §8:12.

### 9. What this decision leaves to others

- **The go-ahead for the build's deploy**, which the coordinator asks the owner for.
- **An identity for a person outside the household** (ADR-0417 §16, its sixth question).
- **Removing the older steps of the stores already moved**, by a later cleanup lane, unscheduled.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 10. Whose each point is

**The owner's words**, typed to the coordinator on 2026-12-07 (UTC), to three questions put
together under "At the deploy, not before": a fresh or the carried data directory; "Whether your
hub is the only one the drop reaches"; "Whether old upgrade code may leave the tree". Their answer,
verbatim for these three:

> "fresh; yes mine is the only hub; yes it may leave the tree"

So §2:1 ("fresh"), §2:2 ("yes mine is the only hub") and §2:3 ("yes it may leave the tree") are
the owner's. Earlier, on 2026-12-06, the owner had said "wipe is fine" (ADR-0417 §17 quotes it),
and their ruling on the drop is #3998's.

**The coordinator's:** what changes in §8:8, and that the format step's lane removes the older
steps of a store it has not moved and a later lane the rest (§3:1, §7:1); the drop of a file at
any earlier label with no earlier step, §8:3's outcome unchanged, §8:7's test standing, the
refusals that remain standing as built, and the rule of §4:5 (§4:1 to §4:5); that the converting
stores and the identity store keep everything, that §8:9 stands, and that removal is allowed, not
required (§5); what the upgrade check needs (§6); and who builds (§7).

**This decision's own:** §1; what an older step is (§3:2); that a store's older steps leave together
(§3:3); that §8:8's second limb binds a store that keeps them (§3:4); that the lane removing a
store's older steps tests its drop over every earlier-label fixture the tree keeps (§4:2's last
limb); what §4:5's "cannot be read as that store's file at all" names (its parenthesis); that
nothing an upgrade of the converting stores or the identity store calls leaves with another store's
steps (§5:1's last limb); that the earlier-label fixtures stay (§5:3's last limb); §6:1; §8's table
and header note; the store-by-store table of §4, the memory store's embedder check under §4:5 among
it; and every wording.

## Consequences

- The format step's lane can build conversations and memory with no older step to keep running: no
  frozen base shape for a framed memory, and no test pinning what an older step leaves before the
  drop.
- The five stores already moved keep their older steps and the work that keeps them running until
  a cleanup lane removes them; nothing breaks while they stay.
- A file at any label a dropping store opened before still opens, dropped whole, so a carried
  directory would still open under a build without the older steps. A damaged file at an earlier
  label is dropped where it was refused before, unless a check that remains refuses it.
- The owner's hub alone is covered. A person's hub other than the owner's that came to hold these
  stores would need a ruling of its own before a build without the older steps reached it.
- **Revisit** if a person's hub other than the owner's is set up before the build's deploy, or if
  the deploy is not onto a fresh directory after all.

## Alternatives considered

- **Keep ADR-0417 §8:8 whole.** Every older step stays and keeps running before a drop that
  empties what it carried; that is the cost #4021's readings 25, 40 and 41 record, and the owner
  has ruled the steps may go.
- **Refuse a file at an earlier label instead of dropping it.** ADR-0326 §4:7 would read that as a
  fresh directory, which the owner has ruled for the deploy, but a refusal would make a carried
  directory unopenable and break ADR-0326 §4:5's chain for no gain: the drop already empties those
  records under #3998.
- **Remove the older steps of every dropping store in the format step's pull request.** Widens a
  lane already handed off seven times; the stores it has moved run correctly as they are, so §7:1
  leaves them to a later lane.
