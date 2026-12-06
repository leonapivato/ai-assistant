# 421. A clause over a removed job's prompts has no subject while ADR-0416 stands, and one over what a hub still holds keeps it: four seed classes and the replay's observer calls wait for the observer

- Status: Proposed
- Date: 2026-12-06
- Scope: a short decision recording two readings of ADR-0416 that merged code already rests on
  (PR [#3993](https://github.com/leonapivato/ai-assistant/pull/3993)), the line they share and
  their return. It states its status and scope (§1), the dividing line (§2), ADR-0337 §3:7 (§3),
  ADR-0335 §4:1 (§4) and the return (§5); then its relationship to earlier decisions (§6) and
  whose each point is (§7).
- Authorization: the coordinator's readings of 2026-12-06, posted in PR #3993's description as
  "the coordinator's reading, not a merged clause's words", and made under the owner's delegation
  for this build, the owner's words to the coordinator that day being "do the one build, no
  milestone needed, can you ratify when the permissions is done and work overnight". The owner
  ruled none of the rules below; the owner's only words behind them are ADR-0416's own ground
  (ADR-0416 §12). The coordinator assigned 0421 and ratifies this decision under that delegation.
- **A decision only.** It changes no Protocol, type, field, prompt, prompt case, test or code, and
  builds, wipes and migrates nothing: `main` at `d6e099744` already matches it (PR #3993), which
  is why it is owed. It takes the adversarial and the architecture review, as the coordinator
  directed.
- **Supersedes nothing.** It reads ADR-0416 §7:3 and amends none of it, and writes a dated header
  note on ADR-0337 and on ADR-0335 (§6:1).

## Context

ADR-0416 removes the observer, with its prompts, its reply shapes and its tests, and every other
job its §3:1 names, each to return only under a later decision (ADR-0416 §5:1, §5:2). Its §7:3
leaves without a subject "Every merged clause that rules how a job §3:1 names runs, reads or
writes". Two merged clauses rule no such job's run; they rule tooling over its prompts:

- ADR-0337 §3:7 has the seed cases cover seven failure classes "with at least one synthetic case
  each". Four of them, `approval_as_habit`, `compound_backed_as_worded`, `unstated_detail` and
  `narrower_write_loses_fact` in the runner's `FAILURE_CLASSES`, were guarded only by the
  observer's prompt cases, under `prompt_cases/observer_scout/`, `observer_framing/` and
  `observer_placement/`. Those went with the observer in `55fd9f33b`, and the form test's
  `SEED_CLASSES` (`tests/scripts/test_prompt_cases.py`) now holds the other three.
- ADR-0335 §4:1 has a replay take given entries "of understanding, of each planning round, of each
  digest part and of the observer's scout and commit calls". `scripts/prompt_replay.py` replays
  the first three alone (its `SOURCES`), and passes over an observer file in a copy.

PR #3993 made both cuts on the coordinator's readings, and said "A record is owed". This is that
record. The same PR's review drew the line between them: it first removed the activation viewer's
learning overview as tooling that existed only for the observer, and restored it after its second
round, because ADR-0333 §5:4 to §5:8 rule how the viewer shows the observer files a record still
holds, and those files stay until the record's sweep removes them.

**Words.** **The package** is `ai_assistant` as the checkout or deployment in question has it,
and the prompts it **declares** are `app.composition.PROMPTS` (ADR-0334 §2). **The observer's
prompts** are `observer_scout`, `observer_framing` and `observer_placement`, which the package no
longer declares. A bare section reference, such as §3:1, is to this decision.

## Decision

We will read a merged clause that requires tooling over the prompts of a job ADR-0416 removes as
having no subject while ADR-0416 stands, and one over records a hub still holds as keeping its
subject; and so record that ADR-0337 §3:7, for four classes, and ADR-0335 §4:1's observer limb have
no subject until the decision that returns the observer.

### 1. Status and scope

> **Normative.** No lane changes code, a test, a prompt or a prompt case on this decision's
> authority: it records what `main` already holds.

### 2. The dividing line

> **Normative.** A merged clause that requires a tool, a test or a case over the prompts of a job
> ADR-0416 §3:1 names has no subject while ADR-0416 stands, for each such prompt the package no
> longer declares.

> **Normative.** A merged clause that requires a tool or a view over records a hub still holds
> keeps its subject while ADR-0416 stands, the records a job ADR-0416 §3:1 names wrote before it
> was removed included.

§2:1 reads ADR-0416 §7:3 and amends none of it. A case is checked against, and rendered from, a
prompt the package declares (ADR-0337 §3:8, §4:2), and a replay's candidate is checked and rendered
against what "the package it runs from declares" and "supplies" (ADR-0335 §4:3, §4:4); so a clause
requiring either for a prompt the package no longer declares asks for what cannot be made, as a
clause ruling how a removed job runs asks for what does not run.

The worked example of §2:2 is ADR-0333 §5:4 to §5:8, the viewer's learning overview over the
observer files a record holds: it keeps its subject, and it stayed in PR #3993. A clause over a
prompt the package still declares keeps its subject under §2:1 as well, such as one over the story
tidy-up's prompt, which planning's tidy-up call still sends (ADR-0416 §4:5).

### 3. ADR-0337 §3:7's four classes

> **Normative.** ADR-0337 §3:7's requirement of at least one synthetic case each has no subject,
> while ADR-0416 stands, for four of its classes, those whose only seed cases were the observer's:
> "an approval learned as the user's habit" (`approval_as_habit`), "a compound claim backed as
> worded by a part stating only one clause" (`compound_backed_as_worded`), "a detail the parts do
> not state" (`unstated_detail`) and "a fact lost from current memory by a narrower write"
> (`narrower_write_loses_fact`).

> **Normative.** ADR-0337 §3:7 binds for its other three classes, "a greeting answered with a
> recap", "a prompt label in a claim or a note" and the class of "waits for your yes" with no
> question asked, each of which keeps at least one synthetic case.

Two of the four guard properties ADR-0337 §5:1 makes safety-relevant: `approval_as_habit`, "an
approval the system's policy asked for not learned as the user's habit", and
`narrower_write_loses_fact`, "no fact lost from current memory by a write"; the runner's
`FAILURE_CLASSES` marks both `safety=True`. The form test's safety assertion was narrowed with
them. It read `declared & SEED_CLASSES == SAFETY_CLASSES`, which held every safety class to a seed
case; it reads `declared & SEED_CLASSES == SAFETY_CLASSES & SEED_CLASSES`, which holds
`yes_without_question` alone to one. ADR-0337 §5:1, §5:2 and §5:5 stand: every case that guards a
safety-relevant property still declares at least three samples, and the runner still declares all
four classes.

### 4. ADR-0335 §4:1's observer limb

> **Normative.** ADR-0335 §4:1's limb "and of the observer's scout and commit calls" has no subject
> while ADR-0416 stands.

ADR-0335 §4:3 has the tool check a candidate "against the flags and values the package it runs from
declares", and §4:4 render it "with the values the package it runs from supplies"; the package
declares no observer prompt, so no candidate for those calls can be checked or rendered. The limbs
for understanding, planning rounds and digest parts stand.

> **Normative.** The observer's recorded calls, and every observer file a record holds, stay in the
> record until its sweep removes them, readable in the viewer as ADR-0333 §5 has them (§2:2).

### 5. The return

> **Normative.** The decision that returns the observer (ADR-0416 §5:2) restores the four classes'
> seed cases, the form test's assertions over them and ADR-0335 §4:1's observer limb, or says
> otherwise of each.

> **Normative.** Until that decision merges, no lane restores the four classes' seed cases, the
> form test's assertions over them or the replay's observer limb.

Issue [#3999](https://github.com/leonapivato/ai-assistant/issues/3999) holds how: the cases are
restored from the parent of the commit that removed them, `SEED_CLASSES` regains the four, and the
assertion becomes `declared & SEED_CLASSES == SAFETY_CLASSES` again. #3999 names that commit as
`d8379d733`, on PR #3993's branch before it was rebased; on `main` it is `55fd9f33b`, so the cases
are at `55fd9f33b^`.

### 6. Relationship to earlier decisions

> **Normative.** This numbered draft records itself in a dated header note on ADR-0337 and on
> ADR-0335, atomically with this ADR under ADR-0070 and ADR-0082, preserving their status lines and
> ratified bodies; each note takes effect on this ADR's ratification.

| Clause | How it stands | By |
| --- | --- | --- |
| ADR-0416 §7:3 | Read, not amended: it is read as reaching a clause that requires tooling over a removed job's prompts | §2:1 |
| ADR-0416 §5:2 | Read: the decision that returns the observer is the one it names | §5 |
| ADR-0337 §3:7 | No subject, while ADR-0416 stands, for four classes; binds for the other three. Header note | §3:1, §3:2 |
| ADR-0337 §3:8, §5:1, §5:2, §5:5 | Stand: every remaining case is checked, and a case guarding a safety-relevant property declares at least three samples | — |
| ADR-0335 §4:1 | Its observer limb has no subject while ADR-0416 stands; its other limbs stand. Header note | §4:1 |
| ADR-0335 §4:3, §4:4 | Stand, and are why §4:1's limb has no subject | §4:1 |
| ADR-0335 §4:11; §7; §8:4; §3:3 and §3:4 in their rerun limbs | Not ruled here. §4:11 binds a replayed observer call, of which there is none; §7:1 permits a rerun ("may") and requires none, and §3:3, §3:4, §7:2 to §7:4 and §8:4 bind a rerun only where one is made | — |
| ADR-0333 §5:4 to §5:8 | Keep their subject and stand: the worked example of §2:2 | §2:2 |

### 7. Whose each point is

| Point | Whose |
| --- | --- |
| The dividing line (§2:1, §2:2) | The coordinator's reading of ADR-0416 §7:3 of 2026-12-06, stated generally; its worked example is the coordinator's ruling on ADR-0333 §5 in PR #3993's second review round |
| ADR-0337 §3:7 (§3:1, §3:2) | The coordinator's reading of 2026-12-06: ruled for three classes before PR #3993 was built, and for `approval_as_habit` after that PR's lane found it guarded only by observer cases too and applied the same reading (PR #3993, #3999) |
| ADR-0335 §4:1 (§4:1, §4:2) | The coordinator's reading of 2026-12-06 (PR #3993) |
| The return (§5:1, §5:2) | The coordinator's |

None of it is the owner's ruling. **This decision's own:** §1:1; §2:1's condition "for each such
prompt the package no longer declares"; the reasons given beside each clause; the commit `main`
restores from (§5); §6's row on ADR-0335 §4:11, §7 and §8:4; the words; the consequences; and every
wording.

## Consequences

- Two safety classes have no regression case until the observer returns: `approval_as_habit` and
  `narrower_write_loses_fact`, each guarding a property ADR-0337 §5:1 makes safety-relevant. The
  form test now holds only `yes_without_question`, of the three safety classes, to a seed case.
- Two classes that are not safety-relevant, `compound_backed_as_worded` and `unstated_detail`, have
  no regression case either.
- Nothing checks a candidate observer prompt, because there is none: no suite case renders one and
  no replay sends one.
- Nothing recorded is lost. The observer's recorded calls and files stay in the record until its
  sweep removes them, and the viewer still shows them in its learning lane and overview.

**Revisit** when the decision that returns the observer is written (§5:1).

## Alternatives considered

- **Partially supersede ADR-0337 §3:7 and ADR-0335 §4:1.** Not taken: what each decided does not
  change. Each loses its subject only while ADR-0416 stands and has it back when the observer
  returns, which is the form ADR-0416 §7:3 gives the clauses it leaves without one.
- **Leave the readings in PR #3993's description.** Not taken: merged code would rest on a reading
  no decision records, and the return would have only an issue to restore from.
