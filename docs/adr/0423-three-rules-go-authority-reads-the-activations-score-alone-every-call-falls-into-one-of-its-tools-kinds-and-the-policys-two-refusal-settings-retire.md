# 423. Three rules go: authority reads the activation's score alone, every call falls into one of its tool's kinds, and the policy's two refusal settings retire

- Status: Partially superseded by ADR-0441 (§2:1, in *a call is checked for authority on the activation's score*, for the length of the build: the activation's score taken together with live stamps of each sender as taken in and of a relay mark, stored nowhere; its *no stored record's score beside it* stands)
- Date: 2026-12-06
- Scope: an amending decision. On 2026-12-06 the owner read where ADR-0415 to ADR-0419 differ
  from what they meant and removed three merged rules. It records the three removals (§2 to §4),
  every merged clause each takes out or re-reads (§5), what the lanes R and Q of ADR-0418 then
  build (§6), what it leaves (§7) and whose each point is (§8).
- Authorization: the owner's three answers of 2026-12-06 (UTC), quoted verbatim in §8 from the
  review session's record of the intent check of ADR-0415 to ADR-0419; the work is the one build
  the owner directed on 2026-12-06, under no milestone ("do the one build, no milestone needed").
  The coordinator assigned 0423. **Every rule below that is not one of those three answers is the
  coordinator's or this decision's own** (§8).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, setting or
  code. It decides that a `core` constant is renamed (§3:7), what `ToolDefinition.kinds` holds
  (§3:1), what `check_authority` is given (§2:1) and that two `Settings` fields go (§4:1), so it
  takes the adversarial and the architecture review. Its lanes are ADR-0418's R and Q (§6).
- **Partially supersedes** ADR-0036 (§1's two `DENY` rows, `risk >= deny_at_risk` and
  `reversibility >= deny_at_reversibility`, and those two thresholds among its four), ADR-0415 (§3:4; §5:11's *a catch-all save as §5:13 gives*; §5:13; its
  starting-rows table's row for `send_text`'s catch-all; the *a catch-all among them* of §11's
  row on ADR-0380 §4:1 and §4:2 and of §12), ADR-0418 (§2:2; §4:1's *`CATCH_ALL_KIND` among
  them*; §4:5's *and into `CATCH_ALL_KIND` where it cannot be sorted*; §4:8's last limb; the
  `any` entries with no rows in §3's table for `send_text`, `remember_fact` and `spawn_task`;
  §6:19's *and its `deny_at_risk` and `deny_at_reversibility` rules stay as built*, with §6's
  table row on them; §6:22) and ADR-0420 (§3:6's *and a target it cannot read ... stand as they
  are*), each in the scope §5 gives. It amends nothing else.
- Partially superseded: 2026-12-08 by [ADR-0441](0441-for-the-length-of-the-build-the-checks-swap-is-cut-in-three-and-reads-what-adr-0418s-check-leaves-open.md) — §2:1, in *a call is checked for authority on the activation's score*, for the length of the build alone: lane Q's caller hands `check_authority` the activation's score taken together with live stamps it stores nowhere, one for each sender as read when its input was taken in and one of Unknown where a relay mark stands (ADR-0441 §4). §2:1's *`check_authority` is given no stored record's score beside it* stands, a live stamp being no stored record's score, and every other clause stands. This replacement takes effect on ratification of ADR-0441. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.

## Context

ADR-0415 made a permission a row in a kind's table and gave every tool a catch-all kind for a
call its code cannot sort (ADR-0415 §3:4, §5:13). ADR-0418 fixed the shapes: the constant
`CATCH_ALL_KIND`, the sorting into it (ADR-0418 §2:2, §4:1, §4:5, §4:8), a call that names a
stored record checked on that record's score beside the activation's (§6:22), and the default
policy's two refusal settings kept as built, with a question to the owner on them (§6:19, §16).

On 2026-12-06 the review session put the differences between these texts and the owner's intent
to the owner one at a time, each with its reading beside it. The owner removed three rules (§8).
None of the three is built: the table store is merged and not wired (PR #4018), and §6:22 and the
sorting wait on lanes Q and R. The two settings are built and ship unset.

A bare section reference, such as §3:2, is to this decision.

## Decision

We will drop ADR-0418 §6:22, so that a call is checked for authority on the activation's score
alone; remove the catch-all kind, so that every call falls into one of its tool's kinds and a
call the tool's code cannot sort comes back as a broken call; retire the policy's two refusal
settings; and have lanes R and Q build without the three.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision builds, wipes, migrates and re-labels nothing, and changes nothing a
> running hub reads, allows, asks, sends or writes before its lanes (§6) land and are deployed.

### 2. Authority reads the activation's score alone

> **Normative.** ADR-0418 §6:22 goes: a call is checked for authority on the activation's score, as
> ADR-0418 §6:1 and §6:2 have it, and `check_authority` is given no stored record's score beside
> it.

> **Normative.** ADR-0418 §6:23 stands: the privacy check reads the scores of the stored records a
> call names as ADR-0420 §4:2 has it, which rests on its own clause and on ADR-0420 §21's ruling
> 5, not on ADR-0418 §6:22.

**The ground.** ADR-0418 §6's note gave §6:22 its reason: "a call can name a stored record the
activation was never shown, an identifier in a note or a name in a list, whose stamps are then in
no score either check reads". ADR-0307 §5 stands: "Each thing gets its label the first time
planning is shown it, from any source" and "the label holds for the whole activation" (§5:1);
"The hub maps labels to ids, so planning never handles an id" (§5:2); and "A call naming a label
planning was never shown ... is refused whole, with the reason, and runs nothing" (§5:3), built
as `_id` in `orchestration/planning.py` ("names nothing you were shown"). An identifier written
into a note names nothing in a later activation, which is the owner's point (§8). A name in a
list shown in the same activation takes a label because the list was shown, and what an
activation is shown is in its score: "an activation's score is the union of the stamps of
everything it has seen" (ADR-0414 §2:2), a list carrying "what the code read" (ADR-0414 §5:3).
So what a call can name, its activation was shown, and the record's stamps as shown are already
in the score §6:2 reads. What §6:22 added beyond that is a record that changed between being
shown and being named (Consequences).

**The vouching case.** ADR-0418 §6's note also said: "Without §6:22 a lowered vouching row could
take Unknown's voice out of a record with no confirmation request, where ADR-0415's Consequences
say taking Unknown's voice out always shows one, and ADR-0414 §11:1 lets a person vouch only for
what they may see." Both halves are closed by merged clauses without §6:22. A vouch names "one
stored record that is a CUB of its own and that the caller's activation's sight sees, by its
label" (ADR-0420 §11:2); by ADR-0307 §5:1 and §5:3 that label is one the activation was shown,
so by ADR-0414 §2:2 the record's stamps, Unknown's among them, are in the activation's score;
ADR-0418 §6:2 then checks Unknown's voice, which reads no row on vouching (ADR-0415 §5:10,
ADR-0418 §3's table), so it falls short by speaker and the call asks (ADR-0418 §6:7), whatever
the voucher's own row says. The record cannot gain Unknown's voice after it was shown: a
widening leaves "the text and the speaker ... untouched" (ADR-0414 §10:5) and a vouch leaves the
named record "as it was" (ADR-0420 §11:6). A vouch "that names a record the voucher may not see
(ADR-0414 §11:1), is not done" (ADR-0420 §11:5).

**ADR-0420's passages that cite §6:22**, each read so; none changes a rule of ADR-0420:

- §4:2's "(ADR-0418 §6:22, §6:23)" cites ADR-0418 §6:23 alone; the clause is privacy's and
  stands whole.
- §4:12's "ADR-0418 §6:22 and §4:2 so reach only a record the sight sees" reads of §4:2 alone,
  since authority reads no named record; the rest of §4:12 stands.
- §4's note: "ADR-0418 §6:22 gives it to the check, not to the score" reads that ADR-0420 §4:2
  gives a named record to the privacy check, not to the score; its "a record named and never
  shown is in no score the activation holds" reads, under §2's ground, of a record changed since
  it was shown.
- §16's row on "ADR-0418 §4:8, §6:5 to §6:9, §6:22, §6:23, §10:4, §10:5" loses §6:22.
- Its Consequence "a matter call naming a story whose score holds Unknown asks on authority even
  from a clean conversation (ADR-0418 §6:22)" no longer holds: such a call is checked on
  authority on the activation's score, which holds what it was shown of the story; on privacy it
  still takes the story's score and is never short, its audience being no one (ADR-0420 §4:2,
  ADR-0414 §6:2).

### 3. Every call falls into one of its tool's kinds

> **Normative.** No tool has a catch-all kind: a tool's kinds cover every call it accepts, its code
> sorts each call into exactly one of them (ADR-0415 §3:1), and a declaration's `kinds` names
> those kinds and no other.

> **Normative.** A call the code beside its tool's declaration cannot sort, a target it cannot read
> or an audience it cannot look up among them, is a **broken call**: it comes back not done, as a
> call its tool's own checks stop comes back (ADR-0364 §6:2), before any table is read or any
> ruling sought, and it is never run.

> **Normative.** A sorting that gives a kind its tool's declaration does not name is a broken call,
> and no table is read for it.

> **Normative.** A tool with one kind keeps it, with ordinary rows, under the name `any` (ADR-0415
> §3:3): it is a kind like any other and no catch-all.

> **Normative.** No starting table is written for a catch-all kind: the `any` entries with no rows
> for `send_text`, `remember_fact` and `spawn_task` in ADR-0418 §3's table, and the row for
> `send_text`'s catch-all in ADR-0415 §5's table, go with ADR-0415 §5:13.

> **Normative.** ADR-0415 §3:5 stands: a kind with no rows is one nobody may call.

> **Normative.** The `core` constant `CATCH_ALL_KIND` is renamed `SOLE_KIND`, the name of a one-kind
> tool's kind, its value `any` unchanged, in place of ADR-0418 §2:2.

**The broken call as built.** ADR-0364 §6:2: "A call stopped before its tool ran, by planning's
own check, by authorizing or by the repeat backstop, comes back refused. A call whose tool ran,
its own checks included, and did not do it, comes back not done (ADR-0357 §6:1)." The
authorizer runs a tool's own checks before the ruling: `AuthorizingStage._check` in
`orchestration/authorizer.py` answers an email its checks stop with a `CallVerdict` of
`Verdict.NOT_DONE` and `tool_check` set (`_email_not_done`, ADR-0364 §9:13), seeking no ruling
and recording no `PermissionDecision`; `phase_path.py` shows it to planning as
`CallOutcomeKind.NOT_DONE`, recorded with its reason in the call's entry of the episode. A broken
call takes that path, and this decision adds no outcome, member or ground for it. A label that
names nothing the activation was shown stays refused by planning's own check, as built
(`_text_place` in `orchestration/phase_path.py` for `send_text`'s place, ADR-0307 §5:3): such a
call never reaches the sorting. Nothing on `main` sorts a call today, so no call changes outcome
until lane R.

**A hole in the sorting.** §3:3 takes the broken-call path, which needs no new member, rather
than the table store's `kind_not_held`. `kind_not_held` is a refusal of the store's writing
members (ADR-0418 §3:9), never an outcome of the check; and a kind once held stays held "whatever
its rows become" (ADR-0418 §3:2), so reading the table of a kind a declaration no longer names
could read rows nobody meant for it.

**ADR-0420.** Its §3:6 says that "ADR-0418 §4:8's other limbs, an audience of anyone and a target
it cannot read, stand as they are"; the second limb goes with §3:2 here, and the rest of §3:6
stands. ADR-0420 §3:5 stands for what reaches the privacy check with an audience that cannot be
read; a `send_text` call does not reach it so, coming back broken first. Before this decision
such a call was sorted into a kind with no rows and refused (ADR-0418 §4:8, §6:7); after it, it
comes back not done. Neither runs.

**The constant.** `CATCH_ALL_KIND`, value `any`, is on `main` from PR #4018 (ADR-0418's lane T),
read by the table store's types, its conformance suite and its tests. The table store is not
wired into the composition, `CallKind` crosses no wire, and the value does not change, so no
stored row, schema label or wire value changes. The rename keeps the name from saying a rule that
no longer exists.

**ADR-0422 is not amended.** Its §3:2 and §8:3 give every hub command a catch-all kind, mirroring
ADR-0415 §5:13. The owner's answer was about a tool's kinds (§7).

### 4. The policy's two refusal settings retire

> **Normative.** The default policy's `deny_at_risk` and `deny_at_reversibility` settings, and the
> rules of `ThresholdActionPolicy` that read them, are retired, in place of ADR-0036 §1's two `DENY`
> rows and of ADR-0418 §6:19's *and its `deny_at_risk` and `deny_at_reversibility` rules stay as
> built*.

> **Normative.** A configuration that still names either setting loads as if it did not, with no
> refusal at start and nothing kept, as ADR-0416's lane did for the producer's two settings
> (PR #4013).

> **Normative.** `ActionPolicy`, its Protocol, `PermissionOutcome` and route (a), `resolve`, stay as
> ADR-0418 §6:17, §6:18 and §6's table have them.

`Settings` ignores a name it does not know (`extra="ignore"` in `core/config.py`), which is how
PR #4013 kept a configuration naming `calendar_upcoming_interval` loading, pinned by
`test_a_configuration_still_naming_the_producers_settings_loads` in `tests/core/test_config.py`.
ADR-0036 §1 put the two rows in the table, `risk >= deny_at_risk -> DENY` and `reversibility >=
deny_at_reversibility -> DENY`, beside the two `CONFIRM` thresholds; §4:1 takes out those two rows
and their thresholds, and the table's shape, monotone clauses combined by maximum, stands.
ADR-0236 §4:1's and §4:2's limbs on a deployment that "has configured `deny_at_risk` at or below
`LOW`" describe what a setting does; with neither setting left, they reach no deployment, and the
clauses are otherwise untouched here. ADR-0418 §16's question 3 is answered by §4:1. The
canonical fake's `deny_at` in
`testing/permissions.py` is a knob for the Protocol's `DENY`, which stays, and no setting.

### 5. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0036, ADR-0415, ADR-0418 and ADR-0420 and in a dated header note on each, atomically with this ADR
> under ADR-0070 and ADR-0082, preserving their ratified bodies; the replacements take effect on
> this ADR's ratification.

| Clause | Becomes | By |
| --- | --- | --- |
| ADR-0036 §1's two `DENY` rows and their two thresholds | Retired | §4:1, §4:2 |
| ADR-0415 §3:4, every tool's catch-all kind | Gone: a tool's kinds cover its calls | §3:1 |
| ADR-0415 §5:11's *a catch-all save as §5:13 gives* | Gone; the rest of §5:11 stands | §3:5 |
| ADR-0415 §5:13, and its table's row "`send_text`: its catch-all" | Gone | §3:5 |
| ADR-0415 §11's row on ADR-0380 §4:1, §4:2, and §12, each *a catch-all among them* | Every declaration names its kinds; the test holds that | §3:1 |
| ADR-0418 §2:2, `CATCH_ALL_KIND` | `SOLE_KIND`, value `any`, a one-kind tool's kind | §3:7 |
| ADR-0418 §4:1's *`CATCH_ALL_KIND` among them*; §2's and §4's notes on a catch-all | Gone; `kinds` names the kinds and no other | §3:1, §3:4 |
| ADR-0418 §4:5's *and into `CATCH_ALL_KIND` where it cannot be sorted* | A broken call | §3:2 |
| ADR-0418 §4:8's last limb, *`CATCH_ALL_KIND` where the target cannot be read or its audience looked up* | A broken call | §3:2 |
| ADR-0418 §3's table, the `any` entries with no rows for `send_text`, `remember_fact`, `spawn_task` | Gone | §3:5 |
| ADR-0418 §6:19's *its `deny_at_risk` and `deny_at_reversibility` rules stay as built*; §6's table row on them and its note's sentence on the deny thresholds | Retired | §4:1, §4:2 |
| ADR-0418 §6:22 | Gone; `check_authority` is given no named record's score | §2:1 |
| ADR-0418 §6's note on §6:22 and §6:23 | Read of §6:23 alone | §2:2 |
| ADR-0418 §16, questions 3 and 4 | Answered (§4:1; §8's note) | §4:1 |
| ADR-0420 §3:6's *and a target it cannot read ... stand as they are* | A broken call | §3:2 |

Read through and standing: ADR-0036 §1's table shape and its other rows; ADR-0236 §4:1 and §4:2,
whose deny limbs reach no deployment (§4's note); ADR-0307 §5; ADR-0364 §6:2; ADR-0414 §2:1, §2:2, §5:3, §10:5 and
§11:1; ADR-0415 §3:1 to §3:3, §3:5, §5:10 and its Consequences on vouching; ADR-0418 §3:2,
§3:9, §3:15, §3:16, §4:2, §4:3, §6:1, §6:2, §6:7, §6:17, §6:18 and §6:23; ADR-0420 §3:5, §4:1,
§4:2, §4:12, §11:1, §11:2, §11:5, §11:6 and §11:9, its citations of ADR-0418 §6:22 read as §2
gives; and ADR-0422 whole (§7).

### 6. What the lanes build

> **Normative.** Lane R builds ADR-0418 §14's item 2 under §3 and §4: each declaration's kinds with
> no catch-all, no starting table for one, the broken-call path for a call its sorting cannot read
> or gives a kind its declaration does not name, the rename of §3:7 with every reader of the
> constant, and the removal of the two settings, their rules and their lines in `.env.example`,
> with a test that a configuration naming either loads.

> **Normative.** Lane Q builds `check_authority` as ADR-0418 §6:1 and §6:2 give it, given no stored
> record's score, and no tool's code reads a named record's score for authority.

> **Normative.** Nothing already merged is undone by a lane of its own: the constant's rename lands
> with R, and nothing of §6:22 or of a catch-all is built before R and Q.

What on `main` reads against §2 to §4, all of it inside R's ground: `CATCH_ALL_KIND` and the
docstrings of it and of `CallKind` in `core/types.py`; the table store's suite and type tests,
which use `send_text/any` as a kind with no rows (`CATCH_ALL_TEXT`, `NONE_START` in
`tests/core/permission_table_store_contract.py`) and name the constant
(`tests/core/test_permission_table_types.py`, `tests/test_clock_seams.py`); and the two settings
in `core/config.py`, `permissions/policy.py`, `app/composition.py` and `.env.example`. Nothing
on `main` reads against §2: §6:22 is not built.

### 7. What this decision leaves to others

- **ADR-0422's command catch-all** (its §3:2 and §8:3): whether a command's catch-all goes the
  way a tool's has is for the owner and for the build of ADR-0422. No header note is written on
  ADR-0422.
- **ADR-0418 §6:23 and ADR-0420 §4:2:** whether the privacy check's reading of a named record
  should narrow as authority's has is being read with the owner apart from this decision.
- **`ActionPolicy`:** once lane R lands, the default policy's `decide` refuses and asks for
  nothing; whether the layer then comes out is a later decision's, a contract being touched.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 8. Whose each point is

The owner's words are verbatim, all of 2026-12-06 (UTC), from the review session's record of the
intent check, each an answer to a question put with the reading beside it.

| Point | The owner's words |
| --- | --- |
| ADR-0418 §6:22 goes (§2:1) | "Yes, drop it", to "Should the rule go: yes, drop it, or keep it?", after the owner's two questions "when does a call name a stored record but not read it?" and "But the record id doesnt mean anything outside that one pass, right? so it wouldnt really be stored somewhere, no?" |
| The catch-all kind goes as a concept (§3:1) | "Yes, remove it", to "Should the catch-all kind be removed as a concept: yes, remove it, or leave it as merged?", after the owner's "so if a tool defines the kinds, then every call should fall into a kind, no?" |
| The two refusal settings retire (§4:1) | "Yes, retire them", to "Should the two refusal settings be retired: yes, retire them, or keep them?" |
| The one build, under no milestone | "do the one build, no milestone needed", 2026-12-06, to the coordinator |

**Two more answers, which change no clause.** To "Does a row nobody changed stay as first
written, or follow later defaults?" the owner said "Stays as written": ADR-0418 §3:15 stands and
its §16 question 4 is answered. And no wording tells a model that the routine jobs are off; the
owner: "remembering shouldnt be some special case, judgement should choose whether remeber this
actually means to make a memory or something else in some context".

**The asking session's wording, adopted by the coordinator:** the split by which the authority
half (§6:22) goes and the privacy half (§6:23) stays (§2:2); and what was put with the second
question: a tool's kinds cover every call and sorting gives exactly one (§3:1), a call the tool
cannot read is a broken call failing as bad input does before permissions are read (§3:2), a
one-kind tool keeps its kind with ordinary rows (§3:4), and a hole in the sorting ends in a
refusal, never an unchecked call (§3:3).

**The coordinator's, not the owner's:** that ADR-0420 §4:2 stands and its narrowing is read with
the owner apart (§2:2, §7); the broken call taking the built path (§3:2); that the constant is
renamed, its value unchanged, landing with R; leaving ADR-0422 alone (§7); the settings handled as
PR #4013 handled the producer's (§4:2); `ActionPolicy` staying (§4:3); and which lane builds what
(§6).

**This decision's own:** the name `SOLE_KIND` (§3:7); a hole in the sorting read as a broken call
rather than `kind_not_held` (§3:3); the ground and the vouching reading of §2's notes; the reading
of ADR-0420 §3:6, §4:2, §4:12, its notes and its Consequence (§2, §3); the record on ADR-0036 and
the reading of ADR-0236 §4 (§4's note); §5's table; and every wording.

## Consequences

- A call that names a record changed by another conversation between being shown and being named
  is checked on authority on the record as it was shown. The privacy check still reads the record
  as it stands (ADR-0420 §4:2).
- A broken call comes back not done, as a failed call does, not as a refused one or one short on
  permission: no confirmation request, no ruling recorded, and the model told why.
- No setting shuts a tool off for everyone; a kind with no rows does that (ADR-0415 §3:5), made
  so by a hub command (ADR-0415 §6:7). A hub whose configuration sets either refusal setting
  stops refusing on it once lane R is deployed, with nothing said at start.
- Once lane R lands, the default policy's `decide` allows every request it is asked about, so
  `ActionPolicy` there records rulings and decides none (§7).
- Easier: `check_authority` takes the activation's score and nothing beside it; a declaration's
  kinds are exactly the kinds its calls take; and no kind exists only to hold no rows.
- Nothing changes on `main` until R and Q land: none of §6:22, the catch-all or the sorting is
  built, and the two settings ship unset.
- **Revisit** if a tool comes to name a stored record by anything other than a label minted for
  what its activation was shown, and when ADR-0422 is built.

## Alternatives considered

- **Keep ADR-0418 §6:22.** Removed by the owner (§8).
- **Refuse a hole in the sorting by `kind_not_held`.** Not taken: it is a write refusal, and a
  kind stays held after a declaration stops naming it (§3's note).
- **Keep the name `CATCH_ALL_KIND`.** Not taken: it would name a rule that no longer exists.
- **Amend ADR-0422's command catch-all here as well.** Not asked of the owner, and no lane builds
  ADR-0422 yet (§7).
