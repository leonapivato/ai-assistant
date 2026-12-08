# 439. For the length of the build, how stored requesters are found and read by what is built

- Status: Partially superseded by ADR-0441 (§2:1: lane Q's second half is built as three changes, not one; §2:3: its last change replaces the built check whole save the offer's weighing and its ceiling, which keep the built pieces until the lane that removes the authority filter; §11:1's last limb, on what the second half's check reads: the activation's score taken together with live stamps of each sender as taken in and of a relay mark); §7's note on §7:3, §9's note, §12's opening sentence and its rows for a work no person sent and for §7:3, and the Consequences' two bullets naming §7:3 amended by ADR-0440
- Date: 2026-12-08
- Scope: the readings lane Q's first change (ADR-0418 §5, lane Q1, #4092) is built on, holding
  for the length of the build alone, each ending where §11 says. It states its status and scope
  (§1); the cut (§2); a work's derived facts (§3); a forward (§4); a work no person sent, and a
  sender the hub does not admit (§5); a tap's outcome (§6); a task (§7); a hub chat message taken
  in late (§8); what cannot occur (§9); the count mode (§10); what ends with Q2 (§11); what
  changes against the build (§12); earlier decisions (§13); what it leaves (§14); and whose each
  point is (§15).
- Authorization: the coordinator's rulings of 2026-12-08 on lane Q1's stops, given to that lane
  in its brief and given, with two corrections and one more ruling, to the lane that wrote this
  decision, which the coordinator assigned 0439 (§15). The work is owner-directed and under no
  milestone (the owner, 2026-12-06: "do the one build, no milestone needed"). No owner sentence
  is quoted beyond that one, and none was asked: **every rule is the coordinator's ruling and
  every wording this decision's own** (§15), for the coordinator to ratify or turn back.
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store,
  stored shape, wire frame or code beyond what ADR-0418 §12 already gives lane Q. It decides what
  a work's and a task's stored requesters hold in cases ADR-0418 §5 leaves open, and how the
  values the build still reads are derived from them, so it takes the adversarial and the
  architecture review.
- **Partially supersedes** ADR-0402 (§2:2, in *at that level as its sureness*, for the length of
  the build), as §13 records.
- Amended: 2026-12-08 by [ADR-0440](0440-for-the-length-of-the-build-a-work-no-person-sent-is-no-persons-work-and-a-task-set-beside-unknown-turns-no-refusal-into-an-ask.md) — §12's opening sentence, *Every other value Q1 derives is the build's*, and its row for a work no person sent leave out that such a work, its requester Unknown (§5:1), is no person's work where the build read it as the owner's: it is given no person block, the person model's calls it is still offered come back refused as not here, and it asks no one for a yes, which only lowers it (ADR-0440 §2). §12's two rows for §7:3, §7's note on §7:3 and the Consequences' two bullets naming §7:3 say more than Q1 builds: no work a sender's input starts whose requesters hold a person beside Unknown sets a task through the Task Manager, so no production path sets such a task, and one that a test writes straight to the plan store, or that such a task's work sets, is set at none, so a call Unknown's row allows can run in its work and no refusal becomes an ask (ADR-0440 §3, §4). §9's note that lane Q1's branch still reads a ticket's other confirmer as themselves no longer describes that branch (ADR-0440 §4). §5:1, §7:3 and every other clause stand, and no ratified text below is rewritten; this line's `Status` reads `Accepted`, so under ADR-0082 §1 and §2 the qualifier is written there as well. The amendment takes effect on ratification of ADR-0440.
- Partially superseded: 2026-12-08 by [ADR-0441](0441-for-the-length-of-the-build-the-checks-swap-is-cut-in-three-and-reads-what-adr-0418s-check-leaves-open.md) — for the length of the build alone. §2:1: Q2 is built as three changes, Q2a, Q2b and Q2c, each leaving `main` working (ADR-0441 §2:1 to §2:4). §2:3: Q2c replaces the built check whole, save `could_use`'s weighing and the offer's ceiling, which keep reading the built pieces until ADR-0420's lane PT (ADR-0441 §9). §11:1's last limb: Q2's check reads the stored requesters and the activation's score taken together with live stamps it stores nowhere, one for each sender as read when its input was taken in and one of Unknown where a relay mark stands (ADR-0441 §4). Every "Q2" here, in §2:2, §10's note, §11 and §14 among them, is read as the three changes, and every reading that ends with Q2 ends when Q2c merges (ADR-0441 §2:6). Every other clause stands, and so does the amendment recorded above. This replacement takes effect on ratification of ADR-0441. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the earlier record and the ratified body below are preserved.

## Context

ADR-0418 §5 stores a work's and a task's requesters (§5:4, §5:5) and has every value the build
still reads of a work's or a task's authority derived from them and the record's score (§5:7), by
the derivations that follow §5:9, "with the owner the one person admitted". ADR-0418 §14's third
item names one lane, Q, for §5 to §7. The coordinator cut it in two: Q1 (#4092) builds §5 whole while the built check still decides, and Q2 builds §6
and §7 and §10:3's swap.

Building Q1 met cases that neither §5 nor its derivations settle: which score is "the record's
score" for a work that took in several inputs; a forward, whose score `main` gives no stamp of its
sender (#4080); a work no person sent; a tap's outcome; a task set by a confirmed call, by a work
whose requesters hold a person and Unknown, or by the owner's replace command; a sender the hub
does not admit; a hub chat message taken in after its sender's link was lowered; a person among
the requesters whose inputs' scores hold no stamp of them; and the test-only count mode. The
coordinator ruled each so the lane could go on. The rulings decide what stored records hold and,
in some cases, what the built check decides, so a reviewer must be able to read them as merged
text, and Q2 must know which of them end with it.

**As built**, read at `main` `682f0fd64`:

- A work's facts (`WorkFacts`) are recorded when it starts and again as each input joins
  (`record_started`, `record_joined` in `orchestration/work_facts.py`), and stored on
  `EpisodeProcessingRecord.facts` and `JoinedInput.facts`.
- `InputSender` holds `person` and `level`, the level of the link the input came by as read when
  the input is taken in (`sender_of`). A sender at none is unidentified whomever `person` names
  (`InputSender.identified`), and a link lowered to Unknown is held at none, the person it names
  kept.
- A task stores `person`, `author`, `author_person` and `setting_level`, from its setting work's
  facts (`Spawner.author`, `Spawner.setting_level` in `orchestration/task_scheduler.py`), a
  confirmed call's from its tap (`_ticket_caller` in `orchestration/task_manager.py`), and a
  replaced task's the person at none (`TaskManager.replace`).
- The built check runs for the persons and the unidentified sender a work's facts name
  (`check_runs_for`; `runs_for` in `orchestration/say_check.py`), and for any other person or
  stranger the work's say holds. A work that carries no authority is checked for no one, which
  reads no row and is refused (ADR-0418 §10:2 and its note); a person the hub does not admit is
  read as no one (`_admitted`); a person at none reads Unknown's row (§10:2).
- `STARTING_ROWS` in `permissions/starting_tables.py` gives Unknown a row on every kind it starts
  as "anyone": `send_text`'s `reply`, `to_self` and `to_household`, `search_web` and
  `read_forecast` (each starting at `confirmed`, Unknown having no row, where its tool's cost basis
  is unknown, ADR-0418 §3:15), and the look-ups `_LOOK_UPS` names. No other kind starts with a row
  for Unknown, and every kind that does starts its default row at `weak`. These rows are data the
  owner changes by the row commands (ADR-0418 §9). This decision names them as they start on
  `main`, and promises nothing about them.

**Words** are ADR-0418's and ADR-0417's: requesters, the build, a derived value, the last lane.
**Q1** and **Q2** are lane Q's two changes (§2:1). **The built check** is `check_call`,
`check_runs_for`, `tap_runs_for`, the worked-out check (`say_check_facts`, `runs_for`,
`worked_out`) and the authorizer's two arms, which ADR-0418 §10:3 has Q replace. **A work's
facts** are the `WorkFacts` derived for it (ADR-0418 §5:7). **Unknown's row** is the row `read_row`
gives Unknown, which the built check reads for a member of anyone and for a person at none
(ADR-0418 §10:2). **Lane Q1's branch** is read at `087536b4e`. A bare section reference, such as
§3:1, is to this decision.

## Decision

We will record the coordinator's rulings for lane Q: Q built as two changes; a work's derived
level read from its inputs' scores; a forward's score as ADR-0417 §6's row has it; Unknown as the
requester of a work no person sent and as the reading of a sender the hub does not admit; a tap's
outcome and a task read from their scores and stored requesters; a sender's sureness at take-in
kept on the live work and never stored; three cases that cannot occur built as the simple reading;
and the count mode kept by reading the mode. We will also say which of these end with Q2.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §10 hold from Q1's merge, each until the moment §11 names for it and at the
> latest until the last lane, and decide nothing about the finished design.

> **Normative.** A lane building this decision changes no Protocol member and adds no `core`
> type, field, stored shape or wire frame beyond those ADR-0418 §12 gives lane Q.

### 2. The cut

> **Normative.** Lane Q is built as two changes: Q1, ADR-0418 §5 whole, the built check still
> deciding; and Q2, ADR-0418 §6 and §7 with §10:3's swap of the built check.

> **Normative.** Each of ADR-0418's "from Q" (§5:6, §5:7, §5:8, §10:3) reads from the change of
> lane Q that builds its clause: §5's from Q1, and §10:3's from Q2.

> **Normative.** Each change keeps ADR-0418 §10:1 for the mechanism it replaces: Q1 replaces
> whole what is stored of a work's and a task's authority, and Q2 replaces the built check whole.

ADR-0418 §14 is not marked ("made by none of this decision"), so nothing Normative binds Q to one
change. §10:3 binds the change that swaps the check, and §10:4's order, Q after R, the format
step, the identities lane and the writes lane, binds both changes alike. Nothing is deployed
between them (ADR-0417 §9:5), so no hub runs Q1 without Q2. §2 ends when Q2 merges.

### 3. A work's derived facts

> **Normative.** A work's derived level reads its inputs' scores taken together, its trigger's
> and each joined input's, as they arrived, and never the activation's score: it is the lowest
> sureness of the persons among its requesters across those scores, and none where it is
> unidentified or names no person, save that the live work's level is also bounded as §8:2 says.

> **Normative.** A person among a work's requesters whose inputs' scores hold no stamp of them is
> read as unidentified, at none: the work's facts carry that person's authority beside an
> unidentified sender's, at none, and a task's derived setting level for that person is none
> (§7:1).

§3:1 reads the derivation's "the record's score" by the comparison it gives itself, "as a work at
the lowest of its senders' levels ... is built (ADR-0368 §4:1)": a sender's level is that of the
input it sent, and a joined input can lower the level and never raise it (ADR-0368 §2:5). The
activation's score (ADR-0438 §2) also takes in what each run was shown, which the built facts
never read. What the worked-out check reads of that already reaches it through the work's say and
level (ADR-0395 §5:1).

§3:2 is the derivation's "`level` is `none` where it is unidentified or names no person". A
person no input holds a stamp of is not someone the work is sure of. ADR-0417 §2:3 holds a person
at none as Unknown, and `WorkFacts`' validator refuses a work carrying only identified senders'
authority at none. **What it changes:** the built check reads such a work against Unknown's row,
for the person at none (ADR-0418 §10:2) and for the unidentified sender, where the build ran it
for the person at the tap's or the link's level. A sender's work so read no longer
carries one person's authority alone, so the worked-out check asks no card of anyone for it. This lowers the work in every
case but one: a kind where the person's own row is stricter than Unknown's, where Unknown's row
can allow what the person's row would ask about or refuse. A speaker may put themselves below
Unknown in that way (ADR-0413 §2:3). **The starting tables hold no such kind on `main`**: Unknown
starts with a row only on kinds whose default row starts at `weak`, which a person at `weak` or
above meets. Only a row someone makes by command can create one.

### 4. A forward

> **Normative.** A forwarded message whose writer the medium does not establish holds, in its
> score, its sender's stamp beside Unknown's stamp for the forwarded words, as ADR-0417 §6's
> `RecordedInputMessage` row has it.

> **Normative.** A work a forward starts or joins is shown and offered what the build gives it,
> what it writes is seen by whom the build lets see it, and Q1 holds by tests that no call it makes
> runs that the build asks about or refuses.

§4:1 is the row as merged, which `main` did not build (#4080, which it closes), and ADR-0413 §5:5:
a forward "add[s] their voices to the score, their writer's where the medium establishes them and
Unknown's otherwise ... and neither add[s] nor remove[s] a requester". The consequences, each as
the lane's probes found them before it built: a work a forward alone starts stands at its sender's
level with the stranger's voice beside it, where it stood at none. The built check runs for the
sender at that level and for anyone, and so asks where it refused. No call runs that it held back,
since Unknown's row still decides every call it allowed. What it is shown and offered, and who
sees what it writes, do not change. Its writes carry the sender's voice beside the stranger's
(ADR-0438 §3:1).

### 5. A work no person sent, and a sender the hub does not admit

> **Normative.** A work no person sent, an input whose connection declares no voice, has Unknown
> as its requester (ADR-0418 §5:1, ADR-0413 §6:17) and is checked by the built check against
> Unknown's row alone.

> **Normative.** A sender whose link stands at none, or stands lowered to Unknown, has Unknown as
> its stored speaker (ADR-0417 §2:3, §5:5; ADR-0418 §5:6; ADR-0429 §4:1), and the built check
> reads it as unidentified.

> **Normative.** An entity linked to an account is stored as the sender and requester its link
> names (ADR-0418 §5:2), and the built check reads it as unidentified, against Unknown's row
> alone.

> **Normative.** What a model is given about a sender §5:2 names is unchanged: the sender line
> names the link and says it is marked as not to be relied on (ADR-0375 §5:4), built from the
> link as its reader reads it when the message arrives, a live value, and from no stored field.

> **Normative.** A lane that finds the sender line for such a sender can be built only from a
> stored record, a later reading of a stored input or a re-run among them, stops and reports.

§5:1 is the change ADR-0418 §10's note foresees: "A built work that carries no authority is checked
for no one and is refused as built until Q gives it Unknown as its requester". §5:3 is the
derivation's "unidentified where Unknown or an entity other than the hub is among them", and
§5:2 is ADR-0429 §4:1 and §9:3's reading of a person whose link `create_person` made.

§5:2 and §5:4 tell two things apart. What is stored names Unknown, since a link at none or lowered
to Unknown establishes no speaker and `InputSender` stores the speaker alone (ADR-0418 §5:6). What
a model is told stays as ADR-0375 §5:4 has it and ADR-0429's note keeps it: "the sender line names
the link, where for no link it says no one can be tied". Storing the speaker alone does not reach
the line, which is built from the link as read when the message arrives. §5:5 is there because
keeping the line and keeping ADR-0418 §5:6 would meet if the line could only be built from a
stored record.

**What they change.** Under §5:1 and §5:3 a call that Unknown's row allows can now run where the
build refused it: the build checked a work no person sent for no one, and read an entity as a
person the hub does not admit, which is no one (`_admitted`). On `main` Unknown's rows allow the
kinds the Context names. **For a person whose link stands lowered to Unknown nothing changes in the
check.** The build already held that sender at none, unidentified, and checked it as anyone. What
changes is the stored sender, which names Unknown where it named the person. "Refused outright"
is true of an entity alone. What a model is given about such a sender does not change (§5:4):
the line still names the link, marked as not to be relied on where it was lowered (`_part` in
`orchestration/channel_kinds.py`).

### 6. A tap's outcome

> **Normative.** A tap's outcome's work has its confirmer as its requester (ADR-0418 §5:1), and
> its derived level, which is its sureness, is the lowest sureness of its confirmer's stamps in
> its trigger's score.

> **Normative.** A call run under the ticket of a tap's outcome is decided as built, by the
> ticket's path (`tap_runs_for`), until Q2.

The trigger's score is the tapper's voice at the tap's level taken together with the request's
(ADR-0402 §2:3), so §6:1 can only lower the level, never raise it above the tap's. The tap's shape
is ADR-0418 §7's and Q2's, so the confirmer is read from the tap as built. §13 records what §6:1
replaces in ADR-0402 §2:2. It only lowers a tap's outcome's work, and it is the reading the
check's swap arrives at in any case, where every voice of the score is read and "a confirmation
... clears no voice and removes no stamp" (ADR-0414 §5:2). As the built check reads it, §6:1 ends
with Q2.

### 7. A task

> **Normative.** A task's derived setting level is the lowest sureness of its author's stamps in
> its instruction's score, and none where that score holds no stamp of them.

> **Normative.** A task a confirmed call set has its confirmer alone as its requesters (ADR-0418
> §5:3).

> **Normative.** A task set by a work whose requesters hold a person beside Unknown has that
> person as its author (ADR-0418 §5:3, §5:8); the call that sets it is decided as built, and the
> task's work takes the instruction's Unknown stamp in.

> **Normative.** A task the owner replaces by command has the owner as its requesters, and its
> setting level is read from its instruction's score, which holds the owner at normal (ADR-0420
> §9:1).

> **Normative.** Q1 holds §7:4 by a test showing a call that its task's work runs at normal and
> that the build's ran at none, and no command that a model's call or an unidentified sender can
> reach gives a task that level.

§7:1 is the derivation's "its `setting_level` the lowest sureness of that person's stamps in the
instruction's score", read where there is no such stamp as `_in_advance` reads a task with no
author. Under §7:2 the build had already made the tapper the task's author, at the tap's level.
The instruction's score holds the tapper's voice at the tap's strength beside its work's (ADR-0438
§4:1), so the level can only fall.

Under §7:3 the build gave such a task the assistant as its author, since its work carried no one
person's authority (`persons_authority`), so the task's work carried none and every call it made
was refused. Now the task's work carries the person's authority in advance, at its setting level.
The built check runs for that person and, for the Unknown stamp its say holds, for anyone
(`runs_for`). **A call Unknown's row allows can now run, and a refusal becomes a card for what
the person's row allows.**

**§7:4 is the one ruling by which a call can run that only a voice above Unknown may make.** The
build recorded the person at none, with no connection, for a replaced task: "it holds no more than
anyone holds" (`TaskManager.replace`). So its work ran the owner at none, read against Unknown's
row (ADR-0418 §10:2). Now it runs the owner at normal. The command is the owner's own and no
work's. ADR-0368 §6:1 names the level "of the work that set it", and no merged clause gives a
command's task none, so §7:4 fills a gap the build had filled with none. ADR-0420 §9:1 has the
command add "its maker, the owner as built, ... at `normal`" to what it writes. `main` writes that
instruction with the owner's say lowering nothing, which ADR-0417 §9's conversion gives as the
owner at normal. **No production caller reaches it on `main`:** `TaskManager.replace` is called
by tests alone, in `tests/orchestration/test_task_manager.py`,
`tests/orchestration/test_task_manager_rules.py` and
`tests/orchestration/test_the_owners_acts_the_rest.py`. Its ground in ADR-0420 §9:1 ends where a
build of ADR-0422 changes a command's maker and sureness, ADR-0422's partial supersession of that
clause: from then on the instruction holds the command's one voice, and the setting level is read
from that.

### 8. A hub chat message taken in late

> **Normative.** A hub chat trigger's score is its messages' scores taken together, each as it
> arrived (ADR-0417 §6's `RecordedChannelTrigger, JoinedInput` row); nothing read when its messages
> are taken in is added to it, and a sender's sureness is stored nowhere else (ADR-0418 §5:6).

> **Normative.** The live work keeps, unstored, each sender's sureness as read when its message is
> taken in, as the sureness it starts at, so its level is the lower of that and what its inputs'
> scores give, and can only fall below the arrival's, as built.

> **Normative.** No check decides on a stored record's derived facts while §8:2 holds.

The sureness a work starts at is the built mechanism: the fold's starting sureness, which ADR-0438
§2:5 names among what the fold takes in with no stamp. **What it leaves:** a stored record's
derived facts read its scores. So where a sender's link was lowered between a message's arrival
and its take-in, a stored record's derived level can show the arrival's level where the live work
stood lower. No check reads a stored record's derived facts. On lane Q1's branch they are read by
`persons_work` in `_last` in `orchestration/planning.py` and in `orchestration/understanding.py`,
and in `TaskManager._recent`, each of which asks whose work it is and none of which reads its
level, and by the inspection view, which shows them. §8:3 keeps it that way. A lane that finds a
reader that would decide on them stops and reports.

### 9. What cannot occur

> **Normative.** Q1 reads a tap at none taken into another work as it reads any tap's outcome
> (§6:1), and names the code that keeps it from occurring.

> **Normative.** Q1 reads a join that carries an unidentified sender's input into a person's work
> as any join (§3:1), and holds by a test that the join rule refuses it.

> **Normative.** Q1 reads a ticket confirmed by anyone but the request's person as confirmed by
> Unknown, and names the code that keeps it from occurring.

A tap below `normal` answers no card (`TAP_LEVEL_NEEDED`; `TelegramCards._falls_short`;
`_panel_tap_falls_short` in `orchestration/engine.py`), so no tap at none makes an outcome to take
in. ADR-0349 §7:5 joins inputs whose "author is this input's author, established in the same way",
and `InputStanding.meets` in `orchestration/matters.py` says "An author not identified meets
nothing". Both card paths refuse a tap by anyone but the request's person (`TelegramCards.tap`;
`tap_on_approval_panel` in `orchestration/engine.py`, each logging `not_the_persons`). Lane Q1's
branch is earlier than the ruling of §9:3, so it still reads such a tapper as themselves.

### 10. The count mode

> **Normative.** A work's and a task's stored requesters are ADR-0418 §5:3's whether the check's
> mode counts or decides.

> **Normative.** While the mode counts, which only the build's tests run, a work's live facts keep
> the mode's two built behaviours by reading it (`check_decides`): a tap's outcome's facts carry no
> authority, at none, and a forward carries no authority.

The count mode is the check before ADR-0397 §7:6's switch. The composition root builds the check
deciding (`SAY_CHECK_MODE` in `app/composition.py`), so only tests run the count mode. The tests
that pinned a task's old author under it are adapted. §10:2's reading leaves with Q2, since ADR-0418 §10:3 leaves the authorizer no counting
arm.

### 11. What ends with Q2, and what stands

> **Normative.** Every clause of §3 to §10 that says how the built check reads a work or a task ends
> when Q2 merges, Q2's check reading the stored requesters and the activation's score as ADR-0418
> §6 has it (ADR-0423 §2:1).

| Clause | Ends with Q2 | Stands until the last lane | Stands for good |
| --- | --- | --- | --- |
| §2 | All | — | — |
| §3:1, §3:2 | As the built check reads them | As every other reader of a work's derived facts reads them, the fold's starting sureness among them (ADR-0418 §5:7) | — |
| §4:1 | — | — | The forward's stored score (ADR-0417 §6) |
| §4:2 | All | — | — |
| §5:1, §5:3 | The reading against Unknown's row | — | The stored requester |
| §5:2 | The reading as unidentified | — | The stored speaker (ADR-0417 §2:3, §5:5) |
| §5:4, §5:5 | — | Until a lane moves the sender line, at the latest the last lane | — |
| §6:1 | As the built check reads it | As the fold reads it | The stored requester |
| §6:2 | All | — | — |
| §7:1 | As the built check reads it | The derived setting level | — |
| §7:2 to §7:4 | As the built check reads them | The derived author and level, §7:4's until a build of ADR-0422 (§7's note) | The stored requesters |
| §7:5 | All | — | — |
| §8:1 | — | — | All (ADR-0417 §6, ADR-0418 §5:6) |
| §8:2, §8:3 | As the built check reads the level | As the fold reads it | — |
| §9 | All, the tap and its addressees being §7's and Q2's | — | — |
| §10 | All | — | — |

### 12. What changes against the build

Every other value Q1 derives is the build's. Each row is marked with one of: *only lowers*; *a
call Unknown's row allows can now run*; *a call above Unknown's row can now run*; *a refusal
becomes an ask*; *cannot occur*; *test-only*.

| Case | As built | By this decision | Mark | Rests on |
| --- | --- | --- | --- | --- |
| **A task the owner replaced by command** | Its work runs the owner at none, read against Unknown's row | It runs the owner at normal | **A call above Unknown's row can now run** (the one) | §7:4; ADR-0418 §5:3; ADR-0420 §9:1 |
| A work no person sent | Checked for no one: refused | Checked against Unknown's row | A call Unknown's row allows can now run | §5:1; ADR-0418 §10's note |
| A work an entity linked to an account sent | Read as a person the hub does not admit, no one: refused | Unidentified, checked against Unknown's row | A call Unknown's row allows can now run | §5:3; ADR-0418 §5's derivations |
| A task set by a work whose requesters hold a person beside Unknown | Its author the assistant: its work refused every call | The person its author, in advance, checked for the person and for anyone | A call Unknown's row allows can now run | §7:3; ADR-0418 §5:3, §5:8 |
| The same | — | A call only the person's row allows becomes a card | A refusal becomes an ask | §7:3 |
| A work a forward alone starts | At none: the sender read against Unknown's row | At the sender's level, the stranger beside | A refusal becomes an ask | §4; ADR-0417 §6; ADR-0413 §5:5 |
| A tap's outcome's work | At the tap's level | The lowest of its confirmer's stamps in its trigger's score | Only lowers | §6:1 |
| A task's setting level | The setting work's level, or the tap's | Its author's lowest stamp in its instruction's score, none with no stamp | Only lowers | §7:1 |
| A task a confirmed call set | The tapper its author, at the tap's level | The confirmer alone its requesters, its level read as §7:1 | Only lowers | §7:2 |
| A work with a person among its requesters whose inputs' scores hold no stamp of them | The person at the tap's or the link's level | Unidentified, at none, against Unknown's row | Only lowers, save a kind whose person's own row is stricter than Unknown's, which the starting tables on `main` do not hold | §3:2 |
| A tap at none taken into another work; a join carrying an unidentified sender's input into a person's work; a ticket confirmed by anyone but the request's person | — | Read as §9 says | Cannot occur | §9 |
| A task's author while the mode counts | Its setting work's facts as the mode reads them | Its stored requesters | Test-only | §10 |

**Changes that move no check's outcome:** a sender whose link stands lowered to Unknown is stored as
Unknown where the person was stored, while what a model is given about that sender is unchanged
(§5:2, §5:4); and a stored record's derived level can
show the arrival's level where its live work stood lower after a link was lowered (§8).

### 13. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacement on ADR-0402's status line and in a
> dated header note on it, atomically with this ADR under ADR-0070 and ADR-0082, preserving its
> ratified body; the replacement takes effect on this ADR's ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0402 §2:2, in *at that level as its sureness* | **Partially superseded** for the length of the build: the work's sureness is the lowest sureness of its confirmer's stamps in its trigger's score, never above the tap's | §6:1 |
| ADR-0402 §2:3, §2:5, §3:1 | Applied: the trigger's score carries the tapper's voice with the request's | §6 |
| ADR-0418 §5:1 to §5:9 and the derivations after §5:9 | Applied; the derivations' prose read where it leaves a case open | §3, §5 to §8 |
| ADR-0418 §10:1, §10:3, §10:4, §14 | Read: Q built as two changes | §2 |
| ADR-0418 §10:2 and its note | Applied: a person at none and a member of anyone read Unknown's row | §3:2, §5, §7 |
| ADR-0417 §2:3, §5:5, §6's `RecordedInputMessage` and `RecordedChannelTrigger, JoinedInput` rows, §9:5 | Applied as merged | §4, §5:2, §8:1 |
| ADR-0413 §2:3, §5:5, §5:6, §6:17 | Applied | §3:2, §4, §5:1, §7:2 |
| ADR-0368 §2:5, §4:1 | Applied: the level read from the inputs, a join never raising it | §3:1 |
| ADR-0368 §6:1 | Untouched: it names the work that sets a task, which a command is not | §7:4 |
| ADR-0420 §9:1; ADR-0422's partial supersession of it | Applied, until a build of ADR-0422 | §7:4 |
| ADR-0429 §4:1, §9:3 | Applied | §5:2 |
| ADR-0375 §5:4; ADR-0429's note on the sender line | Stand: what a model is given about a sender at none is unchanged | §5:4 |
| ADR-0438 §2:5, §3:1, §4:1 | Applied: the fold's starting sureness, and what a write carries | §4, §7, §8:2 |
| ADR-0349 §7:5 | Applied | §9:2 |
| ADR-0397 §7:6 | Read: the count mode is the check before its switch | §10 |
| ADR-0423 §2:1 | Read: what Q2's check reads | §11 |

ADR-0402 takes a record because a reader holding §2:2 alone would give a tap's outcome's work the
tap's level as its sureness, where §6:1 gives the lowest of its confirmer's stamps in its trigger's
score, lower where the request's level was. It only lowers, and Q2's check, which reads every
voice of the score (ADR-0414 §5:2), arrives at the same reading. Its other clauses stay true: the work carries its
tapper's authority, now, as its stored requester. ADR-0418's derivations are unmarked prose, read
and not changed. ADR-0418 §10's note foresees §5:1. ADR-0368 §3:5's authority of none, for an input
no person sent, already gave way to ADR-0413's Unknown. No other sentence becomes false (ADR-0082
§1).

### 14. What this decision leaves to others

- **Q2**: `check_authority` and `check_confirmed`, how an entity's own voice is read, the tap and
  a request's addressees (ADR-0418 §6, §7), and the end of every reading §11 gives it.
- **The rows**: what Unknown's rows and a person's own rows allow is the owner's to change by
  command (ADR-0418 §9), and the privacy check's to bound (ADR-0420).
- **A command's maker and sureness**: a build of ADR-0422 (§7:4's note).
- **A second person admitted**: ADR-0418 §5's derivations, and so §3 and §5, stop holding
  (ADR-0418 §15).
