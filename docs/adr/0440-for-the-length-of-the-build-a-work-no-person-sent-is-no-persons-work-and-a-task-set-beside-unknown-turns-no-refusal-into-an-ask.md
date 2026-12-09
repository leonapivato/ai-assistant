# 440. For the length of the build, a work no person sent is no person's work, and a task set beside Unknown turns no refusal into an ask

- Status: Partially superseded by ADR-0445 (§3:1's *and is offered no spawn*, from tools shown's swap: such a work is offered spawn with every declaration, and its spawn is still refused before anything is written)
- Date: 2026-12-08
- Scope: two corrections to ADR-0439 that building lane Q1 (#4092) found, holding for the length
  of the build alone, each ending where it says. It states its status and scope (§1); a work no
  person sent (§2); a task set beside Unknown (§3); ADR-0439's account as corrected (§4); earlier
  decisions (§5); and whose each point is (§6).
- Authorization: the coordinator's rulings of 2026-12-08 on two points where lane Q1's second
  holder found that ADR-0439 does not say what the tree does, given to the lane that wrote this
  decision, which the coordinator assigned 0440. The work is owner-directed and under no
  milestone (the owner, 2026-12-06: "do the one build, no milestone needed"). No owner sentence is
  quoted beyond that one, and none was asked: **every rule below is the coordinator's ruling, and
  every wording this decision's own** (§6).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store,
  stored shape, wire frame or code. It records what lane Q1's derived values give in two cases
  ADR-0439 misstates, so it takes the adversarial and the architecture review, as ADR-0439 did.
- **Amends** ADR-0439 (§12's opening sentence, its row for a work no person sent and its two rows
  for §7:3; §7's note on §7:3; §9's note; and the Consequences' two bullets naming §7:3), as §5
  records.
- Partially superseded: 2026-12-09 by [ADR-0445](0445-for-the-length-of-the-build-tools-shown-is-cut-in-two-and-reads-what-adr-0420s-tools-shown-leaves-open-and-every-chat-of-the-owners-is-a-place-any-work-may-send-into.md) — §3:1's *and is offered no spawn*: from tools shown's swap nothing filters what a work is offered by authority, and a work a sender's input starts whose requesters hold a person beside Unknown, no person's work, is offered every declaration the hub offers, spawn among them (ADR-0420 §10:5, ADR-0445 §10:3, §11:1). The rest of §3:1 stands: no such work sets a task through the Task Manager, its spawn being refused as not here before anything is written (`PhasePath._not_here`) and, past that, by its sight (ADR-0388 §6:2), so no call's outcome moves (ADR-0445 §13's row 6). §2:2 is read, not superseded (ADR-0445 §10:3). Every other clause stands, and so does the amendment this decision makes of ADR-0439. This replacement takes effect on ratification of ADR-0445 and binds from the merge of tools shown's swap, its PT-b (ADR-0445 §2:3). This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.

## Context

ADR-0439 §5:1 gives a work no person sent Unknown as its requester and has the built check read
it against Unknown's row alone. Its §12 lists that check as the one change for such a work, and
opens "Every other value Q1 derives is the build's". For §7:3, a task set by a work whose
requesters hold a person beside Unknown, §12 marks two changes: "a call Unknown's row allows can
now run" and "a refusal becomes an ask". Building the rest of lane Q1 showed that neither account
is what the tree does, and the coordinator ruled both as built (§6). Ratified text is not
corrected in place (ADR-0070 §1), so this decision records them.

**As built**, read on lane Q1's branch at `e7dc8408d` (#4092) against `main` at `bddf8e4fc`:

- **Which works no person sent.** An informational event's is the one such work in production
  (`_phases_event` in `orchestration/engine.py`), and its requesters are Unknown
  (`found_requesters` in `orchestration/work_facts.py`). The other case `found_requesters`
  names, an approval's input with no tap, only tests make: a request that ends expired starts no
  work (ADR-0403 §2:1), and `approval_input` in `orchestration/approvals.py` refuses one. A task's
  occurrence whose task's requesters are Unknown is in advance with no person, so it carries no
  authority, as built, and is not such a work.
- **Its facts.** `started` gives it `derived_work_facts` for the owner: of its senders,
  unidentified, at none, by ADR-0418 §5's derivations ("unidentified where Unknown or an entity
  other than the hub is among them"). `main` gave it no authority, at none.
- **Whose work it is.** `persons_work`, unchanged from `main`, reads ADR-0368 §9:5 ("for a
  person, has no unidentified sender, and carries the authority of no more than one person") as
  false of a work that carries an unidentified sender's authority. So `main` reads such a work as
  the owner's, and the branch reads it as no person's
  (`tests/world/test_household_who_is_speaking.py::test_a_report_no_person_sent_is_for_the_owner_and_no_persons_work`;
  `tests/orchestration/test_work_facts.py::test_an_input_no_person_sent_is_its_owners_carrying_none`,
  its event and approval cases). `main` already reads a tap's outcome at none so, whose facts are
  the same and which has no sender either
  (`tests/orchestration/test_tap_carries_authority.py::test_a_tapper_at_none_counts_as_an_unidentified_sender`).
- **A task set beside Unknown.** A work whose requesters hold the owner beside Unknown, such as a
  hub chat input holding the owner's message and an unlinked device's, has an unidentified sender,
  so it is no person's work and is offered no spawn (`_scheduling` in `orchestration/engine.py`).
  Its sight holds an anyone bound for that sender and does not see the owner's home, so the Task
  Manager refuses its spawn before anything is written (`TaskManager.spawn`, `_NotOffered` in
  `orchestration/task_manager.py`). Both are `main`'s too. The Task Manager is the one production
  writer of a task (`write_scheduled_task`'s callers under `src/`), so a task with such requesters
  starts only from a test's write straight to the plan store. Its setting work stands at none, so the
  write holds the owner's stamps as Unknown's (`ActivationState.carried_score`), and the task is set
  at none: its work runs the owner at none, which reads Unknown's row
  (`tests/orchestration/test_q1_outcomes.py::test_row_5_the_task_manager_refuses_a_mixed_works_spawn`,
  `::test_row_5_the_task_such_a_work_would_write_is_the_persons_and_still_guarded`).

**Words** are ADR-0439's: Q1, Q2, the build, the built check, Unknown's row. **Whose work a work
is** is what `persons_work` gives, the reading of ADR-0368 §9:5 that every reader of whether a work
is a person's takes. A bare section reference, such as §2:1, is to this decision.

## Decision

We will record that a work no person sent is no person's work, which only lowers it, until the
lane that decides what a work is shown and offered by its requesters and its score; that no work a
sender starts sets a task beside Unknown through the Task Manager, and that such a task, which only
a test's write starts, is set at none and asks nothing; and ADR-0439's account as the tree has it.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 and §3 hold from Q1's merge, each until the moment it names and at the latest
> until the last lane, and decide nothing about the finished design.

### 2. A work no person sent

> **Normative.** A work no person sent, whose requester is Unknown (ADR-0439 §5:1), is no person's
> work: every reader of whose work a work is reads it as no person's (`persons_work`, ADR-0368
> §9:5), where the build read it as the owner's.

> **Normative.** §2:1 gives such a work nothing: it is still for the owner, its sight and the home
> its writes take are the build's, it is shown and offered nothing the build did not give it, and
> it asks no one for a yes.

> **Normative.** Q1 holds §2:1 by tests that such a work is read as no person's and is given no
> person block.

> **Normative.** §2:1 holds until the lane that decides what a work is shown and offered by its
> requesters and its score (ADR-0414 §14:3, §14:4, §15:3, §15:6), and at the latest until the last
> lane, which removes `WorkFacts` (ADR-0418 §10:6).

**What it loses**, against the build's reading of it as the owner's, each read on lane Q1's branch
for an informational event's work:

- **Shown.** No person block (ADR-0338 §2:3; `_person_block` in `orchestration/engine.py`), so
  none of the owner's five fields, kept-in-mind slot or pending suggestions. Of the block it keeps
  the owner's name alone, where it says whose place it is, as every work that is no person's is
  shown it (ADR-0375 §6:3 as ADR-0410 §2:2 chooses it, §6:4; `place_named` in
  `orchestration/phase_path.py`). No earlier stimulus of the owner's is named to it (`_last` in
  `orchestration/understanding.py` and `orchestration/planning.py`). Every time is rendered in the
  hub's zone, not the owner's (ADR-0353 §5:2). Its notes say it is not counted as one person's
  (ADR-0375 §6:2).
- **Refused.** The person model's calls, which it is still offered, come back refused as not here
  for a work that is no person's (`_not_here` in `orchestration/phase_path.py`; ADR-0338 §2:3),
  where the build's check, run for no one, refused them.
- **Asked.** It asks no one for a yes: a call that would need one is not done (ADR-0368 §7:4),
  and so is a send beyond its mark (`send_outcome` in `orchestration/send_check.py`), and no
  approval request is made for it (`_asker` in `orchestration/phase_path.py`). The build asked
  nothing for it either, its every call being refused.
- **Read by others.** Its stored episode is not read as the owner's earlier stimulus by a later
  work's understanding (`_last` in `orchestration/understanding.py`), where the build read it so.

**What does not change for it.** The tools it is offered are the build's
(`tests/world/test_household_sender_wording.py::test_a_work_no_person_sent_is_given_no_persons_block_and_offered_no_more`
pins them against `main`). Its sight is made from whom it is for and its senders
(`Sight.of_work`), and its episode's home is derived from its score as built (ADR-0431 §2:1;
`ActivationState.episode_home`). What it writes is narrowed, as every write is, by what it was
shown (ADR-0438 §3:1): no block shown, so no block's viewers narrow it, and nothing of the block is
in it. The Task Scheduler's calls: the build offered them to no informational event's work either,
spawn being offered only to a work started from a conversation, the line or the Task Scheduler
(ADR-0350 §3:4; `SPAWNING_KINDS`), and an event's pass given no place list. Running work: an
event's work has no author, so `person_of` and `_viewer_person` in `orchestration/matters.py`
already read it as no person's on `main`, and it was shown no running work and counted as none;
only its note's wording changes. An approval's input with no tap, which no production path makes,
also loses its approval's place list (`_approval_scheduling`) and its count as the owner's running
work.

