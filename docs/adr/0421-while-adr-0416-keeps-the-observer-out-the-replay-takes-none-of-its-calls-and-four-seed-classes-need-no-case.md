# 421. While ADR-0416 keeps the observer out, the replay takes none of its calls and four seed classes need no case, and tooling over what a hub still holds keeps its subject

- Status: Proposed
- Date: 2026-12-06
- Scope: a short decision turning two choices of the coordinator's that merged code already rests on
  (PR [#3993](https://github.com/leonapivato/ai-assistant/pull/3993)) into decisions, with the
  line between them and their return. It states its status and scope (§1), what keeps its subject
  (§2), ADR-0337 §3:7 (§3), ADR-0335 §4:1 (§4) and the return (§5); then its relationship to
  earlier decisions (§6) and whose each point is (§7).
- Authorization: the coordinator's choices of 2026-12-06, posted in PR #3993's description as
  "the coordinator's reading, not a merged clause's words" and ruled again, as supersessions, on
  this decision's first review round. They are made under the owner's delegation for this build,
  the owner's words to the coordinator that day being "do the one build, no milestone needed, can
  you ratify when the permissions is done and work overnight". The owner ruled none of the rules
  below; the owner's only words behind them are ADR-0416's own ground (ADR-0416 §12). The
  coordinator assigned 0421 and ratifies this decision under that delegation.
- **A decision only.** It changes no Protocol, type, field, prompt, prompt case, test or code, and
  builds, wipes and migrates nothing: `main` at `d6e099744` already matches it (PR #3993), which
  is why it is owed. It takes the adversarial and the architecture review, as the coordinator
  directed.
- **Partially supersedes**, each for as long as ADR-0416 stands,
  [ADR-0335](0335-a-replay-re-sends-recorded-model-calls-from-a-copy-of-the-owners-hub-through-a-candidate-prompt-and-keeps-each-new-reply-beside-the-original.md)
  (§4:1, in its limb *and of the observer's scout and commit calls* alone, under every candidate,
  the recorded instruction included) and
  [ADR-0337](0337-a-prompt-change-is-judged-on-a-regression-suite-with-repeated-samples-each-recorded-call-is-asked-what-it-had-to-guess-and-a-candidate-is-promoted-after-three-clean-days.md)
  (§3:7, for four of its classes alone), as §6 records. It reads ADR-0416 and amends none of it.

## Context

ADR-0416 removes the observer, with its prompts, its reply shapes and its tests, and every other
job its §3:1 names, each to return only under a later decision (ADR-0416 §5:1, §5:2). Its §7:3
leaves without a subject "Every merged clause that rules how a job §3:1 names runs, reads or
writes". Two merged clauses rule no such job's run; they rule tooling around it, and PR #3993 cut
both:

- ADR-0337 §3:7 has the seed cases cover seven failure classes "with at least one synthetic case
  each". Four of them, `approval_as_habit`, `compound_backed_as_worded`, `unstated_detail` and
  `narrower_write_loses_fact` in the runner's `FAILURE_CLASSES`, were guarded only by the
  observer's prompt cases, under `prompt_cases/observer_scout/`, `observer_framing/` and
  `observer_placement/`. Those went with the observer in `55fd9f33b`, and the form test's
  `SEED_CLASSES` (`tests/scripts/test_prompt_cases.py`) now holds the other three.
- ADR-0335 §4:1 has a replay take given entries "of understanding, of each planning round, of each
  digest part and of the observer's scout and commit calls". `scripts/prompt_replay.py` replays
  the first three alone (its `SOURCES`), and passes over an observer file in a copy.

PR #3993 called both cuts readings, under which neither clause had a subject, and said "A record
is owed". Neither is only a reading. ADR-0337 §3:7 asks for a case per class, not per prompt, and
another stage can still show at least one of the four classes. ADR-0335 §4:2 lets a candidate be
"the call's recorded instruction itself", which needs no declared prompt, so a recorded observer
call can still be replayed. What `main` does is therefore a choice, and this decision makes it.

The same PR's review drew the line that stays: it first removed the activation viewer's learning
overview as tooling that existed only for the observer, and restored it after its second round,
because ADR-0333 §5:4 to §5:8 rule how the viewer shows the observer files a record still holds,
and those files stay until the record's sweep removes them.

**Words.** **The package** is `ai_assistant` as the checkout or deployment in question has it,
and the prompts it **declares** are `app.composition.PROMPTS` (ADR-0334 §2). **The observer's
prompts** are `observer_scout`, `observer_framing` and `observer_placement`, which the package no
longer declares. A bare section reference, such as §3:1, is to this decision.

## Decision

We will, for as long as ADR-0416 stands, replay none of the observer's recorded calls and require
no seed case for the four classes only its cases guarded, keep every tool and view over records a
hub still holds, and leave both cuts to the decision that returns the observer.

### 1. Status and scope

> **Normative.** No lane changes code, a test, a prompt or a prompt case on this decision's
> authority: it records what `main` already holds.

### 2. What keeps its subject

> **Normative.** A merged clause that requires a tool or a view over records a hub still holds
> keeps its subject while ADR-0416 stands, the records a job ADR-0416 §3:1 names wrote before it
> was removed included.

The worked example is ADR-0333 §5:4 to §5:8, the viewer's learning overview over the observer
files a record holds: it keeps its subject, and it stayed in PR #3993. §2:1 is why §4:1 below is a
supersession: a replay over the observer's recorded calls is a tool over records a hub still holds,
and it does not lose its subject; this decision chooses not to keep it.

The reason for both supersessions is the same, and it is no general reading of ADR-0416 §7:3: a
case is checked against, and rendered from, a prompt the package declares (ADR-0337 §3:8, §4:2),
and a candidate template is checked and rendered against what "the package it runs from declares"
and "supplies" (ADR-0335 §4:3, §4:4), and the package no longer declares any of the observer's
prompts. A prompt the package still declares gives no such reason, such as the story tidy-up's,
which planning's tidy-up call still sends (ADR-0416 §4:5).

### 3. ADR-0337 §3:7's four classes

> **Normative.** For as long as ADR-0416 stands, ADR-0337 §3:7 does not require a synthetic case
> for four of its classes: "an approval learned as the user's habit" (`approval_as_habit`), "a
> compound claim backed as worded by a part stating only one clause"
> (`compound_backed_as_worded`), "a detail the parts do not state" (`unstated_detail`) and "a fact
> lost from current memory by a narrower write" (`narrower_write_loses_fact`).

> **Normative.** ADR-0337 §3:7 binds for its other three classes, "a greeting answered with a
> recap", "a prompt label in a claim or a note" and the class of "waits for your yes" with no
> question asked, each of which keeps at least one synthetic case.

The ground is what the tree shows: the four classes' only seed cases were the observer's, and they
went with it, since ADR-0337 §3:8's test checks every case's prompt against what the package
declares. This decision does not hold that no other stage can show these classes. One can: the
architecture review's example is a detail the parts do not state in a digest, whose instruction
states "that each item rests on one record and names it" (ADR-0308 §4:8). Covering such a class
with a case of another stage's is follow-up work, recorded on issue
[#3999](https://github.com/leonapivato/ai-assistant/issues/3999), and no duty of this decision.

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

> **Normative.** For as long as ADR-0416 stands, a replay takes no given entry of the observer's
> scout and commit calls, under any candidate, the call's recorded instruction included.

No observer prompt is declared, so no candidate template exists for those calls to judge (ADR-0335
§4:3, §4:4), and the tool is one "for judging a prompt change on inputs the hub has already seen"
(ADR-0335's scope). A replay of a recorded observer call under its own recorded instruction
(ADR-0335 §4:2) would still be possible, sent as a plain completion where its entry carries no
`reply_shape` (ADR-0354 §8:7). This decision chooses not to keep that one use while the observer is
out. The limbs for understanding, planning rounds and digest parts stand.

> **Normative.** The observer's recorded calls, and every observer file a record holds, stay in the
> record until its sweep removes them, readable in the viewer as ADR-0333 §5:4 to §5:8 have them
> (§2:1).

### 5. The return

> **Normative.** The decision that returns the observer (ADR-0416 §5:2) restores the four classes'
> seed cases, the form test's assertions over them and ADR-0335 §4:1's observer limb, or says
> otherwise of each.

> **Normative.** Until that decision merges, no lane restores the four classes' seed cases, the
> form test's assertions over them or the replay's observer limb.

Issue #3999 holds how: the cases are restored from the parent of the commit that removed them,
`SEED_CLASSES` regains the four, and the assertion becomes `declared & SEED_CLASSES ==
SAFETY_CLASSES` again. On `main` that commit is `55fd9f33b`, so the cases are at `55fd9f33b^`; the
`d8379d733` #3999 first named is the same change on PR #3993's branch before it was rebased.

### 6. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0335 and
> ADR-0337 and in a dated header record on each, atomically with this ADR under ADR-0070 and
> ADR-0082, preserving their ratified bodies; the replacements take effect on this ADR's
> ratification.

Replaced, for as long as ADR-0416 stands:

| Clause | Becomes | By |
| --- | --- | --- |
| ADR-0335 §4:1, its limb *and of the observer's scout and commit calls* | No observer call is replayed, under any candidate, the recorded instruction included | §4:1 |
| ADR-0337 §3:7, for `approval_as_habit`, `compound_backed_as_worded`, `unstated_detail` and `narrower_write_loses_fact` | No synthetic case is required for them | §3:1 |

Read through and standing:

| Clause | How it stands |
| --- | --- |
| ADR-0416 §7:3, §5:2 | Read, not amended. §7:3 is not read as reaching either clause above; §5:2's later decision is the one §5:1 binds |
| ADR-0335 §4:1's other limbs, §4:2 to §4:4 | Stand: understanding, planning rounds and digest parts are replayed under any candidate |
| ADR-0337 §3:7 for its other three classes; §3:8, §5:1, §5:2, §5:5 | Stand: every remaining case is checked, and a case guarding a safety-relevant property declares at least three samples |
| ADR-0333 §5:4 to §5:8 | Keep their subject and stand: §2:1's worked example |
| ADR-0335 §4:11; §7; §8:4; §3:3 and §3:4 in their rerun limbs | Not ruled here. §4:11 binds a replayed observer call, of which there is none under §4:1; §7:1 permits a rerun ("may") and requires none, and §3:3, §3:4, §7:2 to §7:4 and §8:4 bind a rerun only where one is made |

### 7. Whose each point is

| Point | Whose |
| --- | --- |
| What keeps its subject (§2:1) | The coordinator's, of 2026-12-06; its worked example is the coordinator's ruling on ADR-0333 §5 in PR #3993's second review round |
| ADR-0337 §3:7 (§3:1, §3:2) | The coordinator's, of 2026-12-06: made for three classes before PR #3993 was built, for `approval_as_habit` after that PR's lane found it guarded only by observer cases too, and ruled a supersession on this decision's first review round |
| ADR-0335 §4:1 (§4:1, §4:2) | The coordinator's, of 2026-12-06 (PR #3993), ruled a supersession on this decision's first review round |
| The return (§5:1, §5:2) | The coordinator's |

None of it is the owner's ruling. **This decision's own:** §1:1; the reasons given beside each
clause; the commit `main` restores from (§5); §6's row on ADR-0335 §4:11, §7 and §8:4; the words;
the consequences; and every wording.

## Consequences

- Two safety-relevant classes have no regression case until the observer returns:
  `approval_as_habit` and `narrower_write_loses_fact`, each guarding a property ADR-0337 §5:1 makes
  safety-relevant. The form test now holds only `yes_without_question`, of the three safety
  classes, to a seed case.
- Two classes that are not safety-relevant, `compound_backed_as_worded` and `unstated_detail`, have
  no regression case either, though another stage can still show at least one of them: a digest
  can state a detail its records do not. A case of another stage's for it is follow-up work on
  #3999.
- Nothing checks a candidate observer prompt, because there is none: no suite case renders one and
  no replay sends one.
- One use of the replay is given up while the observer is out: re-sending a recorded observer call
  under its own recorded instruction, to see how a model answers it now.
- Nothing recorded is lost. The observer's recorded calls and files stay in the record until its
  sweep removes them, and the viewer still shows them in its learning lane and overview.

**Revisit** when the decision that returns the observer is written (§5:1).

## Alternatives considered

- **Read both clauses as without a subject while ADR-0416 stands**, as PR #3993 first did. Not
  taken: a recorded observer call can still be replayed under its recorded instruction, and §3:7
  asks for a case per class, so each cut is a choice, and a choice changing what a clause decided
  is a supersession (ADR-0070).
- **Keep replaying recorded observer calls under their recorded instruction.** Not taken: it is
  the coordinator's choice not to keep a use whose prompt is out, and keeping it would undo part of
  PR #3993.
- **Leave the cuts in PR #3993's description.** Not taken: merged code would rest on a choice no
  decision records, and the return would have only an issue to restore from.