- **The finished design**: requesters read by the check from the activation's score (ADR-0418 §6),
  and no derived facts at all (ADR-0418 §10:6).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rulings do not name.

### 15. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling**, given on 2026-12-08:

- To lane Q1, in its brief's addendum: the cut (§2) and the derived level read from the inputs'
  scores (§3:1), at 09:49Z, with a work no person sent (§5:1), a tap's outcome (§6:1), a task's
  setting level (§7:1) and a confirmed call's task (§7:2). The forward (§4) and the task set
  beside Unknown (§7:3), with the count mode's two behaviours (§10:2), at 09:54Z and 09:57Z. The
  replaced task (§7:4) and the count mode's requesters (§10:1) at 10:11Z. The sender the hub does
  not admit (§5:2, §5:3), the hub chat message taken in late (§8), the three cases that cannot
  occur (§9) and the correction to §7:2, at 10:45Z.
- To the lane that wrote this decision: §7:4's sentence, corrected from "the one ruling by which a
  call can run that the build held back" to the one above Unknown, with §12's marks and the
  Consequences' bound; §8 restated, the take-in sureness kept unstored on the live work rather
  than added to the trigger's score; §3:2, ruled from a reading lane Q1 had built; §5's account of
  a person lowered to Unknown; §7:4's end with a build of ADR-0422; the sender line restated after
  this decision's first review (§5:4, §5:5), what is stored told apart from what a model is given so
  that ADR-0375 §5:4 stands; and the record on ADR-0402 §2:2, accepted as this decision scoped it.