§2:1 is ADR-0439 §5:1 read through a reader neither Q1 nor ADR-0439 changes. ADR-0418's
derivations make Unknown an unidentified sender's authority, and `persons_work` reads that as no
person's. The derivations' "`for_whom` is the owner, every work being the owner's" gives whom a
work is for, which stays the owner; it is not ADR-0368 §9:5's reading of whether a work is a
person's. Against the build the change only lowers. What the work gains, calls Unknown's row allows,
is ADR-0439 §12's listed change and comes from the check, not from §2:1. When it ends: ADR-0414
§14:4 has what whom a work is for decided, a person's profile and the tools shown among it, decided
by stamps and requesters, and ADR-0414 §14's note reads ADR-0368 §9:5 by a work's requesters.

### 3. A task set beside Unknown

> **Normative.** Through the Task Manager no work a sender's input starts whose requesters hold a
> person beside Unknown sets a task: it has an unidentified sender, so it is no person's work and
> is offered no spawn (ADR-0350 §3:4, ADR-0368 §9:5), and its spawn is refused before anything is
> written, since its sight does not see the person's home (ADR-0388 §6:2).

> **Normative.** A task whose requesters hold a person beside Unknown, written with the score its
> setting work's write gives, is set at none: that work stands at none (ADR-0439 §3:1, §7:1), so
> its write holds the person's stamps as Unknown's (ADR-0438 §3:3). The task's work runs in advance
> for the person at none and reads Unknown's row alone (ADR-0418 §10:2): a call Unknown's row
> allows runs, and a call only the person's row allows stays not done and is asked of no one.

