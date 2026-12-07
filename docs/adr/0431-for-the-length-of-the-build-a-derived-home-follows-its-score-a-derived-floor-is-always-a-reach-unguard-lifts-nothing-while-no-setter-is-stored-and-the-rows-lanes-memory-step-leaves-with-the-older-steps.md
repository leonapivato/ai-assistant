# 431. For the length of the build a derived home follows its score, a derived floor is always a reach, `unguard` lifts nothing while no setter is stored, and the rows lane's memory step leaves with the older steps

- Status: Accepted
- Date: 2026-12-07
- Scope: four rulings for the memory store's move in ADR-0417's format step (#4021), each holding
  for the length of the build alone, from the format step until the last lane (ADR-0417 §9). It
  states its status and scope (§1); a derived home (§2); a derived floor (§3); `unguard` (§4); the
  rows lane's memory step (§5); the cases they settle (§6); earlier decisions (§7); what it leaves
  (§8); and whose each point is (§9).
- Authorization: the coordinator's rulings of 2026-12-07 on the three questions the format step's
  tenth holder stopped on ([#4021](https://github.com/leonapivato/ai-assistant/pull/4021#issuecomment-7475112866))
  and on the memory step the rows lane added. The work is owner-directed and under no milestone (the
  owner, 2026-12-06: "do the one build, no milestone needed"). The coordinator assigned 0431. No
  owner sentence is quoted and none was asked: **every rule below is the coordinator's ruling, and
  every wording this decision's own** (§9).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store or
  code. It decides what the memory store's writers refuse while the build runs (§2) and what a
  stored shape's upgrade carries (§5), so it takes the adversarial and the architecture review.
- **Partially supersedes** ADR-0428 (§3:2, for the memory store alone, in the addition alone), in
  the scope §5 gives. It writes no other header record (§7).

## Context

ADR-0417 §9 keeps every built field a record no longer stores as a read-only value derived from
its stamps until the last lane (§9:2), and leaves the hub undeployed meanwhile (§9:5). Its notes
give the derivations: a **home** is "the owner's domain where the owner holds a stamp, and the
shared things otherwise"; a **placement** is the reach `privacy_of` names, with setter `DERIVED`
where narrower than anyone and no setter otherwise; **mark, floor, labels, shown** are "each as a
placement's reach is". The conversion back says "The home is not converted", and lists among the
values that do not come back "a placement's setter `OWNER_ACT` or `PROPOSED` and its instant". Its
§14 item 3 names the format step "with no change in what the hub does"; that item is unmarked and
binds nothing (ADR-0089 §3).

The format step's tenth holder moved the memory store to those shapes and stopped on three places
where the derivations meet built code (#4021, the handoff comment):

- **The home.** `work_home` (`orchestration/work_facts.py`) gives a work's writes the home of whom
  the work is for, and an unidentified sender's work the owner's, as ADR-0383 §4:1 and §4:4 were
  built. The memory store refuses a write that changes a stored record's home and a record naming
  a record of another home (`refuse_home_change` and `refuse_crossing_names`,
  `memory/_home_guard.py`), as §4:6 and §4:7 were built. ADR-0383 §4:1 to §4:7 are already
  superseded whole by ADR-0414 (its §19 row: "Retired with the home; a record carries stamps"), so
  the built code is what stands for the length of the build. A derived home is read from stamps, and
  an episode is written again as its work goes on, its score only gaining stamps, so its derived
  home can move.
- **The floor.** `labels_floor` (`core/types.py`) gives `None` where no input records a label, and
  the cut takes no cut for a work with no floor (`keeping`, `orchestration/cut.py`). A score always
  derives a reach, so derived labels cannot say "no label".
- **`unguard`.** `AssistantEngine.unguard` (ADR-0217 §7, kept by ADR-0414 §17:2) decides by the
  stored setter (`_place_once`, `orchestration/engine.py`): `DERIVED` is left, reach anyone set by
  `OWNER_ACT` is left, and anything else is written to anyone by `OWNER_ACT`, folding the owner's
  say into the record (ADR-0395 §3:5). No setter but `DERIVED` comes back from a score.

The coordinator also found a fourth: the rows lane (ADR-0418's R, #4026) merged ahead of the
format step and moved the memory store's label from 33 to 34 with an empty upgrade and its ADR-0326
§4:2 test (ADR-0418 §10:2). ADR-0428 §3:2 defines a store's older steps by "the label the format
step's base writes", and the format step's lane was cut, and wrote its base files, at a commit
whose memory store writes 33; ADR-0428 §4:1 then drops a file at any earlier label "without
running an earlier step". Read on that base, the step to 34 is no older step and nothing would
ever run it.

**Words** are ADR-0417's and ADR-0428's: the format step, the last lane, the build, a derived
value, older steps. A bare section reference, such as §2:3, is to this decision.

## Decision

We will hold, for the length of the build, that a record's derived home follows its score and an
episode's may move once toward the owner's domain, that every work has a floor its score derives,
that `unguard` reads only what a score can hold and so widens nothing, and that the memory store's
format step goes from 34 to 35 with the rows lane's step leaving among its older steps.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** Each ruling of §2 to §4 holds from the format step until the last lane (ADR-0417
> §9:1, §9:6), binds the memory store's move in the format step and every lane of the build that
> reads a derived home, floor or placement, and decides nothing about the finished design.

### 2. A derived home follows its score

> **Normative.** A record a work writes takes the home ADR-0417 §9 derives from its score, the
> owner's domain where the owner holds a stamp and the shared things otherwise, whoever the work is
> for, an unidentified sender's work included, in place of the home `work_home` gives as built.

> **Normative.** No stamp is added to a score to carry a home.

> **Normative.** Where a later write of an episode gives a score that holds the owner's stamp and
> the stored episode's score did not, the memory store accepts that write, and the episode's
> derived home moves from the shared things to the owner's domain; no other write moves a derived
> home.

> **Normative.** Every other refusal the memory store makes as built stands, each read on derived
> homes: a write that would move any record but an episode, or an episode toward the shared things;
> a record naming a record of another home; a write outside the writer's sight.

> **Normative.** An owner's act that works on a conversation's or a work's episodes reaches each of
> them in every home the owner's sight sees, so `forget_conversation` forgets each episode on the
> conversation's place, whichever home it derives.

§2:3 is the one move a home makes. An episode is the one record hub code writes again as its work
goes on (ADR-0414 §5:6), and its score only gains stamps (ADR-0417 §4:5), so the move runs one way
and follows who has spoken in the work; nothing a model or a person does chooses it. A record
written earlier that names a moved episode, for a reader whose sight does not see the episode,
answers as ADR-0383 §8:2 has a name of a record its reader does not see, and ADR-0383 §8:3's
guarantee is read as ADR-0414's §19 row has it, "by leaving out a name of a record the reader does
not see"; §2 decides nothing about either. §2:5 rests on the owner's sight from none, which sees
the owner's domain and the shared things (`Sight.of_owners_act`, `SightBound.homes_seen`, ADR-0383
§6:2 as built). As built, `forget_conversation` reads through the owner's sight from the owner's
domain alone; §2:5 has it read from none, so it keeps forgetting every episode the build forgot on
that place, which are now of either home.

**What changes, as a case.** A stranger writes on the owner's connection: as built the work's
episode is the owner's (ADR-0383 §4:4); during the build it is the shared things until the work is
shown something the owner said, and then the owner's. The owner sees it either way. A work no
person sent, of a kind with no row, has a no-one bound and sees the shared things, so it may be
shown such an episode; and one place's episode whose work the build held for no one is forgotten
with the conversation where the build kept it.

**Why it is safe for the build.** `main` is not deployed in it (ADR-0417 §9:5), and with the owner
the one person admitted no person sees a record the build kept from them: the owner's sight sees
both homes, and anyone's bound and a group's see by no home (ADR-0383 §6:2 as built). What any
work sends is checked on the record's derived reach and its work's mark, which §2 does not touch.

### 3. A derived floor is always a reach

> **Normative.** Every work has a floor, the meet of its inputs' labels as ADR-0417 §9 derives
> them, each a reach and anyone where its viewers are anyone, so a work none of whose inputs
> records a label takes its cut at the reach its score derives.

> **Normative.** No value saying "no label" is stored beside a score (ADR-0417 §9:1).

ADR-0370 §3:1 already gives "Every work has a floor"; the built `None` is what `labels_floor` gives
an input built without labels, and `RecordedChannelTrigger` records that every trigger admission
writes carries them, empty only "on a trigger built without them, as a test's". So in the running
code no work lacks a floor, and a work at anyone keeps a floor of anyone, never none.

**What changes, as a case.** A work built with no labelled input, as a test builds one, took no
cut and was put in front of whatever its sight sees; during the build it is cut at its derived
reach, anyone where its viewers are anyone. **Why it is safe:** the cut is then narrower than the
build's and never wider, and `main` is not deployed (ADR-0417 §9:5).

### 4. `unguard` lifts nothing while no setter is stored

> **Normative.** `AssistantEngine.unguard` decides by its built rules over the derived placement:
> on a record narrower than anyone, read as `DERIVED`, it writes nothing; on a record at anyone, the
> act would change neither the reach nor a setter a score can hold, so it writes nothing, folds no
> say into the record, and answers the standing placement, each call the same.

So for the length of the build no record is widened by `unguard`, and a record a model narrowed
(ADR-0414 §5:4) is no longer told from one narrowed by what it was made from. With nothing written,
ADR-0395 §3:5's fold has no write to ride on. ADR-0420 §11 does not speak to `unguard`: its widening
tool names a transcript message, a story note and a task's instruction, never a memory (§11:2).

No merged clause has `unguard` widen a record a model narrowed during the build. ADR-0217 §3:14
lets an act widen a placement set `PROPOSED`, and after the format step no record holds one: the
step drops every memory record (ADR-0417 §8:3), and no writer sets it, `keep_private` having
retired (ADR-0414 §5:7). ADR-0390 §4:3 lets a person's act widen a narrowing written `DERIVED`, and
its §8:1 row gives `unguard` that disposition; the built `unguard` never took it, refusing a
`DERIVED` placement (ADR-0217 §3:13), and ADR-0414 §17:2 keeps it as built; §4:1 changes neither.
ADR-0414 §2:7 has a stored stamp's viewers change only by widening (its §10).

**What changes, as a case.** The owner runs `unguard` on a memory at anyone: as built it records
reach anyone as the owner's act and folds the owner's say in; during the build it writes nothing
and answers the same each time. **Why it is safe:** it widens nothing, it lets no call run that
the build would ask about or refuse, and `main` is not deployed.

### 5. The rows lane's memory step leaves with the older steps

> **Normative.** The memory store's format step moves its label from 34 to 35, and a file at 33 or
> at 34 is a file at an earlier label that the step drops whole (ADR-0428 §4:1).

> **Normative.** The memory store's older steps (ADR-0428 §3:2) also take in the step that moved
> its label from 33 to 34 (`SqliteMemoryStore._upgrade_to_bar`), the code only that step calls, and
> its test (`tests/memory/test_memory_upgrade_bar.py`), and they leave with the rest in one change
> (ADR-0428 §3:3).

> **Normative.** `CheckOutcome.bar` admitting `confirmed`, the widening that step carried
> (ADR-0418 §10:2), stays.

ADR-0417 §8:2 already gives 35: the next value above the one the step's base holds, read on the
base the format step merges onto, which holds the rows lane's 34, the one base at which the label
is free. ADR-0428 §2:3 already lets every upgrade the memory store carried before the format step
leave the tree, as the owner ruled under ADR-0326 §4:6; §5:2 adds the step to §3:2's definition so
that §2:3 and §3:2 read alike for this store. ADR-0418 §10:2's test was shipped in its own lane's change, as ADR-0326
§4:2 asks, and ADR-0428 §5:3 lets an older step's tests leave with it. Its fixture,
`memory-before-adr-0418.db`, holds a file at 33 and stays among ADR-0428 §4:2's inputs; the tree
keeps no file at 34, and one it keeps later is opened by §4:2 as any earlier label is.

### 6. The cases the tenth holder's stop names

| Case | As built | During the build | By |
| --- | --- | --- | --- |
| A work whose inputs record no label | No floor, no cut | Cut at its derived reach | §3:1 |
| An input labelled anyone | Floor anyone | Floor anyone, a derived label never empty | §3:1, §3:2 |
| An episode whose first write's voice is a forward's or a stranger's, and a later one's the owner's | The home of whom the work is for, throughout | Moves from the shared things to the owner's, and the store accepts it | §2:3 |
| A work for no one whose episode records the owner speaking | The shared things throughout | Moves to the owner's domain, and the store accepts it | §2:3 |
| The owner's `unguard` on a memory of the shared things | Writes anyone by the owner's act, folding the owner's say in | Writes nothing, so no derived home moves | §4:1, §2:4 |
| `unguard` on a narrowed record, and a second `unguard` | Lifts a `PROPOSED` or `OWNER_ACT` narrowing; a second writes nothing | Writes nothing either time | §4:1 |
| Forgetting a conversation holding an unidentified device's episode | Forgotten, the episode being the owner's | Forgotten, the episode deriving the shared things | §2:5 |
| The memory store's step to 34 | Runs on a file at 33 | Leaves with the older steps; a file at 33 or 34 is dropped | §5:1, §5:2 |

### 7. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacement on ADR-0428's status line and in a
> dated header note on it, atomically with this ADR under ADR-0070 and ADR-0082, preserving its
> ratified body; the replacement takes effect on this ADR's ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0428 §3:2 | Superseded for the memory store, in the addition alone: its older steps also take in the step to 34 | §5:2 |
| ADR-0428 §3:3, §4:1, §4:2, §5:3 | Applied: the step leaves in one change; 33 and 34 dropped; fixtures opened; its test may leave | §5 |
| ADR-0417 §8:2 | As written, on the base the step merges onto: 34 to 35 | §5:1 |
| ADR-0417 §9 and its notes | Applied: home, floor and placement as derived | §2, §3, §4 |
| ADR-0383 §4:1 to §4:7 | Already superseded whole by ADR-0414; §2 rules the built code that stands | §2 |
| ADR-0383 §6:2, §8:2, §8:3 | Read as built and as ADR-0414's §19 row has them | §2 |
| ADR-0422 §9:14, as ADR-0426 §4:10 reads it | `forget_conversation` stays the act that forgets a conversation's episodes, on derived homes | §2:5 |
| ADR-0370 §3:1 | Every work has a floor | §3 |
| ADR-0217 §3:13, §3:14, §7; ADR-0390 §4:3, §8:1; ADR-0414 §2:7, §17:2 | `unguard` as built, over derived values | §4 |
| ADR-0418 §10:2; ADR-0326 §4:2 | Met by the rows lane, then retired with the step | §5 |

ADR-0428 §3:2 takes the record because a reader holding it alone, on the base the format step's
lane was cut at, would keep the step to 34 and never run it; §5:2 makes it an older step on either
base. Every other row is a reading or an application, and no sentence of those decisions becomes
false (ADR-0082 §1): ADR-0383 §4's clauses are already superseded; ADR-0417's §14 item 3 and the
scope line of its header are unmarked; ADR-0418 §10:2 asks the test of the lane that made the
change, which shipped it; and ADR-0422 §9:14 keeps `forget_conversation` the built act, which §2:5
keeps reaching the episodes it reached.

### 8. What this decision leaves to others

- **The finished design**: holders in place of a home, a sight that reads stamps, and what a work
  is shown (ADR-0414, ADR-0420).
- **What `unguard` becomes over stamps**, which no merged clause says (§4); it is left to the
  decision that gives a memory a widening, and the last lane, which retires `Placement`, cannot
  leave it as built.
- **The story store and the plan store**, which stand as their lanes in the format step built
  them; §2 binds them only where they read a derived home.
- **The older steps' removal for any store but memory**, which ADR-0428 §5:3 and §7:1 leave as they
  are.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 9. Whose each point is

The coordinator's rulings, 2026-12-07: §2:1 to §2:5 (the derived home, no stamp to carry a home,
the episode's one move, the refusals that stand, and an owner's act over every home its sight
sees); §3:1 and §3:2 (every work has a floor; no "no label" stored); §4:1 (`unguard` over derived
values); §5:1 to §5:3 (the memory store's step from 34 to 35, the rows lane's step among the older
steps, and the type's widening kept).

**This decision's own, not a ruling:** every wording; the readings of §2's, §4's and §5's notes;
§6's table; the record on ADR-0428 and the absence of any other (§7).

## Consequences

- The format step's memory move can be finished against merged text: an episode's home may move
  once toward the owner, every work has a floor, `unguard` writes nothing, and the store's step to
  34 leaves with the older steps.
- During the build, a work of a kind with no row may be shown an episode that was the owner's as
  built, a work with no labelled input is cut, and the owner's `unguard` is a no-op. None reaches a
  person's hub (ADR-0417 §9:5).
- Harder: a lane reading a derived home has to allow the one move §2:3 permits, and the memory
  store keeps one refusal fewer for episodes than as built.
- **Revisit** if the build is deployed before its last lane, if a second person is admitted
  (ADR-0417 §9's derivations stop holding), or when a decision gives a memory a widening.

## Alternatives considered

- **Fix an episode's home at its first write**, scoring each later write with the stamps that
  derived it. It keeps the home still, but adds stamps to carry a home, and does not settle a work of
  the shared things in which the owner speaks.
- **Store "no label" beside a score.** It keeps the built no-cut case, but stores a value ADR-0417
  §9:1 does not keep, for a case only a test builds.
- **Keep a placement's setter stored for `unguard`.** ADR-0417 §9:1 stores no placement, and the
  conversion lists the setter among the values that do not come back.
- **Run the step to 34 before the format step's drop.** ADR-0428 §4:1 drops a file at an earlier
  label without running an earlier step, and the step changes no record the drop keeps.