**This decision's own:** every wording; the sorting of the rulings into clauses; the "As built"
account and the starting rows named from `main`; §11's table; §12's rows; and the record on
ADR-0402 §2:2 (§13), which recording §6:1 requires and the coordinator accepted.

## Consequences

- Lane Q1 can be reviewed against merged text, and Q2 knows which readings it ends (§11).
- **One ruling lets a call run above what Unknown may**: a task the owner replaces by command runs
  the owner at normal (§7:4). No production caller reaches that command on `main`.
- **Three let a call Unknown's row allows run where the build refused it**: a work no person sent,
  a work an entity sent, and a task set beside Unknown (§5:1, §5:3, §7:3). What bounds them:
  Unknown's rows are what any unlinked sender's work already reaches, and `main` is not deployed
  before the privacy check lands (ADR-0420 §12:4; ADR-0417 §9:5).
- **Two turn a refusal into a card**: a forward-only work (§4) and a task set beside Unknown
  (§7:3). Every other change only lowers.
- A stored record's derived facts can differ from what its live work read, in §8's one case, so
  they are for showing and never for deciding (§8:3).
- **Revisit** if a second person is admitted, if a kind's own row for a person is made stricter
  than Unknown's (§3:2's exception), or if the build is deployed before Q2.

## Alternatives considered

- **Keep a forward's score as `main` gives it, Unknown's stamp alone, and relax the `core`
  validator on `WorkFacts` that refuses a work carrying only identified senders' authority at
  none.** It keeps every forward-started work at none, but stores a score ADR-0417 §6's row does
  not give, and it leaves #4080 open.
- **Write a replace command's instruction with no stamp of its maker**, keeping the build's none.
  ADR-0420 §9:1 has the command add its maker's stamp, and a score holding none of the owner while
  the owner is its requester is the case §3:2 reads at none.
- **Keep the refusal of a sender the hub does not admit.** It holds an entity below Unknown, the
  lowest voice (ADR-0413 §2:3), and below an unlinked sender, though linking an account to an
  entity says more about it than no link does.
- **Add each sender's stamp at take-in to the hub chat trigger's score.** It keeps the stored level
  equal to the live one, but needs ADR-0417 §6's row and ADR-0418 §5:6 partly superseded, and stores
  a sureness beside its message's score.
- **Read a work's level from the activation's score.** It takes in what runs were shown, which the
  built facts never read, so a work's facts would move with recall.