> **Normative.** Q1 holds §3:1 and §3:2 by tests, and §3:2's reading against Unknown's row ends
> when Q2 merges (ADR-0439 §11:1).

§7:3 itself stands: a task so set has that person as its author. What changes is §12's account of
it. No production path writes such a task. A work of §3:1 cannot set one through the Task Manager,
which is the one production writer of a task, and the only other work with such requesters is the
work of a task that already has them: in advance for the person, so the person's work, whose sight
sees the person's home, and which can set another such task only where Unknown's row allows the
spawn, at none again (§3:2). So the chain starts only from a task written straight to the plan
store, which only tests do. Of §12's two marks, "a call Unknown's row allows can now run" holds only
in such a task's work, and "a refusal becomes an ask" does not occur. §3:1 is the build's reading,
which Q1 leaves as it found it: the work was no person's, and its sight did not see the person's
home, on `main` too.

### 4. ADR-0439's account, as corrected

| Case | As built | By ADR-0439, as corrected | Mark | Rests on |
| --- | --- | --- | --- | --- |
| A work no person sent | Checked for no one: refused; the owner's work | Checked against Unknown's row; no person's work | A call Unknown's row allows can now run; whose work it is only lowers | ADR-0439 §5:1; §2 |
| A task set by a work whose requesters hold a person beside Unknown | Its author the assistant: its work refused every call | None set in production; one written straight to the store, as only tests do, or set by such a task's work: the person its author, set at none, its work reading Unknown's row | Cannot occur in production; a call Unknown's row allows can now run in the work of such a task, which only a test's write starts | ADR-0439 §7:3; §3 |
| The same, ADR-0439's second row ("A call only the person's row allows becomes a card") | — | A call only the person's row allows stays not done | No row: no refusal becomes an ask | §3:2 |

The sentences of ADR-0439 this corrects:

- **§12's opening sentence**, "Every other value Q1 derives is the build's", reads: every other
  value Q1 derives is the build's, save whose work a work no person sent is (§2).
- **§7's note on §7:3**, "A call Unknown's row allows can now run, and a refusal becomes a card for
  what the person's row allows", reads: no production path sets such a task; in the work of one a
  test writes straight to the store, a call Unknown's row allows can now run, and no refusal
  becomes a card.
- **The Consequences' bullets.** Of the three changes that let a call Unknown's row allows run
  where the build refused it, the task set beside Unknown does so only in the work of a task a
  test writes straight to the store. One change, not two, turns a refusal into a card: a
  forward-only work (ADR-0439 §4). A work no person sent is also no person's work, which only
  lowers it.

**A dated note, 2026-12-08, changing nothing.** ADR-0439 §9's note says lane Q1's branch "still
reads such a tapper as themselves". It no longer describes that branch: read at `e7dc8408d`,
`_ticket_caller` in `orchestration/task_manager.py` reads a tap by anyone but the request's person
as Unknown, as §9:3 rules, and
`tests/orchestration/test_q1_outcomes.py::test_row_4_a_tap_by_anyone_but_the_requests_person_sets_the_assistants_task`
holds it.

### 5. Relationship to earlier decisions

> **Normative.** This numbered draft records its amendment on ADR-0439's status line and in a
> dated header note on it, atomically with this ADR under ADR-0070 and ADR-0082, preserving its
> ratified body; the amendment takes effect on this ADR's ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0439 §5:1 | Stands; its consequence for whose work a work is recorded | §2 |
| ADR-0439 §7:3 | Stands; its case read as the tree has it | §3 |
| ADR-0439 §12's opening sentence, its row for a work no person sent and its two rows for §7:3; §7's note on §7:3; the Consequences' two bullets naming §7:3 | Amended: each says more, or less, than Q1 builds | §4 |
| ADR-0439 §9's note | Amended by a dated note: it no longer describes the branch | §4 |
| ADR-0439 §11:1 | Read: §3:2's reading ends with Q2 | §3:3 |
| ADR-0418 §5:1 and the derivations after §5:9 | Applied; whom a work is for stays the owner | §2 |
| ADR-0418 §10:2 | Applied: a person at none reads Unknown's row | §3:2 |
| ADR-0418 §10:6 | Read: §2:1 ends at the latest with the last lane | §2:4 |
| ADR-0368 §9:5 | Read as built, by `persons_work` | §2, §3:1 |
| ADR-0368 §7:4; ADR-0338 §2:3; ADR-0350 §3:4; ADR-0361 §2:5; ADR-0353 §5:2; ADR-0375 §6:2 to §6:4; ADR-0410 §2:2 | Applied: what a work that is no person's is shown, offered and asks | §2 |
| ADR-0388 §6:2; ADR-0438 §3:3 | Applied | §3 |
| ADR-0403 §2:1; ADR-0413 §6:17 | Applied: an event is the one production case | §2 |
| ADR-0414 §14:3, §14:4, §15:3, §15:6 | Read: where §2:1 ends | §2:4 |

This is an amendment, not a supersession (ADR-0070 §1). No marked clause of ADR-0439 changes:
§5:1 and §7:3 stand as merged, and in a marked ADR the marks are the whole of what it obligates
(ADR-0089 §3). What changes is its account of what those rulings give, in the sentences §4 names,
which a reader holding ADR-0439 alone would read as wider than Q1 builds for §7:3 and as missing
§2:1 (ADR-0082 §1). §2:1 is a ruling of this decision's own, on a reading ADR-0439 never ruled,
so it replaces nothing there. ADR-0439's Status line reads `Accepted`, so its record is a
qualifier there and a dated note (ADR-0082 §2). No other sentence becomes false: ADR-0418's
derivations, ADR-0368 §9:5 and the clauses above are applied as merged, and ADR-0414's are read for
where §2:1 ends.

### 6. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling**, given on 2026-12-08
to the lane that wrote this decision, on the two points lane Q1's second holder reported on
#4092: that a work no person sent is no person's work, accepted as built, with the alternative
below not taken (§2:1, §2:2); and that ADR-0439 §12's row for §7:3 says more than the tree does,
recorded as the tree has it (§3, §4). The dated note on §9's note is the coordinator's direction
too.

**This decision's own, not a ruling:** every wording; the survey of what such a work loses and of
what does not change for it, including that the Task Scheduler's calls and the count as running
work were already withheld from an event's work on `main`; that an informational event is the one
production case; that a task's work holding a person beside Unknown is the person's work and can
set another such task, at none (§3's note); where §2:1 ends (§2:4); the sentences of ADR-0439 §4
corrects; and the record and its form (§5).

## Consequences

- Lane Q1's reviewers read merged text that matches the tree on both points.
- A work no person sent is shown less, and the person model's calls it is still offered come back
  refused as not here; it asks no one, is still for the owner, and sees and writes where the build
  has it. No call runs that ADR-0439 §12 does not list.
- ADR-0439's count, corrected: one ruling lets a call run above Unknown's row (§7:4); two let a
  call Unknown's row allows run where the build refused it in production, a work no person sent
  and a work an entity sent, and a third only in the work of a task a test writes straight to the
  store; one turns a refusal into a card, a forward-only work.
- **Revisit** if a production path comes to write a task whose requesters hold a person beside
  Unknown, or if a reader of whose work a work is comes to read the trigger's kind.

## Alternatives considered

- **Restore the build's reading, a work no person sent being the owner's.** Every reader of whose
  work a work is would need to see the trigger's kind, and would have to tell such a work apart
  from a tap's outcome read at none, which has the same derived facts and no sender either and
  which the build reads as no person's. Lane Q1's second holder tried a narrow restore inside
  `persons_work` and reverted it on that ground (#4092).
- **Leave ADR-0439 §12's row for §7:3 as merged.** No path reaches "a refusal becomes an ask", and
  a reviewer reading the row would look for an ask the tree never makes.
